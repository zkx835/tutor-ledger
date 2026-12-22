#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生成 AI Tutor 掌握度看板（离线单文件 HTML）。

用法:
    python make_dashboard.py [输出路径]
默认输出: dashboard.html

数据源: records/mastery.json, review.json, mistakes.json, progress.json
每次运行重新生成，不修改任何档案文件。
"""
import io
import json
import os
import re
import sys
from collections import defaultdict, Counter
from datetime import date, datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(BASE, "records")
DEFAULT_OUT = os.path.join(BASE, "dashboard.html")

# 掌握六档 → (背景色, 文字色, 排序权重)
STATUS_STYLE = {
    "稳定掌握": ("#15803d", "#ffffff", 5),
    "初步掌握": ("#86efac", "#14532d", 4),
    "学习中":   ("#bfdbfe", "#1e3a8a", 3),
    "待巩固":   ("#fde68a", "#78350f", 2),
    "需要复习": ("#fca5a5", "#7f1d1d", 1),
    "未学习":   ("#eef0f3", "#6b7280", 0),
}
STATUS_ORDER = ["稳定掌握", "初步掌握", "学习中", "待巩固", "需要复习", "未学习"]


def load(name, default):
    p = os.path.join(REC, name)
    if not os.path.exists(p):
        return default
    try:
        with io.open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception as e:
        print("读取 %s 失败: %s" % (name, e))
        return default


def chapter_of(ev):
    """从 evidence 里抽章节标记，如 'Ch1 §5 p84-p97' -> 'Ch1 §5'。"""
    m = re.search(r"Ch\s*(\d+)\s*§\s*(\d+)", ev)
    if m:
        return "Ch%s §%s" % (m.group(1), m.group(2))
    m = re.search(r"§\s*(\d+)", ev)
    if m:
        return "§" + m.group(1)
    m = re.search(r"Ch\s*(\d+)", ev)
    if m:
        return "Ch" + m.group(1)
    return "未标注章节"


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT

    ma = load("mastery.json", {"items": []})
    rv = load("review.json", {"items": []})
    mi = load("mistakes.json", {"items": []})
    pr = load("progress.json", {"courses": {}})

    items = ma.get("items", [])
    today = date.today()

    # ---------- 统计 ----------
    total = len(items)
    by_status = Counter(i.get("status", "未学习") for i in items)
    learned = total - by_status.get("未学习", 0)
    solid = by_status.get("稳定掌握", 0) + by_status.get("初步掌握", 0)
    rate = (solid / total * 100) if total else 0.0

    # 待复习（active 且到期日 <= 今天）
    due = []
    for r in rv.get("items", []):
        if not r.get("active", True):
            continue
        nr = r.get("next_review", "")
        try:
            d = datetime.strptime(nr, "%Y-%m-%d").date()
        except Exception:
            continue
        if d <= today:
            due.append((d, r))
    due.sort(key=lambda x: x[0])

    # 薄弱点
    weak = [i for i in items if i.get("status") in ("需要复习", "待巩固")]

    # 错题
    mistakes = mi.get("items", [])
    open_m = [m for m in mistakes if m.get("status", "open") == "open"]

    # ---------- 分组：课程 → 章节 → 知识点 ----------
    groups = defaultdict(lambda: defaultdict(list))
    for i in items:
        c = i.get("course", "未分类")
        ch = chapter_of(i.get("evidence", ""))
        groups[c][ch].append(i)

    def ch_key(ch):
        m = re.match(r"Ch(\d+)\s*§(\d+)", ch)
        if m:
            return (0, int(m.group(1)), int(m.group(2)), "")
        m = re.match(r"§(\d+)", ch)
        if m:
            return (1, 0, int(m.group(1)), "")
        m = re.match(r"Ch(\d+)$", ch)
        if m:
            return (2, int(m.group(1)), 0, "")
        return (3, 0, 0, ch)

    # ---------- 渲染：概览卡 ----------
    cards = [
        ("知识点总数", str(total), ""),
        ("已学", str(learned), "灰=未学习"),
        ("掌握（初步+稳定）", "%d（%.0f%%）" % (solid, rate), "口径：已计入掌握的占比"),
        ("今日到期复习", str(len(due)), "打开即查"),
        ("未解决错题", str(len(open_m)), "共 %d 道" % len(mistakes)),
    ]
    cards_html = "".join(
        '<div class="card"><div class="cv">%s</div><div class="cl">%s</div>'
        '<div class="cn">%s</div></div>' % (esc(v), esc(l), esc(n))
        for l, v, n in cards
    )

    # ---------- 渲染：状态图例 ----------
    legend_html = "".join(
        '<span class="lg"><i style="background:%s"></i>%s <b>%d</b></span>'
        % (STATUS_STYLE[s][0], s, by_status.get(s, 0))
        for s in STATUS_ORDER
    )

    # ---------- 渲染：热力图 ----------
    heat_blocks = []
    for course in sorted(groups.keys()):
        chs = sorted(groups[course].keys(), key=ch_key)
        rows = []
        for ch in chs:
            ks = groups[course][ch]
            ks_sorted = sorted(ks, key=lambda x: (-STATUS_STYLE.get(
                x.get("status", "未学习"), STATUS_STYLE["未学习"])[2], x.get("topic", "")))
            cells = []
            for k in ks_sorted:
                st = k.get("status", "未学习")
                bg, fg, _ = STATUS_STYLE.get(st, STATUS_STYLE["未学习"])
                tip = "%s｜%s｜更新 %s\n%s" % (
                    k.get("topic", ""), st, k.get("updated_at", ""),
                    k.get("evidence", ""))
                cells.append(
                    '<div class="cell" style="background:%s;color:%s" title="%s">%s</div>'
                    % (bg, fg, esc(tip), esc(k.get("topic", ""))))
            rows.append(
                '<div class="hrow"><div class="hlab">%s</div>'
                '<div class="hcells">%s</div></div>' % (esc(ch), "".join(cells)))
        heat_blocks.append(
            '<div class="course"><div class="cname">%s<span class="cnum">%d 个知识点</span></div>%s</div>'
            % (esc(course), sum(len(v) for v in groups[course].values()), "".join(rows)))

    # ---------- 渲染：待复习 ----------
    if due:
        due_html = "".join(
            '<li><span class="dtag">%s</span><b>%s</b> · %s'
            '<span class="dmeta">已复习 %d 次 · 间隔 %d 天</span></li>'
            % (esc(d.strftime("%m-%d")), esc(r.get("course", "")),
               esc(r.get("topic", "")), r.get("reps", 0), r.get("interval", 0))
            for d, r in due)
        due_html = '<ul class="list">%s</ul>' % due_html
    else:
        due_html = '<p class="empty">今天没有到期复习项。</p>'

    # ---------- 渲染：薄弱点 ----------
    if weak:
        weak_html = "".join(
            '<li><b>%s</b> · %s<span class="wtag" style="background:%s;color:%s">%s</span></li>'
            % (esc(w.get("course", "")), esc(w.get("topic", "")),
               STATUS_STYLE.get(w.get("status"), STATUS_STYLE["未学习"])[0],
               STATUS_STYLE.get(w.get("status"), STATUS_STYLE["未学习"])[1],
               esc(w.get("status", "")))
            for w in weak)
        weak_html = '<ul class="list">%s</ul>' % weak_html
    else:
        weak_html = '<p class="empty">暂无标记为「待巩固 / 需要复习」的知识点。</p>'

    # ---------- 渲染：错题 ----------
    if mistakes:
        ms = sorted(mistakes, key=lambda m: m.get("added", ""), reverse=True)[:12]
        mis_html = "".join(
            '<li><span class="dtag">%s</span><b>%s</b> · %s'
            '<span class="dmeta">%s</span></li>'
            % (esc(m.get("added", "")), esc(m.get("course", "")),
               esc(m.get("topic", m.get("question", "")[:40])),
               esc(m.get("status", "open")))
            for m in ms)
        mis_html = '<ul class="list">%s</ul>' % mis_html
    else:
        mis_html = '<p class="empty">错题本还是空的。做题时答错的题会自动进这里。</p>'

    # ---------- 渲染：进度备注 ----------
    prog_rows = []
    for c, p in sorted(pr.get("courses", {}).items()):
        prog_rows.append(
            '<tr><td class="pcn">%s</td><td><b>%s</b><div class="pnote">%s</div>'
            '<div class="phint">下一步：%s</div></td><td class="pdt">%s</td></tr>'
            % (esc(c), esc(p.get("topic", "")), esc(p.get("position", "")),
               esc(p.get("hint", "")), esc(p.get("updated_at", ""))))
    prog_html = ("<table class=\"ptab\"><thead><tr><th>课程</th><th>当前位置</th>"
                 "<th>更新</th></tr></thead><tbody>%s</tbody></table>" % "".join(prog_rows)
                 if prog_rows else '<p class="empty">暂无进度记录。</p>')

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>掌握度看板 · AI Tutor</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f6f7f9;color:#1f2430;
 font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
 font-size:14px;line-height:1.65}}
.wrap{{max-width:1080px;margin:0 auto;padding:32px 24px 64px}}
header{{display:flex;align-items:baseline;justify-content:space-between;margin-bottom:6px;flex-wrap:wrap;gap:8px}}
h1{{font-size:22px;margin:0;letter-spacing:-.2px}}
.sub{{color:#8a92a3;font-size:12px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:22px 0}}
.card{{background:#fff;border:1px solid #e6e8ee;border-radius:12px;padding:14px 16px}}
.cv{{font-size:24px;font-weight:650;letter-spacing:-.5px}}
.cl{{font-size:12.5px;color:#5b6376;margin-top:2px}}
.cn{{font-size:11.5px;color:#a2a9b8;margin-top:4px}}
section{{background:#fff;border:1px solid #e6e8ee;border-radius:14px;padding:20px 22px;margin-bottom:18px}}
h2{{font-size:15px;margin:0 0 4px;display:flex;align-items:center;gap:8px}}
h2 .n{{font-weight:400;color:#a2a9b8;font-size:12px}}
.legend{{display:flex;flex-wrap:wrap;gap:14px;margin:12px 0 20px;font-size:12.5px;color:#5b6376}}
.lg{{display:inline-flex;align-items:center;gap:6px}}
.lg i{{width:11px;height:11px;border-radius:3px;display:inline-block}}
.course{{margin-top:18px}}
.course:first-of-type{{margin-top:6px}}
.cname{{font-weight:600;font-size:14px;margin-bottom:10px;padding-bottom:6px;border-bottom:1px solid #eef0f4}}
.cnum{{font-weight:400;color:#a2a9b8;font-size:12px;margin-left:10px}}
.hrow{{display:flex;gap:12px;margin-bottom:8px}}
.hlab{{flex:0 0 88px;font-size:12px;color:#7b8395;padding-top:7px;text-align:right;
 font-variant-numeric:tabular-nums}}
.hcells{{flex:1;display:flex;flex-wrap:wrap;gap:6px}}
.cell{{padding:5px 10px;border-radius:7px;font-size:12.5px;cursor:default;
 border:1px solid rgba(0,0,0,.05);transition:transform .12s}}
.cell:hover{{transform:translateY(-1px);box-shadow:0 3px 10px rgba(0,0,0,.09)}}
.list{{margin:10px 0 0;padding-left:0;list-style:none}}
.list li{{padding:9px 0;border-bottom:1px dashed #eef0f4;display:flex;align-items:baseline;
 gap:10px;flex-wrap:wrap}}
.list li:last-child{{border-bottom:none}}
.dtag{{font-variant-numeric:tabular-nums;font-size:11.5px;color:#8a92a3;
 background:#f2f4f7;border-radius:5px;padding:1px 7px}}
.dmeta{{font-size:12px;color:#a2a9b8;margin-left:auto}}
.wtag{{font-size:11.5px;padding:1px 8px;border-radius:5px}}
.ptab{{width:100%;border-collapse:collapse;margin-top:10px}}
.ptab th{{text-align:left;font-size:12px;color:#8a92a3;font-weight:500;
 padding:6px 10px;border-bottom:1px solid #eef0f4}}
.ptab td{{padding:12px 10px;border-bottom:1px solid #f4f5f8;vertical-align:top}}
.pcn{{font-weight:600;white-space:nowrap;width:110px}}
.pnote{{color:#5b6376;margin-top:3px}}
.phint{{color:#98a0b0;font-size:12.5px;margin-top:4px}}
.pdt{{color:#a2a9b8;font-size:12px;white-space:nowrap;width:90px}}
.empty{{color:#a2a9b8;margin:12px 0 0}}
footer{{text-align:center;color:#b4bac6;font-size:11.5px;margin-top:26px}}
@media(max-width:640px){{.hlab{{flex:0 0 62px}}.wrap{{padding:20px 14px 48px}}}}
</style></head><body><div class="wrap">
<header><h1>掌握度看板</h1><span class="sub">生成于 {now}</span></header>
<div class="sub">「讲过」不等于「掌握」——此表只反映检测结果，不反映讲课进度。</div>

<div class="cards">{cards}</div>

<section>
  <h2>掌握分布 <span class="n">六档状态</span></h2>
  <div class="legend">{legend}</div>
  <h2>课程 × 章节热力图 <span class="n">悬停查看依据</span></h2>
  {heat}
</section>

<section>
  <h2>今日到期复习 <span class="n">{ndue} 项</span></h2>
  {due}
</section>

<section>
  <h2>薄弱点 <span class="n">{nweak} 项</span></h2>
  {weak}
</section>

<section>
  <h2>错题时间线 <span class="n">最近 {nmis}</span></h2>
  {mis}
</section>

<section>
  <h2>当前进度与下一步</h2>
  {prog}
</section>

<footer>AI-Tutor-OS · 本页由 make_dashboard.py 生成，刷新数据请重新运行以重建</footer>
</div></body></html>""".format(
        now=now, cards=cards_html, legend=legend_html,
        heat="".join(heat_blocks) or '<p class="empty">暂无知识点。</p>',
        ndue=len(due), due=due_html,
        nweak=len(weak), weak=weak_html,
        nmis=len(mistakes), mis=mis_html, prog=prog_html)

    with io.open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print("已生成: %s" % out_path)
    print("知识点 %d | 已学 %d | 掌握 %d (%.0f%%) | 待复习 %d | 错题 %d"
          % (total, learned, solid, rate, len(due), len(mistakes)))


if __name__ == "__main__":
    main()
