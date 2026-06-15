from __future__ import annotations

import datetime as dt
import ipaddress
import re
from urllib.parse import urlparse

from lxml import etree

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{4,20}$")
PASSWORD_RE = re.compile(r"^[\x21-\x7E]{8,20}$")
COMPANY_NAME_RE = re.compile(r"^.{1,200}$", re.DOTALL)
CREDIT_CODE_RE = re.compile(r"^[0-9A-Z]{18}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PROXY_RE = re.compile(r"^(?P<host>(?:\d{1,3}\.){3}\d{1,3}):(?P<port>\d{1,5})$")

CREDIT_CODE_CHARS = "0123456789ABCDEFGHJKLMNPQRTUWXY"
CREDIT_CODE_WEIGHTS = [1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28]


def validate_username(username: str) -> bool:
    return bool(USERNAME_RE.fullmatch(username or ""))


def validate_password(password: str) -> bool:
    if not PASSWORD_RE.fullmatch(password or ""):
        return False
    categories = [
        any(c.islower() for c in password),
        any(c.isupper() for c in password),
        any(c.isdigit() for c in password),
        any(not c.isalnum() for c in password),
    ]
    return sum(categories) >= 3


def validate_company_name(company_name: str) -> bool:
    return bool(company_name and COMPANY_NAME_RE.fullmatch(company_name))


def normalize_company_name(company_name: str) -> str:
    return re.sub(r"\s+", "", company_name or "").upper()


def validate_credit_code(code: str | None) -> bool:
    if not code:
        return True
    code = code.strip().upper()
    if not CREDIT_CODE_RE.fullmatch(code):
        return False
    total = 0
    for idx, char in enumerate(code[:17]):
        try:
            value = CREDIT_CODE_CHARS.index(char)
        except ValueError:
            return False
        total += value * CREDIT_CODE_WEIGHTS[idx]
    logic_check = 31 - total % 31
    if logic_check == 31:
        logic_check = 0
    return CREDIT_CODE_CHARS[logic_check] == code[-1]


def validate_establishment_date(date_str: str | None) -> bool:
    if not date_str:
        return True
    if not DATE_RE.fullmatch(date_str):
        return False
    try:
        date_value = dt.date.fromisoformat(date_str)
    except ValueError:
        return False
    return date_value <= dt.date.today()


def validate_url(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def validate_xpath(expression: str) -> bool:
    if not expression:
        return True
    try:
        etree.XPath(expression)
    except etree.XPathSyntaxError:
        return False
    return True


def validate_proxy(proxy: str) -> bool:
    if not proxy:
        return False
    match = PROXY_RE.fullmatch(proxy.strip())
    if not match:
        return False
    host = match.group("host")
    port = int(match.group("port"))
    if not 1 <= port <= 65535:
        return False
    try:
        ipaddress.IPv4Address(host)
    except ipaddress.AddressValueError:
        return False
    return True


def validate_proxy_host(host: str) -> bool:
    if not host:
        return False
    try:
        ipaddress.IPv4Address(host.strip())
    except ipaddress.AddressValueError:
        return False
    return True


def validate_request_interval(value: float) -> bool:
    return 0.5 <= float(value) <= 60.0


def validate_export_format(fmt: str) -> bool:
    return fmt.lower() in {"xlsx", "pdf"}


def normalize_fingerprint(*parts: str | None) -> str:
    normalized = [re.sub(r"\s+", "", part or "").lower() for part in parts]
    return "|".join(normalized)


def safe_float(value: object) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
