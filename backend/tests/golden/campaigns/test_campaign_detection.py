"""Campaign detection on the golden fixtures: pairwise precision and recall against the planted
campaigns, the benign cases kept out, and the large component split by label propagation."""

from itertools import combinations

from app.campaigns.detection import CaseProfile, components, detect, link_cases, load_config
from app.campaigns.similarity import cosine, tfidf_vectors
from tests.golden.campaigns.fixtures import ALL_CASES, BENIGN, KYC, TASK_A, TASK_B, TECHNOVA

CONFIG = load_config()
PROFILES = [CaseProfile(c.case_id, c.risk, frozenset(c.identifiers), c.text) for c in ALL_CASES]
TRUTH = {c.case_id: c.truth for c in ALL_CASES}


def pairs(groups: list[tuple[str, ...]]) -> set[frozenset[str]]:
    return {frozenset(p) for g in groups for p in combinations(g, 2)}


def precision_recall() -> tuple[float, float]:
    predicted = pairs([g.case_ids for g in detect(PROFILES, CONFIG)])
    planted: dict[str, list[str]] = {}
    for case_id, label in TRUTH.items():
        if label:
            planted.setdefault(label, []).append(case_id)
    truth = pairs([tuple(v) for v in planted.values()])
    hits = len(predicted & truth)
    return hits / len(predicted), hits / len(truth)


def test_detection_recovers_every_planted_campaign_exactly() -> None:
    groups = detect(PROFILES, CONFIG)

    found = sorted(sorted(g.case_ids) for g in groups)
    planted: dict[str, list[str]] = {}
    for case_id, label in TRUTH.items():
        if label:
            planted.setdefault(label, []).append(case_id)
    assert found == sorted(sorted(v) for v in planted.values())
    assert precision_recall() == (1.0, 1.0)


def test_benign_cases_naming_the_same_portal_never_join_a_campaign() -> None:
    members = {case_id for g in detect(PROFILES, CONFIG) for case_id in g.case_ids}

    assert not members & {c.case_id for c in BENIGN}  # b-3 even names the TechNova phone


def test_the_fused_task_component_is_split_by_label_propagation() -> None:
    links = link_cases(PROFILES, CONFIG)
    fused = next(c for c in components(links) if "ta-1" in c)

    assert len(fused) == len(TASK_A) + len(TASK_B) > CONFIG.max_component_size
    assert any(link.key == "Email:ops.team@taskmail.co" for link in links)


def test_the_text_threshold_separates_templates_from_unrelated_scams() -> None:
    eligible = [c for c in ALL_CASES if c.risk != "LOW"]
    vectors = tfidf_vectors({c.case_id: c.text for c in eligible})
    same = [
        cosine(vectors[a.case_id], vectors[b.case_id])
        for group in (TECHNOVA, KYC)
        for a, b in combinations(group, 2)
    ]
    different = [
        cosine(vectors[a.case_id], vectors[b.case_id])
        for a, b in combinations(eligible, 2)
        if a.truth != b.truth or a.truth is None
    ]

    assert min(same) >= CONFIG.text_similarity_threshold > max(different)
