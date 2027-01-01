#!/usr/bin/env python3
"""Organize files in a directory into subfolders by file type."""

import argparse
import shutil
from pathlib import Path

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


def should_skip(file: Path) -> bool:
    """Leave alone this script, hidden files (such as the to-do list data) and Windows system files."""
    name = file.name.lower()
    return file.resolve() == SCRIPT or name.startswith(".") or name in SYSTEM_FILES


def free_name(destination: Path, taken: set[Path]) -> Path:
    """Add a counter to the name if a file is already there, so nothing is overwritten."""
    candidate = destination
    counter = 1
    while candidate.exists() or candidate in taken:
        candidate = destination.with_name(f"{destination.stem}_{counter}{destination.suffix}")
        counter += 1
    return candidate


def organize(directory: Path, dry_run: bool) -> None:
    files = [f for f in directory.iterdir() if f.is_file() and not should_skip(f)]

    if not files:
        print("No files found.")
        return

    moved = 0
    taken: set[Path] = set()
    vacated: set[Path] = set()
    for src in sorted(files):
        folder = directory / get_category(src.suffix)
        dst = free_name(folder / src.name, taken)
        try:
            # In a dry run, a file that would already have moved is no longer in the way
            if folder.exists() and not folder.is_dir() and folder not in vacated:
                raise FileExistsError(f"a file named '{folder.name}' is in the way of the folder")
            if not dry_run:
                folder.mkdir(exist_ok=True)
                shutil.move(str(src), dst)
        except OSError as error:
            # For example, the file is open in another program on Windows
            print(f"  Skipped {src.name}: {error}")
            continue
        taken.add(dst)
        vacated.add(src)
        moved += 1
        print(f"  {'[dry run] ' if dry_run else ''}{src.name} -> {dst.relative_to(directory)}")

    print(f"\n{'Would move' if dry_run else 'Moved'} {moved} file(s).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Organize files into subfolders by type.")
    parser.add_argument("directory", nargs="?", default=".", help="Directory to organize (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without moving files")
    args = parser.parse_args()

    directory = Path(args.directory).resolve()
    if not directory.is_dir():
        parser.error(f"Not a directory: {directory}")

    print(f"Organizing: {directory}" + (" (dry run)" if args.dry_run else ""))
    organize(directory, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
