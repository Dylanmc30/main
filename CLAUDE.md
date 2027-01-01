# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What is here

Three small Python scripts, and tests for one of them, for use on Windows. They use only the standard library, so there is nothing to install besides Python 3.9 or newer.

- `organize.py`: moves the files in one folder into subfolders by type (Images, Documents, Code and so on). It does not go into existing subfolders. `--undo` reverses the last run.
- `test_organize.py`: tests for `organize.py`, using temporary folders.
- `todo.py`: to-do list in the terminal. Also holds the shared `load`, `save` and `next_id` functions.
- `todo_gui.py`: the same to-do list in a dark-themed window (tkinter), with Pending, All and Done filters. It imports from `todo.py`, so keep the two files together.

## Running on Windows

Install Python from python.org with the default options (these include tkinter). Open a terminal in this folder, then:

```
py todo_gui.py
py todo.py
py organize.py "%USERPROFILE%\Downloads" --dry-run
py organize.py "%USERPROFILE%\Downloads"
py organize.py "%USERPROFILE%\Downloads" --undo
```

The `%USERPROFILE%` form is for Command Prompt. In PowerShell, write `"$HOME\Downloads"` instead.

`--dry-run` only lists what would move, and also works with `--undo`. Running `--undo` again goes back one more run. With no folder given, `organize.py` sorts the current folder, which would include these scripts if run from here.

## Things to know

- Both to-do apps save to `.todos.json` in the user's home folder (`C:\Users\<name>\.todos.json`), outside this repository, after every change.
- `save` writes a temporary file and then swaps it in. If the saved file can't be read, the apps say so and leave it alone; don't make them start an empty list over it.
- `organize.py` never overwrites a file (it adds `_1`, `_2`), and skips names starting with a dot, `desktop.ini`, `thumbs.db` and itself. The dot rule also protects `.todos.json`.
- Each `organize.py` run is recorded in a hidden `.organize_undo.jsonl` in the organized folder; without it, that folder can't be undone. Lines are written before each move, so an interrupted run can be undone too. Runs made before `--undo` existed have no log.
- `--undo` never overwrites either (a restored file gets `_1` if its old name is taken). It reports files that are no longer where the run put them, and removes only folders that run created and that are now empty. Files it can't move, such as ones open in another program, stay in the log for the next `--undo`.
- Run the `organize.py` tests with `py -m unittest`. There is no build step or linter, and no tests for the to-do apps. Check those by running them, with the home folder pointed at a scratch folder (`USERPROFILE` on Windows, `HOME` elsewhere) so real to-dos aren't touched.
