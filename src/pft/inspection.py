"""Inspect filesystem entries without reading their contents."""

import errno
import os
import stat
import sys
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

from .errors import InvalidPathError
from .models import DirectorySummary, Entry, EntryType, FileDetails, PathInput

_UNAVAILABLE_ENTRY_ERRORS = (FileNotFoundError, NotADirectoryError, PermissionError)


def _absolute_path(path: PathInput) -> Path:
    raw = os.fspath(path)
    if not isinstance(raw, str):
        raise TypeError("path must be a string or a string-valued path-like object")
    if not raw or "\0" in raw:
        raise InvalidPathError("path must be nonempty and contain no NUL characters")
    if os.name == "nt":
        return Path(os.path.abspath(raw))
    # Preserve ".." on POSIX, where it can follow an intermediate symlink.
    return Path(raw).absolute()


def _entry_kind(info: os.stat_result) -> EntryType:
    mode = info.st_mode
    if stat.S_ISLNK(mode):
        return "symlink"
    reparse_tag = getattr(info, "st_reparse_tag", 0)
    if reparse_tag and reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT:
        return "junction"
    attributes = getattr(info, "st_file_attributes", 0)
    if attributes and attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return "other"
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISREG(mode):
        return "file"
    return "other"


def _entry(path: Path, info: os.stat_result) -> Entry:
    kind = _entry_kind(info)
    extension = None
    if kind == "file" and not path.name.endswith("."):
        extension = path.suffix or None
    return Entry(
        name=path.name or path.anchor,
        path=path,
        kind=kind,
        extension=extension,
        size_bytes=info.st_size if kind == "file" else None,
        modified_at=datetime.fromtimestamp(info.st_mtime, timezone.utc),
        mode=stat.S_IMODE(info.st_mode) if os.name == "posix" else None,
        uid=info.st_uid if os.name == "posix" else None,
        gid=info.st_gid if os.name == "posix" else None,
    )


def _optional_timestamp(value: float | None) -> datetime | None:
    return None if value is None else datetime.fromtimestamp(value, timezone.utc)


def _link_target(path: Path) -> str | None:
    try:
        return os.readlink(path)
    except (PermissionError, NotImplementedError):
        return None
    except OSError as error:
        if error.errno in (errno.ENOSYS, errno.ENOTSUP):
            return None
        raise


def iter_files(
    path: PathInput = ".", *, include_hidden: bool = False
) -> Generator[Entry, None, None]:
    """Yield immediate entries in native order. Close the iterator after early exit."""
    directory = _absolute_path(path)
    if _entry_kind(directory.lstat()) != "directory":
        raise NotADirectoryError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), directory)

    with os.scandir(directory) as entries:
        for item in entries:
            if not include_hidden and item.name.startswith("."):
                continue
            info = item.stat(follow_symlinks=False)
            attributes = getattr(info, "st_file_attributes", 0)
            if (
                not include_hidden
                and attributes
                and attributes & stat.FILE_ATTRIBUTE_HIDDEN
            ):
                continue
            yield _entry(directory / item.name, info)


def list_files(path: PathInput = ".", *, include_hidden: bool = False) -> list[Entry]:
    """Return immediate entries sorted by their exact names."""
    return sorted(
        iter_files(path, include_hidden=include_hidden), key=lambda entry: entry.name
    )


def _summarize_directory(root: Path) -> DirectorySummary:
    pending = [root]
    visited: set[tuple[int, int]] = set()
    size_bytes = file_count = directory_count = skipped_count = 0

    while pending:
        directory = pending.pop()
        try:
            # Check again before descending in case a pending directory was replaced.
            info = directory.lstat()
            if _entry_kind(info) != "directory":
                raise NotADirectoryError(
                    errno.ENOTDIR, os.strerror(errno.ENOTDIR), directory
                )
            identity = (info.st_dev, info.st_ino)
            if info.st_ino and identity in visited:
                continue

            with os.scandir(directory) as children:
                if info.st_ino:
                    visited.add(identity)
                if directory != root:
                    directory_count += 1
                for child in children:
                    try:
                        child_info = child.stat(follow_symlinks=False)
                    except _UNAVAILABLE_ENTRY_ERRORS:
                        skipped_count += 1
                        continue
                    kind = _entry_kind(child_info)
                    if kind == "directory":
                        pending.append(Path(child.path))
                    elif kind == "file":
                        size_bytes += child_info.st_size
                        file_count += 1
        except _UNAVAILABLE_ENTRY_ERRORS:
            if directory == root:
                raise
            skipped_count += 1

    return DirectorySummary(size_bytes, file_count, directory_count, skipped_count)


def get_file_details(path: PathInput) -> FileDetails:
    """Return entry metadata and tree totals for directories."""
    absolute = _absolute_path(path)
    info = absolute.lstat()
    entry = _entry(absolute, info)
    summary = _summarize_directory(absolute) if entry.kind == "directory" else None
    birth_time = getattr(info, "st_birthtime", None)
    if birth_time is None and os.name == "nt" and sys.version_info < (3, 12):
        birth_time = info.st_ctime
    return FileDetails(
        **vars(entry),
        accessed_at=_optional_timestamp(getattr(info, "st_atime", None)),
        created_at=_optional_timestamp(birth_time),
        is_symlink=entry.kind == "symlink",
        link_target=_link_target(absolute)
        if entry.kind in ("symlink", "junction")
        else None,
        directory_summary=summary,
    )
