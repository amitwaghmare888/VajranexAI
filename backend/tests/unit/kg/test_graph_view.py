"""Graph views: merged edges, neighbourhoods and the node cap."""

from dataclasses import dataclass
from itertools import pairwise

from app.kg.graph_view import ViewEdge, capped, merge_edges, neighbourhood


@dataclass(frozen=True)
class Row:
    src_key: str
    rel: str
    dst_key: str
    artifact_id: str | None
    case_id: str


def test_the_same_edge_in_two_cases_is_one_view_edge_listing_both() -> None:
    [edge, other] = merge_edges(
        [
            Row("Evidence:1", "MENTIONS", "Phone:+91", None, "c2"),
            Row("Evidence:1", "MENTIONS", "Phone:+91", "a1", "c1"),
            Row("URL:x", "HOSTED_ON", "Domain:x", "a2", "c1"),
        ]
    )

    assert edge == ViewEdge(
        "Evidence:1|MENTIONS|Phone:+91", "Evidence:1", "Phone:+91", "MENTIONS", "a1", ("c1", "c2")
    )
    assert other.case_ids == ("c1",)


def _chain(*keys: str) -> list[ViewEdge]:
    return [ViewEdge(f"{a}|R|{b}", a, b, "R", None, ("c",)) for a, b in pairwise(keys)]


def test_neighbourhood_follows_edges_both_ways_up_to_the_depth() -> None:
    edges = _chain("a", "b", "c", "d")

    assert neighbourhood(edges, "b", 1) == {"a", "b", "c"}
    assert neighbourhood(edges, "b", 2) == {"a", "b", "c", "d"}
    assert neighbourhood(edges, "z", 2) == {"z"}


def test_the_cap_keeps_the_best_connected_nodes_and_the_edges_between_them() -> None:
    hub = [ViewEdge(f"h|R|{n}", "h", n, "R", None, ("c",)) for n in "wxyz"]
    edges = [*hub, *_chain("p", "q")]
    keys = {"h", "w", "x", "y", "z", "p", "q"}

    kept, kept_edges, truncated = capped(keys, edges, limit=3)

    assert truncated
    assert kept == {"h", "p", "q"}  # degree 4, then ties by key
    assert [e.id for e in kept_edges] == ["p|R|q"]
    assert capped(keys, edges, limit=3, keep="z")[0] == {"z", "h", "p"}
    assert capped(keys, edges, limit=10) == (keys, edges, False)
    assert "Case:1" in capped({*keys, "Case:1"}, edges, limit=3)[0]  # cases anchor a view
