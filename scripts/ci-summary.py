#!/usr/bin/env python3
"""Summarize real Actions step outcomes in Japanese, including skipped checks."""
import json, os, pathlib

checks = json.loads(os.environ["CHECKS_JSON"])
steps = json.loads(os.environ["STEPS_JSON"])
labels = {
    "success": "✅ 成功",
    "failure": "❌ 失敗",
    "cancelled": "⏹ 中断",
    "skipped": "⏭ 未実行",
}
lines = ["## 検証項目", "", "| 結果 | 検証内容 |", "|---|---|"]
for identifier, label in checks.items():
    outcome = steps.get(identifier, {}).get("outcome", "skipped")
    lines.append("| " + labels.get(outcome, outcome) + " | " + label + " |")
with pathlib.Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as output:
    output.write("\n".join(lines) + "\n")
