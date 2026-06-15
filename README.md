# 企业真实性信息抓取管理系统 MVP

This workspace was reconstructed from the requirements document `企查查等网络关于企业真实性信息数据抓取爬虫(2).docx`.

## What is included

- JWT login with role-based access control
- Target site configuration management
- Crawl task submission and async worker execution
- Anti-spider helpers: random user-agent, proxy rotation, retry and delay policies
- Structured parsing, normalization, deduplication, and merge logic
- Crawl logs and monitoring statistics
- Excel and PDF report export
- Optional integrations for Redis, MongoDB, MySQL, and LDAP through environment variables
- Vue 3 + Element Plus frontend scaffold

## Local run

### Backend

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open `http://localhost:8000/` in your browser.

The UI is a static Vue 3 + Element Plus SPA served from the backend, so no separate frontend build step is required.

## Default demo accounts

- `super_admin` / `Super123!@` (超级管理员)
- `config_admin` / `Config123!@` (配置管理员)
- `ops_user` / `Ops123!@` (运维人员)
- `business_user` / `Business123!@` (业务用户)
- `auditor` / `Audit123!@` (审计员)

## Notes

- The backend uses SQLite by default so the project runs without external services.
- If `MYSQL_URL`, `MONGO_URL`, `REDIS_URL`, or `LDAP_URL` are set, the service can adapt to those integrations.
- The crawler framework is designed to be compliant and configurable; it does not include any hard-coded illegal scraping behavior.
- The backend serves the frontend from `/` and the static assets from `/frontend`.
- The frontend loads Vue 3 and Element Plus from CDN, so the browser needs network access for those assets.
