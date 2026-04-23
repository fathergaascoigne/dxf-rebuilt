from __future__ import annotations

from pathlib import Path


def rebuilt_path_for(source: Path) -> Path:
    source = Path(source)
    return source.with_name(f"{source.stem}_rebuilt{source.suffix}")
