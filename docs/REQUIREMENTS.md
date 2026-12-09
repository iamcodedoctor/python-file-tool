# PFT — Product Requirements Specification

## 1. Product Vision

Python File Tool (PFT) is a lightweight, portable filesystem utility that provides a consistent interface for common file and directory operations across operating systems and shells.

It should reduce dependence on operating-system-specific commands and graphical file explorers.

PFT is intended to become the first component of a larger ecosystem of portable Python-based computer utilities.

## 2. Distribution and Interfaces

### 2.1 CLI Interface

PFT shall be installable as a Python package and expose a globally accessible `pft` command when its installation directory is on PATH.

Supported distribution targets:

- `pip install <distribution-name>`
- `pipx install <distribution-name>`
- `uv tool install <distribution-name>`

The final distribution name must be checked for availability before publishing. The desired Python import name and executable name are both `pft`.

The CLI must work independently of the user's current working directory.

Also support invocation through `python -m pft`.

### 2.2 Python Library

PFT shall expose a documented public Python API that can be imported into scripts, notebooks, Django, FastAPI and other Python applications.

The Python API shall return structured, typed objects or iterators instead of terminal-formatted strings.

The library shall not require a running service, shell subprocess or persistent background process.

The core API shall initially be synchronous. Applications using asynchronous frameworks can offload blocking filesystem operations to worker threads when necessary.

## 3. Directory Listing

### 3.1 Basic Listing

Commands:

- `pft -l`
- `pft -l PATH`

Behavior:

- Default to the current working directory.
- List immediate files and directories.
- Do not recurse by default.
- Return entries in a consistent, deterministic order in the default CLI mode.
- Include hidden entries only when explicitly requested.
- Handle empty directories gracefully.

### 3.2 Detailed Listing

Commands:

- `pft -la`
- `pft -la PATH`

Display one entry per row with useful metadata:

- Entry name
- Entry type
- Size in bytes where meaningful
- Last modification timestamp
- Extension where applicable
- Permissions or ownership where reliably supported

Directory size shall not be represented as total recursive content size.

The `-la` flag means detailed listing in PFT. It does not inherit the exact semantics of Unix `ls -la`.

Use an explicit `--hidden` option to include hidden entries.
Align the columns and include headings. Use `-la -t` or `-lat` for a
bordered table.

### 3.3 Human-Readable Listing

Commands:

- `pft -lah`
- `pft -lah PATH`

Use the same detailed listing with human-readable sizes. Use `-lah -t`
or `-laht` for a bordered table.

Examples:

- 512 B
- 2.5 KiB
- 14.2 MiB
- 1.3 GiB

Human-readable formatting belongs to the presentation layer. Raw library values must remain numeric.

## 4. File Creation

Command:

`pft -cf FILE_PATH`

Behavior:

- Create an empty file.
- Preserve the supplied filename and extension.
- Support relative and absolute paths.
- Fail if the target already exists.
- Do not truncate existing files.
- Do not create missing parent directories unless explicitly requested.

Optional future flag:

`--parents`

## 5. Directory Creation

Command:

`pft -cd DIRECTORY_PATH`

Behavior:

- Create a directory.
- Support relative and absolute paths.
- Fail when the target conflicts with an existing file.
- Report an existing directory clearly.
- Support explicit parent directory creation using `--parents`.

## 6. Rename

Command:

`pft -rn SOURCE NEW_NAME`

Behavior:

- Rename files and directories within their existing parent directory.
- Treat NEW_NAME as a name, not a destination path.
- If a new file extension is supplied, use it.
- If no new extension is supplied, preserve the original file's final suffix.
- Directories must not inherit file extensions.
- Reject path separators in NEW_NAME.
- Never overwrite an existing destination silently.

Example:

- `pft -rn report.txt summary` becomes summary.txt.
- `pft -rn report.txt summary.md` becomes summary.md.

Changing an extension does not convert file contents.

An explicit option to remove an extension may be added later.

Document the behavior of hidden files, trailing dots and compound extensions such as `.tar.gz`.

## 7. Copy

Command:

`pft -cp SOURCE DESTINATION`

