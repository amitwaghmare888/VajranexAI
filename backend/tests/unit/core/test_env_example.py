""".env.example parses cleanly: values with spaces are quoted, and quotes never leak into values.

The same file is read by the justfile dotenv loader, pydantic-settings and docker compose; an
unquoted value with a space breaks `just` ("Error parsing line").
"""

import re
from pathlib import Path

from dotenv import dotenv_values

from app.core.config import REPO_ROOT, Settings

ENV_EXAMPLE = REPO_ROOT / ".env.example"
_ASSIGNMENT = re.compile(r"^(?P<key>[A-Z][A-Z0-9_]*)=(?P<value>.*)$")
_QUOTES = ("'", '"')


def test_values_containing_spaces_are_quoted() -> None:
    unquoted = []
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        match = _ASSIGNMENT.match(line)
        if match is None:
            continue
        value = match["value"]
        is_quoted = len(value) >= 2 and value[0] == value[-1] and value[0] in _QUOTES
        if re.search(r"\s", value) and not is_quoted:
            unquoted.append(match["key"])

    assert unquoted == []


def test_parsed_values_have_no_surrounding_quotes() -> None:
    values = dotenv_values(ENV_EXAMPLE)

    assert values, ".env.example should define settings"
    for key, value in values.items():
        assert value is not None, f"{key} has no '=' assignment"
        assert not value.startswith(_QUOTES), key
        assert not value.endswith(_QUOTES), key


def test_settings_read_the_quoted_demo_names_verbatim(tmp_path: Path) -> None:
    settings = Settings(_env_file=ENV_EXAMPLE, secret_key_file=tmp_path / ".secret_key")

    assert settings.demo_workspace_name == "Demo Workspace"
    assert settings.demo_admin_name == "Demo Admin"
    assert settings.demo_user_name == "Demo Investigator"
    assert settings.demo_admin_email == "admin@vajranex.example"
