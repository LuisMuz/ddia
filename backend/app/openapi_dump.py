"""Write the API's OpenAPI schema as JSON (input for the frontend's generated TypeScript types).

python -m app.openapi_dump ../frontend/src/api/openapi.json
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.main import create_app


def openapi_schema() -> dict[str, Any]:
    """The schema, built without touching the real database."""
    with tempfile.TemporaryDirectory() as tmp:
        settings = get_settings()
        settings = type(settings)(content_dir=settings.content_dir, db_path=Path(tmp) / "openapi.db")
        app = create_app(settings, migrate=False)
        schema = app.openapi()
        app.state.engine.dispose()
    return schema


def render() -> str:
    return json.dumps(openapi_schema(), indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    out = Path(argv[0])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
