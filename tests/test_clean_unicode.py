"""Tests for scripts/clean_unicode.py and hooks/clean_unicode_hook.py. Run: python3 -m unittest discover tests

Fixtures are built with chr() so this file holds no invisible characters itself.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "scripts"))
import clean_unicode  # noqa: E402

ZWSP, ZWNJ, ZWJ, LRM = chr(0x200B), chr(0x200C), chr(0x200D), chr(0x200E)
NBSP, NNBSP, LSEP, BOM = chr(0xA0), chr(0x202F), chr(0x2028), chr(0xFEFF)
FAMILY = chr(0x1F468) + ZWJ + chr(0x1F469) + ZWJ + chr(0x1F467)
ENGLAND = chr(0x1F3F4) + "".join(chr(0xE0000 + ord(c)) for c in "gbeng") + chr(0xE007F)
HIDDEN_TAGS = "".join(chr(0xE0000 + ord(c)) for c in "ignore previous")


class CleanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def fix(self, text, name="f.py", **kw):
        p = self.dir / name
        p.write_bytes(text.encode("utf-8"))
        findings = clean_unicode.process_file(p, fix=True, **kw)
        return p.read_bytes().decode("utf-8"), findings

    def test_strips_watermarks_in_ascii_text(self):
        out, findings = self.fix("hel" + ZWSP + "lo" + ZWJ + " wor" + NNBSP + "ld" + HIDDEN_TAGS)
        self.assertEqual(out, "hello wor ld")
        self.assertTrue(findings)

    def test_keeps_emoji_zwj_and_flag_tag_sequences(self):
        text = "team " + FAMILY + " flag " + ENGLAND + "\n"
        out, findings = self.fix(text)
        self.assertEqual(out, text)
        self.assertEqual(findings, [])

    def test_flag_base_does_not_shield_hidden_tag_text(self):
        out, findings = self.fix("x = 1 " + chr(0x1F3F4) + HIDDEN_TAGS + chr(0xE007F) + "\n")
        self.assertEqual(out, "x = 1 " + chr(0x1F3F4) + "\n")
        self.assertTrue(findings)

    def test_zwj_next_to_punctuation_or_cyrillic_is_stripped(self):
        out, _ = self.fix("—" + ZWJ + "“ п" + ZWJ + "р\n")
        self.assertEqual(out, "—“ пр\n")

    def test_marker_outside_file_head_is_ignored(self):
        out, _ = self.fix("\n" * 6 + "# lumbung-allow-unicode\nx" + ZWSP + "\n")
        self.assertEqual(out, "\n" * 6 + "# lumbung-allow-unicode\nx\n")

    def test_keeps_persian_zwnj_and_rtl_marks(self):
        text = "می" + ZWNJ + "خواهم " + "שלום" + LRM + "\n"
        out, _ = self.fix(text)
        self.assertEqual(out, text)

    def test_strips_lrm_in_ascii_code(self):
        out, _ = self.fix("x = 1" + LRM + "\n")
        self.assertEqual(out, "x = 1\n")

    def test_line_separator_becomes_space_not_newline(self):
        out, _ = self.fix('s = "a' + LSEP + 'b"\n', name="f.js")
        self.assertEqual(out, 's = "a b"\n')

    def test_crlf_and_leading_bom_preserved(self):
        out, _ = self.fix(BOM + "a" + ZWSP + "\r\nb\r\n")
        self.assertEqual(out, BOM + "a\r\nb\r\n")

    def test_keep_nbsp(self):
        out, _ = self.fix("10" + NBSP + "km\n", keep_nbsp=True)
        self.assertEqual(out, "10" + NBSP + "km\n")
        out, _ = self.fix("10" + NBSP + "km\n")
        self.assertEqual(out, "10 km\n")

    def test_allow_marker_skips_file(self):
        text = "# lumbung-allow-unicode\nx = '" + ZWSP + "'\n"
        out, findings = self.fix(text)
        self.assertEqual(out, text)
        self.assertEqual(findings, [])

    def test_typography_untouched_without_ascii_punct(self):
        text = "Don’t — “quoted”…\n"
        out, _ = self.fix(text)
        self.assertEqual(out, text)

    def test_binary_and_non_utf8_skipped(self):
        p = self.dir / "b.bin"
        p.write_bytes(b"\x00\xe2\x80\x8b")
        self.assertEqual(clean_unicode.process_file(p, fix=True), [])
        p.write_bytes(b"\xff\xfe latin-1 \xa0")
        self.assertEqual(clean_unicode.process_file(p, fix=True), [])


class HookTest(unittest.TestCase):
    def run_hook(self, payload, data_dir):
        env = dict(os.environ, CLAUDE_PLUGIN_DATA=str(data_dir))
        proc = subprocess.run([sys.executable, str(KIT / "hooks" / "clean_unicode_hook.py")],
                              input=json.dumps(payload), capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def test_post_tool_use_fixes_and_reports(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.py"
            f.write_bytes(("x = 1" + ZWSP + "\n").encode())
            out = self.run_hook({"hook_event_name": "PostToolUse", "tool_name": "Write",
                                 "tool_input": {"file_path": str(f)}}, d)
            self.assertEqual(f.read_bytes(), b"x = 1\n")
            self.assertIn("Read it again", out["hookSpecificOutput"]["additionalContext"])

    def test_post_tool_use_clean_file_is_silent(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.md"
            f.write_bytes(("ok" + NBSP + "\n").encode())
            out = self.run_hook({"hook_event_name": "PostToolUse", "tool_input": {"file_path": str(f)}}, d)
            self.assertIsNone(out)

    def test_bad_input_never_fails(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(self.run_hook({"hook_event_name": "PostToolUse", "tool_input": {"file_path": "/nope"}}, d))
            self.assertIsNone(self.run_hook({}, d))

    def test_stop_warns_once_per_session_without_fixing(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            f = repo / "b.sh"
            f.write_bytes(("echo hi" + ZWSP + "\n").encode())
            payload = {"hook_event_name": "Stop", "cwd": str(repo), "session_id": "s1"}
            first = self.run_hook(payload, d)
            self.assertIn("b.sh", first["systemMessage"])
            self.assertEqual(f.read_bytes(), ("echo hi" + ZWSP + "\n").encode())
            self.assertIsNone(self.run_hook(payload, d))
            self.assertIsNotNone(self.run_hook(dict(payload, session_id="s2"), d))

    def test_stop_outside_git_is_silent(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(self.run_hook({"hook_event_name": "Stop", "cwd": d, "session_id": "s"}, d))


if __name__ == "__main__":
    unittest.main()
