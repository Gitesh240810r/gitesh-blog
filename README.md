# Gitesh — Personal Blog

A responsive static blog with Markdown-driven articles and automatic GitHub Pages publishing.

## Content

Write notes in `posts/*.md`. Each file gets a YAML-style frontmatter block:

```markdown
---
title: "Your post title"
date: 2026-12-24
category: "Thinking"
read: 5
cover: "images/photo.jpg"        # optional local image or https URL
description: "Optional one-line excerpt."
draft: false                     # set true to keep a post out of the build
---

Your post body in Markdown: paragraphs, headings, lists, quotes, code fences,
images, links, and inline **bold**, *italic*, `code`, and [links](https://example.com).
```

Local images can sit next to the post or in a `posts/images/` folder; the build
copies them into `docs/images/` and rewrites the paths. Posts are sorted newest
first. The homepage shows the three latest notes; `articles.html` lists them all.

## Run it locally

The built site lives in `docs/`:

```bash
cd gitesh-blog
python -m http.server 8000
```

Then open <http://localhost:8000/docs/>. (Opening `docs/index.html` directly
also works; a local server is recommended for the cleanest URLs.)

## Publish automatically

`tools/auto_publish.py` watches `posts/`, rebuilds `docs/articles.js`, commits
the result, and pushes to GitHub. GitHub Actions then rebuilds and deploys the
`docs/` folder to GitHub Pages on every push.

Start the watcher:

```bash
cd gitesh-blog
python tools/auto_publish.py
```

Or double-click `tools/start-auto-publish.bat`. A startup shortcut is created
during setup so the watcher starts with Windows; the log is at
`tools/auto_publish.log`.

To publish the current state once:

```bash
python tools/auto_publish.py --once
```

If you keep notes in another Markdown folder (for example an Obsidian vault),
point the watcher at it:

```bash
python tools/auto_publish.py --posts "C:/Users/you/Documents/vault/posts"
```

The build output stays in `docs/`, so the site source of truth remains the
prototype folder.

## How it works

1. You save a Markdown note in `posts/`.
2. The watcher notices the change, waits for writes to settle, and runs
   `tools/build.py`.
3. The builder turns the Markdown into article HTML and writes
   `docs/articles.js` (the data the site reads).
4. The watcher commits the post and build output and pushes to `main`.
5. GitHub Pages publishes the `docs/` folder to the public site (the repo is
   configured with Pages source `main` / `/docs`).

The GitHub repo is public, so GitHub Pages is available on the free plan.

## Customize

- Update the site identity, intro, About copy, and contact email in
  `docs/index.html` and `docs/articles.html`. The placeholder address is
  `hello@example.com`.
- Change design tokens in the `:root` CSS block.
- Add a custom domain by editing `docs/CNAME` and changing the Pages settings
  in GitHub if you use one.

The sample posts are placeholders until you replace them with your own writing.
