#!/usr/bin/env python3
"""Compares builds of //solver/try on the development instances and on renumbered copies of them.

    bench/compare.py before after                  # at most 600 million steps for each run
    bench/compare.py --seconds 60 before after     # CPU seconds instead of steps
    bench/compare.py --only miter before after     # only instances with this in their name

It takes the 29 instances that MiniSat, CaDiCaL or Kissat solved in 300 s. A copy has its variables renamed, some of
them negated, and its clauses and their literals shuffled. It is just as hard in principle, so the copies show how much
is luck.

The number of steps doesn't depend on what else the machine does, but it says nothing about how long a step takes. A
later version also stops at four times the steps that the first one needed, which is shown as >. With --seconds, the
versions take turns on each formula, so other work slows them all.

The last lines compare each version with the first: what it solves, and how many times the steps or seconds it needs in
the geometric mean, with a range of two standard errors. If 1 is in the range, the difference may be luck. A run
without an answer counts as its limit. The exit status is 1 if an answer is wrong.
"""
import argparse, concurrent.futures, csv, math, os, pathlib, random, re, resource, signal, statistics, subprocess, sys
import tempfile, time

import bench

BASELINE = bench.HERE / "results/2026-12-24-baseline.csv"
MEMORY = 8 << 30  # Bytes for each run.
LONGEST = 3600  # CPU seconds for a run with a limit on the steps, in case it hangs.


def renumbered(text, seed):
    """The same formula in another form, or as it is for seed 0."""
    if seed == 0:
        return text
    rng = random.Random(seed)
    header, *lines = [line for line in text.split("\n") if line and line[0] not in "c%"]
    variables = int(header.split()[2])
    names = [name * rng.choice((1, -1)) for name in rng.sample(range(1, variables + 1), variables)]
    clauses, clause = [], []
    for x in map(int, " ".join(lines).split()):
        if x == 0:
            rng.shuffle(clause)
            clauses.append(" ".join(map(str, clause + [0])))
            clause = []
        else:
            clause.append(names[abs(x) - 1] * (1 if x > 0 else -1))
    rng.shuffle(clauses)
    return "\n".join([f"p cnf {variables} {len(clauses)}"] + clauses) + "\n"


def run(binary, cnf, work, seconds, threads=1):
    """The status, the million steps and the CPU or wall seconds."""
    def limit():
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        if threads <= 1:
            resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 2))

    if threads > 1:
        command = [binary, str(seconds), "0", str(threads)]
    else:
        # The first argument is a limit that goes by the clock, which shouldn't matter here.
        command = [binary, str(100 * seconds)] + ([str(work)] if work else [])
    with open(cnf, "rb") as given, tempfile.TemporaryFile("w+") as notes:
        started = time.monotonic()
        process = subprocess.Popen(command, stdin=given, stdout=subprocess.DEVNULL, stderr=notes,
                                   preexec_fn=limit, start_new_session=(threads > 1))
        if threads > 1:
            try:
                process.wait(timeout=seconds)
                elapsed = time.monotonic() - started
                status = {10: "sat", 20: "unsat", 0: "-"}.get(process.returncode, f"exit {process.returncode}")
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                elapsed = float(seconds)
                status = "-"
            return status, 0, elapsed
        _, code, usage = os.wait4(process.pid, 0)
        process.returncode = os.waitstatus_to_exitcode(code)
        notes.seek(0)
        steps = re.findall(r" work (\d+)", notes.read())
    status = {10: "sat", 20: "unsat", 0: "-", -signal.SIGXCPU: "-"}.get(process.returncode, f"exit {process.returncode}")
    return status, int(steps[-1]) / 1e6 if steps else 0, usage.ru_utime + usage.ru_stime


