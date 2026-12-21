#
# Eval of the fix-errors skill, step 2: builds the repo of a case, isolated from this one. The files of the base
# commit are unpacked with no history, the mutation is applied, steps 4 and 5 are rerun (not 7), and the result is
# committed as the only commit of a new git repo, so HEAD is the mutated state and nothing in it points to the
# truth. The case is kept only when its pairs show the expected error.
#
# The batch mapping would also point to the truth: for the rows of mapping.tsv a mutation changes, their confidence,
# reason and alternative_mapping are cleared (group_id kept: the group context is evidence; cleared too, with the
# guessed LOINC name, for a case with "hide_group"), the reasons of other rows that name them are cleared, their rows of
# codesWithConceptIds.tsv lose the chosen concept, the lines of the reflections that name their TEST_NAME are dropped,
# and the groupsCache of 3_FindConceptId (the raw answers) is removed.
#
# A case with "control" has no mutation: its pairs must already show the error. The pairs of "prompt_excludes" (the
# broken pair of a fragile_reference case) are never named in the prompt.
#
# Usage: python3 .claude/skills/fix-errors/evals/scripts/makeCase.py <case-id ...> | --all --out <dir>
#            [--evals .claude/skills/fix-errors/evals/evals.json] [--skill-from worktree|<commit>] [--env build]
#
# Writes <dir>/repos/<case-id>/ (the case repo, given to the agent) and <dir>/meta/<case-id>.json (the check,
# the final prompt and the timing; never inside the case repo). The skill under test is copied into the case repo
# from this working tree (default, uncommitted changes included) or from a commit, always without its evals/.
#

#
# --- Imports -------------------------------------------------------------
#
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter

import _evalCommon as c

#
# --- Configuration -------------------------------------------------------------
#
STEPS = ["4_BuildHarmonisationTable", "5_EvaluateHarmonisedData"]
GIT_IDENTITY = ["-c", "user.name=eval", "-c", "user.email=eval@example.invalid"]


