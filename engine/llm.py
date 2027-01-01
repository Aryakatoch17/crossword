"""One function, `ask`, that returns schema-shaped JSON from a Claude model.

Two interchangeable backends:
  sdk  the Anthropic Python SDK (needs API credentials)
  cli  a locally signed-in `claude` CLI, with tools, settings and project files all
       switched off and an empty working directory, so a prompt is the model's only input
"""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time

_lock = threading.Lock()
USAGE = {}  # model -> {"calls": n, "usd": list-price cost, "seconds": ...}, CLI backend only


class LLMError(RuntimeError):
    pass


def pick_backend():
    forced = os.environ.get("CROSSWORD_LLM")
    if forced:
        return forced
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "sdk"
    return "cli" if shutil.which("claude") else "sdk"


def _count(model, usd=0.0, seconds=0.0):
    with _lock:
        u = USAGE.setdefault(model, {"calls": 0, "usd": 0.0, "seconds": 0.0})
        u["calls"] += 1
        u["usd"] = round(u["usd"] + usd, 4)
        u["seconds"] = round(u["seconds"] + seconds, 1)


def _cli(model, system, user, schema, effort):
    with tempfile.TemporaryDirectory(prefix="xw-") as empty:
        sysfile = os.path.join(empty, "system.txt")
        with open(sysfile, "w", encoding="utf-8") as f:
            f.write(system)
        cmd = ["claude", "-p", "--model", model, "--effort", effort, "--tools", "",
               "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
               "--no-session-persistence", "--system-prompt-file", sysfile,
               "--output-format", "json", "--json-schema", json.dumps(schema)]
        r = subprocess.run(cmd, input=user, capture_output=True, text=True, cwd=empty, timeout=900)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        raise LLMError(f"claude CLI gave no JSON: {(r.stderr or r.stdout)[:400]}")
    if out.get("is_error") or out.get("structured_output") is None:
        raise LLMError(f"claude CLI failed: {str(out.get('result'))[:400]}")
    _count(model, out.get("total_cost_usd", 0.0), out.get("duration_ms", 0) / 1000)
    return out["structured_output"]


_client = None


def _sdk(model, system, user, schema, effort):
    global _client
    import anthropic
    with _lock:
        _client = _client or anthropic.Anthropic()
    kw = {}
    if not model.startswith("claude-haiku"):  # Haiku has no server-side refusal fallback
        kw = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    with _client.beta.messages.stream(
        model=model, max_tokens=32000,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        **kw,
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        raise LLMError(f"{model} stopped with {msg.stop_reason}")
    _count(model)
    return json.loads("".join(b.text for b in msg.content if b.type == "text"))


def ask(model, system, user, schema, effort="medium", tries=4):
    backend = {"cli": _cli, "sdk": _sdk}[pick_backend()]
    for i in range(tries):
        try:
            return backend(model, system, user, schema, effort)
        except (LLMError, ValueError, subprocess.TimeoutExpired) as e:
            if i == tries - 1:
                raise
            print(f"    retrying {model}: {str(e)[:160]}", flush=True)
            time.sleep(5 * 2 ** i)


def obj(**props):
    """Strict JSON-schema object with every property required."""
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def arr(items):
    return {"type": "array", "items": items}


STR = {"type": "string"}
INT = {"type": "integer"}
