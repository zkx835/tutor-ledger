# -*- coding: utf-8 -*-
"""AI Tutor OS 数据层工具
用法: python tutor_tools.py <子命令> [参数]
子命令:
  init                          初始化所有记录文件(已存在则跳过)
  status                        概览: 进度/掌握/待复习/错题数
  progress <course> <json>      更新课程进度(json: {"topic":..,"position":..,"hint":..})
  mastery-set <course> <topic> <status> [evidence]
  mastery-list [course]
  mistake-add <json>            添加错题(json 字段见 MISTAKE_FIELDS)
  mistake-list [course] [status]
  mistake-update <id> <json>    更新错题字段
  review-add <course> <topic>   加入复习队列
  review-due                    列出到期复习项
  review-answer <id> <q>        记录复习结果 q=0..5(SM-2 质量分)
  backup                        打包整个档案到 backups/
  restore <zip>                 从备份恢复(覆盖前自动再备份当前)
  export <dir>                  导出全部记录到指定目录(纯文本)
所有 JSON 参数用 UTF-8。日期均为本地日期 YYYY-MM-DD。
"""
import argparse, json, sys, os, zipfile, datetime, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(ROOT, "records")
P_PROGRESS = os.path.join(REC, "progress.json")
P_MASTERY = os.path.join(REC, "mastery.json")
P_MISTAKES = os.path.join(REC, "mistakes.json")
P_REVIEW = os.path.join(REC, "review.json")
P_QUESTIONS = os.path.join(REC, "questions.md")
BK = os.path.join(ROOT, "backups")

STATUSES = ["未学习", "学习中", "待巩固", "初步掌握", "稳定掌握", "需要复习"]
MISTAKE_FIELDS = ["course", "topic", "question", "user_answer", "correct_answer",
                  "error_type", "cause", "status"]  # status: open/retested/resolved

def today():
    return datetime.date.today().isoformat()

def load(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8-sig") as f:  # sig 兼容外部工具写入的 BOM
        return json.load(f)

def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)  # 原子写入防损坏

def parse_json_arg(s):
    """支持直接 JSON 字符串或 @文件路径(避免 shell 引号问题,推荐后者)"""
    if s.startswith("@"):
        with open(s[1:], encoding="utf-8-sig") as f:  # sig 兼容 PowerShell BOM
            return json.load(f)
    return json.loads(s)

def cmd_init(a):
    save(P_PROGRESS, load(P_PROGRESS, {"courses": {}}))
    save(P_MASTERY, load(P_MASTERY, {"items": []}))
    save(P_MISTAKES, load(P_MISTAKES, {"items": [], "next_id": 1}))
    save(P_REVIEW, load(P_REVIEW, {"items": [], "next_id": 1}))
    if not os.path.exists(P_QUESTIONS):
        with open(P_QUESTIONS, "w", encoding="utf-8") as f:
            f.write("# 未解决的疑问\n\n(记录日期 / 课程 / 问题 / 当前状态)\n")
    print("OK init")

def cmd_status(a):
    pr, ma, mi, rv = load(P_PROGRESS, {"courses":{}}), load(P_MASTERY,{"items":[]}), load(P_MISTAKES,{"items":[]}), load(P_REVIEW,{"items":[]})
    lines = ["== 进度 =="]
    for c, v in pr.get("courses", {}).items():
        lines.append(f"{c}: {v.get('topic','?')} @ {v.get('position','?')} (更新 {v.get('updated_at','?')})")
    if not pr.get("courses"): lines.append("(无)")
    lines.append("== 掌握分布 ==")
    from collections import Counter
    cnt = Counter(i["status"] for i in ma["items"])
    lines.append(", ".join(f"{s}:{n}" for s, n in cnt.items()) or "(无记录)")
    due = [i for i in rv["items"] if i["next_review"] <= today() and i.get("active", True)]
    lines.append(f"== 待复习: {len(due)} 项 ==")
    for i in due[:20]:
        lines.append(f"  #{i['id']} {i['course']}/{i['topic']} (到期 {i['next_review']})")
    open_m = [m for m in mi["items"] if m.get("status") == "open"]
    lines.append(f"== 未解决错题: {len(open_m)} / 共 {len(mi['items'])} ==")
    print("\n".join(lines))

