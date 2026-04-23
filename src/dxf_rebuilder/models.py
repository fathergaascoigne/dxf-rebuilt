from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(slots=True)
class CleanupOptions:
    purge_layers: bool = True
    purge_blocks: bool = True
    purge_regapps: bool = True
    compact_tables: bool = True

    def enabled_labels(self) -> list[str]:
        labels: list[str] = []
        if self.purge_layers:
            labels.append("unused layers")
        if self.purge_blocks:
            labels.append("unused blocks")
        if self.purge_regapps:
            labels.append("unused RegApps")
        if self.compact_tables:
            labels.append("table compaction")
        return labels


@dataclass(slots=True)
class RebuildReport:
    source: str
    target: str
    source_version: str = ""
    target_version: str = "R12"
    loaded_with_recover: bool = False
    import_strategy: str = ""
    imported_modelspace: bool = False
    imported_blocks: bool = False
    copied_entities_fallback: int = 0
    removed_layers: list[str] = field(default_factory=list)
    recreated_layers: list[str] = field(default_factory=list)
    removed_blocks: list[str] = field(default_factory=list)
    removed_regapps: list[str] = field(default_factory=list)
    removed_linetypes: list[str] = field(default_factory=list)
    removed_text_styles: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
