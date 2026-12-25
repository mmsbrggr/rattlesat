#!/usr/bin/env python3
"""Turns the candidates of select_instances.py into instances.csv, with checksums and sizes.

    select_instances.py > work/candidates.csv
    freeze_instances.py            # the competition instances and the hand-written edge cases
    freeze_instances.py --probe    # also times the smoke pool, and keeps the quick ones
"""
import csv, hashlib, sys

import bench

FIELDS = ["set", "stratum", "name", "family", "result", "source", "sha256", "variables", "clauses"]
EDGE = {"no-variables": "sat", "empty-clause": "unsat", "opposite-units": "unsat", "unused-variables": "sat",
        "tautology-and-duplicates": "sat", "odd-line-breaks": "sat", "all-pairs": "unsat", "pigeons-8-in-7": "unsat"}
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
    candidates = list(csv.DictReader(open(bench.WORK / "candidates.csv")))
    edge = [{"set": "smoke", "stratum": "edge", "name": n, "family": "edge-case", "result": r, "source": "local"}
            for n, r in EDGE.items()]
    known = [{"set": c["set"], "stratum": c["stratum"], "name": f"{c['family']}-{c['gbd_hash'][:8]}", "family": c["family"],
              "result": c["result"], "source": c["gbd_hash"]} for c in candidates]
    pool = [dict(r, set="smoke") for r in known if r["set"] == "smoke-pool"]
    bench.fetch(pool)
    quick = []
    if "--probe" in sys.argv:
        if reason := bench.busy():
            sys.exit(f"refusing to time solvers: {reason}")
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


main()
