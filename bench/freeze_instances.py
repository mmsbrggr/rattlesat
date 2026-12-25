#!/usr/bin/env python3
"""Turns the candidates of select_instances.py into instances.csv, with checksums and sizes.

    bench/select_instances.py > bench/work/candidates.csv
    bench/freeze_instances.py --probe    # times the smoke pool, and keeps the quick ones
    bench/freeze_instances.py            # leaves the smoke pool out
"""
import argparse, csv

import bench

FIELDS = ["set", "stratum", "name", "family", "result", "source", "sha256", "variables", "clauses"]
EDGE = {"no-variables": "sat", "empty-clause": "unsat", "opposite-units": "unsat", "unused-variables": "sat",
        "tautology-and-duplicates": "sat", "odd-line-breaks": "sat", "all-pairs": "unsat", "pigeons-8-in-7": "unsat",
        "merged-inputs-50": "unsat"}
SMOKE_LIMIT, SMOKE_COUNT = 3.0, 22


def header(path):
    for line in open(path):
        if line.startswith("p cnf"):
            return line.split()[2:4]


def frozen(rows):
    for row, digest in zip(rows, bench.fetch(rows)):
        variables, clauses = header(bench.cnf_path(row))
        yield dict(row, sha256=digest, variables=variables, clauses=clauses)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe", action="store_true", help="time the smoke pool")
    options = parser.parse_args()
    bench.need("bench/select_instances.py > bench/work/candidates.csv", bench.WORK / "candidates.csv")
    candidates = list(csv.DictReader(open(bench.WORK / "candidates.csv")))
    edge = [{"set": "smoke", "stratum": "edge", "name": n, "family": "edge-case", "result": r, "source": "local"}
            for n, r in EDGE.items()]
    known = [{"set": c["set"], "stratum": c["stratum"], "name": f"{c['family']}-{c['gbd_hash'][:8]}", "family": c["family"],
              "result": c["result"], "source": c["gbd_hash"]} for c in candidates]
    pool = [dict(r, set="smoke") for r in known if r["set"] == "smoke-pool"]
    bench.fetch(pool)
    quick = []
    if options.probe:
        bench.stop_if_busy()
        for row in pool:
            runs = [bench.run_one(s, row, 1, int(SMOKE_LIMIT) + 1, 8) for s in bench.CONFIG["baseline"]]
            slowest = max(float(r["cpu_s"]) for r in runs)
            if all(r["status"] == row["result"] for r in runs) and slowest <= SMOKE_LIMIT:
                quick.append((slowest, row))
        # The slower half of the quick ones says more than instances that take no time at all.
        quick = [row for _, row in sorted(quick, key=lambda q: -q[0])[:SMOKE_COUNT]]
    rows = edge + sorted(quick, key=lambda r: r["name"]) + [r for s in ("dev", "heldout") for r in known if r["set"] == s]
    with open(bench.HERE / "instances.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(frozen(rows))
    print(f"{len(rows)} instances, {len(quick)} of them from the smoke pool")


if __name__ == "__main__":
    main()
