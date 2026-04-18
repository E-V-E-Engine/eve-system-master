import os
import time
import threading
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from core.database import get_connection
from core.security import hash_password, verify_password, create_access_token
from api.deps import get_current_user
from schemas.auth import (
    RegisterRequest,
    LoginRequest,
    UserResponse,
    MessageResponse
)

# Cookie security: set COOKIE_SECURE=true in .env for production (HTTPS)
_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

# The role value that grants admin access.
# Change this in one place if you ever rename the role.
ADMIN_ROLE = "admin"

# ==========================================================
# RATE LIMITER (no extra packages needed)
# Max 10 attempts per 60 seconds per IP for login/register.
# ==========================================================

class _RateLimiter:
    """Simple sliding-window rate limiter keyed by client IP."""
    def __init__(self, max_calls: int = 10, window_seconds: int = 60):
        self.max_calls = max_calls
        self.window = window_seconds
        self._calls: dict = {}   # ip -> [timestamp, ...]
        self._lock = threading.Lock()

    def is_allowed(self, ip: str) -> bool:
        now = time.time()
        with self._lock:
            timestamps = self._calls.get(ip, [])
            # Keep only timestamps within the current window
            timestamps = [t for t in timestamps if now - t < self.window]
            if len(timestamps) >= self.max_calls:
                self._calls[ip] = timestamps
                return False
            timestamps.append(now)
            self._calls[ip] = timestamps
            return True

_login_limiter = _RateLimiter(max_calls=10, window_seconds=60)

class _AccountLockout:
    """Tracks failed login attempts to lock out an account."""
    def __init__(self, max_failures: int = 5, lockout_seconds: int = 300): # 5 attempts in 5 minutes
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self._failures: dict = {}  # email -> [timestamp, ...]
        self._lock = threading.Lock()

    def is_locked_out(self, email: str) -> bool:
        now = time.time()
        with self._lock:
            timestamps = self._failures.get(email, [])
            timestamps = [t for t in timestamps if now - t < self.lockout_seconds]
            self._failures[email] = timestamps
            return len(timestamps) >= self.max_failures

    def record_failure(self, email: str):
        now = time.time()
        with self._lock:
            timestamps = self._failures.get(email, [])
            timestamps = [t for t in timestamps if now - t < self.lockout_seconds]
            timestamps.append(now)
            self._failures[email] = timestamps

    def clear_failures(self, email: str):
        with self._lock:
            if email in self._failures:
                del self._failures[email]

_account_lockout = _AccountLockout(max_failures=5, lockout_seconds=300)

router = APIRouter(prefix="/auth", tags=["auth"])


# ==========================================================
# REGISTER
# ==========================================================

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201
)
def register(
    data: RegisterRequest,
    request: Request,
    response: Response
):
    con = get_connection()
    cur = con.cursor()
    client_ip = request.client.host if request.client else "unknown"

    # Rate limit: max 10 register attempts per 60s per IP
    if not _login_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts. Please wait a minute and try again."
        )

    try:
        # Check if user exists
        cur.execute("SELECT user_id FROM users WHERE email = %s", (data.email,))
        if cur.fetchone():
            raise HTTPException(status_code=400, detail="Email already registered")

        # Create user
        cur.execute(
            """
            INSERT INTO users (email, password_hash)
            VALUES (%s, %s)
            RETURNING user_id, role
            """,
            (data.email, hash_password(data.password))
        )

        result = cur.fetchone()
        user_id = result['user_id']
        role    = result['role']

        # Log auth
        cur.execute(
            "INSERT INTO auth_logs (user_id, auth_status, ip_address) VALUES (%s, %s, %s)",
            (user_id, "success", client_ip)
        )

        con.commit()

        # Create session cookie
        token = create_access_token({"sub": str(user_id)})

        response.set_cookie(
            key="access_token",
            value=token,
            httponly=True,
            secure=_COOKIE_SECURE,
            samesite="lax",
            path="/",
            max_age=60 * 60 * 24    # 24 hours
        )

        return {
            "user_id":  user_id,
            "email":    data.email,
            "role":     role,
            "is_admin": role == ADMIN_ROLE,   # ← derived from role
        }

    except HTTPException:
        con.rollback()
        raise
    except Exception as e:
        con.rollback()
        print(f"Registration error: {e}")
        raise HTTPException(status_code=500, detail="Registration failed")
    finally:
        cur.close()
        con.close()


# ==========================================================
# LOGIN
# ==========================================================

@router.post(
    "/login",
    response_model=UserResponse
)
def login(
    data: LoginRequest,
    request: Request,
    response: Response
):
    con = get_connection()
    cur = con.cursor()
    client_ip = request.client.host if request.client else "unknown"
    email_lower = data.email.lower()

    # Step 1: Check if the account itself is locked (protection against distributed botnets)
    if _account_lockout.is_locked_out(email_lower):
        raise HTTPException(
            status_code=423, # Locked
            detail="Account temporarily locked due to multiple failed login attempts. Please try again in 5 minutes."
        )

    # Step 2: Rate limit by IP (protection against single-machine brute force)
    if not _login_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts from this IP. Please wait a minute and try again."
        )

    try:
        cur.execute(
            "SELECT user_id, password_hash, role FROM users WHERE email = %s",
            (data.email,)
        )
        row = cur.fetchone()

        if not row or not verify_password(data.password, row['password_hash']):
            if row:
                cur.execute(
                    "INSERT INTO auth_logs (user_id, auth_status, ip_address) VALUES (%s, %s, %s)",
                    (row['user_id'], "failed", client_ip)
                )
                con.commit()
            
            # Record failed attempt for this email, whether the account exists or not
            # (Recording for non-existent accounts helps obscure if an email is registered)
            _account_lockout.record_failure(email_lower)
            
            raise HTTPException(status_code=401, detail="Invalid credentials")

        user_id = row['user_id']
        role    = row['role']

        # Log success
        cur.execute(
            "INSERT INTO auth_logs (user_id, auth_status, ip_address) VALUES (%s, %s, %s)",
            (user_id, "success", client_ip)
        )

        con.commit()
        
        # Clear failures on successful login
        _account_lockout.clear_failures(email_lower)

        token = create_access_token({"sub": str(user_id)})

        response.set_cookie(
            key="access_token",
            value=token,
            httponly=True,
            secure=_COOKIE_SECURE,
            samesite="lax",
            path="/",
            max_age=60 * 60 * 24    # 24 hours
        )

        return {
            "user_id":  user_id,
            "email":    data.email,
            "role":     role,
            "is_admin": role == ADMIN_ROLE,   # ← derived from role
        }

    except HTTPException:
        con.rollback()
        raise
    except Exception as e:
        con.rollback()
        print(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Login failed")
    finally:
        cur.close()
        con.close()


# ==========================================================
# LOGOUT
# ==========================================================

@router.post(
    "/logout",
    response_model=MessageResponse
)
def logout(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/",
        samesite="lax"
    )
    return {"message": "Logged out successfully"}


# ==========================================================
# CURRENT USER  (/auth/me)
# ==========================================================

@router.get(
    "/me",
    response_model=UserResponse
)
def me(user=Depends(get_current_user)):
    """
    Returns the current authenticated user.
    user is a dict with {user_id, email, role} from get_current_user.
    We add is_admin here so the frontend never needs to hardcode emails.
    """
    return {
        **user,
        "is_admin": user.get("role") == ADMIN_ROLE,   # ← derived from role
    }