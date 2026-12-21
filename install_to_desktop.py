"""Install a local review copy and a desktop launcher on Windows."""

import ctypes
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


FILES = (".gitignore", "README.md", "requirements.txt", "start.cmd")
DIRECTORIES = ("finance", "docs", "tests", ".venv")
LAUNCHER = '@echo off\ncall "%~dp0finance-manager\\start.cmd"\n'


def desktop_directory():
    buffer = ctypes.create_unicode_buffer(260)
    desktop_folder = 0x0010
    status = ctypes.windll.shell32.SHGetFolderPathW(None, desktop_folder, None, 0, buffer)
    if status != 0:
        raise OSError("Could not locate the Windows desktop.")
    return Path(buffer.value)


def copy_database(source, destination):
    destination.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(destination)) as copy:
        original.backup(copy)


def install(source, desktop):
    destination = desktop / "finance-manager"
    launcher = desktop / "Finance Manager.cmd"
    if destination.exists() or launcher.exists():
        raise FileExistsError("A Finance Manager folder or launcher already exists on the desktop.")

    with tempfile.TemporaryDirectory(prefix="finance-setup-", dir=desktop) as temporary:
        staged = Path(temporary) / "finance-manager"
        staged.mkdir()
        for name in FILES:
            shutil.copy2(source / name, staged / name)
        for name in DIRECTORIES:
            if (source / name).is_dir():
                shutil.copytree(source / name, staged / name, ignore=shutil.ignore_patterns("__pycache__"))
        database = Path("instance") / "finance.sqlite3"
        if (source / database).is_file():
            copy_database(source / database, staged / database)
        staged.rename(destination)

    with launcher.open("x", encoding="ascii") as output:
        output.write(LAUNCHER)
    return launcher


if __name__ == "__main__":
    try:
        launcher = install(Path(__file__).resolve().parent, desktop_directory())
    except OSError as error:
        raise SystemExit(str(error)) from error
    print(f"Installed. Open the desktop launcher: {launcher}")
