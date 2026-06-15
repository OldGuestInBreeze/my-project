from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from ..config import settings
from ..models import CompanyRecord, ExportJob
from ..services.core import make_uid
from ..services.dedup import normalize_payload
from ..services.samples import SAMPLE_SITE_NAME

EXPORT_HEADERS = [
    "企业名称",
    "统一社会信用代码",
    "法定代表人",
    "注册资本",
    "成立日期",
    "注册地址",
    "经营范围",
    "数据来源",
    "抓取URL",
    "抓取任务ID",
    "抓取时间",
]

PDF_FONT_NAME = "STSong-Light"


class ExportService:
    def __init__(self, db: Session):
        self.db = db

    def query_records(
        self,
        *,
        keyword: str | None = None,
        credit_code: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        ids: list[int] | None = None,
    ) -> list[CompanyRecord]:
        query = self.db.query(CompanyRecord)
        if ids:
            query = query.filter(CompanyRecord.id.in_(ids))
        if keyword:
            like = f"%{keyword.strip()}%"
            query = query.filter(CompanyRecord.company_name.ilike(like))
        if credit_code:
            query = query.filter(CompanyRecord.unified_social_credit_code == credit_code.strip().upper())
        if start_date:
            query = query.filter(CompanyRecord.establishment_date >= start_date)
        if end_date:
            query = query.filter(CompanyRecord.establishment_date <= end_date)
        return query.order_by(CompanyRecord.updated_at.desc()).limit(settings.max_export_rows).all()

    def create_job(
        self,
        *,
        export_type: str,
        requested_by: str,
        keyword: str | None = None,
        credit_code: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        ids: list[int] | None = None,
    ) -> ExportJob:
        job = ExportJob(
            job_uid=make_uid("exp"),
            export_type=export_type,
            file_name="",
            file_path="",
            status="processing",
            requested_by=requested_by,
        )
        self.db.add(job)
        self.db.flush()
        try:
            records = self.query_records(
                keyword=keyword,
                credit_code=credit_code,
                start_date=start_date,
                end_date=end_date,
                ids=ids,
            )
            if export_type == "pdf":
                file_name, file_path = self._build_pdf(job.job_uid, records)
            else:
                file_name, file_path = self._build_xlsx(job.job_uid, records)
            job.file_name = file_name
            job.file_path = file_path
            job.status = "finished"
            job.finished_at = datetime.utcnow()
        except Exception as exc:  # noqa: BLE001
            job.status = "failed"
            job.error_message = str(exc)
            job.finished_at = datetime.utcnow()
            raise
        finally:
            self.db.add(job)
            self.db.flush()
        return job

    def _records_to_rows(self, records: list[CompanyRecord]) -> list[list[Any]]:
        rows: list[list[Any]] = []
        for record in records:
            payload = normalize_payload({
                "company_name": record.company_name,
                "unified_social_credit_code": record.unified_social_credit_code,
                "legal_representative": record.legal_representative,
                "registered_capital": record.registered_capital,
                "establishment_date": record.establishment_date,
                "registered_address": record.registered_address,
                "business_scope": record.business_scope,
            })
            rows.append(
                [
                    payload.get("company_name") or record.company_name,
                    payload.get("unified_social_credit_code") or "",
                    payload.get("legal_representative") or "",
                    payload.get("registered_capital") or "",
                    payload.get("establishment_date") or "",
                    payload.get("registered_address") or "",
                    payload.get("business_scope") or "",
                    record.source_site or SAMPLE_SITE_NAME,
                    record.source_url,
                    record.source_task_uid,
                    record.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
                ]
            )
        return rows

    def _build_xlsx(self, job_uid: str, records: list[CompanyRecord]) -> tuple[str, str]:
        file_name = f"enterprise_report_{job_uid}.xlsx"
        file_path = settings.export_dir / file_name
        wb = Workbook()
        ws = wb.active
        ws.title = "企业核查报告"
        ws.append(EXPORT_HEADERS)
        header_fill = PatternFill("solid", fgColor="1F4E78")
        header_font = Font(color="FFFFFF", bold=True)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
        for row in self._records_to_rows(records):
            ws.append(row)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        widths = [24, 24, 18, 14, 14, 30, 40, 16, 24, 20, 20]
        for idx, width in enumerate(widths, start=1):
            ws.column_dimensions[chr(64 + idx)].width = width
        wb.save(file_path)
        return file_name, str(file_path)

    def _build_pdf(self, job_uid: str, records: list[CompanyRecord]) -> tuple[str, str]:
        file_name = f"enterprise_report_{job_uid}.pdf"
        file_path = settings.export_dir / file_name
        try:
            pdfmetrics.registerFont(UnicodeCIDFont(PDF_FONT_NAME))
        except Exception:
            pass
        doc = SimpleDocTemplate(str(file_path), pagesize=A4, title=settings.report_title)
        styles = getSampleStyleSheet()
        styles["Title"].fontName = PDF_FONT_NAME
        styles["Normal"].fontName = PDF_FONT_NAME
        story = [Paragraph(settings.report_title, styles["Title"]), Spacer(1, 12)]
        story.append(Paragraph(f"导出时间：{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]))
        story.append(Spacer(1, 12))
        data = [EXPORT_HEADERS]
        data.extend(self._records_to_rows(records))
        table = Table(data, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, -1), PDF_FONT_NAME),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
        doc.build(story)
        return file_name, str(file_path)
