"""Step 1 of the loader: read .xlsx files into clean Python dictionaries, one per row."""

import math
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd


@dataclass
class Sheet:
    name: str
    rows: list[dict]  # [{column name: clean value or None}, ...]


def clean_value(value):
    """Turn a pandas / numpy cell into a plain value MongoDB can store (empty cells become None)."""
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        value = value.item()  # numpy number -> Python number
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return int(value) if value.is_integer() else value  # 420.0 is really 420
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def read_workbook(path: Path) -> list[Sheet]:
    """Every sheet of one workbook. The first row holds the column names; empty rows are dropped."""
    sheets = []
    for name, frame in pd.read_excel(path, sheet_name=None, engine="openpyxl").items():
        rows = []
        for raw in frame.to_dict(orient="records"):
            row = {str(column).strip(): clean_value(value) for column, value in raw.items()}
            if any(value is not None for value in row.values()):
                rows.append(row)
        sheets.append(Sheet(name=name, rows=rows))
    return sheets


def read_folder(folder: Path) -> list[Sheet]:
    """Every sheet of every workbook in a folder ("~$" files are Excel's own lock files)."""
    sheets = []
    for path in sorted(folder.glob("*.xlsx")):
        if not path.name.startswith("~$"):
            sheets.extend(read_workbook(path))
    return sheets
