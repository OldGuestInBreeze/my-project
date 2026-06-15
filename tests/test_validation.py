from __future__ import annotations

from app.services.samples import synthesize_company
from app.utils.validation import (
    normalize_company_name,
    validate_company_name,
    validate_credit_code,
    validate_export_format,
    validate_password,
    validate_proxy,
    validate_proxy_host,
    validate_request_interval,
    validate_url,
    validate_username,
    validate_xpath,
)


def test_username_and_password_rules() -> None:
    assert validate_username("demo_user")
    assert not validate_username("ab")
    assert validate_password("Admin123!")
    assert not validate_password("password")


def test_company_and_url_rules() -> None:
    assert validate_company_name("北京星海智联科技有限公司")
    assert not validate_company_name("")
    assert validate_url("https://example.com")
    assert not validate_url("ftp://example.com")
    assert validate_xpath("//div[@id='main']")
    assert not validate_xpath("//*[")
    assert validate_request_interval(1.5)
    assert not validate_request_interval(0.2)
    assert validate_export_format("xlsx")
    assert validate_export_format("pdf")
    assert not validate_export_format("csv")


def test_proxy_and_credit_code_rules() -> None:
    assert validate_proxy_host("192.168.1.10")
    assert not validate_proxy_host("abc")
    assert validate_proxy("192.168.1.10:8080")
    assert not validate_proxy("192.168.1.10")
    company = synthesize_company("北京星海智联科技有限公司")
    assert validate_credit_code(company["unified_social_credit_code"])


def test_company_name_normalization() -> None:
    assert normalize_company_name(" 北京 星海  智联 科技有限公司 ") == "北京星海智联科技有限公司".upper()
