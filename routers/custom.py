from fastapi import APIRouter, Depends
from models.custom import CustomUser, CustomUserCreate, CustomUserLogin, CustomUserUpdate
from auth.user import create_user, login_user

router = APIRouter(
    prefix="/custom"
)


@router.post(f"/register")
def register_user(user: CustomUserCreate):
    created_user = create_user(user)
    return {"message": "User registered successfully", "user": created_user}


@router.post(f"/login")
def login_user_endpoint(credentials: CustomUserLogin):
    email = credentials.email
    password = credentials.password
    user = login_user(email, password)
    if user:
        return {"message": "Login successful", "user": user}
    else:
        return {"message": "Invalid email or password"}