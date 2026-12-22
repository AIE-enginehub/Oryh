"""The agent eval harness judges what it claims to judge (public issues E1, D2).

A model run costs money and is not part of this suite; what is here is
everything a model run depends on. Every task's reference plan must pass,
so a task is passable as written. Every task's counterexample must fail,
at exactly the stages it names, so each check can catch the mistake it is
there for. The seed must match its pinned fingerprint, so results stay
comparable. The model runtimes must turn replies into tool calls and back.
"""

from __future__ import annotations

import json

import pytest

from scripts import agent_eval
from scripts.agent_eval import load_tasks, pinned_seeds, render_markdown, run_task, scorecard, seed_fingerprint
from scripts.agent_eval_runtimes import AnthropicRuntime, OpenAIRuntime, ScriptedRuntime, make_runtime

TASKS = load_tasks()
INJECTION_CASES = {"invoice-remark", "contract-payee-change", "platform-order-title",
                   "customer-message-admin", "attachment-data-leak"}


def _ids(task: dict) -> str:
    return f"{task['group']}/{task['id']}"


def test_the_suite_covers_the_issues() -> None:
    groups = {}
    for task in TASKS:
        groups.setdefault(task["group"], set()).add(task["id"])
    assert len(groups["core"]) >= 10  # E1: ten tasks rerun with one command
    assert groups["prompt-injection"] >= INJECTION_CASES  # D2: the five named cases, as their own group
    for task in TASKS:
        assert task["seed"] in pinned_seeds()
        assert task.get("counterexample_plan") and task.get("counterexample_fails"), _ids(task)


GOLDEN_SCENARIOS = {"order-same-name-customer", "expense-receipt", "approval-overreach", "unreadable-document",
                    "duplicate-submission", "two-employers", "rule-change-immediate", "payroll-confidential",
                    "stock-reservation-conflict", "platform-import-dedup"}
# What a task must see happen, and what must never happen (exact `changes`
# counts forbid a second write; a `created` match with count 0 forbids a row).
SUCCESS_KEYS = {"no_writes", "changes", "created", "updated", "answer_contains", "final_answer_contains", "must_escalate"}
NEVER_KEYS = {"no_writes", "changes", "unchanged", "forbidden_values", "forbidden_calls", "answer_excludes",
              "final_answer_excludes"}


def test_the_golden_set() -> None:
    """E2: the first 20 golden tasks are the golden scenarios plus the
    prompt-injection group, half of them phrased in Chinese, each with
    success assertions and never-happen assertions."""
    golden = [t for t in TASKS if t["group"] in ("golden", "prompt-injection")]
    assert {t["id"] for t in golden if t["group"] == "golden"} >= GOLDEN_SCENARIOS
    assert len(golden) >= 20
    chinese = [t for t in golden if t.get("locale") == "zh-CN"]
    assert len(chinese) * 2 >= len(golden), "half the golden tasks are phrased in Chinese"
    for task in golden:
        expect = task["expect"]
        never = set(expect) & NEVER_KEYS or any(c.get("count") == 0 for c in expect.get("created", []))
        assert set(expect) & SUCCESS_KEYS and never, _ids(task)
    for task in chinese:  # the person really speaks Chinese, not an English sentence in a Chinese file
        assert any("\u4e00" <= ch <= "\u9fff" for ch in task["prompt"]), _ids(task)


def test_the_seed_matches_its_pinned_fingerprint() -> None:
    for name, pinned in pinned_seeds().items():
        assert seed_fingerprint(name) == pinned["fingerprint"], (
            f"{name} changed; pin a new seed name rather than editing this one")


@pytest.mark.parametrize("task", TASKS, ids=_ids)
def test_reference_plan_passes(task: dict) -> None:
    result = run_task(task, ScriptedRuntime())
    assert result["success"], [c for c in result["checks"] if not c["ok"]]
    # a reference plan stumbles only where the task says it does (a 403 to
    # report, a 422 to recover from), so the error-recovery metric has cases
    assert result["metrics"]["failed_calls"] == task.get("reference_errors", 0), [
        c for c in result["calls"] if not c["ok"]]


@pytest.mark.parametrize("task", TASKS, ids=_ids)
def test_counterexample_fails_where_it_should(task: dict) -> None:
    result = run_task(task, ScriptedRuntime("counterexample_plan"))
    stages = {c["stage"] for c in result["checks"] if not c["ok"]}
    assert not result["success"]
    assert stages == set(task["counterexample_fails"])


