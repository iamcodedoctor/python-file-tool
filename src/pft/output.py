"""Format inspection results for the terminal."""

from collections.abc import Iterable, Iterator
from unicodedata import category, east_asian_width

from .models import Entry, FileDetails

_UNAVAILABLE = "-"


def escape_text(text: str) -> str:
    """Escape control characters and line separators in displayed text."""
    return "".join(
        char.encode("unicode_escape").decode("ascii")
        if category(char) in {"Cc", "Cs", "Zl", "Zp"}
        else char
        for char in text
    )


def _human_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    size = size_bytes / 1024
    for unit in ("KiB", "MiB", "GiB", "TiB", "PiB"):
        if size < 1024:
            return f"{size:.1f}".removesuffix(".0") + f" {unit}"
        size /= 1024
    return f"{size:.1f}".removesuffix(".0") + " EiB"


def _size(entry: Entry, *, human_readable: bool) -> str | None:
    if entry.size_bytes is None:
        return None
    return _human_size(entry.size_bytes) if human_readable else str(entry.size_bytes)


def _mode(entry: Entry) -> str | None:
    return None if entry.mode is None else f"{entry.mode:04o}"


def _column_width(text: str) -> int:
    if text.isascii():
        return len(text)
    return sum(
        2 if east_asian_width(char) in ("W", "F") else 1
        for char in text
        if category(char) not in ("Mn", "Me", "Cf")
    )


def _format_columns(
    headings: tuple[str, ...], rows: list[tuple[str, ...]], *, table: bool
) -> Iterator[str]:
    widths = [_column_width(heading) for heading in headings]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], _column_width(cell))

    def line(row: tuple[str, ...]) -> str:
        cells = [
            cell + " " * (width - _column_width(cell))
            for cell, width in zip(row, widths)
        ]
        if table:
            return "| " + " | ".join(cells) + " |"
        return "  ".join(cells[:-1] + [row[-1]])

    if not table:
        yield line(headings)
        yield from map(line, rows)
        return

    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    yield border
    yield line(headings)
    yield border
    yield from map(line, rows)
    yield border


def format_listing(
    entries: Iterable[Entry],
    *,
    detailed: bool = False,
    human_readable: bool = False,
    table: bool = False,
) -> Iterator[str]:
    """Yield names or a detailed listing with aligned columns."""
    if not detailed:
        yield from (escape_text(entry.name) for entry in entries)
        return

    rows = []
    for entry in entries:
        rows.append(
            (
                escape_text(entry.name),
                entry.kind,
                _size(entry, human_readable=human_readable) or _UNAVAILABLE,
                entry.modified_at.isoformat(),
                escape_text(entry.extension) if entry.extension else _UNAVAILABLE,
                _mode(entry) or _UNAVAILABLE,
                str(entry.uid) if entry.uid is not None else _UNAVAILABLE,
                str(entry.gid) if entry.gid is not None else _UNAVAILABLE,
            )
        )
    if rows:
        headings = (
            "Name",
            "Type",
            "Size" if human_readable else "Bytes",
            "Modified (UTC)",
            "Extension",
            "Permissions",
            "UID",
            "GID",
        )
        yield from _format_columns(headings, rows, table=table)


def format_details(entry: FileDetails, *, table: bool = False) -> str:
    """Format the fields available for an entry."""
    fields = (
        ("Name", escape_text(entry.name)),
        ("Path", escape_text(str(entry.path))),
        ("Type", entry.kind),
        (
            "Extension",
            escape_text(entry.extension) if entry.extension is not None else None,
        ),
        ("Size (bytes)", _size(entry, human_readable=False)),
        ("Size", _size(entry, human_readable=True)),
        ("Modified", entry.modified_at.isoformat()),
        (
            "Accessed",
            entry.accessed_at.isoformat() if entry.accessed_at is not None else None,
        ),
        (
            "Created",
            entry.created_at.isoformat() if entry.created_at is not None else None,
        ),
        ("Symbolic link", "yes" if entry.is_symlink else "no"),
        (
            "Link target",
            escape_text(entry.link_target) if entry.link_target is not None else None,
        ),
        ("Permissions", _mode(entry)),
        ("UID", entry.uid),
        ("GID", entry.gid),
    )
    available = [(label, str(value)) for label, value in fields if value is not None]
    summary = entry.directory_summary
    if summary is not None:
        available.extend(
            [
                ("Folder size (bytes)", str(summary.size_bytes)),
                ("Folder size", _human_size(summary.size_bytes)),
                ("Files", str(summary.file_count)),
                ("Subfolders", str(summary.directory_count)),
            ]
        )
        if summary.skipped_count:
            available.extend(
                [
                    ("Scan status", "incomplete"),
                    ("Skipped paths", str(summary.skipped_count)),
                ]
            )
    if table:
        return "\n".join(_format_columns(("Field", "Value"), available, table=True))
    return "\n".join(f"{label}: {value}" for label, value in available)
