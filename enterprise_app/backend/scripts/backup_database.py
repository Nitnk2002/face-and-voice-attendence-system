"""
Pre-Migration Database Backup Utility (`scripts/backup_database.py`).

Exports all public tables to timestamped JSONL files along with a cryptographic
SHA-256 manifest (`manifest.json`) before running schema migrations.

Usage:
  cd enterprise_app/backend
  python scripts/backup_database.py --out-dir backups
"""
import argparse
import datetime
import decimal
import hashlib
import json
import os
import sys
import uuid
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text
from infrastructure.database import engine


def _json_default(obj: Any) -> Any:
    if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if isinstance(obj, decimal.Decimal):
        return float(obj)
    if isinstance(obj, (bytes, bytearray)):
        return obj.hex()
    return str(obj)


def create_backup(base_dir: str, target_engine=None) -> str:
    eng = target_engine or engine
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_dir = os.path.join(base_dir, f"backup_{ts}")
    os.makedirs(backup_dir, exist_ok=True)

    insp = inspect(eng)
    tables = sorted(insp.get_table_names())

    manifest: dict[str, Any] = {
        "created_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "dialect": eng.dialect.name,
        "tables": {},
    }

    with eng.connect() as conn:
        for table in tables:
            file_path = os.path.join(backup_dir, f"{table}.jsonl")
            hasher = hashlib.sha256()
            row_count = 0

            result = conn.execute(text(f'SELECT * FROM "{table}"'))
            keys = list(result.keys())

            with open(file_path, "wb") as fh:
                for row in result:
                    record = dict(zip(keys, row))
                    line = (json.dumps(record, default=_json_default, sort_keys=True) + "\n").encode("utf-8")
                    fh.write(line)
                    hasher.update(line)
                    row_count += 1

            manifest["tables"][table] = {
                "file": f"{table}.jsonl",
                "rows": row_count,
                "sha256": hasher.hexdigest(),
            }

    manifest_path = os.path.join(backup_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2, sort_keys=True)

    return backup_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a pre-migration database backup.")
    parser.add_argument(
        "--out-dir",
        default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backups"),
        help="Output directory for timestamped backup folders",
    )
    args = parser.parse_args()
    out = create_backup(args.out_dir)
    print(f"[BACKUP OK] Snapshot written to: {out}")


if __name__ == "__main__":
    main()
