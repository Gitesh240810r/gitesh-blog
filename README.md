# Gitesh — Personal Blog

A responsive static blog with Markdown-driven articles and automatic GitHub Pages publishing.

For the full architecture, migration, automation, and verification record, see [PROCESS_SUMMARY.md](PROCESS_SUMMARY.md).

## Where content lives

The source of truth is an external Obsidian vault:

`C:\Users\gites\OneDrive\Documents\Notes`

Publish only notes in its `Blog` folder:

`C:\Users\gites\OneDrive\Documents\Notes\Blog\*.md`

Notes anywhere else in the vault stay private. The six existing posts were moved from the repo's old `posts/` folder into `Blog`; the repository history still contains them. Keep posts directly in `Blog` (the builder scans that folder, not subfolders), and keep local images next to the post or in a sibling `images` folder.

A note uses a simple frontmatter block:

```markdown
---
title: "Your post title"
date: 2026-12-24
category: "Thinking"
read: 5
cover: "images/photo.jpg"        # optional local image or https URL
description: "Optional one-line excerpt."
draft: false                     # true keeps the post out of the build
---

Your post body in Markdown: paragraphs, headings, lists, quotes, code fences,
images, links, and inline **bold**, *italic*, `code`, and [links](https://example.com).
```

Use standard Markdown image syntax for local images (`![alt](images/photo.jpg)`);
the builder does not interpret Obsidian `![[image.png]]` wiki embeds. If
`date` is missing, the file modification time is used, so set `date` when you
want a stable publish date. `category` drives the display label; other Obsidian
properties/tags are not used for categorization.

Local images are copied into `docs/images/` and the generated article paths are
rewritten. Remote covers/images are left alone.

## Run it locally

The built site lives in `docs/`:

```bash
cd gitesh-blog
python -m http.server 8000
```

Then open <http://localhost:8000/docs/>. The live site is
<https://gitesh240810r.github.io/gitesh-blog/>.

## Publish automatically

`tools/publish.json` points the publisher at the vault's `Blog` folder:

```json
{
  "posts": "C:/Users/gites/OneDrive/Documents/Notes/Blog"
}
```

`tools/auto_publish.py` watches that folder, rebuilds `docs/articles.js` and any
images, commits the generated site files, and pushes to `main`. GitHub Pages
publishes the `docs/` folder on push, so the live site updates.

Start the watcher:

```bash
cd gitesh-blog
python tools/auto_publish.py
```

Or double-click `tools/start-auto-publish.bat`. A startup shortcut is created in
your Windows startup folder so the watcher starts with Windows; the log is at
`tools/auto_publish.log`. If you move the repository, recreate the shortcut.

To build/commit/push the current vault state once:

```bash
python tools/auto_publish.py --once
```

`--once` needs the watcher to be stopped; the watcher holds a lock so two
processes cannot race. While the watcher is running, edit a note and it will
publish automatically. On failure the watcher logs the error and pauses
automatic retries; make another change (or stop it and run `--once`) to retry.

If the vault moves or the folder name changes, update the path in
`tools/publish.json`. The repository's old `posts/` folder is no longer used by
the publisher.

## How it works

1. You save a Markdown note in the vault's `Blog` folder.
2. The watcher notices the change, waits for writes to settle, and runs
   `tools/build.py`.
3. The builder turns the Markdown into article HTML and writes
   `docs/articles.js` (the data the site reads), copying local images.
4. The watcher commits the generated files and pushes to `main`.
5. GitHub Pages publishes the `docs/` folder to the public site.

A copy of an optional GitHub Pages workflow is kept at
`tools/deploy-pages.yml.example`; the live site uses Pages' `/docs` source, so
that example is not active.

The build is deterministic and skips republishing when nothing changed. A
single-instance lock prevents duplicate watchers; failed builds are not
committed.

## Customize

- Update the site identity, intro, About copy, and contact email in
  `docs/index.html` and `docs/articles.html`. The placeholder address is
  `hello@example.com`.
- Change design tokens in the `:root` CSS block.
- Add a custom domain by editing `docs/CNAME` and changing the Pages settings
  in GitHub if you use one.

The six posts in `Blog` are placeholders until you replace them with your own
writing.
