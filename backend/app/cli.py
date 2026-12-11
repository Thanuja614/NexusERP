"""NexusERP management CLI for database seeding, integrity audits, SLA sweeps, and OpenAPI export."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sqlalchemy import func, select

from app.db.base import Base
from app.db.seed_full import seed_full_demo_enterprise
from app.db.session import db_transaction, engine
from app.main import create_app
from app.modules.finance.models import JournalEntry, JournalEntryLine


def cmd_init_db() -> None:
    Base.metadata.create_all(bind=engine)
    print("Database tables verified/created.")


def cmd_seed_demo() -> None:
    Base.metadata.create_all(bind=engine)
    with db_transaction() as db:
        res = seed_full_demo_enterprise(db)
        print(json.dumps(res, indent=2))


def cmd_check_ledger_integrity() -> int:
    """Verify every posted journal entry across all organizations satisfies SUM(debit) == SUM(credit)."""
    with db_transaction() as db:
        rows = db.execute(
            select(
                JournalEntry.entry_number,
                func.coalesce(func.sum(JournalEntryLine.debit), 0).label("dr"),
                func.coalesce(func.sum(JournalEntryLine.credit), 0).label("cr"),
            )
            .join(JournalEntryLine, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .where(JournalEntry.status.in_(["POSTED", "REVERSED"]))
            .group_by(JournalEntry.id, JournalEntry.entry_number)
        ).all()
        imbalanced = [r.entry_number for r in rows if r.dr != r.cr]
        if imbalanced:
            print(f"ERROR: Imbalanced journals detected: {imbalanced}")
            return 1
        print(f"OK: Verified {len(rows)} posted journal entries; all balanced.")
        return 0


def cmd_export_openapi(out_path: str) -> None:
    app = create_app()
    schema = app.openapi()
    Path(out_path).write_text(json.dumps(schema, indent=2), encoding="utf-8")
    print(f"OpenAPI schema exported to {out_path} ({len(schema.get('paths', {}))} paths).")


def main() -> int:
    parser = argparse.ArgumentParser(description="NexusERP Administrative CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db")
    sub.add_parser("seed-demo")
    sub.add_parser("check-ledger")
    exp = sub.add_parser("export-openapi")
    exp.add_argument("--out", default="openapi.json")

    args = parser.parse_args()
    if args.command == "init-db":
        cmd_init_db()
        return 0
    if args.command == "seed-demo":
        cmd_seed_demo()
        return 0
    if args.command == "check-ledger":
        return cmd_check_ledger_integrity()
    if args.command == "export-openapi":
        cmd_export_openapi(args.out)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
