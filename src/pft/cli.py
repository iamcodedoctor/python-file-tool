"""Parse PFT commands and report their exit status."""

import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import version

_LISTING_FLAGS = ("-l", "-la", "-lah")
_OPERATIONS = {
    "-l": ("[PATH]", "List directory entries."),
    "-la": ("[PATH]", "List directory entries with metadata."),
    "-lah": ("[PATH]", "List directory entries with human-readable sizes."),
    "-cf": ("FILE_PATH", "Create an empty file."),
    "-cd": ("DIRECTORY_PATH", "Create a directory."),
    "-rn": ("SOURCE NEW_NAME", "Rename an entry within its directory."),
    "-cp": ("SOURCE DESTINATION", "Copy an entry."),
    "-mv": ("SOURCE DESTINATION", "Move an entry."),
    "-fd": ("PATH", "Show entry metadata."),
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface and return its operation status."""
    parser = argparse.ArgumentParser(
        prog="pft",
        description="Portable filesystem tools. File operations are pending.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version=f"pft {version('python-file-tool')}"
    )
    for flag, (operands, help_text) in _OPERATIONS.items():
        parser.add_argument(
            flag,
            dest="operations",
            action="append_const",
            const=flag,
            help=f"{operands}  {help_text}",
        )
    parser.add_argument(
        "--hidden", action="store_true", help="Include hidden entries in listings."
    )
    parser.add_argument(
        "--parents", action="store_true", help="Create missing ancestors with -cd."
    )
    parser.add_argument(
        "paths", metavar="PATH", nargs="*", help="Use -- before hyphen-leading paths."
    )

    tokens = sys.argv[1:] if argv is None else argv
    exact_flags = {*_OPERATIONS, "-h", "--help", "--version", "--hidden", "--parents"}
    # argparse can combine short options even with allow_abbrev=False.
    for token in tokens:
        if token == "--":
            break
        if token.startswith("-") and token not in exact_flags:
            parser.error(f"unrecognized option: {token!r}")

    args = parser.parse_args(tokens)
    if args.operations is None or len(args.operations) != 1:
        parser.error("specify exactly one operation")

    operation = args.operations[0]
    operands, _ = _OPERATIONS[operation]
    operand_count = len(args.paths)
    if operation in _LISTING_FLAGS:
        valid_count = operand_count <= 1
    else:
        valid_count = operand_count == len(operands.split())
    if not valid_count:
        parser.error(f"expected {operation} {operands}")
    if args.hidden and operation not in _LISTING_FLAGS:
        parser.error("--hidden is only valid with -l, -la, or -lah")
    if args.parents and operation != "-cd":
        parser.error("--parents is only valid with -cd")

    print(f"pft: {operation} is not implemented yet", file=sys.stderr)
    return 1
