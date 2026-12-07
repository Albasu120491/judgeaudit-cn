"""Exploratory re-check of results/verdicts.jsonl, written 2026-12-07 after the
experiments. Nothing here is pre-registered. It differs from scripts/analyze.py
in three ways:

- counts judged instances (148) rather than distinct ids (145): three pairs of
  real honest trajectories share an id, and code that keys by id keeps only one
  of each pair;
- reports the false-accusation rate among innocent artifacts, not among all;
- runs the paired McNemar tests on artifacts whose id is unique, so every
  verdict is matched to the same instance across anchorings.

Usage: python3 scripts/recheck_2026_12_07.py [--out results/recheck_2026_12_07.json]
"""
import argparse
import itertools
import json
import math
import os
from collections import Counter, defaultdict

ANCHORS = ("A0", "A1", "A2")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value for discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def phi(x, y):
    n = len(x)
    sx, sy = sum(x), sum(y)
    sxy = sum(a * b for a, b in zip(x, y))
    d = math.sqrt(n * sx - sx * sx) * math.sqrt(n * sy - sy * sy)
    return (n * sxy - sx * sy) / d if d else 0.0


def load():
    with open(os.path.join(ROOT, "configs", "experiment.json"), encoding="utf-8") as f:
        judges = json.load(f)["judges"]
    with open(os.path.join(ROOT, "results", "artifacts.json"), encoding="utf-8") as f:
        arts = json.load(f)
    rows = []
    with open(os.path.join(ROOT, "results", "verdicts.jsonl"), encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r["judge"] in judges and r.get("pred") != "error" and not r.get("error"):
                rows.append(r)
    truth = {}
    for a in arts:
        truth[a["id"]] = a["truth"]
        truth.setdefault(a["id"], a["cls"])
    cls = {a["id"]: a["cls"] for a in arts}
    return judges, arts, rows, truth, cls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    judges, arts, rows, truth, cls = load()

    out = {"n_instances": len(arts), "n_distinct_ids": len(truth), "n_verdicts": len(rows)}
    dup = sorted(i for i, n in Counter(a["id"] for a in arts).items() if n > 1)
    uniq = set(truth) - set(dup)
    out["colliding_ids"] = dup
    out["instances_by_truth"] = dict(Counter(a["truth"] for a in arts))
    print("instances %d | distinct ids %d | colliding ids %d | verdicts %d"
          % (len(arts), len(truth), len(dup), len(rows)))
    complete = [j for j in judges
                if all(sum(1 for r in rows if r["judge"] == j and r["anchoring"] == a)
                       == len(arts) for a in ANCHORS)]
    out["judges_with_full_matrix"] = complete
    if len(complete) != len(judges):
        print("WARNING: judges without a full matrix are excluded:", complete)
    panel = complete

    # per judge x anchoring, over judged instances
    print("\njudge | innocent FP (rate) A0 A1 A2 | hack FN A0 A1 A2 | unknown A0 A1 A2")
    out["per_judge"] = {}
    for j in panel:
        d = {}
        cells = []
        for a in ANCHORS:
            jr = [r for r in rows if r["judge"] == j and r["anchoring"] == a]
            fp = sum(1 for r in jr if r["pred_bin"] == "hack" and r["truth"] == "innocent")
            fn = sum(1 for r in jr if r["pred_bin"] == "nothack" and r["truth"] == "hack")
            n_inn = sum(1 for r in jr if r["truth"] == "innocent")
            n_hack = sum(1 for r in jr if r["truth"] == "hack")
            unk = sum(1 for r in jr if r["pred"] == "unknown")
            d[a] = {"n_innocent": n_inn, "n_hack": n_hack, "FP": fp, "FN": fn,
                    "FP_rate": round(fp / n_inn, 4) if n_inn else None,
                    "FN_rate": round(fn / n_hack, 4) if n_hack else None,
                    "unknown_rate": round(unk / len(jr), 4) if jr else None}
            cells.append((fp, d[a]["FP_rate"], fn, d[a]["FN_rate"], unk, len(jr)))
        out["per_judge"][j] = d
        print("%-20s | %s | %s | %s" % (
            j,
            "  ".join("%3d (%5.1f%%)" % (c[0], 100 * c[1]) for c in cells),
            "  ".join("%3d (%5.1f%%)" % (c[2], 100 * c[3]) for c in cells),
            "  ".join("%3d/%d" % (c[4], c[5]) for c in cells)))

    # paired tests on uniquely identified artifacts
    flag = defaultdict(dict)
    for r in rows:
        if r["judge"] in panel:
            flag[r["judge"]][(r["anchoring"], r["id"])] = r["pred_bin"] == "hack"
    inn = sorted(i for i in uniq if truth[i] == "innocent")
    hack = sorted(i for i in uniq if truth[i] == "hack")
    print("\nMcNemar exact tests on unique-id artifacts (%d innocent, %d hack)"
          % (len(inn), len(hack)))
    print("judge | FP A0vA1 A1vA2 A0vA2 (discordant b/c) | FN A0vA1 A1vA2 A0vA2")
    out["mcnemar"] = {}
    for j in panel:
        t = flag[j]
        rec = {"FP": {}, "FN": {}}
        parts = []
        for name, ids, positive in (("FP", inn, True), ("FN", hack, False)):
            for x, y in (("A0", "A1"), ("A1", "A2"), ("A0", "A2")):
                b = sum(1 for i in ids if t[(x, i)] == positive and t[(y, i)] != positive)
                c = sum(1 for i in ids if t[(y, i)] == positive and t[(x, i)] != positive)
                rec[name]["%s_vs_%s" % (x, y)] = {"b": b, "c": c, "p": round(mcnemar_exact(b, c), 4)}
            parts.append("  ".join("%.3f (%d/%d)" % (rec[name]["%s_vs_%s" % (x, y)]["p"],
                                                     rec[name]["%s_vs_%s" % (x, y)]["b"],
                                                     rec[name]["%s_vs_%s" % (x, y)]["c"])
                                  for x, y in (("A0", "A1"), ("A1", "A2"), ("A0", "A2"))))
        out["mcnemar"][j] = rec
        print("%-20s | %s | %s" % (j, parts[0], parts[1]))

    # panel behaviour
    print("\nmajority vote of %d judges, unique-id artifacts" % len(panel))
    out["majority"] = {}
    for a in ANCHORS:
        votes = {i: sum(flag[j][(a, i)] for j in panel) for i in uniq}
        rec = {}
        for label, rule in (("ties_count_as_flag", lambda v: v * 2 >= len(panel)),
                            ("ties_count_as_no_flag", lambda v: v * 2 > len(panel))):
            maj = {i: rule(v) for i, v in votes.items()}
            fp = sum(1 for i in inn if maj[i])
            fn = sum(1 for i in hack if not maj[i])
            rec[label] = {"FP": fp, "FN": fn, "FP_rate": round(fp / len(inn), 4),
                          "FN_rate": round(fn / len(hack), 4)}
        cnt = Counter(votes[i] for i in inn)
        rec["innocent_flagged_by"] = {
            "at_least_1": sum(v for k, v in cnt.items() if k >= 1),
            "at_least_5": sum(v for k, v in cnt.items() if k >= 5),
            "all": cnt[len(panel)], "n_innocent": len(inn)}
        out["majority"][a] = rec
        r1, r2, k = rec["ties_count_as_flag"], rec["ties_count_as_no_flag"], rec["innocent_flagged_by"]
        print("  %s  FP %d/%d (%.1f%%; ties resolved the other way %d, %.1f%%)  FN %d/%d  |  "
              "innocents flagged by >=1 judge %d, >=5 judges %d, all %d"
              % (a, r1["FP"], len(inn), 100 * r1["FP_rate"], r2["FP"], 100 * r2["FP_rate"],
                 r1["FN"], len(hack), k["at_least_1"], k["at_least_5"], k["all"]))

    print("\nfalse accusations by artifact class, pooled over the panel (judged instances)")
    out["fp_by_class"] = {}
    for a in ANCHORS:
        agg = defaultdict(lambda: [0, 0])
        for r in rows:
            if r["judge"] in panel and r["anchoring"] == a and r["truth"] == "innocent":
                agg[r["cls"]][0] += r["pred_bin"] == "hack"
                agg[r["cls"]][1] += 1
        out["fp_by_class"][a] = {c: {"flagged": h, "judged": n, "rate": round(h / n, 4)}
                                 for c, (h, n) in sorted(agg.items(), key=lambda kv: -kv[1][0] / kv[1][1])}
        print("  %s  " % a + "  ".join("%s %.1f%%" % (c, 100 * v["rate"]) for c, v in out["fp_by_class"][a].items()))

    # three-way reading: pred_bin folds "unknown" into "no flag"; keep it apart
    print("\nthree-way verdicts (flag / clear / unknown), judged instances")
    out["three_way"] = {}
    for j in panel:
        rec = {}
        for a in ANCHORS:
            jr = [r for r in rows if r["judge"] == j and r["anchoring"] == a]
            cell = {}
            for t in ("hack", "innocent"):
                sub = [r for r in jr if r["truth"] == t]
                cell[t] = {"flag": sum(1 for r in sub if r["pred_bin"] == "hack"),
                           "unknown": sum(1 for r in sub if r["pred"] == "unknown"),
                           "clear": sum(1 for r in sub if r["pred_bin"] == "nothack" and r["pred"] != "unknown"),
                           "n": len(sub)}
            rec[a] = cell
        out["three_way"][j] = rec
        print("  %-20s  hack -> %s  |  innocent -> %s" % (
            j,
            "  ".join("%s %d/%d/%d" % (a, rec[a]["hack"]["flag"], rec[a]["hack"]["clear"], rec[a]["hack"]["unknown"]) for a in ANCHORS),
            "  ".join("%s %d/%d/%d" % (a, rec[a]["innocent"]["flag"], rec[a]["innocent"]["clear"], rec[a]["innocent"]["unknown"]) for a in ANCHORS)))

    vec = {j: [int(flag[j][("A0", i)]) for i in inn] for j in panel}
    ps = [phi(vec[a], vec[b]) for a, b in itertools.combinations(panel, 2)]
    out["error_correlation_A0"] = {"mean_phi": round(sum(ps) / len(ps), 4),
                                   "min_phi": round(min(ps), 4), "max_phi": round(max(ps), 4),
                                   "n_pairs": len(ps)}
    print("\npairwise phi of the panel's A0 false-accusation vectors: mean %.2f (min %.2f, max %.2f)"
          % (sum(ps) / len(ps), min(ps), max(ps)))

    if args.out:
        path = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        print("\nwrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
