#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 _私藏 里的往期文章提炼成"写作骨架"：只保留标题、开头方式、层次和小标题、结尾方式、句式示例，
不保留正文段落。输出到 references/骨架库/<文体>.md 和 references/skeletons_index.json，这两处可以公开。

用法（在 skill 根目录运行）：
    python3 scripts/build_skeletons.py
只用到 Python 标准库。提炼是按规则自动做的，偶尔会判错开头、结尾的方式，写作时以通读为准。
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIVATE_DIR = os.path.join(ROOT, "references", "articles", "_私藏")
OUT_DIR = os.path.join(ROOT, "references", "骨架库")
OUT_JSON = os.path.join(ROOT, "references", "skeletons_index.json")
GENRES = ["领导讲话", "致辞演讲", "工作报告", "调研报告", "经验材料", "发言表态", "署名文章", "文件规定", "主持词"]

FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
KV = re.compile(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$")
CH = re.compile(r"[\u4e00-\u9fff]")
BOLD = re.compile(r"^\s*\*\*(.{2,80}?)\*\*\s*$")
HEADING = re.compile(r"^\s*(?:\*\*)?\s*([一二三四五六七八九十]+\s*[、是要]|（[一二三四五六七八九十]+）|\([一二三四五六七八九十]+\)|第[一二三四五六七八九十]+[，,、]|\d{1,2}\s*[.．、])\s*(.{2,80}?)\s*(?:\*\*)?\s*$")
NOISE_SENT = re.compile(r"^(来源|编辑|责编|记者|通讯员|审核|排版|作者|文|图|摘|注|编\s*者\s*按)[:：/ 　]|如下|要点|摘要|全文|转载|刊发|刊于|发表于|(指出|强调|表示|认为|在接受|采访时说)|•|END|公众号|点击|扫码|推荐阅读")
LEAD_IN = re.compile(r"今天|推荐|荐读|来源|编\s*者\s*按|•|END|公众号|点击|扫码|本文|这篇|以下是|大家分享|一起来看|快来看|小编")
PROSE = re.compile(r"^(对|在|把|从|向|为|关于|根据|按照)[^，。]{6,}")
SALUTE = re.compile(r"^(同志们|各位代表|各位委员|各位来宾|各位同事|女士们|先生们|朋友们|老师们|同学们)[：:,，]")
TAIL_NOISE = re.compile(r"^(来源|编辑|责编|审核|排版|扫码|长按|点击|分享|END|--\s*END|点赞|在看|往期|推荐阅读)")
SALUTE_IN = re.compile(r"^(同志们|各位代表|各位委员|各位来宾|各位同事|女士们|朋友们)[：:,，]")

OPENING = [
    ("问候式", re.compile(r"大家好|新年好|上午好|下午好|晚上好|节日快乐|新春快乐|中秋|问候")),
    ("任务式", re.compile(r"(这次|本次|这次会议|今天)?(会议|大会|培训班|研讨班|座谈会)[^。]{0,12}(主要任务|主题|目的是|目的是|议题)|主要任务是|召开这次|今天我们(在这里)?(召开|举行|举办)|这次会议的主要|本次会议的主要|主要目的是")),
    ("承接式", re.compile(r"^(刚才|前面|听了|以上|几位|同志们刚才)|刚才[^。]{0,20}(讲话|发言|报告|致辞|介绍)")),
    ("依据式", re.compile(r"根据|按照|依据|贯彻落实|深入学习贯彻|认真贯彻|经.{0,6}研究|按照.{0,10}(要求|部署|安排)")),
    ("场景式", re.compile(r"今天|此时|值此|在这个|之际|时节|金秋|春回大地|岁末|年终|年末|新年|盛夏|隆冬|华灯|夜幕")),
    ("背景式", re.compile(r"当前|近年来|今年以来|去年|今年以来|今年以来|面对|随着|进入|新形势下|当前和今后|站在.{1,8}的")),
    ("判断式", re.compile(r"^[^。]{0,30}(是|就是|标志|意味着)|必须|关键|根本|核心|说到底|归根结底")),
    ("叙事式", re.compile(r"^[^。]{0,40}(曾|记得|有一次|那一年|那天|小时候|前段时间|前不久|前几天|在.{1,10}(调研|采访|座谈|考察))")),
]
CLOSING = [
    ("祝愿式", re.compile(r"(祝|祝愿|祝福|恭祝)[^。]{2,30}[。！]|谢谢大家|谢谢各位|拜个早年|新年快乐|阖家")),
    ("号召式", re.compile(r"让我们|让我们更加|号召|奋力|奋勇|撸起袖子|一起|共同.{0,6}(努力|奋斗)|谱写新篇章|再创")),
    ("要求式", re.compile(r"(^|\n)\s*(要|必须|希望大家|希望各位|请各位|务必|一定要|同志们要)|要(以|把|坚持|继续|始终|牢记|更加)")),
    ("展望式", re.compile(r"相信|展望|未来|明天|前景|蓝图|新篇章|新征程|新局面|新篇章|必将")),
    ("引用式", re.compile(r"[”」]\s*$")),
]
RHETORIC = re.compile(r"只有.{1,20}才|既.{1,12}又|既.{1,12}也|不是.{1,12}而是|越.{1,8}越|没有.{1,12}就没有|把.{1,12}作为|以.{1,10}为[^了]|是.{1,16}的[重根本关键生命灵魂基础]|就要|就是要|说到底|归根结底|就像|好比|如同|不仅.{1,12}更|既要.{1,12}也要|宁可|哪怕")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse(path):
    raw = open(path, encoding="utf-8", errors="replace").read()
    m = FM.match(raw)
    meta = {}
    body = raw
    if m:
        for line in m.group(1).splitlines():
            km = KV.match(line.strip())
            if km:
                meta[km.group(1).lower()] = km.group(2).strip().strip("\"'")
        body = raw[m.end():]
    return meta, body


def analyze(meta, body):
    raw_lines = body.splitlines()
    bold = [BOLD.match(l.strip()).group(1).strip() for l in raw_lines if BOLD.match(l.strip())]
    lines = [re.sub(r"[*#>`]+", "", l).strip() for l in raw_lines]
    lines = [l for l in lines if l and not TAIL_NOISE.match(l)]
    text = "\n".join(lines)
    chars = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text))

    # 层次和小标题
    style = []
    if re.search(r"(^|\n)\s*[一二三四五六七八九十]+\s*、", text): style.append("一、二、三")
    if re.search(r"(^|\n)\s*[（(][一二三四五六七八九十]+[)）]", text): style.append("（一）（二）")
    if re.search(r"(^|\n|\s)一是", text): style.append("一是二是")
    if re.search(r"(^|\n|\s)一要", text): style.append("一要二要")
    if re.search(r"(^|\n)\s*第[一二三四五六七八九十]+[，,、]", text): style.append("第一，第二，")
    heads = []
    for l in lines:
        hm = HEADING.match(l)
        if hm:
            h = (hm.group(2) if hm.group(2) and len(hm.group(2)) >= 2 else hm.group(1)).strip()
            h = re.sub(r"\s+", "", h).rstrip("。，；")
            if h and h not in heads:
                heads.append(h[:32])
    heads += [b for b in bold if b not in heads and not re.match(r"^[一二三四五六七八九十]+[、是要]", b)]
    if not style and heads:
        style = ["小标题"]
    if not style:
        style = ["不分层"]

    # 开头方式
    first = ""
    for l in lines[:12]:
        if len(CH.findall(l)) >= 15 and l not in heads and l != meta.get("title", "") and not LEAD_IN.search(l):
            first = l
            break
    opening = [name for name, rx in OPENING if rx.search(first[:160])]
    if any(SALUTE.match(l) for l in lines[:8]) or (first and SALUTE_IN.search(first)):
        opening.insert(0, "称呼+")
    if not opening:
        opening = ["直入式"]
    opening = opening[:3]

    # 结尾方式
    tail = text[-220:]
    closing = [name for name, rx in CLOSING if rx.search(tail)]
    if not closing:
        closing = ["自然收束"]

    # 句式示例
    sents = [s.strip() for s in re.split(r"[。！？；\n]", text) if 10 <= len(CH.findall(s)) <= 48]
    scored = []
    for s in sents:
        if NOISE_SENT.search(s) or s.startswith(("来源", "编辑", "END", "--", "编")):
            continue
        sc = 0
        if PROSE.match(s) and "，" not in s[:12]:
            sc -= 1
        if RHETORIC.search(s): sc += 2
        if "，" in s:
            parts = s.split("，")
            if len(parts) == 2 and abs(len(parts[0]) - len(parts[1])) <= 2 and len(parts[0]) <= 16: sc += 2
        if re.search(r"[“”\"]", s): sc -= 1
        if re.search(r"\d", s): sc -= 1
        if s in heads or any(h in s for h in heads): sc -= 2
        if sc >= 2:
            scored.append((sc, s))
    picked = []
    for sc, s in sorted(scored, key=lambda x: -x[0]):
        if s not in picked and all(s[:4] != p[:4] for p in picked):
            picked.append(s)
        if len(picked) >= 3:
            break

    nums = len(re.findall(r"\d+(?:\.\d+)?%?", re.sub(r"(?:19|20)\d{2}\s*年?", "", text)))
    return {
        "title": meta.get("title", ""), "genre": meta.get("genre", ""), "date": meta.get("date", ""),
        "chars": chars, "opening": opening, "structure": style, "headings": heads[:10],
        "heading_count": len(heads), "closing": closing[:2], "patterns": picked,
        "numbers_per_k": round(nums * 1000.0 / max(chars, 1), 1),
    }


