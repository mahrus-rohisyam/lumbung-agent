"""Run scripts/clean_unicode.py from Claude Code hooks.

PostToolUse (Write|Edit|MultiEdit|NotebookEdit): fix the file that was just written, then tell
Claude what changed so it re-reads the file before the next edit.

Stop: check (never fix) the git working tree for files the tool hook could not see, such as files
written through Bash. Each finding is reported once per session, so an untouched file does not
warn on every turn.

Never fails the session: any error exits 0 silently.
"""

import hashlib
import json
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

sys.path.insert(0, str(common.KIT / "scripts"))
import clean_unicode  # noqa: E402

# NBSP is often intentional in prose and markup; elsewhere it is a watermark or a paste accident.
KEEP_NBSP_SUFFIXES = {".md", ".markdown", ".mdx", ".html", ".htm", ".txt"}
MAX_REPORTED = 10
STOP_MAX_BYTES = 1_000_000  # the Stop scan skips bigger files so it stays well inside its timeout


def scan(path, fix):
    keep_nbsp = path.suffix.lower() in KEEP_NBSP_SUFFIXES
    return clean_unicode.process_file(path, fix=fix, keep_nbsp=keep_nbsp)


def describe(findings):
    lines = [f"{p}:{line}:{col}: {label} ({action})" for p, line, col, label, action in findings[:MAX_REPORTED]]
    if len(findings) > MAX_REPORTED:
        lines.append(f"... and {len(findings) - MAX_REPORTED} more")
    return "\n".join(lines)


def post_tool_use(data):
    tool_input = data.get("tool_input") or {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        return
    path = Path(raw)
    if not path.is_absolute():
        path = Path(data.get("cwd") or ".") / path
    if not path.is_file():
        return
    findings = scan(path, fix=True)
    if not findings:
        return
    msg = (
        f"lumbung clean_unicode removed {len(findings)} invisible/non-standard Unicode character(s) "
        f"from {path}. The file changed on disk: Read it again before the next Edit.\n" + describe(findings)
    )
    print(json.dumps({
        "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg},
    }))


def finding_key(finding, lines):
    """Keyed on the line's text, not its number, so edits elsewhere in the file do not re-warn."""
    path, line, _, label, _ = finding
    text = lines[line - 1] if line <= len(lines) else ""
    return hashlib.sha1(f"{path}\0{label}\0{text}".encode("utf-8")).hexdigest()[:16]


def changed_files(cwd):
    def git(*args):
        return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=cwd,
                              capture_output=True, text=True, timeout=5)

    top = git("rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return []
    root = Path(top.stdout.strip())
    status = git("status", "--porcelain", "--untracked-files=all")
    files = []
    for row in status.stdout.splitlines():
        if len(row) <= 3 or "D" in row[:2]:
            continue
        rel = row[3:].split(" -> ")[-1].strip().strip('"')
        p = root / rel
        if clean_unicode.SKIP_DIRS.intersection(Path(rel).parts):
            continue
        if p.is_file() and p.stat().st_size <= STOP_MAX_BYTES:
            files.append(p)
    return files


def stop(data):
    cwd = data.get("cwd") or "."
    findings, keys = [], {}
    for path in changed_files(cwd):
        found = scan(path, fix=False)
        if found:
            lines = path.read_bytes().decode("utf-8").split("\n")
            for f in found:
                keys[id(f)] = finding_key(f, lines)
            findings.extend(found)
    if not findings:
        return

    seen_file = common.DATA / "unicode-seen.json"
    try:
        seen = json.loads(seen_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    session = data.get("session_id") or "none"
    already = set(seen.get(session, []))
    new = [f for f in findings if keys[id(f)] not in already]
    if not new:
        return
    common.DATA.mkdir(parents=True, exist_ok=True)
    # Only the current session is written back, so the file never grows past one session. Two
    # sessions running at once overwrite each other; the cost is a repeated warning, nothing worse.
    seen_file.write_text(json.dumps({session: sorted(already | {keys[id(f)] for f in new})}), encoding="utf-8")

    print(json.dumps({
        "systemMessage": (
            f"clean_unicode: {len(new)} invisible/non-standard Unicode character(s) in changed files "
            "(check only, nothing modified). Fix with: python3 <lumbung>/scripts/clean_unicode.py --diff --fix\n"
            + describe(new)
        ),
    }))


def main():
    data = common.read_hook_input()
    event = data.get("hook_event_name")
    if event == "PostToolUse":
        post_tool_use(data)
    elif event == "Stop":
        stop(data)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # a broken hook must never break the session; leave a trace instead
        try:
            common.DATA.mkdir(parents=True, exist_ok=True)
            with open(common.DATA / "hook-errors.log", "a", encoding="utf-8") as log:
                log.write(time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + traceback.format_exc() + "\n")
        except OSError:
            pass
    sys.exit(0)
