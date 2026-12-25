# Blog Automation — Process Summary

| | |
|---|---|
| **Project** | Gitesh personal blog |
| **Repository** | <https://github.com/Gitesh240810r/gitesh-blog> |
| **Live site** | <https://gitesh240810r.github.io/gitesh-blog/> |
| **Summary date** | 2026-12-25 |
| **Status** | Implemented, tested, and live |
| **Source of truth** | `C:\Users\gites\OneDrive\Documents\Notes\Blog` |
| **Generated site** | `docs/` |
| **Verified content commit** | `1af148e` — “Document optional Pages workflow example” |

> This is a root-level project note. It is not part of the Pages `docs/` build, so publishing the site does not depend on it.

---

## 1. What the project is

The blog is a **static site** with no frontend framework:

- `docs/index.html` — homepage with a featured post, latest three notes, category filters, search, an About section, light/dark theme, responsive layout, and a mobile menu.
- `docs/articles.html` — full archive with search and category filters.
- `docs/articles.js` — generated data file (`window.articles = [...]`) that the pages read at runtime.
- `docs/images/` — generated local images, copied from the vault.
- Article pages are rendered in the browser from `articles.js` using a reader view; no per-post HTML files are generated.
- The site uses plain HTML/CSS/JavaScript, Google Fonts, and CSS custom properties for the theme. It supports reduced motion and responsive layouts.

The repository is the deployment source for GitHub Pages. Pages is configured to publish the `docs/` folder. The live site is served from `main` when generated files are pushed.

The current build contains **six entries** (the six existing posts are placeholders until replaced with original writing). The live site has 6 entries and no test posts.

---

## 2. Starting point and why the pipeline changed

The blog originally kept its source in the repository under `posts/*.md`. A small Python build turned those posts into `docs/articles.js`, and GitHub Pages published `docs/`. That worked, but it meant writing blog posts through the repository/editor workflow rather than in the Obsidian vault.

The process was changed so that:

1. The **Obsidian vault** remains the source of truth.
2. Only notes in `C:\Users\gites\OneDrive\Documents\Notes\Blog` are published.
3. Notes elsewhere in the vault stay private and are not read by the builder.
4. The repository’s old `posts/` folder is retired; its contents remain in Git history.
5. A local watcher builds and publishes when a note changes, without a separate manual build step.

The six existing posts were moved into the vault’s `Blog` folder. The repo still contains the site generator, publisher, launcher, README, and generated `docs/` output.

### Tradeoffs and design choices

- **External source:** convenient for Obsidian editing and keeps private notes out of the deployable repo, but it makes the Windows absolute path part of the configuration and requires the vault to be available.
- **Generated `articles.js` instead of per-post HTML:** one simple data file drives a static site; no server-side templating or per-page build; easy search/filter and a lightweight reader. The tradeoff is that article content is rendered by browser JavaScript.
- **Local watcher instead of GitHub Actions:** gives near-real-time publishing and uses the existing Git credentials. The tradeoff is that the watcher must be running; an optional GitHub Pages workflow is kept in `tools/deploy-pages.yml.example` but is not active.
- **Lock, debounce, and commit-on-change:** prevents duplicate watchers, partial writes, and unnecessary commits. Builds are deterministic and skipped when the output is unchanged.
- **Committing generated files:** GitHub Pages can publish directly from the repository without a separate deploy step. The generated output is build output, while the vault remains the editable source.

---

## 3. Architecture

```text
Obsidian vault
C:\Users\gites\OneDrive\Documents\Notes\Blog\*.md
        |
        |  file changes (poll + snapshot + debounce)
        v
tools/auto_publish.py
  - single-instance lock
  - builds with tools/build.py
  - stages generated files
  - commits "Publish: ..." and pushes to main
        |
        |  git push
        v
GitHub repo (main)
        |
        |  GitHub Pages, source = /docs
        v
Live site
https://gitesh240810r.github.io/gitesh-blog/
```

### File map

