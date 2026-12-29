#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在范文库中按关键词检索，输出最相关的几篇范文，供 AI 通读后再写作。
私藏往期文章的"写作骨架"（references/骨架库/）也会一起检索，结果里标为［骨架］，只有结构和小标题，没有正文。

用法（在 skill 根目录运行）：
    python3 scripts/search_articles.py "营商环境 惠企"
    python3 scripts/search_articles.py "乡村振兴" --genre 经验材料 --top 5
    python3 scripts/search_articles.py "安全生产" --json

说明：
- 多个关键词用空格隔开，每个关键词分别计分，命中越多、排得越前。
- 完整关键词没有命中时，会自动拆成两字词做宽松匹配，并在结果中标注"部分匹配"。
- 只用到 Python 标准库，不需要安装任何东西。
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_DIR = os.path.join(ROOT, "references")
INDEX_FILES = [os.path.join(REF_DIR, "articles_index.json"), os.path.join(REF_DIR, "_私藏_index.json"),
               os.path.join(REF_DIR, "skeletons_index.json")]
MARKDOWN_INDEX = os.path.join(REF_DIR, "文章索引.md")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_index():
    items, seen = [], set()
    for path in INDEX_FILES:
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for it in json.load(f):
                key = (it["path"], it["title"])
                if key not in seen:
                    seen.add(key)
                    items.append(it)
    return items


def bigrams(term):
    return [term[i:i + 2] for i in range(len(term) - 1)] if len(term) >= 3 else []


def read_body(item):
    if item.get("skeleton") and item.get("text") is not None:
        return item["title"] + " " + item["text"]
    path = os.path.join(ROOT, item["path"])
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def score_term(term, item, body):
    """返回 (得分, 命中说明)"""
    s, notes = 0, []
    n_title = item["title"].count(term)
    n_sum = item["summary"].count(term)
    n_body = body.count(term)
    if n_title:
        s += 10 * n_title
        notes.append("标题×%d" % n_title)
    if n_sum:
        s += 3 * n_sum
        notes.append("摘要×%d" % n_sum)
    if n_body:
        s += 2 * min(n_body, 5)
        notes.append("正文×%d" % n_body)
    if s:
        return s, " ".join(notes)

    # 宽松匹配：拆成两字词
    partial = 0
    for bg in bigrams(term):
        partial += 3 * item["title"].count(bg) + min(body.count(bg), 4)
    if partial:
        return partial * 0.3, "部分匹配"
    return 0, ""


def search(items, terms, genre):
    results = []
    for it in items:
        if genre and genre not in it["genre"]:
            continue
        body = read_body(it)
        total, hits = 0, []
        for t in terms:
            s, note = score_term(t, it, body)
            if s:
                total += s
                hits.append("%s(%s)" % (t, note))
        # 同文体加一点权重，让同文体范文更容易进入前列
        if total:
            results.append((total, hits, it))
    results.sort(key=lambda r: -r[0])
    return results


def main():
    parser = argparse.ArgumentParser(description="检索范文")
    parser.add_argument("query", help="关键词，多个用空格隔开")
    parser.add_argument("--genre", default="", help="限定文体，例如 工作方案")
    parser.add_argument("--top", type=int, default=5, help="显示前几篇，默认 5")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = parser.parse_args()

    terms = [t for t in args.query.split() if t]
    if not terms:
        print("请提供至少一个关键词。")
        sys.exit(1)

    items = load_index()
    if not items:
        print("没有找到索引文件。请先运行 python3 scripts/build_index.py 生成索引，"
              "或直接阅读 %s。" % MARKDOWN_INDEX)
        sys.exit(1)

    results = search(items, terms, args.genre)

    if args.json:
        out = [{"score": round(s, 1), "hits": h, **it} for s, h, it in results[:args.top]]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    if not results:
        print("没有找到包含「%s」的范文。%s" % (
            " ".join(terms),
            "可去掉 --genre 限制、换更短的关键词，或直接浏览 %s 按文体挑选。" % MARKDOWN_INDEX))
        return

    print("检索词：%s%s   命中 %d 篇，显示前 %d 篇" % (
        " ".join(terms), ("   文体：" + args.genre) if args.genre else "",
        len(results), min(args.top, len(results))))
    print()
    for rank, (score, hits, it) in enumerate(results[:args.top], 1):
        tag = "［私藏］" if it.get("private") else ("［骨架］" if it.get("skeleton") else "")
        print("%d. [%s] %s%s   %d 字   %s" % (rank, it["genre"], it["title"], tag, it["chars"], it["date"]))
        print("   匹配：%s" % "，".join(hits))
        if it.get("skeleton"):
            print("   骨架：%s；小标题和句式：%s" % (it["summary"], it["text"][:200]))
            print("   所在文件：%s（同文体的骨架都汇总在这个文件里）" % it["path"])
        else:
            print("   摘要：%s" % it["summary"])
            print("   文件：%s" % it["path"])
        print()

    # 建议通读：优先推荐正式文稿，而不是新闻报道、写作方法论或随笔
    full = [it for s, h, it in results if not it.get("skeleton")]
    preferred = [it for it in full if it["genre"] not in ("新闻消息", "写作方法论", "原创随笔", "理论素材")]
    skel = [it for s, h, it in results if it.get("skeleton")]
    if preferred or full:
        suggest = [it["path"] for it in (preferred or full)[:2]]
        print("建议通读：%s" % "、".join(suggest))
        print("读完整篇再写，不要只看开头。")
    if skel:
        print("骨架参照：%s 等同文体骨架，只参照层次和小标题的写法，不要照抄句子。" % skel[0]["path"])
    if not full and skel:
        print("注意：本地没有同主题的全文范文，只有骨架。骨架只能用来参照结构，语言风格以 %s 中同文体的代表范文为准，或按第六节联网找范文。" % MARKDOWN_INDEX)


if __name__ == "__main__":
    main()
