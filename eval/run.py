"""Asks the real AI the questions in questions.json and counts the right choices."""
import json, os, sys, time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
os.environ.setdefault("AI_PROVIDER", "ollama")
from app import ai, assistant  # noqa: E402
from app.policies_data import POLICIES  # noqa: E402

NOW, right, total, times, harmful = date(2026, 12, 3), 0, 0, [], 0
for lang, cases in json.loads(Path(__file__).with_name(sys.argv[1] if len(sys.argv) > 1 else "questions.json").read_text(encoding="utf-8")).items():
    pages = [{"slug": s, "title": t[lang][0], "sections": [{"heading": h, "text": x} for h, x in t[lang][1]]} for s, t in POLICIES]
    rules = assistant.flat_rules(pages)
    for question, want, *rest in cases:
        began = time.time()
        try:
            got = assistant.choose(question, rules, NOW)
        except ai.AiError as error:
            got = {"action": f"error {error}", "rules": [], "kind": "", "start": None, "end": None}
        times.append(time.time() - began)
        heads = [rules[n - 1]["heading"] for n in got["rules"]]
        if want == "rule":
            ok = got["action"] == "search_rules" and rest[0] in heads
        elif want == "unknown":
            ok = got["action"] == "none" or (got["action"] == "search_rules" and not heads)
        elif want in ("who_is_away", "prepare_leave"):
            kind, start, end = rest
            ok = (got["action"], str(got["start"]), str(got["end"])) == (want, str(start), str(end)) and kind in (None, got["kind"])
        else:
            ok = got["action"] == want
        right += ok; total += 1
        harmful += want == "none" and got["action"] not in ("none",)
        print("OK " if ok else "BAD", f"{times[-1]:5.1f}s", question, "->", got["action"], heads if got["action"] == "search_rules" else "", got["kind"] if got["action"] == "prepare_leave" else "", got["start"] or "", got["end"] or "", flush=True)
print(f"{right}/{total} right, average {sum(times)/total:.1f}s, slowest {max(times):.1f}s, wrong on 'none' questions: {harmful}")
