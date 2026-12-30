# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What is here

Three small Python scripts for use on Windows. They use only the standard library, so there is nothing to install besides Python 3.9 or newer.

- `organize.py`: moves the files in one folder into subfolders by type (Images, Documents, Code and so on). It does not go into existing subfolders.
- `todo.py`: to-do list in the terminal. Also holds the shared `load`, `save` and `next_id` functions.
- `todo_gui.py`: the same to-do list in a dark-themed window (tkinter), with Pending, All and Done filters. It imports from `todo.py`, so keep the two files together.

## Running on Windows

Install Python from python.org with the default options (these include tkinter). Open a terminal in this folder, then:

```
py todo_gui.py
py todo.py
py organize.py "%USERPROFILE%\Downloads" --dry-run
py organize.py "%USERPROFILE%\Downloads"
```

The `%USERPROFILE%` form is for Command Prompt. In PowerShell, write `"$HOME\Downloads"` instead.

`--dry-run` only lists what would move. There is no undo, so run it first. With no folder given, `organize.py` sorts the current folder, which would include these scripts if run from here.

## Things to know

- Both to-do apps save to `.todos.json` in the user's home folder (`C:\Users\<name>\.todos.json`), outside this repository, after every change.
- `save` writes a temporary file and then swaps it in. If the saved file can't be read, the apps say so and leave it alone; don't make them start an empty list over it.
- `organize.py` never overwrites a file (it adds `_1`, `_2`), and skips names starting with a dot, `desktop.ini`, `thumbs.db` and itself. The dot rule also protects `.todos.json`.
- There is no build step, linter or test suite. Check changes by running the scripts, with the home folder pointed at a scratch folder (`USERPROFILE` on Windows, `HOME` elsewhere) so real to-dos aren't touched.
