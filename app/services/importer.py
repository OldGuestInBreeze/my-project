from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import BinaryIO

from openpyxl import load_workbook


def parse_company_names_from_bytes(content: bytes, filename: str) -> list[str]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return _parse_csv(io.StringIO(content.decode("utf-8-sig", errors="ignore")))
    if suffix in {".xlsx", ".xlsm"}:
        return _parse_xlsx(io.BytesIO(content))
    if suffix == ".txt":
        return _parse_txt(content.decode("utf-8-sig", errors="ignore"))
    raise ValueError("仅支持 xlsx、csv、txt 文件")


def _parse_csv(file_obj: io.StringIO) -> list[str]:
    reader = csv.reader(file_obj)
    names: list[str] = []
    for row in reader:
        if not row:
            continue
        names.extend(_extract_candidates(row))
    return _unique(names)


def _parse_xlsx(file_obj: BinaryIO) -> list[str]:
    workbook = load_workbook(file_obj, read_only=True, data_only=True)
    sheet = workbook.active
    names: list[str] = []
    for row in sheet.iter_rows(values_only=True):
        if not row:
            continue
        names.extend(_extract_candidates([str(cell) for cell in row if cell is not None]))
    workbook.close()
    return _unique(names)


def _parse_txt(text: str) -> list[str]:
    names = [line.strip() for line in text.splitlines() if line.strip()]
    return _unique(names)


def _extract_candidates(row: list[str]) -> list[str]:
    candidates: list[str] = []
    for cell in row:
        value = str(cell).strip()
        if not value:
            continue
        if value.lower() in {"company", "company_name", "企业名称", "name"}:
            continue
        if len(value) <= 200:
            candidates.append(value)
    return candidates


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = item.strip()
        if not cleaned:
            continue
        if cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
    return result
