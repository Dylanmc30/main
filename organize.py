#!/usr/bin/env python3
"""Organize files in a directory into subfolders by file type."""

import argparse
import ctypes
import errno
import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

CATEGORIES = {
    "Images":     {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".ico", ".tiff"},
    "Videos":     {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm", ".m4v"},
    "Audio":      {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"},
    "Documents":  {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods"},
    "Text":       {".txt", ".md", ".csv", ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".log"},
    "Code":       {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".h", ".go", ".rs", ".rb", ".php", ".sh"},
    "Archives":   {".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar"},
    "Executables":{".exe", ".msi", ".deb", ".rpm", ".dmg", ".appimage"},
}


def get_category(suffix: str) -> str:
    suffix = suffix.lower()
    for category, extensions in CATEGORIES.items():
        if suffix in extensions:
            return category
    return "Other"


SCRIPT = Path(__file__).resolve()
SYSTEM_FILES = {"desktop.ini", "thumbs.db"}
LOG_NAME = ".organize_undo.jsonl"


def should_skip(file: Path) -> bool:
    """Leave alone this script, hidden files (such as the to-do list data) and Windows system files."""
    name = file.name.lower()
    return file.resolve() == SCRIPT or name.startswith(".") or name in SYSTEM_FILES


def free_name(destination: Path, taken: set[Path], vacated: frozenset[Path] = frozenset()) -> Path:
    """Add a counter to the name if a file is already there, so nothing is overwritten.

    For previews, "taken" holds names that would be used by then and "vacated" names that would be free.
    """
    candidate = destination
    counter = 1
    while candidate in taken or (os.path.lexists(candidate) and candidate not in vacated):
        candidate = destination.with_name(f"{destination.stem}_{counter}{destination.suffix}")
        counter += 1
    return candidate


def move_file(src: Path, dst: Path) -> None:
    """Move a file, copying only if the destination folder is on another drive.

    shutil.move also copies when Windows has the file locked, which leaves a second copy behind.
    """
    try:
        os.rename(src, dst)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        shutil.move(str(src), dst)


# The undo log has one JSON object per line. A "run" line starts each run, followed by
# "created" lines (a category folder), "from"/"to" lines (a move) and "failed" lines (a
# move that did not happen). Lines are written before the change they describe, so a run
# that is interrupted can still be undone.


class RunLog:
    """Appends one run to the undo log. The file is only created once there is something to record."""

    def __init__(self, directory: Path) -> None:
        self.path = directory / LOG_NAME
        self.file = None

    def write(self, entry: dict) -> None:
        if self.file is None:
            self.file = open(self.path, "a", encoding="utf-8")
            hide(self.path)
            # The blank line keeps this run apart from a line cut short by a crash
            self.file.write("\n" + json.dumps({"run": datetime.now().isoformat(" ", "seconds")}) + "\n")
        self.file.write(json.dumps(entry) + "\n")
        self.file.flush()

    def close(self) -> None:
        if self.file is not None:
            self.file.close()


def hide(path: Path) -> None:
    """Set the Windows hidden attribute; a leading dot only hides files on other systems."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetFileAttributesW(str(path), 2)


def is_plain_name(name: object) -> bool:
    return isinstance(name, str) and name not in ("", ".", "..") and Path(name).name == name


def parse_entry(line: str) -> Optional[dict]:
    """Return a log entry, or None if it is damaged or points outside the organized folder."""
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    if not isinstance(entry, dict):
        return None
    if isinstance(entry.get("run"), str) or is_plain_name(entry.get("created")):
        return entry
    target = entry.get("to", entry.get("failed"))
    if not isinstance(target, str) or target.count("/") != 1 or not all(map(is_plain_name, target.split("/"))):
        return None
    return entry if "failed" in entry or is_plain_name(entry.get("from")) else None


def load_runs(log: Path) -> list[list[dict]]:
    """Read the log as a list of runs, oldest first, leaving out runs that moved nothing."""
    if not log.exists():
        return []
    runs: list[list[dict]] = []
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        entry = parse_entry(line)
        if entry is None:
            if line.strip():
                print("  Ignored a damaged line in the undo log.")
        elif "run" in entry:
            runs.append([entry])
        elif not runs:
            print("  Ignored a damaged line in the undo log.")
        elif "failed" in entry:
            runs[-1] = [e for e in runs[-1] if e.get("to") != entry["failed"]]
        else:
            runs[-1].append(entry)
    return [run for run in runs if any("to" in entry for entry in run)]


def save_runs(log: Path, runs: list[list[dict]]) -> None:
    """Replace the log, or delete it when there is nothing left to undo."""
    if not runs:
        log.unlink()
        return
    temporary = log.with_name(log.name + ".tmp")
    temporary.write_text("".join(json.dumps(entry) + "\n" for run in runs for entry in run), encoding="utf-8")
    os.replace(temporary, log)
    hide(log)


def organize(directory: Path, dry_run: bool) -> None:
    files = [f for f in directory.iterdir() if f.is_file() and not should_skip(f)]

    if not files:
        print("No files found.")
        return

    moved = 0
    taken: set[Path] = set()
    vacated: set[Path] = set()
    log = RunLog(directory)
    try:
        for src in sorted(files):
            folder = directory / get_category(src.suffix)
            dst = free_name(folder / src.name, taken)
            target = f"{folder.name}/{dst.name}"
            new_folder = not folder.exists()
            logged = False
            try:
                # In a dry run, a file that would already have moved is no longer in the way
                if not new_folder and not folder.is_dir() and folder not in vacated:
                    raise FileExistsError(f"a file named '{folder.name}' is in the way of the folder")
                if not dry_run:
                    if new_folder:
                        log.write({"created": folder.name})
                        folder.mkdir()
                    log.write({"from": src.name, "to": target})
                    logged = True
                    move_file(src, dst)
            except OSError as error:
                # For example, the file is open in another program on Windows
                print(f"  Skipped {src.name}: {error}")
                if logged:
                    log.write({"failed": target})
                if not dry_run and new_folder and folder.is_dir():
                    folder.rmdir()
                continue
            taken.add(dst)
            vacated.add(src)
            moved += 1
            print(f"  {'[dry run] ' if dry_run else ''}{src.name} -> {dst.relative_to(directory)}")
    finally:
        log.close()

    print(f"\n{'Would move' if dry_run else 'Moved'} {moved} file(s).")


def undo(directory: Path, dry_run: bool) -> None:
    """Reverse the last recorded run. Files that can't be moved back yet stay in the log for another try."""
    log = directory / LOG_NAME
    runs = load_runs(log)
    if not runs:
        print("Nothing to undo in this folder.")
        return

    header, *entries = runs.pop()
    print(f"Run from {header['run']}:")
    prefix = "  [dry run] " if dry_run else "  "
    restored = missing = 0
    failed: list[dict] = []
    taken: set[Path] = set()
    vacated: set[Path] = set()

    try:
        # Newest first, so each folder is checked after the files that went into it
        while entries:
            entry = entries[-1]
            if "created" in entry:
                folder = directory / entry["created"]
                if any(e["to"].startswith(folder.name + "/") for e in failed if "to" in e):
                    failed.append(entry)
                elif folder.is_dir():
                    if any(item not in vacated for item in folder.iterdir()):
                        print(f"{prefix}Kept folder {folder.name}: it still has other files in it")
                    else:
                        try:
                            if dry_run:
                                vacated.add(folder)
                            else:
                                folder.rmdir()
                            print(f"{prefix}Removed empty folder {folder.name}")
                        except OSError as error:
                            print(f"{prefix}Kept folder {folder.name}: {error}")
            else:
                src = directory / entry["to"]
                original = directory / entry["from"]
                if not os.path.lexists(src):
                    missing += 1
                    print(f"{prefix}Not found, moved or deleted since: {src.relative_to(directory)}")
                else:
                    dst = free_name(original, taken, frozenset(vacated))
                    try:
                        if dry_run:
                            taken.add(dst)
                            vacated.add(src)
                        else:
                            move_file(src, dst)
                        restored += 1
                        note = "" if dst == original else f" ({original.name} already exists)"
                        print(f"{prefix}{src.relative_to(directory)} -> {dst.name}{note}")
                    except OSError as error:
                        failed.append(entry)
                        print(f"{prefix}Could not move back {src.relative_to(directory)}: {error}")
            entries.pop()
    finally:
        if not dry_run:
            left = entries + failed[::-1]
            if any("to" in entry for entry in left):
                runs.append([header] + left)
            save_runs(log, runs)

    print(f"\n{'Would move' if dry_run else 'Moved'} back {restored} file(s).", end="")
    print(f" {missing} not found." if missing else "")
    if failed:
        print("Run --undo again to retry the files that could not be moved back.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Organize files into subfolders by type.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to organize (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without moving files")
    parser.add_argument("--undo", action="store_true", help="Move the files from the last run back (add --dry-run to preview)")
    args = parser.parse_args()

    directory = Path(args.directory).resolve()
    if not directory.is_dir():
        parser.error(f"Not a directory: {directory}")

    action = undo if args.undo else organize
    print(f"{'Undoing' if args.undo else 'Organizing'}: {directory}" + (" (dry run)" if args.dry_run else ""))
    action(directory, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
