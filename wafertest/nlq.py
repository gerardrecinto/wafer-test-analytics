"""Question -> {intent, params} by rules. Text never reaches SQL."""
import json
import re
from pathlib import Path

from . import queries

RULES = json.loads((Path(__file__).parent.parent / "docs" / "rules.json").read_text())
MAX_LEN = 300
HELP = ("Try: yield by lot, pareto for lot 3 wafer 4, iddq drift on tester T1, "
        "worst 3 wafers for SYN-A.")


def parse(question, info):
    """Return (intent, params). Raise ValueError when unsure, never guess a filter."""
    if len(question) > MAX_LEN:
        raise ValueError("question is too long")
    text = question.lower()
    if re.search(RULES["unsupported"], text, re.ASCII):
        raise ValueError("time ranges, comparisons and exclusions are not supported")
    found = {}
    for key, pattern in RULES["entities"].items():
        values = sorted(set(re.findall(pattern, text, re.ASCII)))
        if len(values) > 1:
            raise ValueError(f"one {key} at a time")
        if values:
            v = values[0]
            if key == "lot":
                found[key] = f"L{int(v):02d}"
            elif key == "product":
                found[key] = f"SYN-{v.upper()}"
            elif key == "tester":
                found[key] = f"T{int(v)}"
            else:
                found[key] = int(v)
    names = [n for n, pattern in RULES["params"] if re.search(pattern, text, re.ASCII)]
    if len(names) > 1:
        raise ValueError("one parameter at a time")
    if names:
        found["param"] = names[0]
    intent = next((i for i, pattern in RULES["intents"] if re.search(pattern, text, re.ASCII)),
                  "drift" if names else None)
    if intent is None:
        raise ValueError("no rule matched. " + HELP)
    return intent, queries.validate(intent, found, info)