```text
gitesh-blog/
├── README.md
├── PROCESS_SUMMARY.md          # this file
├── docs/
│   ├── index.html              # homepage template/UI
│   ├── articles.html           # archive page UI
│   ├── articles.js             # generated article data
│   ├── images/                 # generated local images
│   └── README.md
├── tools/
│   ├── build.py                # Markdown -> docs/articles.js
│   ├── auto_publish.py         # watcher, lock, commit, push
│   ├── publish.json            # configured posts folder
│   ├── start-auto-publish.bat  # Windows launcher
│   ├── deploy-pages.yml.example# optional inactive Pages workflow
│   └── auto_publish.log        # local log (ignored by Git)
├── posts/                      # retired/empty; history retains old files
└── .gitignore
```

### `tools/publish.json`

The publisher reads this file for the posts folder:

```json
{
  "posts": "C:/Users/gites/OneDrive/Documents/Notes/Blog"
}
```

Paths may be absolute or relative to the repository. The current value is the absolute Windows path to the vault’s `Blog` folder. If the vault moves, update this file.

### `tools/build.py`

The builder is standard-library Python and has no third-party dependencies.

Key behavior:

- Reads every `*.md` file directly in the configured posts folder (not subfolders).
- Parses a simple YAML-style frontmatter block delimited by `---`.
- Converts a supported Markdown subset to HTML:
  - paragraphs, ATX headings, unordered/ordered lists, blockquotes, fenced code, thematic breaks, images, and inline bold/italic/strikethrough/links/code.
  - Raw HTML is escaped, so notes cannot inject markup.
  - Dangerous URL schemes (`javascript:`, `vbscript:`, `file:`) are neutralized; http/https/mailto/data image and protocol-relative URLs are allowed.
- Computes a slug from the filename, not the title.
- Uses `title`, `date`, `category` (or `categories`), `read`, `cover`, and `description` frontmatter.
- If `date` is missing, uses the file modification date.
- If `category` is missing, uses `Uncategorized`.
- If `read` is a number, renders it as `N MIN READ`; if it is a string, uses the string.
- If `description` is missing, generates an excerpt from the body text.
- If no cover is set, generates a category-based SVG placeholder cover.
- If a local cover or image is supplied, resolves it from the repository root, the post’s folder, a sibling `images` folder, or the repo’s `images` folder, copies it to `docs/images/<slug>-<filename>`, and rewrites the Markdown/HTML path.
- Remote images are left alone.
- Excludes posts with `draft: true` or `published: false`.
- Sorts articles by date and title, newest first.
- Handles duplicate slugs by appending `-2`, `-3`, etc.
- Writes `docs/articles.js` atomically via a `.js.tmp` file and `os.replace`.
- Supports `--check`, which exits `0` when `docs/articles.js` is current and `1` when it is stale.

The generated data objects contain: `slug`, `title`, `date`, `label`, `category`, `read`, `excerpt`, `cover`, `body`, and `text`. The site uses the first seven for display and `body`/`text` for the reader/search.

The build’s Markdown support is deliberately small. It is not a full Markdown engine. Obsidian `![[image.png]]` wiki embeds are not converted; use standard Markdown image syntax such as `![alt](images/photo.jpg)`.

### `tools/auto_publish.py`

The watcher is also standard-library Python.

Key behavior:

- Reads `tools/publish.json` for the posts folder; falls back to the old `posts/` folder if the config is missing.
- Polls every 1 second by default, with a 2-second settle/debounce after a detected change.
- Snapshots every relevant file by relative path and `(mtime_ns, size)`.
- Ignores `.git`, `.obsidian`, `.trash`, `.tmp`, `.swp`, `.swx`, `.lock`, `.bak`, `.log`, `.DS_Store`, `Thumbs.db`, and `desktop.ini`.
- Uses an exclusive lock file (`tools/.auto_publish.lock`) containing the PID. A second watcher is rejected with “Another watcher is already running.” A stale lock whose PID is no longer alive is removed.
- Verifies that the repository has a Git identity and a remote before publishing.
- On startup, performs an initial publish.
- On a change, waits for writes to settle, rebuilds, stages the generated files plus the posts folder if it is inside the repo, commits when there are staged changes, and pushes.
- If there are no staged changes and no unpushed commits, it logs `No changes to publish.` and does not create an empty commit.
- Push failures retry up to three times with `git pull --rebase`; if all attempts fail, it logs and leaves the local commit for the next retry/operation.
- On build/publish failure, it logs the error and pauses automatic retries. It sets the last-good snapshot to the current source, so the next source change can trigger a retry. While stopped, `--once` can retry manually.
- `--once` builds, commits, and pushes once, then exits. It requires the watcher to be stopped because of the lock.
- Logs to stdout and `tools/auto_publish.log`.
- Finds a usable Git executable; prefers the native Git for Windows installation over a possible MSYS/Unix `git` on PATH. `GIT_EXE` can override it.

