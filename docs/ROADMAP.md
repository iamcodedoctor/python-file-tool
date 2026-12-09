# PFT implementation roadmap

Phases 0–2 are complete. Phases 3–6 are planned work.
Read the [requirements](REQUIREMENTS.md), [architecture](ARCHITECTURE.md) and
[decisions](DECISIONS.md) before beginning implementation.

## Phase 0 — Requirements and design

**Acceptance criteria**

- Review the complete requirements and agent instructions and inspect the
  repository, package configuration and local tooling.
- Present the proposed plan before writing the documentation.
- Record the package layout, API signatures and return types, exception
  behavior, CLI contract, filesystem risks, and platform assumptions.
- Provide acceptance criteria for every phase. Check the three documents
  for internal consistency and leave application source and packaging as
  found.

**Baseline observed on December 9, 2026.** The repository contains an
uncommitted uv scaffold with a placeholder `src/python_file_tool` package.
There are no application commands, tests or CI. The seeded README contains
an agent-style project overview. Packaging declares Python 3.12+, no
runtime dependencies and pytest/Ruff development dependencies. The local
shell is Windows PowerShell 5.1 with Git 2.54.0 and uv 0.13.10. Bare
`python` is absent from PATH. The Windows Python launcher reports a 3.12
installation but could not start it, and the existing `.venv` could not
start its configured uv-managed Python 3.12.11 interpreter. Repair or
recreate the environment in Phase 1.

## Phase 1 — Package and CLI scaffold

**Acceptance criteria**

- Establish a working Python 3.10 uv environment. Set `requires-python`
  to `>=3.10`, update `.python-version` and regenerate `uv.lock`. Configure
  `src/pft`, `py.typed`, the `pft` console script and `python -m pft`.
  Install a built wheel in an isolated Python 3.10 environment and
  smoke-test the import and both invocations from outside the repository.
- Help and version exit successfully and report the same version from both
  entry points. Tests cover missing and multiple operations, repeated
  flags, invalid modifiers, exact option tokens and hyphen-leading operands.
- Establish pytest and Ruff checks. `uv build` produces a wheel and source
  distribution, and the wheel declares no runtime dependencies.

**Verified on Windows with Python 3.10.22.** All 24 pytest cases and both
Ruff checks passed. The wheel and source distribution built successfully.
The wheel declares no runtime dependencies. In an isolated environment
outside the checkout, the wheel provided the `pft` import and typing marker,
and both entry points produced matching help and version output. Valid
filesystem commands currently report that their operations are pending
and exit with status 1. Filesystem implementation begins in Phase 2.

## Phase 2 — Listing and metadata

**Acceptance criteria**

- `-l`, `-la`, `-lah`, `-fd`, and all three inspection functions satisfy
  the documented ordering, fields, hidden-entry and formatting rules.
- Tests cover default and explicit paths, quoting with spaces, Unicode,
  empty directories, dangling links, unavailable metadata and Windows
  hidden attributes where supported. Cover the legacy Windows creation
  timestamp on Python 3.10 and birth time where available. Metadata accesses
  the link entry without opening file contents.
- The lazy iterator releases the directory handle on exhaustion, on
  failure and on explicit close. Unreadable paths and other operational
  failures exit 1 and go to stderr through the CLI.

**Verified on Windows with Python 3.10.22.** 52 pytest cases passed,
including the Windows hidden attribute, junction metadata and drive-relative
paths. Two real symlink tests were skipped because Windows denied symlink
creation for the current account. Tests with controlled link metadata cover
symlink classification and readable and unavailable targets. Both Ruff
checks passed.

`-fd` includes a recursive folder summary when given a directory.
Allocated disk usage remains a future feature.

## Phase 3 — Creation and rename

**Acceptance criteria**

- `-cf`, `-cd`, `-rn` and their library equivalents work for relative and
  absolute paths. Test both library parent options and directory creation
  with CLI `--parents`.
- Existing targets, including dangling links, are reported as errors and
  remain intact under the documented conditions. Test missing parents,
  permission errors, invalid names, regular-file suffixes, dotfiles,
  directory and link renames, and applicable case-insensitive collisions.
- Document native rename's overwrite race before release and verify
  collision handling on the three target operating systems.

## Phase 4 — Single-source copy

**Acceptance criteria**

- `-cp` and `copy` copy regular files and directory trees, implement both
  destination forms and return the actual target. File copying uses
  bounded memory and preserves contents and common supported metadata.
- Tests cover target conflicts, exclusive target creation, self and
  descendant copies including reachable aliases, supported symlinks,
  Windows junctions, unsupported file types and injected mid-copy errors.
- On failure after target creation, stderr and the library exception
  identify the source, target and copy stage. Verify the source remains
  intact and the destination is retained.

## Phase 5 — Single-source move

**Acceptance criteria**

- `-mv` and `move` share copy's destination rules and use native rename
  where possible. Only a cross-device error triggers copy and removal.
- Test both move paths, including an injected cross-device error, an
  injected copy failure that leaves the source untouched, and an injected
  source removal failure that leaves a complete destination and reports
  the removal stage. Test detected source changes, link handling and
  refusal of detectable nested mounts where applicable.
- Exercise a real cross-filesystem move where the test environment supplies
  suitable filesystems, and record any gap in coverage. Confirm no source
  is removed before the fallback copy completes.

## Phase 6 — Initial release readiness

**Acceptance criteria**

- Automated tests pass on Windows, Linux and macOS CI, using Python 3.10
  and a newer supported Python on each operating system. Capability-dependent
  tests skip only when the capability is unavailable. Use temporary fixtures and
  controlled error injection where permissions are hard to reproduce.
- Run `uv run pytest`, `uv run ruff check .`,
  `uv run ruff format --check .` and `uv build`. Clean-environment tests
  cover installation via pip, pipx and uv tool from built artifacts.
  Verify the installed import, executable and module invocation from
  outside the checkout and confirm there are no runtime dependencies.
- Provide installation instructions, CLI examples, API examples, iterator
  cleanup guidance, and the documented filesystem limitations. Check
  distribution name availability before any authorized publication.

JSON output, file creation with CLI `--parents`, multiple-source transfers
and the other future features remain outside Phases 1–6.
