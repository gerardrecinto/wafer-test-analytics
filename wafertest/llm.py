"""Optional adapter for an OpenAI-style chat endpoint. Off unless configured.

The model only picks an intent and parameters. Its reply goes through the same
allowlist as everything else. It never writes SQL and never sees die data.
"""
import json
import os
import urllib.request

from . import queries


def configured():
    return bool(os.environ.get("WAFER_LLM_URL") and os.environ.get("WAFER_LLM_MODEL"))


def parse(question, info, opener=urllib.request.urlopen):
    system = (
        "Map the question to JSON {\"intent\": ..., \"params\": {...}} and nothing else. "
        f"Intents and their params: {json.dumps(queries.INTENTS)}. "
        f"Lots: {[r['lot_id'] for r in info['lots']]}. Products: {info['products']}. "
        f"Testers: {info['testers']}. Wafers: 1-{info['wafers']}. "
        f"param is one of {list(info['params'])}. limit is 1-20. "
        "If the question cannot be answered exactly, reply {\"intent\": \"none\"}."
    )
    body = {"model": os.environ["WAFER_LLM_MODEL"], "temperature": 0,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": question}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("WAFER_LLM_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['WAFER_LLM_KEY']}"
    request = urllib.request.Request(os.environ["WAFER_LLM_URL"],
                                     json.dumps(body).encode(), headers)
    with opener(request, timeout=20) as response:
        reply = json.loads(response.read(65536))
    out = json.loads(reply["choices"][0]["message"]["content"])
    if not isinstance(out, dict) or set(out) - {"intent", "params"}:
        raise ValueError("unexpected keys in model reply")
    intent, params = out.get("intent"), out.get("params", {})
    return intent, queries.validate(intent, params, info)
