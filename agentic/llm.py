"""One function for every LLM call: it handles retries and measures the cost."""
import os
import time

import groq
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq

load_dotenv()

# Groq counts its limits per model, so the work is shared between models.
# The orchestrator writes the answers: it has the same model as the classic RAG.
MODELS = {
    "orchestrator": os.getenv("ORCHESTRATOR_MODEL", "openai/gpt-oss-120b"),
    "documents": os.getenv("DOCUMENTS_MODEL", "openai/gpt-oss-20b"),
    "sql": os.getenv("SQL_MODEL", "qwen/qwen3.8-27b"),
    "web": os.getenv("WEB_MODEL", "qwen/qwen3.8-27b"),
    "reflection": os.getenv("REFLECTION_MODEL", "openai/gpt-oss-20b"),
    "judge": os.getenv("JUDGE_MODEL", "qwen/qwen3.8-27b"),  # only for the evaluation
}
GUARD_MODEL = "meta-llama/llama-prompt-guard-2-86m"
MAX_ATTEMPTS = 4
MAX_WAIT = 65  # seconds: a longer wait means that the daily limit is reached


class LLMError(Exception):
    pass


def call_llm(role, messages, tools=None, schema=None):
    """Returns (message, usage). usage goes in the trace."""
    options = {}
    if tools:
        options["tools"] = tools
    if schema:
        options["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "result", "strict": True, "schema": schema}}
    llm = ChatGroq(model=MODELS[role], temperature=0, max_retries=0, timeout=60,
                   reasoning_effort="medium" if role == "reflection" else "low", max_tokens=2000)
    usage = {"model": MODELS[role], "llm_calls": 0, "tokens_in": 0, "tokens_out": 0, "waits": []}

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            usage["llm_calls"] += 1
            message = llm.invoke(messages, **options)
        except groq.RateLimitError as error:
            usage["llm_calls"] -= 1  # refused by Groq: not a real call
            wait = float(error.response.headers.get("retry-after", 10)) + 1
            if wait > MAX_WAIT or attempt == MAX_ATTEMPTS:
                raise LLMError(f"Groq limit reached for {MODELS[role]}. Try again in {wait:.0f} s.")
            usage["waits"].append((time.time(), time.time() + wait))
            time.sleep(wait)
        except groq.BadRequestError as error:
            # The model sometimes writes an invalid tool call or invalid JSON: try again
            if attempt == MAX_ATTEMPTS:
                raise LLMError(f"Invalid reply from the model: {error}")
            messages = messages + [HumanMessage("Your last reply had an invalid format. Try again.")]
        except groq.APIError as error:
            if attempt == MAX_ATTEMPTS or isinstance(error, groq.AuthenticationError):
                raise LLMError(f"Groq error: {error}")
            usage["waits"].append((time.time(), time.time() + 2))
            time.sleep(2)
        else:
            counts = message.usage_metadata or {}
            usage["tokens_in"] += counts.get("input_tokens", 0)
            usage["tokens_out"] += counts.get("output_tokens", 0)
            return message, usage


def injection_score(text):
    """Probability (0 to 1) that the text tries to hijack the assistant."""
    client = groq.Groq(max_retries=1, timeout=10)
    reply = client.chat.completions.create(
        model=GUARD_MODEL, messages=[{"role": "user", "content": text}])
    return float(reply.choices[0].message.content)