### `tools/start-auto-publish.bat`

A Windows launcher that:

- Changes to the repository root.
- Checks that `python` is on `PATH`.
- Checks that `tools/publish.json` exists.
- Runs `python tools/auto_publish.py`.
- Pauses and shows the exit code when the watcher stops.

A startup shortcut was created at:

`C:\Users\gites\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\Gitesh Blog Auto-publish.lnk`

It points to the `.bat` and uses the repository as its working directory. If the repository moves, recreate the shortcut.

### `tools/deploy-pages.yml.example`

This is an optional GitHub Actions workflow that would rebuild and deploy via Pages. It is **not active**: the live site uses GitHub Pages’ `/docs` source. It is kept as a reference/alternative if the project later moves to CI-based deployment.

### `README.md` and `docs/README.md`

The root README documents the vault source, frontmatter, local preview, watcher, `--once`, config, and customization. `docs/README.md` is a short pointer to the same information.

---

## 4. End-to-end process

1. **Create or edit a note** in Obsidian at
   `C:\Users\gites\OneDrive\Documents\Notes\Blog\<name>.md`.
2. **Add frontmatter** (optional but recommended):
   ```markdown
   ---
   title: "Your post title"
   date: 2026-12-25
   category: "Thinking"
   read: 5
   cover: "images/photo.jpg"
   description: "Optional one-line excerpt."
   draft: false
   ---
   ```
3. **Write Markdown** in the body. Use standard Markdown; local images can be referenced with standard image syntax and should live next to the post or in a sibling `images` folder.
4. **Save the note.** The watcher notices the change, waits for writes to settle, and runs `tools/build.py`.
5. **Build:** the builder reads all posts, excludes drafts, generates `docs/articles.js`, and copies local images.
6. **Stage and commit:** the watcher stages `docs/articles.js` and `docs/images/` (and the posts folder if it is inside the repo). If there are changes, it commits with a message like `Publish: 2026-12-25 10:05`.
7. **Push:** the watcher pushes to `main`. If the push fails, it retries with a rebase up to three times.
8. **Publish:** GitHub Pages builds/serves the `docs/` folder.
9. **Live update:** the site reads the new `articles.js` and displays the new post/entry.

If nothing changed, the watcher logs `No changes to publish.` and makes no commit. If the build fails, it makes no commit/push and pauses automatic retries; fix the source or run `--once` while stopped.

### Frontmatter reference

| Key | Behavior |
|---|---|
| `title` | Display title; falls back to the filename with dashes/underscores replaced by spaces. |
| `date` | Publication date; supports ISO-like and several common formats. Falls back to file modification time. |
| `category` / `categories` | Display category; first value used; falls back to `Uncategorized`. |
| `read` | Optional reading-time override. A number becomes `N MIN READ`; a string is used as-is. If omitted, the builder estimates from word count at 200 words/minute. |
| `cover` | Optional local image or remote URL. Local covers are copied into `docs/images/` and rewritten. If omitted, a category-based SVG placeholder is used. |
| `description` | Optional excerpt. If omitted, a short excerpt is generated from the body. |
| `draft` | `true` excludes the post from the build. |
| `published` | `false` also excludes the post. |

`slug` is derived from the filename, not the title. Keep filenames unique and stable; changing a filename changes the slug and generated image names.

### Content rules and limits

