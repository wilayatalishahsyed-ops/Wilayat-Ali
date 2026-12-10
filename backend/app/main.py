import logging
import secrets
import smtplib
from contextlib import asynccontextmanager
from email.message import EmailMessage
from pathlib import Path
from typing import TypeVar

import jwt
from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.content import seed_site_content
from app.database import Base, SessionLocal, engine, get_db
from app.models import AdminUser, ContactMessage, Experience, ProfileInfo, Project, Service, Skill
from app.schemas import (
    AdminSessionRead,
    ContactCreate,
    ContactCreateResponse,
    ContactMessageRead,
    ExperienceBase,
    ExperienceRead,
    LoginRequest,
    ProfileRead,
    ProfileUpdate,
    ProjectBase,
    ProjectRead,
    ReadStatusUpdate,
    ServiceBase,
    ServiceRead,
    SkillBase,
    SkillRead,
)
from app.security import create_access_token, csrf_matches, decode_access_token, hash_password, verify_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
STATIC_DIR = Path(__file__).resolve().parent / "static"
UPLOAD_DIR = Path(get_settings().upload_dir)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_site_content(session)
        settings = get_settings()
        if settings.admin_email or settings.admin_password:
            if not settings.admin_email or not settings.admin_password:
                raise RuntimeError("Set both ADMIN_EMAIL and ADMIN_PASSWORD to bootstrap the admin account.")
            if len(settings.admin_password) < 12:
                raise RuntimeError("ADMIN_PASSWORD must be at least 12 characters.")
            if len(settings.jwt_secret) < 32:
                raise RuntimeError("JWT_SECRET must be configured with at least 32 characters.")
            existing_admin = session.scalar(select(AdminUser.id).limit(1))
            if existing_admin is None:
                session.add(
                    AdminUser(
                        email=settings.admin_email.lower(),
                        password_hash=hash_password(settings.admin_password),
                    )
                )
                session.commit()
    yield


app = FastAPI(
    title="Syed Wilayat Ali Shah | Portfolio API",
    description="Portfolio content, contact submissions, and protected administration API.",
    version="1.0.0",
    lifespan=lifespan,
)

frontend_origins = [
    origin.strip().rstrip("/")
    for origin in get_settings().frontend_origins.split(",")
    if origin.strip()
]
if frontend_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=frontend_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Accept", "Content-Type"],
    )


def require_admin(request: Request, db: Session = Depends(get_db)) -> AdminUser:
    token = request.cookies.get("portfolio_session")
    email = decode_access_token(token) if token else None
    if not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in.")
    admin = db.scalar(select(AdminUser).where(AdminUser.email == email, AdminUser.is_active.is_(True)))
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in.")
    return admin


def require_csrf(request: Request) -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not csrf_matches(
        request.cookies.get("portfolio_csrf"),
        request.headers.get("x-csrf-token"),
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token.")


auth_router = APIRouter(prefix="/api/admin", tags=["admin authentication"])
admin_router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin), Depends(require_csrf)],
)
public_router = APIRouter(prefix="/api", tags=["portfolio"])


@public_router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@public_router.get("/profile", response_model=ProfileRead)
def get_profile(db: Session = Depends(get_db)) -> ProfileInfo:
    profile = db.scalar(select(ProfileInfo).limit(1))
    if profile is None:
        raise HTTPException(status_code=503, detail="Portfolio profile content is not initialized.")
    return profile


@public_router.get("/projects", response_model=list[ProjectRead])
def get_projects(db: Session = Depends(get_db)) -> list[Project]:
    return list(db.scalars(select(Project).order_by(Project.sort_order, Project.id)))


@public_router.get("/skills", response_model=list[SkillRead])
def get_skills(db: Session = Depends(get_db)) -> list[Skill]:
    return list(db.scalars(select(Skill).order_by(Skill.category, Skill.sort_order, Skill.id)))


@public_router.get("/services", response_model=list[ServiceRead])
def get_services(db: Session = Depends(get_db)) -> list[Service]:
    return list(db.scalars(select(Service).order_by(Service.sort_order, Service.id)))


