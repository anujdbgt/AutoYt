"""Call Claude through the Claude Code CLI (`claude -p`), billed to your subscription."""
import json
import os
import shutil
import subprocess

API_VARS = {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
            "CLAUDE_CODE_USE_VERTEX", "ANTHROPIC_BASE_URL"}


def _claude_bin() -> str:
    exe = shutil.which("claude")
    if not exe:
        home = os.path.expanduser("~")
        for p in (os.path.join(home, ".local", "bin", "claude.exe"),
                  os.path.join(home, "AppData", "Roaming", "npm", "claude.cmd")):
            if os.path.exists(p):
                return p
        raise RuntimeError("Claude Code CLI not found. Install it and run `claude` then /login.")
    return exe


def ask(prompt: str, tools: str | None = None, timeout: int = 900) -> str:
    # Never bill API credits: strip every variable that would make the CLI use an API key
    # instead of your claude.ai subscription login.
    env = {k: v for k, v in os.environ.items() if k not in API_VARS}
    cmd = [_claude_bin(), "-p", "--output-format", "json"]
    if tools:
        cmd += ["--allowedTools", tools]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"claude -p failed ({r.returncode}): {r.stderr[-1500:] or r.stdout[-1500:]}")
    data = json.loads(r.stdout)
    if data.get("is_error"):
        raise RuntimeError(f"claude -p returned an error: {data.get('result')}")
    return data["result"].strip()


def ask_json(prompt: str, tools: str | None = None, retries: int = 1, timeout: int = 900) -> dict:
    """Ask Claude and parse the JSON object in its reply."""
    last = None
    for _ in range(retries + 1):
        text = ask(prompt, tools, timeout)
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError as e:
                last = e
        else:
            last = ValueError("no JSON object in reply")
    raise RuntimeError(f"Claude did not return valid JSON: {last}\n---\n{text[:1500]}")
