from __future__ import annotations

from ezdxf import blkrefs

from .models import CleanupOptions, RebuildReport


def _iter_all_entities(doc):
    try:
        for layout in doc.layouts:
            for entity in layout:
                yield entity
    except Exception:
        pass

    try:
        for block in doc.blocks:
            for entity in block:
                yield entity
    except Exception:
        pass


def collect_used_layers(doc) -> set[str]:
    used = {"0", "DEFPOINTS", "Defpoints"}
    for entity in _iter_all_entities(doc):
        try:
            layer = entity.dxf.get("layer", None)
            if layer:
                used.add(layer)
                used.add(str(layer).upper())
        except Exception:
            continue
    return used


def _used_linetypes(doc) -> set[str]:
    used = {"BYLAYER", "BYBLOCK", "CONTINUOUS"}
    for entity in _iter_all_entities(doc):
        try:
            linetype = entity.dxf.get("linetype", None)
            if linetype:
                used.add(str(linetype).upper())
        except Exception:
            continue
    try:
        for layer in doc.layers:
            linetype = layer.dxf.get("linetype", None)
            if linetype:
                used.add(str(linetype).upper())
    except Exception:
        pass
    return used


def _used_text_styles(doc) -> set[str]:
    used = {"STANDARD"}
    for entity in _iter_all_entities(doc):
        try:
            style = entity.dxf.get("style", None)
            if style:
                used.add(str(style).upper())
        except Exception:
            continue
    return used


def purge_unused_layers(doc, report: RebuildReport) -> None:
    used = collect_used_layers(doc)
    for layer in list(doc.layers):
        name = layer.dxf.name
        if str(name).upper() in ("0", "DEFPOINTS"):
            continue
        if name not in used and str(name).upper() not in used:
            try:
                doc.layers.remove(name)
                report.removed_layers.append(name)
            except Exception as exc:
                report.warnings.append(f"Layer purge failed [{name}]: {exc}")


def recreate_missing_layers(doc, report: RebuildReport) -> None:
    used = collect_used_layers(doc)
    try:
        existing = {layer.dxf.name for layer in doc.layers}
    except Exception:
        existing = set()

    normalized_existing = {name.upper() for name in existing}

    for layer_name in sorted(used):
        if not layer_name:
            continue
        if str(layer_name).upper() in normalized_existing:
            continue
        try:
            doc.layers.add(str(layer_name))
            report.recreated_layers.append(str(layer_name))
            normalized_existing.add(str(layer_name).upper())
        except Exception as exc:
            report.warnings.append(f"Layer recreation failed [{layer_name}]: {exc}")


def purge_unused_blocks(doc, report: RebuildReport) -> None:
    try:
        names = list(blkrefs.find_unreferenced_blocks(doc))
    except Exception as exc:
        report.warnings.append(f"Block reference scan failed: {exc}")
        return
    for name in names:
        try:
            doc.blocks.delete_block(name, safe=True)
            report.removed_blocks.append(name)
        except Exception as exc:
            report.warnings.append(f"Block purge failed [{name}]: {exc}")


def purge_unused_regapps(doc, report: RebuildReport) -> None:
    try:
        appids = [entry.dxf.name for entry in doc.appids]
    except Exception as exc:
        report.warnings.append(f"RegApp scan failed: {exc}")
        return

    used: set[str] = set()
    try:
        entities = list(doc.entitydb.values())
    except Exception:
        entities = list(_iter_all_entities(doc))

    for entity in entities:
        for appid in appids:
            if appid in ("ACAD", "EZDXF"):
                continue
            try:
                if entity.has_xdata(appid):
                    used.add(appid)
            except Exception:
                continue

    for appid in appids:
        if appid in ("ACAD", "EZDXF"):
            continue
        if appid not in used:
            try:
                doc.appids.remove(appid)
                report.removed_regapps.append(appid)
            except Exception as exc:
                report.warnings.append(f"RegApp purge failed [{appid}]: {exc}")


def compact_tables(doc, report: RebuildReport) -> None:
    used_linetypes = _used_linetypes(doc)
    for entry in list(doc.linetypes):
        name = entry.dxf.name
        if str(name).upper() in used_linetypes or str(name).upper() in {"BYLAYER", "BYBLOCK", "CONTINUOUS"}:
            continue
        try:
            doc.linetypes.remove(name)
            report.removed_linetypes.append(name)
        except Exception as exc:
            report.warnings.append(f"Linetype compaction failed [{name}]: {exc}")

    used_styles = _used_text_styles(doc)
    for entry in list(doc.styles):
        name = entry.dxf.name
        if str(name).upper() in used_styles or str(name).upper() == "STANDARD":
            continue
        try:
            doc.styles.remove(name)
            report.removed_text_styles.append(name)
        except Exception as exc:
            report.warnings.append(f"Text style compaction failed [{name}]: {exc}")


def apply_cleanup(doc, options: CleanupOptions, report: RebuildReport) -> None:
    if options.purge_blocks:
        purge_unused_blocks(doc, report)
    if options.purge_layers:
        purge_unused_layers(doc, report)
        recreate_missing_layers(doc, report)
    if options.purge_regapps:
        purge_unused_regapps(doc, report)
    if options.compact_tables:
        compact_tables(doc, report)

    try:
        doc.audit()
    except Exception as exc:
        report.warnings.append(f"Audit after cleanup failed: {exc}")
