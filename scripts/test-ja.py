#!/usr/bin/env python3
"""Run actual unittest checks and publish their Japanese names/results to Actions Summary."""
import json, os, pathlib, re, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
CATALOG = json.loads((ROOT / "tests/catalog-ja.json").read_text())


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


def label(test):
    value = test.shortDescription() or CATALOG.get(test._testMethodName, "")
    if not re.search(r"[ぁ-んァ-ン一-龯]", value):
        raise ValueError("日本語のテスト名がありません: " + test.id())
    return value.replace("|", "／").replace("\n", " ")


class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = {}

    def addSuccess(self, test):
        super().addSuccess(test)
        self.rows[test.id()] = "✅ 成功"

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.rows[test.id()] = "❌ 失敗"

    def addError(self, test, error):
        super().addError(test, error)
        self.rows[test.id()] = "❌ エラー"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.rows[test.id()] = "⏭ スキップ"

    def addExpectedFailure(self, test, error):
        super().addExpectedFailure(test, error)
        self.rows[test.id()] = "⏭ 既知の失敗"

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.rows[test.id()] = "❌ 想定外の成功"


def main():
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    names = {t.id(): label(t) for t in flatten(suite)}
    result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
    lines = [
        "## 自動テスト結果（日本語）",
        "",
        f"実行: {result.testsRun} 件 / 失敗: {len(result.failures)} / エラー: {len(result.errors)} / スキップ: {len(result.skipped)}",
        "",
        "| 結果 | テスト項目 | 識別子 |",
        "|---|---|---|",
    ]
    lines += [
        "| "
        + result.rows.get(identifier, "⚠ 未実行")
        + " | "
        + name
        + " | `"
        + identifier
        + "` |"
        for identifier, name in names.items()
    ]
    text = "\n".join(lines) + "\n"
    output = ROOT / "test-results-ja.md"
    output.write_text(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(text)
    raise SystemExit(not result.wasSuccessful())


if __name__ == "__main__":
    main()