@public_router.get("/experience", response_model=list[ExperienceRead])
def get_experience(db: Session = Depends(get_db)) -> list[Experience]:
    return list(db.scalars(select(Experience).order_by(Experience.sort_order, Experience.id)))


def send_contact_email(contact: ContactMessage) -> str:
    settings = get_settings()
    if not all((settings.smtp_host, settings.smtp_from_email, settings.smtp_to_email)):
        return "not_configured"

    message = EmailMessage()
    message["Subject"] = f"Portfolio inquiry: {contact.subject}"
    message["From"] = settings.smtp_from_email
    message["To"] = settings.smtp_to_email
    message["Reply-To"] = contact.email
    message.set_content(
        f"Name: {contact.full_name}\nEmail: {contact.email}\nSubject: {contact.subject}\n\n{contact.message}"
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.exception("Contact message %s was saved, but email delivery failed.", contact.id)
        return "failed"
    return "sent"


@public_router.post(
    "/contact",
    response_model=ContactCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_contact_message(payload: ContactCreate, db: Session = Depends(get_db)) -> ContactCreateResponse:
    if payload.website:
        return ContactCreateResponse(
            saved=False,
            email_delivery="not_sent",
            notice="The submission could not be accepted.",
        )
    contact = ContactMessage(
        full_name=payload.full_name.strip(),
        email=str(payload.email),
        subject=payload.subject.strip(),
        message=payload.message.strip(),
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    delivery = send_contact_email(contact)
    if delivery == "sent":
        notice = "Your message was saved and an email notification was sent."
    elif delivery == "failed":
        notice = "Your message was saved, but the email notification could not be delivered."
    else:
        notice = "Your message was saved. Email notifications are not configured on this website yet."
    return ContactCreateResponse(saved=True, email_delivery=delivery, notice=notice)


@auth_router.post("/login", response_model=AdminSessionRead)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> AdminSessionRead:
    settings = get_settings()
    if len(settings.jwt_secret) < 32:
        raise HTTPException(status_code=503, detail="Admin sign-in is not configured.")
    admin = db.scalar(select(AdminUser).where(AdminUser.email == str(payload.email).lower()))
    if admin is None:
        has_admin = db.scalar(select(AdminUser.id).limit(1))
        if has_admin is None:
            raise HTTPException(status_code=503, detail="Admin sign-in is not configured.")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect.")
    if not admin.is_active or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect.")

    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        "portfolio_session",
        create_access_token(admin.email),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
        max_age=8 * 60 * 60,
        path="/",
    )
    response.set_cookie(
        "portfolio_csrf",
        csrf_token,
        httponly=False,
        secure=settings.secure_cookies,
        samesite="strict",
        max_age=8 * 60 * 60,
        path="/",
    )
    return AdminSessionRead(email=admin.email, csrf_token=csrf_token)


@auth_router.get("/me", response_model=AdminSessionRead)
def current_admin(
    request: Request,
    admin: AdminUser = Depends(require_admin),
) -> AdminSessionRead:
    csrf_token = request.cookies.get("portfolio_csrf")
    if not csrf_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in again.")
    return AdminSessionRead(email=admin.email, csrf_token=csrf_token)


@auth_router.post("/logout", dependencies=[Depends(require_admin), Depends(require_csrf)])
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie("portfolio_session", path="/", samesite="strict")
    response.delete_cookie("portfolio_csrf", path="/", samesite="strict")
    return {"status": "signed_out"}


@admin_router.put("/profile", response_model=ProfileRead)
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db)) -> ProfileInfo:
    profile = db.scalar(select(ProfileInfo).limit(1))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile


@admin_router.post("/profile/photo", response_model=ProfileRead)
async def upload_profile_photo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ProfileInfo:
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Profile image must be 5 MB or smaller.")
    try:
        with Image.open(__import__("io").BytesIO(content)) as source:
            if source.format not in {"JPEG", "PNG", "WEBP"}:
                raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP image.")
            source.verify()
        with Image.open(__import__("io").BytesIO(content)) as source:
            source = source.convert("RGB")
            source.thumbnail((1400, 1400))
            filename = f"profile-{secrets.token_hex(12)}.webp"
            source.save(UPLOAD_DIR / filename, "WEBP", quality=86, method=6)
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid image.") from exc

    profile = db.scalar(select(ProfileInfo).limit(1))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    profile.profile_image_url = f"/uploads/{filename}"
    db.commit()
    db.refresh(profile)
    return profile


