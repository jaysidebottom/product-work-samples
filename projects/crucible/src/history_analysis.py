"""Analyze the full breeding log: promotions, duplicate candidates and identical-text pairs.

Retrospective analysis added in December 2026. It runs no models and reads only the published
extract. Standard library only.

    python3 -B projects/crucible/src/history_analysis.py
"""
import itertools
import json
import math
import re
import statistics as st
from collections import Counter
from pathlib import Path

from evolution import SkillSection, check_promotion, crossover

EVIDENCE = Path(__file__).parent.parent / "evidence"
LOG = json.loads((EVIDENCE / "run-log.json").read_text())
CYCLES = LOG["cycles"]
MIN_RUNS = 5  # smallest arm used when comparing means


def text_hash(variant):
    return variant.split("-")[1]


def fitness(cycle, arm):
    return [run[1] for run in cycle["arms"][arm]["runs"]]


def threshold(cycle):
    return 0.05 if cycle["agent"] == "director" else 0.02


def baseline_hashes(agent):
    return {c["baseline_hash"][:8] for c in CYCLES if c["agent"] == agent and c["baseline_hash"]}


def crossovers():
    """Yield (cycle, variant, kind). Parents are checked first, since a promoted prompt's
    hash later becomes a baseline hash."""
    for c in CYCLES:
        for name, arm in c["arms"].items():
            if arm.get("origin") != "crossover":
                continue
            if text_hash(name) in {text_hash(p) for p in arm["parents"]}:
                kind = "copy of a parent"
            elif text_hash(name) in baseline_hashes(c["agent"]):
                kind = "copy of the baseline"
            else:
                kind = "new text"
            yield c, name, kind


def twin(cycle, name):
    """The other arm in this cycle with the same text, if any."""
    for other, arm in cycle["arms"].items():
        if other not in (name, "baseline") and text_hash(other) == text_hash(name):
            return other
    return None


def is_flat(cycle):
    """True when all arms, or all but one, have identical scores on every run."""
    arms = [tuple(sorted(map(tuple, a["runs"]))) for a in cycle["arms"].values()]
    return len(arms) > 1 and max(Counter(arms).values()) >= max(2, len(arms) - 1)


def comparable(cycle, a, b):
    """Same benchmarks, same number of runs, and enough of them."""
    mix = lambda arm: Counter(run[0] for run in cycle["arms"][arm]["runs"])
    return mix(a) == mix(b) and len(cycle["arms"][a]["runs"]) >= MIN_RUNS


def phase_one():
    return [c for c in CYCLES if c["phase"] == 1 and not is_flat(c)]


def identical_pairs():
    """Same-cycle pairs of arms with identical text: (cycle, later arm, earlier arm, difference)."""
    out = []
    kinds = {(id(c), name): kind for c, name, kind in crossovers()}
    for c in phase_one():
        for name in c["arms"]:
            kind = kinds.get((id(c), name))
            if kind not in ("copy of a parent", "copy of the baseline"):
                continue
            other = twin(c, name) if kind == "copy of a parent" else "baseline"
            if other in c["arms"] and comparable(c, name, other):
                out.append((c, name, other, st.mean(fitness(c, name)) - st.mean(fitness(c, other))))
    return out


def changed_candidates():
    """Phase 1 candidates whose text differs from the baseline, each compared with it."""
    kinds = {(id(c), name): kind for c, name, kind in crossovers()}
    out = []
    for c in phase_one():
        for name in c["arms"]:
            if name == "baseline" or "baseline" not in c["arms"]:
                continue
            if kinds.get((id(c), name)) == "copy of the baseline" or not comparable(c, name, "baseline"):
                continue
            out.append((c, name, check_promotion(fitness(c, name), fitness(c, "baseline"), threshold(c))))
    return out


def promotions():
    for c in CYCLES:
        if c["winner"]:
            yield c, c["winner"], check_promotion(fitness(c, c["winner"]), fitness(c, "baseline"), threshold(c))


def after_promotion():
    """Promoted text measured again, as baseline or as a baseline copy, in the next logged cycle."""
    for c, name, _ in promotions():
        later = [d for d in CYCLES if d["agent"] == c["agent"] and d["started"] > c["started"]
                 and (d["baseline_hash"] or "").startswith(text_hash(name)) and not is_flat(d)]
        if not later:
            continue
        d = later[0]
        mix = Counter(run[0] for run in c["arms"][name]["runs"])
        same = [a for a in d["arms"] if (a == "baseline" or text_hash(a) == text_hash(name))
                and Counter(run[0] for run in d["arms"][a]["runs"]) == mix]
        yield c, name, d, {a: st.mean(fitness(d, a)) for a in same}


def stored_baseline_placebos():
    """Phase 2 copies of the baseline compared with the stored calibration."""
    for c, name, kind in crossovers():
        if c["phase"] == 2 and kind == "copy of the baseline":
            used = {run[0] for run in c["arms"][name]["runs"]}
            base = [r[1] for r in c["stored_baseline"]["runs"] if r[0] in used]
            yield c, name, check_promotion(fitness(c, name), base, 0.02), c["stored_baseline"]["placeholder_quality_runs"]


