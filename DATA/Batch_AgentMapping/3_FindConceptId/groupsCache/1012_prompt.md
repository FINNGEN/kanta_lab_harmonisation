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
Here is group 1012.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,651,140 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 1.000 | 197,850 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 102,780 |
| 3005949 | Lactate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 27,320 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,332,170 |
| 3035999 | Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 16,790 |
| 3009015 | Lactate [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,579,940 |
| 3002568 | Complement factor B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 5,710 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.984 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.971 | 144,830 |
| 3022392 | Complement factor Bb [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.960 | 0 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.957 | 836,870 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 0.941 | 84,950 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.938 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3025022 | Lactate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.917 | 4,620 |
| 3009107 | Complement factor B [Mass/volume] in Body fluid | LOINC | TRUE |  | 0.915 | 0 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.913 | 6,870 |
| 1761482 | Bacteria [#/volume] in Urine by Culture | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 3020138 | Lactate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 1,082,580 |
| 3040968 | Lactate [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.912 | 2,370 |
| 3035561 | Lactate [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.911 | 277,570 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 0.909 | 49,285,820 |
| 44816931 | D-Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3006550 | Complement factor Ba [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 21491077 | Lactyl lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.902 | 0 |
| 40762097 | Lactate [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3020156 | D-Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.895 | 2,363,030 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.893 | 0 |
| 37174109 | Complement factor B mass concentration in plasma | SNOMED | TRUE |  | 0.893 | 0 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.891 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.890 | 1,840 |
| 3026621 | Complement factor H [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.887 | 2,400 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3002106 | Lactate [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.883 | 2,740 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.876 | 0 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 336,720 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 42527977 | FLT3 gene internal tandem duplication [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.872 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3009179 | Lactate [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.869 | 49,160 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3022126 | Complement C3b [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.868 | 0 |
| 40762910 | Lactate [Moles/volume] in Serum or Plasma --post exercise | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3008721 | Complement factor I [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 2,410 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3021423 | Complement factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.863 | 358,790 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.861 | 14,530 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.860 | 0 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3018522 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 1469953 | von Willebrand factor activity.ristocetin cofactor (GPIbR) actual/normal in Platelet poor plasma by Turbidimetry | LOINC | TRUE | % | 0.854 | 0 |
| 37169118 | Lactate molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 3001793 | Complement C2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.851 | 8,240 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.848 | 8,740 |
| 3029847 | von Willebrand factor (vWf).collagen binding activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.847 | 4,520 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.846 | 46,470 |
| 36304622 | Ormetoprim+Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 36303396 | Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.840 | 2,510 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.840 | 9,020 |
| 37169616 | Lactate molar concentration in plasma | SNOMED | TRUE |  | 0.838 | 0 |
| 3049135 | FLT3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.837 | 1,200 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.837 | 8,980 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.836 | 359,320 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.836 | 0 |
| 37019932 | FLT3 gene p.Asp835 mutations [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.834 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.832 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.832 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.831 | 8,980 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.829 | 0 |
| 21492353 | FLT3 gene internal tandem duplication [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 1,290 |
| 43055147 | FLT3 gene.p.Asp835+Ile836 mutations [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 0 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.826 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.825 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.823 | 45,780 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 40757440 | Lactate/Pyruvate [Molar ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.818 | 3,820 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.816 | 6,735,360 |
| 3006581 | Other Antibiotic [Susceptibility] | LOINC | TRUE |  | 0.813 | 13,564,150 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.809 | 560,830 |
| 43055060 | 4-Hydroxyphenyllactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.808 | 0 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.805 | 0 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.804 | 1,740,340 |
| 44816925 | NPM1 gene mutations found [Identifier] in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.803 | 0 |
| 42870554 | Lactose tolerance panel [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 3012113 | Leucine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.802 | 0 |
| 3044014 | Lactate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 1989355 | Bacilliform bacteria [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.800 | 0 |
| 1617545 | FLT3 gene.p.Asp835+Ile836 mutations/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.798 | 0 |
| 40759052 | Lactate [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.795 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.795 | 131,340 |
| 3025242 | Penicillin [Susceptibility] | LOINC | TRUE |  | 0.794 | 225,940 |
| 4145299 | Lactose tolerance test | SNOMED | TRUE |  | 0.792 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.791 | 613,875,770 |
| 3034838 | Amoxicillin [Susceptibility] | LOINC | TRUE |  | 0.789 | 58,660 |
| 42870553 | Lactose tolerance panel [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 0 |
| 3009403 | Ampicillin [Susceptibility] | LOINC | TRUE |  | 0.786 | 1,371,460 |
| 37020111 | FLT3 gene internal tandem duplication/Normal [Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.780 | 0 |
| 1616360 | FLT3 gene internal tandem duplication length [#] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.780 | 0 |
| 3023753 | Tetracycline [Susceptibility] | LOINC | TRUE |  | 0.778 | 436,120 |
| 3018112 | Azithromycin [Susceptibility] | LOINC | TRUE |  | 0.778 | 12,200 |
| 3026402 | Cephalexin [Susceptibility] | LOINC | TRUE |  | 0.777 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.773 | 1,890 |
| 37174403 | sFlt-1 (soluble fms-like tyrosine kinase 1)/PlGF (placental growth factor) mass concentration ratio in serum | SNOMED | TRUE |  | 0.766 | 0 |
| 3966146 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.764 | 0 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.758 | 15,180,960 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.756 | 2,670 |
| 46235359 | Vascular endothelial growth factor A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.752 | 17,700 |
| 3965350 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.748 | 0 |
| 1988597 | Helicobacter pylori Ab panel - Serum | LOINC | TRUE |  | 0.747 | 0 |
| 3031767 | Vascular endothelial growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.746 | 16,400 |
| 4090814 | Arterial measure | SNOMED | TRUE |  | 0.745 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.745 | 237,200 |
| 3965684 | Tumor necrosis factor ligand superfamily member 10 [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ng/L | 0.734 | 0 |
| 42529047 | Vascular endothelial growth factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 0 |
| 42870552 | Lactose tolerance [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.725 | 0 |
| 3029366 | Lactose challenge (hydrogen breath test) panel - Exhaled gas | LOINC | TRUE |  | 0.723 | 0 |
| 1091875 | Lactose challenge (methane breath test) panel - Exhaled gas | LOINC | TRUE |  | 0.719 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.719 | 0 |
| 3020623 | Galactose [Mass/time] in 5 hour Urine --post 40 g dose PO | LOINC | TRUE | g/(24.h) | 0.698 | 0 |
| 1091298 | Lactose challenge panel-hydrogen - Exhaled gas | LOINC | TRUE |  | 0.697 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.694 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.692 | 0 |
| 4065652 | Lactose detected in stool specimen by chromatography | SNOMED | TRUE |  | 0.688 | 0 |
| 648738 | Endoscopic procedure Stomach Endoscopy | LOINC | FALSE |  | 0.688 | 0 |
| 3023871 | Helicobacter pylori IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.686 | 105,650 |
| 40478883 | Quantitative measurement of gastrin in fasting serum or plasma specimen | SNOMED | TRUE |  | 0.684 | 0 |
| 44816686 | Lactulose challenge (hydrogen breath test) panel - Exhaled gas | LOINC | TRUE |  | 0.677 | 0 |
| 4090481 | Arterial flow | SNOMED | TRUE |  | 0.677 | 0 |
| 646641 | Purpose of examination Gastrointestinal tract upper Endoscopy | LOINC | FALSE |  | 0.675 | 0 |
| 648638 | Scope of observation Gastrointestinal tract upper Endoscopy | LOINC | FALSE |  | 0.673 | 0 |
| 4190907 | Plasma gastrin level | SNOMED | TRUE |  | 0.673 | 0 |
| 4018446 | Lactose measurement | SNOMED | TRUE |  | 0.670 | 0 |
| 3012946 | Galactose [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.669 | 0 |
| 649355 | Helicobacter pylori IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.669 | 0 |
| 4017223 | Pepsinogen I measurement | SNOMED | TRUE |  | 0.667 | 0 |
| 645126 | Helicobacter pylori Ab [Measurement] in Serum | LOINC | FALSE |  | 0.662 | 0 |
| 4020557 | Pepsinogen II measurement | SNOMED | TRUE |  | 0.662 | 0 |
| 37310995 | Arterial disease screening | SNOMED | TRUE |  | 0.661 | 0 |
| 645276 | Endoscopic procedure Esophagus Endoscopy | LOINC | FALSE |  | 0.661 | 0 |
| 1259894 | Helicobacter pylori IgG Ab [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.660 | 0 |
| 46235080 | Noninvasive arteriosclerosis studies panel | LOINC | TRUE |  | 0.659 | 0 |
| 3002083 | Esophagoscopy study | LOINC | TRUE |  | 0.658 | 0 |
| 3036259 | Galactose [Mass/volume] in Blood --1.5 hours post 40 g galactose PO | LOINC | TRUE | mg/L | 0.656 | 0 |
| 648133 | Diagnosis characterization Stomach Endoscopy | LOINC | FALSE |  | 0.655 | 0 |
| 3012123 | Enteroscopy study | LOINC | TRUE |  | 0.650 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.650 | 415,320 |
| 648434 | Endoscopic findings Stomach Endoscopy | LOINC | FALSE |  | 0.647 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 645829 | Image-Enhanced endoscopy Gastrointestinal tract upper Endoscopy | LOINC | FALSE |  | 0.644 | 0 |
| 3001158 | Galactose [Mass/volume] in Blood --30 minutes post 40 g galactose PO | LOINC | TRUE | mg/L | 0.639 | 0 |
| 646023 | Purpose of treatment Gastrointestinal tract upper Endoscopy | LOINC | FALSE |  | 0.638 | 0 |
| 3004684 | Galactose [Presence] in Blood | LOINC | TRUE |  | 0.635 | 0 |
| 4226401 | Taking arterial blood pressure | SNOMED | TRUE |  | 0.634 | 573,020 |
| 3007783 | Galactose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.632 | 0 |
| 3002273 | Galactose [Mass/volume] in Blood --2 hours post 40 g galactose PO | LOINC | TRUE | mg/L | 0.632 | 0 |
| 21494400 | Galactose intake 24 hour Measured | LOINC | TRUE |  | 0.631 | 0 |
| 1259461 | Diagnostic peripheral vascular disease study Heart | LOINC | TRUE |  | 0.630 | 0 |
| 4189516 | Galactose measurement | SNOMED | TRUE |  | 0.626 | 2,159,780 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.624 | 0 |
| 3003374 | Galactose [Mass/volume] in Blood --1 hour post 40 g galactose PO | LOINC | TRUE | mg/L | 0.619 | 0 |
| 4095647 | Arterial perfusion of leg | SNOMED | TRUE |  | 0.609 | 0 |
| 4117929 | Arterial diameter | SNOMED | TRUE |  | 0.608 | 0 |
| 3034862 | Arterial patency Wrist artery --pre arterial puncture | LOINC | TRUE |  | 0.604 | 1,686,750 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 446 | -bakt-he |  |  | 111 | 65 | 100% | name | 100 |  |  |  |  |  |  |  | Antibiotic sensitivity | Bacteria [Susceptibility] |
| 447 | -labkulj |  |  | 106 | 95 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 448 | -labtutk |  |  | 236 | 203 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 449 | ab-laktaat | mmol/l | mmol/l | 5664 | 2554 | 94% | name+unit+values | 0.9 | [0.6, 0.7, 0.9, 1, 1.1, 1.3, 1.6, 1.9, 2.7] | AM[0.5,1.6] | A[1688] |  |  | Laktaatti; -Laktaatti | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 450 | ab-laktaat |  |  | 386 | 340 | 6% | name | 90.67 |  | AF[0.5,1.6] AM[0.5,1.6] | A[24] |  |  | Laktaatti; -Laktaatti | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 451 | ap-laktaat | mmol/l | mmol/l | 49219 | 10416 | 99% | name+unit+values | 0.02 | [0.7, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 1.9, 2.6] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[10523];L[126];H[2759] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Arterial plasma |
| 452 | ap-laktaat |  |  | 255 | 214 | 1% | name | 94.51 |  | AF[0.5,1.6] AM[0.5,1.6] | A[35];H[10] | ABOVE 14% |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Arterial plasma |
| 453 | b-lakt-vt | mmol/l | mmol/l | 25937 | 3575 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.8, 0.9, 1, 1.2, 1.4, 1.7, 2.4] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | N[21660];L[1308];H[2969] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 454 | b-lakt-vt |  |  | 102 | 77 | 0% | name | 100 |  |  |  |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 455 | b-laktaat | mmol/l | mmol/l | 348 | 266 | 49% | name+unit+values | 21.55 | [0.61, 0.71, 0.82, 0.93, 1.08, 1.22, 1.47, 1.89, 2.79] |  | N[11];A[58] |  | B -Laktaatti |  | Blood |  | Lactate [Moles/volume] in Blood |
| 456 | b-laktaat |  |  | 360 | 324 | 51% | name | 100 |  |  | A[9] |  | B -Laktaatti |  | Blood |  | Lactate [Moles/volume] in Blood |
| 457 | b-lakteh | mmol/l | mmol/l | 345 | 103 | 100% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.5, 1.7, 1.9, 2.1, 2.8] |  | A[122] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 458 | b-laktevt | mmol/l | mmol/l | 409 | 268 | 42% | name+unit+values | 0 | [0.74, 0.85, 1, 1.17, 1.35, 1.53, 1.77, 2.2, 2.88] |  | N[32];A[137] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 459 | b-laktevt |  |  | 572 | 370 | 58% | name+values | 1.57 | [0.72, 0.87, 1, 1.15, 1.33, 1.54, 1.74, 2.12, 2.85] |  | A[172] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 460 | b-pvkt-vt |  |  | 264 | 239 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC panel - Blood |
| 461 | bm-flt3-d |  |  | 140 | 135 | 94% | name | 100 |  |  | N[18] |  |  |  | Bone marrow | DNA test | FLT3 gene mutations [Identifier] in Bone marrow by Molecular genetics method |
| 462 | cb-laktaat | mmol/l | mmol/l | 12061 | 6482 | 98% | name+unit+values | 1.64 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.9] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[4919];H[252] |  |  | Laktaatti; -Laktaatti | Capillary blood |  | Lactate [Moles/volume] in Capillary blood |
| 463 | cb-laktaat |  |  | 290 | 272 | 2% | name | 97.93 |  | AF[0.5,1.6] AM[0.5,1.6] | A[6] |  |  | Laktaatti; -Laktaatti | Capillary blood |  | Lactate [Moles/volume] in Capillary blood |
| 464 | cp-laktaat | mmol/l | mmol/l | 301 | 140 | 96% | name+unit+values | 0 | [0.9, 1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.3, 3.1] |  | A[11] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Capillary plasma |
| 465 | fp-gastpan |  |  | 306 | 292 | 100% | name | 100 |  |  | N[60] |  |  |  | Fasting plasma |  | Gastrin 17 and Pepsinogen I and II and Helicobacter pylori Ab panel - Plasma --fasting |
| 466 | gastro |  |  | 466 | 400 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gastroscopy |
| 467 | laimtsh |  |  | 140 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 468 | li-laktaat | mmol/l | mmol/l | 4275 | 3525 | 92% | name+unit+values | 0.26 | [1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.2, 2.5, 3.3] | AF[0.6,2.7] AM[0.6,2.7] | N[295];A[503];H[16] |  | Li-Laktaatti |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 469 | li-laktaat |  |  | 385 | 356 | 8% | name+values | 44.68 | [1.49, 1.6, 1.7, 1.9, 2, 2, 2, 2.2, 3] | AF[0.6,2.7] AM[0.6,2.7] | N[41];A[37] |  | Li-Laktaatti |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 470 | li-laktteh | mmol/l | mmol/l | 300 | 196 | 82% | name+unit+values | 0 | [1.4, 1.5, 1.7, 1.9, 2.1, 2.5, 2.8, 3.1, 4] |  | A[78] |  |  |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 471 | li-talt.kn |  |  | 415 | 345 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 472 | li-talteen |  |  | 255 | 235 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 473 | mb-laktaat | mmol/l | mmol/l | 2454 | 51 | 94% | name+unit | 0 |  |  |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Mixed venous blood |
| 474 | mb-laktaat |  |  | 157 | 35 | 6% | name | 100 |  |  |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Mixed venous blood |
| 475 | p-fakb | g/l | g/l | 120 | 114 | 77% | name+unit+values | 0 | [0.14, 0.16, 0.18, 0.2, 0.21, 0.21, 0.23, 0.26, 0.3] |  |  |  | P -Faktori B |  | Plasma |  | Complement factor B [Mass/volume] in Serum or Plasma |
| 476 | p-laite | ug/l | ug/l | 106 | 85 | 100% | name+unit+values | 0 | [2.9, 3.2, 3.5, 3.7, 4, 4.4, 5.3, 6.2, 8] |  |  |  |  |  | Plasma |  |  |
| 477 | p-laktaat | mmol/l | mmol/l | 21538 | 7392 | 99% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | A[2165];L[120];H[1017] |  |  | Laktaatti; -Laktaatti | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 478 | p-laktaat |  |  | 119 | 102 | 1% | name | 58.82 |  | AF[0.6,2.4] AM[0.6,2.4] |  |  |  | Laktaatti; -Laktaatti | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 479 | p-lakthoi |  |  | 228 | 188 | 88% | name+values | 0 | [0.75, 0.9, 1.02, 1.13, 1.22, 1.38, 1.59, 1.91, 2.56] |  | A[36] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 480 | p-vwf-aktt | % | % | 211 | 130 | 88% | name+unit+values | 0 | [37, 51, 67, 86, 114, 128, 143, 168, 218] |  | A[66] |  |  |  | Plasma |  | von Willebrand factor activity actual/normal in Platelet poor plasma |
| 481 | pf-laktaatti | mmol/l | mmol/l | 199 | 164 | 100% | name+unit+values | 0 | [1.2, 1.5, 1.7, 2.1, 2.6, 3.1, 3.9, 5.3, 7.3] |  | A[102] |  |  |  | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 482 | pf-laktteh | mmol/l | mmol/l | 364 | 277 | 83% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.8, 2.1, 2.4, 2.9, 3.9, 5.9] |  | A[31] |  |  |  | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 483 | pt-galt1/2 | min | min | 184 | 156 | 100% | name+unit+values | 0 | [9, 10, 12, 13, 15, 17.5, 23.5, 33, 46] |  |  |  |  |  | Patient |  | Galactose half-life [Time] |
| 484 | pt-lakt-r1 |  |  | 216 | 170 | 94% | name | 100 |  |  | N[22] |  | Pt-Laktoosi-koe |  | Patient |  | Lactose tolerance panel |
| 485 | pt-valtim |  |  | 106 | 94 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Arterial study |
| 486 | s-laktaatti | mmol/l | mmol/l | 264 | 242 | 100% | name+unit+values | 0 | [1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.1, 2.4] | AF[0.5,2.2] AM[0.5,2.2] | N[224];H[40] |  |  |  | Serum |  | Lactate [Moles/volume] in Serum or Plasma |
| 487 | s-sflt-1 | ng/l | ng/l | 318 | 200 | 100% | name+unit+values | 0 | [1290, 1660, 2350, 2979, 3743, 4775, 6066, 7209, 9201] |  |  |  |  |  | Serum |  | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum or Plasma |
| 488 | sul/trim |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim+Sulfamethoxazole [Susceptibility] |
| 489 | sy-laktaat | mmol/l | mmol/l | 253 | 217 | 46% | name+unit+values | 1.58 | [2.8, 3.3, 3.8, 4.2, 4.6, 5.4, 6.3, 8.2, 11.6] |  | A[205] |  | Sy-Laktaatti |  | Synovial fluid |  | Lactate [Moles/volume] in Synovial fluid |
| 490 | sy-laktaat |  |  | 300 | 256 | 54% | name | 92.33 |  |  | N[47];A[18] |  | Sy-Laktaatti |  | Synovial fluid |  | Lactate [Moles/volume] in Synovial fluid |
| 491 | u-baktb |  |  | 210 | 145 | 100% | name+values | 4.29 | [1.7, 6, 11.7, 19.5, 30.2, 63.8, 182.2, 2103, 10880] |  | N[210] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 492 | u-baktnim |  |  | 111 | 66 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Bacteria identified in Urine |
| 493 | u-talt.kt |  |  | 120 | 91 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |  |
| 494 | vp-laktaat | mmol/l | mmol/l | 10893 | 4607 | 98% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.3, 2.9] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[2203] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Venous plasma |
| 495 | vp-laktaat |  |  | 179 | 174 | 2% | name | 100 |  | AM[0.5,2.2] |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Venous plasma |

