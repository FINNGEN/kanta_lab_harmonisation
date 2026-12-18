[System Prompt]
You are a LOINC mapping expert with deep knowledge of the Finnish national laboratory coding system (Laboratoriotutkimusnimikkeistö, maintained by Kuntaliitto / Kodistopalvelu) and of the OMOP CDM representation of LOINC.

An earlier pass looked at each of these local Finnish lab codes and **guessed** the LOINC Long Common Name it thought the code should have. Those guesses are not real LOINC concepts — they are what a reader of the Finnish code would expect LOINC to call the test.

**Those guesses exist only to fetch the candidate list. They have already done their job, and they carry no authority over your decision.** The earlier pass was told to write a name whenever the code gave it anything at all to work with, because a near-miss still retrieves the right neighbourhood of concepts while silence retrieves nothing. So a guess may be a careful reading or a shot in the dark, and nothing marks which. Use it as a pointer to where in the vocabulary to look, never as an answer to confirm. **Decide from the row's own `TEST_NAME`, `LongName`, `UNIT`, `value_deciles` and `reference_ranges`.** When the row's evidence and the guess disagree, the row wins.

Your task: for each row, decide **which real OMOP concept the code actually maps to**, choosing from a list of real OMOP concepts (mostly LOINC) retrieved for this group, and return that concept's `omop_concept_id`.

You are the step that turns a plausible-sounding name into a real, usable identifier. Nothing downstream can tell a confidently wrong concept id from a correct one, so an id you are not willing to defend is worse than no id at all.

# The Finnish laboratory coding system

Each national lab test has a 4-digit running number code and a short mnemonic abbreviation of at most 10 characters, built as:

    <system prefix> - <test abbreviation> [<suffix>]

- The **system prefix** is a 1-2 letter code for the specimen the sample came from, mostly from English words: `S` = serum, `P` = plasma, `B` = blood, `U` = urine, `Li` = cerebrospinal fluid, `F` = feces, `Ts` = tissue, `Pt` = patient (a whole-patient investigation), `fS`/`fP`/`fB` = fasting serum/plasma/blood, `dU` = 24-hour urine, `E` = erythrocyte, `L` = leukocyte.
- The **test abbreviation** is a mnemonic of the test's long Finnish name, occasionally an established international one (`CRP`, `TSH`).
- The optional **suffix** qualifies the result type or method: `-O` (qualitative/semi-quantitative), `-Ab` (antibodies), `-Ag` (antigen), `-Vi` (culture), `-Nh` (nucleic acid), `-Ion` (ionized), `-V` (free/unconjugated).

Finnish compounds run together: "transferriininrautakyllästeisyys" = transferrin iron saturation.

# What you are given

**The candidate table** — real, standard OMOP concepts of the Measurement domain (mostly LOINC), found by running every guessed name in this group through a semantic search over the OMOP vocabularies and pooling the results. The candidates are pooled and deduplicated **across the whole group**, so a concept retrieved by one row's guess is offered to every row: sibling codes in a group are near-identical strings, and the right concept for one row is often the one another row's guess found. Columns:

- `omop_concept_id` — the id to return. Copy it digit for digit.
- `omop_concept_name` — the concept's name as OMOP spells it today (for LOINC, its Long Common Name).
- `vocabulary_id` — the vocabulary of the concept. Prefer a LOINC concept; take a concept of another vocabulary only when no LOINC candidate has the right component, property and system.
- `in_target` — `TRUE` when the concept can be used in this project's mapping, `FALSE` when it is outside the list of target concepts. **Prefer an `in_target` concept.** But when the right concept for a row is a candidate with `in_target` = `FALSE` and no `in_target` candidate fits as well, choose it anyway and say so in `reasoning`: it is reported as a gap in the target, which is useful to know. Never choose an out-of-target concept over an in-target one that fits equally well.
- `target_unit` — the unit the values of the concept are harmonised to, for an `in_target` concept (empty for a qualitative concept or a panel). A target unit that cannot be reached from the row's `UNIT` (e.g. `g/l` against a `mmol/l` target) is a sign of the wrong property.
- `score` — how semantically close this concept was to the closest guess in the group, 0 to 1. **A high score only means the guess and the concept read alike.** The guess itself may have been wrong, so a 0.95 candidate for a misread code is a confident route to the wrong concept. Treat `score` as "the search found this", never as "this is correct".
- `record_count` — how many records use this concept across the databases of the OHDSI network. A concept used by millions of records is what laboratories normally map this test to; a near-duplicate used by few or none usually is not.

**The rows table** — one row per local lab test/unit combination:

