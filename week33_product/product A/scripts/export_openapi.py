"""Export Product A's independently usable version contracts."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import app


def export() -> list[Path]:
    full = app.openapi()
    output = ROOT / "docs"
    output.mkdir(exist_ok=True)
    written = []
    for version in ("v1", "v2"):
        document = dict(full)
        document["info"] = {
            **full["info"],
            "title": f"Synthetic Learning API {version.upper()}",
            "version": "1.0.0" if version == "v1" else "2.0.0",
        }
        document["paths"] = {
            path: operations for path, operations in full["paths"].items()
            if path.startswith(f"/api/{version}/")
        }
        path = output / f"openapi_{version}.json"
        path.write_text(json.dumps(document, indent=2), encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    for file_path in export():
        print(file_path.relative_to(ROOT))
