"""Tests for ci.nfr_id_check.scan."""

from pathlib import Path

from ci.nfr_id_check import IdCheckReport, scan

FIX = Path(__file__).parent / "fixtures"
CATALOG_ROOT = Path(__file__).resolve().parent.parent


def test_scan_reports_unknown_ids():
    report: IdCheckReport = scan(
        catalog_root=CATALOG_ROOT, solutions_root=FIX / "solutions"
    )
    assert "NFR-PERF-014" in report.found
    assert "NFR-DOES-NOT-EXIST-001" in report.unresolved


def test_scan_returns_zero_when_all_ids_resolve(tmp_path: Path):
    s = tmp_path / "ok.md"
    s.write_text("---\nnfrs: [NFR-PERF-014]\n---\n# x\n", encoding="utf-8")
    report = scan(catalog_root=CATALOG_ROOT, solutions_root=tmp_path)
    assert report.unresolved == set()
