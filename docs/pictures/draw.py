#!/usr/bin/env python3
"""Draws the README's pictures, each for GitHub's light and dark theme: draw.py [FOLDER]"""
import collections
import csv
import math
import pathlib
import sys

THEMES = {
    "light": dict(ink="#1f2328", soft="#59636e", accent="#1f6fcb", dots="#818b98", grid="#e4e8ec"),
    "dark": dict(ink="#f0f6fc", soft="#9198a1", accent="#4493f8", dots="#7d8590", grid="#262c34"),
}
RESULTS = pathlib.Path(__file__).parents[2] / "bench/results/2026-12-26-comparison.csv"
RATTLESAT = pathlib.Path(__file__).parents[2] / "bench/results/2026-12-30-rattlesat-2025.csv"
SOLVERS = {"rattlesat": "RattleSAT", "kissat": "Kissat", "cadical": "CaDiCaL", "isasat": "IsaSAT"}
LIMIT, FASTEST = 300, 0.1  # Seconds.


def text(x, y, words, fill, size=18, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{words}</text>'


def svg(height, title, parts, width=640):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
        f'font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', \'Noto Sans\', Helvetica, Arial, sans-serif">\n'
        f"<title>{title}</title>\n" + "\n".join(parts) + "\n</svg>\n"
    )


def logo(c):
    """A rattlesnake that is a check mark."""
    head = "M-15 9C-21 -3 -17 -13 -9 -22Q0 -31 9 -22C17 -13 21 -3 15 9Q12 13 12 19H-12Q-12 13 -15 9Z"
    eyes = "".join(f"M{x - 3} -8a3 3 0 1 0 6 0a3 3 0 1 0 -6 0Z" for x in (-8, 8))
    parts = [
        f'<path d="M0 -24V-31M-4 -36L0 -31L4 -36" transform="translate(32 66) rotate(-45)" fill="none" stroke="{c["ink"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
        f'<path d="{head}{eyes}" transform="translate(32 66) rotate(-45)" fill="{c["accent"]}" fill-rule="evenodd"/>',
        f'<path d="M40 74L61 95Q68 102 75 95L111 59" fill="none" stroke="{c["accent"]}" stroke-width="24"/>',
    ]
    for i, length in enumerate((29, 23, 17, 11)):
        x, y, half = 119.5 + 9.6 * i, 50.5 - 9.6 * i, (length - 10) / 8**0.5
        parts.append(f'<path d="M{x - half:.1f} {y - half:.1f}L{x + half:.1f} {y + half:.1f}" stroke="{c["ink"]}" stroke-width="10" stroke-linecap="round"/>')
    return svg(120, "RattleSAT", parts, width=164)


def proof(c):
    """What is proved and what is trusted, from the specification to the computer."""
    parts = []
    boxes = [
        ("Specification", "650 lines that you can read"),
        ("Program", "as Rattle's compiler sees it"),
        ("Executable", "the bytes that you download"),
        ("Your computer", "x86-64 and Linux"),
    ]
    links = [
        ("proved", "the program does what", "the specification says"),
        ("proved", "the bytes do what", "the program does"),
        ("trusted, tested", "the real machine behaves", "like Rattle's model of it"),
    ]
    width, tall, gap = 290, 64, 62
    for i, (name, words) in enumerate(boxes):
        y = 2 + i * (tall + gap)
        dash = ' stroke-dasharray="6 5"' if i == 3 else ""
        colour = c["soft"] if i == 3 else c["accent"]
        parts.append(f'<rect x="2" y="{y}" width="{width}" height="{tall}" rx="8" fill="none" stroke="{colour}" stroke-width="2"{dash}/>')
        parts.append(text(2 + width / 2, y + 28, name, c["ink"], 20, 600, "middle"))
        parts.append(text(2 + width / 2, y + 50, words, c["soft"], anchor="middle"))
        if i < len(links):
            kind, first, second = links[i]
            solid = kind == "proved"
            colour = c["accent"] if solid else c["soft"]
            dash = "" if solid else ' stroke-dasharray="6 5"'
            x, start, end = 2 + width / 2, y + tall + 4, y + tall + gap - 4
            parts.append(f'<path d="M{x} {start}V{end}" stroke="{colour}" stroke-width="{4 if solid else 2}"{dash}/>')
            middle = (start + end) / 2
            parts.append(text(322, middle - 16, kind, colour, 18, 700))
            parts.append(text(322, middle + 7, first, c["ink"]))
            parts.append(text(322, middle + 29, second, c["ink"]))
    bottom = 4 * tall + 3 * gap + 4
    parts.append(text(2, bottom + 32, "Also trusted: Rattle's proof checker, the way it reads the source code", c["soft"]))
    parts.append(text(2, bottom + 55, "and the specification, and the build tools", c["soft"]))
    return svg(bottom + 64, "What is proved and what is trusted, from the specification to the computer", parts)


