#!/usr/bin/env python3
"""
Build docs/articles.js from the Markdown posts in posts/.

Usage:
    python tools/build.py             # build
    python tools/build.py --check     # exit 1 if docs/articles.js is stale

Frontmatter (YAML-style, the subset Obsidian writes):
    ---
    title: Post title
    date: 2026-12-24
    category: Thinking
    cover: images/photo.jpg      # local path or https://...
    description: Optional one-line excerpt.
    read: 4                     # optional override, e.g. "4 MIN READ"
    ---

Supported Markdown: paragraphs, ATX headings, lists, quotes, fenced code,
thematic breaks, images, and inline bold/italic/strikethrough/links/code.
Raw HTML is escaped, so notes cannot inject markup into the site.
"""

import argparse
import html
import json
import os
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

READING_SPEED = 200
FALLBACK_CATEGORY = "Uncategorized"
PLACEHOLDER = "\u0000"
IMAGE_LINK = re.compile(r"!\[([^\]]*)\]\(\s*(?:<([^>]*)>|([^)\s]*))\s*\)")
LINK_LINK = re.compile(r"\[([^\]]*)\]\(\s*(?:<([^>]*)>|([^)\s]*))\s*\)")

CONFIG = Path(__file__).resolve().parent / "publish.json"


def configured_posts() -> Path:
    """Return the configured posts folder, defaulting to the legacy posts/."""
    repo_root = Path(__file__).resolve().parent.parent
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        value = data.get("posts")
        if value:
            path = Path(value).expanduser()
            return path if path.is_absolute() else (repo_root / path)
    except (OSError, ValueError):
        pass
    return repo_root / "posts"


# ---------------------------------------------------------------------------
# Frontmatter
# ---------------------------------------------------------------------------

def parse_frontmatter(text):
    text = text.lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            end = i
            break
    if end is None:
        return {}, text
    meta = {}
    for line in lines[1:end]:
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        elif value.startswith("[") and value.endswith("]"):
            value = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
        elif value.lower() in ("true", "false"):
            value = value.lower() == "true"
        meta[key] = value
    body = "\n".join(lines[end + 1:])
    return meta, body


def first_value(meta, *keys, default=None):
    for key in keys:
        if key in meta:
            value = meta[key]
            if isinstance(value, list):
                value = value[0] if value else default
            if value not in (None, ""):
                return value
    return default


