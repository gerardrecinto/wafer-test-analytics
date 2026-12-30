(async function () {
  const $ = (id) => document.getElementById(id);
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const getJSON = async (url, options) => {
    const res = await fetch(url, options);
    const body = await res.json();
    if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "request rejected");
    return body;
  };

  let meta, run, ask;
  try {
    if (window.WAFER_API) {
      meta = await getJSON("api/meta");
      run = (intent, params) => getJSON(`api/${intent}?` + new URLSearchParams(params));
      ask = (question) => getJSON("api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }) });
      $("mode").textContent = "Live mode: results come from the REST API.";
    } else {
      const [snap, rules] = await Promise.all([getJSON("data.json"), getJSON("rules.json")]);
      meta = snap.meta;
      run = async (intent, params) => WaferEngine.run(snap, intent, params);
      ask = async (question) => {
        const [intent, params] = WaferEngine.parse(snap, rules, question);
        return { ...WaferEngine.run(snap, intent, params), source: "rules", note: null };
      };
      $("mode").textContent = "Static mode: queries and question rules run in your browser. No server, no model.";
    }
  } catch (e) {
    $("mode").textContent = "Could not load data: " + e.message;
    return;
  }

  const views = {
    yield: ["Yield", "yield_pct", (r) => `${r.yield_pct.toFixed(1)}%`],
    worst_wafers: ["Yield", "yield_pct", (r) => `${r.yield_pct.toFixed(1)}%`],
    pareto: ["Fails", "fails", (r) => `${r.fails}`],
    drift: ["Shift", "shift_sigma", (r) => `${r.shift_sigma >= 0 ? "+" : ""}${r.shift_sigma.toFixed(2)} sigma${r.flag ? " (drift)" : ""}`],
  };

  function draw(target, result, caption) {
    const [head, key, format] = views[result.intent];
    target.replaceChildren();
    if (!result.rows.length) return target.append(el("p", "No matching fails or lots."));
    const extra = { pareto: ["Cumulative", (r) => `${r.cum_pct.toFixed(0)}%`], drift: ["Mean", (r) => `${r.mean.toFixed(3)} ${meta.params[result.params.param].unit}`] }[result.intent];
    const max = key === "yield_pct" ? 100 : Math.max(...result.rows.map((r) => Math.abs(r[key])), 0.5);
    const table = el("table");
    table.append(el("caption", caption));
    const header = table.createTHead().insertRow();
    for (const [text, cls] of [["Name"], ["Chart", "plot"], [head], ...(extra ? [[extra[0], "opt"]] : [])]) {
      const th = el("th", text, cls);
      th.scope = "col";
      header.append(th);
    }
    const body = table.createTBody();
    for (const r of result.rows) {
      const tr = body.insertRow();
      if (r.flag) tr.className = "flagged";
      const name = el("th", r.label);
      name.scope = "row";
      const plot = el("td", undefined, "plot");
      plot.setAttribute("aria-hidden", "true");
      const track = el("div", undefined, "track");
      const fill = el("div", undefined, "fill");
      fill.style.width = `${(100 * Math.abs(r[key])) / max}%`;
      track.append(fill);
      plot.append(track);
      tr.append(name, plot, el("td", format(r), r.flag ? "flag" : undefined));
      if (extra) tr.append(el("td", extra[1](r), "opt"));
    }
    target.append(table);
  }

  const describe = (r) => `${r.intent.replace("_", " ")}${Object.entries(r.params).map(([k, v]) => `, ${k} ${v}`).join("")}`;
  const panel = async (id, intent, params) => {
    try {
      const result = await run(intent, params);
      draw($(id), result, describe(result));
    } catch (e) {
      $(id).replaceChildren(el("p", e.message));
    }
  };

  for (const id of ["yield-lot", "pareto-lot"]) {
    for (const lot of meta.lots) $(id).add(new Option(`${lot.lot_id} (${lot.product}, ${lot.tester})`, lot.lot_id));
  }
  for (const name of Object.keys(meta.params)) $("drift-param").add(new Option(name, name, name === "iddq", name === "iddq"));
  const pick = (id, key) => ($(id).value ? { [key]: $(id).value } : {});
  const refresh = {
    "yield-lot": () => panel("yield", "yield", pick("yield-lot", "lot")),
    "pareto-lot": () => panel("pareto", "pareto", pick("pareto-lot", "lot")),
    "drift-param": () => panel("drift", "drift", pick("drift-param", "param")),
  };
  for (const [id, fn] of Object.entries(refresh)) {
    $(id).addEventListener("change", fn);
    fn();
  }

  let latest = 0;
  $("ask").addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = $("q").value.trim();
    if (!question) return;
    const mine = ++latest;
    try {
      const result = await ask(question);
      if (mine !== latest) return;
      $("status").textContent = `Read as: ${describe(result)}. Parsed by ${result.source}.${result.note ? ` Note: ${result.note}.` : ""}`;
      draw($("answer"), result, "Answer");
    } catch (e) {
      if (mine !== latest) return;
      $("status").textContent = e.message;
      $("answer").replaceChildren();
    }
  });
  for (const chip of document.querySelectorAll(".chips button")) {
    chip.addEventListener("click", () => {
      $("q").value = chip.textContent;
      $("ask").requestSubmit();
    });
  }
  document.body.dataset.ready = "1";
})();
