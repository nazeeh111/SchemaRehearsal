# SPDX-License-Identifier: MIT
"""Load an inventory CSV export into SQLite and rehearse two migrations.

Writes a sample SKU export (unit price in cents, quantity on hand), loads
it into SQLite, and defines stock-report read and delivery-update checks.
Rehearses two candidate migrations on disposable copies with
schema-rehearsal check --explain: one dividing integer prices by 100
(succeeds in SQLite but silently alters report totals) and one adding a
reorder_level column with a default. Reads each report.json back to print
exit codes, statuses, and row differences, and hashes the source database
before and after to verify it stays untouched.

Run from the repository root after installing the package:
    python examples/csv_inventory_migration_rehearsal.py [OUTPUT_DIR]
"""

import csv
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

EXPORT_ROWS = [
    ("SKU-1001", "M3 hex bolt 10 mm", "12", "840"),
    ("SKU-1002", "M3 nylon lock nut", "7", "1250"),
    ("SKU-1003", "M4 washer", "3", "60"),
    ("SKU-1004", "608ZZ bearing", "185", "42"),
    ("SKU-1005", "GT2 belt 1 m", "640", "9"),
    ("SKU-1006", "NEMA 17 stepper", "1499", "15"),
]

MIGRATIONS = {
    "cents_to_dollars": (
        "UPDATE inventory SET unit_price = unit_price / 100;\n"
    ),
    "add_reorder_level": (
        "ALTER TABLE inventory ADD COLUMN reorder_level INTEGER NOT NULL DEFAULT 20;\n"
    ),
}

SUITE = {
    "format": "schema-rehearsal/v1",
    "scenarios": [
        {
            "name": "Stock report reads the inventory",
            "steps": [],
            "observations": [
                {
                    "name": "SKU list with unit prices",
                    "sql": "SELECT sku, unit_price FROM inventory ORDER BY sku",
                },
                {
                    "name": "Total inventory value in cents",
                    "sql": "SELECT SUM(unit_price * quantity) FROM inventory",
                },
                {
                    "name": "SKUs at or below the reorder point",
                    "sql": "SELECT sku FROM inventory WHERE quantity <= 20 ORDER BY sku",
                },
            ],
        },
        {
            "name": "Receiving a delivery updates one SKU",
            "steps": [
                {
                    "sql": "UPDATE inventory SET quantity = quantity + ? WHERE sku = ?",
                    "parameters": [50, "SKU-1004"],
                }
            ],
            "observations": [
                {
                    "name": "Quantity on hand after delivery",
                    "sql": "SELECT sku, quantity FROM inventory ORDER BY sku",
                },
                {
                    "name": "Total inventory value in cents",
                    "sql": "SELECT SUM(unit_price * quantity) FROM inventory",
                },
            ],
        },
    ],
}


def write_export(path):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["sku", "name", "unit_price_cents", "quantity"])
        writer.writerows(EXPORT_ROWS)


def load_export(csv_path, db_path):
    with csv_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    with closing(sqlite3.connect(db_path)) as db:
        db.execute(
            "CREATE TABLE inventory ("
            "sku TEXT PRIMARY KEY, name TEXT NOT NULL, "
            "unit_price INTEGER NOT NULL, quantity INTEGER NOT NULL)"
        )
        db.executemany(
            "INSERT INTO inventory VALUES (?, ?, ?, ?)",
            [
                (r["sku"], r["name"], int(r["unit_price_cents"]), int(r["quantity"]))
                for r in rows
            ],
        )
        db.commit()
    return len(rows)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rehearse(root, db_path, suite_path, name):
    migration = root / f"{name}.sql"
    migration.write_text(MIGRATIONS[name], encoding="utf-8")
    output = root / f"report-{name}"
    result = subprocess.run(
        [
            sys.executable, "-m", "schema_rehearsal", "check", "--explain",
            "--database", str(db_path), "--suite", str(suite_path),
            "--migration", str(migration), "--output", str(output),
        ],
        text=True, capture_output=True, check=False,
    )
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    return result.returncode, report


def describe(name, code, report):
    print(f"{name}: exit {code}, status {report['status']}")
    for scenario in report["scenarios"]:
        for obs in scenario["observations"]:
            state = "equal" if obs["equal"] else "differs"
            line = (
                f"  {scenario['name']} / {obs['name']}: {state}, "
                f"rows {obs['before_rows']} -> {obs['after_rows']}"
            )
            diff = obs.get("difference")
            if diff and diff["kind"] == "cell":
                line += (
                    f", first difference at row {diff['row']} column {diff['column']}"
                    f" ({diff['before_type']} -> {diff['after_type']})"
                )
            elif diff:
                line += f", difference {diff['kind']}"
            print(line)
    checks = report["database_checks"]
    print(
        "  integrity_check ok before/after: "
        f"{checks['before']['integrity_ok']}/{checks['after']['integrity_ok']}, "
        "foreign_key_check ok before/after: "
        f"{checks['before']['foreign_keys_ok']}/{checks['after']['foreign_keys_ok']}"
    )


def main():
    if len(sys.argv) > 2:
        raise SystemExit("usage: csv_inventory_migration_rehearsal.py [OUTPUT_DIR]")
    if len(sys.argv) == 2:
        root = Path(sys.argv[1]).resolve()
        root.mkdir(parents=False, exist_ok=False)
        holder = None
    else:
        holder = tempfile.TemporaryDirectory(prefix="inventory-rehearsal-")
        root = Path(holder.name)

    export = root / "inventory_export.csv"
    write_export(export)
    db_path = root / "inventory.sqlite"
    count = load_export(export, db_path)
    suite_path = root / "suite.json"
    suite_path.write_text(json.dumps(SUITE, indent=2) + "\n", encoding="utf-8")
    before = sha256(db_path)
    print(f"inventory_export.csv: {count} SKUs loaded into inventory.sqlite")

    results = {}
    for name in MIGRATIONS:
        code, report = rehearse(root, db_path, suite_path, name)
        results[name] = (code, report["status"])
        describe(name, code, report)

    after = sha256(db_path)
    print(f"source database unchanged: {before == after}")
    expected = {"cents_to_dollars": (1, "changed"), "add_reorder_level": (0, "matched")}
    if results != expected or before != after:
        raise SystemExit(f"unexpected rehearsal results: {results}")
    if holder is not None:
        holder.cleanup()


if __name__ == "__main__":
    main()
