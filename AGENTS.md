# PFT — Agent Instructions

## Project Overview

PFT stands for Python File Tool. It is a lightweight, cross-platform filesystem utility distributed as both an independent CLI application and an importable Python library.

The project is part of a future ecosystem of portable command-line utilities.

## Sources of Truth

- `docs/REQUIREMENTS.md`: Product requirements and expected behavior.
- `docs/ARCHITECTURE.md`: Technical architecture.
- `docs/ROADMAP.md`: Implementation phases and progress.
- `docs/DECISIONS.md`: Important technical decisions and their rationale.

Read the relevant documentation before implementing a feature.

## Engineering Principles

- Prioritize simplicity, readability, correctness and maintainability.
- Avoid premature optimization, unnecessary abstractions and overengineering.
- Use Python 3.10 or later.
- Prefer the Python standard library.
- Target zero third-party runtime dependencies.
- Use uv for development and dependency management.
- Use pytest for automated testing and Ruff for linting and formatting.
- Use type hints for public functions.
- Write concise docstrings for public interfaces.

## Architecture

- Keep filesystem operations independent of the CLI.
- The CLI must be a thin adapter around the core Python library.
- Core functions must return structured Python objects or raise meaningful exceptions.
- Core functions must not print output, terminate the process or depend on terminal formatting.
- Keep argument parsing, filesystem operations and output formatting separate.
- Expose a clean public API through `pft/__init__.py`.
- Avoid unnecessary classes and stateful service objects.
- Prefer stateless functions and immutable data models.

## Cross-Platform Compatibility

- Support Windows, Linux and macOS.
- Support other Python-capable operating systems where the necessary filesystem APIs are available.
- Use pathlib and platform-independent Python APIs.
- Never rely on external operating-system commands.
- Handle Unicode paths, spaces, relative paths and absolute paths.
- Treat unsupported filesystem metadata as unavailable rather than inventing values.
- Do not assume POSIX permissions, ownership or timestamps exist on every platform.

## Security and Filesystem Safety

- Never overwrite existing files or directories silently.
- Never delete user data without explicit authorization.
- Validate source and destination paths.
- Handle symlinks explicitly and avoid following them recursively by default.
- Prevent recursive copying of a directory into itself.
- Do not elevate permissions or invoke privileged commands.
- Do not execute files or interpret paths as shell commands.
- Handle permission errors and other operating-system errors gracefully.
- Avoid unsafe check-then-act patterns where atomic filesystem operations are available.
- Do not claim complete race-condition protection across all platforms.
- Document that the library is not a filesystem sandbox.
- Never access unrelated user files during development or testing.

## Performance and Resource Management

- Use efficient directory iteration.
- Avoid loading entire files into memory.
- Avoid recursive operations unless explicitly requested.
- Stream large file contents and results where appropriate.
- Use context managers for file handles and other managed resources.
- Close resources on success and failure.
- Avoid background processes, unnecessary threads and persistent caches.
- Do not introduce manual garbage collection without measured justification.

## Error Handling

- Define a small and meaningful exception hierarchy.
- Do not suppress unexpected exceptions.
- Preserve useful error information.
- CLI errors must be written to stderr.
- CLI success and failure must use appropriate exit codes.
- Library functions must never call sys.exit().

## Testing

- Use pytest and temporary directories.
- Never use real user files in automated tests.
- Cover normal behavior, invalid inputs, permissions, collisions and platform differences.
- Include tests for the public Python API and CLI behavior.
- Skip platform-specific tests only when the required capability is unavailable.
- Do not modify or remove valid tests merely to make an implementation pass.

## Agent Workflow

1. Inspect the repository and relevant documentation.
2. Identify the current implementation phase.
3. For significant changes, propose a concise plan before editing.
4. Implement only the requested phase or task.
5. Keep unrelated files unchanged.
6. Add or update relevant tests.
7. Run applicable validation commands.
8. Report modified files, test results, limitations and outstanding decisions.
9. Update documentation and roadmap progress when applicable.
10. Stop before beginning the next phase.

## Validation Commands

- `uv run pytest`
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv build` when packaging is affected.

## Git Rules

- Preserve existing user changes.
- Do not commit, push, merge or publish packages without explicit permission.
- Do not use destructive Git commands.
- Keep changes small enough for meaningful human review.

## Definition of Done

A task is complete when its implementation, relevant tests, documentation and validation are finished.

Never claim an operation is verified on an operating system unless it was actually tested there.