# PFT architecture

[Product requirements](REQUIREMENTS.md) define the scope. This document specifies the
Phase 0 design for the initial release. The package and commands described here
are proposed.

## Package layout

```text
pyproject.toml            # Package metadata, build backend, entry point, development tools
src/
  pft/
    __init__.py           # Public API re-exports
    __main__.py           # python -m pft
    cli.py                # Argument parsing, dispatch, exit status
    output.py             # Human-readable formatting
    models.py             # Immutable public data types
    errors.py             # PFT-specific exceptions
    inspection.py         # Directory scans and entry metadata
    operations.py         # Create, rename, copy and move
    py.typed              # Inline types in installed packages
tests/
  test_inspection.py
  test_operations.py
  test_cli.py
docs/
  REQUIREMENTS.md
  ARCHITECTURE.md
  DECISIONS.md
  ROADMAP.md
```

Keep the existing uv build backend and target Python 3.10 or later.
Configure the backend to package `src/pft` using `python-file-tool` as the working
distribution name. The executable and import name are both `pft`. Use
`importlib.metadata` to obtain the installed distribution version. Runtime
code uses the standard library. Filesystem operations are synchronous, and
callers can offload them when using an event loop.

## Public Python API

Export the functions, models, type aliases and PFT-specific exceptions below
from `pft`. Paths accept strings and string-valued path-like objects. Relative
paths are interpreted against the process working directory. Return absolute
paths for mutation results and metadata without resolving the final entry,
so those paths identify a link itself when one is supplied.

```python
PathInput = str | os.PathLike[str]
EntryType = Literal["file", "directory", "symlink", "junction", "other"]


def list_files(
    path: PathInput = ".", *, include_hidden: bool = False
) -> list[Entry]: ...
def iter_files(
    path: PathInput = ".", *, include_hidden: bool = False
) -> Generator[Entry, None, None]: ...
def create_file(path: PathInput, *, parents: bool = False) -> Path: ...
def create_directory(path: PathInput, *, parents: bool = False) -> Path: ...
def rename(source: PathInput, new_name: str) -> Path: ...
def copy(source: PathInput, destination: PathInput) -> Path: ...
def move(source: PathInput, destination: PathInput) -> Path: ...
def get_file_details(path: PathInput) -> FileDetails: ...
```

Use frozen dataclasses with these fields:

| Model | Fields |
| --- | --- |
| `Entry` | `name: str`, `path: Path`, `kind: EntryType`, `extension: str \| None`, `size_bytes: int \| None`, `modified_at: datetime`, `mode: int \| None`, `uid: int \| None`, `gid: int \| None` |
| `FileDetails` | All `Entry` fields through inheritance, plus `accessed_at: datetime \| None`, `created_at: datetime \| None`, `is_symlink: bool`, `link_target: str \| None`, `directory_summary: DirectorySummary \| None` |
| `DirectorySummary` | `size_bytes: int`, `file_count: int`, `directory_count: int`, `skipped_count: int` |

Use timezone-aware UTC datetimes, byte counts for regular files, the final
suffix (including its leading dot) for regular-file extensions, and POSIX
permission bits and numeric ownership IDs where reliable. Use `None` for
unavailable optional metadata. Prefer `st_birthtime` for creation time. On
Windows with Python 3.10 or 3.11, use the legacy `st_ctime` creation timestamp
when `st_birthtime` is unavailable. On POSIX, use `None` when birth time is
unavailable. A link's metadata describes the link entry. Where readable, its
target is the string reported by `os.readlink`, including relative paths.
No content reads are needed for metadata.

Both listing calls yield immediate entries, including links and other entry
types. Hide dot-prefixed names everywhere and entries with the Windows hidden
attribute on Windows unless `include_hidden=True`. This filter applies to
children, so an explicitly named hidden directory can be listed.
`iter_files` owns a context-managed `os.scandir` handle and yields in native
order with bounded memory. It opens the directory at first iteration and closes
it on exhaustion, error, or `close()`. Callers stopping early should use
`contextlib.closing(pft.iter_files(...))`. `list_files` consumes the iterator
and sorts by the exact entry name using Python's case-sensitive string order.
An unreadable directory or an entry metadata failure aborts the listing.

`get_file_details(path)` includes a summary when the final path component
is a real directory. It scans descendants using directory iteration and
file metadata. It counts regular-file paths, including hidden and
hard-linked names, and sums their logical byte sizes. Its directory count
includes opened subfolders and excludes the root. Skip symlinks, junctions,
and special files. The scan can cross mount points and visits each
directory identity once when the filesystem provides an identity.
The summary counts descendant paths skipped due to permissions or
disappearance. An unreadable root raises the native error. The entry's own
`size_bytes` remains `None` for directories.

### Errors

Preserve native `OSError` subclasses for filesystem failures, including
`FileNotFoundError`, `FileExistsError`, `NotADirectoryError`,
`IsADirectoryError` and `PermissionError`. Preserve filenames and OS error
details where available. Python callers passing the wrong type receive
`TypeError`. Iteration errors may be raised during consumption.

- `PFTError(Exception)` is the base for PFT-specific operational errors.
- `InvalidPathError(PFTError)` covers PFT path rules such as a destination
  inside its source, an empty path, or an invalid standalone rename name.
- `UnsupportedEntryError(PFTError)` covers unsupported entry types and
  capabilities, such as copying a FIFO or a Windows junction.
- `PartialOperationError(PFTError)` reports a failed copy or move after it
  created a destination. It exposes
  `operation: Literal["copy", "move"]`, `source: Path`, `destination: Path`
  and `stage: Literal["copy", "remove_source"]` and chains the original
  exception. The copy stage means the destination may be incomplete. The
  removal stage includes the pre-removal identity check and means the copy
  finished while some or all source entries may remain.

