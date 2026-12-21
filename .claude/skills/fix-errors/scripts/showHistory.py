#
# Evidence, always pulled (the local pull of the fix-errors skill), so a fix does not go in circles (A set to B
# before, and now B set back to A):
#   - the values each pair's row had in mapping.tsv (concept_id, ignore_undecided) and unitFix.tsv (UNIT) in every
#     commit that changed it (git log -G), oldest first, with CIRCLE when a value comes back after it was changed;
#   - the commits that changed the pairs in DATA/6_TrackChanges/TestCodeUnitChanges.tsv (the cases logged by the
#     commit skill), with the subject of each commit.
# Read the body of a commit with `git show <hash>`: it holds the case that changed the pair and why.
#
# Usage: python3 .claude/skills/fix-errors/scripts/showHistory.py <terms> [...] [--max-pairs N]
#
# The terms are those of _common.py; the row history is shown for the pairs of the evaluated table they select
# (at most --max-pairs, default 20). Put "--" before a term that starts with "-".
#

#
# --- Imports -------------------------------------------------------------
#
import argparse
import re
import sys
import subprocess

from _common import (
    CHANGES_FILE, EVALUATED_FILE, MAPPING_FILE, UNIT_FIX_FILE, Selection, number, pairLabel, parseOptions, readTable,
)

#
# --- Configuration -------------------------------------------------------------
#
parser = argparse.ArgumentParser()
parser.add_argument("patterns", nargs="+")
parser.add_argument("--max-pairs", type=int, default=20)
args = parseOptions(parser, sys.argv[1:])
selection = Selection(args.patterns)
print(f"Configuration: terms = {args.patterns}")

#
# --- Input -------------------------------------------------------------
#
changes = [r for r in readTable(CHANGES_FILE) if selection.matches(r)]
pairs = sorted((r for r in readTable(EVALUATED_FILE) if selection.matches(r)), key=lambda r: -number(r["n"]))

#
# --- Action -------------------------------------------------------------
#
hashes = {}
for r in changes:
    for entry in filter(None, r["changes"].split(",")):
        hashes.setdefault(entry.split(":")[-1], []).append(f'{r["TEST_NAME"]}[{r["MEASUREMENT_UNIT"]}]')


def subject(commit: str) -> str:
    out = subprocess.run(["git", "log", "-1", "--format=%h %ad %s", "--date=short", commit],
                         capture_output=True, text=True)
    return out.stdout.strip() or f"{commit} (not found)"


def bre(text: str) -> str:
    """text as a literal in a POSIX basic regular expression (git log -G)."""
    return re.sub(r"([.\[\]*^$\\])", r"\\\1", text)


def rowHistory(path: str, key: tuple, columns: dict) -> list:
    """(commit, state) of the row whose first columns are key, oldest first; state shows the given columns
    (name -> index) of the row after the commit, or 'deleted'."""
    prefix = "\t".join(key) + "\t"
    out = subprocess.run(
        ["git", "log", "-p", "--no-color", "--format=@@@%h %ad %s", "--date=short", "-G", "^" + bre(prefix), "--", path],
        capture_output=True, text=True).stdout
    history, commit, state = [], None, None
    for line in out.splitlines() + ["@@@"]:
        if line.startswith("@@@"):
            if commit:
                history.append((commit, state or "deleted"))
            commit, state = line[3:], None
        elif line.startswith("+" + prefix):
            cells = line[1:].split("\t")
            state = ", ".join(f"{name}={cells[i] if i < len(cells) else ''}" for name, i in columns.items())
    return list(reversed(history))


def circles(history: list) -> list:
    """The states that come back after another state."""
    seen, found, last = [], [], None
    for _, state in history:
        if state == last:
            continue
        if state in seen and state not in found:
            found.append(state)
        seen.append(state)
        last = state
    return found


#
# --- Output -------------------------------------------------------------
#
selection.warnIfEmpty(pairs)
print(f"\n## Row history of the pairs ({min(len(pairs), args.max_pairs)} of {len(pairs)})")
for r in pairs[:args.max_pairs]:
    # a MISSING pair: the history of a row it had with its own unit (a deleted row shows as "deleted")
    key = (r["TEST_NAME"], r["UNIT"]) if r["mapping_status"] != "MISSING" else (r["TEST_NAME"], r["MEASUREMENT_UNIT"])
    tables = [(MAPPING_FILE, key, {"concept_id": 2, "ignore_undecided": 3})]
    if r["MEASUREMENT_UNIT"]:
        tables.append((UNIT_FIX_FILE, (r["TEST_NAME"], r["MEASUREMENT_UNIT"]), {"UNIT": 2}))
    print(f"\n{pairLabel(r)} ({r['mapping_status']})")
    for path, key, columns in tables:
        history = rowHistory(path, key, columns)
        if not history:
            continue
        print(f"  {path.split('/')[-1]}:")
        for commit, state in history:
            print(f"    {commit[:70]}\t{state}")
        for state in circles(history):
            print(f"    CIRCLE: {state} comes back after it was changed; read the commits before setting it again")
if len(pairs) > args.max_pairs:
    print(f"\n({len(pairs) - args.max_pairs} pairs more: give exact pairs, or --max-pairs)")
print(f"\n## Pairs and their commits ({len(changes)})\n")
for r in changes:
    print(f'{r["TEST_NAME"]}[{r["MEASUREMENT_UNIT"]}]\t{r["changes"]}')
print(f"\n## Commits ({len(hashes)})\n")
for commit, pairs in hashes.items():
    print(f"- {subject(commit)} — {len(pairs)} pairs of these")
print("\nA deleted row has no entry here: check the table history, e.g. git log -S 'TEST_NAME<TAB>UNIT' -- DATA/2_Harmonisation/mapping.tsv")
