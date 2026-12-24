#!/usr/bin/env python3
"""Watch the blog's Markdown posts, rebuild, commit, and push.

The script uses only the Python standard library. It snapshots every file in
the posts folder, rebuilds docs/articles.js with tools/build.py when something
changes, and publishes the result to GitHub.

Usage:
    python tools/auto_publish.py                # watch and publish (default)
    python tools/auto_publish.py --once          # build/commit/push once
    python tools/auto_publish.py --posts "C:/path/to/posts"

Logs go to stdout and tools/auto_publish.log. If a push fails transiently,
the next check retries automatically.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_POSTS = ROOT / "posts"
BUILD = ROOT / "tools" / "build.py"
LOG = ROOT / "tools" / "auto_publish.log"


def find_git() -> str:
    """Find a Git executable that Python can actually launch.

    PATH can point at a MSYS/Unix git build, which Windows Python cannot run.
    Prefer the native Git for Windows installation.
    """
    override = os.environ.get("GIT_EXE")
    if override and Path(override).is_file():
        return override
    for candidate in (
        r"C:\Program Files\Git\cmd\git.exe",
        r"C:\Program Files\Git\mingw64\bin\git.exe",
        r"C:\Program Files\Git\usr\bin\git.exe",
    ):
        if Path(candidate).is_file():
            return candidate
    found = shutil.which("git")
    if found and Path(found).suffix.lower() == ".exe" and "ucrt64" not in found.lower():
        return found
    return "git"


GIT = find_git()

IGNORE_PARTS = {".git", ".obsidian", ".trash"}
IGNORE_SUFFIXES = {".tmp", ".swp", ".swx", ".lock", ".bak", ".log"}
IGNORE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
RETRY_DELAY = 15.0


def log(message: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def run(command, cwd=ROOT, check=True):
    """Run a command, log its output, and optionally raise on failure."""
    printable = " ".join(str(part) for part in command)
    log(f"$ {printable}")
    result = subprocess.run(
        [str(part) for part in command],
        cwd=cwd,
        text=True,
        capture_output=True,
    )
    if result.stdout.strip():
        log(result.stdout.strip())
    if result.stderr.strip():
        log(result.stderr.strip())
    if check and result.returncode != 0:
        raise RuntimeError(f"command failed ({result.returncode}): {printable}")
    return result


def git(*args, check=True):
    return run([GIT, *args], check=check)


def snapshot(posts: Path) -> dict[str, tuple[int, int]]:
    """Return relative path -> (mtime_ns, size) for all relevant files."""
    state: dict[str, tuple[int, int]] = {}
    if not posts.is_dir():
        return state
    for path in posts.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(posts)
        if any(part in IGNORE_PARTS for part in relative.parts):
            continue
        if path.name in IGNORE_NAMES or path.suffix.lower() in IGNORE_SUFFIXES:
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        state[str(relative)] = (stat.st_mtime_ns, stat.st_size)
    return state


def ensure_git_ready() -> None:
    if not (ROOT / ".git").exists():
        raise RuntimeError(
            "Not a git repository. Initialize it first:\n"
            "  git init -b main\n"
            "  git add -A\n"
            "  git commit -m 'Initial blog'\n"
            "  gh repo create gitesh-blog --public --source=. --remote=origin --push"
        )
    name = git("config", "user.name", check=False).stdout.strip()
    email = git("config", "user.email", check=False).stdout.strip()
    if not name or not email:
        raise RuntimeError(
            "Git identity is not configured. Run:\n"
            "  git config --global user.name 'Your Name'\n"
            "  git config --global user.email 'you@example.com'"
        )
    remotes = git("remote", check=False).stdout.split()
    if not remotes:
        raise RuntimeError(
            "No git remote. Add the GitHub remote, for example:\n"
            "  git remote add origin https://github.com/Gitesh240810r/gitesh-blog.git"
        )


def stage_paths(posts: Path) -> None:
    """Stage the posts (if inside the repo) plus generated files."""
    paths = []
    for candidate in (posts, ROOT / "docs" / "articles.js", ROOT / "docs" / "images"):
        if candidate.exists():
            try:
                paths.append(candidate.relative_to(ROOT))
            except ValueError:
                pass
    if paths:
        git("add", "--", *map(str, paths))
    else:
        git("add", "-A")


def publish(posts: Path, message: str | None = None) -> bool:
    """Build, commit, and push. Returns True when there was nothing to do or the push succeeded."""
    ensure_git_ready()
    run([sys.executable, str(BUILD), "--posts", posts, "--images", ROOT / "docs" / "images"])
    stage_paths(posts)

    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        log("No changes to publish.")
        return True

    commit_message = message or f"Publish: {datetime.now():%Y-%m-%d %H:%M}"
    git("commit", "-m", commit_message)

    for attempt in range(1, 4):
        result = git("push", check=False)
        if result.returncode == 0:
            log("Pushed to origin.")
            return True
        log(f"Push failed (attempt {attempt}); rebasing and retrying.")
        git("pull", "--rebase", check=False)
    raise RuntimeError("Could not push after 3 attempts. Check the remote and authentication.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-build and publish blog posts to GitHub.")
    parser.add_argument("--posts", default=str(DEFAULT_POSTS), help="Folder containing Markdown posts (default: posts/)")
    parser.add_argument("--interval", type=float, default=1.0, help="Poll interval in seconds (default: 1.0)")
    parser.add_argument("--debounce", type=float, default=2.0, help="Settle time after a change in seconds (default: 2.0)")
    parser.add_argument("--once", action="store_true", help="Build, commit, and push once, then exit")
    parser.add_argument("--message", help="Commit message for --once")
    args = parser.parse_args()

    posts = Path(args.posts).expanduser().resolve()
    if not posts.is_dir():
        log(f"Post folder not found: {posts}")
        return 2

    if args.once:
        try:
            publish(posts, args.message)
        except Exception as exc:
            log(f"Error: {exc}")
            return 1
        return 0

    try:
        ensure_git_ready()
    except Exception as exc:
        log(f"Startup error: {exc}")
        return 1

    log(f"Watching {posts} every {args.interval:g}s (debounce {args.debounce:g}s). Ctrl+C to stop.")
    try:
        publish(posts, "Initial publish")
    except Exception as exc:
        log(f"Initial publish skipped/failed: {exc}")

    last_good = snapshot(posts)
    last_attempt = 0.0

    while True:
        time.sleep(max(0.25, args.interval))
        current = snapshot(posts)
        if current == last_good:
            continue
        if time.monotonic() - last_attempt < RETRY_DELAY:
            continue

        last_attempt = time.monotonic()
        log("Change detected; waiting for writes to settle...")
        time.sleep(max(0.25, args.debounce))
        current = snapshot(posts)
        if current == last_good:
            continue

        try:
            publish(posts, f"Publish: {datetime.now():%Y-%m-%d %H:%M}")
            last_good = snapshot(posts)
        except Exception as exc:
            log(f"Publish failed: {exc}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        log("Stopped.")
        raise SystemExit(0)
