from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dmad_lite import ToyTieJudge, arbitrate_sample  # noqa: E402


def main() -> None:
    data_path = ROOT / "examples" / "toy_samples.json"
    rows = json.loads(data_path.read_text(encoding="utf-8"))
    judge = ToyTieJudge(threshold=0.50)

    shape_stats = defaultdict(lambda: {"n": 0, "correct": 0})
    total = correct = 0

    print("id\tshape\tsource\tpred\tgold\tprob_stego")
    for row in rows:
        result = arbitrate_sample(row, tie_judge=judge)
        gold = int(row["gold_label"])
        ok = int(result.label == gold)
        total += 1
        correct += ok
        shape_stats[result.shape]["n"] += 1
        shape_stats[result.shape]["correct"] += ok
        prob = "-" if result.prob_stego is None else f"{result.prob_stego:.3f}"
        print(f"{result.sample_id}\t{result.shape}\t{result.source}\t{result.label}\t{gold}\t{prob}")

    print(f"\noverall_acc={correct / max(1, total):.4f} ({correct}/{total})")
    for shape, stat in sorted(shape_stats.items()):
        n = stat["n"]
        print(f"{shape}_acc={stat['correct'] / max(1, n):.4f} ({stat['correct']}/{n})")


if __name__ == "__main__":
    main()

