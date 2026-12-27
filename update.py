"""Refresh the numbers in README.md: stars and forks."""

import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
START, END = "<!-- projects:start -->", "<!-- projects:end -->"
STATS = ROOT / "stats"  # small pictures of the numbers, one for computers and one for phones
RAW = "https://raw.githubusercontent.com/qiushi-dev/qiushi-dev/main/stats/"
COLOR = "#717a85"  # reads equally well on GitHub's light and dark pages
# Icons from GitHub's Octicons (MIT)
STAR = "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 1-.564-.41L8 2.694Z"
FORK = "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"


def read_columns():
    columns = []
    for line in (ROOT / "projects.txt").read_text("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            columns.append((line.strip("[] "), []))
            continue
        repo, _, label = (part.strip() for part in line.partition("="))
        if not columns or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            sys.exit(f"projects.txt: cannot read this line: {line}")
        columns[-1][1].append((repo, label or repo.split("/")[1]))
    return columns


def fetch(repos):
    """Ask for every repository in one request, so all numbers are from the same moment."""
    fields = " ".join(
        'r{}:repository(owner:"{}",name:"{}"){{stargazerCount forkCount}}'.format(i, *repo.split("/"))
        for i, repo in enumerate(repos)
    )
    for attempt in range(3):
        if attempt:
            time.sleep(5)
        run = subprocess.run(
            ["gh", "api", "graphql", "-f", f"query={{{fields}}}"], capture_output=True, text=True
        )
        try:
            answer = json.loads(run.stdout)
        except ValueError:
            continue
        data = answer.get("data") or {}
        missing = [
            repos[int(error["path"][0][1:])]
            for error in answer.get("errors", [])
            if error.get("type") == "NOT_FOUND" and error.get("path")
        ]
        if missing:
            sys.exit("projects.txt: no such public repository: " + ", ".join(missing))
        if len(data) == len(repos) and all(data.values()):
            return {repo: data[f"r{i}"] for i, repo in enumerate(repos)}
    print("GitHub did not answer; keeping the numbers from the last update.", run.stderr.strip())
    sys.exit(0)


def short(number):
    if number < 1000:
        return str(number)
    if number < 99_950:
        return f"{number / 1000:.1f}".removesuffix(".0") + "k"
    return f"{number / 1000:.0f}k"


def width(number):
    return sum({".": 0.31, "k": 0.56}.get(letter, 0.62) for letter in number)


def draw(numbers, widths, phone):
    """Draw "217k stars  14.2k forks" with every part at a fixed place, so the rows line up.

    A README cannot push text to the right edge of a cell, but it can do that with a picture.
    Phones have no room for the words, so they get GitHub's star and fork icons instead.
    """
    size, gap = (12, 5) if phone else (14, 14)
    parts, x = [], 0 if phone else 2
    for number, room, word, icon in zip(numbers, widths, ("stars", "forks"), (STAR, FORK)):
        if phone:
            parts.append(f'<path transform="translate({x:.1f} 4) scale(.75)" d="{icon}"/>')
            x += 14
        x += room * size
        parts.append(f'<text x="{x:.1f}" y="15" text-anchor="end">{number}</text>')
        if not phone:
            parts.append(f'<text x="{x + 4:.1f}" y="15">{word[:-1] if number == "1" else word}</text>')
            x += 39
        x += gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{x - gap:.0f}" height="20" fill="{COLOR}" font-size="{size}" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Noto Sans,Helvetica,Arial,sans-serif" '
        f'style="font-variant-numeric:tabular-nums">{"".join(parts)}</svg>\n'
    )


def cell(title, rows, numbers, height):
    # Each cell is its own table. align="left" floats them: next to each other where there
    # is room, one above the other on a phone.
    counts = [(short(numbers[repo]["stargazerCount"]), short(numbers[repo]["forkCount"])) for repo, _ in rows]
    widths = [max(map(width, column)) for column in zip(*counts)]
    lines = []
    for (repo, label), (stars, forks) in zip(rows, counts):
        name = repo.replace("/", "-")
        (STATS / f"{name}.svg").write_text(draw((stars, forks), widths, phone=False), "utf-8")
        (STATS / f"{name}-phone.svg").write_text(draw((stars, forks), widths, phone=True), "utf-8")
        lines.append(
            f'<picture><source media="(max-width: 560px)" srcset="{RAW}{name}-phone.svg">'
            f'<img align="right" src="{RAW}{name}.svg" alt="{stars} stars, {forks} forks"></picture>'
            f'•&nbsp;<a href="https://github.com/{repo}">{html.escape(label)}</a>'
        )
    lines += ["&nbsp;"] * (height - len(rows))  # same height as the longer cell
    items = "<br>\n".join(lines)
    return f'<table align="left">\n<tr>\n<td width="385" valign="top">\n\n**{title}**\n\n{items}\n\n</td>\n</tr>\n</table>'


def main():
    columns = read_columns()
    numbers = fetch([repo for _, rows in columns for repo, _ in rows])
    readme = ROOT / "README.md"
    text = readme.read_text("utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        sys.exit(f"README.md: expected one {START} and one {END}")
    before, rest = text.split(START)
    STATS.mkdir(exist_ok=True)
    for old in STATS.glob("*.svg"):
        old.unlink()
    height = max(len(rows) for _, rows in columns)
    cells = "\n\n".join(cell(title, rows, numbers, height) for title, rows in columns)
    readme.write_text(f"{before}{START}\n{cells}\n{END}{rest.split(END)[1]}", "utf-8")


if __name__ == "__main__":
    main()