def sections(name):
    """Split a preserved prompt into its level-2 sections."""
    text = (EVIDENCE / f"{name}-prompt.md").read_text()
    parts = re.split(r"(?m)^(?=## )", text)[1:]
    return [SkillSection(p.splitlines()[0], 2, p.strip()) for p in parts]


def swap_outcomes():
    """Run the archived crossover on the featured parents for every possible pair of sections."""
    texts = {n: [s.content for s in sections(n)] for n in ("baseline", "exploit", "contrast")}
    a, b = sections("exploit"), sections("contrast")
    out = {}
    for swap in itertools.combinations(range(len(a)), 2):
        result = [s.content for s in crossover(a, b, list(swap))]
        out[swap] = next((n for n, t in texts.items() if t == result), "combined")
    return out


def runs_needed(pairs, effect):
    """Runs per arm for 80% power, one-sided 5%, scaled from the spread of identical pairs."""
    per_run = st.mean(d * d * len(c["arms"][a]["runs"]) / 2 for c, a, _, d in pairs)
    return math.ceil(2 * per_run * ((1.6449 + 0.8416) / effect) ** 2)


def main():
    for phase in (1, 2):
        cs = [c for c in CYCLES if c["phase"] == phase]
        print(f"Phase {phase}: {len(cs)} cycles with runs, {sum(c['completed'] for c in cs)} completed,"
              f" {len({c['agent'] for c in cs})} agents,"
              f" {sum(len(a['runs']) for c in cs for a in c['arms'].values())} runs,"
              f" {sum(bool(c['winner']) for c in cs)} winners")

    kinds = list(crossovers())
    print("\nCrossovers:", len(kinds), dict(Counter(k for _, _, k in kinds)))
    print("  runs spent on copies:", sum(len(c["arms"][n]["runs"]) for c, n, k in kinds if k != "new text"))
    outcomes = swap_outcomes()
    print("  featured parents, all 15 swaps:", dict(Counter(outcomes.values())), " recorded swap (1, 5):", outcomes[1, 5])

    print("\nPromotions")
    for c, name, r in promotions():
        t = twin(c, name)
        extra = ""
        if t:
            rt = check_promotion(fitness(c, t), fitness(c, "baseline"), threshold(c))
            extra = f" | twin {t} delta {rt['delta']:+.4f} p {rt['p_value']:.4f}"
        print(f"  {c['agent']:15} {name:17} n {r['n_variant']} delta {r['delta']:+.4f} p {r['p_value']:.4f}"
              f" later gate {r['promoted']}{extra}")
    print("\nPromoted text measured again on the same benchmarks")
    for c, name, d, means in after_promotion():
        print(f"  {c['agent']:15} before {st.mean(fitness(c, 'baseline')):.4f} at promotion {st.mean(fitness(c, name)):.4f}"
              f" on {d['started'][:10]}:", {k: round(v, 4) for k, v in means.items()})

    pairs = identical_pairs()
    diffs = [d for *_, d in pairs]
    big = sum(abs(d) > 0.02 for d in diffs)
    changed = changed_candidates()
    deltas = [r["delta"] for *_, r in changed]
    print(f"\nIdentical-text pairs, same cycle: {len(pairs)}; rms difference {math.sqrt(st.mean(d * d for d in diffs)):.4f};"
          f" beyond 0.02 either way {big}; range {min(diffs):+.4f} to {max(diffs):+.4f}")
    print(f"Changed candidates vs baseline: {len(changed)}; mean {st.mean(deltas):+.4f};"
          f" rms {math.sqrt(st.mean(d * d for d in deltas)):.4f};"
          f" beyond 0.02 either way {sum(abs(d) > 0.02 for d in deltas)}; pass later gate {sum(r['promoted'] for *_, r in changed)}")
    early = lambda c: c["started"] < "2026-03-16"
    rms = lambda xs: math.sqrt(st.mean(x * x for x in xs))
    same, diff = [d for c, _, _, d in pairs if early(c)], [r["delta"] for c, _, r in changed if early(c)]
    print(f"  March 14 and 15 only: {len(same)} identical pairs rms {rms(same):.4f};"
          f" {len(diff)} changed candidates rms {rms(diff):.4f}")
    for effect in (0.02, 0.05, 0.10):
        print(f"  runs per arm to detect {effect:.2f}: {runs_needed(pairs, effect)}")

    print("\nPhase 2 baseline copies vs stored baseline")
    for c, name, r, missing in stored_baseline_placebos():
        print(f"  {c['started']} {c['model_target']} {name} n {r['n_variant']}/{r['n_baseline']} delta {r['delta']:+.4f}"
              f" p {r['p_value']:.4f} pass {r['promoted']} placeholder baseline runs {missing}")

    flat = [c for c in CYCLES if is_flat(c)]
    dead = [c for c in flat if "max_output_tokens" in c]
    count = lambda cs: sum(len(a["runs"]) for c in cs for a in c["arms"].values())
    print(f"\nFlat cycles: {len(flat)} with {count(flat)} runs; confirmed outages: {len(dead)} with {count(dead)} runs")
    for c in dead:
        scores = [s for a in c["arms"] for s in fitness(c, a)]
        print(f"  {c['started']} {c['agent']:16} fitness {min(scores)} to {max(scores)} max tokens {c['max_output_tokens']} quality {c['quality_scores']}")


if __name__ == "__main__":
    main()
