# GitHub Sync

A Windows desktop app that keeps local folders in sync with GitHub repositories — across multiple accounts — with AI-generated commit messages from a local LLM.

## Features

- **Multi-profile:** link any number of local folders to GitHub repositories, each with its own author name and email.
- **Live change detection:** watches each folder (via `watchdog`) and shows a tray notification when there are uncommitted changes.
- **One-click commit & push:** stages, commits and pushes using GitPython.
- **Local AI commit messages:** sends the diff to a local [LM Studio](https://lmstudio.ai/) server (`http://127.0.0.1:1234`) — your code never leaves your machine.
- **Encrypted token storage:** your GitHub Personal Access Token is encrypted locally with Fernet (`cryptography`).
- **Repository management:** create or delete GitHub repositories from inside the app.
- **Smart launcher:** guarantees a single running instance and cleans up leftover processes.

## Requirements

- Windows 10/11
- Python 3.10+
- A local MongoDB server on `localhost:27017` (stores profiles and settings)
- Optional: LM Studio running its local server for AI commit messages

## Installation

```bash
git clone https://github.com/mmhassanin/Github-sync-project.git
cd Github-sync-project
pip install -r requirements.txt
python launcher.py
```

## Project structure

```
launcher.py            # single-instance launcher
src/main.py            # UI entry point
src/core/              # git operations, profiles (MongoDB), folder watcher
src/ui/                # CustomTkinter app and dialogs
src/utils/             # config & encryption, GitHub API, local AI helper, shortcuts
```

## Security notes

- The PAT is encrypted with a key stored in `~/.github_sync_app/.secret.key`. Keep that file private.
- The token is injected into the `origin` remote URL of each linked local repository (in `.git/config`, which is never committed). Treat linked folders as private on shared machines.

## Contributing

Issues and pull requests are welcome. Please open an issue first to discuss larger changes.

## License

[MIT](LICENSE)
