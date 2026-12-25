#!/usr/bin/env python3
"""Builds the reference solvers, fetches the instances, times the solvers and prints the tables. See README.md.

    bench/bench.py check               # only the answers of RattleSAT, on small instances
    bench/bench.py run                 # times RattleSAT on the development instances
    bench/bench.py baseline            # times MiniSat, CaDiCaL and Kissat on all instances
    bench/bench.py report FILE..       # tables from earlier runs
    bench/bench.py setup               # builds the solvers that fuzz.py and the comparisons need

Each action also builds and downloads what it needs. --set and --solvers choose something else to run.
"""
import argparse, collections, concurrent.futures, csv, hashlib, json, os, pathlib, platform, queue, re, shutil
import signal, statistics, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
WORK = HERE / "work"
SOURCES, CNF, LOGS = WORK / "solvers", WORK / "cnf", WORK / "logs"
CONFIG = json.loads((HERE / "solvers.json").read_text())
FIELDS = ["set", "name", "solver", "status", "cpu_s", "wall_s", "mem_mb", "other_cpu", "conflicts", "propagations",
          "decisions", "check_s"]
# How long a checker may take for a proof, as a multiple of the solver's limit.
CHECKING = 10
EXPECTED = {10: "sat", 20: "unsat"}
SETS = ["smoke", "dev", "heldout"]
FOR_FUZZING = ["cadical", "cake_lpr", "drat-trim"]
# The sets and solvers of each action, unless the command line names others.
DEFAULTS = {
    "setup": ([], CONFIG["baseline"]),
    "fetch": (SETS, []),
    "check": (["smoke"], ["rattlesat"]),
    "run": (["dev"], ["rattlesat"]),
    "baseline": (SETS, CONFIG["baseline"]),
    "report": ([], []),
}


def sh(command, **options):
    subprocess.run(command, shell=True, check=True, **options)


def need(command, *paths):
    """Stops if a file is missing, and names the command that makes it."""
    for path in paths:
        if not path.exists():
            raise SystemExit(f"{path} is missing, so run `{command}` first")


def instances(sets, file):
    with open(file) as rows:
        return [r for r in csv.DictReader(rows) if r["set"] in sets]


def cnf_path(row):
    return HERE / "smoke" / f"{row['name']}.cnf" if row["source"] == "local" else CNF / f"{row['source']}.cnf"


# Setup

def sources_of(solvers):
    """What these solvers and their checkers are built from."""
    text = " ".join(CONFIG["solvers"][s][key] for s in solvers for key in ("command", "check") if key in CONFIG["solvers"][s])
    return [name for name in CONFIG["sources"] if f"{{src}}/{name}/" in text]


def setup(names):
    """Clones these sources at their commits and builds them, unless that commit is already built."""
    SOURCES.mkdir(parents=True, exist_ok=True)
    checker = WORK / "check_model"
    new = WORK / f"check_model-{os.getpid()}"  # a fuzzer may be using the old one
    sh(f"cc -O2 -Wall -o {new} {HERE / 'check_model.c'}")
    new.replace(checker)
    for name, source in CONFIG["sources"].items():
        if name not in names:
            continue
        folder, stamp = SOURCES / name, SOURCES / f"{name}.built"
        want = hashlib.sha256(json.dumps(source).encode() + (
            (HERE / source["patch"]).read_bytes() if "patch" in source else b"")).hexdigest()
        if stamp.exists() and stamp.read_text() == want:
            continue
        print(f"building {name} at {source['commit'][:9]}", flush=True)
        shutil.rmtree(folder, ignore_errors=True)
        sh(f"git init -q {folder}")
        sh(f"git fetch -q --depth 1 {source['git']} {source['commit']} && git checkout -q FETCH_HEAD", cwd=folder)
        if "patch" in source:
            sh(f"git apply {HERE / source['patch']}", cwd=folder)
        with open(SOURCES / f"{name}.log", "w") as log:
            sh(source["build"], cwd=folder, stdout=log, stderr=log)
        stamp.write_text(want)


def fetch(rows):
    """Downloads what is missing, and checks every file against its checksum."""
    CNF.mkdir(parents=True, exist_ok=True)

    def one(row):
        path = cnf_path(row)
        if not path.exists():
            url, part = f"https://benchmark-database.de/file/{row['source']}", path.with_suffix(".part")
            sh(f"set -o pipefail; curl -sSfL --retry 3 '{url}' | xz -dc > '{part}'", executable="/bin/bash")
            part.rename(path)
        with open(path, "rb") as file:  # Some have several gigabytes.
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        if row.get("sha256") and digest != row["sha256"]:
            raise SystemExit(f"{path} has checksum {digest}, not {row['sha256']}")
        return digest

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        return list(pool.map(one, rows))


