"""Send inert Bash tool payloads to the guard; never run the tested commands."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude/hooks/block-direct-tmux.py"
SETTINGS = ROOT / ".claude/settings.json"

# Original Muse 2026-12-26 regression cases (18 block, 9 allow).
ORIGINAL_BLOCK = [
    "tmux ls",
    "tmux send-keys -t codex 'hello' Enter",
    "/opt/homebrew/bin/tmux ls",
    "./tmux ls",
    "'tmux' ls",
    "sudo tmux ls",
    "env FOO=1 tmux ls",
    "FOO=1 tmux ls",
    "command tmux ls",
    "exec tmux ls",
    "timeout 5 tmux ls",
    "cd /tmp && tmux ls",
    "echo hi; tmux ls",
    "(tmux ls)",
    "echo $(tmux ls)",
    'bash -c "tmux ls"',
    "sh -c 'cd /tmp && tmux send-keys -t codex hi Enter'",
    "xargs tmux",
]
ORIGINAL_ALLOW = [
    "grep -rn tmux .",
    "echo tmux",
    'echo "tmux is blocked here"',
    "cat tmux.conf",
    "git log --grep=tmux",
    "ls tmux*",
    "go test ./...",
    "rg -n 'send-keys' --glob '*.go'",
    "python3 -m json.tool settings.json",
]

ADDED_BLOCK = [
    "tmux",
    "sudo -u root tmux ls",
    "env -- tmux ls",
    "env -u NAME tmux ls",
    "timeout -s TERM 5s tmux ls",
    "xargs -n 1 tmux",
    "if tmux ls; then echo yes; fi",
    "while tmux ls; do echo done; done",
    "! tmux ls",
    "echo hi\n\ttmux ls",
    'echo "$(tmux ls)"',
    "echo `tmux ls`",
    "echo $(echo $(tmux ls))",
    "bash -lc 'echo hi; tmux ls'",
    "find . -exec tmux ls \\;",
    "t\\mux ls",
    "t'mu'x ls",
    "echo hi | tmux",
]
ADDED_ALLOW = [
    "printf '%s\\n' 'example; tmux ls'",
    "echo '$(tmux ls)'",
    "echo \"example; tmux ls\"",
    "grep -n '/opt/homebrew/bin/tmux' CLAUDE.md",
    "echo '# comment; tmux ls'",
    "echo hi # tmux ls",
    "printf '%s\\n' 'tmux | cat'",
    "command -v tmux",
    "which tmux",
    "cat <<'EOF'\ntmux ls\nEOF\n",
    "cat <<'EOF'\ntmux ls\nEOF\necho done",
    "cat <<< 'tmux ls'",
    "make test-evidence",
    "sbt test",
    "git diff --stat",
    "rm -f target/tmp-test-output",
]


def submit_raw(raw, program=None):
    return subprocess.run(
        program or [sys.executable, str(HOOK)],
        input=raw,
        capture_output=True,
        text=True,
        timeout=5,
    )


def submit(command, program=None):
    return submit_raw(json.dumps({
        "hook_event_name": "PreToolUse", "tool_name": "Bash",
        "tool_input": {"command": command},
    }), program)


class TmuxGuardTests(unittest.TestCase):
    def assert_block(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("agent-mcp", result.stderr)
        self.assertEqual(result.stdout, "")

    def assert_allow(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_original_muse_block_cases(self):
        for command in ORIGINAL_BLOCK:
            with self.subTest(command=command):
                self.assert_block(submit(command))

    def test_original_muse_allow_cases(self):
        for command in ORIGINAL_ALLOW:
            with self.subTest(command=command):
                self.assert_allow(submit(command))

    def test_added_block_cases(self):
        for command in ADDED_BLOCK:
            with self.subTest(command=command):
                self.assert_block(submit(command))

    def test_added_allow_cases(self):
        for command in ADDED_ALLOW:
            with self.subTest(command=command):
                self.assert_allow(submit(command))

    def test_invalid_payload_fails_closed(self):
        raw_payloads = [
            "", "not json", "null", "[]", "{}", '{"tool_input": {}}',
            '{"tool_input":{"command":null}}',
            '{"tool_input":{"command":42}}',
            '{"tool_input":{"command":"   "}}',
            '{"tool_input":{"command":"echo \'unfinished"}}',
            '{"tool_input":{"command":"echo hi"},"tool_name":"Write"}',
        ]
        for raw in raw_payloads:
            with self.subTest(raw=raw):
                self.assert_block(submit_raw(raw))

    def test_repo_settings_connect_to_guard_without_capturing_mcp(self):
        settings = json.loads(SETTINGS.read_text())
        deny = settings["permissions"]["deny"]
        self.assertIn("Bash(tmux *)", deny)
        self.assertIn("Bash(/opt/homebrew/bin/tmux *)", deny)
        self.assertIn("Edit(/.claude/**)", deny)
        self.assertEqual(settings["permissions"]["disableBypassPermissionsMode"], "disable")
        self.assertFalse(any(rule.startswith("mcp__") for rule in deny))
        self.assertNotIn("allow", settings["permissions"])
        pre = settings["hooks"]["PreToolUse"]
        self.assertEqual(len(pre), 1)
        self.assertEqual(pre[0]["matcher"], "Bash")
        hook = pre[0]["hooks"][0]
        self.assertEqual(hook["type"], "command")
        self.assertEqual(hook["onFailure"], "block")
        self.assertEqual(hook["command"], "python3")
        args = [arg.replace("${CLAUDE_PROJECT_DIR}", str(ROOT)) for arg in hook["args"]]
        self.assertEqual(Path(args[0]), HOOK)
        # Invoke the configured argv shape with the test interpreter. This
        # verifies wiring locally, not Claude Code's registration or sandbox.
        self.assert_block(submit("tmux ls", [sys.executable, *args]))
        self.assert_allow(submit("grep -n tmux CLAUDE.md", [sys.executable, *args]))


if __name__ == "__main__":
    unittest.main()
