"""The only SQL the app can run. Every statement is a constant with bound values."""
import math

from . import data

BASELINE_LOTS = 3
DRIFT_SIGMA = 0.5

# intent -> parameters it accepts
INTENTS = {
    "yield": ("lot", "product", "tester"),
    "pareto": ("lot", "wafer", "product", "tester"),
    "drift": ("param", "product", "tester"),
    "worst_wafers": ("lot", "product", "tester", "limit"),
}

_WHERE = """FROM die d JOIN lots l USING (lot_id)
WHERE (:lot IS NULL OR d.lot_id = :lot)
  AND (:wafer IS NULL OR d.wafer = :wafer)
  AND (:product IS NULL OR l.product = :product)
  AND (:tester IS NULL OR l.tester = :tester)
"""
_YIELD_LOT = ("SELECT d.lot_id AS label, COUNT(*) AS die, SUM(d.bin = 1) AS good " + _WHERE
              + "GROUP BY d.lot_id ORDER BY d.lot_id")
_YIELD_WAFER = ("SELECT d.lot_id || ' W' || printf('%02d', d.wafer) AS label, COUNT(*) AS die, "
                "SUM(d.bin = 1) AS good " + _WHERE + "GROUP BY d.lot_id, d.wafer ORDER BY label")
_PARETO = ("SELECT d.bin AS bin, COUNT(*) AS fails " + _WHERE
           + "AND d.bin <> 1 GROUP BY d.bin ORDER BY fails DESC, d.bin")
_DRIFT = ("SELECT d.lot_id AS label, COUNT(*) AS die, "
          "SUM(CASE :param WHEN 'vth' THEN d.vth WHEN 'iddq' THEN d.iddq ELSE d.fmax END) AS total, "
          "SUM(CASE :param WHEN 'vth' THEN d.vth*d.vth WHEN 'iddq' THEN d.iddq*d.iddq "
          "ELSE d.fmax*d.fmax END) AS squares " + _WHERE + "GROUP BY d.lot_id ORDER BY d.lot_id")


def meta(con):
    lots = [dict(r) for r in con.execute("SELECT * FROM lots ORDER BY lot_id")]
    return {
        "synthetic": True,
        "lots": lots,
        "products": sorted({r["product"] for r in lots}),
        "testers": sorted({r["tester"] for r in lots}),
        "wafers": data.WAFERS,
        "params": {k: {"unit": u, "low": lo, "high": hi}
                   for k, (u, lo, hi) in data.PARAMS.items()},
        "bins": {str(k): v for k, v in data.BINS.items()},
    }


def validate(intent, params, info):
    """Allowlist check. Returns clean params or raises ValueError."""
    if not isinstance(intent, str) or intent not in INTENTS:
        raise ValueError("unknown intent")
    if not isinstance(params, dict):
        raise ValueError("params must be an object")
    allowed = {
        "lot": [r["lot_id"] for r in info["lots"]],
        "product": info["products"],
        "tester": info["testers"],
        "param": list(info["params"]),
        "wafer": range(1, info["wafers"] + 1),
        "limit": range(1, 21),
    }
    clean = {}
    for key, value in params.items():
        if value is None:
            continue
        if key not in INTENTS[intent]:
            raise ValueError(f"{intent} does not filter by {str(key)[:20]}")
        kind = int if key in ("wafer", "limit") else str
        if type(value) is not kind or value not in allowed[key]:
            raise ValueError(f"unknown {key}")
        clean[key] = value
    if "wafer" in clean and "lot" not in clean:
        raise ValueError("a wafer needs a lot")
    if intent == "drift":
        clean.setdefault("param", "iddq")
    if intent == "worst_wafers":
        clean.setdefault("limit", 5)
    return clean


def run(con, intent, params, info):
    p = validate(intent, params, info)
    bound = {k: p.get(k) for k in ("lot", "wafer", "product", "tester", "param")}
    if intent in ("yield", "worst_wafers"):
        sql = _YIELD_WAFER if p.get("lot") or intent == "worst_wafers" else _YIELD_LOT
        rows = [{"label": r["label"], "die": r["die"], "good": r["good"],
                 "yield_pct": 100.0 * r["good"] / r["die"]} for r in con.execute(sql, bound)]
        if intent == "worst_wafers":
            rows = sorted(rows, key=lambda r: (r["yield_pct"], r["label"]))[:p["limit"]]
    elif intent == "pareto":
        found = [dict(r) for r in con.execute(_PARETO, bound)]
        total, running, rows = sum(r["fails"] for r in found), 0, []
        for r in found:
            running += r["fails"]
            rows.append({"label": data.BINS[r["bin"]], "bin": r["bin"], "fails": r["fails"],
                         "cum_pct": 100.0 * running / total})
    else:
        rows = _drift_rows([dict(r) for r in con.execute(_DRIFT, bound)])
    return {"intent": intent, "params": p, "rows": rows}


def _drift_rows(found):
    """Shift of each lot mean from the first lots, in baseline die sigma."""
    base = found[:BASELINE_LOTS]
    n = sum(r["die"] for r in base)
    if not n:
        return []
    mean = sum(r["total"] for r in base) / n
    sigma = math.sqrt(max(sum(r["squares"] for r in base) / n - mean * mean, 0.0))
    rows = []
    for r in found:
        m = r["total"] / r["die"]
        shift = (m - mean) / sigma if sigma else 0.0
        rows.append({"label": r["label"], "die": r["die"], "mean": m, "shift_sigma": shift,
                     "flag": abs(shift) >= DRIFT_SIGMA})
    return rows