def cmd_progress(a):
    pr = load(P_PROGRESS, {"courses": {}})
    d = parse_json_arg(a.json_)
    c = pr["courses"].setdefault(a.course, {})
    c.update({"topic": d.get("topic", ""), "position": d.get("position", ""),
              "hint": d.get("hint", ""), "updated_at": today()})
    save(P_PROGRESS, pr); print("OK progress")

def cmd_mastery_set(a):
    if a.status not in STATUSES:
        sys.exit(f"状态须为: {STATUSES}")
    ma = load(P_MASTERY, {"items": []})
    for i in ma["items"]:
        if i["course"] == a.course and i["topic"] == a.topic:
            i.update(status=a.status, evidence=a.evidence or i.get("evidence",""), updated_at=today()); break
    else:
        ma["items"].append({"course": a.course, "topic": a.topic, "status": a.status,
                            "evidence": a.evidence or "", "updated_at": today()})
    save(P_MASTERY, ma); print("OK mastery-set")

def cmd_mastery_list(a):
    ma = load(P_MASTERY, {"items": []})
    for i in ma["items"]:
        if a.course and i["course"] != a.course: continue
        print(f"{i['course']} | {i['topic']} | {i['status']} | 依据: {i.get('evidence','')} | {i['updated_at']}")

def cmd_mistake_add(a):
    mi = load(P_MISTAKES, {"items": [], "next_id": 1})
    d = parse_json_arg(a.json_)
    item = {"id": mi["next_id"], "added": today(), "status": "open"}
    for k in MISTAKE_FIELDS:
        if k == "status":
            continue  # status 默认 open,防止空串覆盖
        item[k] = d.get(k, "")
    if d.get("status"):
        item["status"] = d["status"]
    mi["items"].append(item); mi["next_id"] += 1
    save(P_MISTAKES, mi); print(f"OK mistake-add id={item['id']}")

def cmd_mistake_list(a):
    mi = load(P_MISTAKES, {"items": []})
    for m in mi["items"]:
        if a.course and m.get("course") != a.course: continue
        if a.status and m.get("status") != a.status: continue
        print(json.dumps(m, ensure_ascii=False))

def cmd_mistake_update(a):
    mi = load(P_MISTAKES, {"items": []})
    d = parse_json_arg(a.json_)
    for m in mi["items"]:
        if m["id"] == int(a.id):
            m.update(d); m["updated_at"] = today(); save(P_MISTAKES, mi); print("OK"); return
    sys.exit("无此错题 id")

