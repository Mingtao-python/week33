"""Write the chosen helper-based app's generated OpenAPI document."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cookie_api import app


if __name__ == "__main__":
    schema = app.openapi()
    path = ROOT / "docs" / "openapi.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    print(path.relative_to(ROOT))
