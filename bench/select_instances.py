#!/usr/bin/env python3
"""Chooses the candidate instances. It is only needed to rebuild instances.csv, never to run the benchmarks.

It reads three files in bench/work, and prints CSV. Same inputs, same choice.
- sc2026/scores.csv has the runtimes: https://satcompetition.github.io/2026/downloads/scores.csv
- gbd/meta.db is the Global Benchmark Database: https://benchmark-database.de/getdatabase/meta
- gbd/sizes.txt has a line "URL STATUS LENGTH" for each https://benchmark-database.de/file/HASH, from a HEAD request

A family appears at most once in the 60 competition instances, so the held-out set shares no family with
the development set. Smoke candidates are a pool: `freeze_instances.py --probe` times them and keeps the quick ones.
"""
import argparse, collections, csv, hashlib, pathlib, sqlite3, sys

WORK = pathlib.Path(__file__).resolve().parent / "work"
SEED = "rattlesat-1"
MAX_XZ = 4_000_000
KISSAT = "biere_kissat-biere[main]"
STRUCTURE = [
    "anders_satsuma-iter-kissat[main]", "oertel_satsuma-lex-kissat[main]", "zheng_kissat-mab-hypre[main]",
    "reeves_cadical-xlc-freeze[main]", "green_lymphosat[main-ai]",
]
# stratum: (number of instances, how many of them are held out)
QUOTA = {"easy": (16, 5), "medium": (12, 4), "structure": (12, 4), "old": (20, 7)}
SMOKE_POOL = 60


def order(key):
    return hashlib.sha256(f"{SEED}:{key}".encode()).hexdigest()


def load():
    db = sqlite3.connect(WORK / "gbd/meta.db")
    info = {h: (family, result, name) for h, family, result, name in db.execute(
        "select f.hash, family, result, n.value from features f join filename n on n.hash = f.hash order by n.value desc")}
    tracks = collections.defaultdict(set)
    for h, track in db.execute("select hash, value from track"):
        tracks[h].add(track)
    easy = {h for h, in db.execute("select hash from features where minisat1m = 'yes'")}
    size = {}
    for line in open(WORK / "gbd/sizes.txt"):
        url, code, length = line.split()
        if code == "200":
            size[url.rsplit("/", 1)[1]] = int(length)
    runs, answer = collections.defaultdict(dict), {}
    for row in csv.DictReader(open(WORK / "sc2026/scores.csv")):
        solved = row["status"] in ("sat-verified", "unsat-verified")
        runs[row["instanceid"]][row["solverid"]] = float(row["runtime"]) if solved else None
        if row["vresult"]:
            answer[row["instanceid"]] = row["vresult"]
    return info, tracks, easy, size, runs, answer


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    info, tracks, easy, size, runs, answer = load()
    pools = collections.defaultdict(list)
    for h, times in runs.items():
        if size.get(h, MAX_XZ + 1) > MAX_XZ or h not in answer:
            continue
        kissat = times[KISSAT]
        quick = any((times.get(s) or 1e9) <= 100 for s in STRUCTURE)
        if kissat and kissat <= 100:
            pools["easy"].append(h)
        elif kissat and kissat <= 1000:
            pools["medium"].append(h)
        elif quick:
            pools["structure"].append(h)
    recent = {f"main_{year}" for year in range(2018, 2026)}
    for h in size:
        if size[h] > MAX_XZ or h not in easy or info[h][1] not in ("sat", "unsat"):
            continue
        if tracks[h] & recent:
            pools["old"].append(h)
        elif "anni_2022" in tracks[h] and size[h] <= 60_000:
            pools["smoke"].append(h)

    result = lambda h: answer.get(h) or info[h][1]
    used, rows = set(), []

    def take(stratum, count, want=None):
        """The next `count` instances with a new family, in an order that only the seed decides."""
        taken = []
        for h in sorted(pools[stratum], key=order):
            if len(taken) == count:
                break
            if info[h][0] in used or (want and result(h) != want):
                continue
            used.add(info[h][0])
            taken.append(h)
        return taken

    # The scarcest pool chooses its families first.
    for stratum in ("structure", "medium", "easy", "old"):
        total, held = QUOTA[stratum]
        half = take(stratum, total // 2, "unsat")
        half += take(stratum, total - len(half), "sat")
        half += take(stratum, total - len(half))
        if len(half) != total:
            sys.exit(f"only {len(half)} of {total} for {stratum}")
        half.sort(key=lambda h: order("split" + h))
        for i, h in enumerate(half):
            rows.append(("heldout" if i < held else "dev", stratum, h))
    used.clear()
    for want in ("unsat", "sat"):
        rows += [("smoke-pool", "smoke", h) for h in take("smoke", SMOKE_POOL // 2, want)]

    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["set", "stratum", "gbd_hash", "family", "result", "xz_bytes", "name"])
    for set_, stratum, h in sorted(rows, key=lambda r: (r[0], r[1], r[2])):
        out.writerow([set_, stratum, h, info[h][0], result(h), size[h], info[h][2].removesuffix(".xz")])


if __name__ == "__main__":
    main()
