"""Use the no-op crossover as a placebo to estimate the experiment's noise.

Retrospective analysis added in December 2026. It runs no models. It applies the archived
promotion gate to preserved records for illustration and does not reconstruct the historical
decision. Standard library only.

    python3 -B projects/crucible/src/noise_analysis.py
"""
import itertools
import json
import math
import statistics as st
from pathlib import Path

from evolution import check_promotion

DATA = json.loads((Path(__file__).parent.parent / "evidence" / "experiment.json").read_text())
MIDDLEWARE, LEDGER = "breed-api-middleware-pipeline", "breed-api-event-sourced-ledger"
IDS = {"exploit": "mut-783b94e5-01", "contrast": "mut-a6e43e4f-02", "placebo": "cross-b581adae-03"}
THRESHOLD = 0.02  # specialist minimum difference in the archived gate


def scores(arm, benchmark, field="fitness"):
    if arm == "baseline":
        key = {"fitness": "fitness", "acceptance": "acceptance_score"}[field]
        return [r[key] for r in DATA["baseline"]["benchmarks"][benchmark]["runs"]]
    return [e[field] for e in DATA["recorded_evaluations"]
            if e["variant_id"] == IDS[arm] and e["benchmark_id"] == benchmark]


def both(arm):
    return scores(arm, MIDDLEWARE) + scores(arm, LEDGER)


def gate(arm, control, values=None):
    values = values or both
    return check_promotion(values(arm), values(control), THRESHOLD)


def unchanged_prompt_rates():
    """Treat the six unchanged-prompt middleware scores as the population of possible results.

    Enumerate every way to draw four candidate and two baseline runs from it, with replacement.
    """
    pool = scores("baseline", MIDDLEWARE) + scores("placebo", MIDDLEWARE)
    total = over = passed = 0
    for draw in itertools.product(pool, repeat=6):
        result = check_promotion(list(draw[:4]), list(draw[4:]), THRESHOLD)
        total += 1
        over += result["delta"] > THRESHOLD
        passed += result["promoted"]
    return pool, over / total, passed / total


def runs_per_arm(sd, effect):
    """Normal approximation: one-sided 5% test, 80% power, equal arms."""
    return math.ceil(2 * ((1.6449 + 0.8416) * sd / effect) ** 2)


def main():
    for name, benchmark in (("Middleware", MIDDLEWARE), ("Ledger", LEDGER)):
        print(f"\n{name}: recorded fitness (acceptance)")
        for arm in ("baseline", "placebo", "exploit", "contrast"):
            f, a = scores(arm, benchmark), scores(arm, benchmark, "acceptance")
            if f:
                print(f"  {arm:9}", " ".join(f"{x:.4f}({y:.2f})" for x, y in zip(f, a)),
                      f" mean {st.mean(f):.4f}")

    print("\nArchived gate applied to preserved records (illustration)")
    for label, pick in (("middleware", lambda a: scores(a, MIDDLEWARE)),
                        ("ledger", lambda a: scores(a, LEDGER)), ("both pooled", both)):
        for arm, control in (("placebo", "baseline"), ("exploit", "baseline"), ("exploit", "placebo")):
            r = gate(arm, control, pick)
            print(f"  {label:11} {arm:8} vs {control:8} delta {r['delta']:+.4f}"
                  f"  p {r['p_value']:.4f}  pass {r['promoted']}")

    pool, over, passed = unchanged_prompt_rates()
    sd = st.stdev(pool)
    print(f"\nUnchanged prompt, middleware: n {len(pool)}, mean {st.mean(pool):.4f}, sd {sd:.4f},"
          f" range {min(pool)} to {max(pool)}")
    print(f"  resampled 4 vs 2: mean gain over {THRESHOLD} in {over:.1%}; full gate passed in {passed:.1%}")
    for effect in (0.02, 0.05, 0.10, 0.20):
        print(f"  runs per arm to detect {effect:.2f}: {runs_per_arm(sd, effect)}")


if __name__ == "__main__":
    main()
