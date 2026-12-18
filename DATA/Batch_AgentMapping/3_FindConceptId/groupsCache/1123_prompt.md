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
Here is group 1123.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.965 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.949 | 0 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.935 | 10,660 |
| 40760410 | HLA-B [Type] by High resolution | LOINC | TRUE |  | 0.933 | 4,580 |
| 40760418 | HLA-DQB1 [Type] by High resolution | LOINC | TRUE |  | 0.932 | 4,220 |
| 40760409 | HLA-A [Type] by High resolution | LOINC | TRUE |  | 0.928 | 3,250 |
| 40762110 | HLA-DPB1 [Type] by High resolution | LOINC | TRUE |  | 0.926 | 1,920 |
| 40760412 | HLA-DRB1 [Type] by High resolution | LOINC | TRUE |  | 0.922 | 3,250 |
| 46236302 | HLA-C [Type] by High resolution typing | LOINC | TRUE |  | 0.916 | 3,220 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.906 | 3,540 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 40760416 | HLA-Cw [Type] by High resolution | LOINC | TRUE |  | 0.905 | 1,700 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.901 | 142,440,150 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 926,070 |
| 40760413 | HLA-DRB3 [Type] by High resolution | LOINC | TRUE |  | 0.890 | 3,250 |
| 40762112 | HLA-DQA1 [Type] by High resolution | LOINC | TRUE |  | 0.888 | 0 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 36032310 | HLA-C [Type] in Donor by High resolution | LOINC | TRUE |  | 0.876 | 0 |
| 36031588 | HLA-DPB1 [Type] in Donor by High resolution | LOINC | TRUE |  | 0.874 | 0 |
| 40760414 | HLA-DRB4 [Type] by High resolution | LOINC | TRUE |  | 0.874 | 3,250 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.872 | 2,770 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 40760415 | HLA-DRB5 [Type] by High resolution | LOINC | TRUE |  | 0.870 | 3,250 |
| 3046192 | HLA-DRB1 SBT [Type] by High resolution | LOINC | TRUE |  | 0.867 | 0 |
| 36031277 | HLA-A [Type] in Donor by High resolution | LOINC | TRUE |  | 0.867 | 0 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 3043317 | HLA-DQB1 SBT [Type] by High resolution | LOINC | TRUE |  | 0.864 | 1,110 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 36031384 | HLA-C [Type] by Low resolution | LOINC | TRUE |  | 0.862 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 3043232 | HLA-B SBT [Type] by High resolution | LOINC | TRUE |  | 0.862 | 0 |
| 46236982 | HLA-A [Type] by Low resolution | LOINC | TRUE |  | 0.862 | 11,720 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 36031648 | HLA-DRB1 [Type] in Donor by High resolution | LOINC | TRUE |  | 0.861 | 0 |
| 36032089 | HLA-B [Type] in Donor by High resolution | LOINC | TRUE |  | 0.860 | 0 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 36031809 | HLA-DQB1 [Type] in Donor by High resolution | LOINC | TRUE |  | 0.859 | 0 |
| 46236612 | HLA-DQB1 [Type] by Low resolution | LOINC | TRUE |  | 0.859 | 11,830 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3047015 | HLA-C SBT [Type] by High resolution | LOINC | TRUE |  | 0.854 | 0 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 46236983 | HLA-B [Type] by Low resolution | LOINC | TRUE |  | 0.853 | 25,530 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.852 | 20,710 |
| 36031457 | HLA-DPB1 [Type] by Low resolution | LOINC | TRUE |  | 0.852 | 0 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 108,200 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 45,150 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.844 | 77,850 |
| 46236611 | HLA-DRB [Type] by Low resolution | LOINC | TRUE |  | 0.843 | 0 |
| 36032238 | HLA-DRB1 [Type] by Low resolution | LOINC | TRUE |  | 0.841 | 10,890 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.840 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.839 | 0 |
| 36031581 | HLA-DPB1 [Type] in Donor by Low resolution | LOINC | TRUE |  | 0.838 | 0 |
| 3046063 | HLA-A SBT [Type] by High resolution | LOINC | TRUE |  | 0.838 | 0 |
| 40762111 | HLA-DPA1 [Type] by High resolution | LOINC | TRUE |  | 0.837 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.835 | 0 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 35,050 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.830 | 46,710 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.830 | 72,570 |
| 3033171 | Tissue transglutaminase IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.829 | 51,640 |
| 36031687 | HLA-DQA1 [Type] in Donor by High resolution | LOINC | TRUE |  | 0.828 | 0 |
| 36031584 | HLA-C [Type] in Donor by Low resolution | LOINC | TRUE |  | 0.828 | 0 |
| 3043464 | HLA-A2 SBT [Type] by High resolution | LOINC | TRUE |  | 0.828 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 36031182 | HLA-DQA1 [Type] by Low resolution | LOINC | TRUE |  | 0.824 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 5,740 |
| 3032984 | Metabolic syndrome [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 14,240 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.818 | 20,870 |
| 3026777 | HLA-C [Type] | LOINC | TRUE |  | 0.817 | 33,690 |
| 36031924 | HLA-DPB1 unresolved alleles [Type] by High resolution | LOINC | TRUE |  | 0.813 | 0 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 2,101,220 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 36032197 | HLA-DPA1 [Type] in Donor by High resolution | LOINC | TRUE |  | 0.810 | 0 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.810 | 4,632,130 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.808 | 20,350 |
| 3041893 | Gene XXX mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.808 | 6,390 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.806 | 0 |
| 647093 | Tissue transglutaminase IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.806 | 0 |
| 1175825 | Sexually transmitted pathogens panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.805 | 7,900 |
| 3018543 | Iron.microscopic observation [Identifier] in Bone marrow by Potassium ferrocyanide stain | LOINC | TRUE |  | 0.802 | 13,090 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 9,020 |
| 40766151 | Gliadin peptide+tissue transglutaminase IgA+IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.801 | 19,090 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 2,660 |
| 3052926 | Gene mutations tested for [#] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.798 | 2,220 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.798 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.795 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 20,170 |
| 3003823 | Parathyrin.intact and Calcium panel - Serum or Plasma | LOINC | TRUE |  | 0.792 | 23,980 |
| 3966309 | Genetic disease DNA and RNA analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.792 | 2,850 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.791 | 0 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.790 | 0 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 1091832 | Egg Comprehensive IgE Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 42528663 | IVD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.779 | 3,480 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.778 | 0 |
| 1988594 | MET gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.778 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 3039264 | MT-TK gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.777 | 0 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.776 | 0 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.775 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.774 | 76,920 |
| 1091447 | DICER1 gene full mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 36303490 | Coccidioides immitis IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 36660136 | Multiplex allergen panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 1259859 | Cat epithelium IgE panel - Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 36031200 | Hepatocellular carcinoma risk panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 0 |
| 43054946 | Parathyrin.intact intraoperative panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 13,940 |
| 43533999 | Cancer related multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.764 | 2,080 |
| 43534079 | Neutrophil Ab and HLA Ab screen panel - Serum or Plasma | LOINC | TRUE |  | 0.760 | 0 |
| 4243800 | Bone marrow staining and interpretation | SNOMED | TRUE |  | 0.760 | 634,320 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 1470037 | Subepithelial autoimmune blistering disease panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 36031370 | Dermatology autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.754 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.753 | 919,580 |
| 1091593 | Neutrophil Ab screen panel - Serum or Plasma | LOINC | TRUE |  | 0.752 | 0 |
| 40759590 | Cardiac heart disease risk [Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.748 | 447,790 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.743 | 483,130 |
| 4198884 | Serum free T4 measurement | SNOMED | TRUE |  | 0.739 | 57,520 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 1091363 | DXA Spine [T-score] Bone density | LOINC | TRUE |  | 0.735 | 0 |
| 4013985 | Serum T4 measurement | SNOMED | TRUE |  | 0.729 | 0 |
| 3049581 | DXA Calcaneus [T-score] Bone density | LOINC | TRUE |  | 0.729 | 0 |
| 4198890 | Serum total T4 measurement | SNOMED | TRUE |  | 0.728 | 22,700 |
| 3051450 | DXA Femur [T-score] Bone density | LOINC | TRUE |  | 0.727 | 779,590 |
| 4261836 | Thyroid panel | SNOMED | TRUE |  | 0.726 | 3,008,070 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |
| 3049654 | DXA Lumbar spine [T-score] Bone density | LOINC | TRUE |  | 0.725 | 966,540 |
| 36204417 | DXA Lumbar spine [Z-score] Bone density | LOINC | TRUE |  | 0.724 | 0 |
| 21494100 | DXA Femur [Z-score] Bone density | LOINC | TRUE |  | 0.723 | 0 |
| 42529473 | Bone density quantitative measurement by DXA panel | LOINC | TRUE |  | 0.721 | 799,930 |
| 40761932 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.720 | 0 |
| 21494203 | DXA Femur - left [T-score] Bone density | LOINC | TRUE |  | 0.719 | 0 |
| 3049273 | DXA Radius and Ulna [T-score] Bone density | LOINC | TRUE |  | 0.718 | 0 |
| 21494098 | DXA Radius and Ulna [Z-score] Bone density | LOINC | TRUE |  | 0.716 | 0 |
| 3016363 | Thyroxine (T4) free [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.716 | 0 |
| 21494205 | DXA Calcaneus - left [T-score] Bone density | LOINC | TRUE |  | 0.715 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.715 | 61,285,320 |
| 37174523 | DXA (dual energy x-ray photon absorptiometry) scan Z score | SNOMED | TRUE |  | 0.712 | 0 |
| 42870587 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG [Interpretation] in Serum Narrative | LOINC | TRUE |  | 0.705 | 1,320 |
| 3002101 | DXA Radius and Ulna [Mass/Area] Bone density | LOINC | TRUE |  | 0.704 | 0 |
| 3051343 | DXA Bone [Mass/Area] Bone density | LOINC | TRUE |  | 0.704 | 9,132,640 |
| 3017317 | Gliadin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.694 | 15,150 |
| 3050489 | Study report Skeletal system DXA | LOINC | TRUE |  | 0.692 | 0 |
| 3017830 | Gliadin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.691 | 14,400 |
| 3041069 | Gliadin Ab [Presence] in Serum | LOINC | TRUE |  | 0.689 | 0 |
| 3965735 | Ravulizumab Monitoring Panel | LOINC | TRUE |  | 0.686 | 0 |
| 36031817 | Treponema pallidum and Haemophilus ducreyi and Herpes simplex virus DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.683 | 0 |
| 3966078 | Chlamydia trachomatis rRNA and Neisseria gonorrhoeae rRNA and Trichomonas vaginalis RNA and Candida sp RNA panel | LOINC | TRUE |  | 0.679 | 0 |
| 3048403 | Gliadin peptide IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.678 | 21,630 |
| 3050371 | Gliadin peptide IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.678 | 92,610 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.677 | 0 |
| 646545 | Gliadin IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.676 | 0 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.676 | 0 |
| 42870552 | Lactose tolerance [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.675 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.672 | 0 |
| 1091701 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Vagina by NAA with probe detection | LOINC | TRUE |  | 0.672 | 0 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.668 | 0 |
| 724570 | Infectious agent (sexually transmitted infection), Chlamydia trachomatis, Neisseria gonorrhoeae, Trichomonas vaginalis, Mycoplasma genitalium, multiplex amplified probe technique, vaginal, endocervical, or male urine, each pathogen reported as detected... | CPT4 | TRUE |  | 0.668 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.647 | 0 |
| 37311267 | Weight loss | SNOMED | TRUE |  | 0.645 | 20,206,620 |
| 3965910 | Eculizumab Monitoring Panel | LOINC | TRUE |  | 0.643 | 0 |
| 3041241 | Referral lab test panel | LOINC | TRUE |  | 0.640 | 2,470 |
| 44786874 | Weight difference pre dialysis and post dialysis panel | LOINC | TRUE |  | 0.638 | 0 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.633 | 1,430 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.631 | 4,180 |
| 4037130 | Lipid panel | SNOMED | TRUE |  | 0.631 | 84,851,320 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.628 | 6,700 |
| 3964676 | Basic metabolic and hematocrit panel - Blood | LOINC | TRUE |  | 0.625 | 0 |
| 3031158 | Patient history | LOINC | TRUE |  | 0.624 | 130,390 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.622 | 6,430 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.622 | 0 |
| 2212095 | Lipid panel This panel must include the following: Cholesterol, serum, total (82465) Lipoprotein, direct measurement, high density cholesterol (HDL cholesterol) (83718) Triglycerides (84478) | CPT4 | TRUE |  | 0.618 | 474,393,370 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.615 | 0 |
| 21493004 | Occupational exposure information panel | LOINC | TRUE |  | 0.613 | 0 |
| 46235366 | Rheumatoid arthritis disease activity panel - Serum or Plasma by VectraDA | LOINC | TRUE |  | 0.610 | 0 |
| 4268890 | Weight loss from baseline weight | SNOMED | TRUE |  | 0.609 | 5,260 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.608 | 0 |
| 3031455 | OB ultrasound panel | LOINC | TRUE |  | 0.600 | 0 |
| 21494755 | Public health laboratory ask at order entry panel | LOINC | TRUE |  | 0.598 | 0 |
| 36204419 | Rubella surveillance panel | LOINC | TRUE |  | 0.597 | 0 |
| 21492677 | Synovial fluid analysis panel - Synovial fluid | LOINC | TRUE |  | 0.595 | 0 |
| 3033521 | Obstetric 1996 panel - Serum and Blood | LOINC | TRUE |  | 0.588 | 11,350 |
| 3030479 | HPA panel [Type] in Blood | LOINC | TRUE |  | 0.582 | 0 |
| 1733821 | Infectious disease (periprosthetic joint infection), analysis of 11 biomarkers (alpha defensins 1-3, creactive protein, microbial antigens for staphylococcus [spa, spb], enterococcus, candida, and c. acnes, total nucleated cell count, percent neutrophi... | CPT4 | FALSE |  | 0.581 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.581 | 3,960 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.577 | 0 |
| 21490760 | IEEE 11073 Rosetta laboratory panel Blood | LOINC | TRUE |  | 0.576 | 0 |
| 21492840 | Nursing physiologic assessment panel | LOINC | TRUE |  | 0.576 | 0 |
| 3007867 | Hepatitis 1996 panel - Serum | LOINC | TRUE |  | 0.576 | 1,650 |
| 4034850 | Laboratory test | SNOMED | TRUE |  | 0.573 | 30,839,920 |
| 1469811 | HIV pre exposure prophylaxis monitoring panel - Serum or Plasma | LOINC | TRUE |  | 0.572 | 0 |
| 1989140 | Red blood cell membrane evaluation panel - Red Blood Cells | LOINC | TRUE |  | 0.570 | 0 |
| 21494999 | Musculoskeletal assessment panel | LOINC | TRUE |  | 0.568 | 0 |
| 40771517 | Specimen-related information panel | LOINC | TRUE |  | 0.564 | 0 |
| 3021788 | Differential panel - Synovial fluid | LOINC | TRUE |  | 0.557 | 7,630 |
| 21491694 | Cardiac procedure complications panel | LOINC | TRUE |  | 0.545 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.544 | 82,760 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.542 | 0 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.541 | 0 |
| 4062737 | Arthritis screening | SNOMED | TRUE |  | 0.538 | 1,130 |
| 3031172 | Patient physical | LOINC | TRUE |  | 0.525 | 0 |
| 1635118 | Clinical benefit | Cancer Modifier | TRUE |  | 0.517 | 0 |
| 21492335 | Maternal pregnancy information Narrative | LOINC | TRUE |  | 0.513 | 0 |
| 44786703 | Supplemental information about periodontal condition | LOINC | TRUE |  | 0.509 | 0 |
| 3046048 | FDA package insert Information for patients section | LOINC | TRUE |  | 0.506 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5521 | b-hlaadt |  |  | 201 | 198 | 95% | name | 100 |  |  | N[32] |  | B -HLA-A, DNA-tutkimus, tarkennettu |  | Blood |  | HLA-A [Type] in Blood by High resolution |
| 5522 | b-hlabdt |  |  | 200 | 198 | 95% | name | 100 |  |  | N[32] |  | B -HLA-B, DNA-tutkimus, tarkennettu |  | Blood |  | HLA-B [Type] in Blood by High resolution |
| 5523 | b-hlacdt |  |  | 202 | 200 | 95% | name | 100 |  |  | N[33] |  | B -HLA-C, DNA-tutkimus, tarkennettu |  | Blood |  | HLA-C [Type] in Blood by High resolution |
| 5524 | b-hladpbd |  |  | 201 | 199 | 95% | name | 100 |  |  | N[32] |  | B -HLA-DPB, DNA-tutkimus, tarkennettu |  | Blood |  | HLA-DPB1 [Type] in Blood by High resolution |
| 5525 | b-hladqbd |  |  | 199 | 197 | 95% | name | 100 |  |  | N[33] |  | B -HLA-DQB, DNA-tutkimus, tarkennettu |  | Blood |  | HLA-DQB1 [Type] in Blood by High resolution |
| 5526 | b-hladrld |  |  | 158 | 156 | 94% | name | 100 |  |  | N[25] |  | B -HLA-DRB, DNA-tutkimus, tarkennettu |  | Blood |  | HLA-DRB1 [Type] in Blood by High resolution |
| 5527 | b-neut,osatutkimus(689b-neut) | e9/l | e9/l | 114 | 95 | 100% | name+unit+values | 0 | [2.38, 2.69, 3.06, 3.36, 3.69, 4.15, 4.58, 5.15, 5.87] | AF[1.6,6.2] AM[1.6,6.2] | N[102];A[12] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 5528 | bm-luuydintutkimus,aspiraatio,lausunto |  |  | 435 | 229 | 100% | name | 100 |  |  | N[105] |  |  |  | Bone marrow |  | Microscopic observation [Interpretation] in Bone marrow |
| 5529 | bm-luuydintutkimus,biopsia,lausunto |  |  | 302 | 269 | 100% | name | 100 |  |  | N[69] |  |  |  | Bone marrow |  | Microscopic observation [Interpretation] in Bone marrow biopsy |
| 5530 | bm-luuydintutkimus,mgg-jarautavärjäys |  |  | 365 | 250 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Microscopic observation [Interpretation] in Bone marrow by Giemsa and Iron stain |
| 5531 | bm-luuydintutkimus,mggjafe-värj. |  |  | 104 | 61 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Microscopic observation [Interpretation] in Bone marrow by Giemsa and Iron stain |
| 5532 | fs-monikanava4-7tthperuspaketti |  |  | 125 | 116 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Occupational health basic panel - Serum --fasting |
| 5533 | keliakiatutkimus,laaja |  |  | 375 | 365 | 100% | name | 100 |  |  | N[350] |  |  |  |  |  | Celiac disease panel - Serum or Plasma |
| 5534 | keliakiatutkimus,lausunto |  |  | 299 | 296 | 100% | name | 100 |  |  |  |  |  |  |  |  | Celiac disease [Interpretation] in Serum or Plasma |
| 5535 | keliakiatutkimus,medium |  |  | 110 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  | Celiac disease panel - Serum or Plasma |
| 5536 | keliakiatutkimus,suppea |  |  | 149 | 136 | 100% | name | 100 |  |  | N[28] |  |  |  |  |  | Celiac disease panel - Serum or Plasma |
| 5537 | keliakiatutkimuspaketti |  |  | 105 | 101 | 100% | name | 100 |  |  | N[11] |  |  |  |  |  | Celiac disease panel - Serum or Plasma |
| 5538 | keliakiatutkimusseulonta |  |  | 319 | 316 | 100% | name | 100 |  |  |  |  |  |  |  |  | Celiac disease screening panel - Serum or Plasma |
| 5539 | kilpirauhastutkimus |  |  | 359 | 292 | 100% | name | 100 |  |  | N[285] |  |  |  |  |  | Thyroid panel - Serum or Plasma |
| 5540 | kilpirauhastutkimus(paketti) |  |  | 130 | 70 | 100% | name | 100 |  |  |  |  |  |  |  |  | Thyroid panel - Serum or Plasma |
| 5541 | kilpirauhastutkimuspaketti |  |  | 329 | 252 | 100% | name | 100 |  |  | N[127] |  |  |  |  |  | Thyroid panel - Serum or Plasma |
| 5542 | l-neut,osatutkimus(688l-neut) | % | % | 114 | 95 | 100% | name+unit+values | 0 | [46, 51, 53, 55, 57, 59, 62, 66, 71] | AF[37,75] AM[37,75] | N[107];A[7] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 5543 | laihduttajantutkimuspaketti |  |  | 165 | 145 | 100% | name | 100 |  |  |  |  |  |  |  |  | Weight loss laboratory panel |
| 5544 | lausuntotutkimusvsvalausunto |  |  | 136 | 48 | 100% | name | 100 |  |  | N[24] |  |  |  |  |  |  |
| 5545 | luuntiheysmittaus,2kohdetta(nk6sa),lausuttuna |  |  | 146 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  | DXA Bone density 2 sites [Interpretation] |
| 5546 | luuydintutkimus,mgg-jarautavärjäys |  |  | 203 | 134 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | Microscopic observation [Interpretation] in Bone marrow by Giemsa and Iron stain |
| 5547 | mbo-tutkimuspaketti |  |  | 140 | 116 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metabolic syndrome panel - Serum or Plasma |
| 5548 | mutaatiotutkimus,kudos |  |  | 106 | 94 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gene mutation analysis [Identifier] in Tissue by Molecular genetics method |
| 5549 | mutaatiotutkimus,veri |  |  | 150 | 140 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gene mutation analysis [Identifier] in Blood by Molecular genetics method |
| 5550 | perustutkimus,esitiedot(360u-tutkesi) |  |  | 273 | 209 | 100% | name | 100 |  |  | N[273] |  |  |  |  |  | Clinical information |
| 5551 | pt-keliakiatutkimus,seulonta(sis.s-iga,s-ttgaba) |  |  | 178 | 178 | 100% | name | 100 |  |  | N[178] |  |  |  | Patient |  | IgA and Tissue transglutaminase IgA Ab panel - Serum |
| 5552 | pt-luuntiheysmittaus,2kohdetta,ilmanlausuntoa |  |  | 485 | 347 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | DXA Bone density 2 sites |
| 5553 | reumanturvakokeet-tutkimuspaketti |  |  | 336 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Rheumatology safety monitoring panel - Blood |
| 5554 | s-keliakiapakmedium |  |  | 211 | 210 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Celiac disease panel - Serum |
| 5555 | s-keliakiatutkimus,suppea |  |  | 293 | 288 | 100% | name | 100 |  |  | N[198] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 5556 | s-kilpirauhastutkimuspaketti(s-t4vjas-tsh) |  |  | 124 | 89 | 100% | name | 100 |  |  | N[13] |  |  |  | Serum |  | Free T4 and TSH panel - Serum |
| 5557 | s-tr1tutkosatutkimus,papp-a:nosuus,seerumista | mu/l | mu/l | 112 | 110 | 100% | name+unit+values | 0 | [294.3, 427.5, 510.3, 591.4, 715.8, 872.9, 1096, 1347, 1816] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 5558 | sukupuolitautientutkimuspaketti |  |  | 351 | 277 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sexually transmitted infection panel |
| 5559 | sukupuolitautientutkimuspaketti,naiset |  |  | 201 | 178 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sexually transmitted infection panel |
| 5560 | sydän-javerisuonitaudit-tutkimuspaketti |  |  | 138 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiovascular disease risk panel - Serum or Plasma |
| 5561 | tekonivelpotilaanlaboratoriotutkimuspaketti |  |  | 107 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Arthroplasty patient laboratory panel |
| 5562 | tthmiehentutkimuspaketti |  |  | 156 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  | Occupational health male laboratory panel |
| 5563 | tthnaisentutkimuspaketti |  |  | 133 | 130 | 100% | name | 100 |  |  |  |  |  |  |  |  | Occupational health female laboratory panel |