def speed(c):
    """One row for each solver and one dot for each formula, by the time that it took, in columns of 9 units."""
    times = {solver: [] for solver in SOLVERS}
    with open(RESULTS) as file:
        for row in csv.DictReader(file):
            if row["solver"] in SOLVERS and row["solver"] != "rattlesat":
                times[row["solver"]].append(float(row["cpu_s"]) if row["status"] in ("sat", "unsat") else None)
    with open(RATTLESAT) as file:
        for row in csv.DictReader(file):
            if row["solver"] == "rattlesat":
                times["rattlesat"].append(float(row["cpu_s"]) if row["status"] in ("sat", "unsat") else None)
    fast, left, right, unsolved, band = 6, 110, 430, 470, 104
    bottom = 8 + band * len(SOLVERS)

    def place(seconds):
        return left + (right - left) * math.log(seconds / FASTEST) / math.log(LIMIT / FASTEST)

    parts = [text(fast - 4, bottom + 24, f"under {FASTEST} s", c["soft"])]
    parts.append(text(unsolved - 5, bottom + 24, f"not solved in {LIMIT} s", c["soft"]))
    for seconds in (1, 10, 100):
        parts.append(f'<path d="M{place(seconds):.1f} 34V{bottom}" stroke="{c["grid"]}"/>')
        parts.append(text(f"{place(seconds):.1f}", bottom + 24, f"{seconds} s", c["soft"], anchor="middle"))
    for i, (solver, name) in enumerate(SOLVERS.items()):
        colour = c["accent"] if solver == "rattlesat" else c["dots"]
        top = 8 + i * band
        middle = top + 62
        solved = sorted(t for t in times[solver] if t is not None)
        words = f'{name} <tspan font-weight="400" fill="{c["soft"]}">solves {len(solved)} of {len(times[solver])}</tspan>'
        parts.append(text(fast - 4, top + 16, words, c["ink"], weight=700))
        for k in range(sum(t < FASTEST for t in solved)):
            parts.append(f'<circle cx="{fast + k // 6 * 9}" cy="{middle - 22.5 + k % 6 * 9}" r="3.8" fill="{colour}"/>')
        for k in range(len(times[solver]) - len(solved)):
            parts.append(f'<circle cx="{unsolved + k // 6 * 9}" cy="{middle - 22.5 + k % 6 * 9}" r="3" fill="none" stroke="{colour}" stroke-width="1.5"/>')
        columns = collections.Counter(round((place(t) - left) / 9) for t in solved if t >= FASTEST)
        for column, count in columns.items():
            for k in range(count):
                y = middle + 9 * k - 4.5 * (count - 1)
                parts.append(f'<circle cx="{left + 9 * column}" cy="{y}" r="3.8" fill="{colour}"/>')
        assert max(columns.values()) <= 9, f"The dots of {name} don't fit"
    return svg(bottom + 34, "The time that each solver takes for each formula", parts)


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).parent
    for theme, colours in THEMES.items():
        for draw in (logo, proof, speed):
            (folder / f"{draw.__name__}-{theme}.svg").write_text(draw(colours))
