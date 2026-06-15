from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from .validation import validate_password, validate_username


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, salt, digest = stored_hash.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(computed.hex(), digest)


def ensure_password_strength(password: str) -> None:
    if not validate_password(password):
        raise ValueError("密码长度需为8-20位，且至少包含大小写字母、数字、特殊字符中的3类")


def ensure_username_format(username: str) -> None:
    if not validate_username(username):
        raise ValueError("用户名必须为4-20位字母、数字或下划线")


def create_token_payload(sub: str, role: str, expire_minutes: int, secret_key: str) -> Dict[str, Any]:
    # Lightweight JWT-like token payload signed with a deterministic HMAC.
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expire_minutes)
    payload = {
        "sub": sub,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "nonce": secrets.token_hex(8),
    }
    payload_str = "|".join(f"{key}={payload[key]}" for key in sorted(payload))
    signature = hashlib.sha256((payload_str + secret_key).encode("utf-8")).hexdigest()
    payload["signature"] = signature
    return payload


def encode_token(payload: Dict[str, Any]) -> str:
    parts = [f"{key}:{payload[key]}" for key in sorted(payload)]
    return "token." + "|".join(parts)


def decode_token(token: str, secret_key: str) -> Dict[str, Any]:
    if not token.startswith("token."):
        raise ValueError("无效令牌")
    content = token[len("token."):]
    raw: Dict[str, str] = {}
    for part in content.split("|"):
        if ":" not in part:
            continue
        key, value = part.split(":", 1)
        raw[key] = value
    if "signature" not in raw:
        raise ValueError("令牌缺少签名")
    signature = raw.pop("signature")
    payload_str = "|".join(f"{key}={raw[key]}" for key in sorted(raw))
    expected = hashlib.sha256((payload_str + secret_key).encode("utf-8")).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise ValueError("令牌签名校验失败")
    exp = int(raw.get("exp", "0"))
    if exp and exp < int(datetime.now(timezone.utc).timestamp()):
        raise ValueError("令牌已过期")
    return raw