Behavior:

- Support individual files and directories.
- Preserve original file contents.
- Preserve common metadata where supported.
- If the destination is an existing directory, place the source inside it.
- If the destination does not exist, interpret it as the target path.
- Reject conflicting existing targets by default.
- Reject copying a directory into itself or its descendants.
- Do not follow symbolic links recursively by default.
- Avoid loading entire files into memory.
- Report incomplete operations and partial failures accurately.

Multiple-source copying shall be introduced after single-source behavior is stable.

## 8. Move

Command:

`pft -mv SOURCE DESTINATION`

Behavior:

- Support files and directories.
- Follow the same destination semantics as copy.
- Reject conflicting targets by default.
- Support moving between filesystems where possible.
- Use native rename operations when appropriate.
- Do not remove the source prematurely during cross-filesystem operations.
- Report partial failures clearly.

## 9. File Details

Command:

- `pft -fd PATH`
- `pft -fd -t PATH` or `pft -fdt PATH` for a bordered table

Return available filesystem metadata, including:

- Name
- Absolute path
- Entry type
- Extension
- File size in bytes
- Human-readable size in CLI output
- Modification timestamp
- Access timestamp when available
- Creation timestamp when available
- Symbolic link status
- Symbolic link target when available
- Permissions and ownership when supported

Omit unavailable fields in either CLI format. The library represents
unavailable optional metadata with `None`.

Do not use POSIX ctime as a universal creation timestamp.

Do not automatically read file contents or calculate file hashes.

Folder details report the combined logical size of regular files and the
number of files and subfolders. Include hidden entries and count each
regular-file path, including hard-linked names. Skip symlinks, junctions,
and special files. If descendant paths cannot be inspected, report any
available totals as incomplete and exit with status 1. For other entry
types, file details inspect only the given path.

## 10. Proposed Public Python API

- `list_files(path=".", *, include_hidden=False)`
- `iter_files(path=".", *, include_hidden=False)`
- `create_file(path, *, parents=False)`
- `create_directory(path, *, parents=False)`
- `rename(source, new_name)`
- `copy(source, destination)`
- `move(source, destination)`
- `get_file_details(path)`

The final signatures and return types must be documented before implementation.

Use pathlib-compatible input types.

Directory iteration should have a lazy, resource-safe alternative for large directories.

## 11. CLI Requirements

- Provide `--help` and `--version`.
- Require exactly one primary operation per invocation.
- Support correctly quoted paths containing spaces.
- Provide clear usage errors.
- Use stdout for successful output.
- Use stderr for errors.
- Use exit code 0 for success.
- Use exit code 1 for operational failures.
- Use exit code 2 for invalid arguments.
- Avoid ANSI colors and decorative output by default.
- Support optional JSON output in a later phase.

## 12. Non-Functional Requirements

- Support Python 3.10 or later.
- Zero third-party runtime dependencies where practical.
- Low startup overhead.
- Memory-efficient filesystem operations.
- No long-running background service.
- Reliable cleanup of file handles.
- No unnecessary file content reads.
- No hidden network access or telemetry.
- No privilege escalation.
- Support Windows, Linux and macOS through platform-independent APIs.
- Automated testing across the three primary desktop operating systems.

## 13. Out of Scope for the Initial Release

- File deletion
- File content editing
- File format conversion
- Archive extraction
- Remote filesystem protocols
- GUI applications
- Elevated permission management
- Automatic backup systems
- Watchers and background services
- Plugin systems

## 14. Future Features

- JSON output
- Dry-run support
- Directory tree visualization
- Recursive file search
- Allocated directory disk usage
- File checksums
- File comparison
- Multiple-source copying and moving
- Safe deletion with explicit safeguards
- Shell completion

## 15. Acceptance Criteria

The initial release is complete when:

- All core commands work according to this specification.
- The same operations are available through the public Python API.
- The package builds and installs successfully.
- The installed executable works outside the source repository.
- Automated tests pass on Windows, Linux and macOS CI runners.
- User documentation includes installation instructions and examples.
- No third-party runtime dependencies are required unless explicitly approved.