- Keep posts directly in `Blog`; the builder does not recurse into subfolders.
- Use standard Markdown image syntax. Obsidian wiki embeds are not supported.
- Raw HTML in Markdown is escaped by the builder.
- The Markdown subset is small: paragraphs, headings, lists, quotes, fenced code, thematic breaks, images, and inline formatting. Complex Markdown extensions, tables, footnotes, and custom shortcodes are not guaranteed.
- The six current posts are placeholders; replace them with original writing.
- The vault should remain accessible. If OneDrive is offline or the folder is unavailable, the watcher will log an error/pause rather than publish partial data.

---

## 5. Chronology

The repository history shows the transition from the original repo-based blog to the vault-driven pipeline.

| Commit | Date | Change |
|---|---|---|
| `cb9e222` | 2026-12-24 | Blog prototype with Markdown publishing workflow |
| `dbd9e08` | 2026-12-24 | Use Pages source folder instead of a workflow |
| `230981b` | 2026-12-24 | Document Pages source publishing |
| `d820de2` | 2026-12-24 | Fix Git executable discovery for Windows |
| `224d1c3` | 2026-12-24 | Publish: 2026-12-24 21:43 |
| `9eed2ce` | 2026-12-24 | Publish: 2026-12-24 21:44 |
| `d9f5baa` | 2026-12-25 | Move blog source to Obsidian vault and add external publisher |
| `749b111` | 2026-12-25 | Publish: 2026-12-25 09:52 (temporary smoke post added) |
| `f7f70f8` | 2026-12-25 | Publish: 2026-12-25 09:53 (temporary smoke post removed) |
| `1af148e` | 2026-12-25 | Document optional Pages workflow example |

The two “Publish” commits around `749b111`/`f7f70f8` were smoke-test commits: a temporary note was added, then removed, to verify that the vault watcher detected the change, built, committed, and pushed. The final build contains 6 entries.

---

## 6. Verification performed

The following checks were run on the final setup:

- **Python syntax:** `python -m py_compile tools/build.py tools/auto_publish.py` passed.
- **Build freshness:** `python tools/build.py --check` reported the generated `docs/articles.js` up to date.
- **Manual build/publish:** `python tools/auto_publish.py --once` exited `0`, built 6 entries, staged no changes, and logged `No changes to publish.`
- **Watcher smoke test:** added a temporary note; the watcher built and committed `749b111`, then pushed. Removed the note; the watcher built and committed `f7f70f8`, then pushed. Final `docs/articles.js` contained 6 entries, and the working tree was clean.
- **Lock:** a second watcher was started while the first was running. It exited with code `1` and logged `Another watcher is already running`, confirming the single-instance guard.
- **Failure behavior:** an invalid UTF-8 note caused a build failure. The watcher logged `Publish failed` and `Automatic retries paused`, and did **not** commit or push; the repo remained at the prior commit. After removing the bad file, `--once` rebuilt 6 entries and reported `No changes to publish.`
- **Live site:** `articles.js` on the live site contained 6 entries and no temporary post. Desktop at 1440px and mobile at 390px had no horizontal overflow. GitHub Pages reported a successful build for `1af148e`, and the live site returned HTTP 200.
- **Repository state:** working tree clean; HEAD `1af148e` at the time of the verified content state.

If this summary is committed as a new root-only commit, the site content remains at the same 6 entries; the new commit does not alter `docs/` or the published data.

---

## 7. Operating the pipeline

### Start or stop

Start:

```bash
cd C:\Users\gites\Documents\gitesh-blog
python tools/auto_publish.py
```

Or double-click:

`C:\Users\gites\Documents\gitesh-blog\tools\start-auto-publish.bat`

Or use the Windows startup shortcut. Stop the watcher with `Ctrl+C` in its terminal. The log is:

`C:\Users\gites\Documents\gitesh-blog\tools\auto_publish.log`

### Publish once

Stop the watcher first, then run:

```bash
python tools/auto_publish.py --once
```

The watcher holds a lock; `--once` while the watcher is running will be rejected.

### Build only

```bash
python tools/build.py
python tools/build.py --check
```

`--check` exits `0` when `docs/articles.js` is current and `1` when it is stale.