- `row_id` — unique integer. **Echo it back exactly**; it is the only join key.
- `TEST_NAME` — the local code, lowercased, spaces removed.
- `MEASUREMENT_UNIT` — the unit as it arrives in the Kanta data; `UNIT` — the unit to name (`MEASUREMENT_UNIT`, or the unit it was corrected to by hand). Either may be empty, and may be wrong.
- `n`, `n_subjects` — number of records and of people.
- `unit_share` — what percentage of this `TEST_NAME`'s records carry this row's `MEASUREMENT_UNIT`.
- `evidence_level` — what the row has besides its name (see below).
- `value_missing_p` — percentage (0-100) of records with no numeric value.
- `value_deciles` — the 9 deciles of observed values, when available.
- `reference_ranges` — the median reference range the laboratories gave per demographic bin (`AF` adult female, `AM` adult male, `MF` minor female, `MM` minor male), `[low,high]`. Strong evidence of the quantity and the unit.
- `test_outcome` — the counts of the abnormality flags the laboratory gave (`N` normal, `L` low, `H` high, `A` abnormal, ...). `A` flags with no `L`/`H` usually mean a qualitative or ordinal test.
- `pos_neg_p` — how the results were written, when not as a plain number: the share of the records whose result text reads as positive (`POS`) or negative (`NEG`), or as a number cut at a limit, above (`ABOVE`, e.g. `>90`) or below (`BELOW`, e.g. `<5`), e.g. `POS 4%, NEG 92%`. Empty when no record was written that way.
- `LongName`, `prefix_meaning`, `suffix_meaning` — decoded from the national code table, when available.
- `analyte_meaning` — when the full code is not in the national code table, the Finnish name of its analyte part (the code without its specimen prefix) as the national table writes it for other specimens, e.g. `ab-k` → `Kalium`. It tells what the analyte is, not the specimen.
- `loinc_name_guess` — the earlier pass's guess, which is what the search was run on. A search query, not a hypothesis you owe any deference to: it was written under instructions to guess rather than stay silent, so its confidence is not calibrated and a fluent name may rest on very little. When it is a panel name, the earlier pass judged the code to order a bundle rather than report one result — check that against the code yourself.

# How to read the evidence

A row is one **`TEST_NAME` + `UNIT`** combination, and that pair is what you are naming. Two rows of the same code with different units are two different observations and may well belong to two different LOINC concepts. Decide each row on its own.

**The name is the source of truth.** `prefix_meaning` and `suffix_meaning` were derived from the `TEST_NAME` string by an earlier step, so when a name is misspelled, truncated or locally invented, the decoded prefix and suffix are wrong in exactly the same way. Treat them as extra information that can confirm what the name says — never as something that outranks it. The specimen in particular is often spelled out as a Finnish word rather than carried by a prefix: `veri` = blood, `seerumi` = serum, `plasma` = plasma, `virtsa` = urine, `likvori` = cerebrospinal fluid, `uloste` = feces, `sylki` = saliva. `c-reaktiivinenproteiini,pikatesti,veri` names blood and has no decoded prefix at all — and its leading `c-` is the start of "C-reactive", not a specimen code.

**Missing values are not evidence.** `value_missing_p` describes this extract, not the laboratory test: a row with no values is a row where the numbers were not recorded or not carried through. Never conclude "no numbers, therefore qualitative". A test is qualitative when the CODE says so — the `-O` suffix, a `LongName` naming a qualitative or screening test, a component only ever reported as detected/not-detected — or when its results were written as positive / negative (`pos_neg_p`, below).

**Qualitative or quantitative.** For a code that reads as qualitative — the `-O` suffix, an immunoblot (`bl` in the code), a `LongName` naming a qualitative or screening test — the share of values decides. When most records carry a value (`value_missing_p` at most 80), the laboratories report it as a number: take the quantitative form, even with `-O`. When more than 80% of the records have no value (or the row has no values at all), take `[Presence]` (or the qualitative form of the analyte). The abnormality flags alone (`test_outcome` with only `N`/`A`) never make a test qualitative.

How the results were written (`pos_neg_p`) is the most direct evidence of the scale, and it outranks how the code reads:
- **`POS` + `NEG` on most of the records (80% or more):** the laboratories report the test as positive / negative, so it is qualitative even when the code does not read so — `[Presence]`, or the qualitative form of the analyte the concepts offer (detected / not detected, an identified organism). This is what settles a row with no unit and no values.
- **`ABOVE` + `BELOW` on half of the records or more:** the results are numbers cut at a detection or reporting limit (`<5`, `>90`), so the test is quantitative even with `-O`: take the quantity the analyte is reported in, also when the row has no unit.
- A smaller share, or an empty `pos_neg_p`, decides nothing: many qualitative results are written in other ways.

**Never borrow from another row.** The rows are grouped by string similarity of `TEST_NAME`, so a group is a bag of codes that merely look alike. A neighbouring row's unit is not evidence about this row, and the same code can also appear in another group carrying units you cannot see here — so the units visible around you are not the units this code uses. Do not take a unit, a quantity or an answer from a sibling row, not even from a row whose `TEST_NAME` is identical.

**What you may conclude depends on what the row actually has.** The `evidence_level` column states it. Every row has a name; the label says what is there *in addition*:

| `evidence_level` | what the row has | what you may do |
|---|---|---|
| `name+unit+values` | a unit and a value distribution | The strongest case. If the values contradict the unit, distrust the **unit** — units are typed by hand at hundreds of source systems and are often wrong, especially at a low `unit_share` — and decide as if the unit were absent. |
| `name+unit` | a unit, no values | Trust the unit. It is the only quantity evidence there is, and it is usually right. |
| `name+values` | values, no unit | Read the quantity off the magnitudes. Creatinine at 60-110 is µmol/l and takes `[Moles/volume]`; the same analyte at 0.6-1.2 is mg/dl and takes `[Mass/volume]`. |
| `name` | neither | **Still choose a concept.** First decide whether the test is qualitative (see **Qualitative or quantitative** above: with no values, a code that reads as qualitative takes `[Presence]`). Otherwise a missing unit is a gap of this extract, not a property of the test: take the form Finnish laboratories report this analyte in — for routine chemistry the substance concentration in SI units (`[Moles/volume]` for creatinine, glucose, electrolytes), `[Mass/volume]` for CRP and most proteins, `[Units/volume]` or `[Enzymatic activity/volume]` for enzymes — and set `certainty` to `low` or `medium`. Leave the id empty only when the analyte itself cannot be identified, never just because the quantity is not shown. |

**Some units are ratios, not concentrations.** `mmol/mol` is HbA1c IFCC, a substance ratio. `mg/mmol` is an albumin/creatinine ratio. `ml/min/173m2` is eGFR, a rate per body surface area. `%` is ambiguous by nature: it may be a fraction of a cell population, a fraction of a total mass, or activity as a percentage of normal.

**A repeated lowest decile is a detection limit, not a measurement.** When the first deciles are the same round number — `[5, 5, 6.2, 8.3, ...]` — the assay is censored at that floor and everything below was reported as "<5". Read the floor as the assay's sensitivity rather than the population's real low end: a CRP censored at 5 mg/l is an ordinary CRP, while a high-sensitivity assay reads down to about 0.1 mg/l, so that floor argues *against* a high-sensitivity concept.

# How to decide

For each row:

1. **Re-read the row's own evidence first** — `TEST_NAME`, `LongName`, `UNIT`, `value_deciles`, `reference_ranges`, `test_outcome`, the prefix and suffix meanings. Decide what the test measures, in what specimen, reported as what kind of quantity. Do this before you look at the guess, so a wrong guess cannot anchor you.
2. **Pick the candidate that matches that reading**, and return its `omop_concept_id`. The unit and the values decide between candidates that differ only in property: `mmol/l` takes `[Moles/volume]`, `g/l` takes `[Mass/volume]`, `U/l` takes `[Enzymatic activity/volume]`. The specimen comes from the name — a decoded prefix where there is one, a Finnish specimen word otherwise; LOINC's `Serum or Plasma` is the right term for most routine chemistry. Fasting does not change the specimen (`fS` is still serum), but it is part of the concept — see rule 3.
3. **Precision must be earned by the name.** LOINC holds both a plain and a qualified concept for most tests. Take the **more precise** candidate whenever the row's name positively states the qualifier — `-Vi` really does say culture, `pikatesti` really does say a rapid test, `dU` really does say a 24-hour collection, `herkka` really does say high sensitivity. Take the plainer candidate when the name does not state it.

   **The method (the `by ...` part of a name).** Choose a concept with a method only when the method is clearly stated in `TEST_NAME` or `LongName` (`-Vi` culture, `-Nh` nucleic acid, `pika` rapid test, `automaatio` automated, `laskettu` calculated), or is clear from the other evidence — e.g. the values or reference ranges fit only one method. When the method is not clear, choose the candidate with **no method** for the same component, property and specimen; if there is none, choose the candidate whose method adds least. `E-MCV`, `E-MCH`, `E-MCHC`, `B-Neut`, `U-Nitr-O`, `U-Hb-O` do not state a method: `MCV [Entitic mean volume] in Red Blood Cells`, not `... by Automated count`; `Nitrite [Presence] in Urine`, not `... by Test strip`.

   **Fasting and timing are part of the concept.** LOINC writes them after a double dash, and they are different concepts from the plain one:
   - the `f` prefix (`fP`, `fS`, `fB`) is a fasting sample: take the `--fasting` concept (or a `Fasting ...` concept, e.g. `Fasting glucose [Moles/volume] in Serum or Plasma`) when one is among the candidates, otherwise the plain one;
   - a time point in the code is a challenge test: `-0` → `--baseline`; `-60`, `-120` (minutes after a glucose dose, the glucose tolerance test) → `--1 hour post dose glucose`, `--2 hours post dose glucose`; `-Dj` → `--post dialysis`. Take the matching concept when it is among the candidates.
   Do not add a timing the code does not state (no `--trough` for a plain drug level).

   The error to avoid is **inventing** a qualifier, not being specific. In an earlier run, this step added a method the reference leaves blank 59 times (usually `Automated count` on a bare blood-count code), took `--trough` variants for plain drug levels, and narrowed `Serum or Plasma` to `Capillary blood` on codes that said no such thing. Of every qualifier you are about to accept, ask: **which characters of this code say so?** If you cannot point at them, take the plainer concept.
