from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .auth import create_access_token, hash_password, verify_password
from .config import get_settings
from .database import Base, engine, get_db
from .dependencies import get_current_user
from .models import Hospital, User
from .schemas import LoginRequest, TokenResponse, UserCreate, UserResponse
from .inventory import router as inventory_router

settings = get_settings()
Base.metadata.create_all(bind=engine)
app = FastAPI(title="MediBridge AI API", version="1.0.0")
allowed_origins = {settings.frontend_origin}
if "localhost" in settings.frontend_origin:
    allowed_origins.add(settings.frontend_origin.replace("localhost", "127.0.0.1"))
elif "127.0.0.1" in settings.frontend_origin:
    allowed_origins.add(settings.frontend_origin.replace("127.0.0.1", "localhost"))
app.add_middleware(CORSMiddleware, allow_origins=list(allowed_origins), allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(inventory_router)


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "medibridge-api"}


@app.post("/api/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    hospital_id = None
    if payload.role.value == "HOSPITAL":
        if not payload.hospital:
            raise HTTPException(status_code=422, detail="Hospital details are required for hospital accounts")
        hospital = Hospital(**payload.hospital.model_dump())
        db.add(hospital)
        db.flush()
        hospital_id = hospital.id
    user = User(email=payload.email.lower(), full_name=payload.full_name.strip(), password_hash=hash_password(payload.password), role=payload.role, hospital_id=hospital_id)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(access_token=create_access_token(str(user.id)))


@app.get("/api/auth/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user

