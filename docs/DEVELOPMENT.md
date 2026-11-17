# shankompare — Development Guide

## Environment setup

Prerequisite: Python 3.12+ (`python --version` / `python3 --version`).

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

### Ubuntu (bash)

```bash
sudo apt install python3-venv libxcb-cursor0   # libxcb-cursor0 is required by Qt 6
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
```

## Dependencies

Runtime:

| Package | Purpose |
|---|---|
| PySide6 | Qt 6 GUI toolkit |
| paramiko | SSH/SFTP client |
| keyring | Store SFTP passwords in Windows Credential Manager / GNOME Keyring |
| platformdirs | Per-OS config directory resolution |

Development (`[dev]` extra): pytest, ruff.

## Day-to-day commands

```
python -m shankompare      # run the app
pytest                     # run all tests
pytest tests/test_vfs.py   # run one test file
ruff check .               # lint
ruff format .              # format
```

## Testing notes

- Core layers (`vfs`, `compare`, `sessions`) have no Qt dependency — test them headless.
- The VFS contract test suite runs against every `FileSystem` implementation; run it against `SftpFileSystem` manually with a real server (a Docker `atmoz/sftp` container works well) — it is skipped unless the `SHANKOMPARE_TEST_SFTP_*` environment variables are set, documented in `tests/test_sftp_fs.py`.
- Comparer tests use an in-memory fake `FileSystem`, so no fixtures on disk.

## Packaging

Single-file PyInstaller build (run on the target OS — PyInstaller does not cross-compile):

```
pip install -e .[dev,package]
pyinstaller packaging/shankompare.spec --noconfirm
```

The result is one self-contained executable: `dist/shankompare.exe` (Windows) or `dist/shankompare` (Ubuntu). Copy that single file anywhere — it has no sidecar folders. First launch takes a few extra seconds while the bundle unpacks itself to a temp directory.

## Working on this repo with Codex or Claude Code

- Open the repository root as your workspace. Codex reads `AGENTS.md` directly, and Claude Code imports it through `CLAUDE.md`. Keep shared commands, conventions, and release status in `AGENTS.md`.
- Codex discovers project skills in `.agents/skills/`. Claude Code uses `.claude/skills/`. When editing a skill, update both copies.
- For a new milestone or any multi-file feature, start in **plan mode** (in Claude Code, Shift+Tab or `--permission-mode plan`) so the approach is agreed before code is written.
- Commit early and often; Claude Code's review tooling (`/code-review`) and checkpoints work off git.
- After a feature lands, update the relevant docs (REQUIREMENTS tags, ROADMAP checkmarks) in the same session.