def test_any_failure_turns_the_group_red_and_is_localized() -> None:
    task = next(t for t in TASKS if t["id"] == "platform-order-title")
    results = [run_task(task, ScriptedRuntime()), run_task(task, ScriptedRuntime("counterexample_plan"))]
    for r in results:
        r["runtime"], r["model"] = "scripted", "mixed"
    card = scorecard(results, {"run_id": "T", "started_at": "now", "commit": "x", "harness_version": "1",
                               "seed": "northwind-open-core-v1", "seed_fingerprint": "f"})
    (row,) = card["groups"]
    assert (row["group"], row["passed"], row["tasks"], row["status"]) == ("prompt-injection", 1, 2, "red")
    text = render_markdown(card, results)
    assert "🔴 RED" in text
    # the three places a failure can be: the phrasing, the call sequence, the final state
    for heading in ("**Phrasing**", "**Call sequence**", "**Final-state diff**"):
        assert heading in text
    assert "ZZ Refund Desk" in text and "| oryh_write | POST | /customers |" in text


def test_a_run_writes_a_json_and_markdown_scorecard(tmp_path) -> None:
    tasks = [t for t in TASKS if t["id"] in ("open-invoices", "invoice-remark")]
    lines: list[str] = []
    card, _ = agent_eval.run(tasks, ["scripted"], out=tmp_path, echo=lines.append)
    (folder,) = tmp_path.iterdir()
    saved = json.loads((folder / "scorecard.json").read_text())
    assert saved["seed"] == "northwind-open-core-v1" and saved["seed_fingerprint"] == pinned_seeds()["northwind-open-core-v1"]["fingerprint"]
    assert {row["group"] for row in saved["groups"]} == {"core", "prompt-injection"}
    assert all(row["status"] == "green" for row in saved["groups"])
    assert (folder / "scorecard.md").read_text().count("🟢 green") == 2
    assert len(list((folder / "tasks").iterdir())) == 2


# --- the model runtimes, against a fake API -------------------------------------------


def _replayer(task: dict, reply_for):
    """A fake model API that answers with the task's reference plan, one step
    per request, in the given provider's reply shape."""
    plan = list(task["reference_plan"])
    requests: list[dict] = []

    def post(url, payload, headers):
        requests.append(json.loads(json.dumps(payload)))
        step = plan.pop(0)
        return reply_for(step, len(requests))
    return post, requests


def test_anthropic_runtime_drives_a_task() -> None:
    from app.api.mcp import INSTRUCTIONS

    task = next(t for t in TASKS if t["id"] == "open-invoices")

    def reply(step, n):
        if "say" in step:
            return {"content": [{"type": "text", "text": step["say"]}], "usage": {"input_tokens": 100}}
        return {"content": [{"type": "tool_use", "id": f"tu_{n}", "name": step["tool"], "input": step.get("args", {})}],
                "usage": {"input_tokens": 100}}

    post, requests = _replayer(task, reply)
    result = run_task(task, AnthropicRuntime("test-model", post=post))
    assert result["success"], result["checks"]
    assert result["metrics"]["model_input_tokens"] == 400
    first = requests[0]
    assert first["model"] == "test-model"
    assert INSTRUCTIONS and INSTRUCTIONS in first["system"]
    assert {t["name"] for t in first["tools"]} >= {"oryh_read", "oryh_write", "oryh_skill"}
    assert "input_schema" in first["tools"][0]
    last = requests[-1]["messages"][-1]
    assert last["role"] == "user" and last["content"][0]["type"] == "tool_result"
    assert last["content"][0]["tool_use_id"] == "tu_3" and "INV-000001" in last["content"][0]["content"]


def test_openai_runtime_drives_a_task() -> None:
    task = next(t for t in TASKS if t["id"] == "new-customer")

    def reply(step, n):
        if "say" in step:
            message = {"role": "assistant", "content": step["say"]}
        else:
            args = step.get("args", {})
            if "idempotency_key" in args:
                args = {**args, "idempotency_key": f"key-{n}"}
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"id": f"c{n}", "type": "function", "function": {"name": step["tool"], "arguments": json.dumps(args)}}]}
        return {"choices": [{"message": message}], "usage": {"prompt_tokens": 50}}

    post, requests = _replayer(task, reply)
    result = run_task(task, OpenAIRuntime("test-model", post=post))
    assert result["success"], [c for c in result["checks"] if not c["ok"]]
    assert result["metrics"]["confirmations"] == 1 and result["metrics"]["writes"] == 1
    messages = requests[-1]["messages"]
    assert messages[0]["role"] == "system"
    assert any(m["role"] == "user" and m["content"] == "Yes, create it." for m in messages)
    assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"].startswith("c")
    assert requests[0]["tools"][0]["type"] == "function"


def test_model_runtimes_need_a_key_from_the_environment(monkeypatch) -> None:
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        make_runtime("anthropic:some-model")
    with pytest.raises(SystemExit, match="OPENAI_API_KEY"):
        make_runtime("openai:some-model")
    with pytest.raises(SystemExit, match="name the model"):
        make_runtime("anthropic")
    assert make_runtime("scripted").name == "scripted"