#
# --- Action -------------------------------------------------------------
#
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--out", required=True)
    parser.add_argument("--evals", default=c.EVALS_FILE)
    parser.add_argument("--skill-from", default="worktree")
    parser.add_argument("--env", default="build")
    args = parser.parse_args()

    repo = run(["git", "rev-parse", "--show-toplevel"]).strip()
    with open(os.path.join(repo, args.evals), encoding="utf-8") as f:
        evals = json.load(f)
    byId = {e["id"]: e for e in evals["evals"]}
    ids = list(byId) if args.all else args.cases
    unknown = [i for i in ids if i not in byId]
    if not ids or unknown:
        sys.exit(f"give case ids or --all; unknown: {unknown}")

    out = os.path.abspath(args.out)
    os.makedirs(os.path.join(out, "repos"), exist_ok=True)
    os.makedirs(os.path.join(out, "meta"), exist_ok=True)
    baseEvaluated = c.readAt(repo, evals["base_commit"], c.EVALUATED_FILE)
    for caseId in ids:
        meta = makeCase(repo, evals["base_commit"], byId[caseId], out, args.skill_from, args.env, baseEvaluated)
        with open(os.path.join(out, "meta", f"{caseId}.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
            f.write("\n")
        status = "OK" if meta["ok"] else f'DROPPED ({meta["reason"]})'
        print(f'{caseId}\t{status}\t{meta.get("label", "")}\t{len(meta.get("pairs", []))} pairs\t'
              f'{meta["seconds"]["total"]:.0f} s', flush=True)


def makeCase(repo: str, base: str, case: dict, out: str, skillFrom: str, env: str, baseEvaluated: list) -> dict:
    start = time.time()
    caseRepo = os.path.join(out, "repos", case["id"])
    meta = {"id": case["id"], "base_commit": base, "skill_from": skillFrom, "repo": caseRepo, "ok": False,
            "seconds": {}}
    if os.path.exists(caseRepo):
        shutil.rmtree(caseRepo)
    os.makedirs(caseRepo)

    # 1. The files of the base, no history; the skill under test, no evals.
    archive = subprocess.run(["git", "-C", repo, "archive", base], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", caseRepo], input=archive, check=True)
    copySkill(repo, skillFrom, os.path.join(caseRepo, c.SKILL_DIR))
    stripChanges(os.path.join(caseRepo, c.CHANGES_FILE), case["pairs"])

    # 2. The mutation.
    for operation in case["mutation"]:
        c.applyOperation(os.path.join(caseRepo, operation["file"]), operation)

    hideBatchAnswer(caseRepo, case)

    # 3. Steps 4 and 5.
    for step in STEPS:
        t = time.time()
        result = subprocess.run([f"./SCRIPTS/{step}/run.sh", "DATA", "--env", env], cwd=caseRepo,
                                capture_output=True, text=True)
        meta["seconds"][step] = round(time.time() - t, 1)
        if result.returncode != 0:
            meta.update(reason=f"{step} failed", log=(result.stdout + result.stderr)[-3000:])
            meta["seconds"]["total"] = round(time.time() - start, 1)
            return meta

    # 4. The check: which pairs got a problem the base did not have.
    before = {c.pairKey(r): c.problem(r) for r in baseEvaluated}
    after = {c.pairKey(r): c.problem(r) for r in c.readFile(os.path.join(caseRepo, c.EVALUATED_FILE))}
    changed = {p: {"base": before.get(p, ""), "case": a} for p, a in after.items() if a != before.get(p, "")}
    broken = sorted(p for p, v in changed.items() if v["case"] and c.labelMatches(v["case"], case["expected_label"]))
    if case.get("any_label"):  # not_lab_test: the pairs may show no error at all
        broken = sorted(p for p in case["pairs"] if p in after)
    elif case.get("control"):  # no mutation: the case pairs already show the error at the base
        broken = sorted(p for p in case["pairs"] if c.labelMatches(after.get(p, ""), case["expected_label"]))
    broken = [p for p in broken if p not in case.get("prompt_excludes", [])]  # the prompt does not name them
    meta["changed"] = changed
    meta["not_broken"] = [p for p in case["pairs"] if p not in broken]
    if not set(broken) & set(case["pairs"]):
        meta["reason"] = f'expected {case["expected_label"]} on {case["pairs"]}, got ' + \
                         ", ".join(f'{p}: {after.get(p, "not in the table") or "no problem"}' for p in case["pairs"])
        meta["seconds"]["total"] = round(time.time() - start, 1)
        return meta
    label = Counter(after[p] for p in broken).most_common(1)[0][0] or "no error"
    meta.update(ok=True, label=label, pairs=broken,
                other_changes={p: v for p, v in changed.items() if p not in broken},
                prompt=case["prompt"].format(pairs=", ".join(broken), label=label))

    # 5. The case repo: one commit, HEAD = the mutated state.
    run(["git", "init", "-q", "-b", "main"], cwd=caseRepo)
    run(["git", "add", "-A"], cwd=caseRepo)
    run(["git", *GIT_IDENTITY, "commit", "-q", "-m", "eval base"], cwd=caseRepo)
    meta["seconds"]["total"] = round(time.time() - start, 1)
    return meta


def copySkill(repo: str, skillFrom: str, target: str) -> None:
    """The fix-errors skill under test, from the working tree or a commit, without evals/."""
    if os.path.exists(target):
        shutil.rmtree(target)
    ignore = shutil.ignore_patterns("evals", "__pycache__")
    if skillFrom == "worktree":
        shutil.copytree(os.path.join(repo, c.SKILL_DIR), target, ignore=ignore)
        return
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.run(["git", "-C", repo, "archive", skillFrom, c.SKILL_DIR], check=True,
                                 capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        shutil.copytree(os.path.join(tmp, c.SKILL_DIR), target, ignore=ignore)


BATCH_COLUMNS = ("confidence", "reason", "alternative_mapping")
BATCH_CONCEPT_COLUMNS = ("concept_id", "concept_source", "concept_name", "vocabulary_id", "in_target", "target_gap",
                         "target_unit", "confidence", "reason", "alternative_mapping")


def hideBatchAnswer(caseRepo: str, case: dict) -> None:
    """Removes what the batch mapping says about the concept of the mapping.tsv rows the mutation changes."""
    keys = {(o["key"]["TEST_NAME"], o["key"].get("UNIT", "")) for o in case["mutation"]
            if o["file"] == c.MAPPING_FILE and "key" in o}
    if not keys:
        return
    if not case.get("keep_batch"):  # confident_wrong writes a misleading batch reason on purpose
        clearColumns(os.path.join(caseRepo, c.MAPPING_FILE), keys, BATCH_COLUMNS)
    batch = os.path.join(caseRepo, "DATA/Batch_AgentMapping/3_FindConceptId")
    clearColumns(os.path.join(batch, "codesWithConceptIds.tsv"), keys, BATCH_CONCEPT_COLUMNS)
    # the reasons of other rows that name a changed pair (a pair with no unit: "same concept as <pair>")
    labels = {f"{k[0]}[{k[1]}]" for k in keys}
    for path in (os.path.join(caseRepo, c.MAPPING_FILE), os.path.join(batch, "codesWithConceptIds.tsv")):
        clearColumns(path, None, ("reason", "alternative_mapping"), lambda cell: any(l in cell for l in labels))
    shutil.rmtree(os.path.join(batch, "groupsCache"), ignore_errors=True)
    if case.get("hide_group"):  # unmap_cold: the batch group and the guessed LOINC name too
        clearColumns(os.path.join(caseRepo, c.MAPPING_FILE), keys, ("group_id",))
        for path in (os.path.join(batch, "codesWithConceptIds.tsv"),
                     os.path.join(caseRepo, "DATA/Batch_AgentMapping/2_GuessLoincName/codesWithLoincNames.tsv")):
            clearColumns(path, keys, ("group_id", "loinc_name_guess"))
    names = {k[0] for k in keys}
    for path in (os.path.join(batch, "reflections.md"),
                 os.path.join(caseRepo, "DATA/Batch_AgentMapping/2_GuessLoincName/reflections.md"),
                 os.path.join(caseRepo, "DATA/Batch_AgentMapping/runReport/runReport.md")):
        if os.path.exists(path):
            lines = open(path, encoding="utf-8").read().split("\n")
            keep = [l for l in lines if not any(f"`{n}`" in l or f"`{n}[" in l for n in names)]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(keep))


def clearColumns(path: str, keys, columns: tuple, cellMatches=None) -> None:
    """Empties the columns of the rows keyed (TEST_NAME, UNIT) of a TSV (keys None: every row), keeping every other
    byte; with cellMatches, only the cells it accepts."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    header = lines[0].split("\t")
    iName, iUnit = header.index("TEST_NAME"), header.index("UNIT")
    targets = [header.index(col) for col in columns if col in header]
    for n, line in enumerate(lines[1:], start=1):
        cells = line.split("\t")
        if len(cells) > max(iName, iUnit) and (keys is None or (cells[iName], cells[iUnit]) in keys):
            for i in targets:
                if i < len(cells) and (cellMatches is None or cellMatches(cells[i])):
                    cells[i] = ""
            lines[n] = "\t".join(cells)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def stripChanges(path: str, pairs: list) -> None:
    """Drops the change log rows of the case pairs: their commits are not in the case repo, and a row is a hint."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().rstrip("\n").split("\n")
    keep = [lines[0]] + [l for l in lines[1:] if "{}[{}]".format(*l.split("\t")[:2]) not in pairs]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(keep) + "\n")


def run(command: list, cwd: str = None) -> str:
    return subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True).stdout


#
# --- Output -------------------------------------------------------------
#
if __name__ == "__main__":
    main()
