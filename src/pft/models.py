"""Public types for filesystem inspection."""

from dataclasses import dataclass
from datetime import datetime
from os import PathLike
from pathlib import Path
from typing import Literal

PathInput = str | PathLike[str]
EntryType = Literal["file", "directory", "symlink", "junction", "other"]


@dataclass(frozen=True)
class Entry:
    """Metadata for an immediate directory entry."""

    name: str
    path: Path
    kind: EntryType
    extension: str | None
    size_bytes: int | None
    modified_at: datetime
    mode: int | None
    uid: int | None
    gid: int | None


@dataclass(frozen=True)
class DirectorySummary:
    """Logical file sizes and counts from a directory tree scan."""

    size_bytes: int
    file_count: int
    directory_count: int
    skipped_count: int


@dataclass(frozen=True)
class FileDetails(Entry):
    """Entry metadata with access time, creation time, and link information."""

    accessed_at: datetime | None
    created_at: datetime | None
    is_symlink: bool
    link_target: str | None
    directory_summary: DirectorySummary | None = None
