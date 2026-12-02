"""Write the frontend fallback copy of /api/evals from evals/results."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.services.evals_store import load_runs

runs = load_runs(ROOT / "evals" / "results")
out = ROOT / "frontend" / "src" / "data" / "evals-snapshot.json"
out.write_text(
    json.dumps(
        {"latest": runs[-1] if runs else None, "runs": runs},
        ensure_ascii=False,
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"{len(runs)} runs → {out.relative_to(ROOT)}")
