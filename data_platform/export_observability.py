"""Read-only, sanitized exporter for Data Platform observability metadata.

Reads `pipeline_runs` from the local SQLite analytical warehouse in strict
read-only mode (`?mode=ro`) and exports a sanitized JSON artifact consumed by
the Next.js `/data-platform` observability dashboard.

Never connects to operational PostgreSQL.
Never modifies the warehouse.
Never exports raw business records, SQL queries, or secrets.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import datetime, timezone
from typing import Any

DEFAULT_WAREHOUSE = pathlib.Path("data_platform/warehouse/siteledger_analytics.db")
DEFAULT_OUTPUT = pathlib.Path("dashboard/src/data/observability_snapshot.json")

# Authoritative static check category counts derived from data_platform/quality.py
# (individual per-check pass rows are not persisted in pipeline_runs).
CHECK_CATEGORIES = [
    {"key": "core_non_empty", "label_en": "Core Non-Empty Tables", "label_ar": "الجداول الأساسية غير فارغة", "expected_count": 9},
    {"key": "keys_and_nulls", "label_en": "Primary & Business Key Integrity", "label_ar": "سلامة المفاتيح الأساسية والتجارية", "expected_count": 28},
    {"key": "referential_integrity", "label_en": "Referential Integrity (FK)", "label_ar": "سلامة العلاقات المرجعية", "expected_count": 13},
    {"key": "reconciliation", "label_en": "Source-to-Gold Reconciliation", "label_ar": "مطابقة المصدر مع طبقة Gold", "expected_count": 1},
    {"key": "freshness", "label_en": "Data Freshness", "label_ar": "حداثة البيانات", "expected_count": 1},
    {"key": "sanity", "label_en": "Journal Balance & Procurement Sanity", "label_ar": "توازن القيود وصحة المشتريات", "expected_count": 2},
]


def _duration_ms(started_at: str | None, finished_at: str | None) -> float | None:
    if not started_at or not finished_at:
        return None
    try:
        s = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        f = datetime.fromisoformat(finished_at.replace("Z", "+00:00"))
        return round(max(0.0, (f - s).total_seconds() * 1000.0), 1)
    except Exception:
        return None


def _sanitize_error(err: str | None) -> str | None:
    if not err:
        return None
    text = str(err).strip()
    if not text:
        return None
    # Strip any connection URL credentials if ever present.
    if "://" in text and "@" in text:
        return "[Redacted error containing connection URI]"
    return text[:240]


def export_observability(
    warehouse_path: pathlib.Path = DEFAULT_WAREHOUSE,
    output_path: pathlib.Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    if not warehouse_path.is_file():
        raise FileNotFoundError(f"Warehouse not found: {warehouse_path}")

    con = sqlite3.connect(f"file:{warehouse_path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = [
            dict(r)
            for r in con.execute(
                "SELECT run_id, started_at, finished_at, mode, company_filter, "
                "status, dq_passed, row_counts_json, error_message "
                "FROM pipeline_runs ORDER BY started_at DESC"
            )
        ]
    finally:
        con.close()

    runs: list[dict[str, Any]] = []
    latest_bronze_counts: dict[str, int] = {}
    latest_bronze_run_id: str | None = None
    latest_dq_summary: dict[str, Any] | None = None
    latest_silver_counts: dict[str, int] = {}
    latest_gold_counts: dict[str, int] = {}
    latest_rejected_count = 0

    for row in rows:
        rc = json.loads(row["row_counts_json"] or "{}")
        bronze = rc.get("bronze") or {}
        silver = rc.get("silver") or {}
        gold = rc.get("gold") or {}
        rejected_count = int(rc.get("rejected_count") or 0)
        dq = rc.get("dq_summary")

        if bronze and not latest_bronze_counts:
            latest_bronze_counts = {str(k): int(v) for k, v in bronze.items()}
            latest_bronze_run_id = row["run_id"]
        if silver and not latest_silver_counts:
            latest_silver_counts = {str(k): int(v) for k, v in silver.items()}
        if gold and not latest_gold_counts:
            latest_gold_counts = {str(k): int(v) for k, v in gold.items()}
            latest_rejected_count = rejected_count
        if isinstance(dq, dict) and latest_dq_summary is None:
            recon = dq.get("reconciliation") or {}
            fresh = dq.get("freshness") or {}
            latest_dq_summary = {
                "run_id": row["run_id"],
                "ok": bool(dq.get("ok")),
                "total_checks": int(dq.get("total_checks") or 0),
                "passed_checks": int(dq.get("passed_checks") or 0),
                "failed_checks": int(dq.get("failed_checks") or 0),
                "errors": [
                    _sanitize_error(e) for e in (dq.get("errors") or []) if e
                ],
                "reconciliation": {
                    "ok": bool(recon.get("ok")),
                    "tolerance": str(recon.get("tolerance") or "0.01"),
                    "procurement": recon.get("details", {}).get("procurement", []),
                    "inventory": recon.get("details", {}).get("inventory", []),
                    "finance": recon.get("details", {}).get("finance", []),
                    "mismatches": recon.get("mismatches", []),
                },
                "freshness": {
                    "ok": bool(fresh.get("ok")),
                    "max_age_hours": fresh.get("max_age_hours"),
                    "latest_successful_run_at": fresh.get("latest_successful_run_at"),
                    "latest_run_age_hours": fresh.get("latest_run_age_hours"),
                    "oldest_bronze_age_hours": fresh.get("oldest_bronze_age_hours"),
                    "missing_bronze_files": fresh.get("missing_bronze_files", []),
                },
            }

        runs.append(
            {
                "run_id": row["run_id"],
                "started_at": row["started_at"],
                "finished_at": row["finished_at"],
                "duration_ms": _duration_ms(row["started_at"], row["finished_at"]),
                "mode": row["mode"],
                "company_filter": row["company_filter"],
                "status": row["status"],
                "dq_passed": None if row["dq_passed"] is None else bool(row["dq_passed"]),
                "bronze_dataset_count": len(bronze),
                "silver_table_count": len(silver),
                "gold_table_count": len(gold),
                "rejected_count": rejected_count,
                "error_message": _sanitize_error(row["error_message"]),
                "has_dq_summary": isinstance(dq, dict),
            }
        )

    payload: dict[str, Any] = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "refresh_mode": "periodic_snapshot",
        "source": "data_platform/warehouse/siteledger_analytics.db (read-only export)",
        "individual_checks_persisted": False,
        "summary": {
            "total_runs": len(runs),
            "successful_runs": sum(1 for r in runs if r["status"] == "success"),
            "failed_runs": sum(1 for r in runs if r["status"] == "failed"),
            "latest_run": runs[0] if runs else None,
            "last_successful_run": next((r for r in runs if r["status"] == "success"), None),
        },
        "medallion": {
            "bronze": {
                "source_run_id": latest_bronze_run_id,
                "dataset_count": len(latest_bronze_counts),
                "total_rows": sum(latest_bronze_counts.values()),
                "datasets": latest_bronze_counts,
            },
            "silver": {
                "table_count": len(latest_silver_counts),
                "total_rows": sum(latest_silver_counts.values()),
                "rejected_count": latest_rejected_count,
                "tables": latest_silver_counts,
            },
            "gold": {
                "dimension_count": sum(1 for k in latest_gold_counts if k.startswith("dim_")),
                "fact_count": sum(1 for k in latest_gold_counts if k.startswith("fact_")),
                "table_count": len(latest_gold_counts),
                "total_rows": sum(latest_gold_counts.values()),
                "tables": latest_gold_counts,
            },
        },
        "dq_categories": CHECK_CATEGORIES,
        "latest_dq": latest_dq_summary,
        "execution_config": {
            "execution_mode": "batch",
            "incremental_supported": False,
            "cdc_supported": False,
            "ci_mode": "synthetic_tests_only",
            "default_timeout_seconds": 300,
            "default_max_retries": 1,
            "stale_lock_seconds": 3600,
            "automated_test_count": 26,
        },
        "runs": runs,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    data = export_observability()
    print(
        f"Exported {data['summary']['total_runs']} runs to {DEFAULT_OUTPUT} "
        f"(Bronze={data['medallion']['bronze']['dataset_count']}, "
        f"Silver={data['medallion']['silver']['table_count']}, "
        f"Gold={data['medallion']['gold']['table_count']})"
    )
