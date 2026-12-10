from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ProfileRead(BaseModel):
    id: int
    name: str
    title: str
    location: str
    intro: str
    about: str
    career_goals: str
    profile_image_url: str | None
    social_links: dict[str, str]

    model_config = ConfigDict(from_attributes=True)


class ProjectRead(BaseModel):
    id: int
    title: str
    description: str
    technologies: list[str]
    image_url: str | None
    project_url: str | None
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class SkillRead(BaseModel):
    id: int
    category: str
    name: str
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class ServiceRead(BaseModel):
    id: int
    title: str
    description: str
    icon: str
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class ExperienceRead(BaseModel):
    id: int
    title: str
    summary: str
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    title: str = Field(min_length=2, max_length=240)
    location: str = Field(min_length=2, max_length=120)
    intro: str = Field(min_length=20, max_length=1200)
    about: str = Field(min_length=20, max_length=3000)
    career_goals: str = Field(min_length=10, max_length=2000)
    social_links: dict[str, str] = Field(max_length=20)


class ProjectBase(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(min_length=10, max_length=3000)
    technologies: list[str] = Field(max_length=30)
    image_url: str | None = Field(default=None, max_length=500)
    project_url: str | None = Field(default=None, max_length=1000)
    sort_order: int = Field(default=0, ge=0, le=10000)


class ServiceBase(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(min_length=10, max_length=1500)
    icon: str = Field(default="spark", pattern=r"^[a-z-]{1,40}$")
    sort_order: int = Field(default=0, ge=0, le=10000)


class SkillBase(BaseModel):
    category: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=120)
    sort_order: int = Field(default=0, ge=0, le=10000)


class ExperienceBase(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    summary: str = Field(min_length=10, max_length=2000)
    sort_order: int = Field(default=0, ge=0, le=10000)


class ContactCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=10, max_length=5000)
    website: str = Field(default="", max_length=200)


class ContactMessageRead(BaseModel):
    id: int
    full_name: str
    email: str
    subject: str
    message: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ContactCreateResponse(BaseModel):
    saved: bool
    email_delivery: str
    notice: str


class IdResponse(BaseModel):
    id: int


class AdminSessionRead(BaseModel):
    email: EmailStr
    csrf_token: str


class ReadStatusUpdate(BaseModel):
    is_read: bool

