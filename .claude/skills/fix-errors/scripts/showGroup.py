#
# Evidence (the local pull of the fix-errors skill): the batch mapping group of each pair, the context in which its
# concept was chosen. For each group_id of the pairs (mapping.tsv), or given with --group:
#   - the pairs of the group: their status now (evaluatedHarmonisedKantaAgregatedTable.tsv), n, concept, confidence
#     and the guessed LOINC name of the batch, with the reason and alternative_mapping of each one;
#   - the reflection of the group from the batch steps (reflections.md of 3_FindConceptId, and with --guess also of
#     2_GuessLoincName): what the LLM found hard in the group, the gaps of the target, the codes it could not read;
#   - with --candidates, the Hecate candidates already searched for the guessed LOINC name of each pair of the case
#     (hecateCandidates.tsv), so Hecate is called again only for a new query.
#
# Usage: python3 .claude/skills/fix-errors/scripts/showGroup.py <TEST_NAME[UNIT]|/regex/|pattern> [...]
#            [--group N ...] [--guess] [--candidates] [--full]
#
# The terms are those of _common.py (a number is a concept_id, as in the other scripts; a group is given with
# --group). By default only the reasons of the pairs of the case are printed (a group can have 100 pairs); --full
# prints the reason and alternatives of every pair of the group. A MISSING pair has no row, so no group_id: the
# groups of the other units of its TEST_NAME are shown instead.
#

#
# --- Imports -------------------------------------------------------------
#
import argparse
import collections
import os
import re
import sys

from _common import (
    BATCH_CANDIDATES_FILE, BATCH_CONCEPTS_FILE, BATCH_REFLECTIONS_FILES, EVALUATED_FILE, MAPPING_FILE,
    Selection, mappingKey, number, pairLabel, parseOptions, readTable,
)

#
# --- Configuration -------------------------------------------------------------
#
parser = argparse.ArgumentParser()
parser.add_argument("terms", nargs="*")
parser.add_argument("--group", nargs="+", default=[])
parser.add_argument("--guess", action="store_true")
parser.add_argument("--candidates", action="store_true")
parser.add_argument("--full", action="store_true")
parser.add_argument("--brief", action="store_true", help="the default; kept for old calls")
args = parseOptions(parser, sys.argv[1:])
print(f"Configuration: terms = {args.terms}, group = {args.group}, guess = {args.guess}, "
      f"candidates = {args.candidates}, full = {args.full}")

#
# --- Input -------------------------------------------------------------
#
evaluated = readTable(EVALUATED_FILE)
mapping = readTable(MAPPING_FILE)
batch = readTable(BATCH_CONCEPTS_FILE) if os.path.exists(BATCH_CONCEPTS_FILE) else []
if not batch:
    print(f"\nNote: {BATCH_CONCEPTS_FILE} not found: no guessed LOINC names.")

#
# --- Action -------------------------------------------------------------
#
selection = Selection(args.terms) if args.terms else None
casePairs = [r for r in evaluated if selection and selection.matches(r)]
caseKeys = {mappingKey(r) for r in casePairs if mappingKey(r)}
missingPairs = [r for r in casePairs if not mappingKey(r)]
mappingRow = {(r["TEST_NAME"], r["UNIT"]): r for r in mapping}
evaluatedRow = {mappingKey(r): r for r in evaluated if mappingKey(r)}
batchRow = {(r["TEST_NAME"], r["UNIT"]): r for r in batch}

groups = list(dict.fromkeys(args.group))
noGroup, notes = [], []
for key in caseKeys:
    g = (mappingRow.get(key) or {}).get("group_id", "")
    if g and g not in groups:
        groups.append(g)
    elif not g:
        noGroup.append(key)