# Running

def cpu_seconds(pid):
    """The CPU time of a running process, or None once it has ended."""
    try:
        fields = pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError):
        return None


def machine_cpu_seconds():
    """The CPU time that everything on this machine has used since it started."""
    fields = pathlib.Path("/proc/stat").read_text().split("\n", 1)[0].split()
    user, nice, system, _, _, irq, softirq, steal = map(int, fields[1:9])
    return (user + nice + system + irq + softirq + steal) / os.sysconf("SC_CLK_TCK")


def statistic(text, name):
    found = re.findall(rf"^(?:c )?{name}\s*:\s*(\d+)", text, re.M)
    return int(found[-1]) if found else ""


def threads_of(solver):
    return CONFIG["solvers"].get(solver, {}).get("threads", 1)


def seconds(row):
    """What a run counts for: its CPU time, or its wall time if the solver has several threads."""
    return float(row["wall_s" if threads_of(row["solver"]) > 1 else "cpu_s"])


def run_one(solver, row, core, timeout, memory_gb):
    spec, cnf, threads = CONFIG["solvers"][solver], cnf_path(row), threads_of(solver)
    LOGS.mkdir(parents=True, exist_ok=True)
    out = LOGS / f"{row['name']}.{solver}.{core}.out"
    model = pathlib.Path(spec["model"].format(out=out))
    model.unlink(missing_ok=True)
    command = spec["command"].format(src=SOURCES, cnf=cnf, out=out, root=HERE.parent).split()
    # The hard limits are a backstop. The loop below asks the solver to stop, so that it still prints statistics.
    # Several threads get a physical core each, from 0 on.
    cores = f"0-{threads - 1}" if threads > 1 else str(core)
    limits = ["prlimit", f"--cpu={threads * (timeout + 20)}", f"--as={memory_gb << 30}", "taskset", "-c", cores]
    with open(cnf, "rb") as file:  # So that no solver pays for reading the disk.
        while file.read(1 << 24):
            pass
    # A new process starts with its parent's peak memory. Resetting ours leaves only the few MB we use now.
    pathlib.Path("/proc/self/clear_refs").write_text("5")
    start, machine = time.monotonic(), machine_cpu_seconds()
    with open(out, "wb") as log:
        process = subprocess.Popen(limits + command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    stopped = None
    while True:
        pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if pid:
            process.returncode = os.waitstatus_to_exitcode(status)
            break
        now = time.monotonic()
        is_over = now - start >= timeout if threads > 1 else (
            (cpu_seconds(process.pid) or 0) >= timeout or now - start > 3 * timeout + 30)
        if stopped is None and is_over:
            process.send_signal(getattr(signal, "SIG" + spec["stop"]))
            stopped = now
        elif stopped and now - stopped > 10:
            process.kill()
        time.sleep(min(0.05, 0.002 + (now - start) / 100))
    wall, cpu = time.monotonic() - start, usage.ru_utime + usage.ru_stime
    other = max(0, machine_cpu_seconds() - machine - cpu) / wall
    status = judge(process.returncode, row, cnf, model)
    if stopped is not None or (wall if threads > 1 else cpu) > timeout:
        status = "wrong" if status == "wrong" else "timeout"
    checked = ""
    if "check" in spec:
        if status == "unsat":
            status, checked = check_proof(spec["check"].format(src=SOURCES, cnf=cnf, out=out).split(), core, CHECKING * timeout)
        for proof in LOGS.glob(f"{out.name}.*"):
            proof.unlink()
    text = out.read_text(errors="replace")
    return {"set": row["set"], "name": row["name"], "solver": solver, "status": status, "cpu_s": f"{cpu:.2f}",
            "wall_s": f"{wall:.2f}", "mem_mb": usage.ru_maxrss // 1024, "other_cpu": f"{other:.2f}",
            "conflicts": statistic(text, "conflicts"), "propagations": statistic(text, "propagations"), "decisions": statistic(text, "decisions"),
            "check_s": checked}


def check_proof(command, core, limit):
    """Runs a proof checker, and gives the new status and its CPU time."""
    limits = ["prlimit", f"--cpu={limit}", "taskset", "-c", str(core)]
    process = subprocess.Popen(limits + command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = process.stdout.read()
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    process.stdout.close()
    took = usage.ru_utime + usage.ru_stime
    return "unsat" if b"s VERIFIED UNSAT" in text else "unchecked", f"{took:.2f}"


def judge(code, row, cnf, model):
    """An answer counts only if it agrees with the known one, and a model only if it satisfies the formula."""
    answer = EXPECTED.get(code)
    if answer is None:
        return "error"
    if row["result"] in ("sat", "unsat") and answer != row["result"]:
        return "wrong"
    if answer == "sat" and subprocess.run([WORK / "check_model", cnf, model], stdout=subprocess.DEVNULL).returncode:
        return "wrong"
    return answer


def stop_if_busy():
    if subprocess.run(["pgrep", "-x", "rattle|antt|cargo|rustc"], stdout=subprocess.DEVNULL).returncode == 0:
        raise SystemExit("refusing to time solvers while a Rattle build is running")


def check(rows, solvers, timeout, jobs, memory_gb):
    """Looks only at the answers, so the machine may be busy. Returns whether all are right."""
    with tempfile.TemporaryDirectory() as folder:
        out = pathlib.Path(folder) / "check.csv"
        run(rows, solvers, out, timeout, jobs, memory_gb)
        with open(out) as file:
            results = list(csv.DictReader(file))
    bad = [r for r in results if r["status"] not in ("sat", "unsat")]
    print(f"{len(results) - len(bad)} of {len(results)} answers are right")
    for r in bad:
        print(f"{r['solver']} on {r['name']}: {r['status']}")
    return not bad


def programs(solvers):
    """The checksum of each solver's program."""
    paths = {s: pathlib.Path(CONFIG["solvers"][s]["command"].split()[0].format(src=SOURCES, root=HERE.parent)) for s in solvers}
    need("bazel build //rattlesat", *paths.values())  # The others are built by now.
    return {s: hashlib.sha256(path.read_bytes()).hexdigest() for s, path in paths.items()}


def run(rows, solvers, out, timeout, jobs, memory_gb):
    """Adds the runs that the file doesn't have yet. All runs of a solver in it are with the same program."""
    if jobs > 1 and any(threads_of(s) > 1 for s in solvers):
        raise SystemExit("a solver with several threads needs --jobs 1")
    about, before, now, done = out.with_suffix(".json"), {}, programs(solvers), set()
    if out.exists():
        with open(out) as file:
            earlier = csv.DictReader(file)
            if earlier.fieldnames != FIELDS:
                raise SystemExit(f"{out} has other columns, so give another file with --out")
            done = {(r["name"], r["solver"]) for r in earlier}
        before = json.loads(about.read_text()).get("programs", {}) if about.exists() else {}
    if changed := [s for s in solvers if before.get(s, now[s]) != now[s]]:
        raise SystemExit(f"{', '.join(changed)} changed since the runs in {out}, so give another file with --out")
    about.write_text(json.dumps(environment(timeout, jobs, memory_gb, before | now), indent=1) + "\n")
    tasks = [(s, r) for i, r in enumerate(rows) for s in solvers[i % len(solvers):] + solvers[:i % len(solvers)]
             if (r["name"], s) not in done]
    # Core 0 and the last ones stay free for the rest of the system and for this script.
    cores = queue.Queue()
    for core in range(1, jobs + 1):
        cores.put(core)
    os.sched_setaffinity(0, {0, 5, 6, 11})
    fresh = not out.exists()
    with open(out, "a", newline="") as file, concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        if fresh:
            writer.writeheader()

        def task(solver, row):
            core = cores.get()
            try:
                return run_one(solver, row, core, timeout, memory_gb)
            finally:
                cores.put(core)

        futures = [pool.submit(task, *t) for t in tasks]
        for count, future in enumerate(concurrent.futures.as_completed(futures), 1):
            result = future.result()
            writer.writerow(result)
            file.flush()
            print(f"[{count}/{len(tasks)}] {result['solver']:14} {result['status']:8} {seconds(result):8.2f} s  "
                  f"{result['name'][:70]}", flush=True)


def environment(timeout, jobs, memory_gb, sums):
    first = lambda command: subprocess.run(command, shell=True, capture_output=True, text=True).stdout.strip()
    return {
        "date": time.strftime("%Y-%m-%d"), "timeout_cpu_s": timeout, "parallel_runs": jobs, "memory_limit_gb": memory_gb,
        "cpu": first("lscpu | sed -n 's/^Model name: *//p'"), "kernel": platform.release(), "gcc": first("gcc --version | head -1"),
        "governor": first("cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
        "commits": {name: source["commit"] for name, source in CONFIG["sources"].items()}, "programs": sums,
    }


# Reporting

def par2(rows, timeout):
    return sum(seconds(r) if r["status"] in ("sat", "unsat") else 2 * timeout for r in rows) / len(rows)


def with_checking(row, timeout):
    """The same run if the time for checking the proof counts, too."""
    took = float(row["cpu_s"]) + float(row["check_s"] or 0)
    status = "timeout" if row["status"] == "unsat" and took > timeout else row["status"]
    return dict(row, solver=f"{row['solver']}, with checking", cpu_s=f"{took:.2f}", status=status)


def report(files, timeout):
    need("bench/bench.py run", *files)
    rows = [r for f in files for r in csv.DictReader(open(f))]
    order = []
    for name, spec in CONFIG["solvers"].items():
        order += [name, f"{name}, with checking"] if "check" in spec else [name]
        if "check" in spec:
            rows += [with_checking(r, timeout) for r in rows if r["solver"] == name]
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["set"], r["solver"]].append(r)
    lines = []
    for set_ in dict.fromkeys(r["set"] for r in rows):
        solvers = sorted({s for g, s in groups if g == set_}, key=order.index)
        if not solvers:
            continue
        lines += [f"### {set_}", "", "| Solver | Solved | SAT | UNSAT | Wrong or failed | PAR-2 (s) | Total CPU (s) | Median M props/s |",
                  "|---|---|---|---|---|---|---|---|"]
        for solver in solvers:
            group = groups[set_, solver]
            count = lambda *status: sum(r["status"] in status for r in group)
            speeds = [int(r["propagations"]) / float(r["cpu_s"]) / 1e6 for r in group
                      if r["propagations"] and float(r["cpu_s"]) >= 1]
            speed = f"{statistics.median(speeds):.1f}" if speeds else "-"
            lines.append(f"| {solver} | {count('sat', 'unsat')}/{len(group)} | {count('sat')} | {count('unsat')} | "
                         f"{count('wrong', 'error', 'unchecked')} | {par2(group, timeout):.1f} | {sum(float(r['cpu_s']) for r in group):.0f} | "
                         f"{speed} |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=list(DEFAULTS))
    parser.add_argument("files", nargs="*", type=pathlib.Path)
    parser.add_argument("--instances", type=pathlib.Path, default=HERE / "instances.csv")
    parser.add_argument("--set", help="sets of instances, with commas between them")
    parser.add_argument("--solvers", help="names from solvers.json, with commas between them")
    parser.add_argument("--timeout", type=int, default=300, help="seconds for each run: CPU time, or wall time with several threads")
    parser.add_argument("--jobs", type=int, default=1, help="runs at the same time, each on a core of its own")
    parser.add_argument("--memory", type=int, default=8, help="GiB for each run")
    parser.add_argument("--out", type=pathlib.Path, default=WORK / "baseline.csv")
    options = parser.parse_args()
    sets, solvers = DEFAULTS[options.action]
    sets = options.set.split(",") if options.set else sets
    solvers = options.solvers.split(",") if options.solvers else solvers
    if unknown := set(solvers) - set(CONFIG["solvers"]):
        parser.error(f"solvers.json has no {', '.join(sorted(unknown))}")
    rows = instances(sets, options.instances)
    if missing := set(sets) - {r["set"] for r in rows}:
        parser.error(f"{options.instances} has no set {', '.join(sorted(missing))}")
    if options.action in ("setup", "check", "run", "baseline"):
        setup(sources_of(solvers) + (FOR_FUZZING if options.action == "setup" else []))
    if options.action in ("fetch", "check", "run", "baseline"):
        fetch(rows)
    if options.action == "check":
        sys.exit(not check(rows, solvers, options.timeout, options.jobs, options.memory))
    if options.action in ("run", "baseline"):
        stop_if_busy()
        run(rows, solvers, options.out, options.timeout, options.jobs, options.memory)
    if options.action in ("report", "run", "baseline"):
        print(report(options.files or [options.out], options.timeout))


if __name__ == "__main__":
    main()
