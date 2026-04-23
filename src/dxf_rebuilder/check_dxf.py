from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from ezdxf import recover


SPECIAL_BLOCK_PREFIXES = ("_", "*")


def _safe_str(value: Any) -> str:
    try:
        return str(value)
    except Exception:
        return "<unprintable>"


def _file_info(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else None,
        "size_kb": round(path.stat().st_size / 1024, 2) if path.exists() else None,
    }


def _count_entities(container) -> Counter:
    counts: Counter = Counter()
    try:
        for entity in container:
            counts[entity.dxftype()] += 1
    except Exception:
        pass
    return counts


def _list_block_names(doc) -> list[str]:
    names = []
    try:
        for block in doc.blocks:
            names.append(block.name)
    except Exception:
        pass
    return sorted(names)


def _special_blocks(block_names: list[str]) -> list[str]:
    return [name for name in block_names if name.startswith(SPECIAL_BLOCK_PREFIXES)]


def _list_layout_names(doc) -> list[str]:
    names = []
    try:
        for layout in doc.layouts:
            names.append(layout.name)
    except Exception:
        pass
    return names


def _used_block_names(doc) -> set[str]:
    used: set[str] = set()

    def scan(container):
        try:
            for entity in container:
                if entity.dxftype() == "INSERT":
                    try:
                        used.add(entity.dxf.name)
                    except Exception:
                        pass
        except Exception:
            pass

    try:
        scan(doc.modelspace())
    except Exception:
        pass
    try:
        for layout in doc.layouts:
            scan(layout)
    except Exception:
        pass
    try:
        for block in doc.blocks:
            scan(block)
    except Exception:
        pass

    return used


def _used_layers(doc) -> set[str]:
    layers: set[str] = set()
    try:
        for layout in doc.layouts:
            for entity in layout:
                try:
                    layer = entity.dxf.get("layer", None)
                    if layer:
                        layers.add(layer)
                except Exception:
                    pass
    except Exception:
        pass

    try:
        for block in doc.blocks:
            for entity in block:
                try:
                    layer = entity.dxf.get("layer", None)
                    if layer:
                        layers.add(layer)
                except Exception:
                    pass
    except Exception:
        pass

    return layers


def _header_info(doc) -> dict[str, Any]:
    header = {}
    for key in ("$EXTMIN", "$EXTMAX", "$LIMMIN", "$LIMMAX", "$INSBASE", "$INSUNITS"):
        try:
            header[key] = _safe_str(doc.header.get(key))
        except Exception:
            header[key] = None
    return header


def _scan_references(doc) -> dict[str, Any]:
    block_names = set(_list_block_names(doc))
    used_blocks = _used_block_names(doc)
    unresolved_inserts = sorted(name for name in used_blocks if name not in block_names)

    try:
        layer_names = {layer.dxf.name for layer in doc.layers}
    except Exception:
        layer_names = set()

    used_layer_names = _used_layers(doc)
    unresolved_layers = sorted(name for name in used_layer_names if name not in layer_names)

    return {
        "used_blocks": sorted(used_blocks),
        "unresolved_inserts": unresolved_inserts,
        "unresolved_layers": unresolved_layers,
    }


def _audit_doc(doc) -> dict[str, Any]:
    result = {"errors": [], "fixes": []}
    try:
        auditor = doc.audit()
        try:
            result["errors"] = [_safe_str(e) for e in getattr(auditor, "errors", [])]
        except Exception:
            pass
        try:
            result["fixes"] = [_safe_str(f) for f in getattr(auditor, "fixes", [])]
        except Exception:
            pass
    except Exception as exc:
        result["errors"] = [f"audit() failed: {exc}"]
    return result


