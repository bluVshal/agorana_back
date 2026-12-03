"""Asks an AI model to fill in a small form. The only file that knows which AI is used."""

import json
import os
import urllib.request


class AiError(Exception):
    """The AI could not be reached, or its answer could not be used."""


def provider() -> str:
    """'off' unless AI_PROVIDER says otherwise, so the app works without any AI."""
    return os.environ.get("AI_PROVIDER", "off")


def available() -> bool:
    return provider() in PROVIDERS


def fill_form(instructions: str, question: str, form: dict) -> dict:
    ask = PROVIDERS.get(provider())
    if not ask:
        raise AiError("No AI is set up.")
    try:
        answer = json.loads(ask(instructions, question, form))
    except (OSError, ValueError, KeyError) as error:
        raise AiError(type(error).__name__) from error
    if not isinstance(answer, dict):
        raise AiError("The answer is not a form.")
    return answer


def _ollama(instructions: str, question: str, form: dict) -> str:
    """A model on this computer. Free, but only for testing: Vercel can't run it."""
    body = {
        "model": os.environ.get("AI_MODEL", "qwen3:4b"),
        "stream": False,
        "think": False,
        "keep_alive": "15m",
        "format": form,
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 160},
        "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": question}],
    }
    url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat"
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["message"]["content"]


# The paid service for the online app will be added here.
PROVIDERS = {"ollama": _ollama}
