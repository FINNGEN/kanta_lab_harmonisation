# From DF13 to DF14.0: mapping the Kanta lab tests with LLMs and agents

## Abstract

**Problem.** The Kanta lab data holds 28,775 lab tests, each a lab test code with its unit (280,959,631 records).
Each one has to be mapped to an OMOP concept with a harmonised unit and, when its unit differs from the harmonised
unit, its values have to be converted too. The harmonisation therefore needs two tables: one of mappings to concepts
and one of value conversions. In DF13 the mapping was made by hand and covered 5,647 lab tests. Mapping every lab test
by hand is not feasible, and the distribution is very skewed: the 12,094 lab tests with more than 100 records hold
99.8% of the records. DF14.0 therefore aims at those 12,094, and the values of a lab test are checked only when it has
at least 1,000 values and 60 subjects.

**Approach.** First, this repository was built to hold the whole harmonisation and to set the guardrails around it.
Two tables define the harmonisation, one maps each lab test to a concept and the other converts its values, together
with tables that fix errors at either end: in the Kanta lab tests (a wrong or missing unit) and in the OMOP concepts (a
missing or wrong harmonised unit). A pipeline validates these tables and checks every mapping against a set of rules
and against the real distribution of the values, every error type is documented with its possible fixes, and every
change is committed and logged, so that a later fix sees what was tried before and does not go back and forth. With these guardrails in place, LLMs and agents could create and update the tables and fix the errors
within them. Three LLM techniques were applied, each on what the one before left:

1. an **LLM mapping workflow**, a fixed pipeline of four steps, proposed a concept for each of the 12,094 lab tests:
   the lab tests are grouped by the similarity of their names, an LLM guesses the LOINC name of each one, the guesses
   are searched in an OMOP concept search engine (Hecate), and the LLM chooses among the concepts found;
2. **human-in-the-loop agentic fixing**: a person, with an AI coding agent that compared the mappings, grouped the
   cases into patterns and applied the decisions, worked in three steps: the lab tests whose concept changed between
   two runs of the workflow, where one of the two answers must be wrong, took one of them by rules on the LLM's
   confidence and the errors; the differences with the DF13 hand mapping were reviewed for the largest lab tests and
   the recurring decisions turned into rules for the rest; and the errors the pipeline detected were grouped by common
   cause, so that one decision fixed many lab tests at once;
3. an **autonomous agentic loop**: an agent with tools (to read the values, warnings and history of a lab test, find
   candidate concepts, search Finnish lab catalogues, and test each candidate fix by rerunning the pipeline on a copy of
   the repository) and written procedures worked through every remaining error,
   unmapped lab test and values warning on its own, until each lab test was mapped or left undecided for a person.

Both the workflow and the agent were developed with evals built from the DF13 hand mapping.

**Results.** DF14.0 maps 12,996 lab tests (98.8% of the records), against 5,647 (94.4% of the records) in DF13. No lab
test is left in error (235 in DF13), and none with more than 100 records is left unmapped. 1,065 lab tests (0.3% of the
records) are left undecided, each with its reason and options, for a person to review. Of the 1,455 mapped lab tests
whose values could be compared (79.9% of the records), 1,332 agree with their reference.

## Results

`mapping_status` at each step: pairs, and records in millions. Each step starts from the result of the one before.
DF13 is the hand mapping, evaluated by the pipeline on the same Kanta data.

| Step | Commit | MAPPED | UNDECIDED | IGNORE | ERROR | NOT-MAPPED | MISSING |
|---|---|---:|---:|---:|---:|---:|---:|
| 0. DF13 (hand mapping) | [`66c7b4b`][66c7b4b] | 5,647 (265.2) | – | 238 (2.0) | 235 (3.8) | 262 (0.8) | 22,393 (9.2) |
| 1. LLM mapping workflow | [`aa023ae`][aa023ae] | 11,581 (271.9) | – | 238 (2.0) | 621 (4.5) | 16,335 (2.6) | – |
| 2a. Stability errors | [`72cade0`][72cade0] | 11,890 (273.2) | – | 238 (2.0) | 595 (4.2) | 16,052 (1.6) | – |
| 2b. Manual mapping differences | [`72b856e`][72b856e] | 11,978 (276.5) | – | 238 (2.0) | 507 (0.9) | 16,052 (1.6) | – |
| 2c. Batch error fixing | [`6e3a1e7`][6e3a1e7] | 12,355 (277.3) | – | 239 (2.0) | 130 (0.1) | 16,051 (1.6) | – |
| 3. Autonomous agentic loop (DF14.0) | [`3a5f35f`][3a5f35f] | 12,996 (277.7) | 1,065 (0.9) | 239 (2.0) | 0 | 14,475 (0.4) | – |