def analyze(path: Path) -> dict[str, Any]:
    report: dict[str, Any] = {
        "file": _file_info(path),
        "load": {},
        "header": {},
        "layouts": [],
        "layers": {},
        "blocks": {},
        "modelspace": {},
        "references": {},
        "audit": {},
        "risk_flags": [],
        "summary": {},
    }

    try:
        doc, _ = recover.readfile(str(path))
        report["load"] = {
            "ok": True,
            "dxfversion": _safe_str(getattr(doc, "dxfversion", "")),
            "encoding": _safe_str(getattr(doc, "encoding", "")),
        }
    except Exception as exc:
        report["load"] = {"ok": False, "error": _safe_str(exc)}
        report["risk_flags"].append("The file could not be loaded with recover.readfile().")
        return report

    report["header"] = _header_info(doc)
    report["layouts"] = _list_layout_names(doc)

    model_counts = _count_entities(doc.modelspace())
    report["modelspace"] = {
        "entity_counts": dict(model_counts),
        "total_entities": int(sum(model_counts.values())),
    }

    try:
        layer_names = sorted(layer.dxf.name for layer in doc.layers)
    except Exception:
        layer_names = []

    report["layers"] = {
        "count": len(layer_names),
        "names": layer_names,
        "used_count": len(_used_layers(doc)),
    }

    block_names = _list_block_names(doc)
    block_entity_counts = {}
    try:
        for block in doc.blocks:
            try:
                block_entity_counts[block.name] = int(sum(_count_entities(block).values()))
            except Exception:
                block_entity_counts[block.name] = None
    except Exception:
        pass

    report["blocks"] = {
        "count": len(block_names),
        "names": block_names,
        "special_blocks": _special_blocks(block_names),
        "entity_counts": block_entity_counts,
    }

    report["references"] = _scan_references(doc)
    report["audit"] = _audit_doc(doc)

    if report["references"]["unresolved_inserts"]:
        report["risk_flags"].append("Some INSERT entities reference missing blocks.")
    if report["references"]["unresolved_layers"]:
        report["risk_flags"].append("Some entities reference missing layers.")
    if report["audit"]["errors"]:
        report["risk_flags"].append("ezdxf audit still reports errors.")
    if report["blocks"]["special_blocks"]:
        report["risk_flags"].append("Special Autodesk/QCAD blocks are present; this is often normal.")

    report["summary"] = {
        "healthy_load": bool(report["load"].get("ok")),
        "audit_error_count": len(report["audit"]["errors"]),
        "audit_fix_count": len(report["audit"]["fixes"]),
        "unresolved_insert_count": len(report["references"]["unresolved_inserts"]),
        "unresolved_layer_count": len(report["references"]["unresolved_layers"]),
        "special_block_count": len(report["blocks"]["special_blocks"]),
        "modelspace_entity_count": report["modelspace"]["total_entities"],
    }
    return report


def _compare_reports(original: dict[str, Any], rebuilt: dict[str, Any]) -> dict[str, Any]:
    return {
        "original_size_kb": original["file"]["size_kb"],
        "rebuilt_size_kb": rebuilt["file"]["size_kb"],
        "size_delta_kb": None if original["file"]["size_kb"] is None or rebuilt["file"]["size_kb"] is None else round(rebuilt["file"]["size_kb"] - original["file"]["size_kb"], 2),
        "original_entities": original["summary"].get("modelspace_entity_count"),
        "rebuilt_entities": rebuilt["summary"].get("modelspace_entity_count"),
        "original_audit_errors": original["summary"].get("audit_error_count"),
        "rebuilt_audit_errors": rebuilt["summary"].get("audit_error_count"),
        "original_unresolved_inserts": original["summary"].get("unresolved_insert_count"),
        "rebuilt_unresolved_inserts": rebuilt["summary"].get("unresolved_insert_count"),
        "original_unresolved_layers": original["summary"].get("unresolved_layer_count"),
        "rebuilt_unresolved_layers": rebuilt["summary"].get("unresolved_layer_count"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze a rebuilt DXF and optionally compare it with the source.")
    parser.add_argument("rebuilt", help="Rebuilt DXF to analyze")
    parser.add_argument("--original", help="Original DXF to compare", default=None)
    parser.add_argument("--out", help="Write JSON report to this file", default=None)
    args = parser.parse_args()

    rebuilt_report = analyze(Path(args.rebuilt))
    result: dict[str, Any] = {"rebuilt": rebuilt_report}

    if args.original:
        original_report = analyze(Path(args.original))
        result["original"] = original_report
        result["comparison"] = _compare_reports(original_report, rebuilt_report)

    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
