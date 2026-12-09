# PFT — Python File Tool

A lightweight, cross-platform filesystem toolkit for the command line and Python applications.

PFT provides a consistent way to perform everyday file and directory operations across Windows, Linux and macOS, without relying on shell-specific commands or external executables. It is designed to be both a standalone CLI and a reusable Python library.

> **Project status:** Directory listing and metadata inspection are available. File creation, rename, copy and move are planned. PyPI distribution name and cross-platform compatibility are pending verification.

## Features

- List files and directories with optional detailed metadata and human-readable sizes.
- Create empty files and directories.
- Rename files while preserving their extensions when appropriate.
- Copy and move files and directories.
- Inspect filesystem metadata without reading file contents.
- Import the same core functionality into Python scripts, Django, FastAPI and other applications.
- Memory-efficient iteration and file transfers.
- Safe defaults, clear errors and zero planned third-party runtime dependencies.

## Requirements

- Python 3.10 or later.
- [uv](https://docs.astral.sh/uv/) for development or optional tool installation.
- Windows, Linux or macOS (target platforms). Other Python-capable operating systems may work where the required filesystem APIs are available.

## Installation

### From the source repository

Once the package scaffold is implemented, run the following from the repository root:

```sh
uv tool install .
```

Make sure the tool installation directory is on your `PATH`. If necessary, run `uv tool update-shell` and restart your shell.

```sh
pft --help
pft --version
```

Alternatively, install into an active Python environment:

```sh
python -m pip install .
```

PFT also supports module invocation:

```sh
python -m pft --help
```

### From PyPI (planned)

A public package release is planned. The distribution name must be confirmed before publication; the intended executable and import name are both `pft`.

## CLI reference

The following commands describe the intended interface for the initial release.

| Command | Description |
| --- | --- |
| `pft -l [PATH]` | List immediate files and directories. Defaults to the current directory. |
| `pft -la [PATH]` | Display a detailed listing, one entry per row. |
| `pft -lah [PATH]` | Display a detailed listing with human-readable file sizes. |
| `pft -lat [PATH]`, `pft -laht [PATH]` | Display a detailed listing in a bordered table. |
| `pft -cf PATH` | Create an empty file without overwriting an existing file. |
| `pft -cd PATH` | Create a directory. |
| `pft -rn SOURCE NEW_NAME` | Rename a file or directory in its existing parent directory. |
| `pft -cp SOURCE DESTINATION` | Copy a file or directory. |
| `pft -mv SOURCE DESTINATION` | Move a file or directory. |
| `pft -fd PATH` | Display available filesystem metadata and include totals for directories. |
| `pft -fd -t PATH`, `pft -fdt PATH` | Display available filesystem metadata in a bordered table. |
| `pft --help` | Show usage and available options. |
| `pft --version` | Show the installed version. |

### Listing files

```sh
pft -l
pft -l ./documents
pft -la ./documents
pft -lah ./documents
pft -laht ./documents
pft -l --hidden
```

Detailed listings include available metadata such as entry type, size, modification time and permissions. Human-readable sizes use binary units such as KiB, MiB and GiB. Directory listings are non-recursive by default. Hidden entries require `--hidden`; unlike Unix `ls`, PFT's `-la` means detailed listing, not inclusion of hidden entries.

### Creating files and directories

```sh
pft -cf notes.txt
pft -cd projects
pft -cd projects/demo --parents
pft -cf projects/demo/main.py
```

### Renaming files

```sh
pft -rn notes.txt summary
pft -rn summary.txt summary.md
```

The first command preserves the original extension (`summary.txt`). The second explicitly changes it (`summary.md`). Renaming an extension does not convert file contents. Directory names do not inherit file extensions.

### Copying and moving

```sh
pft -cp summary.md projects/
pft -cp projects projects-backup
pft -mv summary.md projects/demo/
```

When the destination is an existing directory, the source is placed inside it. Otherwise, the destination is treated as the new target path. Existing target collisions are rejected by default. The initial release supports one source per operation.

### Inspecting files

```sh
pft -fd projects/demo/summary.md
pft -fd -t projects/demo/summary.md
pft -fdt ./documents
pft -fd "C:\\Users\\Public\\Documents"
```

Quote paths containing spaces. File details show the fields available for the entry on your operating system and filesystem.

For folders, file details sum the logical sizes of regular files and count
files and subfolders. The scan includes hidden entries and skips symlinks
and junctions. If a descendant is unreadable, PFT reports partial totals
and exits with status 1.

## Python API

PFT is designed to expose the same core operations as an importable Python package. The library returns structured Python objects rather than terminal-formatted strings.

Install the package into your application environment (rather than only installing it as an isolated CLI tool):

```sh
python -m pip install /path/to/pft
```

### Listing and metadata

```python
from pft import list_files, get_file_details

for entry in list_files("./documents"):
    print(entry.name, entry.size_bytes)

details = get_file_details("./documents/report.pdf")
print(details)

summary = get_file_details("./documents").directory_summary
print(summary)
```

### Filesystem operations

```python
from pft import create_file, create_directory, rename, copy, move

create_directory("workspace", parents=True)
create_file("workspace/notes.txt")
rename("workspace/notes.txt", "summary")
copy("workspace/summary.txt", "workspace/backup.txt")
move("workspace/backup.txt", "workspace/archive.txt")
```

### Large directories

Use lazy iteration to avoid materializing every entry at once:

```python
from contextlib import closing
from pft import iter_files

with closing(iter_files("./documents")) as entries:
    for entry in entries:
        print(entry.name)
```

The iterator closes automatically when exhausted or on error. Use `closing()` or call `close()` when stopping early. See the [architecture](docs/ARCHITECTURE.md) for API signatures, result types and exceptions.

### Framework integration

PFT is framework-independent. For example, a FastAPI application can use the same Python API:

```python
from fastapi import FastAPI
from pft import list_files

app = FastAPI()


@app.get("/files")
def get_files():
    return list_files("./documents")
```

The core API is synchronous. Async applications should offload blocking filesystem operations when appropriate. Applications must enforce their own authorization and filesystem access restrictions when accepting untrusted paths.

## Architecture

```text
CLI (argparse)         Python applications
       |                       |
       +-----------+-----------+
                   |
            PFT core library
       Operations, models, errors
                   |
          Python standard library
      pathlib, os, shutil, stat, etc.
                   |
        Windows / Linux / macOS
```

The CLI handles argument parsing, output formatting and exit codes. The core library handles filesystem operations and returns typed results or raises meaningful exceptions. Neither interface duplicates the underlying filesystem logic.

### Design principles

- **Portable:** No dependence on shell-specific commands.
- **Simple:** Prefer the Python standard library and minimal abstractions.
- **Reusable:** Keep core logic independent of terminal output and web frameworks.
- **Resource-aware:** Use lazy iteration, efficient copying and context-managed resources where appropriate.
- **Safe by default:** Avoid silent overwrites, unexpected recursive symlink traversal and destructive operations.
- **Transparent:** Report errors and partial failures accurately. No background services or hidden telemetry.

PFT is not a filesystem sandbox. Portable filesystem operations cannot guarantee complete protection against concurrent changes, race conditions or every platform-specific filesystem behavior.

## Development

Clone the repository or open an existing local checkout. From the repository root, once the development scaffold is available:

```sh
uv sync
uv run pft --help
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build
```

### Planned project structure

```text
pft/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── uv.lock
├── docs/
│   ├── REQUIREMENTS.md
│   ├── ARCHITECTURE.md
│   ├── ROADMAP.md
│   └── DECISIONS.md
├── src/
│   └── pft/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── models.py
│       ├── exceptions.py
│       ├── formatters.py
│       └── core/
├── tests/
└── .github/
    └── workflows/
```

### Working with coding agents

Repository-specific engineering instructions are maintained in `AGENTS.md`. Product requirements, architectural decisions and implementation progress are documented under `docs/` as the project develops.

Implement one phase at a time, keep changes focused, add relevant tests, run validation and review changes before committing.

## Roadmap

- [x] Repository planning and architecture
- [x] Package initialization and CLI entry point
- [ ] Shared data models, exceptions and path handling
- [x] Directory listing and lazy iteration
- [x] File metadata inspection
- [ ] File and directory creation
- [ ] Rename operations
- [ ] Copy operations
- [ ] Move operations
- [ ] Security and performance audit
- [ ] Cross-platform CI and installation tests
- [ ] Package release preparation

### Future enhancements

JSON output, dry-run support, directory trees, recursive search, disk usage, file checksums, file comparison, multiple-source transfers, shell completion and safe deletion.

## Contributing

Keep contributions focused and consistent with the project requirements. Use temporary directories in tests, consider platform differences and avoid introducing unnecessary dependencies. Include tests and documentation for behavioral changes.

## License

A license has not yet been selected. Licensing terms will be established before public distribution.

---

PFT is intended to be the first in a collection of lightweight, portable Python utilities for everyday computing.
