"""Create the demo workspace with a demo admin and a demo investigator from `.env` settings.

Usage: `just seed` from the repo root (runs migrations first). Safe to run repeatedly.
Settings: DEMO_WORKSPACE_NAME, DEMO_ADMIN_EMAIL/NAME/PASSWORD, DEMO_USER_EMAIL/NAME/PASSWORD.
"""

import sys

from sqlmodel import Session

from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.core.security import PasswordHasher
from app.infra.database import create_db_engine
from app.services.seed_service import DemoAccount, SeedService


def main() -> int:
    """Seed demo accounts; returns the process exit code."""
    settings = get_settings()
    accounts = [
        DemoAccount(
            email=settings.demo_admin_email,
            name=settings.demo_admin_name,
            password=settings.demo_admin_password.get_secret_value(),
            role="admin",
        ),
        DemoAccount(
            email=settings.demo_user_email,
            name=settings.demo_user_name,
            password=settings.demo_user_password.get_secret_value(),
            role="investigator",
        ),
    ]
    engine = create_db_engine(settings.database_url)
    try:
        with Session(engine) as session:
            outcomes = SeedService(session, PasswordHasher()).ensure_demo_workspace(
                workspace_name=settings.demo_workspace_name, accounts=accounts
            )
    except ValidationFailed as exc:
        print(f"seed: {exc.detail}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    for outcome in outcomes:
        print(f"seed: {outcome.role:<12} {outcome.email:<40} {outcome.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
