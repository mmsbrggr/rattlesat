#!/usr/bin/env python3
"""Counts how many development instances each test binary solves, to compare versions quickly.

    bench/solve.py --seconds 60 --jobs 3 BINARY..
    bench/solve.py --work 500 BINARY..                # up to 500 M steps, whatever else the machine does

Each BINARY is a build of //solver/try. It leaves out the instances that no baseline solver solved in 300 s, and
checks each answer against the known one. The seconds are CPU time, which still grows if the machine is busy. So
the times are best for comparing versions that ran in the same way.
"""

import argparse
import concurrent.futures
import csv
import os
import pathlib
import re
import resource
import signal
import subprocess
import tempfile

import bench

HERE = pathlib.Path(__file__).resolve().parent
BASELINE = HERE / "results" / "2026-12-24-baseline.csv"
MEMORY = 8 << 30  # Bytes for each run.


def run(binary, cnf, seconds, work):
    """The status, the CPU seconds (or millions of steps, if they are limited), and the conflicts if it says them."""
    def limit():
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 2))
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))

    # The solver's own limit goes by the clock, so it only matters here if it gets very little of the machine.
    command = ["nice", "-n", "10", binary, str(10 * seconds)] + ([str(work)] if work else [])
    with open(cnf, "rb") as given, tempfile.TemporaryFile("w+") as notes:
        process = subprocess.Popen(command, stdin=given, stdout=subprocess.DEVNULL, stderr=notes, preexec_fn=limit)
        _, code, usage = os.wait4(process.pid, 0)
        process.returncode = os.waitstatus_to_exitcode(code)
        notes.seek(0)
        text = notes.read()
    status = {10: "sat", 20: "unsat", 0: "-", -signal.SIGXCPU: "-"}.get(process.returncode, f"exit {process.returncode}")
    conflicts = re.findall(r"^c conflicts (\d+)", text, re.M)
    took = usage.ru_utime + usage.ru_stime
    if work:
        steps = re.findall(r" work (\d+)", text)
        took = int(steps[-1]) / 1e6 if steps else 0
    return status, took, int(conflicts[-1]) if conflicts else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("binaries", nargs="+", type=pathlib.Path)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--work", type=int, help="limit in millions of steps, which are then shown for seconds")
    parser.add_argument("--jobs", type=int, default=3)
    options = parser.parse_args()
    limit = options.work or options.seconds
    if options.work:
        options.seconds = 3600
    known, times = {}, {}
    for row in csv.DictReader(open(BASELINE)):
        if row["set"] == "dev" and row["status"] in ("sat", "unsat"):
            known[row["name"]] = row["status"]
            times.setdefault(row["name"], {})[row["solver"]] = float(row["cpu_s"])
    rows = [r for r in csv.DictReader(open(HERE / "instances.csv")) if r["name"] in known]
    bench.need("bazel build //solver/try", *options.binaries)
    bench.need("bench/bench.py fetch --set dev", *map(bench.cnf_path, rows))
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        waiting = {(r["name"], b): pool.submit(run, b.resolve(), HERE / "work" / "cnf" / f"{r['source']}.cnf", options.seconds, options.work)
                   for r in rows for b in options.binaries}
        others = ["minisat", "cadical", "kissat"]
        print(f"{'seconds, or k conflicts if unsolved':36}" + "".join(f"{o:>9}" for o in others)
              + "".join(f"{b.name[:12]:>13}" for b in options.binaries))
        solved = {b: [] for b in options.binaries}
        for row in rows:
            name = row["name"]
            line = f"{name[:35]:36}" + "".join(f"{times[name].get(o, 999):9.1f}" for o in others)
            for binary in options.binaries:
                status, took, conflicts = waiting[name, binary].result()
                if status == known[name]:
                    solved[binary].append(took)
                    line += f"{took:13.1f}"
                else:
                    line += (f"{conflicts // 1000:11}k-" if conflicts else f"{status:>13}") if status == "-" else f"{'WRONG ' * (status in ('sat', 'unsat')) + status:>13}"
            print(line, flush=True)
    count = len(rows)
    for other in others if not options.work else []:
        t = [times[r["name"]][other] for r in rows if times[r["name"]].get(other, 999) <= options.seconds]
        print(f"{other:12} solved {len(t)}/{count}, PAR-2 {(sum(t) + 2 * options.seconds * (count - len(t))) / count:.1f}")
    for binary, t in solved.items():
        print(f"{binary.name:12} solved {len(t)}/{count}, PAR-2 {(sum(t) + 2 * limit * (count - len(t))) / count:.1f}")


if __name__ == "__main__":
    main()
