from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import UserAccount, UserRole
from ..schemas import UserRead
from ..utils.security import (
    create_token_payload,
    decode_token,
    encode_token,
    ensure_password_strength,
    ensure_username_format,
    hash_password,
    verify_password,
)

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(slots=True)
class AuthenticatedUser:
    id: int
    username: str
    full_name: str
    role: UserRole
    is_active: bool

    def to_schema(self) -> UserRead:
        return UserRead(
            id=self.id,
            username=self.username,
            full_name=self.full_name,
            role=self.role,
            is_active=self.is_active,
        )


DEFAULT_USERS = [
    {"username": "super_admin", "full_name": "超级管理员", "password": "Super123!@", "role": UserRole.super_admin},
    {"username": "config_admin", "full_name": "配置管理员", "password": "Config123!@", "role": UserRole.config_admin},
    {"username": "ops_user", "full_name": "运维人员", "password": "Ops123!@", "role": UserRole.ops_user},
    {"username": "business_user", "full_name": "业务用户", "password": "Business123!@", "role": UserRole.business_user},
    {"username": "auditor", "full_name": "审计员", "password": "Audit123!@", "role": UserRole.auditor},
]


def ensure_default_users(db: Session) -> None:
    for user in DEFAULT_USERS:
        existing = db.query(UserAccount).filter(UserAccount.username == user["username"]).one_or_none()
        if existing:
            continue
        ensure_username_format(user["username"])
        ensure_password_strength(user["password"])
        account = UserAccount(
            username=user["username"],
            full_name=user["full_name"],
            password_hash=hash_password(user["password"]),
            role=user["role"],
        )
        db.add(account)
    db.commit()


def authenticate_local_user(db: Session, username: str, password: str) -> Optional[AuthenticatedUser]:
    account = db.query(UserAccount).filter(UserAccount.username == username).one_or_none()
    if not account or not account.is_active:
        return None
    if not verify_password(password, account.password_hash):
        return None
    return AuthenticatedUser(
        id=account.id,
        username=account.username,
        full_name=account.full_name,
        role=account.role,
        is_active=account.is_active,
    )


def authenticate_ldap_user(username: str, password: str) -> Optional[AuthenticatedUser]:
    if not settings.ldap_url or not settings.ldap_base_dn:
        return None
    try:
        from ldap3 import Connection, Server
    except Exception:
        return None

    server = Server(settings.ldap_url)
    try:
        bind_dn = settings.ldap_bind_dn or f"uid={username},{settings.ldap_base_dn}"
        bind_password = settings.ldap_bind_password or password
        conn = Connection(server, user=bind_dn, password=bind_password, auto_bind=True)
    except Exception:
        return None
    if not conn.bound:
        return None
    conn.unbind()
    return AuthenticatedUser(
        id=0,
        username=username,
        full_name=username,
        role=UserRole.business_user,
        is_active=True,
    )


def login_user(db: Session, username: str, password: str) -> AuthenticatedUser:
    ldap_user = authenticate_ldap_user(username, password)
    if ldap_user is not None:
        return ldap_user
    local_user = authenticate_local_user(db, username, password)
    if local_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    return local_user


def create_access_token(user: AuthenticatedUser) -> str:
    payload = create_token_payload(user.username, user.role.value, settings.access_token_expire_minutes, settings.secret_key)
    return encode_token(payload)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录或令牌缺失")
    try:
        payload = decode_token(credentials.credentials, settings.secret_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    account = db.query(UserAccount).filter(UserAccount.username == payload.get("sub")).one_or_none()
    if account is None or not account.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在或已禁用")
    return AuthenticatedUser(
        id=account.id,
        username=account.username,
        full_name=account.full_name,
        role=account.role,
        is_active=account.is_active,
    )


def require_roles(*allowed: UserRole):
    def dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if allowed and user.role not in allowed and user.role != UserRole.super_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="权限不足")
        return user

    return dependency
