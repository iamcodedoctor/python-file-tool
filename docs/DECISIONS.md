# PFT technical decisions

These decisions establish the Phase 0 design. [Architecture](ARCHITECTURE.md)
defines the resulting API and CLI contracts. [Roadmap](ROADMAP.md) records when
each decision will be validated.

| ID | Decision | Rationale and consequence |
| --- | --- | --- |
| D01 | Use Python 3.10 as the minimum and retain uv and `uv_build`. | Set the package and tooling baseline in Phase 1. Use a Windows reparse-tag check available in Python 3.10 for junction detection. Creation time uses the available platform fields described below. |
| D02 | Keep `python-file-tool` as the working distribution name and use `pft` for imports and both CLI entry points. | Keep the current build setup and configure the import module name explicitly. Confirm registry availability before publication. The scaffold's placeholder import has no documented compatibility contract. |
| D03 | Use synchronous typed functions, immutable entry models and native filesystem exceptions. | The same operations serve library and CLI callers. Add PFT exceptions for policy failures and incomplete mutations. Use a sorted eager listing for deterministic CLI output and a closeable generator for bounded-memory iteration. |
| D04 | Reserve creation and copy targets exclusively. Use native rename after a collision check for rename and same-filesystem move. | Windows native rename rejects an existing target. On POSIX, Python exposes native rename semantics that may replace a compatible target that appears after validation. The initial design assumes no concurrent external writes to the affected source, destination or ancestors. An atomic no-clobber guarantee under concurrent POSIX writes would require a different implementation and a scope decision before claiming support for that use. |
| D05 | Inspect final links as entries, copy symlinks as links and avoid descending through link-like entries. | This handles dangling links and avoids accidental traversal outside directory trees. Relative link text is preserved and may resolve differently after relocation. Recreating links depends on filesystem capabilities and Windows permissions. Reject junctions and unsupported reparse points during copy, including a cross-device move fallback. Native rename may relocate recognized junctions as entries. |
| D06 | Preserve common metadata on copy where the platform permits it. | Attempt mode and access/modification times where supported. ACLs, owners, extended attributes, resource forks, Windows alternate data streams, birth times, sparse layout and hard-link relationships have no portable preservation guarantee. Missing capabilities are acceptable. An actual I/O failure applying supported metadata is reported, including as partial when the destination exists. |
| D07 | Leave a failed transfer's destination in place and report the stage. | Automatic removal could discard useful data or entries added externally. Cross-device moves remove the source only after a complete copy, and a removal failure can leave source entries and the finished destination. Crash recovery and transactional rollback are outside the initial scope. |
| D08 | Treat `-la` and `-lah` as PFT modes. Keep the documented vocabulary. | `--hidden` opts into dot names and Windows hidden attributes. `--parents` belongs to directory creation in the initial CLI. The proposed library signature supports `parents=True` for file creation, with the corresponding CLI flag deferred. |
| D09 | Apply suffix preservation to regular files only. | Preserve only the final suffix when the new name has none. Reject trailing dots or spaces on new names for predictable Windows behavior. Reject same-entry and case-insensitive alias collisions, so case-only renames on case-insensitive filesystems require a distinct intermediate name. Extension removal is deferred. |
| D10 | Keep CLI output plain text, with optional borders for detailed output. | Sort by exact names across locales. Represent absent metadata with `None` in the library, a dash in detailed listings, and omitted fields in file details. Format human-readable sizes only in presentation. JSON is deferred. |

## Platform constraints and assumptions

- Windows, Linux and macOS are release targets. OS permissions, open-file
  behavior, case sensitivity, Unicode normalization, reserved names, path
  length and timestamp resolution vary by filesystem and host. Leave those
  rules to the host except for documented PFT validation. Test capabilities
  instead of inferring support from an OS name.
- Birth time is optional. Prefer `st_birthtime` where available. Use
  `st_ctime` as a creation timestamp only on Windows with Python 3.10 or 3.11,
  where it has that documented meaning. POSIX ctime measures metadata change.
  Access times can be stale or suppressed by mount policy. Windows mode bits
  do not provide an ACL or ownership model.
  [Python 3.10 stat documentation](https://docs.python.org/3.10/library/os.html#os.stat_result),
  [Python 3.12 stat documentation](https://docs.python.org/3.12/library/os.html#os.stat_result)
- The resolved-path and identity checks for directory transfers depend on
  what the filesystem exposes. Aliases, changing tree contents and mount
  boundaries may evade these checks. Copy and cross-device move assume a
  stable tree during the operation. PFT uses ordinary user permissions and
  does not provide filesystem isolation.
- Verify the platform behavior used by D04–D06 during implementation.
  [Native rename](https://docs.python.org/3.10/library/os.html#os.rename),
  [Windows reparse tags](https://docs.python.org/3.10/library/stat.html#stat.IO_REPARSE_TAG_MOUNT_POINT),
  [Metadata copying limits](https://docs.python.org/3.10/library/shutil.html#shutil.copy2)

The publication name remains open until the registry check. File creation
with CLI `--parents`, no-clobber behavior under concurrent POSIX writes, and
preservation beyond common metadata are outside the proposed initial
contract. If any become release requirements, settle the contract before
implementing the affected phase.
