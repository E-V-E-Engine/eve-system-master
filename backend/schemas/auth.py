from pydantic import BaseModel, EmailStr, Field


# ---------- REQUEST SCHEMAS ----------

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ---------- RESPONSE SCHEMAS ----------

class UserResponse(BaseModel):
    user_id: int
    email: EmailStr
    role: str
    is_admin: bool = False   # ← added: True when role == 'admin'


class MessageResponse(BaseModel):
    message: str