def parse_date(value, fallback):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for candidate in (text[:10], text):
        try:
            return datetime.fromisoformat(candidate).date()
        except ValueError:
            pass
    for fmt in ("%Y/%m/%d", "%d %B %Y", "%B %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return fallback


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return slug or "post"


# ---------------------------------------------------------------------------
# Inline Markdown
# ---------------------------------------------------------------------------

def safe_url(url):
    url = url.strip().strip("<>")
    if not url:
        return None
    lowered = url.lower()
    if lowered.startswith(("javascript:", "vbscript:", "file:")):
        return None
    if lowered.startswith(("http://", "https://", "//", "mailto:", "data:image/")):
        return url
    if "://" in lowered:
        return None
    return url


def inline_markdown(text):
    source = html.escape(text, quote=False)
    codes, images, links = [], [], []

    def take_code(match):
        codes.append(match.group(1))
        return f"{PLACEHOLDER}C{len(codes) - 1}{PLACEHOLDER}"

    def take_image(match):
        alt = match.group(1) or ""
        src = match.group(2) or match.group(3) or ""
        images.append((alt, src))
        return f"{PLACEHOLDER}I{len(images) - 1}{PLACEHOLDER}"

    def take_link(match):
        links.append((match.group(1), match.group(2) or match.group(3) or ""))
        return f"{PLACEHOLDER}L{len(links) - 1}{PLACEHOLDER}"

    source = re.sub(r"`([^`\n]*)`", take_code, source)
    source = IMAGE_LINK.sub(take_image, source)
    source = LINK_LINK.sub(take_link, source)
    source = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", source)
    source = re.sub(r"__(.+?)__", r"<strong>\1</strong>", source)
    source = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<em>\1</em>", source)
    source = re.sub(r"(?<!_)_([^_\n]+?)_(?!_)", r"<em>\1</em>", source)
    source = re.sub(r"~~(.+?)~~", r"<del>\1</del>", source)

    def restore_code(match):
        return f"<code>{html.escape(codes[int(match.group(1))])}</code>"

    def restore_image(match):
        alt, src = images[int(match.group(1))]
        safe = safe_url(src)
        if safe is None:
            return f"<span class=\"broken-image\">{html.escape(alt)}</span>"
        return f"<img src=\"{html.escape(safe, quote=True)}\" alt=\"{html.escape(alt, quote=True)}\" loading=\"lazy\">"

    def restore_link(match):
        label, url = links[int(match.group(1))]
        safe = safe_url(url)
        if safe is None:
            return label
        return f"<a href=\"{html.escape(safe, quote=True)}\">{label}</a>"

    source = re.sub(f"{PLACEHOLDER}C(\\d+){PLACEHOLDER}", restore_code, source)
    source = re.sub(f"{PLACEHOLDER}I(\\d+){PLACEHOLDER}", restore_image, source)
    source = re.sub(f"{PLACEHOLDER}L(\\d+){PLACEHOLDER}", restore_link, source)
    return source


# ---------------------------------------------------------------------------
# Block Markdown
# ---------------------------------------------------------------------------

def image_figure(alt, src):
    return (f"<figure class=\"md-figure\"><img src=\"{html.escape(src, quote=True)}\" "
            f"alt=\"{html.escape(alt, quote=True)}\" loading=\"lazy\"></figure>")


def markdown_to_html(markdown):
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        if line.startswith("```"):
            language = line[3:].strip()
            buffer = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buffer.append(lines[i])
                i += 1
            i += 1
            code = html.escape("\n".join(buffer))
            lang = f' class="language-{html.escape(language, quote=True)}"' if language else ""
            out.append(f"<pre><code{lang}>{code}</code></pre>")
            continue

        heading = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{inline_markdown(heading.group(2))}</h{level}>")
            i += 1
            continue

        if re.match(r"^(\*\s*){3,}$|^(-\s*){3,}$|^(_\s*){3,}$", line):
            out.append("<hr>")
            i += 1
            continue

        if line.startswith(">"):
            buffer = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buffer.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote>{inline_markdown(' '.join(buffer))}</blockquote>")
            continue

        list_match = re.match(r"^([-*+])\s+(.*)$", line)
        ordered_match = re.match(r"^(\d+)[.)]\s+(.*)$", line)
        if list_match or ordered_match:
            ordered = bool(ordered_match)
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines):
                current = lines[i].strip()
                match = (re.match(r"^(\d+)[.)]\s+(.*)$", current) if ordered
                         else re.match(r"^([-*+])\s+(.*)$", current))
                if not match:
                    break
                items.append(match.group(2))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline_markdown(item)}</li>" for item in items) + f"</{tag}>")
            continue

        image_only = IMAGE_LINK.fullmatch(line)
        if image_only:
            alt = image_only.group(1) or ""
            src = image_only.group(2) or image_only.group(3) or ""
            out.append(image_figure(alt, src))
            i += 1
            continue

        buffer = []
        while i < len(lines):
            current = lines[i]
            stripped = current.strip()
            if not stripped:
                break
            if (re.match(r"^(#{1,6})\s+", stripped) or stripped.startswith("```")
                    or stripped.startswith(">") or re.match(r"^([-*+])\s+", stripped)
                    or re.match(r"^\d+[.)]\s+", stripped)
                    or re.match(r"^(\*\s*){3,}$|^(-\s*){3,}$", stripped)
                    or IMAGE_LINK.fullmatch(stripped)):
                break
            buffer.append(stripped)
            i += 1
        out.append(f"<p>{inline_markdown(' '.join(buffer))}</p>")
    return "\n".join(out)


def strip_html(markup):
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", markup, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


def excerpt_from_text(text, limit=200):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut[:cut.rfind(" ")]
    return cut.rstrip(",;:.-") + "…"


# ---------------------------------------------------------------------------
# Local images
# ---------------------------------------------------------------------------

def is_remote(path):
    lowered = path.strip().lower()
    return lowered.startswith(("http://", "https://", "//", "data:image/"))


def resolve_local(path, post_path, root):
    path = path.strip().strip("<>")
    if is_remote(path) or path.startswith("#") or path.lower().startswith("mailto:"):
        return None
    candidates = [
        root / path,
        post_path.parent / path,
        root / "images" / Path(path).name,
        post_path.parent / "images" / Path(path).name,
    ]
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def stage_image(source, images_dir, slug):
    images_dir.mkdir(parents=True, exist_ok=True)
    destination = images_dir / f"{slug}-{source.name}"
    shutil.copy2(source, destination)
    return f"images/{destination.name}"