ModelT = TypeVar("ModelT", Project, Skill, Service, Experience)


def delete_record(model: type[ModelT], record_id: int, db: Session) -> dict[str, str]:
    record = db.get(model, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Record not found.")
    db.delete(record)
    db.commit()
    return {"status": "deleted"}


@admin_router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectBase, db: Session = Depends(get_db)) -> Project:
    record = Project(**payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@admin_router.put("/projects/{record_id}", response_model=ProjectRead)
def update_project(record_id: int, payload: ProjectBase, db: Session = Depends(get_db)) -> Project:
    record = db.get(Project, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    for key, value in payload.model_dump().items():
        setattr(record, key, value)
    db.commit()
    db.refresh(record)
    return record


@admin_router.delete("/projects/{record_id}")
def delete_project(record_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_record(Project, record_id, db)


@admin_router.post("/skills", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def create_skill(payload: SkillBase, db: Session = Depends(get_db)) -> Skill:
    record = Skill(**payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@admin_router.put("/skills/{record_id}", response_model=SkillRead)
def update_skill(record_id: int, payload: SkillBase, db: Session = Depends(get_db)) -> Skill:
    record = db.get(Skill, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Skill not found.")
    for key, value in payload.model_dump().items():
        setattr(record, key, value)
    db.commit()
    db.refresh(record)
    return record


@admin_router.delete("/skills/{record_id}")
def delete_skill(record_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_record(Skill, record_id, db)


@admin_router.post("/services", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
def create_service(payload: ServiceBase, db: Session = Depends(get_db)) -> Service:
    record = Service(**payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@admin_router.put("/services/{record_id}", response_model=ServiceRead)
def update_service(record_id: int, payload: ServiceBase, db: Session = Depends(get_db)) -> Service:
    record = db.get(Service, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Service not found.")
    for key, value in payload.model_dump().items():
        setattr(record, key, value)
    db.commit()
    db.refresh(record)
    return record


@admin_router.delete("/services/{record_id}")
def delete_service(record_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_record(Service, record_id, db)


@admin_router.post("/experience", response_model=ExperienceRead, status_code=status.HTTP_201_CREATED)
def create_experience(payload: ExperienceBase, db: Session = Depends(get_db)) -> Experience:
    record = Experience(**payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@admin_router.put("/experience/{record_id}", response_model=ExperienceRead)
def update_experience(record_id: int, payload: ExperienceBase, db: Session = Depends(get_db)) -> Experience:
    record = db.get(Experience, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Experience not found.")
    for key, value in payload.model_dump().items():
        setattr(record, key, value)
    db.commit()
    db.refresh(record)
    return record


@admin_router.delete("/experience/{record_id}")
def delete_experience(record_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_record(Experience, record_id, db)


@admin_router.get("/messages", response_model=list[ContactMessageRead])
def get_messages(db: Session = Depends(get_db)) -> list[ContactMessage]:
    return list(db.scalars(select(ContactMessage).order_by(ContactMessage.created_at.desc())))


@admin_router.patch("/messages/{record_id}", response_model=ContactMessageRead)
def update_message_status(
    record_id: int,
    payload: ReadStatusUpdate,
    db: Session = Depends(get_db),
) -> ContactMessage:
    record = db.get(ContactMessage, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Message not found.")
    record.is_read = payload.is_read
    db.commit()
    db.refresh(record)
    return record


@admin_router.delete("/messages/{record_id}")
def delete_message(record_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_record(ContactMessage, record_id, db)


app.include_router(public_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/admin", include_in_schema=False)
def admin_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "admin.html")


app.mount("/", StaticFiles(directory=FRONTEND_DIR), name="frontend")

