from __future__ import annotations

import math
from pathlib import Path

import ezdxf
from ezdxf import recover

from .models import RebuildReport

try:
    from ezdxf.addons.importer import Importer
except Exception:
    Importer = None


def _safe_get(entity, key: str, default=None):
    try:
        return entity.dxf.get(key, default)
    except Exception:
        return default


def _bbox_from_container(container):
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []

    for entity in container:
        dxftype = entity.dxftype()
        try:
            if dxftype == "INSERT":
                x, y, z = entity.dxf.insert
                xs.append(x); ys.append(y); zs.append(z)
            elif dxftype == "CIRCLE":
                cx, cy, cz = entity.dxf.center
                radius = float(entity.dxf.radius)
                xs += [cx - radius, cx + radius]
                ys += [cy - radius, cy + radius]
                zs += [cz, cz]
            elif dxftype == "ARC":
                cx, cy, cz = entity.dxf.center
                radius = float(entity.dxf.radius)
                xs += [cx - radius, cx + radius]
                ys += [cy - radius, cy + radius]
                zs += [cz, cz]
            elif dxftype == "LINE":
                x1, y1, z1 = entity.dxf.start
                x2, y2, z2 = entity.dxf.end
                xs += [x1, x2]
                ys += [y1, y2]
                zs += [z1, z2]
            elif dxftype == "POINT":
                x, y, z = entity.dxf.location
                xs.append(x); ys.append(y); zs.append(z)
            elif dxftype in ("TEXT", "MTEXT"):
                x, y, z = entity.dxf.insert
                xs.append(x); ys.append(y); zs.append(z)
            elif dxftype == "LWPOLYLINE":
                for point in entity.get_points("xy"):
                    xs.append(point[0]); ys.append(point[1]); zs.append(0.0)
            elif dxftype == "POLYLINE":
                for vertex in entity.vertices:
                    x, y, z = vertex.dxf.location
                    xs.append(x); ys.append(y); zs.append(z)
            elif dxftype == "ELLIPSE":
                cx, cy, cz = entity.dxf.center
                mx, my, mz = entity.dxf.major_axis
                xs += [cx - abs(mx), cx + abs(mx)]
                ys += [cy - abs(my), cy + abs(my)]
                zs += [cz - abs(mz), cz + abs(mz)]
        except Exception:
            continue

    if not xs or not ys or not zs:
        return None
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _set_header_extents(doc, bbox) -> None:
    if not bbox:
        return
    (xmin, ymin, zmin), (xmax, ymax, zmax) = bbox
    try:
        doc.header["$EXTMIN"] = (float(xmin), float(ymin), float(zmin))
        doc.header["$EXTMAX"] = (float(xmax), float(ymax), float(zmax))
        doc.header["$LIMMIN"] = (float(xmin), float(ymin))
        doc.header["$LIMMAX"] = (float(xmax), float(ymax))
    except Exception:
        pass


def _copy_fallback_entities(src_doc, dst_doc, report: RebuildReport) -> None:
    src_msp = src_doc.modelspace()
    dst_msp = dst_doc.modelspace()

    for entity in src_msp:
        dxftype = entity.dxftype()
        try:
            if dxftype == "CIRCLE":
                new_entity = dst_msp.add_circle(entity.dxf.center, entity.dxf.radius)
            elif dxftype == "LINE":
                new_entity = dst_msp.add_line(entity.dxf.start, entity.dxf.end)
            elif dxftype == "ARC":
                new_entity = dst_msp.add_arc(
                    entity.dxf.center,
                    entity.dxf.radius,
                    entity.dxf.start_angle,
                    entity.dxf.end_angle,
                )
            elif dxftype == "POINT":
                new_entity = dst_msp.add_point(entity.dxf.location)
            elif dxftype == "TEXT":
                new_entity = dst_msp.add_text(
                    entity.dxf.text,
                    dxfattribs={
                        "height": _safe_get(entity, "height", 2.5),
                        "rotation": _safe_get(entity, "rotation", 0),
                        "style": _safe_get(entity, "style", "Standard"),
                    },
                )
                new_entity.dxf.insert = entity.dxf.insert
            elif dxftype == "MTEXT":
                new_entity = dst_msp.add_mtext(
                    entity.text,
                    dxfattribs={
                        "char_height": _safe_get(entity, "char_height", 2.5),
                        "style": _safe_get(entity, "style", "Standard"),
                        "width": _safe_get(entity, "width", 0),
                    },
                )
                new_entity.dxf.insert = entity.dxf.insert
            elif dxftype == "LWPOLYLINE":
                new_entity = dst_msp.add_lwpolyline(
                    list(entity.get_points("xyseb")),
                    close=bool(getattr(entity, "closed", False)),
                )
            elif dxftype == "POLYLINE":
                points = []
                for vertex in entity.vertices:
                    x, y, _ = vertex.dxf.location
                    points.append((x, y))
                if not points:
                    continue
                new_entity = dst_msp.add_lwpolyline(
                    points,
                    close=bool(getattr(entity, "is_closed", False)),
                )
            elif dxftype == "ELLIPSE":
                new_entity = dst_msp.add_ellipse(
                    center=entity.dxf.center,
                    major_axis=entity.dxf.major_axis,
                    ratio=entity.dxf.ratio,
                    start_param=_safe_get(entity, "start_param", 0.0),
                    end_param=_safe_get(entity, "end_param", math.tau),
                )
            else:
                continue

            for attr in ("layer", "color", "linetype", "lineweight"):
                try:
                    setattr(new_entity.dxf, attr, _safe_get(entity, attr, getattr(new_entity.dxf, attr, None)))
                except Exception:
                    pass

            report.copied_entities_fallback += 1
        except Exception as exc:
            report.warnings.append(f"Fallback copy failed [{dxftype}]: {exc}")


def rebuild_document(source: Path, target_version: str, report: RebuildReport):
    src_doc, _ = recover.readfile(str(source))
    report.loaded_with_recover = True
    report.source_version = getattr(src_doc, "dxfversion", "")

    try:
        src_doc.validate(print_report=False)
    except Exception as exc:
        report.warnings.append(f"Source validation failed: {exc}")

    dst_doc = ezdxf.new(target_version, setup=True)

    try:
        dst_doc.header["$INSBASE"] = src_doc.header.get("$INSBASE", (0.0, 0.0, 0.0))
    except Exception:
        pass

    imported = False
    if Importer is not None:
        try:
            importer = Importer(src_doc, dst_doc)
            importer.import_modelspace()
            report.imported_modelspace = True
            try:
                block_names = [block.name for block in src_doc.blocks if not block.name.startswith("*")]
                if block_names:
                    importer.import_blocks(block_names)
                    report.imported_blocks = True
            except Exception as exc:
                report.warnings.append(f"Block import failed: {exc}")
            importer.finalize()
            imported = True
            report.import_strategy = "ezdxf.addons.importer"
        except Exception as exc:
            report.warnings.append(f"Importer strategy failed: {exc}")

    if not imported:
        _copy_fallback_entities(src_doc, dst_doc, report)
        report.import_strategy = "fallback-entity-copy"

    try:
        bbox = _bbox_from_container(dst_doc.modelspace())
        if bbox is None:
            bbox = _bbox_from_container(src_doc.modelspace())
        _set_header_extents(dst_doc, bbox)
    except Exception as exc:
        report.warnings.append(f"Extent calculation failed: {exc}")

    if target_version.upper() == "R12":
        try:
            del dst_doc.header["$INSUNITS"]
        except Exception:
            pass

    return dst_doc
