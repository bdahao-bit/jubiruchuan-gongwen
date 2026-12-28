#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
扫描 references/articles/ 下的 Markdown 范文，生成范文索引。

用法（在 skill 根目录运行）：
    python3 scripts/build_index.py            # 生成公开索引和私藏索引
    python3 scripts/build_index.py --check    # 只统计，不写文件

生成文件：
    references/文章索引.md        公开范文的目录（会被上传到 GitHub）
    references/articles_index.json
    references/_私藏索引.md       包含私藏范文的完整目录（已被 .gitignore 排除）
    references/_私藏_index.json

只用到 Python 标准库，不需要安装任何东西。
"""
import argparse
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_DIR = os.path.join(ROOT, "references")
ARTICLES_DIR = os.path.join(REF_DIR, "articles")
PRIVATE_DIR_NAME = "_私藏"

PUBLIC_MD = os.path.join(REF_DIR, "文章索引.md")
PUBLIC_JSON = os.path.join(REF_DIR, "articles_index.json")
PRIVATE_MD = os.path.join(REF_DIR, "_私藏索引.md")
PRIVATE_JSON = os.path.join(REF_DIR, "_私藏_index.json")

FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)
KV_RE = re.compile(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$")
H1_RE = re.compile(r"^\s*#\s+(.+?)\s*$", re.M)
DATE_RE = re.compile(r"(20\d{2})[-_.年]?(\d{1,2})[-_.月]?(\d{1,2})")
CHAR_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
IMG_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
HTML_RE = re.compile(r"<[^>]+>")
MD_MARK_RE = re.compile(r"[#>*_`~\-]+")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse_frontmatter(text):
    m = FM_RE.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        km = KV_RE.match(line.strip())
        if km:
            meta[km.group(1).lower()] = km.group(2).strip().strip("\"'")
    return meta, text[m.end():]


def strip_markdown(text):
    text = IMG_RE.sub("", text)
    text = LINK_RE.sub(r"\1", text)
    text = HTML_RE.sub("", text)
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("```") or s.startswith("|"):
            continue
        lines.append(MD_MARK_RE.sub("", s))
    return "\n".join(lines)


def analyze(path, genre_from_dir, is_private):
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    meta, body = parse_frontmatter(raw)
    stem = os.path.splitext(os.path.basename(path))[0]
    h1 = H1_RE.search(body)
    title = meta.get("title") or (h1.group(1).strip() if h1 else stem)

    date = meta.get("date", "")
    if not date:
        dm = DATE_RE.search(stem)
        if dm:
            date = "%s-%02d-%02d" % (dm.group(1), int(dm.group(2)), int(dm.group(3)))

    plain = strip_markdown(body)
    chars = len(CHAR_RE.findall(plain))
    summary = re.sub(r"\s+", " ", plain.replace(title, "", 1)).strip()[:120]

    return {
        "title": title,
        "genre": meta.get("genre") or genre_from_dir or "未分类",
        "date": date,
        "url": meta.get("url", ""),
        "chars": chars,
        "summary": summary,
        "path": os.path.relpath(path, ROOT).replace(os.sep, "/"),
        "private": is_private,
    }


def walk_articles():
    items = []
    for dirpath, dirnames, filenames in os.walk(ARTICLES_DIR):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in sorted(filenames):
            lower = name.lower()
            if (not lower.endswith(".md") or name.startswith("_") or name.startswith(".")
                    or lower == "readme.md"):
                continue
            full = os.path.join(dirpath, name)
            rel_dir = os.path.relpath(dirpath, ARTICLES_DIR).replace(os.sep, "/")
            parts = [] if rel_dir == "." else rel_dir.split("/")
            is_private = PRIVATE_DIR_NAME in parts
            genre_from_dir = ""
            if parts and parts[-1] != PRIVATE_DIR_NAME:
                genre_from_dir = parts[-1]
            items.append(analyze(full, genre_from_dir, is_private))
    return items


def median(values):
    if not values:
        return 0
    values = sorted(values)
    n = len(values)
    return values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) // 2


def render_markdown(items, title, note):
    by_genre = {}
    for it in items:
        by_genre.setdefault(it["genre"], []).append(it)

    lines = ["# " + title, "", "> " + note, "> 本文件由 scripts/build_index.py 自动生成，请勿手工编辑。", ""]
    total_chars = sum(it["chars"] for it in items)
    lines.append("共 %d 篇范文，约 %.1f 万字。" % (len(items), total_chars / 10000.0))
    lines.append("")
    lines.append("| 文体 | 篇数 | 字数区间 | 字数中位数 |")
    lines.append("|---|---|---|---|")
    for genre in sorted(by_genre, key=lambda g: -len(by_genre[g])):
        chars = [it["chars"] for it in by_genre[genre]]
        lines.append("| %s | %d | %d-%d | %d |" % (genre, len(chars), min(chars), max(chars), median(chars)))
    lines.append("")

    for genre in sorted(by_genre, key=lambda g: -len(by_genre[g])):
        rows = sorted(by_genre[genre], key=lambda x: x["date"], reverse=True)
        lines.append("## %s（%d 篇）" % (genre, len(rows)))
        lines.append("")
        lines.append("| # | 标题 | 字数 | 日期 | 文件 |")
        lines.append("|---|---|---|---|---|")
        for i, it in enumerate(rows, 1):
            link = "../" + it["path"][len("references/"):]  # 相对于 references/ 的链接
            lines.append("| %d | [%s](%s) | %d | %s | `%s` |" % (
                i, it["title"].replace("|", "｜"), link, it["chars"], it["date"], it["path"]))
        lines.append("")
    return "\n".join(lines) + "\n"


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="生成范文索引")
    parser.add_argument("--check", action="store_true", help="只统计，不写文件")
    args = parser.parse_args()

    if not os.path.isdir(ARTICLES_DIR):
        print("找不到目录：%s" % ARTICLES_DIR)
        sys.exit(1)

    items = walk_articles()
    public = [it for it in items if not it["private"]]
    private = items
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    print("范文总数：%d（公开 %d，私藏 %d），约 %.1f 万字" % (
        len(items), len(public), len(items) - len(public),
        sum(it["chars"] for it in items) / 10000.0))
    genres = {}
    for it in items:
        genres[it["genre"]] = genres.get(it["genre"], 0) + 1
    for g in sorted(genres, key=lambda k: -genres[k]):
        print("  %s：%d 篇" % (g, genres[g]))

    if args.check:
        return

    write_text(PUBLIC_MD, render_markdown(
        public, "巨笔如椽 · 范文索引",
        "生成时间：%s。按文体分节，点击标题可打开原文。" % now))
    write_json(PUBLIC_JSON, public)

    if len(private) > len(public):
        write_text(PRIVATE_MD, render_markdown(
            private, "巨笔如椽 · 范文索引（含私藏，仅本地）",
            "生成时间：%s。本文件包含 _私藏 目录中的范文，不会被上传到 GitHub。" % now))
        write_json(PRIVATE_JSON, private)
        print("已生成：%s" % PRIVATE_MD)
    else:
        for p in (PRIVATE_MD, PRIVATE_JSON):
            if os.path.exists(p):
                os.remove(p)
    print("已生成：%s" % PUBLIC_MD)


if __name__ == "__main__":
    main()
