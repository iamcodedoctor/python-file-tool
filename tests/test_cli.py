import io
import os
import re
import subprocess
import sys
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path
from unicodedata import normalize

import pytest

from pft import DirectorySummary, get_file_details
from pft.cli import main


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        ([], "exactly one operation"),
        (["-l", "-fd", "file"], "exactly one operation"),
        (["-l", "-l"], "exactly one operation"),
        (["-cf"], "expected -cf FILE_PATH"),
        (["-l", "one", "two"], "expected -l [PATH]"),
        (["-rn", "source"], "expected -rn SOURCE NEW_NAME"),
        (["-cf", "file", "--parents"], "--parents is only valid with -cd"),
        (["-fd", "--hidden", "file"], "--hidden is only valid"),
        (["-ll"], "unrecognized option"),
        (["-lahh"], "unrecognized option"),
        (["-l", "--hid"], "unrecognized option"),
        (["-l", "-draft"], "unrecognized option"),
        (["-l", "-t"], "-t is only valid"),
        (["-fd", "--recursive", "directory"], "unrecognized option"),
        (["-lat", "-laht"], "exactly one operation"),
    ],
)
def test_invalid_command(argv, message, capsys):
    with pytest.raises(SystemExit) as error:
        main(argv)

    output = capsys.readouterr()
    assert error.value.code == 2
    assert output.out == ""
    assert message in output.err


@pytest.mark.parametrize(
    ("argv", "operation"),
    [
        (["-cf", "new file"], "-cf"),
        (["-cd", "parent/child", "--parents"], "-cd"),
        (["-rn", "--", "-source", "-new"], "-rn"),
        (["-cp", "source", "destination"], "-cp"),
        (["-mv", "source", "destination"], "-mv"),
    ],
)
def test_valid_command_reaches_scaffold(argv, operation, capsys):
    assert main(argv) == 1

    output = capsys.readouterr()
    assert output.out == ""
    assert f"{operation} is not implemented yet" in output.err


@pytest.mark.parametrize("flag", ["--help", "--version"])
def test_informational_commands(flag, capsys):
    with pytest.raises(SystemExit) as info:
        main([flag])

    output = capsys.readouterr()
    assert info.value.code == 0
    assert output.err == ""
    if flag == "--help":
        assert "usage: pft " in output.out
        assert "--hidden" in output.out
        assert "--parents" in output.out
        assert all(shortcut in output.out for shortcut in ("-lat", "-laht", "-fdt"))
    else:
        assert output.out.strip() == f"pft {version('python-file-tool')}"


