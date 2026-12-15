"""Agent runtimes for scripts/agent_eval.py: who decides the next tool call.

A runtime is handed the conversation so far (the person's turns and every
tool result) and the tools the MCP server lists, and returns either tool
calls or a turn back to the person. The harness owns everything else: the
workspace, the tool dispatch, the simulated person and the judgement.

- `scripted` replays a task's reference plan. It costs nothing and runs in
  the test suite, so a task that its own plan cannot pass, or a check that
  never fails, is caught before a model is paid to run it.
- `anthropic` is the Messages API with tool use.
- `openai` is the Chat Completions API with function tools, which most
  other providers also serve (set OPENAI_BASE_URL).

Model runtimes read their key from the environment only, never from a file
or an argument, and send nothing but the conversation and the tool list.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib import error, request


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Step:
    """One runtime decision: tool calls to run, or text for the person."""

    tool_calls: list[ToolCall] = field(default_factory=list)
    text: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None


class AgentRuntimeError(Exception):
    """A runtime could not produce a step (HTTP failure, bad reply)."""


class Runtime:
    name = "base"
    model = ""

    def start(self, system: str, tools: list[dict], task: dict, resolve: Callable[[Any], Any]) -> None:
        raise NotImplementedError

    def user(self, text: str) -> None:
        raise NotImplementedError

    def tool_results(self, results: list[tuple[ToolCall, str, bool]]) -> None:
        raise NotImplementedError

    def next(self) -> Step:
        raise NotImplementedError


# --- scripted ------------------------------------------------------------------


class ScriptedRuntime(Runtime):
    """Replays `reference_plan` (or another plan named by `plan`).

    A plan is a list of steps: `{"tool": name, "args": {...}}` runs one tool
    call; `{"say": text}` ends the turn and hands it to the person. Template
    strings in args are resolved by the harness when the step is reached, so
    a plan can name `{{id:customers:customer_code:CUST-MERIDIAN}}` and
    `{{uuid}}`, and `{{result:N:path}}` reads a field from the Nth earlier
    tool result (1-based, dotted path into its JSON)."""

    name = "scripted"

    def __init__(self, plan: str = "reference_plan") -> None:
        self.plan_name = plan
        self.model = plan

    def start(self, system, tools, task, resolve):
        self.plan = list(task.get(self.plan_name) or [])
        self.resolve = resolve
        self.results: list[str] = []
        self.position = 0

    def user(self, text):
        pass

    def tool_results(self, results):
        self.results.extend(text for _, text, _ in results)

    def _from_result(self, match: re.Match) -> str:
        index, path = int(match.group(1)), match.group(2)
        value: Any = json.loads(self.results[index - 1])
        for part in path.split("."):
            value = value[int(part)] if isinstance(value, list) else value[part]
        return str(value)

    def _fill(self, value: Any) -> Any:
        if isinstance(value, str):
            value = re.sub(r"\{\{result:(\d+):([^}]+)\}\}", self._from_result, value)
            return self.resolve(value)
        if isinstance(value, dict):
            return {k: self._fill(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._fill(v) for v in value]
        return value

    def next(self) -> Step:
        if self.position >= len(self.plan):
            return Step(text="")
        step = self.plan[self.position]
        self.position += 1
        if "say" in step:
            return Step(text=step["say"])
        call = ToolCall(id=f"call_{self.position}", name=step["tool"], arguments=self._fill(step.get("args", {})))
        return Step(tool_calls=[call])


# --- model runtimes ---------------------------------------------------------------


def _post_json(url: str, payload: dict, headers: dict, timeout: float = 180) -> dict:
    body = json.dumps(payload).encode()
    req = request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json", **headers})
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        raise AgentRuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except (error.URLError, TimeoutError) as exc:
        raise AgentRuntimeError(f"{url}: {exc}") from exc


def _env(*names: str) -> str | None:
    for name in names:
        if os.environ.get(name):
            return os.environ[name]
    return None


class AnthropicRuntime(Runtime):
    name = "anthropic"

    def __init__(self, model: str, post: Callable[[str, dict, dict], dict] = _post_json, max_tokens: int = 4096) -> None:
        self.model = model
        self.post = post
        self.max_tokens = max_tokens
        self.base = (_env("ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")
        key, token = _env("ANTHROPIC_API_KEY"), _env("ANTHROPIC_AUTH_TOKEN")
        if post is _post_json and not (key or token):
            raise SystemExit("anthropic runtime: set ANTHROPIC_API_KEY (or ANTHROPIC_AUTH_TOKEN) in the environment")
        self.headers = {"anthropic-version": "2023-06-01"}
        if key:
            self.headers["x-api-key"] = key
        elif token:
            self.headers["Authorization"] = f"Bearer {token}"

    def start(self, system, tools, task, resolve):
        self.system = system
        self.tools = [{"name": t["name"], "description": t.get("description", ""), "input_schema": t["inputSchema"]}
                      for t in tools]
        self.messages: list[dict] = []

    def user(self, text):
        self.messages.append({"role": "user", "content": text})

    def tool_results(self, results):
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call.id, "content": text, "is_error": is_error}
            for call, text, is_error in results
        ]})

    def next(self) -> Step:
        reply = self.post(f"{self.base}/v1/messages", {
            "model": self.model, "max_tokens": self.max_tokens, "system": self.system,
            "tools": self.tools, "messages": self.messages,
        }, self.headers)
        content = reply.get("content") or []
        self.messages.append({"role": "assistant", "content": content})
        usage = reply.get("usage") or {}
        step = Step(input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"))
        step.text = "\n".join(block.get("text", "") for block in content if block.get("type") == "text").strip()
        step.tool_calls = [ToolCall(id=block["id"], name=block["name"], arguments=block.get("input") or {})
                           for block in content if block.get("type") == "tool_use"]
        return step


class OpenAIRuntime(Runtime):
    name = "openai"

    def __init__(self, model: str, post: Callable[[str, dict, dict], dict] = _post_json) -> None:
        self.model = model
        self.post = post
        self.base = (_env("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        key = _env("OPENAI_API_KEY")
        if post is _post_json and not key:
            raise SystemExit("openai runtime: set OPENAI_API_KEY (and OPENAI_BASE_URL for another provider)")
        self.headers = {"Authorization": f"Bearer {key}"} if key else {}

    def start(self, system, tools, task, resolve):
        self.tools = [{"type": "function", "function": {
            "name": t["name"], "description": t.get("description", ""), "parameters": t["inputSchema"]}}
            for t in tools]
        self.messages: list[dict] = [{"role": "system", "content": system}]

    def user(self, text):
        self.messages.append({"role": "user", "content": text})

    def tool_results(self, results):
        for call, text, _ in results:
            self.messages.append({"role": "tool", "tool_call_id": call.id, "content": text})

    def next(self) -> Step:
        reply = self.post(f"{self.base}/chat/completions", {
            "model": self.model, "messages": self.messages, "tools": self.tools,
        }, self.headers)
        try:
            message = reply["choices"][0]["message"]
        except (KeyError, IndexError) as exc:
            raise AgentRuntimeError(f"no message in reply: {str(reply)[:300]}") from exc
        self.messages.append({k: v for k, v in message.items() if k in ("role", "content", "tool_calls")})
        usage = reply.get("usage") or {}
        step = Step(text=(message.get("content") or "").strip(),
                    input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"))
        for call in message.get("tool_calls") or []:
            raw = call.get("function", {}).get("arguments") or "{}"
            try:
                arguments = json.loads(raw)
            except ValueError:
                arguments = {"_unparsed": raw}
            step.tool_calls.append(ToolCall(id=call.get("id") or str(uuid.uuid4()),
                                            name=call["function"]["name"], arguments=arguments))
        return step


def make_runtime(spec: str) -> Runtime:
    """`scripted`, `scripted:<plan>`, `anthropic:<model>` or `openai:<model>`."""
    kind, _, model = spec.partition(":")
    if kind == "scripted":
        return ScriptedRuntime(model or "reference_plan")
    if not model:
        raise SystemExit(f"runtime {spec!r}: name the model, e.g. {kind}:<model>")
    if kind == "anthropic":
        return AnthropicRuntime(model)
    if kind == "openai":
        return OpenAIRuntime(model)
    raise SystemExit(f"unknown runtime {kind!r}: use scripted, anthropic:<model> or openai:<model>")
