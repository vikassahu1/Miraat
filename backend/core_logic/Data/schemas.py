from pydantic import BaseModel,EmailStr 
# Emailstr validates the email.
# For implementing the jwt part  
class UserCreate(BaseModel):
    name: str
    age : int 
    gender : str
    email: EmailStr  # Validates proper email format
    hashed_password: str
    class Config:
        from_attributes = True


class UserResponse(BaseModel):
    name: str
    email: str
    message: str

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    username:str
    age: int
    gender: str
    token_type: str