for r in missingPairs:
    others = [m for m in mapping if m["TEST_NAME"] == r["TEST_NAME"] and m.get("group_id")]
    for m in others:
        if m["group_id"] not in groups:
            groups.append(m["group_id"])
    found = ", ".join(f'{m["group_id"]} (from {m["TEST_NAME"]}[{m["UNIT"]}])' for m in others)
    notes.append(f"{pairLabel(r)} (MISSING): no row in mapping.tsv; "
                 + (f"groups of the other units of its TEST_NAME: {found}" if found else "no other unit of its TEST_NAME has a group"))
groups.sort(key=number)

membersOf = collections.defaultdict(list)
for r in mapping:
    if r.get("group_id") in groups:
        membersOf[r["group_id"]].append(r)


def reflection(path: str, group: str) -> str:
    """The '# Group <id>' section of a reflections.md."""
    if not os.path.exists(path):
        return f"({path} not found)"
    text = open(path, encoding="utf-8").read()
    found = re.search(rf"^# Group {re.escape(group)}\s*$(.*?)(?=^# Group |\Z)", text, re.M | re.S)
    return found.group(1).strip() if found else "(no section for this group)"


#
# --- Output -------------------------------------------------------------
#
if selection:
    selection.warnIfEmpty(casePairs)
for note in notes:
    print(f"\n{note}")
for key in sorted(noGroup):
    print(f"\n{key[0]}[{key[1]}]: no group_id in mapping.tsv (not mapped by the batch, or not in mapping.tsv)")

for g in groups:
    members = sorted(membersOf[g], key=lambda r: -number((evaluatedRow.get((r["TEST_NAME"], r["UNIT"])) or {}).get("n")))
    print(f"\n# Group {g} ({len(members)} pairs in mapping.tsv)\n")
    print("| case | pair | mapping_status | n | concept_id | confidence | loinc_name_guess |")
    print("|---|---|---|---|---|---|---|")
    for r in members:
        key = (r["TEST_NAME"], r["UNIT"])
        e = evaluatedRow.get(key) or {}
        status = e.get("mapping_status") or "(no Kanta records)"
        print(f'| {"*" if key in caseKeys else ""} | {r["TEST_NAME"]}[{r["UNIT"]}] | {status} | {e.get("n", "")} | '
              f'{r["concept_id"]} | {r.get("confidence", "")} | {(batchRow.get(key) or {}).get("loinc_name_guess", "")} |')
    print()
    for r in members:
        key = (r["TEST_NAME"], r["UNIT"])
        if not args.full and key not in caseKeys:
            continue
        print(f'{"* " if key in caseKeys else ""}{r["TEST_NAME"]}[{r["UNIT"]}] -> {r["concept_id"]}: {r.get("reason") or "-"}')
        for alternative in (r.get("alternative_mapping") or "").split("; "):
            if alternative:
                print(f"    alternative: {alternative}")
    for step, path in BATCH_REFLECTIONS_FILES.items():
        if step == "guess LOINC name" and not args.guess:
            continue
        print(f"\n## Reflection of group {g} ({step})\n")
        print(reflection(path, g))

if args.candidates:
    candidates = collections.defaultdict(list)
    if os.path.exists(BATCH_CANDIDATES_FILE):
        for r in readTable(BATCH_CANDIDATES_FILE):
            candidates[r["value"]].append(r)
    print("\n## Hecate candidates already searched (hecateCandidates.tsv)\n")
    # a MISSING pair: the batch row of its own unit, when the batch saw it
    lookups = [(pairLabel(evaluatedRow[k]), k) for k in sorted(caseKeys)] + \
              [(pairLabel(r), (r["TEST_NAME"], r["MEASUREMENT_UNIT"])) for r in missingPairs]
    for label, key in lookups:
        guess = (batchRow.get(key) or {}).get("loinc_name_guess", "")
        if not guess:
            print(f"{label}: no guessed LOINC name")
            continue
        print(f"{label}: \"{guess}\"")
        for c in candidates.get(guess, []):
            print(f'    {c["concept_id"]}\t{c["score"]}\t{c["vocabulary_id"]}\t{c["record_count"]}\t{c["concept_name"]}')
        if not candidates.get(guess):
            print("    (none above the score threshold)")