def sm2(item, q):
    """SM-2: q=0..5。q<3 重置;否则扩间隔。"""
    if q < 3:
        item["reps"], item["interval"] = 0, 1
    else:
        item["reps"] = item.get("reps", 0) + 1
        if item["reps"] == 1: item["interval"] = 1
        elif item["reps"] == 2: item["interval"] = 6
        else:
            item["ease"] = max(1.3, item.get("ease", 2.5) + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
            item["interval"] = max(1, round(item.get("interval", 1) * item["ease"]))
    item["next_review"] = (datetime.date.today() + datetime.timedelta(days=item["interval"])).isoformat()
    item["last_result"], item["active"] = q, q >= 3
    return item

def cmd_review_add(a):
    rv = load(P_REVIEW, {"items": [], "next_id": 1})
    for i in rv["items"]:
        if i["course"] == a.course and i["topic"] == a.topic:
            i["active"] = True; save(P_REVIEW, rv); print(f"OK 已存在 id={i['id']} 重新激活"); return
    rv["items"].append({"id": rv["next_id"], "course": a.course, "topic": a.topic,
                        "ease": 2.5, "interval": 0, "reps": 0,
                        "next_review": today(), "active": True})
    rv["next_id"] += 1; save(P_REVIEW, rv); print(f"OK review-add id={rv['next_id']-1}")

def cmd_review_due(a):
    rv = load(P_REVIEW, {"items": []})
    n = 0
    for i in rv["items"]:
        if i.get("active") and i["next_review"] <= today():
            print(json.dumps(i, ensure_ascii=False)); n += 1
    if not n: print("(无到期项)")

def cmd_review_answer(a):
    rv = load(P_REVIEW, {"items": []})
    q = int(a.q)
    for i in rv["items"]:
        if i["id"] == int(a.id):
            sm2(i, q); save(P_REVIEW, rv)
            print(f"OK 下次复习: {i['next_review']}" + ("" if q >= 3 else " (未通过,明日起重新计)"))
            return
    sys.exit("无此复习项 id")

def cmd_backup(a):
    os.makedirs(BK, exist_ok=True)
    dst = os.path.join(BK, f"ai-tutor-os-{datetime.datetime.now():%Y%m%d-%H%M%S}.zip")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(ROOT):
            if os.path.abspath(base).startswith(os.path.abspath(BK)): continue
            for fn in files:
                p = os.path.join(base, fn)
                if p.endswith(".tmp"): continue
                z.write(p, os.path.relpath(p, ROOT))
    print(f"OK backup -> {dst}")

def cmd_restore(a):
    if not os.path.exists(a.zip): sys.exit("备份文件不存在")
    cmd_backup(None)  # 恢复前先备份当前
    with zipfile.ZipFile(a.zip) as z:
        z.extractall(ROOT)
    print("OK restore (当前状态已先备份)")

def cmd_export(a):
    os.makedirs(a.dir, exist_ok=True)
    for p in [P_PROGRESS, P_MASTERY, P_MISTAKES, P_REVIEW, P_QUESTIONS]:
        if os.path.exists(p): shutil.copy2(p, os.path.join(a.dir, os.path.basename(p)))
    print(f"OK export -> {a.dir}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(f=cmd_init)
    sub.add_parser("status").set_defaults(f=cmd_status)
    p = sub.add_parser("progress"); p.add_argument("course"); p.add_argument("json_"); p.set_defaults(f=cmd_progress)
    p = sub.add_parser("mastery-set"); p.add_argument("course"); p.add_argument("topic"); p.add_argument("status"); p.add_argument("evidence", nargs="?"); p.set_defaults(f=cmd_mastery_set)
    p = sub.add_parser("mastery-list"); p.add_argument("course", nargs="?"); p.set_defaults(f=cmd_mastery_list)
    p = sub.add_parser("mistake-add"); p.add_argument("json_"); p.set_defaults(f=cmd_mistake_add)
    p = sub.add_parser("mistake-list"); p.add_argument("course", nargs="?"); p.add_argument("status", nargs="?"); p.set_defaults(f=cmd_mistake_list)
    p = sub.add_parser("mistake-update"); p.add_argument("id"); p.add_argument("json_"); p.set_defaults(f=cmd_mistake_update)
    p = sub.add_parser("review-add"); p.add_argument("course"); p.add_argument("topic"); p.set_defaults(f=cmd_review_add)
    p = sub.add_parser("review-due").set_defaults(f=cmd_review_due)
    p = sub.add_parser("review-answer"); p.add_argument("id"); p.add_argument("q"); p.set_defaults(f=cmd_review_answer)
    sub.add_parser("backup").set_defaults(f=cmd_backup)
    p = sub.add_parser("restore"); p.add_argument("zip"); p.set_defaults(f=cmd_restore)
    p = sub.add_parser("export"); p.add_argument("dir"); p.set_defaults(f=cmd_export)
    a = ap.parse_args(); a.f(a)

if __name__ == "__main__":
    main()