def compared(binaries, row, copy, work, seconds, threads=1, repeats=1):
    """What each version did on this formula: the status, how much it needed or its limit, and the text for the table."""
    most = work or seconds
    limit = most
    samples = [[] for _ in binaries]
    with tempfile.NamedTemporaryFile("w", suffix=".cnf") as cnf:
        cnf.write(renumbered(bench.cnf_path(row).read_text(), copy))
        cnf.flush()
        for _ in range(repeats):
            for index, binary in enumerate(binaries):
                status, steps, secs = run(binary, cnf.name, limit if work else None, seconds or LONGEST, threads)
                if status == row["result"]:
                    samples[index].append((status, steps if work else secs,
                                           f"{steps:.1f} / {secs:.1f}" if work else f"{secs:.1f}"))
                elif status in ("sat", "unsat"):
                    samples[index].append(("WRONG", limit, "WRONG"))
                else:
                    samples[index].append((status, limit, f">{limit}" if status == "-" and limit < most else status))
                if work and repeats == 1 and index == 0 and status == row["result"]:
                    limit = min(work, max(60, math.ceil(4 * steps)))
    results = []
    for runs in samples:
        if any(status == "WRONG" for status, _, _ in runs):
            results.append(("WRONG", limit, "WRONG"))
        elif len(runs) == 1:
            results.append(runs[0])
        else:
            ordered = sorted(runs, key=lambda r: (not solved(r), r[1]))
            results.append(ordered[len(ordered) // 2])
    return results


def solved(result):
    return result[0] in ("sat", "unsat")


def solved_in(results):
    return sum(map(solved, results))


def summary(first, other):
    """How a version compares with the first one, from what `compared` says about each formula."""
    pairs = list(zip(first, other))
    text = (f"+{sum(solved(b) and not solved(a) for a, b in pairs)} "
            f"-{sum(solved(a) and not solved(b) for a, b in pairs)}")
    # The 1 keeps tiny runs from counting as much as long ones.
    logs = [math.log((b[1] + 1) / (a[1] + 1)) for a, b in pairs if (solved(a) or solved(b)) and max(a[1], b[1]) > 1]
    if len(logs) < 2:
        return text
    mean, off = statistics.mean(logs), 2 * statistics.stdev(logs) / math.sqrt(len(logs))
    return f"{text}, {math.exp(mean):.2f} times ({math.exp(mean - off):.2f} to {math.exp(mean + off):.2f}) on {len(logs)}"


def load_rows(csv_path, only, result_filter):
    """Loads benchmark rows from `csv_path`, or from the 29 baseline-solved dev instances by default."""
    if csv_path:
        with open(csv_path) as file:
            rows = list(csv.DictReader(file))
        rows = [r for r in rows if only in r["name"]]
    else:
        with open(BASELINE) as file:
            names = {r["name"] for r in csv.DictReader(file) if r["status"] in ("sat", "unsat") and only in r["name"]}
        rows = [r for r in bench.instances(["dev"], bench.HERE / "instances.csv") if r["name"] in names]
    if result_filter:
        rows = [r for r in rows if r.get("result") == result_filter]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("binaries", nargs="+", type=pathlib.Path, help="builds of //solver/try, the first one is the base")
    limit = parser.add_mutually_exclusive_group()
    limit.add_argument("--work", type=int, default=600, help="million steps for each run")
    limit.add_argument("--seconds", type=int, help="CPU seconds (or wall seconds with --threads > 1) for each run")
    parser.add_argument("--copies", type=int, default=3, help="renumbered copies of each instance, besides itself")
    parser.add_argument("--seeds", help="comma-separated seeds instead of 0..copies (e.g. 31,32,33,34)")
    parser.add_argument("--csv", type=pathlib.Path, help="instance list CSV instead of the 29 dev instances")
    parser.add_argument("--result", choices=("sat", "unsat"), help="filter instances by expected result")
    parser.add_argument("--threads", type=int, default=1, help="threads per solver run (>1 measures wall time)")
    parser.add_argument("--repeats", type=int, default=1, help="interleaved runs per formula, taking the median")
    parser.add_argument("--only", default="", help="take the instances with this text in their name")
    parser.add_argument("--jobs", type=int, help="formulas at the same time (defaults to 1 with --threads > 1, else 3)")
    options = parser.parse_args()
    if options.threads > 1 and not options.seconds:
        parser.error("--threads > 1 requires --seconds")
    jobs = options.jobs if options.jobs is not None else (1 if options.threads > 1 else 3)
    work = None if options.seconds else options.work
    seeds = [int(s) for s in options.seeds.split(",")] if options.seeds else list(range(options.copies + 1))
    rows = load_rows(options.csv, options.only, options.result)
    if not rows:
        parser.error(f"none of the instances matches the selection")
    bench.need("bazel build //solver/try", *options.binaries)
    bench.need("bench/bench.py fetch --set dev", *map(bench.cnf_path, rows))

    binaries = [path.resolve() for path in options.binaries]
    formulas = [(row, seed) for seed in seeds for row in rows]
    results = []
    label = "wall seconds" if options.threads > 1 else ("million steps / CPU seconds" if work else "CPU seconds")
    print(f"{label:44}" + "".join(f"{p.name[:18]:>20}" for p in options.binaries))
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        for (row, seed), result in zip(
            formulas,
            pool.map(lambda f: compared(binaries, *f, work, options.seconds, options.threads, options.repeats), formulas),
        ):
            results.append(result)
            name = row["name"][:34] + (f", copy {seed}" if seed else "")
            print(f"{name:44}" + "".join(f"{text:>20}" for _, _, text in result), flush=True)
    first, *others = zip(*results)
    print(f"{options.binaries[0].name}: {solved_in(first)} of {len(first)} solved")
    for path, column in zip(options.binaries[1:], others):
        print(f"{path.name}: {solved_in(column)} of {len(column)} solved, {summary(first, column)}")
    sys.exit(any(status == "WRONG" for result in results for status, _, _ in result))


if __name__ == "__main__":
    main()
