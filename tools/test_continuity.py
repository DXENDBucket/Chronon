"""Regression checks for the handoff, using only an isolated directory."""
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import continuity
from continuity import CURRENT, ROADMAP, goal_text, inspect


class ContinuityTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write("AGENTS.md", "[交接](docs/current.md)")
        self.goal = "## 新阶段\n### 可复制目标\n\n说明。\n\n```text\n第一段\n\n第二段\n```\n"
        self.write(ROADMAP, self.goal)
        self.write("docs/research.md", "[项目外部](https://example.org)")
        self.write("experiments/TEMPLATE.md", "```text\n[示意](missing)\n```")
        self.write("dist/a.jar")
        self.write("dist/b.jar")
        self.write("experiments/99/README.md")
        self.write("experiments/100/README.md")
        self.write("README.md", "[交接](docs/current.md) [报告](experiments/100/README.md) [库](dist/a.jar)")
        self.note = """## 最新证据
[报告](../experiments/100/README.md#范围)
## 当前决定
[库](../dist/a.jar)
## 下一个问题
哪种输入能推翻假设？
## 改向条件
找出反例。
"""
        self.write(CURRENT, self.note)

    def write(self, relative, text=""):
        path = self.root/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_numeric_order_and_draft(self):
        self.write("experiments/101/notes.md")
        self.write(CURRENT, self.note + "[历史版本](../dist/b.jar)")
        latest, _, errors = inspect(self.root)
        self.assertEqual(latest, "experiments/100/README.md")
        self.assertEqual(errors, [])

    def test_stale_entry_points(self):
        self.write("experiments/101/README.md")
        errors = inspect(self.root)[2]
        self.assertEqual(len(errors), 2)
        self.assertTrue(all("101/README.md" in error for error in errors))

    def test_goal_preserves_paragraphs(self):
        self.write(ROADMAP, self.goal+self.goal.replace("第一段", "过期"))
        self.assertEqual(goal_text(self.root), "第一段\n\n第二段")

    def test_copy_uses_explicit_utf8_stdin(self):
        text = "第 250 轮\n\n100 μs · 交接 → 验证"
        with patch.object(continuity.sys, "platform", "win32"), \
                patch.dict(continuity.os.environ, SystemRoot="Windows"), \
                patch.object(continuity.subprocess, "run") as run:
            continuity.copy_goal(text)
        self.assertEqual(run.call_args.kwargs["input"], text.encode("utf-8"))
        self.assertNotIn(text, run.call_args.args[0][-1])
        self.assertTrue(run.call_args.kwargs["check"])

    @unittest.skipUnless(continuity.sys.platform=="win32","Windows PowerShell bridge")
    def test_windows_decodes_actual_goal_without_touching_clipboard(self):
        text = goal_text(continuity.ROOT)+"\n\n100 μs · 冷启动 → 🧱"
        with patch.object(continuity.subprocess, "run") as run:
            continuity.copy_goal(text)
        argv = run.call_args.args[0].copy()
        # Stop at the clipboard boundary and send the exact UTF-16 code units back as ASCII.
        script, boundary, _ = argv[-1].partition("Add-Type -AssemblyName System.Windows.Forms")
        self.assertTrue(boundary)
        argv[-1] = script+"[Console]::Write([Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($goal)))"
        result = continuity.subprocess.run(argv, stdout=continuity.subprocess.PIPE, **run.call_args.kwargs)
        import base64
        self.assertEqual(base64.b64decode(result.stdout).decode("utf-16-le"), text)

    def test_copy_only_after_valid_handoff(self):
        with patch.object(continuity, "ROOT", self.root), patch.object(continuity, "copy_goal") as copy, \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(continuity.main(["--copy-goal"]), 0)
            copy.assert_called_once_with("第一段\n\n第二段")
            self.assertNotIn("第一段", out.getvalue())
            copy.reset_mock()
            self.write(ROADMAP, "## 未写完\n"+self.goal)
            self.assertEqual(continuity.main(["--copy-goal"]), 1)
            copy.assert_not_called()

    def test_incomplete_goal_never_selects_history(self):
        for first in ("## 新阶段\n", self.goal[:-4], self.goal.replace("第一段\n\n第二段"," ")):
            with self.subTest(first=first):
                self.write(ROADMAP,first+self.goal)
                self.assertIn(ROADMAP, " ".join(inspect(self.root)[2]))
                with self.assertRaises(ValueError):
                    goal_text(self.root)

    def test_invalid_handoffs(self):
        for note, message in [
            (self.note.replace("100/", "99/"), "最新证据"),
            (self.note.replace("a.jar", "b.jar"), "dist"),
            (self.note.replace("找出反例。", ""), "改向条件"),
            (self.note + "## 当前决定\n重复", "当前决定"),
            (self.note + "[数据](missing.csv)", "missing.csv"),
        ]:
            with self.subTest(message=message):
                self.write(CURRENT, note)
                self.assertIn(message, " ".join(inspect(self.root)[2]))


if __name__ == "__main__":
    unittest.main()
