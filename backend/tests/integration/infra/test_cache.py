"""Response cache: keys, round trips and failure tolerance."""

from sqlalchemy import create_engine

from app.infra.cache import ResponseCache, cache_key


def test_key_is_a_stable_sha256_that_respects_part_boundaries() -> None:
    key = cache_key("llm", "vx-extract", "hello")

    assert len(key) == 64
    assert key == cache_key("llm", "vx-extract", "hello")
    assert cache_key("llm", "ab", "c") != cache_key("llm", "a", "bc")
    assert cache_key("llm", "x") != cache_key("decide", "x")


def test_put_then_get_round_trips_and_last_write_wins(response_cache: ResponseCache) -> None:
    key = cache_key("llm", "task", "text")
    assert response_cache.get(key) is None

    response_cache.put(key, "llm", {"answer": 1})
    response_cache.put(key, "llm", {"answer": 2, "items": ["a", "<PHONE_1>"]})

    assert response_cache.get(key) == {"answer": 2, "items": ["a", "<PHONE_1>"]}


def test_database_errors_are_treated_as_misses() -> None:
    # No tables were created, so every statement fails.
    cache = ResponseCache(create_engine("sqlite://"))

    cache.put("k", "llm", {"a": 1})

    assert cache.get("k") is None
