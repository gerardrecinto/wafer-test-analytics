"""The browser engine must give the same answers as the Python one."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_ask import BAD, GOOD, INJECTIONS

from wafertest import nlq, queries
from wafertest.__main__ import export_text

ROOT = Path(__file__).parent.parent
SCRIPT = """
const E = require(process.argv[1] + "/docs/engine.js");
const snap = require(process.argv[1] + "/docs/data.json");
const rules = require(process.argv[1] + "/docs/rules.json");
const questions = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(questions.map((q) => {
  try { const [i, p] = E.parse(snap, rules, q); return E.run(snap, i, p); }
  catch (e) { return { error: e.message }; }
})));
"""


def test_snapshot_is_current():
    assert (ROOT / "docs" / "data.json").read_text() == export_text(), "run: python -m wafertest export"


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_browser_engine_matches(con, info):
    questions = list(GOOD) + BAD + INJECTIONS + [
        "yield lot 3", "pareto", "fmax trend on tester T1", "worst wafers in lot 5", "lot ١ yield"]
    out = subprocess.run(["node", "-e", SCRIPT, str(ROOT)], input=json.dumps(questions),
                         capture_output=True, text=True, check=True).stdout
    for question, js in zip(questions, json.loads(out), strict=True):
        try:
            py = queries.run(con, *nlq.parse(question, info), info)
        except ValueError as e:
            assert js == {"error": str(e)}, question
            continue
        assert (js["intent"], js["params"]) == (py["intent"], py["params"]), question
        assert len(js["rows"]) == len(py["rows"]), question
        for a, b in zip(js["rows"], py["rows"]):
            assert a.keys() == b.keys(), question
            for key in a:
                want = pytest.approx(b[key], rel=1e-6) if isinstance(b[key], float) else b[key]
                assert a[key] == want, question
