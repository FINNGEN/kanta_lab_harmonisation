---
name: ask-mapping
description: Use when someone asks about the Kanta lab harmonisation (FinnGen) - how a Finnish lab code TEST_NAME[unit] (e.g. p-krea[umol/l], b-hb) is mapped to an OMOP / LOINC concept and why, which lab codes go to a concept_id, what a mapping_status, error or warning of a pair means, how a mapping changed over time - or wants a filtered link to the Kanta harmonisation dashboard, or to report a wrong mapping as a GitHub issue. Read-only - it answers from the tables and the history of the repository, never edits them.
---

# Ask about the Kanta lab mapping

The repository [FINNGEN/kanta_lab_harmonisation](https://github.com/FINNGEN/kanta_lab_harmonisation) maps the
Finnish lab codes of Kanta (`TEST_NAME`, e.g. `p-krea`, with its unit) to OMOP concepts (LOINC) and a harmonised
unit. Its dashboard is published at https://finngen.github.io/kanta_lab_harmonisation/ (one page per release,
`master/<VERSION>/`, and the latest work, `development/`). This skill answers questions about that mapping with the
evidence of the repository, links to the dashboard filtered to what it talks about, and drafts issues.

**Read-only.** Never edit a file of the repository, never run a pipeline step, never commit, push or create a
worktree. A fix is proposed as an issue (section 5); the maintainers apply it with their own skills.

## 1. Get the repository, at the version of the dashboard

The answers must match the dashboard the person is looking at. The help panel of the dashboard (the "Connect to Claude"
bubble after its title) shows the commit it was built from; a published dashboard also has it in `<dashboard URL>/info.txt`
(`commit=<hash>`).

- Inside a clone of the repository (the current directory has `DATA/2_Harmonisation/mapping.tsv` and
  `.claude/skills/fix-errors/scripts/`): use it as it is. If the person names another commit, say that the answer
  is for the working tree (`git log -1 --format='%h %ad'`).
- Otherwise, a local copy (the repository is public, about 50 MB; a full clone, because the history is evidence):

```bash
REPO="${KANTA_LAB_REPO:-$HOME/.cache/kanta_lab_harmonisation}"
[ -d "$REPO/.git" ] || git clone --quiet https://github.com/FINNGEN/kanta_lab_harmonisation.git "$REPO"
git -C "$REPO" fetch --quiet origin
git -C "$REPO" checkout --quiet --detach "<commit>"   # the dashboard's commit; else origin/master (latest release)
```

  To find the commit from a dashboard URL: `curl -s <dashboard URL without the ?query>/info.txt`.
  If the clone fails (no network in the sandbox, e.g. claude.ai): tell the person that code execution needs
  network access to `github.com` (in claude.ai, the code execution settings); as a last resort they can download the
  repository as a ZIP from GitHub and attach it (then there is no git history: use
  `DATA/6_TrackChanges/TestCodeUnitChanges.tsv` for the history).

Run every command below from the root of the repository (`cd "$REPO" && ...`). Say once, at the start of the
answer, which version you read (release from the first heading of `NEWS.md`, and the short commit).

## 2. Find what the question is about

Write a lab test and its unit as `TEST_NAME[unit]` (never `TEST_NAME | unit`). Codes and units are written as a
Finnish lab writes them (lower case, Finnish analyte names: `p-krea` creatinine, `b-hb` haemoglobin, `-neut`
neutrophils). The evidence scripts take terms of four kinds: an exact pair `p-krea[umol/l]`, a `/regex/` on
`TEST_NAME[MEASUREMENT_UNIT]`, a number (a `concept_id` or a LOINC Group `group_concept_id`), or a part of
`TEST_NAME` (`krea`; `a|b` for two). Put `--` before a term that starts with `-`.

## 3. Gather the evidence (only what the question needs)

```bash
S=.claude/skills/fix-errors/scripts
python3 $S/showPairs.py <terms>          # status, units, concept, values tests (KS, ranges), specimen,
                                         #   batch confidence / reason / alternatives, rows of mapping.tsv, unitFix.tsv
python3 $S/showWarnings.py <terms>       # every warning of the pairs, with its message and whether it is ignored
python3 $S/showHistory.py <terms>        # every value the pair's rows had, the commit that changed it, the cases logged
git show <hash>                          # the body of a commit: the case report that changed the pair, and why
python3 $S/showGroup.py <terms> [--full] # the batch group: the codes mapped together, and the batch's reasoning
python3 $S/showReference.py <terms>      # what the pair's values are compared with (a values error)
python3 $S/showUnitRules.py <concept_id|has_property> [--unit U]   # the unit conversions that apply
python3 $S/findConcepts.py <word> [...]  # concepts of the target (to name a concept, or look for another)
```

Which to run:

