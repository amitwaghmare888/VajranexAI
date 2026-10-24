"""Generate `data/split.json`: dev 40 percent, test 60 percent of the hand-labelled messages,
stratified by label and language, with the fixed seed. Run once; the file is committed so the
split never moves when code changes.

    uv run python -m eval.make_split
"""

import json
import random
from collections import Counter
from collections.abc import Sequence

from eval.dataset import SEED, SPLIT_FILE, Message, Split, load_messages

DEV_SHARE = 0.4


def stratified_split(
    items: Sequence[Message], seed: int = SEED, dev_share: float = DEV_SHARE
) -> dict[str, Split]:
    """Per (label, language) stratum: sort by id, shuffle with the seed, the first
    round(dev_share x n) go to dev, the rest to test."""
    rng = random.Random(seed)  # noqa: S311  # seeded for reproducibility, not security
    strata: dict[tuple[str, str], list[str]] = {}
    for item in items:
        strata.setdefault((item.label, item.language), []).append(item.id)
    assignment: dict[str, Split] = {}
    for key in sorted(strata):
        ids = sorted(strata[key])
        rng.shuffle(ids)
        n_dev = round(dev_share * len(ids))
        for index, item_id in enumerate(ids):
            assignment[item_id] = "dev" if index < n_dev else "test"
    return dict(sorted(assignment.items()))


def main() -> None:
    items = load_messages()
    assignment = stratified_split(items)
    counts = Counter(f"{assignment[m.id]}/{m.label}/{m.language}" for m in items)
    payload = {
        "seed": SEED,
        "dev_share": DEV_SHARE,
        "stratified_by": ["label", "language"],
        "counts": dict(sorted(counts.items())),
        "assignment": assignment,
    }
    SPLIT_FILE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", "utf-8", newline="\n"
    )
    print(f"wrote {SPLIT_FILE.name}: {dict(sorted(counts.items()))}")


if __name__ == "__main__":
    main()
