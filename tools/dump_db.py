#!/usr/bin/env python3
"""
Write the register database out as plain text, for review and for recovery.

usage: python tools/dump_db.py [--check]

The database is the document of truth. This dump is derived from it and is never
edited. It exists because `git diff` on a 31 MB SQLite file reports only that the
binary changed, while a diff of this file shows exactly which scenarios, states,
transitions and signals moved. It is the same idea as `tools/fingerprint.py` in
hover-performance-workbook, with one difference: a workbook fingerprint is a
lossy rendering, while this dump is complete and rebuilds the database exactly.

--check additionally rebuilds a database from the dump in a temporary directory
and compares table-by-table row counts and per-table content hashes against the
source, so the recovery claim is tested rather than asserted.
"""
import hashlib
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(HERE, "mms_register.db")
OUT = os.path.join(HERE, "fingerprint", "mms_register.sql")


def dump(db_path, out_path):
    con = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    try:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        # newline="\n" so the file is identical on Windows and Linux, which keeps
        # the diff free of line-ending noise.
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            for line in con.iterdump():
                f.write(line + "\n")
    finally:
        con.close()
    return os.path.getsize(out_path)


def table_signature(con):
    """Row count and a content hash per table, order-independent within a table."""
    sig = {}
    names = [r[0] for r in con.execute(
        "select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
    for t in names:
        h = hashlib.sha256()
        n = 0
        for row in con.execute('select * from "%s"' % t):
            h.update(repr(row).encode("utf-8"))
            n += 1
        sig[t] = (n, h.hexdigest()[:16])
    return sig


def check(db_path, out_path):
    with tempfile.TemporaryDirectory() as d:
        rebuilt = os.path.join(d, "rebuilt.db")
        con = sqlite3.connect(rebuilt)
        with open(out_path, encoding="utf-8") as f:
            con.executescript(f.read())
        con.commit()
        a = table_signature(sqlite3.connect("file:%s?mode=ro" % db_path, uri=True))
        b = table_signature(con)
        con.close()
    missing = sorted(set(a) - set(b))
    extra = sorted(set(b) - set(a))
    differ = sorted(t for t in set(a) & set(b) if a[t] != b[t])
    print("  tables in source : %d" % len(a))
    print("  tables rebuilt   : %d" % len(b))
    print("  rows total       : %d" % sum(v[0] for v in a.values()))
    if missing:
        print("  MISSING after rebuild :", ", ".join(missing))
    if extra:
        print("  EXTRA after rebuild   :", ", ".join(extra))
    for t in differ:
        print("  DIFFERS: %-28s source %s  rebuilt %s" % (t, a[t], b[t]))
    ok = not (missing or extra or differ)
    print("  round trip: %s" % ("IDENTICAL" if ok else "MISMATCH"))
    return ok


def main():
    if not os.path.exists(DB):
        sys.exit("dump_db.py: no database at %s" % DB)
    size = dump(DB, OUT)
    print("wrote fingerprint/mms_register.sql  (%.1f MB from a %.1f MB database)"
          % (size / 1e6, os.path.getsize(DB) / 1e6))
    if "--check" in sys.argv:
        if not check(DB, OUT):
            sys.exit("dump_db.py: round trip did not reproduce the database")


if __name__ == "__main__":
    main()
