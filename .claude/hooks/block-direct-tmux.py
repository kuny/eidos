#!/usr/bin/env python3
"""Project guard against direct tmux calls in Claude Code's Bash tool.

Derived from Muse's 2026-12-26 proposal. This is a lexical guard for
ordinary Bash calls, NOT a shell interpreter, sandbox, or capability
boundary. It never executes the supplied command.
"""
import json
import re
import shlex
import sys

MAX_COMMAND = 1_000_000
MAX_DEPTH = 16
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{"}
# Common wrapper options that consume a separate argument.
WRAPPERS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-R", "--user", "--group", "--host", "--prompt", "--chroot", "--chdir"},
    "env": {"-u", "-C", "--unset", "--chdir"},
    "command": set(),
    "exec": {"-a"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "gtimeout": {"-s", "-k", "--signal", "--kill-after"},
    "nice": {"-n", "--adjustment"},
    "nohup": set(),
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},
    "time": {"-f", "-o", "--format", "--output"},
    "xargs": {"-I", "-L", "-n", "-P", "-s", "-a", "-d", "-E", "--replace", "--max-lines", "--max-args", "--max-procs", "--max-chars", "--arg-file", "--delimiter", "--eof"},
    "builtin": set(),
}
QUOTED_HEREDOC = re.compile(r"""<<(-)?[ \t]*(?:'([A-Za-z_][A-Za-z0-9_]*)'|"([A-Za-z_][A-Za-z0-9_]*)")""")


class UncertainInput(ValueError):
    pass


def basename(word):
    return word.rstrip("/").rsplit("/", 1)[-1]


def split_commands(text, start=0, end=None, depth=0):
    """Separate ordinary commands; respect quotes and inspect substitutions.

    Quoted, simple here-doc bodies are literal data. Other shell grammars,
    dynamic expansion, aliases and arbitrary programs are not resolved.
    """
    if depth > MAX_DEPTH:
        raise UncertainInput("shell nesting limit")
    segments = []
    pending = []
    heredocs = []
    quote = None
    group_depth = 0
    i = start

    def flush():
        if pending:
            segment = "".join(pending).strip()
            if segment:
                segments.append(segment)
            pending.clear()

    while i < len(text):
        c = text[i]
        if quote == "'":
            pending.append(c)
            if c == "'":
                quote = None
            i += 1
            continue

        if c == "\\":
            if i + 1 >= len(text):
                raise UncertainInput("unfinished escape")
            if text[i + 1] != "\n":
                pending.append(text[i:i + 2])
            i += 2
            continue

        if text.startswith("$(", i) or c == "`":
            # In a backtick substitution, the unescaped backtick terminates it.
            if c == "`" and end == "`" and quote is None:
                flush()
                return segments, i + 1
            marker = ")" if c == "$" else "`"
            nested, i = split_commands(text, i + (2 if c == "$" else 1),
                                       marker, depth + 1)
            segments.extend(nested)
            # Do not treat the substitution result as a known literal command.
            pending.append("__dynamic_substitution__")
            continue

        if quote == '"':
            pending.append(c)
            if c == '"':
                quote = None
            i += 1
            continue

        if c in ("'", '"'):
            quote = c
            pending.append(c)
            i += 1
            continue

        # Unquoted comments at the beginning of a word.
        if c == "#" and (not pending or pending[-1][-1].isspace()):
            newline = text.find("\n", i)
            i = len(text) if newline == -1 else newline
            continue

        if text.startswith("<<<", i):
            pending.append("<<<")
            i += 3
            continue

        if text.startswith("<<", i):
            match = QUOTED_HEREDOC.match(text, i)
            if match:
                heredocs.append((match.group(1) == "-", match.group(2) or match.group(3)))
                pending.append(match.group(0))
                i = match.end()
                continue

        if c == "(":
            group_depth += 1
        elif c == ")":
            if end == ")" and group_depth == 0:
                flush()
                return segments, i + 1
            group_depth = max(0, group_depth - 1)

        if c in ";|&\n()":
            flush()
            i += 1
            if c == "\n" and heredocs:
                for strip_tabs, delimiter in heredocs:
                    while i <= len(text):
                        newline = text.find("\n", i)
                        stop = len(text) if newline == -1 else newline
                        line = text[i:stop]
                        i = stop + 1
                        if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                            break
                    else:
                        raise UncertainInput("unfinished quoted here-document")
                heredocs.clear()
            continue

        pending.append(c)
        i += 1

    if quote or end or heredocs:
        raise UncertainInput("unfinished shell quote, substitution or here-document")
    flush()
    return segments, i


def blocked_segment(segment, depth):
    try:
        words = shlex.split(segment, posix=True)
    except ValueError as exc:
        raise UncertainInput("invalid shell token") from exc

    i = 0
    while i < len(words):
        word = words[i]
        cmd = basename(word)
        if ASSIGNMENT.match(word) or word in KEYWORDS:
            i += 1
            continue
        if cmd not in WRAPPERS:
            break
        i += 1
        # command -v/-V reports name resolution rather than running it.
        if cmd == "command" and i < len(words) and words[i] in ("-v", "-V"):
            return False
        while i < len(words):
            option = words[i]
            if option == "--":
                i += 1
                break
            if option in WRAPPERS[cmd]:
                i += 2
            elif option.startswith("-") or ASSIGNMENT.match(option):
                i += 1
            else:
                break
        if cmd in {"timeout", "gtimeout"} and i < len(words):
            i += 1  # duration is not the command
    if i >= len(words):
        return False
    cmd = basename(words[i])
    if cmd == "tmux":
        return True
    if cmd in SHELLS:
        for j in range(i + 1, len(words) - 1):
            if re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", words[j]):
                return is_blocked(words[j + 1], depth + 1)
    if cmd == "find":
        for j in range(i + 1, len(words) - 1):
            if words[j] in ("-exec", "-execdir", "-ok", "-okdir"):
                if basename(words[j + 1]) == "tmux":
                    return True
    return False


def is_blocked(command, depth=0):
    if depth > MAX_DEPTH or len(command) > MAX_COMMAND:
        raise UncertainInput("command exceeds guard limits")
    segments, _ = split_commands(command, depth=depth)
    return any(blocked_segment(segment, depth) for segment in segments)


def deny(message):
    print(f"Blocked: {message} Use the registered agent-mcp tool for agent communication; "
          "do not bypass this guard.", file=sys.stderr)
    return 2


def main():
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise UncertainInput("invalid hook payload")
        if payload.get("tool_name", "Bash") != "Bash":
            raise UncertainInput("unexpected tool")
        if payload.get("hook_event_name", "PreToolUse") != "PreToolUse":
            raise UncertainInput("unexpected hook event")
        tool_input = payload.get("tool_input")
        if not isinstance(tool_input, dict):
            raise UncertainInput("missing tool_input")
        command = tool_input.get("command")
        if not isinstance(command, str) or not command.strip():
            raise UncertainInput("missing or invalid Bash command")
        if is_blocked(command):
            return deny("direct tmux is disabled in Eidos.")
    except (ValueError, RecursionError):
        return deny("the tmux guard could not validate this Bash request.")
    except Exception:
        # Unexpected implementation failure is not a successful policy check.
        return deny("the tmux guard failed; ask the human operator.")
    return 0  # Normal Claude Code permission flow still applies.


if __name__ == "__main__":
    sys.exit(main())
