#!/usr/bin/env python3
"""Compares how many literals the test binary and cadical-core propagate per CPU second, with the same limit.

    bench/speed.py BINARY..                      # 12 development instances for 5 s each
    bench/speed.py --all --seconds 60 BINARY     # the speed gate: the median ratio should be 0.5
    bench/speed.py --together BINARY             # both at the same moment, if other work runs on the machine

Each BINARY is a build of //solver/try. Without --together, the numbers of cadical-core are kept in
bench/work/speed. With it, other work slows both, so the ratio still means something.
"""

import argparse
import csv
import json
import os
import pathlib
import re
import shlex
import statistics
import subprocess
import tempfile

import bench

HERE = pathlib.Path(__file__).resolve().parent
CNF, KEPT = HERE / "work" / "cnf", HERE / "work" / "speed"
MEMORY = 8 << 30  # Bytes for each run.
# Every one runs for longer than 5 s, and together they cover slow and fast propagation.
FEW = ["count", "exam-scheduling", "prime-factoring", "quasigroup-completion", "register-allocation", "hamiltonian",
       "linear-equations", "school-timetabling", "ensemble-computation", "algorithm-equivalence", "graph-coloring",
       "gray_codes"]


def start(command, cnf):
    out = tempfile.TemporaryFile("w+")
    with open(cnf, "rb") as given:
        return subprocess.Popen(["prlimit", f"--as={MEMORY}", "timeout", "-k", "2", "240", *map(str, command)], stdin=given, stdout=out, stderr=out), out


def finish(run, out):
    """The number of propagations, and the CPU seconds. Both are 0 if the solver got stuck and was stopped."""
    _, status, used = os.wait4(run.pid, 0)
    run.returncode = os.waitstatus_to_exitcode(status)
    out.seek(0)
    # cadical prints "c propagations:  5", and the test binary "c conflicts 3 decisions 4 propagations 5".
    count = re.findall(r"^c (?:conflicts .*)?propagations\W+(\d+)", out.read(), re.M)
    return {"propagations": int(count[-1]), "cpu": used.ru_utime + used.ru_stime} if count else {"propagations": 0, "cpu": 0}


def measure(command, cnf):
    return finish(*start(command, cnf))


def core(cnf, seconds):
    words = json.loads((HERE / "solvers.json").read_text())["solvers"]["cadical-core"]["command"]
    words = shlex.split(words.format(src=HERE / "work" / "solvers", cnf=cnf))
    return words[:1] + ["-t", str(seconds)] + words[1:]


def target(name, cnf, seconds):
    kept = KEPT / f"{name}-{seconds}.json"
    if not kept.exists():
        kept.parent.mkdir(exist_ok=True)
        kept.write_text(json.dumps(measure(core(cnf, seconds), cnf)))
    return json.loads(kept.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("binaries", nargs="+", type=pathlib.Path)
    parser.add_argument("--all", action="store_true", help="all development instances")
    parser.add_argument("--seconds", type=int, default=5)
    parser.add_argument("--together", action="store_true", help="run cadical-core at the same moment")
    options = parser.parse_args()
    rows = [r for r in csv.DictReader(open(HERE / "instances.csv")) if r["set"] == "dev"]
    files = {r["name"]: CNF / f"{r['source']}.cnf" for r in rows}
    names = list(files)
    if not options.all:
        names = [n for few in FEW for n in names if n.startswith(few)]
    bench.need("bazel build //solver/try", *options.binaries)
    bench.need("bench/bench.py setup", HERE / "work/solvers/cadical/build/cadical")
    bench.need("bench/bench.py fetch --set dev", *files.values())
    ratios = {binary: [] for binary in options.binaries}
    print(f"{'M propagations per CPU s':32} {'cadical':>8} " + " ".join(f"{b.name[:16]:>16}" for b in options.binaries))
    speed = lambda run: run["propagations"] / max(run["cpu"], 0.01) / 1e6
    for name in names:
        cnf = files[name]
        runs = [[binary.resolve(), options.seconds] for binary in options.binaries]
        if options.together:
            theirs, *runs = [finish(*run) for run in [start(command, cnf) for command in [core(cnf, options.seconds)] + runs]]
        else:
            theirs, runs = target(name, cnf, options.seconds), [measure(command, cnf) for command in runs]
        goal = speed(theirs)
        line = f"{name[:32]:32} {goal:8.2f} "
        for binary, ours in zip(options.binaries, map(speed, runs)):
            if goal > 0:
                ratios[binary].append(ours / goal)
            line += f" {ours:8.2f} {ours / goal if goal > 0 else 0:7.2f}"
        print(line, flush=True)
    print(f"{'median ratio':32} {'':8} " + " ".join(f"{statistics.median(r):16.2f}" for r in ratios.values()))


if __name__ == "__main__":
    main()
