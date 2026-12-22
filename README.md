# Tutor Ledger · 学习记录工具

**[▶ 试用复习清单 · Try a review ↗](https://zkx835.github.io/tutor-ledger/)**

选择知识点并按 0 到 5 分自评，观察下次复习日期。网页只演示复习调度，示例数据仅在当前标签页保留。

Rate your recall and see the next review date. This tab-scoped demo focuses on the review scheduler. The full record tools run locally.

Track mastery, mistakes and spaced review across tutoring sessions with a local CLI and HTML dashboard.

一次辅导结束后，怎样区分“已经讲过”和“能独立做对”？这个从 AI Tutor OS 提取的记录层分开保存进度、掌握证据、错题和复习日期。

![Tutor Ledger · 学习记录工具 · local preview](docs/preview.png)

## 本地运行 / Run locally

Python 3.10+ · standard library · local JSON

```sh
python scripts/tutor_tools.py init
python scripts/tutor_tools.py mastery-set Matrix Rank 学习中
python scripts/tutor_tools.py review-add Matrix Rank
python scripts/tutor_tools.py review-due
python scripts/make_dashboard.py
```

打开 dashboard.html。将 Matrix 和 Rank 换成课程名与知识点。只恢复自己创建并信任的备份。

Open dashboard.html. Replace Matrix and Rank with your own course and topic. Restore only trusted personal backups.

## How it works

The CLI stores JSON files in records. Review scores update an SM-2 style schedule. The dashboard script reads those files and emits a static HTML report. A tutor or learner supplies the observations.

## 验证范围 / Verification

已移除机器专属路径，用虚构记录验证初始化、状态写入、复习查询和看板生成。

The hard-coded home path was removed. Initialization, mastery updates, due review and dashboard generation were tested with dummy data.

## 已知限制与下一步 / Limits and next steps

本版只包含数据工具，教学提示、模型和真实档案均未打包。下一步增加跨版本记录校验和导入预览。

This edition contains only the data tools. Teaching prompts, models and learner files are excluded. Next, add schema checks and import previews.

## 开发与来源 / Development and credits

本项目采用 AI 辅助开发。截图或视频帧来自本地运行，展示数据仅用于演示。

AI coding tools assisted development. The preview comes from a local run with demo content.

No external packages. 本地报告可能包含个人信息。 Keep generated reports private.
