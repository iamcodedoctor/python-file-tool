"""Parse PFT commands and report their exit status."""

import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import version
from typing import TextIO

from . import PFTError, get_file_details, list_files
from .output import escape_text, format_details, format_listing

_LISTING_FLAGS = ("-l", "-la", "-lah")
_TABLE_FLAGS = {"-lat": "-la", "-laht": "-lah", "-fdt": "-fd"}
_OPERATIONS = {
    "-l": ("[PATH]", "List directory entries."),
    "-la": ("[PATH]", "List directory entries with metadata."),
    "-lah": ("[PATH]", "List directory entries with human-readable sizes."),
    "-cf": ("FILE_PATH", "Create an empty file."),
    "-cd": ("DIRECTORY_PATH", "Create a directory."),
    "-rn": ("SOURCE NEW_NAME", "Rename an entry within its directory."),
    "-cp": ("SOURCE DESTINATION", "Copy an entry."),
    "-mv": ("SOURCE DESTINATION", "Move an entry."),
    "-fd": ("PATH", "Show entry metadata and folder totals."),
}


def _print(text: str, stream: TextIO) -> None:
    try:
        print(text, file=stream)
    except UnicodeEncodeError as error:
        # Some redirected streams on Windows use a legacy code page.
        encoding = stream.encoding or error.encoding
        print(text.encode(encoding, "backslashreplace").decode(encoding), file=stream)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface and return its operation status."""
    parser = argparse.ArgumentParser(
        prog="pft",
        description="Portable filesystem tools. Listing and metadata are available.",
        allow_abbrev=False,
    )
    if sys.version_info >= (3, 14):
        parser.color = False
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
        "-t",
        dest="table",
        action="store_true",
        help="Show a bordered table with -la, -lah, or -fd. Shortcuts: -lat, -laht, -fdt.",
    )
    parser.add_argument(
        "paths", metavar="PATH", nargs="*", help="Use -- before hyphen-leading paths."
    )

    tokens = sys.argv[1:] if argv is None else argv
    exact_flags = {
        *_OPERATIONS,
        "-h",
        "--help",
        "--version",
        "--hidden",
        "--parents",
        "-t",
    }
    normalized = []
    # argparse can combine short options even with allow_abbrev=False.
    for index, token in enumerate(tokens):
        if token == "--":
            normalized.extend(tokens[index:])
            break
        if token in _TABLE_FLAGS:
            normalized.extend((_TABLE_FLAGS[token], "-t"))
        else:
            if token.startswith("-") and token not in exact_flags:
                parser.error(f"unrecognized option: {token!r}")
            normalized.append(token)

    args = parser.parse_args(normalized)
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
    if args.table and operation not in _TABLE_FLAGS.values():
        parser.error("-t is only valid with -la, -lah, or -fd")

    try:
        if operation in _LISTING_FLAGS:
            path = args.paths[0] if args.paths else "."
            entries = list_files(path, include_hidden=args.hidden)
            for row in format_listing(
                entries,
                detailed=operation != "-l",
                human_readable=operation == "-lah",
                table=args.table,
            ):
                _print(row, sys.stdout)
        elif operation == "-fd":
            details = get_file_details(args.paths[0])
            _print(format_details(details, table=args.table), sys.stdout)
            summary = details.directory_summary
            if summary is not None and summary.skipped_count:
                _print("pft: folder scan is incomplete", sys.stderr)
                return 1
        else:
            print(f"pft: {operation} is not implemented yet", file=sys.stderr)
            return 1
    except (OSError, PFTError) as error:
        _print(f"pft: {escape_text(str(error))}", sys.stderr)
        return 1
    return 0
