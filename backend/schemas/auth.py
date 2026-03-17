from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------- REQUEST SCHEMAS ----------

def strict_email_validator(v: str) -> str:
    # Rule 1: Must be entirely lowercase
    if v != v.lower():
        raise ValueError("Email must be entirely lowercase")
    # Rule 2: Cannot be only numbers before the @
    local_part = v.split('@')[0]
    if local_part.isdigit():
        raise ValueError("Email local part cannot be only numbers")
    # Rule 3: Cannot start with a special character
    if not local_part[0].isalnum():
        raise ValueError("Email cannot start with a special character")
    # Rule 5: Cannot end with a dot
    if v.endswith('.'):
        raise ValueError("Email cannot end with a period")
    # Rule 6: Validate domain structure (must have at least one dot and characters after it)
    domain_part = v.split('@')[1] if '@' in v else ""
    # Pydantic's EmailStr handles most of this, but specifically catching the 'co.in.' or similar trailing dots
    if domain_part.endswith('.'):
        raise ValueError("Email domain cannot end with a period")
    if '.' not in domain_part or len(domain_part.rsplit('.', 1)[-1]) < 2:
        raise ValueError("Email domain must have a valid top-level domain (TLD)")
        
    return v

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)

    @field_validator('email', mode='after')
    @classmethod
    def validate_email_strict(cls, v: str) -> str:
        return strict_email_validator(v)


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