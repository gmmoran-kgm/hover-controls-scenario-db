from __future__ import annotations
from pathlib import Path
from dataclasses import dataclass
from openpyxl import load_workbook
from .util import text, sha256_file

@dataclass
class SourceRow:
    sheet: str
    row_number: int
    values: dict[str, str]

class WorkbookSource:
    """
    Read-only adapter around openpyxl.

    It never writes to the source workbook.
    It deliberately uses data_only=False so formulas, if present, are preserved as formulas.
    Streaming iteration is used so large worksheets remain practical.
    """
    def __init__(self, path: Path):
        self.path = Path(path)
        self.sha256 = sha256_file(self.path)
        self.wb = load_workbook(self.path, read_only=True, data_only=False)

    def require_sheets(self, names: list[str]) -> list[str]:
        return [name for name in names if name not in self.wb.sheetnames]

    def rows(self, sheet: str, header_row: int) -> tuple[list[str], list[SourceRow]]:
        ws = self.wb[sheet]
        headers_raw = None
        used = None
        out: list[SourceRow] = []
        for rn, values in enumerate(ws.iter_rows(values_only=True), start=1):
            if rn < header_row:
                continue
            if rn == header_row:
                headers_raw = [text(v) for v in values]
                used = [(i, h) for i, h in enumerate(headers_raw) if h != ""]
                continue
            if used is None:
                raise RuntimeError(f"Header row {header_row} was not found in {sheet}")
            vals = {}
            nonblank = False
            for i, h in used:
                v = text(values[i] if i < len(values) else None)
                vals[h] = v
                nonblank = nonblank or (v != "")
            if nonblank:
                out.append(SourceRow(sheet, rn, vals))
        return [h for _, h in (used or [])], out

    def raw_range_rows(self, sheet: str, columns: list[str]) -> list[dict]:
        # This ETL uses contiguous A:H sectioned reference tabs.
        expected = [chr(ord('A') + i) for i in range(len(columns))]
        if columns != expected:
            raise ValueError("raw_range_rows currently expects contiguous columns starting at A")
        ws = self.wb[sheet]
        result = []
        for rn, values in enumerate(ws.iter_rows(min_col=1, max_col=len(columns), values_only=True), start=1):
            row = {"__source_row": str(rn)}
            nonblank = False
            for i, col in enumerate(columns):
                v = text(values[i] if i < len(values) else None)
                row[col] = v
                nonblank = nonblank or (v != "")
            if nonblank:
                result.append(row)
        return result
