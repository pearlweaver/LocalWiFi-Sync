import re
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator

PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")


def check_new_password(value: str) -> str:
    if len(value) < 12:
        raise ValueError("must be at least 12 characters")
    if len(value.encode("utf-8")) > 72:
        raise ValueError("must be at most 72 bytes")
    return value


def check_phone(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if not PHONE_RE.match(value):
        raise ValueError("must be 7 to 15 digits with an optional leading +")
    return value


def check_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be empty")
    return value


def check_folder(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be empty")
    return value


class RegisterIn(BaseModel):
    name: str = Field(max_length=100)
    email: EmailStr
    password: str
    phone: Optional[str] = None

    @field_validator("name")
    @classmethod
    def valid_name(cls, v: str) -> str:
        return check_name(v)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password")
    @classmethod
    def valid_password(cls, v: str) -> str:
        return check_new_password(v)

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, v: Optional[str]) -> Optional[str]:
        return check_phone(v)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.strip().lower()


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def valid_password(cls, v: str) -> str:
        return check_new_password(v)


class NetworkIn(BaseModel):
    name: str = Field(max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    folder: str = Field(max_length=1024)
    visible: bool = True

    @field_validator("name")
    @classmethod
    def valid_name(cls, v: str) -> str:
        return check_name(v)

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        return v or None

    @field_validator("folder")
    @classmethod
    def valid_folder(cls, v: str) -> str:
        return check_folder(v)


class NetworkUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    visible: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def valid_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            raise ValueError("must not be empty")
        return check_name(v)

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        return v or None

    @field_validator("visible")
    @classmethod
    def valid_visible(cls, v: Optional[bool]) -> Optional[bool]:
        if v is None:
            raise ValueError("must be true or false")
        return v


class JoinIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    folder: str = Field(max_length=1024)

    @field_validator("folder")
    @classmethod
    def valid_folder(cls, v: str) -> str:
        return check_folder(v)


class ResolveIn(BaseModel):
    keep: str


class RecordIn(BaseModel):
    title: str = Field(max_length=200)
    phone: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def valid_title(cls, v: str) -> str:
        return check_name(v)

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, v: Optional[str]) -> Optional[str]:
        return check_phone(v)


class MembershipOut(BaseModel):
    network_id: int
    role: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    created_at: str
    memberships: list[MembershipOut]


class MessageOut(BaseModel):
    message: str


class NetworkOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    folder: str
    visible: bool
    role: str


class NetworkListItem(BaseModel):
    id: int
    name: str
    description: Optional[str]
    folder: str
    visible: bool
    role: str
    created_at: str
    member_count: int
    open_conflicts: int


class NetworkDetailOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    folder: str
    visible: bool
    role: str
    created_at: str
    member_count: int
    open_conflicts: int


class MemberOut(BaseModel):
    user_id: int
    name: str
    role: str
    joined_at: str
    email: Optional[str]


class MemberRemovedOut(BaseModel):
    user_id: int
    removed: bool


class NodeIn(BaseModel):
    hostname: str = Field(max_length=255)
    ip: Optional[str] = Field(default=None, max_length=45)

    @field_validator("hostname")
    @classmethod
    def valid_hostname(cls, v: str) -> str:
        return check_name(v)


class NodeOut(BaseModel):
    node_id: str
    hostname: str
    ip: str
    last_seen: str


class NodeChangeIn(BaseModel):
    change_id: str = Field(min_length=1, max_length=36)
    path: str = Field(max_length=1024)
    base_version: int = Field(ge=0)
    new_version: int = Field(ge=1)
    node_id: str = Field(min_length=1, max_length=100)
    hash: str = Field(max_length=64)
    deleted: bool = False

    @field_validator("path")
    @classmethod
    def valid_path(cls, v: str) -> str:
        return check_folder(v)


class NodeChangeOut(BaseModel):
    change_id: str
    path: str
    base_version: int
    new_version: int
    node_id: str
    hash: str
    deleted: bool
    created_at: str


class NodeConflictIn(BaseModel):
    path: str = Field(max_length=1024)
    base_version: int = Field(ge=0)
    main_node_id: str = Field(min_length=1, max_length=100)
    main_hash: str = Field(min_length=1, max_length=64)
    other_node_id: str = Field(min_length=1, max_length=100)
    other_hash: str = Field(min_length=1, max_length=64)

    @field_validator("path")
    @classmethod
    def valid_path(cls, v: str) -> str:
        return check_folder(v)


class ActivityOut(BaseModel):
    id: int
    kind: str
    actor_name: Optional[str]
    subject_name: Optional[str]
    detail: Optional[str]
    created_at: str


class JoinOut(BaseModel):
    network_id: int
    role: str


class DiscoverItem(BaseModel):
    id: int
    name: str
    description: Optional[str]
    folder_name: str
    member_count: int
    requested: bool


class JoinRequestIn(BaseModel):
    folder: str = Field(max_length=1024)

    @field_validator("folder")
    @classmethod
    def valid_folder(cls, v: str) -> str:
        return check_folder(v)


class JoinRequestOut(BaseModel):
    network_id: int
    status: str


class AdminRequestOut(BaseModel):
    id: int
    user_id: int
    user_name: str
    user_email: str
    folder: str
    created_at: str


class RequestDecisionIn(BaseModel):
    approve: bool


class RequestDecisionOut(BaseModel):
    id: int
    status: str


class InviteOut(BaseModel):
    token: str
    expires_at: str


class ConflictSide(BaseModel):
    node_id: str
    hash: str


class ConflictOut(BaseModel):
    id: int
    file_path: str
    main: ConflictSide
    other: ConflictSide
    base_version: int
    created_at: str


class ResolveOut(BaseModel):
    id: int
    status: str
    file_path: str
    new_version: int


class RecordOut(BaseModel):
    id: int
    title: str
    phone: Optional[str]
    description: Optional[str]
    created_at: str


class HealthOut(BaseModel):
    hostname: str
    ip: str
    database: bool


class WhoAmIOut(BaseModel):
    client_ip: str
    server_ip: str
    origin: str