def rewrite_image_paths(markdown, post_path, root, images_dir, slug):
    def replace(match):
        alt = match.group(1) or ""
        src = match.group(2) or match.group(3) or ""
        if is_remote(src) or src.startswith("#") or src.lower().startswith("mailto:"):
            return match.group(0)
        local = resolve_local(src, post_path, root)
        if local is None:
            return match.group(0)
        return f"![{alt}]({stage_image(local, images_dir, slug)})"

    return IMAGE_LINK.sub(replace, markdown)


def placeholder_cover(category):
    palette = ["#315fce", "#2f7d6d", "#8a4fbf", "#b05a2c", "#2c5f8a", "#7a4b8f"]
    colour = palette[sum(ord(ch) for ch in category) % len(palette)]
    initial = html.escape((category or "B")[:1].upper())
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800">'
           f'<rect width="1200" height="800" fill="{colour}"/>'
           f'<text x="600" y="455" font-family="Arial, Helvetica, sans-serif" font-size="220" '
           f'font-weight="700" fill="#ffffff" text-anchor="middle">{initial}</text></svg>')
    return "data:image/svg+xml," + quote(svg, safe="")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_post(post_path, root, images_dir):
    raw = post_path.read_text(encoding="utf-8")
    meta, body = parse_frontmatter(raw)
    if meta.get("draft") is True or meta.get("published") is False:
        return None

    modified = datetime.fromtimestamp(post_path.stat().st_mtime).date()
    title = str(first_value(meta, "title", default=post_path.stem.replace("-", " ").replace("_", " "))).strip()
    when = parse_date(first_value(meta, "date", default=modified), modified)
    category = str(first_value(meta, "category", "categories", default=FALLBACK_CATEGORY)).strip() or FALLBACK_CATEGORY
    slug = slugify(post_path.stem)

    cover = first_value(meta, "cover")
    if cover:
        cover = str(cover)
        if not is_remote(cover):
            local = resolve_local(cover, post_path, root)
            if local is not None:
                cover = stage_image(local, images_dir, slug)
            else:
                print(f"  warning: cover not found: {cover}")
    else:
        cover = placeholder_cover(category)

    description = first_value(meta, "description")
    prepared = rewrite_image_paths(body, post_path, root, images_dir, slug)
    body_html = markdown_to_html(prepared)
    text = strip_html(body_html)
    excerpt = str(description).strip() if description else excerpt_from_text(text)
    read_value = first_value(meta, "read")
    if read_value:
        read_text = str(read_value).strip()
        if read_text.isdigit():
            read_text = f"{read_text} MIN READ"
    else:
        words = len(re.findall(r"\S+", text))
        read_text = f"{max(1, int(round(words / READING_SPEED)))} MIN READ"

    return {
        "slug": slug,
        "title": title,
        "date": when.isoformat(),
        "label": when.strftime("%b %d, %Y").upper(),
        "category": category,
        "read": read_text,
        "excerpt": excerpt,
        "cover": cover,
        "body": body_html,
        "text": text,
    }


def build(posts_dir, root, images_dir, check=False):
    posts_dir = Path(posts_dir)
    images_dir = Path(images_dir)
    articles = []
    seen = {}
    for post_path in sorted(posts_dir.glob("*.md")):
        article = build_post(post_path, root, images_dir)
        if article is None:
            continue
        base = article["slug"]
        if base in seen:
            seen[base] += 1
            article["slug"] = f"{base}-{seen[base]}"
        else:
            seen[base] = 1
        articles.append(article)

    articles.sort(key=lambda item: (item["date"], item["title"]), reverse=True)
    payload = json.dumps(articles, ensure_ascii=False, indent=2)
    payload = payload.replace("</", "<\\/")
    output = "window.articles = " + payload + ";\n"

    target = Path(root) / "docs" / "articles.js"
    if check:
        if not target.exists():
            return False
        return target.read_text(encoding="utf-8") == output

    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".js.tmp")
    temp.write_text(output, encoding="utf-8")
    os.replace(temp, target)
    return True


def main():
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Build docs/articles.js from posts/*.md")
    parser.add_argument("--posts", default=None, help="Markdown folder (default: tools/publish.json, else posts/)")
    parser.add_argument("--images", default=str(root / "docs" / "images"))
    parser.add_argument("--check", action="store_true", help="Only report whether the build is stale")
    args = parser.parse_args()

    posts = Path(args.posts).expanduser().resolve() if args.posts else configured_posts().resolve()
    if not posts.is_dir():
        print(f"Post folder not found: {posts}", file=sys.stderr)
        return 1

    changed = build(posts, root, Path(args.images), check=args.check)
    if args.check:
        print("up to date" if changed else "stale: run without --check")
        return 0 if changed else 1

    print("built -> docs/articles.js")
    return 0


if __name__ == "__main__":
    sys.exit(main())