| Question | Evidence |
|---|---|
| What is `X[u]` mapped to? Which codes go to concept `N`? | `showPairs.py` |
| Why this concept? | `showPairs.py` (batch reason, confidence, alternatives), then `showHistory.py` and `git show` of the commits that changed it (the case report, with the evidence that decided), `showGroup.py` for how its siblings were mapped |
| Why `ERROR`, `UNDECIDED`, `IGNORE`, a warning? | `showPairs.py`, `showWarnings.py`, the `ignore_undecided_reason`; the label in `README.md`, "Errors and suggested fixes" |
| Why do its values disagree? | `showPairs.py` (KS, `log10_D5`, `range_match`), `showReference.py`, `showUnitRules.py` |
| When / why did it change? | `showHistory.py`, `git show`, `DATA/6_TrackChanges/TestCodeUnitChanges.tsv` |
| What does a status, a column or a step mean? | `README.md` ("Harmonisation workflow", "Errors and suggested fixes"), `SCRIPTS/<step>/README.md`, `.claude/skills/fix-errors/references/` |

The `mapping_status` of a pair: `MAPPED` done; `NOT-MAPPED` (`concept_id` 0) not mapped yet; `MISSING` not in
`mapping.tsv`; `ERROR:<reason>` the pipeline finds an error; `UNDECIDED` its errors could not be fixed yet, the
reason says why; `IGNORE` left out on purpose by a person.

Outside evidence only when the person asks for it or the repository cannot answer: Finnish sources only (Finnish
lab catalogues, the national lab test code list), never risteys.finngen.fi (it is built from this harmonisation).
Cite only pages you opened.

## 4. Answer

- Lead with the answer in one or two sentences, in plain words; then the evidence that supports it, each item with
  its source (the table and column, or the commit `abc1234`). Summarise tables, do not paste them; show a small
  table only when the person asks for a list (e.g. the codes of a concept, with records and status).
- Say what the evidence does not settle. Do not invent a reason the repository does not hold: when no case or
  reason was recorded, say so.
- End with a dashboard link filtered to the pairs of the answer.

**Dashboard links.** Base: the dashboard URL the person gave, else
`https://finngen.github.io/kanta_lab_harmonisation/master/<VERSION>/` (`<VERSION>` the first heading of `NEWS.md`
on `master`) or `.../development/`. Parameters (`SCRIPTS/7_BuildDashboard/README.md`, "URL parameters"): `tab`
(`summary`, `table`, `input`, `target`), and one filter per column of the Mapping Table, named by its label without
spaces and symbols (`testcodeunit`, `status`, `omopconcept`, `groupconceptid`, `nrecords`, `ks`, ...), with the
value typed in its filter box: text matches anywhere, `|` between alternatives, `/.../` a regular expression, numbers
`>0.5`, `0.2..0.5`. URL-encode the values:

```bash
python3 -c 'import sys,urllib.parse as u; print(sys.argv[1]+"?"+u.urlencode({"tab":"table","testcodeunit":sys.argv[2]}))' \
  "https://finngen.github.io/kanta_lab_harmonisation/master/df14.0/" '/^p-krea\[/'
```

Examples: one test, all units `testcodeunit=/^p-krea\[/`; the codes of a concept `omopconcept=3020564`; the open
errors `status=error&nrecords=>1000`.

## 5. Report a wrong mapping (an issue)

When the person thinks a mapping is wrong, or asks to suggest a fix:

1. Gather the evidence of section 3 for the pairs, and say plainly whether the repository supports the change, is
   neutral, or contradicts it (e.g. the siblings in the batch group all took the current concept). The person decides
   whether to report it.
2. Draft the issue and show it:
   - Title: `Mapping: <TEST_NAME[unit]> <short problem>` (e.g. `Mapping: u-krea[mmol/l] should be urine creatinine`).
   - Body: the dashboard version and commit; the pairs (`TEST_NAME[unit]`, records, status, current concept with its
     name); what is wrong and the proposed change (a `concept_id`, a unit, `UNDECIDED`, ...); the evidence, with
     sources (commits, tables, Finnish pages opened); what the evidence does not settle; the filtered dashboard link.
     Add "Drafted with the ask-mapping skill" at the end.
3. Give a link that opens it prefilled (works everywhere; the person submits it on GitHub):

```bash
python3 -c 'import sys,urllib.parse as u; print("https://github.com/FINNGEN/kanta_lab_harmonisation/issues/new?"+u.urlencode({"title":sys.argv[1],"body":open(sys.argv[2]).read()}))' \
  "<title>" body.md
```

   Keep the link under about 7000 characters: shorten the evidence, never drop the pairs or the proposed change.
   In Claude Code with `gh` logged in, you may offer `gh issue create --repo FINNGEN/kanta_lab_harmonisation
   --title ... --body-file body.md` instead, and run it only when the person says yes.

Never say an issue was created unless `gh` printed its URL. Pull requests are not drafted here: a change of
`mapping.tsv` needs the pipeline rerun, which the maintainers do from the issue.
