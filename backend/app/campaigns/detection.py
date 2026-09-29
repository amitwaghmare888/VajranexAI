"""Campaign detection: link cases, take connected components, split large ones.

Two cases are linked when they share an identifier of a `link_types` type (config.yaml) or
their evidence texts are similar (TF-IDF cosine at or above the threshold). Only cases at
`min_risk` or above take part, so benign cases never join a campaign. Groups are the connected
components; a component larger than `max_component_size` is split by label propagation. Pure
functions over plain data: the service reads the cases, this module decides the groups.
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Literal

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, Field

from app.campaigns.similarity import cosine, tfidf_vectors

CONFIG_FILE = Path(__file__).with_name("config.yaml")
RISK_ORDER = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


class CampaignConfig(BaseModel):
    link_types: frozenset[str]
    min_risk: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    text_similarity_threshold: float = Field(gt=0, le=1)
    max_component_size: int = Field(ge=2)
    label_propagation_rounds: int = Field(ge=1)
    min_campaign_size: int = Field(ge=2)


def load_config(path: Path = CONFIG_FILE) -> CampaignConfig:
    return CampaignConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@dataclass(frozen=True, slots=True)
class CaseProfile:
    case_id: str
    risk: str | None
    identifiers: frozenset[str]  # graph keys, e.g. "Phone:+919876543210"
    text: str


@dataclass(frozen=True, slots=True)
class CaseLink:
    a: str
    b: str
    reason: Literal["identifier", "text"]
    key: str | None  # the shared identifier, for identifier links
    score: float  # 1.0 for identifiers, the cosine for text


@dataclass(frozen=True, slots=True)
class Group:
    case_ids: tuple[str, ...]
    links: tuple[CaseLink, ...]


def eligible(profile: CaseProfile, config: CampaignConfig) -> bool:
    level = RISK_ORDER.index(profile.risk) if profile.risk in RISK_ORDER else -1
    return level >= RISK_ORDER.index(config.min_risk)


def link_cases(profiles: Sequence[CaseProfile], config: CampaignConfig) -> list[CaseLink]:
    """Identifier links (one per shared identifier) and text links between eligible cases."""
    cases = sorted((p for p in profiles if eligible(p, config)), key=lambda p: p.case_id)
    links: list[CaseLink] = []
    holders: dict[str, list[str]] = defaultdict(list)
    for p in cases:
        for key in sorted(p.identifiers):
            if key.split(":", 1)[0] in config.link_types:
                holders[key].append(p.case_id)
    for key, ids in sorted(holders.items()):
        links += [CaseLink(a, b, "identifier", key, 1.0) for a, b in combinations(ids, 2)]
    # ponytail: all pairs, O(n^2) in eligible cases; use MinHash/LSH once workspaces grow large.
    vectors = tfidf_vectors({p.case_id: p.text for p in cases})
    for a, b in combinations(cases, 2):
        score = cosine(vectors[a.case_id], vectors[b.case_id])
        if score >= config.text_similarity_threshold:
            links.append(CaseLink(a.case_id, b.case_id, "text", None, round(score, 4)))
    return links


def components(links: Sequence[CaseLink]) -> list[list[str]]:
    """Connected components of the case graph (union-find), each sorted, largest first."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for link in links:
        ra, rb = find(link.a), find(link.b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    groups: dict[str, list[str]] = defaultdict(list)
    for node in sorted(parent):
        groups[find(node)].append(node)
    return sorted(groups.values(), key=lambda g: (-len(g), g[0]))


def label_propagation(
    nodes: Sequence[str], links: Sequence[CaseLink], rounds: int
) -> list[list[str]]:
    """Communities by in-place (asynchronous) label propagation: each node, in sorted order,
    takes the label most of its links point to (ties: the smallest label) until nothing changes.
    Deterministic for a given input."""
    weight: dict[str, Counter[str]] = defaultdict(Counter)
    for link in links:
        weight[link.a][link.b] += 1
        weight[link.b][link.a] += 1
    label = {n: n for n in nodes}
    for _ in range(rounds):
        changed = False
        for node in sorted(nodes):
            votes: Counter[str] = Counter()
            for neighbour, count in weight[node].items():
                votes[label[neighbour]] += count
            if not votes:
                continue
            best = max(votes.values())
            choice = min(lbl for lbl, v in votes.items() if v == best)
            if choice != label[node]:
                label[node], changed = choice, True
        if not changed:
            break
    groups: dict[str, list[str]] = defaultdict(list)
    for node in sorted(nodes):
        groups[label[node]].append(node)
    return sorted(groups.values(), key=lambda g: (-len(g), g[0]))


def detect(profiles: Sequence[CaseProfile], config: CampaignConfig) -> list[Group]:
    """Campaigns: groups of at least `min_campaign_size` linked cases, largest first."""
    links = link_cases(profiles, config)
    groups: list[list[str]] = []
    for component in components(links):
        if len(component) > config.max_component_size:
            inside = [link for link in links if link.a in component]
            groups += label_propagation(component, inside, config.label_propagation_rounds)
        else:
            groups.append(component)
    result = []
    for ids in groups:
        if len(ids) < config.min_campaign_size:
            continue
        members = set(ids)
        own = tuple(link for link in links if link.a in members and link.b in members)
        result.append(Group(tuple(ids), own))
    return sorted(result, key=lambda g: (-len(g.case_ids), g.case_ids[0]))
