"""Write schemas/<name>.schema.json from the Pydantic models.

Run `make schemas` after changing any model; CI fails if the files are stale.
"""

from __future__ import annotations

import json
from pathlib import Path

from agentshield.schemas import SCHEMAS, json_schema

OUT_DIR = Path(__file__).resolve().parent.parent / "schemas"


def render(name: str) -> str:
    return json.dumps(json_schema(name), indent=2, sort_keys=True) + "\n"


def main() -> None:
    for name in SCHEMAS:
        path = OUT_DIR / f"{name}.schema.json"
        path.write_text(render(name))
        print(f"wrote {path.relative_to(OUT_DIR.parent)}")


if __name__ == "__main__":
    main()
