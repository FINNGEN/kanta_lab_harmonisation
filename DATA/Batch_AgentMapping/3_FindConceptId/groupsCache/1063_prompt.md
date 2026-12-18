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
Here is group 1063.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3004176 | fentaNYL [Presence] in Urine | LOINC | TRUE |  | 1.000 | 357,830 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 1.000 | 1,760,430 |
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 1.000 | 0 |
| 3006610 | Coxiella burnetii Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3011708 | FEV1 measured/predicted | LOINC | TRUE |  | 1.000 | 466,750 |
| 3005600 | FVC measured/predicted | LOINC | TRUE |  | 1.000 | 87,500 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 1.000 | 148,800 |
| 3011505 | FEV1/FVC | LOINC | TRUE |  | 1.000 | 3,314,540 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.965 | 358,790 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.958 | 9,850 |
| 3004424 | FVC post bronchodilation measured/predicted | LOINC | TRUE |  | 0.957 | 163,730 |
| 3027000 | Coxiella burnetii phase 2 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.953 | 0 |
| 3010393 | Coxiella burnetii phase 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.951 | 0 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.950 | 176,770 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.947 | 26,150 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.943 | 163,210 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.940 | 8,650 |
| 40763806 | fentaNYL [Presence] in Specimen | LOINC | TRUE |  | 0.938 | 27,440 |
| 3002655 | Coxiella burnetii Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.937 | 0 |
| 3015944 | Coxiella burnetii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 0 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.931 | 228,960 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3030959 | Coagulation factor X activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.929 | 4,170 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 36304905 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.926 | 0 |
| 3020076 | FVC pre bronchodilation measured/predicted | LOINC | TRUE |  | 0.925 | 645,000 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 40762735 | fentaNYL [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.922 | 405,930 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.920 | 8,740 |
| 3020066 | Coagulation factor XIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.919 | 5,040 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.919 | 8,070 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3011832 | Coagulation factor VIII activity [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 2,190 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.918 | 14,530 |
| 1469950 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Bovine factor X substrate + Chromogenic | LOINC | TRUE | % | 0.918 | 0 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.917 | 1,060 |
| 3008477 | fentaNYL [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.916 | 11,300 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3042448 | fentaNYL [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 716,980 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.905 | 1,440 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.903 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.902 | 6,310 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.901 | 7,810 |
| 3052074 | Coagulation factor VIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.901 | 2,770 |
| 3006109 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.897 | 44,230 |
| 3004086 | Coxiella burnetii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 645697 | fentaNYL [Measurement] in Urine | LOINC | FALSE |  | 0.896 | 0 |
| 3035565 | Coxiella burnetii IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.894 | 10,350 |
| 3019480 | FEV1 Predicted --pre bronchodilation | LOINC | TRUE |  | 0.894 | 0 |
| 3009480 | Coxiella burnetii phase 2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.894 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.894 | 4,080 |
| 3010384 | Coxiella burnetii phase 1 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.893 | 0 |
| 37170189 | Coxiella burnetii phase II antibody titre in serum by complement fixation | SNOMED | TRUE |  | 0.893 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3007785 | fentaNYL [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.881 | 1,089,430 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.881 | 3,550 |
| 3022891 | FEV1 Predicted | LOINC | TRUE |  | 0.880 | 647,080 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 1,540 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.876 | 0 |
| 3026640 | FEV 25%-75% post bronchodilation measured/predicted | LOINC | TRUE |  | 0.873 | 0 |
| 37173023 | D-dimer mass concentration in plasma expressed in FEU (fibrinogen equivalent units) | SNOMED | TRUE |  | 0.871 | 0 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 2,950 |
| 3024653 | FEV1 | LOINC | TRUE |  | 0.868 | 6,682,300 |
| 3032008 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine | LOINC | TRUE |  | 0.866 | 72,580 |
| 40761480 | fentaNYL+Norfentanyl [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.866 | 82,920 |
| 43533958 | fentaNYL [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.864 | 22,720 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.864 | 0 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.863 | 646,720 |
| 3024594 | FEV1/FVC Predicted | LOINC | TRUE |  | 0.861 | 647,240 |
| 3010896 | FEV 25%-75% measured/predicted | LOINC | TRUE |  | 0.860 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.860 | 0 |
| 3038383 | Fibrin D-dimer [Titer] in Platelet poor plasma | LOINC | TRUE | 1 | 0.860 | 26,440 |
| 40768812 | fentaNYL+Norfentanyl [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.859 | 44,810 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.858 | 46,980 |
| 42868462 | FEF 25-75% --post bronchodilation | LOINC | TRUE |  | 0.857 | 37,150 |
| 3027461 | FEV 25%-75% pre bronchodilation measured/predicted | LOINC | TRUE |  | 0.855 | 0 |
| 648018 | Fibrin D-dimer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.853 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.853 | 0 |
| 4196583 | FEV1/FVC percent | SNOMED | TRUE |  | 0.850 | 0 |
| 46285889 | Plasma D-dimer (D-E-D) expressed in FEU (fibrinogen equivalent units) | SNOMED | TRUE |  | 0.847 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.846 | 0 |
| 3013720 | FEV1/FEV total | LOINC | TRUE |  | 0.834 | 10,750 |
| 42528941 | Spontaneous clot formation [Time] in Platelet poor plasma | LOINC | TRUE | min | 0.834 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.832 | 0 |
| 3041793 | FEV2/FEV total | LOINC | TRUE |  | 0.830 | 0 |
| 44811460 | Percentage of predicted forced vital capacity after bronchodilation | SNOMED | TRUE |  | 0.827 | 0 |
| 42528945 | Clot formation lag time in Platelet poor plasma | LOINC | TRUE | min | 0.824 | 0 |
| 645600 | Synthetic fentanyl analogs [Presence] in Urine | LOINC | FALSE |  | 0.822 | 0 |
| 44811087 | FVC (forced vital capacity) post bronchodilator percentage change | SNOMED | TRUE |  | 0.822 | 0 |
| 4250005 | Forced expiratory volume 1 (FEV1)/ forced vital capacity (FVC) ratio after bronchodilator | SNOMED | TRUE |  | 0.820 | 0 |
| 3023055 | Clot Lysis [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | min | 0.820 | 25,530 |
| 3032569 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 13,510 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.819 | 0 |
| 3035969 | Recalcification time in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.816 | 1,840 |
| 3031215 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.814 | 0 |
| 40768347 | FEV6 Predicted | LOINC | TRUE |  | 0.813 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.812 | 3,020 |
| 3001133 | Recalcification time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.810 | 0 |
| 1092063 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine by Gas chromatography-mass spectrometry | LOINC | TRUE |  | 0.809 | 0 |
| 40761529 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.807 | 127,980 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.805 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.805 | 1,570 |
| 3043725 | Clot Lysis [Time] in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | h | 0.801 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.799 | 795,060 |
| 1002422 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.791 | 0 |
| 3042636 | FEV3/FEV total | LOINC | TRUE |  | 0.790 | 0 |
| 40763822 | Alpha-Phenyl-2-Piperidine acetate [Presence] in Urine | LOINC | TRUE |  | 0.785 | 354,330 |
| 40763817 | Norfentanyl [Presence] in Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.780 | 2,250 |
| 40763839 | fentaNYL [Presence] in Gastric fluid | LOINC | TRUE |  | 0.778 | 0 |
| 4150245 | Expected FEV1/FVC ratio | SNOMED | TRUE |  | 0.776 | 0 |
| 648954 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Measurement] in Urine | LOINC | FALSE |  | 0.774 | 0 |
| 44789166 | 2-ethylidene-1,5-dimethyl-3,3-diphenylpyrrolidine measurement | SNOMED | TRUE |  | 0.774 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.772 | 0 |
| 40763838 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Gastric fluid | LOINC | TRUE |  | 0.772 | 0 |
| 4253179 | Forced vital capacity (FVC)/expected Forced vital capacity (FVC) percent | SNOMED | TRUE |  | 0.771 | 0 |
| 3018955 | Inspiratory capacity measured/predicted | LOINC | TRUE |  | 0.771 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.768 | 86,190 |
| 3043061 | Norfentanyl [Presence] in Urine | LOINC | TRUE |  | 0.767 | 72,300 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.767 | 0 |
| 3964665 | Chronic lymphocytic leukemia gene targeted rearrangements in Blood or Marrow by FISH | LOINC | TRUE |  | 0.766 | 0 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.765 | 0 |
| 3966544 | Chronic lymphocytic leukemia gene rearrangements in Blood or Marrow by FISH | LOINC | TRUE |  | 0.764 | 0 |
| 3025157 | SUFentanil [Presence] in Urine | LOINC | TRUE |  | 0.758 | 0 |
| 40482503 | Percentage of predicted forced vital capacity | SNOMED | TRUE |  | 0.757 | 36,280 |
| 40765088 | Chromosome analysis.prenatal panel by FISH | LOINC | TRUE |  | 0.754 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 1616983 | Plasma cell proliferation analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.745 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 1260099 | Small lymphocytic lymphoma chromosome deletions AndOr rearrangements in Blood or Tissue by FISH | LOINC | TRUE |  | 0.723 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 3964606 | B-cell acute lymphocytic leukemia in Blood or Tissue by FISH | LOINC | TRUE |  | 0.706 | 0 |
| 3966320 | B-cell lymphoma chromosome analysis in Tissue by FISH | LOINC | TRUE |  | 0.704 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 36660048 | Chromosome region 14q32 rearrangements in Bone marrow by FISH | LOINC | TRUE |  | 0.703 | 0 |
| 1002351 | Plasma cell DNA content and proliferation panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.702 | 0 |
| 3964901 | B-cell acute lymphoblastic leukemia in Blood or Tissue by FISH | LOINC | TRUE |  | 0.701 | 0 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.699 | 0 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.699 | 0 |
| 3964769 | Acute myeloid leukemia panel - Blood or Tissue by FISH | LOINC | TRUE |  | 0.688 | 0 |
| 1469516 | Myelodysplastic neoplasm chromosome analysis in Blood or Marrow by FISH | LOINC | TRUE |  | 0.686 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.684 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.672 | 0 |
| 1001970 | Monotypic plasma cell identification and risk stratification panel - Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.670 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 4090022 | Myeloma screening | SNOMED | TRUE |  | 0.658 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.658 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.655 | 0 |
| 1469704 | Measurable residual disease analysis in Specimen Qualitative by Sequencing | LOINC | TRUE |  | 0.653 | 0 |
| 648844 | B-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.652 | 0 |
| 647840 | CLL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.650 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.649 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2839 | -fishhyb |  |  | 174 | 164 | 78% | name | 100 |  |  |  |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] by FISH |
| 2840 | b-fidd-pt | mg/l | mg/l | 187 | 167 | 76% | name+unit+values | 0 | [0.19, 0.2, 0.3, 0.39, 0.5, 0.6, 0.82, 1.15, 2.16] | AF[0,0.49] AM[0,0.5] | N[33];A[87] |  |  |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 2841 | b-fiddp | mg/l | mg/l | 777 | 704 | 86% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 1] |  | H[151] |  |  |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 2842 | b-fiddp |  |  | 122 | 110 | 14% | name | 100 |  |  |  | NEG 18%, BELOW 70% |  |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 2843 | bm-fish-mm |  |  | 127 | 110 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Multiple myeloma FISH panel - Bone marrow |
| 2844 | bm-fishmm |  |  | 147 | 130 | 84% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Multiple myeloma FISH panel - Bone marrow |
| 2845 | bm-fishvar |  |  | 149 | 141 | 100% | name | 100 |  |  | N[61] |  |  |  | Bone marrow |  | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH |
| 2846 | fev |  |  | 178 | 148 | 100% | name+values | 41.01 | [55, 62, 69, 72, 74, 75, 78, 80, 84] |  |  |  |  |  |  |  | FEV1/FVC |
| 2847 | fev/brdil |  |  | 163 | 138 | 100% | name+values | 36.2 | [56, 64, 71, 75, 77, 79, 81, 83, 86] |  |  |  |  |  |  |  | FEV1/FVC --post bronchodilation |
| 2848 | fev1 |  |  | 217 | 170 | 80% | name+values | 51.61 | [49, 59, 70, 74, 79, 84, 87, 93, 103] |  | N[37] |  |  |  |  |  | FEV1 measured/predicted |
| 2849 | fev1/brdil |  |  | 163 | 138 | 100% | name+values | 36.2 | [54, 61, 73, 76, 82, 88, 91, 97, 106] |  |  |  |  |  |  |  | FEV1 measured/predicted --post bronchodilation |
| 2850 | fish-i-kll |  |  | 124 | 88 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chronic lymphocytic leukemia FISH panel |
| 2851 | fish-i-mm |  |  | 220 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Multiple myeloma FISH panel |
| 2852 | fish-mrd |  |  | 229 | 54 | 100% | name | 100 |  |  |  |  |  |  |  |  | Minimal residual disease [Interpretation] by FISH |
| 2853 | fvc |  |  | 198 | 167 | 89% | name+values | 46.46 | [63, 73, 78, 82, 86, 91, 96, 101, 107] |  | N[20] |  |  |  |  |  | FVC measured/predicted |
| 2854 | fvc/brdil |  |  | 163 | 138 | 100% | name+values | 36.2 | [68, 75, 81, 84, 87, 93, 96, 101, 106] |  |  |  |  |  |  |  | FVC measured/predicted --post bronchodilation |
| 2855 | fyl |  |  | 297 | 74 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Fentanyl [Presence] |
| 2856 | p-fidd,tk |  |  | 296 | 261 | 100% | name+values | 5.07 | [0.15, 0.22, 0.27, 0.32, 0.4, 0.52, 0.68, 0.98, 1.56] |  |  | BELOW 4% |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 2857 | p-fidd-hy | mg/l | mg/l | 119 | 114 | 66% | name+unit+values | 0 | [0.2, 0.22, 0.3, 0.36, 0.48, 0.6, 0.8, 1.1, 2.1] |  | A[33];H[12] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 2858 | p-fiddpik | mg/l | mg/l | 310 | 275 | 70% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.33, 0.4, 0.49, 0.63, 0.84, 1.32] |  | N[6];A[92];H[29] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 2859 | p-fiddpik |  |  | 130 | 122 | 30% | name | 100 |  |  | N[14];A[7] | ABOVE 5%, BELOW 88% |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 2860 | p-fs | s | s | 319 | 270 | 17% | name+unit+values | 0 | [28, 29, 31, 32, 33, 35, 37, 39, 46] |  |  |  |  |  | Plasma |  | Coagulation time [Time] in Platelet poor plasma |
| 2861 | p-fs |  |  | 1596 | 1324 | 83% | name | 100 |  |  | N[32] |  |  |  | Plasma |  | Coagulation time [Time] in Platelet poor plasma |
| 2862 | p-fviiikr | % | % | 123 | 28 | 71% | name+unit | 0 |  |  | N[106] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method |
| 2863 | p-fviiit | % | % | 361 | 145 | 90% | name+unit+values | 0 | [17, 39, 57, 87, 109, 132, 147, 189, 227] |  | A[207] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma |
| 2864 | pt-fvsirod |  |  | 441 | 332 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 2865 | pt-fvspdo6 |  |  | 226 | 150 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 2866 | pt-fvspid |  |  | 451 | 244 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 2867 | s-afospit | u/l | u/l | 179 | 157 | 96% | name+unit+values | 0 | [96, 105, 113, 118, 128, 140, 153, 190, 324] | AF[35,105] AM[40,130] | N[7];A[79];H[48] |  |  |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 2868 | s-goodpk | u/ml | u/ml | 175 | 28 | 23% | name+unit | 0 |  |  | A[118] |  |  |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 2869 | s-goodpk |  |  | 570 | 493 | 77% | name | 94.91 |  | AF[,7] | N[114] | BELOW 92% |  |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 2870 | s-qfevcf |  |  | 211 | 191 | 100% | name | 100 |  |  |  | BELOW 97% |  |  | Serum |  | Coxiella burnetii Ab [Titer] in Serum by Complement fixation |
| 2871 | u-eddp-o |  |  | 265 | 52 | 100% | name | 100 |  |  | N[127] |  |  |  | Urine | Qualitative test (also semi-quantitative) | 2-ethylidene-1,5-dimethyl-3,3-diphenylpyrrolidine [Presence] in Urine |
| 2872 | u-fyl |  |  | 145 | 12 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  | Fentanyl [Presence] in Urine |

