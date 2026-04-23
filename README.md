<p align="center">
  <img src="assets/logo.png" width="140">
</p>

<h1 align="center">DXF Rebuilder</h1>

<p align="center">
  Open-source Python utility to rebuild damaged DXF files into clean, usable drawings.
</p>

## Why this project exists

In some CAD workflows, DXF files become technically readable but practically unusable.

Typical symptoms include:
- AutoCAD or DWG TrueView opening the file with a black screen
- drawings that look empty until they are re-saved by another CAD tool
- oversized DXF files carrying stale resources that no longer serve the drawing
- DXF files that become usable again only after passing through QCAD, DraftSight, SolidWorks, or similar tools

This project automates that recovery step in a transparent, scriptable, open-source way.

## Core idea

DXF Rebuilder does **not** patch the source file in place.

Instead, it follows a safer workflow:

1. load the source DXF in tolerant recovery mode,
2. create a fresh target DXF document,
3. import usable content into that new document,
4. run conservative cleanup passes,
5. save a rebuilt file next to the source with the suffix `_rebuilt`.

That approach is closer to what often happens when a damaged DXF becomes usable again after being opened and re-saved in another CAD application.

## What the application does

### Rebuild
- opens the source DXF with `ezdxf.recover`
- creates a fresh output document
- imports modelspace content
- imports non-special blocks when possible
- falls back to direct entity copy if needed

### Cleanup
Optional cleanup passes can remove resources that appear unused:
- unused layers
- unused blocks
- unused RegApps
- unused linetypes
- unused text styles

### Safety pass
After layer cleanup, the application can recreate any still-referenced layers that should not have been removed.

### Output
The rebuilt DXF is always created next to the source file:

```text
part.dxf
part_rebuilt.dxf
```

No output folder selection is required.

## Why this is useful

This tool is especially useful for:
- CAD support teams
- technical information departments
- legacy R12 DXF workflows
- environments where AutoCAD 2019 compatibility matters
- repetitive “open in another tool, purge, save, reopen” recovery tasks

## Interface

The GUI is intentionally focused:
- one file at a time
- target DXF version selector
- cleanup checkboxes
- readable live logs with soft pastel colors
- no packaging-specific clutter
- Python-only project, ready for Git hosting

## Screenshots

Replace these placeholders with your own captures.

### Black-screen example
<p align="center">
  <img src="docs/screenshots/black-screen-placeholder.png" alt="Black screen placeholder" width="900">
</p>

### Application interface
<p align="center">
  <img src="docs/screenshots/gui-placeholder.png" alt="GUI placeholder" width="900">
</p>

### Rebuilt file opening correctly
<p align="center">
  <img src="docs/screenshots/autocad-working-placeholder.png" alt="Working output placeholder" width="900">
</p>

## Install

```bash
pip install -e .
```

## Run the GUI

```bash
python -m dxf_rebuilder
```

## Command-line usage

```bash
dxf-rebuilder fix "C:\path\broken.dxf"
```

Override target version:

```bash
dxf-rebuilder fix "C:\path\broken.dxf" --version R2013
```

Disable selected cleanup passes:

```bash
dxf-rebuilder fix "C:\path\broken.dxf" --no-purge-layers --no-purge-blocks
```

## Analyze a rebuilt file

```bash
python -m dxf_rebuilder.check_dxf "C:\path\part_rebuilt.dxf" --original "C:\path\part.dxf" --out report.json
```

## Project layout

```text
assets/                     logo and app icon
docs/screenshots/           README screenshot placeholders
src/dxf_rebuilder/          application source code
tests/                      basic tests
```

## Philosophy

This is a **best-effort rebuilder with conservative cleanup**, not a full CAD engine.

The goal is practical recovery:
- keep the source file untouched,
- produce a cleaner DXF,
- reduce manual rescue work,
- remain understandable and auditable.

## Limitations

Some DXF files may still require manual validation, especially when they contain:
- vendor-specific proprietary objects
- advanced dimensions
- proxy entities
- xrefs
- complex hatches
- application-specific data

## License

MIT
