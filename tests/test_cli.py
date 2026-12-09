import subprocess
import sys
from importlib.metadata import version

import pytest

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
        (["-l"], "-l"),
        (["-la", "--hidden", "a directory"], "-la"),
        (["-lah", "--", "-draft"], "-lah"),
        (["-cf", "new file"], "-cf"),
        (["-cd", "parent/child", "--parents"], "-cd"),
        (["-rn", "--", "-source", "-new"], "-rn"),
        (["-cp", "source", "destination"], "-cp"),
        (["-mv", "source", "destination"], "-mv"),
        (["-fd", "--", "--version"], "-fd"),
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
