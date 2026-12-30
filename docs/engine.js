// Browser copy of wafertest/queries.py and nlq.py. tests/test_parity.py keeps them equal.
(function (root) {
  const BASELINE_LOTS = 3, DRIFT_SIGMA = 0.5, MAX_LEN = 300;
  const HELP = "Try: yield by lot, pareto for lot 3 wafer 4, iddq drift on tester T1, worst 3 wafers for SYN-A.";
  const pad = (n) => String(n).padStart(2, "0");

  function validate(snap, intent, params) {
    if (!Object.hasOwn(snap.intents, intent)) throw new Error("unknown intent");
    const m = snap.meta;
    const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);
    const allowed = {
      lot: m.lots.map((l) => l.lot_id), product: m.products, tester: m.testers,
      param: Object.keys(m.params), wafer: range(1, m.wafers), limit: range(1, 20),
    };
    const clean = {};
    for (const [key, value] of Object.entries(params)) {
      if (value === null || value === undefined) continue;
      if (!snap.intents[intent].includes(key)) throw new Error(`${intent} does not filter by ${key.slice(0, 20)}`);
      if (!allowed[key].includes(value)) throw new Error(`unknown ${key}`);
      clean[key] = value;
    }
    if ("wafer" in clean && !("lot" in clean)) throw new Error("a wafer needs a lot");
    if (intent === "drift") clean.param ??= "iddq";
    if (intent === "worst_wafers") clean.limit ??= 5;
    return clean;
  }

  function run(snap, intent, params) {
    const p = validate(snap, intent, params);
    const lots = Object.fromEntries(snap.meta.lots.map((l) => [l.lot_id, l]));
    const die = snap.die.filter(([lot, wafer]) =>
      (!p.lot || lot === p.lot) && (!p.wafer || wafer === p.wafer) &&
      (!p.product || lots[lot].product === p.product) && (!p.tester || lots[lot].tester === p.tester));
    const group = (key) => {
      const g = new Map();
      for (const d of die) {
        const k = key(d);
        if (!g.has(k)) g.set(k, []);
        g.get(k).push(d);
      }
      return [...g].sort((a, b) => (a[0] < b[0] ? -1 : 1));
    };
    let rows;
    if (intent === "yield" || intent === "worst_wafers") {
      const byWafer = p.lot || intent === "worst_wafers";
      rows = group((d) => (byWafer ? `${d[0]} W${pad(d[1])}` : d[0])).map(([label, ds]) => {
        const good = ds.filter((d) => d[2] === 1).length;
        return { label, die: ds.length, good, yield_pct: (100 * good) / ds.length };
      });
      if (intent === "worst_wafers") {
        rows.sort((a, b) => a.yield_pct - b.yield_pct || (a.label < b.label ? -1 : 1));
        rows = rows.slice(0, p.limit);
      }
    } else if (intent === "pareto") {
      const counts = {};
      for (const d of die) if (d[2] !== 1) counts[d[2]] = (counts[d[2]] || 0) + 1;
      const found = Object.entries(counts).map(([b, n]) => [Number(b), n]).sort((a, b) => b[1] - a[1] || a[0] - b[0]);
      const total = found.reduce((s, f) => s + f[1], 0);
      let running = 0;
      rows = found.map(([bin, fails]) => {
        running += fails;
        return { label: snap.meta.bins[bin], bin, fails, cum_pct: (100 * running) / total };
      });
    } else {
      const col = { vth: 3, iddq: 4, fmax: 5 }[p.param];
      const found = group((d) => d[0]).map(([label, ds]) => ({
        label, die: ds.length,
        total: ds.reduce((s, d) => s + d[col], 0),
        squares: ds.reduce((s, d) => s + d[col] * d[col], 0),
      }));
      const base = found.slice(0, BASELINE_LOTS);
      const n = base.reduce((s, r) => s + r.die, 0);
      const mean = base.reduce((s, r) => s + r.total, 0) / n;
      const sigma = Math.sqrt(Math.max(base.reduce((s, r) => s + r.squares, 0) / n - mean * mean, 0));
      rows = found.map((r) => {
        const m = r.total / r.die, shift = sigma ? (m - mean) / sigma : 0;
        return { label: r.label, die: r.die, mean: m, shift_sigma: shift, flag: Math.abs(shift) >= DRIFT_SIGMA };
      });
    }
    return { intent, params: p, rows };
  }

  function parse(snap, rules, question) {
    if ([...question].length > MAX_LEN) throw new Error("question is too long");
    const text = question.toLowerCase();
    if (new RegExp(rules.unsupported).test(text)) throw new Error("time ranges, comparisons and exclusions are not supported");
    const found = {};
    for (const [key, pattern] of Object.entries(rules.entities)) {
      const values = [...new Set([...text.matchAll(new RegExp(pattern, "g"))].map((m) => m[1]))];
      if (values.length > 1) throw new Error(`one ${key} at a time`);
      if (!values.length) continue;
      const v = values[0];
      found[key] = key === "lot" ? `L${pad(Number(v))}` : key === "product" ? `SYN-${v.toUpperCase()}`
        : key === "tester" ? `T${Number(v)}` : Number(v);
    }
    const names = rules.params.filter(([, re]) => new RegExp(re).test(text)).map(([n]) => n);
    if (names.length > 1) throw new Error("one parameter at a time");
    if (names.length) found.param = names[0];
    const hit = rules.intents.find(([, re]) => new RegExp(re).test(text));
    const intent = hit ? hit[0] : names.length ? "drift" : null;
    if (!intent) throw new Error("no rule matched. " + HELP);
    return [intent, validate(snap, intent, found)];
  }

  const api = { validate, run, parse };
  if (typeof module !== "undefined") module.exports = api;
  else root.WaferEngine = api;
})(this);