Creation and rename return the created or renamed path. Copy and move return
the actual target path after applying the directory destination rule. A failed
creation with `parents=True` can leave newly created ancestors behind.

## CLI interaction

Both the installed entry point and `python -m pft` use
`cli.main(argv: Sequence[str] | None = None) -> int` as their entry point.
Use a single `argparse` parser. Map exact operation tokens to a dispatch
choice, then validate the number of operations, operand counts, and
modifier compatibility before calling the public operation. Treat `-la` and
`-lah` as whole flags. The exact shortcuts `-lat`, `-laht`, and `-fdt`
combine their corresponding operation with `-t`. Support `--` before
positional operands that start with a hyphen. The shell supplies quoted
paths as single arguments.

| Operation | Operands | Modifier | Library call |
| --- | --- | --- | --- |
| `-l` | Optional directory, default `.` | `--hidden` | `list_files` |
| `-la`, `-lah` | Optional directory, default `.` | `--hidden`, `-t` | `list_files` |
| `-cf` | File path | | `create_file` |
| `-cd` | Directory path | `--parents` | `create_directory` |
| `-rn` | Source, new name | | `rename` |
| `-cp` | Source, destination | | `copy` |
| `-mv` | Source, destination | | `move` |
| `-fd` | Entry path | `-t` | `get_file_details` |

Help and version are informational invocations. Every other invocation
requires exactly one operation, including when the same flag is repeated.
Successful output goes to stdout with exit status 0, and errors go to stderr.
Parser and command-shape errors use status 2. Filesystem and core validation
errors use status 1, including invalid rename names and partial operations.
Only the CLI boundary handles arguments, output and exit status.

`output.py` formats plain text from public models. Basic listing prints one
name per line. Aligned column headings in detailed listings identify the
name, type, size, modification time, extension, octal permissions, UID and
GID. Use integer bytes for `-la`, IEC units for `-lah`, and both raw and
human-readable size for `-fd` when available. Use ISO 8601 UTC timestamps.
Detailed listings show a dash for unavailable values. File details omit
unavailable fields. The `-t` option draws borders around detailed
listings and presents file details in a bordered Field/Value table.
Folder details display the tree totals in both formats. An incomplete scan
displays the partial totals and skipped path count, reports the error on
stderr and exits with status 1.
Escape line breaks and other terminal control characters in displayed
paths and names. An empty listing emits no rows. Mutations print the
resulting path after success. Partial failures identify the affected paths
and stage in the error message.

## Filesystem operations

- **Create.** Create files with exclusive open and directories with
  `mkdir(exist_ok=False)`. Existing files, directories and dangling links
  are collisions. Create ancestors only with `parents=True`. The file
  creation option is available through the library in the initial release.
- **Rename.** Require one name in the source's parent. Reject empty names,
  `.`, `..`, both slash characters, colons, NUL and trailing dots or spaces.
  Apply host filename restrictions as well. For regular files, append the
  source's final suffix when the new name has no suffix. A leading dot alone
  does not start a suffix, so `.env` has no suffix and `.env.local` has
  `.local`. For example, `archive.tar.gz` renamed to `backup` becomes
  `backup.gz`, and `report.txt` renamed to `.draft` becomes `.draft.txt`.
  A source ending in a dot has no suffix. Use the requested name verbatim
  for directories and symlinks. Reject existing targets, including the same
  entry and aliases on case-insensitive filesystems.
- **Copy and move destination.** An existing real directory is a container
  and the source basename is appended once. A missing destination is the
  target itself. Other existing entries, including symlinks and junctions,
  are collisions. Inspect the resulting target without following the final
  entry. Reject copying or moving a real directory onto itself or below
  itself using resolved ancestor checks and identity checks where available.
  Require the target parent to exist. Reject filesystem roots as sources
  for rename, copy and move. On Windows reject device namespace and
  alternate data stream paths for mutations.
- **Copy.** Create the target exclusively, stream regular-file contents
  through bounded buffers, and apply common metadata using best-effort
  standard-library support. Reserve a new directory root before traversing
  children and apply its metadata after copying them. Recreate symlinks as
  links, including dangling links where supported, with the same target
  path and required link type. Reject junctions, other unsupported reparse
  points, and special files during copying. If a transfer fails after
  destination creation, report it and leave the incomplete destination for
  inspection. There is no merge or implicit overwrite on retry.
- **Move.** Use native rename with collision checks. Fall back to the same
  copy operation only on a cross-device error (`EXDEV` or the equivalent
  Windows error). Finish copying before removing the source. Revalidate
  source identity where available before cleanup and stop on detected
  changes. Never follow links during removal. Refuse cross-device
  directory moves with detectable nested mount boundaries since cleanup must
  stay within the source tree. If source removal fails, retain the completed
  destination and report the partial move.

Use `lstat`-style checks wherever final links count as entries. On Windows,
classify a mount-point reparse tag (`stat.IO_REPARSE_TAG_MOUNT_POINT`) as
`junction` using `st_reparse_tag`. Treat other reparse entries exposed by
the OS as `other` after checking for symlinks. Explicit directory listings
require a real directory at the final path component. File details can
report the stored target of a junction or symbolic link when readable.
Intermediate path components use the host's normal resolution rules. PFT
is not a filesystem sandbox. Concurrent changes to the source or its parent
paths can invalidate validation and cleanup checks. The portable Python
standard library provides no atomic no-replace rename for all supported
platforms. On POSIX, a compatible target created between the check and
native rename can be replaced. See [decisions D04 and D05](DECISIONS.md)
for the release assumptions and platform limitations.
