"""Write the API's OpenAPI schema to backend/openapi.json for frontend type generation.

Usage: `just gen-api` from the repo root (or `uv run python -m scripts.export_openapi` in backend/).
Health probes are excluded from the schema on purpose.
"""

import json
from pathlib import Path

from app.core.config import Settings
from app.main import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "openapi.json"


def main() -> None:
    """Build the app without starting it and dump its OpenAPI document."""
    app = create_app(Settings(_env_file=None, app_env="development"))
    OUTPUT.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
