"""Export each API version's contract from the running app definition."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api_lab.app import app


def export() -> list[Path]:
    full_schema = app.openapi()
    output_dir = ROOT / "docs" / "openapi"
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []

    for version in ("v1", "v2"):
        version_schema = dict(full_schema)
        version_schema["info"] = {
            **full_schema["info"],
            "title": f"Synthetic Instrument Readings API {version.upper()}",
            "version": "1.0.0" if version == "v1" else "2.0.0",
        }
        version_schema["paths"] = {
            path: operations
            for path, operations in full_schema["paths"].items()
            if path.startswith(f"/api/{version}/")
        }
        path = output_dir / f"openapi_{version}.json"
        path.write_text(json.dumps(version_schema, indent=2), encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    for output in export():
        print(output.relative_to(ROOT))
