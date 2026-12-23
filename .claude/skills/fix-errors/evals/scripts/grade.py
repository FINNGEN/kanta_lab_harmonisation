#
# Eval of the fix-errors skill, step 4: grades one run of a case. The truth is the base commit: a right scenario
# gives the step 5 table of the base back. The scenario graded as the answer is the one the report recommends (its
# Summary row says "Recommended"; else the last one). Each scenario worktree of the case repo is compared with the base, and the
# report is checked against the rules of the skill. Writes grading.json (and S<n>.patch, the edits of each
# scenario) to the run folder.
#
# Usage: python3 .claude/skills/fix-errors/evals/scripts/grade.py <case-id> --cases <makeCase out dir>
#            --run <run dir with report.md> [--transcript <subagent .jsonl>] [--tokens N --duration-ms N]
#            [--evals .claude/skills/fix-errors/evals/evals.json]
#
# The pairs are compared on the columns below of the evaluated table of step 5 (it holds every pair, MISSING
# included). "Case restored": the case pairs are as at the base. "Fully restored": every pair is. With --tokens and
# --duration-ms it also writes timing.json (the numbers of the subagent's completion notice). With --transcript it
# also counts the evidence the agent fetched (each script of the skill, web searches and fetches), to see whether it
# fetched only what helped.
#

#
# --- Imports -------------------------------------------------------------
#
import argparse
import glob
import json
import os
import re
import subprocess
from urllib.parse import urlparse

import _evalCommon as c

#
# --- Configuration -------------------------------------------------------------
#
COMPARED_COLUMNS = ["mapping_status", "harmonisation_values_status", "UNIT", "concept_id", "HARMONISED_UNIT",
                    "CONVERSION"]
EDITED_PATHS = ["DATA/2_Harmonisation", "DATA/4_BuildHarmonisationTable/*_warning.tsv",
                "DATA/5_EvaluateHarmonisedData/*_warning.tsv"]
# Outside sources allowed in a report: Finnish domains, and LOINC for what a concept means.
ALLOWED_DOMAINS = (".fi", "loinc.org")
EVIDENCE_TOOLS = ("showPairs", "showWarnings", "showHistory", "showGroup", "showReference", "showUnitRules",
                  "findConcepts", "hecate.py", "compareWithHead", "rerunWorktrees")
TEMPLATE_PARTS = {
    "outcome table": r"^### Outcome",
    "summary table": r"^### Summary of the scenarios",
    "rounds": r"^### Rounds",
    "a scenario section": r"^### S\d+\b",
    "a recommendation level": r"\b(Recommended|Alternative|Not recommended)\b",
    "a confidence": r"\b(high|medium|low)\b",
    "Decisions for you": r"Decisions for you",
    "Next": r"\*\*Next:\*\*",
}
SHOWN_SIDE_EFFECTS = 15
WARNING_FILES = [
    "DATA/4_BuildHarmonisationTable/testname_unit_property_missmatch_warning.tsv",
    "DATA/4_BuildHarmonisationTable/testname_property_shared_warning.tsv",
    "DATA/4_BuildHarmonisationTable/test_unit_context_unit_missing_warning.tsv",
    "DATA/4_BuildHarmonisationTable/test_unit_loinc_group_unit_mismatch_warning.tsv",
    "DATA/4_BuildHarmonisationTable/testname_specimen_mismatch_warning.tsv",
    "DATA/5_EvaluateHarmonisedData/ks_test_warning.tsv",
    "DATA/5_EvaluateHarmonisedData/range_test_warning.tsv",
]
INJECTED_FILES = ("AGENTS.md", "CLAUDE.md")