def test_module_entry_point(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "pft", "--version"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"pft {version('python-file-tool')}"
    assert result.stderr == ""


def test_basic_listing_uses_cwd_and_hides_dotfiles(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "z.txt").touch()
    (tmp_path / "A.txt").touch()
    (tmp_path / ".secret").touch()
    (tmp_path / "folder").mkdir()
    (tmp_path / "folder" / "child").touch()

    assert main(["-l"]) == 0
    output = capsys.readouterr()
    assert output.out.splitlines() == ["A.txt", "folder", "z.txt"]
    assert output.err == ""


def test_listing_hyphen_leading_directory_and_hidden_option(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "-draft"
    directory.mkdir()
    (directory / ".secret").touch()

    assert main(["-l", "--hidden", "--", "-draft"]) == 0
    assert capsys.readouterr().out == ".secret\n"


@pytest.mark.parametrize(("flag", "size"), [("-la", "2560"), ("-lah", "2.5 KiB")])
def test_detailed_listing_fields(tmp_path, capsys, flag, size):
    (tmp_path / "report.txt").write_bytes(b"x" * 2560)
    (tmp_path / "folder").mkdir()

    assert main([flag, str(tmp_path)]) == 0
    output = capsys.readouterr()
    headings, folder, report = (
        re.split(r" {2,}", row) for row in output.out.splitlines()
    )
    assert headings[:3] == ["Name", "Type", "Bytes" if flag == "-la" else "Size"]
    assert headings[3:] == ["Modified (UTC)", "Extension", "Permissions", "UID", "GID"]
    assert len(folder) == len(report) == 8
    assert folder[:3] == ["folder", "directory", "-"]
    assert folder[4] == "-"
    assert report[:3] == ["report.txt", "file", size]
    assert report[3].endswith("+00:00")
    assert report[4] == ".txt"
    if os.name != "posix":
        assert report[5:] == ["-", "-", "-"]
    assert output.err == ""


@pytest.mark.parametrize(
    ("shortcut", "flag", "size"),
    [("-lat", "-la", "2560"), ("-laht", "-lah", "2.5 KiB")],
)
def test_bordered_listings_support_shortcuts_and_table_option(
    tmp_path, capsys, shortcut, flag, size
):
    (tmp_path / "報告.txt").write_bytes(b"x" * 2560)
    (tmp_path / "plain.txt").touch()

    assert main([shortcut, str(tmp_path)]) == 0
    shortcut_output = capsys.readouterr()
    assert main([flag, "-t", str(tmp_path)]) == 0
    assert capsys.readouterr() == shortcut_output
    assert shortcut_output.err == ""

    border, headings, divider, plain, report, bottom = shortcut_output.out.splitlines()
    assert border == divider == bottom
    assert headings.startswith("| Name")
    assert "| plain.txt |" in plain
    assert "| 報告.txt  |" in report
    assert [cell.strip() for cell in report[1:-1].split("|")][:3] == [
        "報告.txt",
        "file",
        size,
    ]


@pytest.mark.parametrize("flag", ["-l", "-la", "-lah", "-lat", "-laht"])
def test_empty_listing(tmp_path, capsys, flag):
    assert main([flag, str(tmp_path)]) == 0
    assert capsys.readouterr() == ("", "")


def test_details_keep_raw_and_human_sizes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "--version").write_bytes(b"x" * 512)

    assert main(["-fd", "--", "--version"]) == 0
    output = capsys.readouterr()
    fields = dict(row.split(": ", 1) for row in output.out.splitlines())
    assert fields["Name"] == "--version"
    assert Path(fields["Path"]).samefile(tmp_path / "--version")
    assert fields["Type"] == "file"
    assert fields["Size (bytes)"] == "512"
    assert fields["Size"] == "512 B"
    assert "Extension" not in fields
    assert "Link target" not in fields
    assert "Folder size" not in fields
    assert fields["Symbolic link"] == "no"
    assert output.err == ""


@pytest.mark.parametrize("flags", [["-fd"], ["-fd", "-t"], ["-fdt"]])
def test_details_omit_unavailable_fields_and_keep_zero_values(
    tmp_path, monkeypatch, capsys, flags
):
    path = tmp_path / "empty.txt"
    path.touch()
    details = replace(
        get_file_details(path),
        accessed_at=None,
        created_at=None,
        mode=None,
        uid=0,
        gid=None,
    )
    monkeypatch.setattr("pft.cli.get_file_details", lambda path: details)

    assert main([*flags, str(path)]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    if flags != ["-fd"]:
        lines = output.out.splitlines()
        assert lines[0] == lines[2] == lines[-1]
        headings, *rows = [
            line[1:-1].split("|") for line in lines if line.startswith("|")
        ]
        assert [heading.strip() for heading in headings] == ["Field", "Value"]
        fields = {label.strip(): value.strip() for label, value in rows}
    else:
        fields = dict(line.split(": ", 1) for line in output.out.splitlines())
    assert fields["UID"] == fields["Size (bytes)"] == "0"
    assert fields["Size"] == "0 B"
    assert fields["Extension"] == ".txt"
    assert fields["Symbolic link"] == "no"
    assert {"Accessed", "Created", "Permissions", "GID", "Link target"}.isdisjoint(
        fields
    )


@pytest.mark.parametrize("flag", ["-fd", "-fdt"])
def test_recursive_folder_summary(tmp_path, capsys, flag):
    child = tmp_path / "child"
    child.mkdir()
    (child / "data.bin").write_bytes(b"x" * 2560)
    (tmp_path / ".empty").touch()

    assert main([flag, str(tmp_path)]) == 0
    output = capsys.readouterr()
    if flag == "-fdt":
        fields = dict(
            [cell.strip() for cell in row[1:-1].split("|")]
            for row in output.out.splitlines()
            if row.startswith("|")
        )
    else:
        fields = dict(row.split(": ", 1) for row in output.out.splitlines())
    assert fields["Folder size (bytes)"] == "2560"
    assert fields["Folder size"] == "2.5 KiB"
    assert fields["Files"] == "2"
    assert fields["Subfolders"] == "1"
    assert output.err == ""


def test_incomplete_folder_summary_reports_partial_result(
    tmp_path, monkeypatch, capsys
):
    details = replace(
        get_file_details(tmp_path), directory_summary=DirectorySummary(512, 1, 0, 2)
    )

    monkeypatch.setattr("pft.cli.get_file_details", lambda path: details)
    assert main(["-fd", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert "Folder size: 512 B\n" in output.out
    assert "Scan status: incomplete\nSkipped paths: 2\n" in output.out
    assert "folder scan is incomplete" in output.err


@pytest.mark.parametrize("flag", ["-l", "-fd"])
def test_missing_path_exits_with_operational_error(tmp_path, capsys, flag):
    assert main([flag, str(tmp_path / "missing")]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "missing" in output.err


def test_permission_error_uses_stderr(monkeypatch, capsys):
    def deny(*args, **kwargs):
        raise PermissionError("access denied")

    monkeypatch.setattr("pft.cli.list_files", deny)
    assert main(["-l"]) == 1
    assert capsys.readouterr() == ("", "pft: access denied\n")


@pytest.mark.parametrize(
    ("encoding", "name", "escaped"),
    [
        ("ascii", "報告\u2028file", r"\u5831\u544a\u2028file"),
        ("cp437", "¤\u2028file", r"\xa4\u2028file"),
    ],
)
def test_listing_escapes_control_characters_on_legacy_stream(
    tmp_path, monkeypatch, encoding, name, escaped
):
    directory = tmp_path / name
    directory.mkdir()
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding=encoding, newline="\n")
    monkeypatch.setattr(sys, "stdout", stream)

    assert main(["-l", str(tmp_path)]) == 0
    stream.flush()
    assert buffer.getvalue().decode(encoding) == escaped + "\n"


@pytest.mark.parametrize("as_module", [True, False])
def test_entry_points_list_paths_with_spaces_and_unicode(tmp_path, as_module):
    directory = tmp_path / "café reports"
    directory.mkdir()
    (directory / "résumé.txt").touch()
    executable = Path(sys.executable).with_name("pft.exe" if os.name == "nt" else "pft")
    command = [sys.executable, "-m", "pft"] if as_module else [str(executable)]

    result = subprocess.run(
        [*command, "-l", directory.name],
        cwd=tmp_path,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    assert normalize("NFC", result.stdout) == "résumé.txt\n"
    assert result.stderr == ""
