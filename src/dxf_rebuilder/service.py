from __future__ import annotations

from pathlib import Path

from .cleanup import apply_cleanup
from .models import CleanupOptions, RebuildReport
from .rebuild_engine import rebuild_document


def rebuild_dxf(
    source: Path,
    target: Path,
    *,
    target_version: str = "R12",
    cleanup: CleanupOptions | None = None,
) -> RebuildReport:
    source = Path(source)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)

    report = RebuildReport(
        source=str(source),
        target=str(target),
        target_version=target_version,
    )

    try:
        doc = rebuild_document(source, target_version, report)
    except Exception as exc:
        report.errors.append(f"Rebuild failed: {exc}")
        return report

    options = cleanup or CleanupOptions()
    try:
        apply_cleanup(doc, options, report)
    except Exception as exc:
        report.warnings.append(f"Cleanup failed: {exc}")

    try:
        doc.saveas(str(target))
    except Exception as exc:
        report.errors.append(f"Save failed: {exc}")

    return report