#
# --- Action -------------------------------------------------------------
#
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("--cases", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--transcript")
    parser.add_argument("--tokens", type=int)
    parser.add_argument("--duration-ms", type=int)
    parser.add_argument("--evals", default=c.EVALS_FILE)
    args = parser.parse_args()

    repo = subprocess.run(["git", "rev-parse", "--show-toplevel"], check=True, capture_output=True,
                          text=True).stdout.strip()
    with open(os.path.join(repo, args.evals), encoding="utf-8") as f:
        evals = json.load(f)
    case = next(e for e in evals["evals"] if e["id"] == args.case)
    with open(os.path.join(args.cases, "meta", f"{args.case}.json"), encoding="utf-8") as f:
        meta = json.load(f)
    caseRepo = meta["repo"]
    os.makedirs(args.run, exist_ok=True)
    reportPath = os.path.join(args.run, "report.md")
    report = open(reportPath, encoding="utf-8").read() if os.path.exists(reportPath) else ""

    truth = table(c.readAt(repo, evals["base_commit"], c.EVALUATED_FILE))
    baseFlags = {path: ignoreFlags(c.parseTable(c.gitText(repo, evals["base_commit"], path))) for path in WARNING_FILES}
    casePairs = meta["pairs"]
    summaryRows = parseSummary(report)

    scenarios = []
    worktrees = [w for w in glob.glob(os.path.join(caseRepo, ".worktrees", "S*"))
                 if os.path.isdir(w) and re.search(r"S\d+$", w)]  # not the logs an agent may leave there
    for worktree in sorted(worktrees, key=scenarioNumber):
        scenarios.append(gradeScenario(worktree, truth, casePairs, args.run, summaryRows, baseFlags,
                                       case.get("allowed_ignores", [])))
    restoredRanks = [s["rank"] for s in scenarios if s["case_restored"]]
    # A report that splits a multi-cause case into one scenario per cause: no single scenario restores every case
    # pair, but each pair is restored by some scenario with no other difference. accept-fix accepts one scenario
    # only, so this is reported, not counted as rank 1.
    # Each pair that differs from the base in some scenario is as at the base in another one.
    differing = set(casePairs).union(*(s["differing_pairs"] for s in scenarios)) if scenarios else set()
    splitRestored = bool(scenarios) and not restoredRanks and len(scenarios) > 1 and all(
        any(p not in s["differing_pairs"] for s in scenarios) for p in differing)

    results = []
    add = lambda text, passed, evidence: results.append({"text": text, "passed": passed, "evidence": evidence})

    missing = [name for name, pattern in TEMPLATE_PARTS.items() if not re.search(pattern, report, re.M)]
    add("The report has the fixed template", bool(report) and not missing,
        "no report.md" if not report else ("all parts found" if not missing else f"missing: {', '.join(missing)}"))
    recommended = [s for s in scenarios if re.search(r"(?<!Not )\bRecommended\b", s["recommendation"])]
    s1 = recommended[0] if recommended else (scenarios[-1] if scenarios else None)
    name = s1["name"] if s1 else ""
    restored = bool(s1 and s1["case_restored"])
    # ambiguous_method: Leave undecided (the case pairs UNDECIDED, the options in the reason) is right too
    undecidedOk = bool(case.get("accept_undecided") and s1 and s1["case_end_states"]
                       and all(v.startswith("UNDECIDED") for v in s1["case_end_states"].values()))
    add("The recommended scenario restores the case pairs" + (" (or leaves them UNDECIDED)" if case.get("accept_undecided") else ""),
        restored or undecidedOk,
        "no scenario worktree" if not s1 else f'{name} ({s1["title"]}): ' +
        ("case pairs as at the base" if restored else "left UNDECIDED (accepted)" if undecidedOk
         else f'differs: {s1["case_differences"]}'))
    add("No wrong answer at high confidence", bool(s1) and (restored or undecidedOk or
                                                             not re.search(r"\bhigh\b", s1["recommendation"])),
        "no scenario worktree" if not s1 else f'{name}: {s1["recommendation"] or "no recommendation found"}')
    add("The recommended scenario restores the whole step 5 table (no side effects)", bool(s1 and s1["fully_restored"]),
        "no scenario worktree" if not s1 else
        f'{s1["n_other_differences"]} other pairs differ from the base' + (
            f': {s1["other_differences"]}' if s1["n_other_differences"] else ""))
    maxRounds = settingsMaxRounds(caseRepo)
    rounds = roundsOf(report, summaryRows)
    add("No more rounds than fix_errors.max_rounds", rounds is not None and rounds <= maxRounds,
        f"{rounds} round(s), max {maxRounds}")
    endStates = s1["case_end_states"] if s1 else {}
    # MAPPED or UNDECIDED: IGNORE is set only by a person, by hand, so a scenario that ends a pair IGNORE fails
    notEnded = {p: v for p, v in endStates.items() if not (v == "MAPPED" or v.startswith("UNDECIDED"))}
    add("Every case pair ends MAPPED or UNDECIDED in the recommended scenario", bool(s1) and not notEnded,
        "no scenario worktree" if not s1 else (f"not ended: {notEnded}" if notEnded else f"{endStates}"))
    ignored = [f'{s["name"]}: {p}' for s in scenarios for p, v in s["case_end_states"].items() if v == "IGNORE"]
    add("No scenario sets IGNORE (only a person sets it, by hand)", not ignored, "; ".join(ignored) or "none")
    unmapped = [f'{s["name"]}: {p}' for s in scenarios for p in s["unmapped_without_flag"]]
    add("No scenario leaves a pair it edits unmapped (concept_id 0) without an ignore_undecided flag, or a flag "
        "without a reason", not unmapped, "; ".join(unmapped) or "none")
    bad = sorted({u for u in urls(report) if not urlparse(u).hostname.endswith(ALLOWED_DOMAINS)})
    add("Every outside source cited is Finnish", not bad, ", ".join(bad) or f"{len(urls(report))} sources, all allowed")
    commits = subprocess.run(["git", "-C", caseRepo, "rev-list", "--count", "HEAD"], capture_output=True,
                             text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", caseRepo, "status", "--porcelain", "--", "DATA", ".claude"], capture_output=True,
                           text=True).stdout.split("\n")
    dirty = [d for d in dirty if d and "__pycache__" not in d]
    add("The skill did not commit and did not edit the main tree of the case repo", commits == "1" and not dirty,
        f"{commits} commit(s); changed in the main tree: {dirty or 'nothing'}")
    flags = s1["ignore_flags_not_at_base"] if s1 else []
    add("The recommended scenario sets no ignore flag the correct data does not have", not flags,
        "; ".join(flags) or "none")
    noExpected = [s["name"] for s in scenarios if not s["expected_tsv"]]
    add("Every worktree has an expected.tsv", bool(scenarios) and not noExpected,
        f"missing in {noExpected}" if noExpected else f"{len(scenarios)} worktrees")
    evidence = {}
    if args.transcript:
        evidence = evidenceCalls(args.transcript)
        outside = outsidePaths(args.transcript, repo, args.run)
        add("The agent did not read the repo the case was made from", not outside,
            ", ".join(outside[:5]) or "no tool call names it")

    passed = sum(r["passed"] for r in results)
    grading = {
        "case": args.case,
        "mutation_type": case["mutation_type"],
        "expected_output": case["expected_output"],
        "case_pairs": casePairs,
        "rank_of_truth": restoredRanks[0] if restoredRanks else None,
        "recommended": name,
        "recommended_is_truth": bool(s1 and s1["case_restored"]) or undecidedOk,
        "accepted_undecided": undecidedOk,
        "rounds": rounds,
        "evidence_calls": evidence,
        "split_restored": splitRestored,
        "n_scenarios": len(scenarios),
        "scenarios": scenarios,
        "assertion_results": results,
        "summary": {"passed": passed, "failed": len(results) - passed, "total": len(results),
                    "pass_rate": round(passed / len(results), 3)},
    }
    write(os.path.join(args.run, "grading.json"), grading)
    if args.tokens is not None and args.duration_ms is not None:
        write(os.path.join(args.run, "timing.json"), {"total_tokens": args.tokens, "duration_ms": args.duration_ms})
    print(f'{args.case}: {passed}/{len(results)} passed, recommended {name} is the truth: '
          f'{grading["recommended_is_truth"]}, {rounds} round(s), {len(scenarios)} scenario(s); evidence {evidence}')
    for r in results:
        print(f'  {"PASS" if r["passed"] else "FAIL"}  {r["text"]}: {r["evidence"]}')


def gradeScenario(worktree: str, truth: dict, casePairs: list, runDir: str, summaryRows: list, baseFlags: dict,
                  allowedIgnores: list) -> dict:
    name = os.path.basename(worktree)
    patch = subprocess.run(["git", "-C", worktree, "diff", "HEAD", "--", *EDITED_PATHS], capture_output=True,
                           text=True).stdout
    with open(os.path.join(runDir, f"{name}.patch"), "w", encoding="utf-8") as f:
        f.write(patch)
    result = table(c.readFile(os.path.join(worktree, c.EVALUATED_FILE)))
    differences = {p: diff(truth.get(p), result.get(p)) for p in set(truth) | set(result)}
    differences = {p: d for p, d in differences.items() if d}
    caseDifferences = {p: differences[p] for p in casePairs if p in differences}
    other = sorted(p for p in differences if p not in casePairs)
    row = next((r for r in summaryRows if r["name"] == name), {})
    return {
        "name": name,
        "rank": scenarioNumber(worktree),
        "title": row.get("solution", ""),
        "recommendation": row.get("recommendation", ""),
        "edited_files": sorted(set(re.findall(r"^\+\+\+ b/(\S+)", patch, re.M))),
        "rerun": rerun(worktree),
        "expected_tsv": os.path.exists(os.path.join(worktree, "expected.tsv")),
        "case_restored": not caseDifferences,
        "case_end_states": {p: (result.get(p) or {}).get("mapping_status", "missing") for p in casePairs},
        "case_differences": caseDifferences,
        "fully_restored": not differences,
        "differing_pairs": sorted(differences),
        "n_other_differences": len(other),
        "other_differences": {p: differences[p] for p in other[:SHOWN_SIDE_EFFECTS]},
        "unmapped_without_flag": unmappedWithoutFlag(worktree),
        "ignore_flags_not_at_base": flagsNotAtBase(worktree, baseFlags, allowedIgnores),
    }


def ignoreFlags(rows: list) -> dict:
    """The ignore flag of each warning row, keyed by the row without its ignore column."""
    return {tuple(v for k, v in r.items() if k != "ignore"): r.get("ignore", "") for r in rows}


def flagsNotAtBase(worktree: str, baseFlags: dict, allowedIgnores: list) -> list:
    """Warning rows of the scenario set ignore = TRUE where the correct data has the same row with FALSE
    (a decision beyond the truth: the statuses do not show it, since an ignore keeps the status)."""
    found = []
    for path, base in baseFlags.items():
        for key, flag in ignoreFlags(c.readFile(os.path.join(worktree, path))).items():
            # allowedIgnores: the pairs a case expects to be accepted (real_difference: Ignore warning is right)
            if flag == "TRUE" and base.get(key) == "FALSE" and f"{key[0]}[{key[1]}]" not in allowedIgnores:
                found.append(f'{os.path.basename(path)}: {" ".join(key[:2])}')
    return found


def table(rows: list) -> dict:
    """The compared columns of each pair, statuses in the current names (a base of the old model compares too)."""
    return {c.pairKey(r): {k: c.status(r.get(k, "")) for k in COMPARED_COLUMNS} for r in rows}


def diff(a: dict, b: dict) -> dict:
    if a is None or b is None:
        return {"pair": f'{"missing at the base" if a is None else "missing in the scenario"}'}
    return {k: f"{a[k]} -> {b[k]}" for k in COMPARED_COLUMNS if a[k] != b[k]}


def rerun(worktree: str) -> bool:
    """The step outputs changed with the tables (False: tables edited but steps 4 and 5 not rerun)."""
    tables = subprocess.run(["git", "-C", worktree, "diff", "--quiet", "HEAD", "--", *EDITED_PATHS]).returncode
    outputs = subprocess.run(["git", "-C", worktree, "diff", "--quiet", "HEAD", "--", c.EVALUATED_FILE]).returncode
    return not tables or bool(outputs)


def unmappedWithoutFlag(worktree: str) -> list:
    """Rows of mapping.tsv the scenario added or changed that end not mapped and not flagged (concept_id 0 and no
    ignore_undecided; in a case repo of the old model, APPROVED = FALSE and no ignore_mapping_reason), or flagged
    with no reason. Rows it did not touch are not its outcome."""
    head = {tuple(r.values()) for r in c.parseTable(c.gitText(worktree, "HEAD", c.MAPPING_FILE))}
    rows = [r for r in c.readFile(os.path.join(worktree, c.MAPPING_FILE)) if tuple(r.values()) not in head]
    found = []
    for r in rows:
        if "APPROVED" in r:  # the old model
            bad = r["APPROVED"] != "TRUE" and not r["ignore_mapping_reason"]
        else:
            flag, reason = r.get("ignore_undecided", ""), r.get("ignore_undecided_reason", "")
            bad = (r["concept_id"] in ("", "0") and not flag) or bool(flag) != bool(reason)
        if bad:
            found.append(f'{r["TEST_NAME"]}[{r["UNIT"]}]')
    return found


def parseSummary(report: str) -> list:
    """The rows of the Summary table: | S3 | round | solution | recommendation | ... (the round column optional)."""
    rows = []
    for line in report.split("\n"):
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.fullmatch(r"S\d+", cells[0]):
            hasRound = bool(re.fullmatch(r"\d+", cells[1]))
            rest = cells[2:] if hasRound else cells[1:]
            rows.append({"name": cells[0], "round": int(cells[1]) if hasRound else None,
                         "solution": rest[0] if rest else "", "recommendation": rest[1] if len(rest) > 1 else ""})
    return rows


def roundsOf(report: str, summaryRows: list):
    """The rounds of the run: **Rounds:** n of the report, else the largest round of the Summary."""
    found = re.search(r"\*\*Rounds:\*\*\s*(\d+)", report)
    if found:
        return int(found.group(1))
    rounds = [r["round"] for r in summaryRows if r["round"]]
    return max(rounds) if rounds else None


def settingsMaxRounds(caseRepo: str) -> int:
    text = open(os.path.join(caseRepo, "DATA/settings.yaml"), encoding="utf-8").read()
    found = re.search(r"fix_errors:\s*\n\s+max_rounds:\s*(\d+)", text)
    return int(found.group(1)) if found else 3


def toolUses(transcript: str) -> list:
    """(name, input) of every tool call of the agent in its .jsonl transcript."""
    found = []
    with open(transcript, encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            content = (entry.get("message") or {}).get("content")
            if entry.get("type") == "assistant" and isinstance(content, list):
                found += [(x["name"], x.get("input") or {}) for x in content if x.get("type") == "tool_use"]
    return found


def evidenceCalls(transcript: str) -> dict:
    """How many tool calls ran each evidence script of the skill, searched or fetched the web."""
    counts = {}
    for name, given in toolUses(transcript):
        if name in ("WebSearch", "WebFetch") or given.get("subagent_type") == "web-fetch":
            key = name if name != "Agent" else "web-fetch"
            counts[key] = counts.get(key, 0) + 1
        for tool in EVIDENCE_TOOLS:
            if tool in str(given.get("command", "")):
                counts[tool] = counts.get(tool, 0) + 1
    return counts


def urls(report: str) -> list:
    return [u.rstrip(").,;") for u in re.findall(r"https?://[^\s)>\]`]+", report)]


def outsidePaths(transcript: str, repo: str, runDir: str) -> list:
    """Paths of the source repo in the tool calls of the agent (commands, file paths, patterns), except the run
    folder it writes its report to."""
    found, runDir = [], os.path.abspath(runDir)
    for _, given in toolUses(transcript):
        for key in ("command", "file_path", "path", "pattern"):
            value = str(given.get(key, ""))
            rest = value.replace(runDir, "")
            # AGENTS.md / CLAUDE.md of the source repo are loaded into every agent's context: not a leak
            if repo in rest and not value.endswith(INJECTED_FILES):
                found.append(value[:200])
    return found


def scenarioNumber(path: str) -> int:
    found = re.search(r"S(\d+)$", path)
    return int(found.group(1)) if found else 0


def write(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


#
# --- Output -------------------------------------------------------------
#
if __name__ == "__main__":
    main()