`harmonisation_values_status` of the `MAPPED` pairs. A pair is compared only when it has at least 1,000 values and 60
subjects, and at least two other pairs to compare with:

| Step | AGREE | WARNING | DISAGREE | Error: values with missing units |
|---|---:|---:|---:|---:|
| 0. DF13 (hand mapping) | 820 | 122 | 8 | 7 |
| 1. LLM mapping workflow | 1,123 | 145 | 9 | 57 |
| 2a. Stability errors | 1,135 | 148 | 9 | 57 |
| 2b. Manual mapping differences | 1,150 | 161 | 11 | 57 |
| 2c. Batch error fixing | 1,209 | 172 | 14 | 57 |
| 3. Autonomous agentic loop (DF14.0) | 1,332 | 115 | 8 | 1 |

The pairs of each records stratum by status, at each step (bars: 0 DF13, 1 LLM mapping workflow, 2a-2c
human-in-the-loop fixing, 3 autonomous agentic loop; the strata and colours of "Status per volume" in the dashboard).
The pairs with 50 records or fewer (13,229 pairs, out of scope and almost unchanged) are left out of the plot:

![Status of the pairs per records stratum at each step](statusByVolume.png)

- **The LLM mapping workflow does the bulk.** It maps most of the pairs with more than 100 records in one run: in the
  strata between 100 and 5,000 records the bars turn from grey to green at step 1.
- **The human-in-the-loop fixing removes the errors** that matter by records: ERROR goes from 4.5M records to 0.1M
  over steps 2a to 2c, while the number of mapped pairs changes little.
- **The autonomous loop finishes the pairs with more than 100 records**: no grey is left above 100 records, and what
  could not be decided is purple (`UNDECIDED`) instead.
- **Only the two top strata have AGREE** (dark green): with fewer than 1,000 values a pair has no deciles to compare,
  and it is "Mapped, no values to compare".
- **Below 100 records little changes.** Those pairs were out of scope; the ones mapped there are mostly DF13 hand
  mappings and other units of a larger `TEST_NAME`.

The counts and the plot are made by [`plotStatusBySnapshot.R`](plotStatusBySnapshot.R) from the step 5 table at each
commit ([`statusBySnapshot.tsv`](statusBySnapshot.tsv), [`statusByVolume.tsv`](statusByVolume.tsv)).

## The problem

