from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from typing import Any

CREDIT_CODE_CHARS = "0123456789ABCDEFGHJKLMNPQRTUWXY"
CREDIT_CODE_WEIGHTS = [1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28]
PROVINCES = ["北京", "上海", "广东", "浙江", "江苏", "四川", "山东", "福建", "湖北", "湖南"]
INDUSTRIES = ["科技", "信息技术", "贸易", "咨询", "智能制造", "健康管理", "供应链", "投资", "实业"]

SAMPLE_SITE_NAME = "企查查示例站点"
SAMPLE_SITE_DOMAIN = "sample.local"

SAMPLE_SITE_MAPPING = {
    "company_name": "//table[@id='company-info']//tr[td[1]='企业名称']/td[2]/text()",
    "unified_social_credit_code": "//table[@id='company-info']//tr[td[1]='统一社会信用代码']/td[2]/text()",
    "legal_representative": "//table[@id='company-info']//tr[td[1]='法定代表人']/td[2]/text()",
    "registered_capital": "//table[@id='company-info']//tr[td[1]='注册资本']/td[2]/text()",
    "establishment_date": "//table[@id='company-info']//tr[td[1]='成立日期']/td[2]/text()",
    "registered_address": "//table[@id='company-info']//tr[td[1]='注册地址']/td[2]/text()",
    "business_scope": "//table[@id='company-info']//tr[td[1]='经营范围']/td[2]/text()",
}

SAMPLE_COMPANIES = [
    {
        "company_name": "北京星海智联科技有限公司",
        "legal_representative": "王建国",
        "registered_capital": 500.0,
        "establishment_date": "2018-03-12",
        "registered_address": "北京市海淀区中关村大街1号",
        "business_scope": "技术开发、技术咨询、企业服务",
    },
    {
        "company_name": "上海云策企业管理有限公司",
        "legal_representative": "李晓东",
        "registered_capital": 800.0,
        "establishment_date": "2020-07-28",
        "registered_address": "上海市浦东新区张江高科技园区",
        "business_scope": "企业管理、数据服务、市场咨询",
    },
    {
        "company_name": "深圳市慧安信用信息有限公司",
        "legal_representative": "陈思敏",
        "registered_capital": 1000.0,
        "establishment_date": "2016-11-03",
        "registered_address": "广东省深圳市南山区科技园",
        "business_scope": "信用信息服务、风险控制、软件开发",
    },
]


def _make_rng(seed: str) -> random.Random:
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def _compute_credit_code(prefix: str) -> str:
    chars = [c for c in prefix.upper() if c in CREDIT_CODE_CHARS]
    if len(chars) < 17:
        chars.extend(CREDIT_CODE_CHARS[int(hashlib.sha256(prefix.encode("utf-8")).hexdigest()[i:i+2], 16) % len(CREDIT_CODE_CHARS)] for i in range(0, 34, 2))
    chars = chars[:17]
    total = 0
    for idx, char in enumerate(chars):
        total += CREDIT_CODE_CHARS.index(char) * CREDIT_CODE_WEIGHTS[idx]
    logic_check = 31 - total % 31
    if logic_check == 31:
        logic_check = 0
    chars.append(CREDIT_CODE_CHARS[logic_check])
    return ''.join(chars)


def synthesize_company(company_name: str, source_site: str = SAMPLE_SITE_NAME) -> dict[str, Any]:
    rng = _make_rng(company_name)
    province = PROVINCES[rng.randint(0, len(PROVINCES) - 1)]
    industry = INDUSTRIES[rng.randint(0, len(INDUSTRIES) - 1)]
    capital = round(rng.uniform(100.0, 5000.0), 2)
    date_value = date.today() - timedelta(days=rng.randint(365, 365 * 15))
    address = f"{province}省{province}市{industry}产业园{rng.randint(1, 999)}号"
    legal_representative = f"{chr(0x5F20 + rng.randint(0, 10))}{chr(0x4E09 + rng.randint(0, 12))}"
    code_seed = f"{company_name}-{province}-{industry}"
    credit_code = _compute_credit_code(code_seed)
    return {
        "company_name": company_name,
        "unified_social_credit_code": credit_code,
        "legal_representative": legal_representative,
        "registered_capital": capital,
        "establishment_date": date_value.isoformat(),
        "registered_address": address,
        "business_scope": f"{industry}相关业务、企业服务、数据分析与合规咨询",
        "source_site": source_site,
        "source_url": f"https://{SAMPLE_SITE_DOMAIN}/company/{hashlib.md5(company_name.encode('utf-8')).hexdigest()[:12]}",
        "fingerprint": hashlib.sha256(
            f"{company_name}|{credit_code}|{legal_representative}|{address}".encode("utf-8")
        ).hexdigest(),
    }


def get_sample_company(company_name: str, source_site: str = SAMPLE_SITE_NAME) -> dict[str, Any]:
    for item in SAMPLE_COMPANIES:
        if item["company_name"] == company_name:
            data = dict(item)
            data["unified_social_credit_code"] = _compute_credit_code(company_name)
            data["source_site"] = source_site
            data["source_url"] = f"https://{SAMPLE_SITE_DOMAIN}/company/{hashlib.md5(company_name.encode('utf-8')).hexdigest()[:12]}"
            return data
    return synthesize_company(company_name, source_site=source_site)


def build_sample_html(company: dict[str, Any]) -> str:
    return f"""
    <html>
      <body>
        <div id=\"company-name\">{company['company_name']}</div>
        <table id=\"company-info\">
          <tr><td>企业名称</td><td>{company['company_name']}</td></tr>
          <tr><td>统一社会信用代码</td><td>{company['unified_social_credit_code']}</td></tr>
          <tr><td>法定代表人</td><td>{company['legal_representative']}</td></tr>
          <tr><td>注册资本</td><td>{company['registered_capital']}</td></tr>
          <tr><td>成立日期</td><td>{company['establishment_date']}</td></tr>
          <tr><td>注册地址</td><td>{company['registered_address']}</td></tr>
          <tr><td>经营范围</td><td>{company['business_scope']}</td></tr>
        </table>
      </body>
    </html>
    """.strip()


def build_sample_json(company: dict[str, Any]) -> str:
    return json.dumps(company, ensure_ascii=False)


def build_sample_list(company_names: list[str]) -> str:
    items = []
    for name in company_names:
        company = get_sample_company(name)
        items.append(
            f"<li data-name='{company['company_name']}' data-url='{company['source_url']}'>"
            f"<a href='{company['source_url']}'>{company['company_name']}</a>"
            f"<span>{company['unified_social_credit_code']}</span>"
            "</li>"
        )
    return f"<html><body><ul id='results'>{''.join(items)}</ul></body></html>"
