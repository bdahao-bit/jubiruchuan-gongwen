#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按《选文标准》给一篇文章打分（0-100），输出各维度得分和理由。

用法：
    python3 scripts/score_article.py 文章.md --genre 领导讲话 --source-level 1
    python3 scripts/score_article.py 文章1.md 文章2.md          # 一次评多篇
    cat 文章.md | python3 scripts/score_article.py -            # 从标准输入读
选项：
    --genre         文体：领导讲话/致辞演讲/工作报告/调研报告/经验材料/发言表态/署名文章/文件规定/主持词
    --source-level  来源等级：1 中央级文件、讲话全文、中央媒体；2 省级文件、讲话、省级党报党刊；3 其他
    --json          输出 JSON
只用 Python 标准库。脚本是初筛工具，观点和道理是否站得住仍需人来判断。
"""
import argparse
import json
from datetime import date
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CH = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
FM = re.compile(r"\A---\s*\n.*?\n---\s*\n?", re.S)
HEADING = re.compile(r"^\s*(?:[一二三四五六七八九十]+\s*[、是要]|（[一二三四五六七八九十]+）|\([一二三四五六七八九十]+\)|第[一二三四五六七八九十]+[，,、]|\d{1,2}\s*[.．、])\s*(.*)")
STRUCT = re.compile(r"^(?:首先|其次|再次|最后)[，,：:]")
BOLD = re.compile(r"^\s*\*\*(.{2,40}?)\*\*\s*$")
YEAR = re.compile(r"(?:19|20)\d{2}\s*年?")
NUM = re.compile(r"\d+(?:\.\d+)?%?")
QUOTE = re.compile(r"[“「]([^”」]{6,60})[”」]")
FILLER = re.compile(
    "高度重视|狠抓落实|扎实推进|不断加强|切实做好|取得圆满成功|再上新台阶|开创新局面|凝心聚力|砥砺奋进|真抓实干|"
    "埋头苦干|奋勇争先|再接再厉|有力有序|走深走实|见行见效|落地见效|提质增效|统筹推进|全面加强|持续深化|深入推进|"
    "再谱新篇|谱写新篇章|迈上新台阶|开创新局面|取得的成就|显著成效|昂扬奋进|团结奋进|勇毅前行|担当作为|奋发有为"
)
HEDGE = re.compile("不够|不足|不深|不实|进一步|更加|不断|切实|扎实|着力|有力|有效")
FORCE = re.compile(r"[\u4e00-\u9fff]{1,2}力(?![量度争])")  # 凝聚力、战斗力、执行力一类
PROBLEM = re.compile("问题|困难|短板|瓶颈|矛盾|风险|挑战|差距|薄弱")
MEASURE = re.compile(r"(?:要|必须|着力|大力|扎实|切实|深入|持续|统筹|全面|进一步|继续)\s*(?:推进|推动|建立|健全|完善|实施|加强|落实|深化|强化|加快|抓好|做好|优化|健全|开展|组织)")
VIEWPOINT = re.compile(r"必须|关键在于|根本在|核心是|本质|就是要|只有.{1,20}才|说到底|归根结底|归根到底|换言之|(?:^|\n|[。；！？])\s*(?:要|务必|坚决|一定|始终|切实)(?=[\u4e00-\u9fff]{2})")
NEWS = re.compile(r"本报讯|新华社.{0,6}电|记者.{0,6}(?:报道|从)|来源：|编辑：|责编|扫码|点击上方|阅读原文|分享到")
SALUTATION = re.compile(r"^(同志们|各位代表|各位委员|各位来宾|各位同事|女士们|朋友们|老师们|同学们)[：:,，]")
CLOSING = re.compile(r"谢谢大家|谢谢各位|我的讲话完了|完毕|祝.{1,12}[！!]|让我们.{0,30}[！!]|向大家.{0,8}致以|表示.{0,6}感谢")

BANDS = {
    "领导讲话": (2500, 5200), "致辞演讲": (2000, 3900), "署名文章": (3200, 5100), "调研报告": (3500, 6000),
    "发言表态": (1800, 8000), "工作报告": (5000, 21000), "经验材料": (2100, 6200), "文件规定": (1000, 20000),
    "主持词": (800, 5000), "新闻消息": (300, 3000), "写作方法论": (800, 20000),
}
SPEECH_GENRES = {"领导讲话", "致辞演讲", "发言表态", "主持词"}
SOURCE_SCORE = {1: 15, 2: 11, 3: 4}


def plain_text(raw):
    m = FM.match(raw)
    if m:
        raw = raw[m.end():]
    raw = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    plain_text.bold_lines = [BOLD.match(l.strip()).group(1).strip() for l in raw.splitlines() if BOLD.match(l.strip())]
    plain_text.bold_lines = [b for b in plain_text.bold_lines if 2 <= len(b) <= 40]
    raw = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    lines = [re.sub(r"[*#>`]+", "", l).strip() for l in raw.splitlines()]
    return "\n".join(l for l in lines if l)


def per_k(n, chars):
    return n * 1000.0 / max(chars, 1)


def evaluate(raw, genre=None, source_level=None):
    text = plain_text(raw)
    chars = len(CH.findall(text))
    lines = text.splitlines()
    notes = {"加": [], "扣": []}

    def add(score, why):
        notes["加"].append("%s（+%d）" % (why, score))

    def cut(score, why):
        notes["扣"].append("%s（-%d）" % (why, score))

    # 1 来源
    if source_level is None:
        s1, lvl = 8, None
        notes["扣"].append("未指定来源等级，第 1 项按 8 分估算，请加 --source-level 1/2/3")
    else:
        s1 = SOURCE_SCORE.get(source_level, 4)
    # 2 文体典型
    s2 = 6
    head = "\n".join(lines[:4])
    if NEWS.search(head):
        s2 -= 3
        cut(3, "文首有新闻稿特征（本报讯、记者等），可能是新闻转述而非全文")
    elif NEWS.search(text[-300:]):
        s2 -= 1
        cut(1, "文末有来源、编辑等字样，可能是转载页面，核对是否全文")
    headings = [(HEADING.match(l).group(1) or l) if HEADING.match(l) else l for l in lines if HEADING.match(l) or STRUCT.match(l)]
    headings += getattr(plain_text, "bold_lines", [])
    if genre in SPEECH_GENRES:
        if any(SALUTATION.match(l) for l in lines[:6]):
            s2 += 3
            add(3, "开头有称谓，符合讲话类文体")
        else:
            cut(1, "开头没有称谓，可能是摘要或摘编")
        if CLOSING.search(text[-400:]):
            s2 += 2
            add(2, "结尾有收束语，结构完整")
        if len(headings) >= 2:
            s2 += 1
    elif genre in ("工作报告", "调研报告", "经验材料", "文件规定", "署名文章"):
        if len(headings) >= 2:
            s2 += 3
            add(3, "有 %d 个层次标题，结构完整" % len(headings))
        elif chars > 3000:
            cut(2, "长文没有层次标题，可能是摘编或排版丢失")
        s2 += 1 if chars > 800 else 0
    s2 = max(0, min(10, s2))

    # 3 观点
    vp = len(VIEWPOINT.findall(text))
    vpk = per_k(vp, chars)
    if vpk >= 3:
        s3 = 15
    elif vpk >= 2:
        s3 = 13
    elif vpk >= 1:
        s3 = 11
    elif vpk >= 0.5:
        s3 = 8
    else:
        s3 = 4
    if vpk >= 2:
        add(s3 - 4, "主张和判断密集（每千字 %.1f 处），观点指挥材料" % vpk)
    elif vpk < 0.5:
        cut(11, "几乎没有主张和判断（每千字 %.1f 处），可能是在罗列工作" % vpk)

    # 4 内容实在
    body_no_year = YEAR.sub("", text)
    nums = NUM.findall(body_no_year)
    nk = per_k(len(nums), chars)
    if nk >= 4.5:
        s4 = 15
    elif nk >= 3:
        s4 = 13
    elif nk >= 1.5:
        s4 = 9
    else:
        s4 = 5
    if nk >= 3:
        add(s4 - 5, "有数据支撑（每千字 %.1f 个数字）" % nk)
    elif nk < 1.5:
        cut(10, "几乎没有数据（每千字 %.1f 个数字），内容可能偏空" % nk)
    if re.search(r"例如|比如|譬如|去年|今年|一次|有一年|在.{1,8}(?:村|社区|企业|学校|车间)", text):
        s4 = min(15, s4 + 1)
        add(1, "有具体事例或场景")
    qk = per_k(len(QUOTE.findall(text)), chars)
    if qk >= 1.2:
        s4 = min(15, s4 + 1)
        add(1, "有引语或原话（每千字 %.1f 处）" % qk)

    # 5 问题导向
    pk = per_k(len(PROBLEM.findall(text)), chars)
    mk = per_k(len(MEASURE.findall(text)), chars)
    if pk >= 1 and mk >= 2:
        s5 = 10
        add(4, "既讲了问题（每千字 %.1f 处）也有办法（每千字 %.1f 处）" % (pk, mk))
    elif mk >= 3:
        s5 = 8
        cut(2, "以部署和要求为主，没有分析问题（部署型讲话常见）")
    elif pk >= 1 or mk >= 2:
        s5 = 6
        if pk < 1:
            cut(4, "只讲做法，没有分析问题")
        else:
            cut(4, "讲了问题，缺少对应的办法")
    else:
        s5 = 3
        cut(7, "问题和方法都很少")

    # 6 结构
    if genre in ("致辞演讲",) and chars < 2500 and len(headings) == 0:
        s6 = 8
        add(2, "短篇致辞不分层，属正常")
    elif 2 <= len(headings) <= 8:
        s6 = 10
    elif len(headings) > 8:
        s6 = 8
        cut(2, "层次标题 %d 个，偏碎" % len(headings))
    else:
        s6 = 5
        cut(5, "没有层次标题，结构看不清" if chars > 2500 else "篇幅很短或无分层")
    couplets = 0
    for h in headings:
        parts = re.split(r"[，,；;]", h)
        if len(parts) == 2 and abs(len(parts[0]) - len(parts[1])) <= 1 and 3 <= len(parts[0]) <= 10:
            couplets += 1
    if headings and couplets / len(headings) > 0.6:
        s6 = max(3, s6 - 2)
        cut(2, "小标题多为对仗句，注意是否为了工整而凑")

    # 7 语言
    fk = per_k(len(FILLER.findall(text)), chars)
    hk = per_k(len(HEDGE.findall(text)), chars)
    lk = per_k(len(FORCE.findall(text)), chars)
    s7 = 14
    if fk > 3:
        s7 -= 5
        cut(5, "套话偏多（每千字 %.1f 处）" % fk)
    elif fk > 1.5:
        s7 -= 3
        cut(3, "套话略多（每千字 %.1f 处）" % fk)
    if hk > 6:
        s7 -= 3
        cut(3, "“不够、不足、进一步、更加”一类词过密（每千字 %.1f 处）" % hk)
    if lk > 2.5:
        s7 -= 2
        cut(2, "“凝聚力、执行力”一类词过密（每千字 %.1f 处）" % lk)
    s7 = max(2, s7)
    if fk <= 0.5 and hk <= 3:
        s7 = min(15, s7 + 2)
        add(2, "套话很少，语言干净")
    short_ratio = 0
    sents = [s for s in re.split(r"[。！？；]", text) if s.strip()]
    if sents:
        short_ratio = sum(1 for s in sents if len(CH.findall(s)) <= 40) / len(sents)
    if short_ratio >= 0.7:
        s7 = min(15, s7 + 1)
        add(1, "%.0f%% 的句子在 40 字以内，句子短" % (short_ratio * 100))
    elif short_ratio < 0.45:
        s7 = max(2, s7 - 1)
        cut(1, "长句偏多，只有 %.0f%% 的句子在 40 字以内" % (short_ratio * 100))

    # 8 篇幅
    lo, hi = BANDS.get(genre or "", (2000, 8000))
    if lo <= chars <= hi:
        s8 = 5
    elif lo * 0.5 <= chars <= hi * 1.5:
        s8 = 3
        cut(2, "篇幅 %d 字，略超出%s常见区间 %d-%d" % (chars, genre or "通用", lo, hi))
    else:
        s8 = 1
        cut(4, "篇幅 %d 字，明显超出%s常见区间 %d-%d" % (chars, genre or "通用", lo, hi))

    total = s1 + s2 + s3 + s4 + s5 + s6 + s7 + s8
    veto = []
    if fk > 8:
        total = min(total, 54)
        veto.append("套话密度 %.1f/千字，通篇套话，按一票否决处理，总分压到 54 以下" % fk)
    if total >= 80:
        grade = "精品：值得逐段学"
    elif total >= 70:
        grade = "值得学：通读，挑两三个优点学"
    elif total >= 55:
        grade = "可参考：只学某一点，不作为整体范文"
    else:
        grade = "不采用"
    if source_level == 3:
        veto.append("来源等级为“其他”，采用前先核实原始出处")
    if s2 <= 1:
        veto.append("疑似新闻稿或摘编，不是全文")
    return {
        "chars": chars, "genre": genre or "通用", "source_level": source_level, "headings": len(headings),
        "numbers_per_k": round(nk, 1), "filler_per_k": round(fk, 1), "hedge_per_k": round(hk, 1),
        "viewpoint_per_k": round(vpk, 1), "problem_per_k": round(pk, 1), "measure_per_k": round(mk, 1),
        "short_sentence_ratio": round(short_ratio, 2),
        "scores": {"来源权威": s1, "文体典型": s2, "观点鲜明": s3, "内容实在": s4, "问题导向": s5,
                   "结构清楚": s6, "语言干净": s7, "篇幅得当": s8},
        "total": total, "grade": grade, "notes": notes, "veto": veto,
    }


def render(r, name):
    out = ["==== %s ====" % name, "字数：%d  文体：%s  层次标题：%d  总分：%d  %s" % (
        r["chars"], r["genre"], r["headings"], r["total"], r["grade"])]
    out.append("  " + "  ".join("%s %d" % (k, v) for k, v in r["scores"].items()))
    if r.get("published"):
        out.insert(1, "  发布：%s（距今 %d 个月）" % (r["published"], r["age_months"]))
    out.append("  指标：数字/千字 %.1f  观点句/千字 %.1f  问题/千字 %.1f  办法/千字 %.1f  套话/千字 %.1f  八股词/千字 %.1f  短句占比 %.0f%%" % (
        r["numbers_per_k"], r["viewpoint_per_k"], r["problem_per_k"], r["measure_per_k"], r["filler_per_k"], r["hedge_per_k"], r["short_sentence_ratio"] * 100))
    for n in r["notes"]["扣"]:
        out.append("  - " + n)
    for n in r["notes"]["加"]:
        out.append("  + " + n)
    for v in r["veto"]:
        out.append("  ！一票否决待核：" + v)
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="按选文标准给文章打分")
    ap.add_argument("files", nargs="*", help="文章文件路径，- 表示标准输入")
    ap.add_argument("--genre", default=None)
    ap.add_argument("--source-level", type=int, default=None, choices=[1, 2, 3])
    ap.add_argument("--published", default=None, help="发布日期，年-月-日，用于判断是否超过一年")
    ap.add_argument("--today", default=None, help="用来计算距今月数的日期，默认今天")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    today = None
    if a.today:
        today = date(int(a.today[:4]), int(a.today[5:7]), int(a.today[8:10]))
    elif a.published:
        today = date.today()
    items = []
    for f in a.files or ["-"]:
        raw = sys.stdin.read() if f == "-" else open(f, encoding="utf-8", errors="replace").read()
        r = evaluate(raw, a.genre, a.source_level)
        if a.published:
            try:
                pub = date(int(a.published[:4]), int(a.published[5:7]), int(a.published[8:10]))
                months = (today.year - pub.year) * 12 + today.month - pub.month - (1 if today.day < pub.day else 0)
                r["published"] = a.published
                r["age_months"] = months
                if months > 12:
                    r["veto"].append("发布于 %s，距今 %d 个月，超过一年，不作为联网参照" % (a.published, months))
                else:
                    r["notes"]["加"].append("发布于 %s，距今 %d 个月，在近一年内（时效合格）" % (a.published, months))
            except (ValueError, TypeError):
                pass
        items.append((f, r))
    if a.json:
        print(json.dumps([dict(file=n, **r) for n, r in items], ensure_ascii=False, indent=1))
    else:
        for n, r in items:
            print(render(r, os.path.basename(n)))
            print()
        if len(items) > 1:
            print("---- 排行 ----")
            for n, r in sorted(items, key=lambda x: -x[1]["total"]):
                print("%3d  %s  %s" % (r["total"], os.path.basename(n), r["grade"]))


if __name__ == "__main__":
    main()
