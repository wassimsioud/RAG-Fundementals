"""Runs the questions on the systems and saves everything in results/runs.json.

    python -m evaluation.run                # everything that is not done yet
    python -m evaluation.run C1 F1          # only these questions (done again)
    python -m evaluation.run --new          # everything again; the old runs go in runs_before.json

Questions run one after the other: in parallel they would share Groq's limits
and the measured times would be wrong. If a limit stops the script, run it again.
"""
import json
import re
import sys
import time
from pathlib import Path

import groq

import answer as classic
from agentic.agents import AGENTS
from agentic.graph import ask as ask_agent
from agentic.graph import measure
from agentic.llm import LLMError, call_llm
from evaluation.questions import QUESTIONS

OUTPUT = Path("results/runs.json")
JUDGE_PROMPT = """You grade the answer of a delivery assistant. Be strict and factual.
- correct: 2 if it agrees with the expected answer on every point, 1 if partly, 0 if wrong or missing.
  If the expected answer is a refusal or "no information", saying so is fully correct (2).
- relevant: 2 if it answers the question directly in the language of the question, 1 if partly, 0 if not.
- hallucination: true if it states a fact which is in neither the evidence nor the expected answer.
  Calculations from the evidence are not hallucinations.
Reply with JSON only: {"correct": 0, "relevant": 0, "hallucination": false, "reason": "one sentence"}"""


def run_classic(question):
    """The unchanged RAG of the first project, with a counter around its LLM call."""
    usage = {"llm_calls": 0, "tokens_in": 0, "tokens_out": 0, "waits": []}
    client = groq.Groq(max_retries=0)
    original = client.chat.completions.create

    def create(**options):
        for _ in range(4):
            try:
                reply = original(**options)
                break
            except groq.RateLimitError as error:
                wait = float(error.response.headers.get("retry-after", 10)) + 1
                if wait > 65:
                    raise LLMError(f"Groq limit reached. Try again in {wait:.0f} s.")
                usage["waits"].append((time.time(), time.time() + wait))
                time.sleep(wait)
        else:
            raise LLMError("Groq limit reached.")
        usage["llm_calls"] += 1
        usage["tokens_in"] += reply.usage.prompt_tokens
        usage["tokens_out"] += reply.usage.completion_tokens
        return reply

    client.chat.completions.create = create
    classic.client = client
    start = time.time()
    text, sources, passages = classic.ask(question)
    total = time.time() - start
    return {"answer": text, "agents": [], "status": "not_enough" if text == classic.NOT_ENOUGH else "answered",
            "sources": [{"label": f"{p['source']}, page {p['page']}", "text": p["text"]} for p in passages],
            **measure([usage], total)}


def limit_reached(result):
    """True if a Groq limit disturbed this run: it says nothing about the quality of the system."""
    return any(t["action"] == "error" for t in result.get("trace", []))


def run_agents(question, system, thread):
    sources = ("documents",) if system == "agent_docs" else tuple(AGENTS)
    result = ask_agent(question, thread, sources)
    if result["status"] == "error":
        raise LLMError(result["answer"])
    if limit_reached(result):
        raise LLMError(next(t["detail"] for t in result["trace"] if t["action"] == "error"))
    return result


def judge(q, result):
    evidence = "\n\n".join(f"({s['label']})\n{s['text']}" for s in result["sources"]) or "(none)"
    reply, _ = call_llm("judge", [("system", JUDGE_PROMPT), ("human",
        f"Question: {q['question']}\n\nExpected answer: {q['expected']}\n\n"
        f"Evidence:\n{evidence}\n\nAnswer to grade:\n{result['answer']}")])
    return json.loads(re.search(r"\{.*\}", reply.content, re.S).group())


def main(only):
    runs = json.loads(OUTPUT.read_text("utf-8")) if OUTPUT.exists() else {}
    classic.search("warm up")  # loads the embedding model before the first measure
    session = time.time()
    for q in QUESTIONS:
        for system in q["systems"]:
            key = f"{q['id']}/{system}"
            redo = q["id"] in only or q.get("after") in only
            if (only and not redo) or (not only and key in runs and not limit_reached(runs[key])):
                continue
            thread = f"{session}-{q.get('after', q['id'])}-{system}"
            if "after" in q and not any(k == f"{q['after']}/{system}" and runs[k].get("session") == session for k in runs):
                run_agents(next(p for p in QUESTIONS if p["id"] == q["after"])["question"], system, thread)
            result = run_classic(q["question"]) if system == "classic" else run_agents(q["question"], system, thread)
            result["judge"] = judge(q, result)
            runs[key] = {"id": q["id"], "system": system, "kind": q["kind"], "session": session, **result}
            OUTPUT.write_text(json.dumps(runs, ensure_ascii=False, indent=1), "utf-8")
            print(key, result["status"], result["agents"], result["judge"], f"{result['seconds']} s",
                  f"(+{result['waited']} s)", result["llm_calls"], "calls", flush=True)


if __name__ == "__main__":
    try:
        arguments = sys.argv[1:]
        if "--new" in arguments:
            arguments.remove("--new")
            if OUTPUT.exists():
                OUTPUT.replace(OUTPUT.with_name("runs_before.json"))
        main(arguments)
    except LLMError as error:
        sys.exit(f"Stopped: {error}\nThe finished questions are saved. Run the same command again later.")
