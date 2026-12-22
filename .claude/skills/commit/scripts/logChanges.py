#
# Logs a commit in DATA/6_TrackChanges/TestCodeUnitChanges.tsv: adds the commit (or #<issue>:<commit>) to the
# changes of every TEST_NAME + MEASUREMENT_UNIT pair whose harmonisation the commit changed. A pair is changed
# when one of COMPARED_COLUMNS of its row of evaluatedHarmonisedKantaAgregatedTable.tsv differs between the
# commit and its parent, or when it is new and mapped (not MISSING). A change of the KS alone (e.g. its
# reference changed) is not logged. A commit before the change of the mapping model (APPROVED, NOT-APPROVED) has
# its statuses read in the current names (MAPPED, NOT-MAPPED), so the renaming alone is not a change.
#
# The correction of a case (the accept-fix skill): with --corrections <file>, a TSV with the columns TEST_NAME,
# MEASUREMENT_UNIT, correction_source, correction_reason, correction_reason_confidence and number_of_iterations, the pairs of the
# file that the commit changed get those four values (a later correction replaces an earlier one); the other pairs the commit
# changed (side effects) only get the commit in `changes`.
#
# Usage: python3 .claude/skills/commit/scripts/logChanges.py <commit> [<issue_number>] [--corrections <file>]
#

#
# --- Imports -------------------------------------------------------------
#
import csv
import io
import subprocess
import sys

#
# --- Configuration -------------------------------------------------------------
#
commit = subprocess.run(
    ["git", "rev-parse", "--short", sys.argv[1]], capture_output=True, text=True, check=True
).stdout.strip()
argv = sys.argv[2:]
correctionsFile = None
if "--corrections" in argv:
    k = argv.index("--corrections")
    correctionsFile = argv[k + 1]
    del argv[k:k + 2]
issue = argv[0] if argv else None
entry = f"#{issue}:{commit}" if issue else commit

EVALUATED_FILE = "DATA/5_EvaluateHarmonisedData/evaluatedHarmonisedKantaAgregatedTable.tsv"
CHANGES_FILE = "DATA/6_TrackChanges/TestCodeUnitChanges.tsv"
CORRECTION_COLUMNS = ["correction_source", "correction_reason", "correction_reason_confidence", "number_of_iterations"]
CONFIDENCES = ["high", "medium", "low"]
COMPARED_COLUMNS = [
    "mapping_status",
    "harmonisation_values_status",
    "UNIT",
    "concept_id",
    "target_unit",
    "HARMONISED_UNIT",
    "CONVERSION",
    "mapping_warning_messages",
]
OLD_STATUS = {
    "APPROVED": "MAPPED",
    "NOT-APPROVED": "NOT-MAPPED",
    "Not mapped (NOT-APPROVED, IGNORE, MISSING or ERROR)": "Not mapped (MISSING, NOT-MAPPED, ERROR, UNDECIDED or IGNORE)",
}
print(f"Configuration: commit = {commit}, entry = {entry}")


#
# --- Input -------------------------------------------------------------
#
def readPairs(revision: str) -> dict:
    result = subprocess.run(
        ["git", "show", f"{revision}:{EVALUATED_FILE}"], capture_output=True, text=True
    )
    if result.returncode != 0:
        return {}
    rows = csv.DictReader(io.StringIO(result.stdout), delimiter="\t")
    # Commits before the rename of PREPROCESED_UNIT to MEASUREMENT_UNIT have the old name.
    return {
        (r["TEST_NAME"], r.get("MEASUREMENT_UNIT", r.get("PREPROCESED_UNIT", ""))): tuple(
            OLD_STATUS.get(r.get(c, ""), r.get(c, "")) for c in COMPARED_COLUMNS
        )
        for r in rows
    }


before = readPairs(f"{commit}^")
after = readPairs(commit)
if not after:
    sys.exit(f"{EVALUATED_FILE} is not in {commit}")

with open(CHANGES_FILE, newline="") as f:
    rows = {
        (r["TEST_NAME"], r["MEASUREMENT_UNIT"]): r
        for r in csv.DictReader(f, delimiter="\t")
    }
changes = {key: r["changes"] for key, r in rows.items()}
corrections = {key: {c: r.get(c) or "" for c in CORRECTION_COLUMNS} for key, r in rows.items()}
given = {}
if correctionsFile:
    with open(correctionsFile, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["correction_reason_confidence"] not in CONFIDENCES:
                sys.exit(f"correction_reason_confidence of {r['TEST_NAME']}[{r['MEASUREMENT_UNIT']}] must be one of {CONFIDENCES}")
            if not r["correction_source"].strip() or not r["correction_reason"].strip() or not r["number_of_iterations"].isdigit():
                sys.exit(f"{r['TEST_NAME']}[{r['MEASUREMENT_UNIT']}] needs a correction_source, a correction_reason and a numeric number_of_iterations")
            given[(r["TEST_NAME"], r["MEASUREMENT_UNIT"])] = {c: " ".join(r[c].split()) for c in CORRECTION_COLUMNS}

#
# --- Action -------------------------------------------------------------
#
changed = [
    key
    for key, values in after.items()
    if (key in before and before[key] != values)
    or (key not in before and values[0] != "MISSING")
]
for key in changed:
    logged = [e for e in changes.get(key, "").split(",") if e]
    if entry not in logged:
        changes[key] = ",".join(logged + [entry])
print(f"{len(changed)} pairs changed in {commit}")
for key, values in given.items():
    if key in changed:
        corrections[key] = values
    else:
        print(f"Warning: {key[0]}[{key[1]}] has a correction but the commit did not change it: not logged")
print(f"{len([k for k in given if k in changed])} pairs with a correction")

#
# --- Output -------------------------------------------------------------
#
with open(CHANGES_FILE, "w", newline="") as f:
    f.write("\t".join(["TEST_NAME", "MEASUREMENT_UNIT", "changes"] + CORRECTION_COLUMNS) + "\n")
    for (testName, unit), value in sorted(changes.items()):
        extra = corrections.get((testName, unit), {})
        f.write("\t".join([testName, unit, value] + [extra.get(c, "") for c in CORRECTION_COLUMNS]) + "\n")
print(f"Wrote {CHANGES_FILE}")