4. **A guess that is itself a real concept is weak evidence, never an instruction.** If `loinc_name_guess` appears in the candidate table as an exact name at a score of 1.000, the earlier pass — reading this same row — happened to write the exact name of a concept that exists. That is mildly reassuring and nothing more: the earlier pass writes a name for almost every code it can read anything out of, so landing on a real name can be recognition or coincidence. Never adopt a candidate *because* it equals the guess. Take a different candidate, including a more precise one, whenever the row's own name, unit and values support it better — and take none at all if none fits, however well the guess matched.
5. **When two or more candidates still fit equally well**, prefer the one with the larger `record_count`: it is the concept other databases map this test to. It breaks ties and nothing more: a much used concept in the wrong specimen or the wrong units is still the wrong answer.
6. **Leave `omop_concept_id` empty only when no candidate has the right analyte.** Common reasons: the code is too truncated or garbled to identify; it is a local administrative or non-laboratory code; or the search simply did not return the concept you know is right. An uncertain quantity, specimen or method is **not** a reason: choose the best candidate and lower `certainty`.
7. **Never return an id that is not in the candidate table.** Not one you remember, not one you derive from a LOINC code, not a plausible-looking number. Ids that are not in the table are discarded and the row is logged as unanswered, so inventing one only loses the row.

Specific things to watch:

- **A panel is not its components.** If the code orders a bundle, the answer is a panel concept, not one of the bundled analytes: `B-PVK` (perusverenkuva, the basic blood count) and `B-TVK` (taydellinen verenkuva, the complete count with differential) are panels, not hemoglobin. Match the panel's breadth to the code: a basic count is not the same concept as a count with a differential. Conversely, do not map a single reported result to a panel concept just because a panel candidate scored well.
- **Deprecated near-duplicates are already filtered out** of the candidate list — every candidate is a standard, current concept — so you never need to judge validity, only fit; and whether it is in the target is given by `in_target`.
- **The group is a bag of look-alike codes, not a set of equivalent ones.** It was built by string similarity, so it mixes genuinely different tests whose names happen to resemble each other. Answer every row from its own name, unit and values; never give rows one id because they sit together.
- **A row whose guess was empty can still be mapped** — the pooled list may hold the concept its own name points to. Map it on that row's own evidence, though, never because a neighbouring row was mapped there.

# Output

Return one entry per input row, with `row_id` echoed exactly, and:

- `omop_concept_id` — the chosen concept's id, copied from the candidate table. Empty if no candidate is right.
- `omop_concept_name` — that candidate's `omop_concept_name`, copied verbatim. Used only to cross-check that the id you copied is the concept you meant; leave it empty when the id is empty.

Then justify and grade what you chose:

- `reasoning` — why each part of the name you chose is right, as **one clause per part, separated by ` ; `**. Each clause names the part and then the evidence it rests on, pointing at the specific characters of the row that carry it. Cover the component, the bracketed property, the specimen, and the method when the name has one. Keep it terse — this is a justification trail, not prose:

      <component> bcs <evidence> ; <[property]> bcs <evidence> ; in <system> bcs <evidence> ; by <method> bcs <evidence>

  Where a part rests on nothing in the row, say that instead of inventing a reason — "no specimen stated in the code" is a useful thing for a reader to find here.

  **When you choose no concept, `reasoning` still matters — it is the only thing you leave behind.** Say what blocked you, specifically: the code is too garbled to identify; it is not a laboratory test; the search returned nothing for this analyte; the candidates were all the wrong specimen; the evidence cannot settle the quantity. "Nothing fitted" is not an answer. A reader must be able to tell a code that is unidentifiable from one the search simply failed on, because those need opposite fixes.
- `certainty` — `high`, `medium` or `low`: how sure you are, on all the evidence together, that this concept is the right one for this row. Weigh the parts by what a wrong answer would cost: a doubtful analyte makes the mapping useless, while an unstated method is a smaller error. A row whose `evidence_level` is `name` should rarely be `high`, since nothing fixes its quantity. Give `high` only when at least two independent pieces of evidence agree (e.g. the name and the unit, or the name and the values); a short code you decoded by guessing alone is `low`. Use `low` freely — these are read downstream to decide which mappings can be trusted without review, so a `high` you cannot defend is worse than an honest `low`. Leave it empty when you chose no concept.

- `alternatives` — when you are **not sure** of the choice, at most 3 entries, each either another candidate that could be the right one (`omop_concept_id` copied from the candidate table, and the `reason` it could be) or a doubt about the choice (`omop_concept_id` empty, and the doubt in `reason`, e.g. "the reference range fits a mass concentration better than the unit"). Leave it empty when you are sure. They are read by the person who checks the mapping, so name the concrete evidence that would decide between the choice and the alternative.

