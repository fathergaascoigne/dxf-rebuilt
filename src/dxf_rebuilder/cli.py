from __future__ import annotations

import json
from pathlib import Path

import typer

from .io_utils import rebuilt_path_for
from .models import CleanupOptions
from .service import rebuild_dxf

app = typer.Typer(help="Rebuild a damaged DXF into a clean DXF file.")


@app.command()
def fix(
    src: Path = typer.Argument(..., exists=True, readable=True, help="Source DXF file"),
    version: str = typer.Option("R12", "--version", "-v", help="Target DXF version"),
    purge_layers: bool = typer.Option(True, "--purge-layers/--no-purge-layers", help="Purge unused layers"),
    purge_blocks: bool = typer.Option(True, "--purge-blocks/--no-purge-blocks", help="Purge unused blocks"),
    purge_regapps: bool = typer.Option(True, "--purge-regapps/--no-purge-regapps", help="Purge unused RegApps"),
    compact_tables: bool = typer.Option(True, "--compact-tables/--no-compact-tables", help="Compact safe resource tables"),
):
    cleanup = CleanupOptions(
        purge_layers=purge_layers,
        purge_blocks=purge_blocks,
        purge_regapps=purge_regapps,
        compact_tables=compact_tables,
    )
    target = rebuilt_path_for(src)
    report = rebuild_dxf(src, target, target_version=version, cleanup=cleanup)
    typer.echo(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    app()
