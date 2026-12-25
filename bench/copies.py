#!/usr/bin/env python3
"""Compares RattleSAT with Kissat on the development instances and on renumbered copies of them.

    bench/copies.py --seconds 60 --jobs 5 --copies 2 BINARY
    bench/copies.py --all BINARY                      # also instances that no baseline solved in 300 s

BINARY is a build of //solver/try. A copy has its variables renamed, some of them negated, and its clauses and their
literals shuffled. It is just as hard in principle, so how much the times differ shows how much is luck. Both
solvers take turns and get CPU seconds, so other work on the machine slows both. The instances are those that a
baseline solved in 300 s, and each answer is checked against the known one. With --all, the first answer to one of
the others counts as known.
"""

import argparse
import concurrent.futures
import csv
import os
import pathlib
import random
import resource
import statistics
import subprocess
import tempfile

import bench

HERE = pathlib.Path(__file__).resolve().parent
WORK = HERE / "work"
MEMORY = 8 << 30  # Bytes for each run.


def shuffled(text, seed):
    """The same formula in another form, or as it is for seed 0."""
    if seed == 0:
        return text
    chance = random.Random(seed)
    lines = [line for line in text.split("\n") if line and line[0] not in "c%"]
    variables = int(lines[0].split()[2])
    names = list(range(1, variables + 1))
    chance.shuffle(names)
    names = [name * chance.choice((1, -1)) for name in names]
    clauses = []
    for line in lines[1:]:
        clause = [names[abs(x) - 1] * (1 if x > 0 else -1) for x in map(int, line.split()[:-1])]
        if clause:
            chance.shuffle(clause)
            clauses.append(" ".join(map(str, clause)) + " 0")
    chance.shuffle(clauses)
    return "\n".join([f"p cnf {variables} {len(clauses)}"] + clauses) + "\n"


def run(command, cnf, seconds, known, name):
    """The CPU seconds until the right answer, or `None`."""
    def limit():
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 2))
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))

    with open(cnf, "rb") as given:
        process = subprocess.Popen(["nice", "-n", "10"] + command, stdin=given, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, preexec_fn=limit)
        _, code, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(code)
    answer = {10: "sat", 20: "unsat"}.get(process.returncode)
    if answer not in (None, known.setdefault(name, answer) if answer else None):
        raise SystemExit(f"wrong answer by {command[0]} on {cnf}")
    return usage.ru_utime + usage.ru_stime if answer else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("binary", type=pathlib.Path)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--copies", type=int, default=2)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--only", default="", help="instances whose names start like this")
    options = parser.parse_args()
    with open(HERE / "results" / "2026-12-24-baseline.csv") as rows:
        known = {r["name"]: r["status"] for r in csv.DictReader(rows) if r["set"] == "dev" and r["status"] in ("sat", "unsat")}
    with open(HERE / "instances.csv") as rows:
        sources = {r["name"]: r["source"] for r in csv.DictReader(rows)
                   if r["set"] == "dev" and (options.all or r["name"] in known) and r["name"].startswith(options.only)}
    # The solver's own limit goes by the clock, so it only matters here if it gets very little of the machine.
    solvers = {"kissat": [str(WORK / "solvers/kissat/build/kissat"), "-q"],
               "rattlesat": [str(options.binary.resolve()), str(20 * options.seconds)]}
    forms = range(options.copies + 1)
    bench.need("bazel build //solver/try", options.binary)
    bench.need("bench/bench.py setup", WORK / "solvers/kissat/build/kissat")
    bench.need("bench/bench.py fetch --set dev", *(WORK / "cnf" / f"{source}.cnf" for source in sources.values()))
    with tempfile.TemporaryDirectory(dir=WORK) as folder, concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        for name, source in sources.items():
            text = (WORK / "cnf" / f"{source}.cnf").read_text()
            for form in forms:
                pathlib.Path(folder, f"{name}-{form}.cnf").write_text(shuffled(text, form))
        waiting = {(name, form, solver): pool.submit(run, command, f"{folder}/{name}-{form}.cnf", options.seconds, known, name)
                   for name in sources for form in forms for solver, command in solvers.items()}
        print(f"{'CPU seconds: original, copies':36}" + "".join(f"{solver:>{8 * len(forms) + 3}}" for solver in solvers))
        times = {solver: [] for solver in solvers}
        for name in sources:
            line = f"{name[:35]:36}"
            for solver in solvers:
                took = [waiting[name, form, solver].result() for form in forms]
                times[solver].append(took)
                line += "   " + "".join(f"{'-' if t is None else format(t, '.1f'):>8}" for t in took)
            print(line, flush=True)
    for solver, rows in times.items():
        parts = [[row[form] for row in rows] for form in forms]
        said = [f"{sum(t is not None for t in part)}/{len(part)}, PAR-2 {statistics.mean(2 * options.seconds if t is None else t for t in part):.1f}"
                for part in [sum(parts, [])] + parts]
        print(f"{solver:12} all {said[0]}; original {said[1]}" + "".join(f"; copy {i + 1} {s}" for i, s in enumerate(said[2:])))


if __name__ == "__main__":
    main()
