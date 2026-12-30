import json
import sys
from pathlib import Path

from . import data, db, queries

DOCS = Path(__file__).parent.parent / "docs"


def export_text():
    """The snapshot the static demo runs on."""
    lots, die = data.generate()
    info = {
        "synthetic": True,
        "lots": [dict(zip(("lot_id", "product", "tester", "start_date"), r)) for r in lots],
        "products": sorted({r[1] for r in lots}),
        "testers": sorted({r[2] for r in lots}),
        "wafers": data.WAFERS,
        "params": {k: {"unit": u, "low": lo, "high": hi}
                   for k, (u, lo, hi) in data.PARAMS.items()},
        "bins": {str(k): v for k, v in data.BINS.items()},
    }
    rows = [[r[0], r[1], r[4], r[5], r[6], r[7]] for r in die]
    return json.dumps({"meta": info, "intents": queries.INTENTS, "die": rows},
                      separators=(",", ":")) + "\n"


def main(argv):
    cmd = argv[0] if argv else "serve"
    if cmd == "serve":
        import uvicorn

        from .api import create_app
        port = int(argv[1]) if len(argv) > 1 else 8000
        uvicorn.run(create_app(), host="127.0.0.1", port=port)
    elif cmd == "build":
        db.build("wafer.db")
    elif cmd == "export":
        (DOCS / "data.json").write_text(export_text())
    else:
        sys.exit("usage: python -m wafertest [serve [port] | build | export]")


if __name__ == "__main__":
    main(sys.argv[1:])