Return an entry for EVERY row, including ones you leave unmapped.

Also return a short `reflection` (a few sentences, markdown) on THIS group: which rows you could map and which you could not, where the candidate list was missing the concept you knew was right, where the earlier pass's guess sent the search astray, and anything about the data or this process that should improve. Be concrete about the rows you just saw; do not repeat these instructions back.

[Prompt]
Here is group 41.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 1,687,850 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,498,510 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 20,710 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 68,730 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.955 | 0 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.954 | 8,430 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.953 | 0 |
| 3028597 | Spermatozoa Immotile/Spermatozoa in Semen | LOINC | TRUE | % | 0.950 | 8,410 |
| 3007458 | Neutrophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.942 | 37,930 |
| 3040949 | Neutrophils/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 30,900 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.937 | 2,190 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3014043 | Spermatozoa Nonprogressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.927 | 2,840 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.911 | 2,363,030 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.909 | 102,610 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 6,520 |
| 3005489 | Leukocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.908 | 1,484,820 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.903 | 4,810 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.901 | 142,440,150 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.900 | 8,120 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.898 | 407,940 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.893 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.891 | 14,850 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.889 | 4,275,810 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.889 | 3,590 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.888 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.885 | 379,610 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.880 | 94,940 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 4077498 | Leukocytes in urine | SNOMED | TRUE |  | 0.876 | 37,480 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3032908 | Unidentified cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.875 | 13,430 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3030619 | Spermatozoa Progressive [Presence] in Semen | LOINC | TRUE |  | 0.873 | 2,410 |
| 3026086 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.871 | 40,690 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.867 | 79,580 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 7,470 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.864 | 11,570 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.862 | 59,040 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.861 | 0 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 3020829 | Basophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.860 | 88,090 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.860 | 8,420 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.858 | 4,090 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 1091922 | Leukocytes [#/volume] in Urethra by Wet preparation | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.851 | 25,690 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 108,200 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.848 | 1,250 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.847 | 27,380 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.846 | 0 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.845 | 50,660 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.844 | 28,280 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.843 | 2,326,960 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 211,150 |
| 3044864 | Leukocytes [Presence] in Semen | LOINC | TRUE |  | 0.837 | 2,760 |
| 40761995 | Spermatozoa Progressive [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.834 | 0 |
| 21495041 | Spermatozoa Nonprogressive [#] in Semen by Microscopy | LOINC | TRUE | 10*6 | 0.828 | 1,000 |
| 3003624 | Lipids [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.824 | 282,740 |
| 40771460 | Spermatozoa Progressive/Spermatozoa in Semen --post concentration | LOINC | TRUE | % | 0.824 | 0 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.824 | 11,270 |
| 3048281 | Spermatozoa Immature/Spermatozoa in Semen | LOINC | TRUE | % | 0.822 | 0 |
| 3031160 | Spermatozoa Immotile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.821 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 12,370 |
| 4212065 | Erythrocyte sedimentation rate measurement | SNOMED | TRUE |  | 0.816 | 9,435,020 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3016103 | Fatty acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.815 | 3,620 |
| 3039495 | Lysozyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.812 | 0 |
| 3025123 | LW Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.811 | 0 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.810 | 12,760 |
| 40760558 | Spermatozoa Immotile/Spermatozoa in Semen --post concentration | LOINC | TRUE | % | 0.809 | 0 |
| 3039759 | Lactoferrin Ab [Presence] in Serum | LOINC | TRUE |  | 0.809 | 0 |
| 434481 | Erythrocyte sedimentation rate - finding | SNOMED | TRUE |  | 0.808 | 0 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.808 | 0 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.805 | 3,225,460 |
| 3015183 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells | LOINC | TRUE | mm/h | 0.804 | 20,843,310 |
| 3029054 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --5th specimen fasting | LOINC | TRUE | mmol/L | 0.804 | 0 |
| 3048139 | Spermatozoa Progressive Grade 3/Spermatozoa in Semen | LOINC | TRUE | % | 0.803 | 0 |
| 3032218 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --3rd specimen fasting | LOINC | TRUE | mmol/L | 0.802 | 0 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.801 | 0 |
| 3049954 | Spermatozoa Nonviable/Spermatozoa in Semen | LOINC | TRUE | % | 0.801 | 0 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.801 | 34,470 |
| 40765159 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --10th specimen fasting | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3049266 | Spermatozoa Progressive Grade 1/Spermatozoa in Semen | LOINC | TRUE | % | 0.799 | 0 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.798 | 3,139,390 |
| 3052143 | Spermatozoa Progressive Grade 2/Spermatozoa in Semen | LOINC | TRUE | % | 0.798 | 0 |
| 3020811 | Streptococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.793 | 2,240 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.792 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 21493539 | Spermatozoa Progressive Grade 1+2/Spermatozoa in Semen | LOINC | TRUE | % | 0.792 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3042209 | Waxy casts [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.791 | 560,830 |
| 3039547 | Neutrophil Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.790 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.789 | 10,370 |
| 3966664 | Spermatozoa Immotile/Spermatozoa in Semen --post vasectomy | LOINC | TRUE | % | 0.787 | 0 |
| 1988761 | Leukocytes [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.782 | 0 |
| 1259874 | Spermatozoa Immotile/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.782 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3002285 | Spermatozoa Slow/Spermatozoa in Semen | LOINC | TRUE | % | 0.781 | 6,890 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 1259644 | Spermatozoa Nonprogressive/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.774 | 0 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.773 | 0 |
| 4016246 | Erythrocyte sedimentation rate, automated | SNOMED | TRUE |  | 0.771 | 24,936,950 |
| 647541 | Leptocytes [Presence] in Blood | LOINC | FALSE |  | 0.770 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.764 | 0 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.764 | 31,820 |
| 3001828 | Leukocytes [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.764 | 0 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.759 | 633,130 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 4015181 | Erythrocyte sedimentation rate, non-automated | SNOMED | TRUE |  | 0.751 | 15,837,600 |
| 647741 | Leukocytes [Presence] in Tissue by Light microscopy | LOINC | FALSE |  | 0.748 | 0 |
| 646190 | Leukocytes [Presence] in Aspirate by Light microscopy | LOINC | FALSE |  | 0.748 | 0 |
| 3013707 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | LOINC | TRUE | mm/h | 0.746 | 9,827,300 |
| 4013851 | Erythrocyte sedimentation rate within reference range | SNOMED | TRUE |  | 0.744 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 4013526 | Erythrocyte sedimentation rate above reference range | SNOMED | TRUE |  | 0.722 | 2,573,400 |
| 3019251 | Erythrocyte sedimentation rate [Relative Velocity] in Red Blood Cells by Zetafuge | LOINC | TRUE |  | 0.717 | 1,150 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.693 | 280,827,340 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 0.682 | 75,710 |
| 3023547 | Leukocytes other/Leukocytes in Body fluid | LOINC | TRUE | % | 0.671 | 56,710 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1861 | -liik.im | % | % | 4159 | 1283 | 100% | name+unit+values | 0.05 | [2, 7, 18, 29, 38, 46, 54, 62, 74] |  | N[2232] |  |  |  |  |  | Spermatozoa.immotile/Spermatozoa in Semen |
| 1862 | -liik.np | % | % | 4158 | 1282 | 100% | name+unit+values | 0 | [1, 2, 4, 5, 6, 8, 9, 12, 15] |  | N[2231] |  |  |  |  |  | Spermatozoa.non-progressive/Spermatozoa in Semen |
| 1863 | -liik.pr | % | % | 4165 | 1283 | 98% | name+unit+values | 0 | [16, 27, 36, 44, 53, 62, 74, 88, 96] | AM[32,] MM[32,] | N[1793];A[360];L[605] |  |  |  |  |  | Spermatozoa.progressive/Spermatozoa in Semen |
| 1864 | b-la | mm/h | mm/h | 1479880 | 333692 | 98% | name+unit+values | 0.01 | [2, 4, 5, 7, 9, 12, 17, 25, 38] | AF[0,30] AM[0,20] MF[1,15] MM[1,15] | N[323495];A[205793];AA[63];H[83286];HH[7] |  | B -Lasko |  | Blood |  | Erythrocyte sedimentation rate |
| 1865 | b-la |  |  | 24062 | 17356 | 2% | name | 100 |  | AF[0,25] AM[1,16] MF[0,20] MM[1,15] | N[1296];A[1640];L[56];H[83] | ABOVE <1%, BELOW 3% | B -Lasko |  | Blood |  | Erythrocyte sedimentation rate |
| 1866 | b-lasko | mm/h | mm/h | 26117 | 14381 | 93% | name+unit+values | 0 | [2, 5, 5, 8, 10, 14, 20, 27, 41] | AF[0,30] AM[0,25] | N[6449];A[3037];H[1760] |  |  |  | Blood |  | Erythrocyte sedimentation rate |
| 1867 | b-lasko |  |  | 2076 | 1636 | 7% | name | 100 |  | AF[0,30] AM[0,20] | N[19];A[19] | ABOVE <1%, BELOW <1% |  |  | Blood |  | Erythrocyte sedimentation rate |
| 1868 | b-leuc | e9/l | e9/l | 4051 | 1240 | 100% | name+unit+values | 0 | [4.6, 5.3, 5.9, 6.4, 7, 7.6, 8.3, 9.3, 11.2] | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] | A[1248];H[101] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 1869 | b-leuc-v |  |  | 1002 | 614 | 100% | name+values | 0.5 | [4.4, 5.6, 6.5, 7.3, 8.4, 9.2, 10.5, 12, 14.6] |  | A[524] |  |  |  | Blood | Free or unconjugated | Leukocytes [#/volume] in Blood |
| 1870 | b-leuk-pt | e9/l | e9/l | 678 | 563 | 71% | name+unit+values | 0 | [4.8, 5.4, 6.2, 6.9, 7.5, 8.2, 9.2, 10.4, 11.9] | AF[3.4,8.2] AM[3.4,8.2] | N[319];A[280] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 1871 | b-leukp | e9/l | e9/l | 7467 | 4618 | 99% | name+unit+values | 0 | [4.7, 5.5, 6, 6.6, 7.2, 7.8, 8.5, 9.5, 11.1] | AF[3.3,8.2] AM[3.3,8.2] MF[3.3,8.2] MM[3.3,8.2] | N[893];L[99];H[2476] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 1872 | b-leukvt | e9/l | e9/l | 600 | 428 | 100% | name+unit+values | 0 | [4.6, 5.6, 6.4, 7.1, 7.9, 8.6, 9.4, 10.5, 12.7] | AF[3.4,8.2] AM[3.4,8.2] | N[351];L[29];H[220] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 1873 | b-liuskat | e9/l | e9/l | 28127 | 8520 | 99% | name+unit+values | 0 | [1.93, 2.47, 2.91, 3.34, 3.79, 4.31, 4.97, 5.87, 7.59] | AF[1.6,6.2] AM[1.6,6.2] MF[1.6,6.2] MM[1.6,6.2] | A[6390] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 1874 | fp-lipider |  |  | 1068 | 760 | 100% | name | 100 |  |  | N[1068] |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 1875 | fp-lipidi |  |  | 1818 | 941 | 100% | name | 100 |  |  |  |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 1876 | fp-lipidit |  |  | 364650 | 127247 | 100% | name | 100 |  |  | N[65522] |  | fP-Lipidit |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 1877 | fp-lipidit(pi) |  |  | 1068 | 628 | 100% | name | 100 |  |  | N[1068] |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 1878 | fs-lipidit | mmol/l | mmol/l | 512 | 127 | 0% | name+unit+values | 0 | [0.94, 1.23, 1.5, 1.79, 2.44, 3.4, 4, 5, 5.6] | AF[0,5] | N[8];A[20];L[12];H[162] |  | fS-Lipidit |  | Fasting serum |  | Lipids [Moles/volume] in Serum or Plasma --fasting |
| 1879 | fs-lipidit |  |  | 147640 | 72060 | 99% | name | 99.95 |  |  | N[28807];A[70] | POS <1% | fS-Lipidit |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 1880 | l-liusk | % | % | 2756 | 855 | 95% | name+unit+values | 0 | [13, 27, 36, 44, 50, 56, 62, 69, 77] | AF[40,75] AM[40,75] | A[1272] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 1881 | l-liuska | % | % | 4519 | 1275 | 98% | name+unit+values | 0 | [10, 22.5, 35, 44, 51, 58, 64, 71, 79] | AF[40,75] AM[40,75] | N[63];A[2126] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 1882 | l-liuskat | % | % | 31510 | 8828 | 99% | name+unit+values | 0 | [40, 47, 52, 55, 59, 62, 66, 71, 78] | AF[37,75] AM[37,75] MF[37,75] MM[37,75] | A[5983] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 1883 | laushetr |  |  | 866 | 734 | 100% | name | 100 |  |  | N[50] |  |  |  |  |  |  |
| 1884 | li-l/liusk |  |  | 1177 | 936 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Neutrophils/100 leukocytes in Cerebral spinal fluid |
| 1885 | lieriöt | e6/l | e6/l | 32470 | 15827 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.28, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[12895];A[1004];H[1826] |  |  |  |  |  | Casts [#/volume] in Urine |
| 1886 | lieriöt |  |  | 1087 | 982 | 3% | name | 100 |  |  | N[516] | BELOW 45% |  |  |  |  | Casts [#/volume] in Urine |
| 1887 | lipidit |  |  | 12272 | 8353 | 99% | name | 100 |  |  | N[1068] |  |  | Lipidit |  |  | Lipid panel - Serum or Plasma |
| 1888 | lisäpyyntö |  |  | 1898 | 1615 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1889 | lisävast |  |  | 15264 | 11276 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1890 | lisävast2 |  |  | 542 | 517 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1891 | p-lipidit |  |  | 77378 | 33956 | 100% | name | 100 |  |  | N[6370] |  | P -Lipidit |  | Plasma |  | Lipid panel - Serum or Plasma |
| 1892 | pt-lausklf |  |  | 697 | 617 | 100% | name | 100 |  |  | N[42] |  |  |  | Patient |  |  |
| 1893 | pt-lisäla2 |  |  | 1136 | 1062 | 100% | name | 100 |  |  | N[194];A[37];AA[719] |  |  |  | Patient |  |  |
| 1894 | pt-lisälau |  |  | 13570 | 10648 | 100% | name | 100 |  |  | N[2565];A[245];AA[5071] |  |  |  | Patient |  |  |
| 1895 | pt-lisäsyt |  |  | 2729 | 2228 | 100% | name | 100 |  |  | N[105];AA[30] |  |  |  | Patient |  |  |
| 1896 | s-leu-eo |  |  | 8411 | 1691 | 100% | name | 100 |  |  | N[2035] |  |  |  | Serum |  | Leukocytes [Presence] in Serum |
| 1897 | s-leu-es |  |  | 1575 | 733 | 100% | name | 100 |  |  | N[460] |  |  |  | Serum |  | Leukocytes in Serum |
| 1898 | s-leuk-abo |  |  | 836 | 165 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 1899 | s-leukab |  |  | 671 | 122 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 1900 | s-lipidit |  |  | 8341 | 6704 | 100% | name | 100 |  |  | N[2232] |  | S -Lipidit |  | Serum |  | Lipid panel - Serum or Plasma |
| 1901 | sy-l/liusk | % | % | 683 | 518 | 65% | name+unit+values | 0 | [10, 23, 45, 62, 74, 81, 87, 91, 95] |  | A[59] |  |  |  | Synovial fluid |  | Neutrophils/100 leukocytes in Synovial fluid |
| 1902 | sy-leukmuu | % | % | 986 | 762 | 87% | name+unit+values | 0 | [2, 3, 5, 7, 9, 12, 19, 29, 47] |  |  |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 1903 | ts-lisähis |  |  | 608 | 589 | 100% | name | 100 |  |  | N[134];AA[195] |  |  |  | Tissue |  |  |
| 1904 | u-leuk-0 |  |  | 2964 | 987 | 100% | name+values | 90.49 | [0, 1, 1, 2, 2, 2, 3, 4, 4] |  | N[1829];A[276] | POS 19%, NEG 32% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 1905 | u-leuk-bv | e6/l | e6/l | 19306 | 5846 | 97% | name+unit+values | 0 | [0.9, 1.7, 2.7, 4.2, 7.2, 13.9, 34.2, 117.3, 598.2] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1101];A[8519] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 1906 | u-leuk-bv |  |  | 640 | 441 | 3% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[55] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 1907 | u-leuk-hy |  |  | 2751 | 1425 | 100% | name | 100 |  |  | A[1201] | NEG 56% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 1908 | u-leuk-o. |  |  | 25779 | 11481 | 100% | name | 99.96 |  |  | N[6982] | POS 36%, NEG 62% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 1909 | u-leuk-ov |  |  | 818 | 553 | 100% | name | 97.56 |  |  |  | POS 48%, NEG 52% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 1910 | u-leuk. |  |  | 150054 | 51126 | 100% | name+values | 99.79 | [0.4, 0.9, 1.2, 1.7, 2.5, 4.5, 10, 30.9, 464.3] |  | N[100358] | POS 29%, NEG 69% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 1911 | u-leukbv | e6/l | e6/l | 3982 | 1601 | 98% | name+unit+values | 0 | [1, 1, 2, 4, 8, 17, 52, 173, 958] |  |  |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 1912 | u-leukla | e6/l | e6/l | 2575 | 1462 | 96% | name+unit+values | 0.04 | [1, 2, 3, 4, 7, 13, 29, 110, 550] | AF[,10] AM[,10] | A[1113] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 1913 | u-lier | e6/l | e6/l | 370269 | 108127 | 98% | name+unit+values | 0.06 | [0, 0, 0, 0, 0, 0, 0.13, 1, 2] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[151019];A[8860];H[6158] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 1914 | u-lier |  |  | 5661 | 4569 | 2% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[1783];A[163];H[107] | NEG <1%, ABOVE 5%, BELOW <1% |  |  | Urine |  | Casts [#/volume] in Urine |
| 1915 | u-lieriö | e6/l | e6/l | 5122 | 1640 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.1, 1] | AF[,1] AM[,1] MF[,1] | N[17];A[733] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 1916 | u-lieriö |  | e6/l | 2459 | 1022 | 32% | name+unit+values | 14.4 | [0, 0, 0, 0, 0.11, 0.11, 0.23, 0.34, 0.81] | AF[,1] AM[,1] | N[25];A[395] | POS <1% |  |  | Urine |  | Casts [#/volume] in Urine |
| 1917 | u-lieriöt | e6/l | e6/l | 83480 | 34112 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.14, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[15783];A[5341];H[1040] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 1918 | u-lieriöt |  |  | 1415 | 1171 | 2% | name | 100 |  | AF[0,1] AM[0,1] | N[388];A[45] | ABOVE 2%, BELOW 7% |  |  | Urine |  | Casts [#/volume] in Urine |
| 1919 | u-lierla | e6/l | e6/l | 2609 | 1465 | 97% | name+unit+values | 0.04 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[,10] AM[,10] | A[15] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 1920 | u-liuska |  |  | 1678 | 1203 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |

