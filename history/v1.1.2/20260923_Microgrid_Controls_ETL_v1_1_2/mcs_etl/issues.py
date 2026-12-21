from __future__ import annotations
from dataclasses import dataclass, asdict

@dataclass
class Issue:
    severity: str
    code: str
    message: str
    source_sheet: str = ""
    source_row: str = ""
    source_key: str = ""
    status: str = "Open"

class Issues:
    def __init__(self):
        self.items: list[Issue] = []

    def add(self, severity, code, message, source_sheet="", source_row="", source_key=""):
        self.items.append(Issue(severity, code, message, str(source_sheet), str(source_row), str(source_key)))

    def rows(self):
        return [asdict(x) for x in self.items]

    def error_count(self):
        return sum(1 for x in self.items if x.severity.upper() == "ERROR")