### Local preview

```bash
cd C:\Users\gites\Documents\gitesh-blog
python -m http.server 8000
```

Open <http://localhost:8000/docs/>.

### Configure the source

Edit `tools/publish.json`:

```json
{
  "posts": "C:/Users/gites/OneDrive/Documents/Notes/Blog"
}
```

Use forward slashes or escaped backslashes; the current file uses forward slashes. If the vault moves, update the path. If the posts folder is inside the repository, the watcher can stage the source too; with the current external vault, it stages generated files only.

### Common situations

- **Watcher does not start:** check that Python is installed and on `PATH`, that `tools/publish.json` exists, and that the posts folder exists. The launcher prints an error and pauses.
- **Second watcher says another is running:** a watcher is already active. Stop the old terminal/process before starting another. If the lock is stale, the watcher removes a lock whose PID is no longer alive.
- **Build fails:** check the log and the note. Invalid UTF-8, an unsupported/ambiguous Markdown construct, a missing local cover, or an inaccessible posts folder can stop the build. Failed builds are not committed/pushed.
- **Push fails:** the watcher retries with a rebase up to three times. If it still fails, check the remote, authentication, and branch; a local commit may remain unpushed for the next attempt.
- **Vault unavailable:** ensure OneDrive/sync is healthy and the `Blog` folder is accessible. The watcher should not publish partial data; fix the path or restore access and trigger a retry/change.
- **Repository moved:** recreate the startup shortcut and make sure the `.bat`/script paths are valid. The `publish.json` vault path may need updating if the vault moved too.
- **Site stale in browser:** hard-refresh or check that the latest commit was pushed and Pages rebuilt. The live site reads `docs/articles.js`, so a new publish should update the entries without a per-post redeploy.

### Security and data notes

- The repository does not store a GitHub token or password; Git authentication uses the machine’s Git credential helper.
- The build escapes raw HTML and neutralizes dangerous URL schemes, reducing injected-markup risk from note content.
- Generated `docs/articles.js` and images are committed so Pages can publish them; the vault remains the editable source.
- `tools/auto_publish.log` and the lock file are local/ignored; the log may contain paths and command output, so do not share it publicly if it contains sensitive paths.
- The absolute vault path in `tools/publish.json` is environment-specific, not a secret.

---

## 8. Limitations and possible next steps

Current scope:

- Only top-level `*.md` files in the configured posts folder; no recursion into subfolders.
- No Obsidian wiki embeds (`![[...]]`), tables, footnotes, or a full Markdown extension pipeline.
- No RSS feed, sitemap, comments, analytics, or search backend; search/filter is client-side over the generated data.
- No image optimization, responsive variants, or automatic WebP/AVIF conversion.
- No active GitHub Actions deployment; the optional workflow is only an example. The local watcher must be running for automatic publishing.
- Windows-centric path/Git assumptions; the code uses standard library Python and Git for Windows.
- The six posts are samples; the site content should be replaced with original writing.

Useful future extensions:

- Recursive posts and per-folder slugs.
- Obsidian embed/link conversion and tag/series support.
- Image optimization and responsive `srcset`.
- RSS/sitemap generation and a real search index.
- Automated tests for the Markdown/build/publish pipeline.
- Optional CI deployment instead of/in addition to the local watcher.
- Notifications or a status file when a publish fails.

---

## 9. Quick reference

**Add a post:** create `Blog\<name>.md` with frontmatter and Markdown → save → watcher builds/commits/pushes → verify live site.

**Start watcher:** `python tools/auto_publish.py` or double-click `tools\start-auto-publish.bat`.

**Publish once:** stop watcher, then `python tools/auto_publish.py --once`.

**Check freshness:** `python tools/build.py --check`.

**View log:** `tools\auto_publish.log`.

**Live site:** <https://gitesh240810r.github.io/gitesh-blog/>

**Repository:** <https://github.com/Gitesh240810r/gitesh-blog>

**Source vault:** `C:\Users\gites\OneDrive\Documents\Notes\Blog`

**Generated site:** `C:\Users\gites\Documents\gitesh-blog\docs\`
