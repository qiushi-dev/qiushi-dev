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


def count(number, noun):
    return f"{short(number)}&nbsp;{noun}" + ("" if number == 1 else "s")


def cell(title, rows, numbers, height):
    # Each cell is its own table. align="left" floats them: next to each other where there
    # is room, one above the other on a phone.
    lines = []
    for repo, label in rows:
        stats = f'{count(numbers[repo]["stargazerCount"], "star")} · {count(numbers[repo]["forkCount"], "fork")}'
        lines.append(f'• <a href="https://github.com/{repo}">{html.escape(label)}</a> - {stats}')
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
    height = max(len(rows) for _, rows in columns)
    cells = "\n\n".join(cell(title, rows, numbers, height) for title, rows in columns)
    readme.write_text(f"{before}{START}\n{cells}\n{END}{rest.split(END)[1]}", "utf-8")


if __name__ == "__main__":
    main()