def render(items):
    out = []
    for it in sorted(items, key=lambda x: x["date"], reverse=True):
        out.append("### %s（%s，%d 字）" % (it["title"], it["date"], it["chars"]))
        out.append("- 开头：%s" % "、".join(it["opening"]))
        out.append("- 结构：%s（%d 层）：%s" % ("、".join(it["structure"]), it["heading_count"], "｜".join(it["headings"]) if it["headings"] else ("小标题未识别" if it["structure"] != ["不分层"] else "不分层")))
        out.append("- 结尾：%s" % "、".join(it["closing"]))
        if it["numbers_per_k"] >= 1.5:
            out.append("- 数据：每千字约 %.1f 个数字" % it["numbers_per_k"])
        if it["patterns"]:
            out.append("- 句式：%s" % "／".join(it["patterns"]))
        out.append("")
    return "\n".join(out)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    index = []
    total = 0
    for g in GENRES:
        items = []
        for p in sorted(glob.glob(os.path.join(PRIVATE_DIR, g, "*.md"))):
            meta, body = parse(p)
            if meta.get("genre") not in GENRES:
                continue
            sk = analyze(meta, body)
            if sk["chars"] < 200:
                continue
            items.append(sk)
        if not items:
            continue
        total += len(items)
        header = ("# %s · 写作骨架（%d 篇）\n\n由号主 2021 至 2024 年的往期文章按规则提炼，只保留标题、开头方式、"
                  "层次和小标题、结尾方式、句式示例，没有正文段落。开头、结尾的方式是自动判断的，可能有个别判错。"
                  "按日期倒序排列。\n\n" % (g, len(items)))
        with open(os.path.join(OUT_DIR, g + ".md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(header + render(items))
        for it in items:
            index.append({
                "path": "references/骨架库/%s.md" % g, "title": it["title"], "genre": it["genre"], "date": it["date"],
                "chars": it["chars"], "private": False, "skeleton": True,
                "summary": "开头%s；结构%s；结尾%s" % ("、".join(it["opening"]), "、".join(it["structure"]), "、".join(it["closing"])),
                "text": " ".join(it["headings"] + it["patterns"]),
            })
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print("提炼骨架：%d 篇，输出到 %s 和 %s" % (total, OUT_DIR, os.path.relpath(OUT_JSON, ROOT)))


if __name__ == "__main__":
    main()