Each `TEST_NAME [MEASUREMENT_UNIT]` pair of the Kanta lab data has to be mapped to an existing `concept_id
[harmonised_unit]` of the OMOP vocabulary ([README, Problem](../../README.md#problem)), such that:

- the `TEST_NAME` has the same meaning as the `concept_name` (the same LOINC axes: component, property, system, ...);
- the `UNIT` is compatible with the `harmonised_unit`, so the values can be converted;
- the Kanta values, once converted, are in the same distribution as the other values of the concept and of its LOINC
  Group, and so are their reference ranges.

The `TEST_NAME`s are written by Finnish labs in the national naming convention (`p-krea`, `b-hb`, `u-gluk-o`: a
specimen prefix, the analyte, a suffix), with many local spellings, panels, orders and administrative codes. The
target is every standard OMOP `Measurement` concept, with its LOINC axes, its LOINC Groups and the unit its values
are harmonised to, built from the FinnGen OMOP vocabulary and lab2clean ([3_Target](../../SCRIPTS/3_Target/README.md)).

The repository does not work with the Kanta events, only with a summary of them made in the secure environment
([0_KantaAgregatedData](../../SCRIPTS/1_Input/0_KantaAgregatedData/README.md)): for each pair, its records and
subjects, the deciles of its values, the median reference ranges per sex and age bin, the abnormality flags, and the
share of results written as positive, negative, above or below a limit. Counts of 5 subjects or fewer are removed.

| | Pairs | Records |
|---|---:|---:|
| All pairs | 28,775 | 280,959,631 |
| More than 100 records (the scope of DF14.0) | 12,094 | 99.8% |
| At least 1,000 records | 4,109 | |
| Mapped by hand in DF13 | 5,647 | 94.4% |

## The harmonisation table and its checks

Before any LLM was used, the repository was set up so that a mapping can be tested and an error has a known fix. The
main [README](../../README.md) describes it in full; this section gives what the rest of the document relies on.

### The harmonisation table

The harmonisation table holds everything needed to go from a Kanta `TEST_NAME [MEASUREMENT_UNIT] (value)` to its
`concept_id [harmonised_unit]` and harmonised value ([README, Harmonisation table](../../README.md#harmonisation-table)).
It is built from the hand-edited tables of `DATA/2_Harmonisation/`
([2_Harmonisation](../../SCRIPTS/2_Harmonisation/README.md)), the only place where the mapping is decided:

```mermaid
flowchart LR
    S["TEST_NAME<br>[MEASUREMENT_UNIT]<br>(value)"] -- unitFix.tsv --> F["TEST_NAME<br>[UNIT]<br>(value)"]
    F -- mapping.tsv --> C["concept_id<br>[UNIT]<br>(value)"]
    C -- unitHarmonisation.tsv --> D["concept_id<br>[harmonised_unit]<br>f_conversion(value)<br>LOINCgroup"]
    D --harmonisedUnitOverwrite.tsv--- E[OMOP<br>lab2clean<br>rules]
```

| Table | Role | Example |
|---|---|---|
| `unitFix.tsv` | fixes the input | a `MEASUREMENT_UNIT` that is wrong or missing in Kanta (`-neut[%]` holds fractions → `ratio`) |
| `mapping.tsv` | connects | `TEST_NAME [UNIT]` → `concept_id`, with the flag `ignore_undecided` (`UNDECIDED` or `IGNORE`) and its reason |
| `unitHarmonisation.tsv` | connects | `UNIT` → `harmonised_unit`, by a factor or a formula in `X`, per LOINC property or per concept |
| `harmonisedUnitOverwrite.tsv` | fixes the target | a target unit that is missing or wrong in lab2clean (CA 125 in `[arb'U]` → U/mL) |
| `specimenSystems.tsv` | feeds a check | the `has_system` values each prefix of a `TEST_NAME` (`b`, `p`, `u`, ...) can map to |

The source (`1_Input`) and the target (`3_Target`) are never edited. Besides these tables, a person (or an agent) can
accept a reviewed warning with its `ignore` flag in the warning tables of steps 4 and 5.

### The pipeline and the statuses

The pipeline ([SCRIPTS](../../SCRIPTS/README.md)) validates the tables and joins them into the harmonisation table
([4_BuildHarmonisationTable](../../SCRIPTS/4_BuildHarmonisationTable/README.md)), applies it to the Kanta summary and
compares the harmonised values of each pair with the other pairs of its LOINC Group
([5_EvaluateHarmonisedData](../../SCRIPTS/5_EvaluateHarmonisedData/README.md)), and shows the result in a dashboard
([7_BuildDashboard](../../SCRIPTS/7_BuildDashboard/README.md)). Every pair gets a `mapping_status`
([README, Harmonisation workflow](../../README.md#harmonisation-workflow)):

| `mapping_status` | Meaning | What to do |
|---|---|---|
| `MISSING` | the pair is not in `mapping.tsv` | add it |
| `NOT-MAPPED` | the pair has no concept yet (`concept_id` = `0`) | map it |
| `ERROR:<reason>` | the pair has a concept, and the pipeline finds an error in it | fix it |
| `MAPPED` | the pair has a concept and no error | done |
| `UNDECIDED` | its errors could not be fixed yet; the reason says why and gives the options | a person reviews it |
| `IGNORE` | left out on purpose, with the reason; **set only by a person** | none |

### The errors

The mapping errors are rule checks of step 4 ([README, Errors and suggested fixes](../../README.md#errors-and-suggested-fixes));
each has a label, a source and its possible solutions:

| Error | The pipeline finds | Usual solutions |
|---|---|---|
| `MissingConceptId` | the concept is not a standard `Measurement` concept of the target | remap |
| `PropertyUnitMismatch` | the unit does not fit the property of the concept (a % for a count per litre) | remap; fix the unit (`unitFix.tsv`); add the rule |
| `SharedProperty` | one `TEST_NAME` in different units on different concepts of the same property | make the units agree on one concept |
| `MissingConversion` | no conversion from the unit to the target unit, or no target unit | add the rule; add a target unit (`harmonisedUnitOverwrite.tsv`) |
| `LoincGroupUnitsMissmatch` | the pairs of one LOINC Group end in different units | pick one unit; remap |
| `SpecimenMismatch` | the specimen of the concept does not fit the prefix of the `TEST_NAME` (`b-k` on a serum concept) | remap; add the system to `specimenSystems.tsv`; accept the warning |

### The values checks

Only `MAPPED` pairs with at least 1,000 values and 60 subjects (`DATA/settings.yaml`) have deciles to compare. Each is
compared with its reference, the median deciles of the other `MAPPED` pairs of its LOINC Group (or concept) in the same
harmonised unit:

- **Values mismatch**: a Kolmogorov-Smirnov statistic (`KS`) on the deciles: AGREE under 0.5, WARNING from 0.5 to 0.8,
  DISAGREE over 0.8; and a WARNING when the median is shifted by a factor 2 or more (|`log10_D5`| ≥ 0.3).
- **Reference ranges mismatch**: the share of the pair's records whose harmonised reference range is within a factor
  1.5 of the reference range of the same sex and age bin; a WARNING when under 80%.
- **Error: values with missing units**: a `MAPPED` pair with values but no unit, so they cannot be converted.

A reviewed finding whose difference is real (another population, a point-of-care test, a one-sided range) is
accepted with `ignore` = `TRUE` in `ks_test_warning.tsv` or `range_test_warning.tsv`.

### Tracking the changes

Every change to a pair is logged in `DATA/6_TrackChanges/TestCodeUnitChanges.tsv`
([6_TrackChanges](../../SCRIPTS/6_TrackChanges/README.md)): the commits that changed it, the `correction_source`
(the step of this document), the `correction_reason`, its confidence and the number of iterations. The details of
each change are in the body of its commit, and the dashboard shows them in the hover of the Mapping Notes.

The history is also what keeps the fixes from going in circles. Every decision is one commit of the tables, with the
case report (the evidence, the options tried and why one was chosen) in its body. Before a person or an agent fixes a
pair again, the history of each of its rows is read first: the values the row has had, the commit that set each one,
and a `CIRCLE` flag when a value comes back after it was changed (`showHistory.py` of the `fix-errors` skill). A row
is never set back to a value it had before (A → B → A) unless the evidence that changed it is shown wrong, so a later
attempt starts from what was already tried instead of repeating it.

These guardrails are what make the LLM techniques usable: a proposal of an LLM or an agent enters only through the
same tables, and the pipeline tells whether it holds.

## Agentic techniques

The three techniques differ in who decides the next step:

| Technique | Who decides the next step | What the LLM does | Applied to |
|---|---|---|---|
| 1. LLM mapping workflow | the code: fixed steps | two calls per group of pairs: guess a name, then choose a concept | the 12,094 pairs with more than 100 records |
| 2. Human-in-the-loop agentic fixing | a person | the agent compares, finds the patterns and applies the decisions | the differences and errors left by step 1 |
| 3. Autonomous agentic loop | the agent, within written procedures | gathers evidence, tests fixes, decides and commits | every remaining error, not-mapped pair and values warning in scope |

### 1. LLM mapping workflow

Code: [Batch_AgentMapping](../../SCRIPTS/Batch_AgentMapping/README.md). Pull requests: [#1][pr1] (pairs over 500
records), [#3][pr3] (pairs over 100 records), [#4][pr4] (one full run).

#### How it works

Instead of asking an LLM for a concept directly, the workflow narrows the space in three steps, two of them with an
LLM:

| Step | What it does |
|---|---|
| [`1_GroupCodes`](../../SCRIPTS/Batch_AgentMapping/1_GroupCodes/README.md) (code) | gathers the evidence of each pair (the Kanta summary; the national lab code list for its long name and analyte; the meaning of its prefix and suffix) and groups the pairs by the string distance of what their `TEST_NAME` measures (the `group_key`: the national analyte name, else the code without its specimen prefix), in groups of at most 60 `TEST_NAME`s and 150 pairs |
| [`2_GuessLoincName`](../../SCRIPTS/Batch_AgentMapping/2_GuessLoincName/README.md) (LLM, one call per group) | guesses the LOINC long common name of each pair, `<Component> [<Property>] in <System> by <Method>`, as a search query |
| [`3_FindConceptId`](../../SCRIPTS/Batch_AgentMapping/3_FindConceptId/README.md) (code, then LLM, one call per group) | searches each guess in Hecate (standard `Measurement` concepts, up to 10 per guess with a score of at least 0.5), pools the candidates of the group, and has the LLM choose one per pair, with the reason per LOINC axis, a confidence (high, medium, low) and up to 3 alternatives |

A group gives the LLM context: a neighbour helps to read a truncated or run-together name, and to tell apart the same
analyte in another specimen. The answers are validated in code: a concept that was not among the candidates of its
group is discarded, and the names and units come from the target, not from the model. The current mappings are never
shown to the LLM. The answers are cached per group, with the exact prompt, so a run can be reproduced. The result is a
table of proposals; it was copied into `mapping.tsv` with the batch columns (`group_id`, `confidence`, `reason`,
`alternative_mapping`), which the later techniques read.

#### How it was developed

The choices of the workflow were decided by evals ([evals](../../SCRIPTS/Batch_AgentMapping/evals/README.md),
[designChoices.md](../../SCRIPTS/Batch_AgentMapping/designChoices.md)). The DF13 hand mapping was the reference: the
eval set `mapped-1` is its 5,647 `MAPPED` pairs, mapped again by the workflow and graded against their DF13 concept
(`exact`, `same_group` when the two concepts share a LOINC Group, or the axis that differs).

- **The reference is not the truth.** Where two models agreed against the DF13 concept (11% of the pairs), the DF13
  concept was often the wrong one, or both were acceptable. Method-only differences reflect an inconsistent policy of
  the hand mapping, so `same_group` is reported apart.
- **The model.** The same 50 groups (1,423 pairs) with each model:

  | Model | Exact | Exact or same_group | No concept | Cost (USD) |
  |---|---:|---:|---:|---:|
  | Gemini 2.5 Flash | 68.5% | 72.6% | 3.4% | 2.7 |
  | Gemini 3 Flash (preview) | 72.1% | 76.8% | 1.6% | 3.0 |
  | **Gemini 4 Hydrogen** | **75.1%** | **80.0%** | 2.2% | 10.4 |
  | Gemini 4 Neon | 75.0% | 80.5% | 1.1% | 25.7 |

  Gemini 4 Hydrogen (on Vertex AI): as good as Neon at 40% of its cost and a third of its time.
- **The prompt rules**, from the error patterns of each iteration (exact 63% → 75%, no concept 13% → 2% over seven
  iterations, with the model change): a method only when the code states it; fasting and challenge times are part of
  the concept; a name-only pair still gets a concept; a code that reads as qualitative (`-O`, an immunoblot) is
  `[Presence]` only when more than 80% of its values are missing; 80% of the results written as positive / negative
  means qualitative, 50% written above / below a limit quantitative; a pair with no unit takes the concept of its
  `TEST_NAME` with a unit, unless it reads as qualitative or as a panel. Rejected: rules that would overfit the evals or
  leak the answer into them.
- **The grouping.** A string distance on the `group_key` (F1 0.25 against 0.22 on the raw `TEST_NAME`) at no cost; an
  LLM grouping was far better (F1 0.80) but too expensive for a step that only gives context.
- **The group size.** From 1 to 100 names per call the quality is the same (within the noise of two identical runs),
  the cost per pair falls 4 times, and calls of more than about 160 pairs never come back from the choice step:
  hence 60 names and 150 pairs.

#### The DF14.0 run

The workflow was first run in two parts (pairs over 500 records, [#1][pr1]; over 100 records, [#3][pr3]), then once
from scratch with the improved panel rules ([#4][pr4], [`f7a1836`][f7a1836], copied into `mapping.tsv` in
[`aa023ae`][aa023ae]). The run of DF14.0:

| | |
|---|---|
| Pairs | 12,094 (10,005 `TEST_NAME`s) in 281 groups (median 35 names and 43 pairs per group) |
| Evidence of a pair | name only 6,585; with values 5,265; with a long name in the national code list 2,508 |
| Hecate | 17,005 distinct candidate concepts, 828 of them not in the target |
| Pairs with a concept | 10,773 (89%): high 5,837, medium 4,048, low 888 confidence |
| Model and cost | Gemini 4 Hydrogen, 10 calls in parallel; USD 81 (USD 25 to guess the names, USD 56 to choose) |

Result: 11,581 pairs `MAPPED` (96.8% of the records), 621 in `ERROR` (4.5M records).

### 2. Human-in-the-loop agentic fixing

In this technique a person drives and the agent (Claude Code) does the work: it compares, classes the cases, finds the
patterns, shows the evidence, and applies the fixes the person decides, one decision for many pairs. Each fix goes
through the hand-edited tables and the pipeline, and is logged with its `correction_source`.

#### 2a. Stability errors

Pull request: [#6][pr6]. Logged source: "Errors from stability check".

The workflow was run twice on the pairs over 100 records: a first iteration in two runs ([#1][pr1], [#3][pr3]) and a
second full run with improved panel rules ([#4][pr4]). A **stability error** is a pair whose concept differs between
the two iterations: either a change on purpose (a panel order mapped to one of its analytes) or noise of the model,
with a different prompt and other neighbours in the call; either way one of the two answers is wrong. 1,599 pairs
changed (5.6% of the pairs, 4.2% of the records). The agent classed them by kind of change, comparing the two concepts
in the target:

| Kind of change | Pairs | Records |
|---|---:|---:|
| newly mapped (0 → concept) | 207 | 252,831 |
| lost its concept (concept → 0) | 303 | 1,120,413 |
| analyte, panel or another panel | 192 | 7,339,910 |
| different analyte (`has_component`) | 444 | 1,622,311 |
| different specimen, property, method, scale or time | 449 | 1,427,576 |
| other | 5 | 1,983 |

Decision, by the first rule that applies: the answer with the higher LLM confidence; with the same confidence, the one
with no error; then an order of the errors; otherwise the second iteration. 464 pairs took the first iteration back
(the 13 `IGNORE` pairs among them were left as they were).

Result: `MAPPED` 11,581 → 11,890; 289 pairs got back the concept the second run had lost; NOT-MAPPED records 2.6M →
1.6M.

#### 2b. Manual mapping differences

Pull request: [#7][pr7]. Logged source: "Manual mapping differences".

The mapping was compared with the DF13 hand mapping on the same pairs:

| Kind of difference | Pairs | % records |
|---|---:|---:|
| same concept | 4,591 | 82.1% |
| not in the hand mapping | 22,393 | 3.3% |
| different concept, same LOINC Group (the harmonised values do not change) | 347 | 4.5% |
| different concept, another LOINC Group or none | 935 | 9.0% |
| mapped by one only, both not mapped, or `IGNORE` in both | 509 | 1.0% |

The agent classed the differences by the LOINC axis that differs and built a review page with, for each pair, the hand
and the workflow concept, how they differ, the status of each option and a first guess. The person reviewed the top
100 pairs by records; the doubts that came back for many pairs were decided once:

| Pattern | Decision |
|---|---|
| HbA1c in mmol/mol | DF13: one concept in %, with the IFCC to NGSP conversion; 37 pairs out of error |
| By test strip or automated count, or no method | workflow: a method only when the code states it (145 pairs) |
| One option in `SpecimenMismatch` | the option with no error (17 pairs to DF13) |
| Ionized calcium adjusted to pH 7.4 or not | DF13, from the naming of the Finnish labs (HUS, NordLab) |
| Cholesterol ratios, mass or molar | DF13: Mass Ratio, which has a harmonised unit |
| Oxyhemoglobin in % | DF13: Fractional oxyhemoglobin |

The lessons of the top 100 became rules for the other 1,014 differences: when both options work the workflow concept
is usually right (42 of the 49 pairs picked one by one); the DF13 concept wins when the workflow one cannot be
harmonised (no LOINC Group or harmonised unit, a property that does not fit the unit); a lab convention not in the name
needs Finnish evidence; a decision is made per pair of concepts, not per code.

Result: ERROR 595 → 507 pairs, and 4.2M → 0.9M records.

#### 2c. Batch error fixing

Pull request: [#8][pr8]. Logged source: "Batch error fixing".

The agent grouped the 507 errors by their common causes (the prefix of the code and the specimen of the concept; the
property and the unit), so that one decision fixes many pairs instead of fixing each pair alone. The patterns and
decisions:

| Pattern | Decision | Pairs out of error |
|---|---|---:|
| Specimens a prefix plainly covers missing in `specimenSystems.tsv` | added | 54 |
| Plasma code (`cp-`, `ap-`, `vp-`) on a whole-blood concept | moved to the plasma concept (the letter of the code is the specimen reported) | 32 |
| Blood code (`b-`) on a serum or plasma concept | per group: remapped, or warning accepted (blood bank codes: no blood concept in LOINC) | 48 |
| Other specimen mismatches | wrong concept remapped, or warning accepted when LOINC has no concept of that specimen | 26 |
| A unit that means "no unit" (`1`, `form`, `osuus`) | the unit fixed per test in `unitFix.tsv` | 52 |
| Kit arbitrary units (`eiu`, `ru/ml`, ...), and an amount (`mg`, `mmol`) for a 24 h rate | relabelled to arbitrary units; per-collection concept or conversion | 48 |
| A unit of another property, written wrongly in the source, or with no rule | fixed per test, or the rule added | 50 |
| Concepts with no target unit | a target unit in `harmonisedUnitOverwrite.tsv` | 34 |
| One code on several concepts of a property | one concept per `TEST_NAME` | 32 |

Result: ERROR 507 → 130 pairs (85,703 records); `SpecimenMismatch`, `MissingConversion` and `SharedProperty` reach 0.

### 3. Autonomous agentic loop

Skills: [`fix-errors`](../../.claude/skills/fix-errors/SKILL.md), [`accept-fix`](../../.claude/skills/accept-fix/SKILL.md).
Pull request: [#10][pr10]. Logged sources: "Fix errors one by one" and "Map NOT-MAPPED by records".

#### How it works

The agent is given a list of pairs, tools and written procedures, and is left to work alone until each pair is
`MAPPED` or `UNDECIDED`. One call of `fix-errors` is one case: a few related pairs, worked through in rounds.

```
pairs + hints
 └─ 0 local pull: status, batch mapping, warnings, history (always, once for all the pairs)
    1 reason:  what is the problem of each pair, and what would settle it?
    2 fetch:   only that, cheapest source first
    3 propose: one or more fixes (scenarios)
    4 test:    one git worktree each, rerun the pipeline, compare with HEAD
    5 judge:   MAPPED -> done; not settled and rounds left -> back to 1; otherwise UNDECIDED (options + reason)
    6 present: one case report
```

- **Tools** ([`scripts/`](../../.claude/skills/fix-errors/scripts/)): evidence from the repository (the pairs and their
  values, their warnings, their history, the reference of a values check, the unit rules, the other pairs of their
  batch group with the workflow's reasons and Hecate candidates), concept search in the target and in Hecate, and the
  web, with outside evidence only from Finnish sources (lab catalogues, the national code list). The repository is
  read first; the web and Hecate only when it cannot settle the case.
- **Procedures**: how to read each error and which fixes it calls for
  ([references/errors.md](../../.claude/skills/fix-errors/references/errors.md)), how to test each candidate fix
  (scenario) in its own git worktree with the pipeline rerun, how to compare the result with the current mapping (side
  effects on other pairs included), and how to decide. At most 3 rounds of scenarios per case
  (`fix_errors.max_rounds`).
- **Guardrails**: the agent edits only the hand-edited tables and the `ignore` flags, never sets a row back to a value
  it had before without new evidence, and never sets `IGNORE`: a pair that is not a lab result (sample tubes, fees,
  packages) is left `UNDECIDED` with "Suggest IGNORE (reason)". A problem in the code or the input data is reported, not
  fixed.
- **Accept**: `accept-fix` merges the chosen scenario, reruns the pipeline, checks that the result is the one tested,
  commits it with the case report as the commit body, and logs each pair with the reason, its confidence and the
  number of rounds.

#### How it was developed

The skill was developed with evals ([evals](../../.claude/skills/fix-errors/evals/README.md)): correct pairs (`MAPPED`,
values AGREE, a high batch confidence or a DF13 hand mapping) were broken on purpose by a change to a hand-edited table
(a wrong specimen or property, a deleted mapping or rule, a wrong factor, a removed `IGNORE`, ...), the pairs were given
to the skill in a copy of the repository with no history and the workflow's answer hidden, and the run was graded by
whether its recommended scenario gives back the original outputs. Three iterations, each changing the skill from the
retrospectives of the one before:

| Iteration | Cases | What they test | Restored | Mean time per case | Mean tokens per case |
|---|---:|---|---:|---:|---:|
| 1 | 9 | the basic mutations, two causes in one case, a real difference that must be kept | 9/9 | 2.1 min | 68k |
| 2 | 7 | a second fix needed after the first, a pair with no batch group, a split concept | 7/7 | 2.5 min | 74k |
| 3 | 7 | misleading evidence: a wrong hint, a confident wrong batch answer, a code that is not a lab test | 7/7 | 2.9 min | 80k |

#### How it was run

A script ran one agent per case, one after the other, each committing its case before the next started. The agent
picked its scenario itself: the user delegated that choice. The loop worked through three lists, in this order:

1. the 130 pairs in `ERROR`, largest first by records;
2. the `NOT-MAPPED` pairs with more than 100 records, largest first, with the related pairs (the other units of the
   same `TEST_NAME`, spellings of the same test, codes of one panel);
3. the `MAPPED` pairs with at least 1,000 values whose values are DISAGREE, WARNING or have missing units, one LOINC
   Group at a time: each was fixed, accepted with an `ignore` flag and a stated reason (screening against monitoring
   codes, point-of-care against lab, a reference range given as one bound), or left as it is.

144 cases were committed in 14 hours (from 16:57 on 22 December to 07:10 on 23 December 2026), a case every 5 minutes
(median). By `correction_source` (2 cases were logged with none):

| Source | Cases | Pairs logged | Confidence high / medium / low | Rounds 1 / 2 |
|---|---:|---:|---|---|
| Fix errors one by one | 117 | 1,302 | 988 / 310 / 4 | 1,171 / 131 |
| Map NOT-MAPPED by records | 25 | 543 | 324 / 213 / 6 | 449 / 94 |

Result: ERROR 130 → 0; `NOT-MAPPED` pairs with more than 100 records → 0 (1.6M → 0.4M records left, all in pairs with
100 records or fewer); `MAPPED` 12,355 → 12,996; 1,065 pairs `UNDECIDED` (622 of them "Suggest IGNORE"). Values:
missing units 57 → 1, DISAGREE 14 → 8, WARNING 172 → 115, AGREE 1,209 → 1,332; accepted warnings, 39 of the KS test and
70 of the range test. The one pair left with missing units, `-cyp4f2[]`, is a genotype test whose values are codes;
the pipeline does not treat genotype concepts as qualitative yet.

## Technical notes

- **What the LLMs see.** Only the codes, units and the aggregates of the Kanta summary (counts, deciles, reference
  ranges), never person-level data. The workflow calls Gemini on the Vertex AI `global` endpoint, which has no EU data
  residency.
- **The mapping of DF13 is not shown to the models.** The workflow never sees the current mappings, and the evals of
  both the workflow and the skill hide the answer (no git history, no batch answer for the broken pairs).
- **Reproducibility.** Every decision is a commit of the hand-edited tables, with the case report in its body; every
  changed pair is in `TestCodeUnitChanges.tsv`; the workflow caches each group's prompt and answer.
- **Review by a person.** The reasons and confidences of each pair are in the hover of its Mapping Notes in the
  dashboard; a commit can be reverted on its own.
- **Cost.** USD 81 for the LLM calls of the DF14.0 run of the workflow (USD 10-26 per eval run); the agent runs used
  Claude Code.

## Left to do

- **Review the 1,065 `UNDECIDED` pairs** (877,010 records): each has its reason and options; the 622 "Suggest IGNORE"
  pairs need a person to set `IGNORE`.
- **The pairs with 100 records or fewer** (14,475 not mapped, 0.2% of the records) were out of scope.
- **The values of the pairs with fewer than 1,000 values** are not compared.

[66c7b4b]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/66c7b4b
[aa023ae]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/aa023ae
[f7a1836]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/f7a1836
[72cade0]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/72cade0
[72b856e]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/72b856e
[6e3a1e7]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/6e3a1e7
[3a5f35f]: https://github.com/FINNGEN/kanta_lab_harmonisation/commit/3a5f35f
[pr1]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/1
[pr3]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/3
[pr4]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/4
[pr6]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/6
[pr7]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/7
[pr8]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/8
[pr10]: https://github.com/FINNGEN/kanta_lab_harmonisation/pull/10
