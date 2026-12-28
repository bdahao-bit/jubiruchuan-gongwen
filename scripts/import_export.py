#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把「微信公众号文章导出助手」导出的文章（.md，带 title/date/album/url 元数据）清洗、
按文体分类、重命名后装入 references/articles/<文体>/。

用法（在 skill 根目录）：
    python3 scripts/import_export.py <导出文章所在的文件夹>
之后运行 python3 scripts/build_index.py 重建索引。

分类依据公众号标题中的关键词，规则在 classify() 中，可按自己的需要修改；
已存在相同标题的文章会跳过。只用 Python 标准库。
"""
import os
import re
import sys
import collections

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if len(sys.argv) < 2:
    print(__doc__)
    sys.exit(1)
RAW = sys.argv[1]
DEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "articles")
CHAR_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

# ---------- 分类 ----------
GENRES = ["领导讲话", "致辞演讲", "工作报告", "调研报告", "经验材料", "发言表态", "署名文章",
          "文件规定", "主持词", "写作方法论", "新闻消息", "原创随笔", "理论素材"]

# 手工指定（按公众号标题的关键片段匹配）
OVERRIDE = [
    ("好文更有好文风", "署名文章"),
    ("的案头卷，荐读", "署名文章"),
    ("文末附写作解析", "工作报告"),
    ("这篇安徽党代会报告是公文写作", "工作报告"),
    ("规划的建议》的说明", "文件规定"),
    ("推出重磅系列评论", "署名文章"),
    ("权威素材】1.2万字", "署名文章"),
    ("离任感言", "发言表态"),
    ("大笔杆子最新文章", "署名文章"),
    ("【美文赏析】在吉港澳", "致辞演讲"),
    ("公文写作大赛总结颁奖会议", "写作方法论"),
    ("整版重磅理论文章", "署名文章"),
    ("学习笔记", "理论素材"),
    ("为什么不能说“佩戴党徽”", "理论素材"),
    ("刊发三篇文章解读", "理论素材"),
    ("2025，上海何以赢得", "原创随笔"),
    ("全国卷高考作文", "原创随笔"),
    ("杭州的“人工智能第一城”怎么突围", "原创随笔"),
    ("有“北上深”在", "原创随笔"),
    ("白岩松", "致辞演讲"),
    ("新年献词", "致辞演讲"),
    ("给人民网网友的回信", "致辞演讲"),
    ("毕业典礼讲话《坚守的勇气》", "致辞演讲"),
    ("世界人工智能大会暨人工智能全球治理高级别会议开幕式上的主旨讲话", "致辞演讲"),
    ("专家公开课", "致辞演讲"),
    ("沈仲文", "署名文章"),
    ("五个字解密", "调研报告"),
    ("人民日报》历年元旦头版", "署名文章"),
    ("十万亿目标", "署名文章"),
    ("看深圳如何开局起步", "署名文章"),
    ("以正确用人导向引领干事创业导向", "署名文章"),
    ("“十四五”规划实施成效时的发言", "工作报告"),
    ("十二届市委六次全会全面部署", "工作报告"),
    ("【传达部署】", "领导讲话"),
    ("陈吉宁在这个全市大会上划重点", "新闻消息"),
    ("座谈会上，陈吉宁强调", "新闻消息"),
    ("这些干部，直接提拔", "新闻消息"),
    ("党中央决定，自2025年全国两会后", "新闻消息"),
    ("【表态】", "新闻消息"),
    ("在“浙江宣传”微信公众号四周年活动上的致辞", "致辞演讲"),
    ("【美文赏析】在省高质量发展大会上的讲话", "领导讲话"),
    ("【文章赏析】", "致辞演讲"),
    ("【致辞范文评析】", "写作方法论"),
    ("康辉清华大学讲座", "写作方法论"),
    ("何能逾千万", "写作方法论"),
    ("领导干部应带好头", "写作方法论"),
    (" Wen风", "写作方法论"),
    ("文风，党的作风建设", "写作方法论"),
    ("《求是》文章解析", "写作方法论"),
    ("把宏大叙事装进四个筐", "写作方法论"),
    ("在首届全国机关和事业单位思想政治工作研讨交流会上的讲话", "领导讲话"),
    ("机关党建工作经验交流座谈会发言摘登", "经验材料"),
    ("参加省委党校第68期中青年干部培训班总结", "经验材料"),
    ("学习教育总结范本", "经验材料"),
    ("市委办公室党支部经验交流", "经验材料"),
    ("12名处长、12篇好稿子", "发言表态"),
    ("7位省部级领导同志重磅发言稿汇编", "发言表态"),
    ("17个市州“一把手”表态", "发言表态"),
    ("9篇精彩千字文", "发言表态"),
    ("12位省级党委书记传达学习", "领导讲话"),
    ("15个省委书记四中全会精神", "领导讲话"),
    ("市委书记4300字讲话稿", "领导讲话"),
    ("感谢信", "文件规定"),
    ("关于发展新质生产力的意见》解读", "文件规定"),
    ("有关负责人就《关于发展新质生产力", "文件规定"),
]


DOCNAME = re.compile(r"讲话|致辞|报告|发言|意见|方案|总结|规划|献词|演讲|感谢信|回信|说明|理论文章|评论|社论")
STRONG_METHOD = re.compile(r"怎么写|如何写|怎样写|范文解析|逐句拆解|教你|炼成的|写法|解析|评析")
WEAK_METHOD = re.compile(r"写好|写作|写材料|文稿之|文风|笔杆|公文|起草|讲活|讲深、讲实|拿来主义|快速切入")


def classify(title, album, body):
    for key, g in OVERRIDE:
        if key in title:
            return g
    if album == "原创文章":
        return "原创随笔"
    if album == "公文写作方法论":
        return "写作方法论"
    if STRONG_METHOD.search(title) or (WEAK_METHOD.search(title) and not DOCNAME.search(title)):
        return "写作方法论"
    if "主持词" in title:
        return "主持词"
    if re.search(r"举行|召开全市领导干部会议|宣布中央决定", title):
        return "新闻消息"
    if re.search(r"调研|调查|对标研究|解密|实践与思考", title) and "署名" not in title:
        return "调研报告"
    if re.search(r"经验交流|经验材料|总结范本|培训总结|工作总结|个人总结", title):
        return "经验材料"
    if re.search(r"印发|规划建议|》的说明|工作规划|工作要点|意见》|解读\d+问|自身建设的意见|公报", title):
        return "文件规定"
    if re.search(r"政府工作报告|党代会|全体会议上的报告|全会上的报告|全会的报告", title):
        return "工作报告"
    if re.search(r"致辞|演讲|献词|欢迎辞|开学致辞|团拜会", title):
        return "致辞演讲"
    if re.search(r"表态|发言|研讨(?!班)|心得|体会(?!议)|感言|读后感|摘登|摘编", title) and not re.search(r"讲话稿|讲话实录|讲话摘要|讲话全文", title):
        return "发言表态"
    if re.search(r"讲话|开学第一课|党课|电视讲话", title) and "署名" not in title:
        return "领导讲话"
    if re.search(r"署名|理论文章|评论员|社论|撰文|刊发|刊播|发表|《求是》|理论版|解读|一文讲透", title):
        return "署名文章"
    if re.search(r"同志们", body[:200]):
        return "领导讲话"
    return "署名文章"


# ---------- 清洗 ----------
def clean_body(body):
    lines = []
    for line in body.splitlines():
        s = line.rstrip()
        if re.match(r"^\s*!\[[^\]]*\]\([^)]*\)\s*$", s):
            continue
        lines.append(s)
    text = "\n".join(lines)
    text = text.replace("****", "")
    text = re.sub(r"\*\*([，。、；：！？“”‘’（）《》\s]+)\*\*", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text + "\n"


PUBS = re.compile(r"^(人民日报|求是|学习时报|党建|前线|党课|光明日报|经济日报|新华每日电讯|半月谈|瞭望|解放日报|上观新闻|文汇报|新华日报|深圳特区报|南方日报|大众日报|湖南日报|湖北日报|云南日报|浙江日报|辽宁日报|吉林日报|福建日报|广西日报|海南日报|重庆日报|四川日报|贵州日报|安徽日报|江西日报|山东日报|河北日报|河南日报|山西日报|陕西日报|甘肃日报|天津日报|北京日报|中国青年报|工人日报|农民日报|法治日报|中国组织人事报|中国纪检监察报|人民论坛|旗帜|机关党建|紫光阁|秘书工作|应用写作|摘编|习近平谈治国理政|习近平经济文选|关于发展新质生产力的意见)")


def doc_title(title, genre=""):
    if genre == "写作方法论" or "》的说明" in title:
        return title.strip()
    cands = [c.strip() for c in re.findall(r"《([^》]+)》", title) if len(c.strip()) >= 5]
    cands = [c for c in cands if not PUBS.match(c)]
    if not cands:
        return title.strip()
    typed = [c for c in cands if DOCNAME.search(c)]
    return (typed or cands)[-1]


def safe_name(s, limit=70):
    s = re.sub(r"[\\/:*?\"<>|\r\n\t]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:limit].rstrip(" .") or "未命名"


def main():
    files = sorted(f for f in os.listdir(RAW) if f.endswith(".md") and f != "README.md")
    existing = set()
    for g in os.listdir(DEST):
        p = os.path.join(DEST, g)
        if os.path.isdir(p) and not g.startswith("_"):
            for f in os.listdir(p):
                if f.endswith(".md"):
                    m = re.search(r'^title:\s*"?(.*?)"?\s*$', open(os.path.join(p, f), encoding="utf-8").read(400), re.M)
                    if m:
                        existing.add(m.group(1).strip())
    duplicates = []
    used = collections.Counter()
    stats = collections.defaultdict(list)
    skipped = []
    manifest = []
    for f in files:
        raw = open(os.path.join(RAW, f), encoding="utf-8").read()
        m = re.match(r"\A---\s*\n(.*?)\n---\s*\n?", raw, re.S)
        meta, body = {}, raw
        if m:
            for line in m.group(1).splitlines():
                km = re.match(r"^([\w-]+)\s*:\s*(.*)$", line)
                if km:
                    meta[km.group(1)] = km.group(2).strip().strip('"')
            body = raw[m.end():]
        title = meta.get("title") or f
        img_count = len(re.findall(r"!\[[^\]]*\]\([^)]*\)", body))
        body = clean_body(body)
        chars = len(CHAR_RE.findall(body))
        if chars < 200 or (img_count > 4 and chars < 200 * img_count):  # 过短，或以图片为主
            skipped.append((f, chars))
            continue
        genre = classify(title, meta.get("album", ""), body)
        dt = doc_title(title, genre)
        if dt in existing or title in existing:
            duplicates.append(title)
            continue
        existing.add(dt)
        base = f"{genre}_{safe_name(dt)}"
        used[base] += 1
        name = base if used[base] == 1 else f"{base}_{used[base]}"
        out_dir = os.path.join(DEST, genre)
        os.makedirs(out_dir, exist_ok=True)
        fm = ["---", f'title: "{dt}"', f'pt_title: "{title}"', f"genre: {genre}", f"date: {meta.get('date','')}",
              f"url: {meta.get('url','')}", "---", ""]
        with open(os.path.join(out_dir, name + ".md"), "w", encoding="utf-8", newline="\n") as fo:
            fo.write("\n".join(fm) + body)
        stats[genre].append(chars)
        manifest.append((genre, chars, dt, name))

    print("已装入", len(manifest), "篇；跳过过短或空文章", len(skipped), "篇；重复跳过", len(duplicates), "篇")
    if skipped:
        print("  过短、为空或以图片为主：", [s[0] for s in skipped][:10])
    if duplicates:
        print("  已存在：", duplicates[:10])
    print("下一步：运行 python3 scripts/build_index.py 重建索引")
    for g in GENRES:
        v = sorted(stats[g])
        if v:
            print(f"{g}: {len(v)} 篇  字数 {v[0]}-{v[-1]}  中位 {v[len(v)//2]}")
    others = [g for g in stats if g not in GENRES]
    print("其他类别:", others)


if __name__ == "__main__":
    main()
