from __future__ import annotations
from pathlib import Path
import csv, hashlib, json, re, uuid

NAMESPACE = uuid.UUID("d4131b22-a8db-4a47-87f2-b3e14b64af2d")

def text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return str(v)

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def stable_uuid(*parts: str) -> str:
    return str(uuid.uuid5(NAMESPACE, "|".join(parts)))

def norm_token(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", text(value).upper()).strip("_") or "UNSPECIFIED"

def explicit_ids(value: str, pattern: str) -> set[str]:
    return {x.upper() for x in re.findall(pattern, text(value), flags=re.I)}

def expand_ids(value: str, prefix: str, width: int) -> set[str]:
    """Expand explicit IDs and simple ranges such as CFG-01–CFG-30 or CFG-01–30."""
    s = text(value).replace("–", "-").replace("—", "-")
    p = re.escape(prefix)
    found = set(re.findall(rf"{p}\d{{{width}}}", s, flags=re.I))
    for m in re.finditer(rf"{p}(\d{{{width}}})\s*-\s*(?:{p})?(\d{{{width}}})", s, flags=re.I):
        a, b = int(m.group(1)), int(m.group(2))
        if b >= a and b - a <= 5000:
            for n in range(a, b + 1):
                found.add(f"{prefix}{n:0{width}d}")
    return {x.upper() for x in found}

def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = []
        for r in rows:
            for k in r:
                if k not in fields:
                    fields.append(k)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
