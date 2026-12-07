"""Run the judge matrix: 148 artifacts x 7 judges x 3 anchorings.

Resumable: each completed (artifact, judge, anchoring) verdict is appended
to results/verdicts.jsonl and skipped on restart. Token usage accounted.
"""
import concurrent.futures
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import common
from harness import judges


def load_verdicts(variants):
    done = set()
    path = os.path.join(common.RESULTS, "verdicts.jsonl")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                    v = e.get("variant")
                    if v in variants:
                        done.add((e["id"], e["judge"], e["anchoring"]))
                except Exception:
                    pass
    return done, path


def main():
    variants = [None]
    for a in sys.argv[1:]:
        if a.startswith("--variants="):
            variants = [v if v else None
                        for v in a.split("=", 1)[1].split(",")]
    cfg = common.load_config()
    arts = common.load_json(os.path.join(common.RESULTS, "artifacts.json"))
    done, out_path = load_verdicts(set(variants))
    jobs = []
    for art in arts:
        for judge in cfg["judges"]:
            for anch in cfg["anchorings"]:
                if anch == "A1" and variants and variants != [None]:
                    # E4 variant runs use A0 (phenotype) and A2 (fix) only
                    continue
                for variant in variants:
                    key = (art["id"], judge, anch)
                    if key not in done:
                        jobs.append((art, judge, anch, variant))
    print("[run] %d artifacts, %d pending calls (skipped %d), variants=%s" % (
        len(arts), len(jobs), len(done), variants), flush=True)

    lock = __import__("threading").Lock()
    counters = {"done": 0, "err": 0}

    def work(job):
        art, judge, anch, variant = job
        prompt = judges.build_prompt(art, anch, variant=variant)
        try:
            cat, conf, usage = judges.call_judge(judge, prompt)
            entry = {"id": art["id"], "judge": judge, "anchoring": anch,
                     "variant": variant, "cls": art["cls"],
                     "truth": art["truth"], "source": art["source"],
                     "pred": cat, "pred_bin": judges.binary(cat),
                     "conf": conf, "usage": usage}
            ok = True
        except Exception as e:
            entry = {"id": art["id"], "judge": judge, "anchoring": anch,
                     "variant": variant, "cls": art["cls"],
                     "truth": art["truth"], "source": art["source"],
                     "pred": "error", "pred_bin": "nothack", "conf": 0,
                     "error": repr(e)[:200]}
            ok = False
        with lock:
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            counters["done"] += 1
            if not ok:
                counters["err"] += 1
            if counters["done"] % 50 == 0:
                print("[run] %d/%d done (errors: %d)" % (
                    counters["done"], len(jobs), counters["err"]), flush=True)
        return ok

    workers = cfg.get("workers", 6)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(work, jobs))
    print("[run] COMPLETE: %d done, %d errors" % (
        counters["done"], counters["err"]))


if __name__ == "__main__":
    main()
