import errno
import os
import stat
import sys
from contextlib import closing, contextmanager
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from pft import (
    DirectorySummary,
    Entry,
    FileDetails,
    InvalidPathError,
    get_file_details,
    iter_files,
    list_files,
)


def test_list_files_is_sorted_nonrecursive_and_typed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "archive.tar.gz").write_bytes(b"abc")
    (tmp_path / ".env").touch()
    (tmp_path / "Folder.ext").mkdir()
    (tmp_path / "Folder.ext" / "child").touch()

    directory, archive = list_files()
    assert isinstance(archive, Entry)
    assert [directory.name, archive.name] == ["Folder.ext", "archive.tar.gz"]
    assert directory.kind == "directory"
    assert directory.extension is directory.size_bytes is None
    assert archive.kind == "file"
    assert archive.path == tmp_path / "archive.tar.gz"
    assert archive.extension == ".gz"
    assert archive.size_bytes == 3
    assert archive.modified_at.tzinfo is timezone.utc
    with pytest.raises(FrozenInstanceError):
        archive.size_bytes = 0

    hidden, *_ = list_files(tmp_path, include_hidden=True)
    assert hidden.name == ".env"
    assert hidden.extension is None


def test_hidden_directory_can_be_listed_explicitly(tmp_path):
    directory = tmp_path / ".hidden"
    directory.mkdir()
    (directory / "item").touch()
    assert [entry.name for entry in list_files(directory)] == ["item"]


def test_recursive_folder_summary_counts_files_without_reading_contents(
    tmp_path, monkeypatch
):
    hidden = tmp_path / ".hidden"
    hidden.mkdir()
    (hidden / "data.bin").write_bytes(b"abc")
    (tmp_path / "empty").touch()
    empty_folder = tmp_path / "empty-folder"
    empty_folder.mkdir()

    def deny_open(*args, **kwargs):
        pytest.fail("directory summary opened file contents")

    with monkeypatch.context() as context:
        for name in ("builtins.open", "io.open", "os.open"):
            context.setattr(name, deny_open)
        details = get_file_details(tmp_path)

    assert details.size_bytes is None
    assert details.directory_summary == DirectorySummary(3, 2, 2, 0)
    assert get_file_details(empty_folder).directory_summary == DirectorySummary(
        0, 0, 0, 0
    )


def test_recursive_folder_summary_reports_unreadable_subtree(tmp_path, monkeypatch):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "private").write_bytes(b"hidden")
    (tmp_path / "public").write_bytes(b"abc")
    real_scandir = os.scandir

    def scan(path):
        if path == blocked:
            raise PermissionError("access denied")
        return real_scandir(path)

    with monkeypatch.context() as context:
        context.setattr("pft.inspection.os.scandir", scan)
        summary = get_file_details(tmp_path).directory_summary
        with pytest.raises(PermissionError, match="access denied"):
            get_file_details(blocked)

    assert summary == DirectorySummary(3, 1, 0, 1)


def test_file_details_use_stat_without_opening_contents(tmp_path, monkeypatch):
    file = tmp_path / "file.txt"
    file.write_bytes(b"test")
    info = file.stat()

    def deny_open(*args, **kwargs):
        pytest.fail("inspection opened file contents")

    with monkeypatch.context() as context:
        for name in ("builtins.open", "io.open", "os.open"):
            context.setattr(name, deny_open)
        details = get_file_details(file)

    assert isinstance(details, FileDetails)
    assert details.path == file
    assert details.size_bytes == 4
    assert details.accessed_at == datetime.fromtimestamp(info.st_atime, timezone.utc)
    assert details.modified_at == datetime.fromtimestamp(info.st_mtime, timezone.utc)
    assert not details.is_symlink
    assert details.link_target is None
    assert details.directory_summary is None

    if os.name == "posix":
        assert details.mode == stat.S_IMODE(info.st_mode)
        assert (details.uid, details.gid) == (info.st_uid, info.st_gid)
    else:
        assert details.mode is details.uid is details.gid is None
    birth_time = getattr(info, "st_birthtime", None)
    if birth_time is None and os.name == "nt" and sys.version_info < (3, 12):
        birth_time = info.st_ctime
    expected = (
        None if birth_time is None else datetime.fromtimestamp(birth_time, timezone.utc)
    )
    assert details.created_at == expected


def test_reported_birth_time_takes_precedence(tmp_path, monkeypatch):
    monkeypatch.setattr(
        Path,
        "lstat",
        lambda path: SimpleNamespace(
            st_mode=stat.S_IFREG,
            st_size=0,
            st_uid=0,
            st_gid=0,
            st_mtime=100,
            st_atime=None,
            st_ctime=200,
            st_birthtime=0,
        ),
    )
    details = get_file_details(tmp_path)
    assert details.accessed_at is None
    assert details.created_at == datetime.fromtimestamp(0, timezone.utc)


@pytest.mark.parametrize("value", ["", "file\0name"])
def test_invalid_paths(value):
    with pytest.raises(InvalidPathError):
        get_file_details(value)
    with pytest.raises(InvalidPathError):
        list_files(value)


@pytest.mark.parametrize("value", [b"filename", 123])
def test_non_string_paths_raise_type_error(value):
    with pytest.raises(TypeError):
        get_file_details(value)


def test_directory_argument_must_be_a_real_directory(tmp_path):
    file = tmp_path / "file"
    file.touch()
    with pytest.raises(NotADirectoryError) as error:
        list_files(file)
    assert Path(error.value.filename) == file
    with pytest.raises(FileNotFoundError):
        get_file_details(tmp_path / "missing")


@pytest.mark.skipif(os.name != "nt", reason="Windows drive-relative paths")
def test_drive_relative_path_returns_an_absolute_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    file = tmp_path / "item"
    file.touch()
    assert get_file_details(f"{tmp_path.drive}item").path == file


def _symlink(path, target, *, directory=False):
    try:
        path.symlink_to(target, target_is_directory=directory)
    except NotImplementedError:
        pytest.skip("symlinks are unavailable")
    except OSError as error:
        if error.errno in (errno.EACCES, errno.EPERM, errno.ENOSYS, errno.ENOTSUP) or (
            getattr(error, "winerror", None) in (1, 50, 1314)
        ):
            pytest.skip(f"symlink creation is unavailable: {error}")
        raise


def test_dangling_symlink_is_listed_as_a_link(tmp_path):
    link = tmp_path / "dangling.txt"
    _symlink(link, "missing.txt")

    [entry] = list_files(tmp_path)
    details = get_file_details(link)
    assert entry.kind == details.kind == "symlink"
    assert details.path == link
    assert details.extension is details.size_bytes is None
    assert details.is_symlink
    assert details.link_target == "missing.txt"
    assert details.modified_at == datetime.fromtimestamp(
        link.lstat().st_mtime, timezone.utc
    )


def test_directory_symlink_is_not_a_listing_root(tmp_path):
    target = tmp_path / "directory"
    target.mkdir()
    link = tmp_path / "alias"
    _symlink(link, target, directory=True)
    with pytest.raises(NotADirectoryError):
        list_files(link)


def test_recursive_folder_summary_skips_directory_and_file_symlinks(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    file = outside / "data.txt"
    file.write_bytes(b"outside")
    _symlink(root / "directory link", outside, directory=True)
    _symlink(root / "file link", file)

    assert get_file_details(root).directory_summary == DirectorySummary(0, 0, 0, 0)
    assert get_file_details(root / "directory link").directory_summary is None


@pytest.mark.parametrize("readable", [True, False])
def test_link_details_use_link_metadata_even_without_creation_privileges(
    tmp_path, monkeypatch, readable
):
    def readlink(path):
        assert path == tmp_path / "link"
        if not readable:
            raise PermissionError("link target unavailable")
        return "./missing"

    monkeypatch.setattr(
        Path,
        "lstat",
        lambda path: SimpleNamespace(
            st_mode=stat.S_IFLNK,
            st_mtime=1,
            st_ctime=2,
            st_uid=0,
            st_gid=0,
        ),
    )
    monkeypatch.setattr("pft.inspection.os.readlink", readlink)

    details = get_file_details(tmp_path / "link")
    assert details.is_symlink
    assert details.kind == "symlink"
    assert details.size_bytes is None
    assert details.link_target == ("./missing" if readable else None)


@pytest.mark.skipif(os.name != "nt", reason="Windows directory junctions")
def test_windows_junction_is_inspected_without_following(tmp_path):
    winapi = pytest.importorskip("_winapi")
    create_junction = getattr(winapi, "CreateJunction", None)
    if create_junction is None:
        pytest.skip("junction creation is unavailable")
    target = tmp_path / "directory"
    target.mkdir()
    junction = tmp_path / "alias"
    try:
        create_junction(str(target), str(junction))
    except OSError as error:
        if getattr(error, "winerror", None) in (1, 5, 50, 1314):
            pytest.skip(f"junction creation is unavailable: {error}")
        raise

    entries = list_files(tmp_path)
    assert [entry.kind for entry in entries] == ["junction", "directory"]
    details = get_file_details(junction)
    assert details.path == junction
    assert details.kind == "junction"
    assert not details.is_symlink
    assert details.directory_summary is None
    assert details.link_target is not None
    assert Path(details.link_target).samefile(target)
    with pytest.raises(NotADirectoryError):
        list_files(junction)
    (target / "data.txt").write_bytes(b"test")
    assert get_file_details(tmp_path).directory_summary == DirectorySummary(4, 1, 1, 0)


@pytest.mark.skipif(os.name != "nt", reason="Windows hidden attribute")
def test_windows_hidden_attribute(tmp_path):
    import ctypes

    file = tmp_path / "hidden.txt"
    file.touch()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    set_attributes = kernel.SetFileAttributesW
    set_attributes.argtypes = (ctypes.c_wchar_p, ctypes.c_uint32)
    set_attributes.restype = ctypes.c_int
    attributes = file.stat().st_file_attributes
    if not set_attributes(str(file), attributes | stat.FILE_ATTRIBUTE_HIDDEN):
        error = ctypes.get_last_error()
        if error in (1, 50):
            pytest.skip("the filesystem does not support the hidden attribute")
        raise ctypes.WinError(error)

    assert list_files(tmp_path) == []
    assert [entry.name for entry in list_files(tmp_path, include_hidden=True)] == [
        file.name
    ]


@pytest.mark.parametrize("completion", ["exhausted", "closed", "failed"])
def test_iterator_is_lazy_and_closes_its_scan(tmp_path, monkeypatch, completion):
    (tmp_path / "file").touch()
    real_scandir = os.scandir
    scans = []

    def deny_stat(*, follow_symlinks):
        assert not follow_symlinks
        raise PermissionError("entry metadata unavailable")

    @contextmanager
    def track_scan(path):
        with real_scandir(path) as scan:
            scans.append(scan)
            yield (
                iter([SimpleNamespace(name="file", stat=deny_stat)])
                if completion == "failed"
                else scan
            )

    monkeypatch.setattr("pft.inspection.os.scandir", track_scan)
    with closing(iter_files(tmp_path)) as entries:
        assert scans == []
        if completion == "closed":
            assert next(entries).name == "file"
            entries.close()
        elif completion == "exhausted":
            assert [item.name for item in entries] == ["file"]
        else:
            with pytest.raises(PermissionError, match="entry metadata"):
                next(entries)
        assert len(scans) == 1
        with pytest.raises(StopIteration):
            next(scans[0])
