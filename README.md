# <img src="src/shankompare/resources/icons/shankompare.svg" width="32" height="32" alt=""> shankompare

[![CI](https://github.com/djshanko/shankompare/actions/workflows/ci.yml/badge.svg)](https://github.com/djshanko/shankompare/actions/workflows/ci.yml)

A lightweight, cross-platform file and folder comparison tool for **Windows** and **Ubuntu**, focused on the workflow of comparing local folders against **SFTP servers**.

Built as a personal, trimmed-down alternative to Beyond Compare 5: instead of reimplementing every feature, shankompare concentrates on the comparison workflows actually used day to day, on top of an architecture that leaves room to grow.

## Features

### Current (v0.3.7)

- **Folder compare** — live-streaming side-by-side tree of two folders (local ↔ local, local ↔ SFTP, SFTP ↔ SFTP) with color-highlighted differences, a multi-select display filter, select-by-status for batch operations, next/previous-difference navigation, expand/collapse all, and a fast Refresh that only re-reads files whose size or modified time changed
- **SFTP support** — named connection profiles, password and private-key authentication, credentials in the OS keyring, remote folder browser, automatic re-prompt on auth failure, and an opt-in remote-clock-offset correction for servers whose clock skews modified times
- **Flexible comparison criteria** — last modified time (with tolerance), size, file content (CRC32 by default, or byte-by-byte; authoritative when on, so a mere timestamp difference triggers a read rather than a false "different"), filename case sensitivity, plus include and exclude filters (name globs — quoted when they contain spaces — size range, date window)
- **Synchronization** — mirror either direction or update both sides (newer wins), always with a confirmed plan first
- **Text compare** — side-by-side diff with within-line highlighting, line-number gutters, encoding/EOL detection, show-only-differences, word wrap, inline editing with live recompare and undo/redo, copy sections between sides, save back preserving encoding, and unsaved-edit protection (`*` tab marker plus a save/discard prompt on close, refresh, or exit)
- **Hex compare** — binary files open as a side-by-side hex dump with per-byte difference highlighting
- **Archives as folders** — compare `.zip`/`.tar[.gz|.bz2|.xz]` files (local or SFTP) read-only as if they were folders
- **File operations** — copy, delete, rename, and timestamp sync straight from the folder tree, queued in the background with progress; copy either side's full paths to the clipboard
- **Sessions & themes** — save/load comparisons (including filters) as named sessions; light, dark, or follow-OS theme
- **Built-in help** — user manual and release notes under the Help menu

### Planned

FTP/FTPS, SSH-agent auth, resumable transfers, patch viewer, syntax highlighting, find & replace, and more — see [docs/ROADMAP.md](docs/ROADMAP.md).

## Requirements

- Python 3.12 or newer
- Windows 11 or Ubuntu 22.04+ (other Linux distributions likely work but are untested)

## Quick Start

```
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows;  Ubuntu: source .venv/bin/activate
pip install -e .
python -m shankompare
```

Developers: see [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## License

Released under the [MIT License](LICENSE).
