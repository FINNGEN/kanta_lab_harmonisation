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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 15.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 1.000 | 0 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 3,211,370 |
| 3022761 | Ku Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 30,750 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.973 | 184,260 |
| 40768023 | Ku Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.958 | 2,160 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.943 | 50,240 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.941 | 0 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.933 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.931 | 71,820 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.926 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.925 | 71,435,870 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.917 | 0 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 0 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 0 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.912 | 11,910,750 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.910 | 0 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 745,350 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.902 | 0 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.895 | 0 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.893 | 4,094,730 |
| 42870555 | Ku Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.892 | 0 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.889 | 0 |
| 1176420 | Epithelial cells.renal [Presence] in Urine sediment | LOINC | TRUE |  | 0.888 | 54,990 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 1002341 | TPMT gene and NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.887 | 0 |
| 3043138 | Epithelial cells.renal [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.881 | 66,010 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.872 | 19,000 |
| 37170857 | Mugwort pollen specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.872 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.872 | 0 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.866 | 463,900 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 646972 | Ku Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 3966317 | NAT2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3966791 | NDUFAF5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 40768021 | He Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.832 | 18,220 |
| 3038834 | MUTYH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3005386 | K Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 2,180 |
| 42528660 | NBN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 3,510 |
| 1002050 | NUDT15 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.829 | 3,000 |
| 40763551 | SLC22A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 3,480 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 2,060 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 3045231 | UGT1A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 2,320 |
| 3002134 | U Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.824 | 10,660 |
| 40766001 | Ku Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.822 | 0 |
| 1091317 | Ku Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.817 | 0 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.806 | 0 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.804 | 1,370 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.788 | 0 |
| 3965382 | Torch Ab.IgG panel - Serum | LOINC | TRUE |  | 0.776 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.769 | 0 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.764 | 511,750 |
| 1259690 | Tick-borne Ab panel - Serum | LOINC | TRUE |  | 0.761 | 0 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.759 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.758 | 0 |
| 40759267 | Fungal Ab panel - Serum | LOINC | TRUE |  | 0.754 | 0 |
| 42528600 | Ganglioside Ab panel - Serum | LOINC | TRUE |  | 0.754 | 0 |
| 36674484 | Alcohol Use Disorders Identification Test for Primary Care score | SNOMED | TRUE |  | 0.752 | 0 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.750 | 0 |
| 4217958 | Histocompatibility crossmatch | SNOMED | TRUE |  | 0.738 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.735 | 0 |
| 3050943 | Newborn hearing screening panel | LOINC | TRUE |  | 0.725 | 0 |
| 3965290 | Total score (0 to 7) | LOINC | TRUE |  | 0.709 | 0 |
| 37208713 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Alcohol total score | SNOMED | TRUE |  | 0.707 | 0 |
| 1988459 | Total score NRS_2002 | LOINC | TRUE |  | 0.696 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.696 | 239,540 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.694 | 0 |
| 43533765 | Newborn hearing screen panel of Ear - left | LOINC | TRUE |  | 0.694 | 0 |
| 37208716 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Sedative total score | SNOMED | TRUE |  | 0.689 | 0 |
| 4018610 | HLA typing, mixed lymphocyte culture | SNOMED | TRUE |  | 0.680 | 6,030 |
| 4058764 | HLA tissue typing | SNOMED | TRUE |  | 0.680 | 0 |
| 1988902 | Total score age adjusted | LOINC | TRUE |  | 0.679 | 0 |
| 37208714 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Cannabis total score | SNOMED | TRUE |  | 0.677 | 0 |
| 37208712 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Tobacco total score | SNOMED | TRUE |  | 0.670 | 0 |
| 1002345 | Substance use disorder score | LOINC | TRUE |  | 0.669 | 0 |
| 37208715 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Stimulant total score | SNOMED | TRUE |  | 0.666 | 0 |
| 4101791 | Human leukocyte antigen gene test | SNOMED | TRUE |  | 0.663 | 0 |
| 4094296 | Human leukocyte antigen genotype determination | SNOMED | TRUE |  | 0.662 | 171,380 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.662 | 57,870 |
| 37021251 | Total score ORT | LOINC | TRUE |  | 0.661 | 0 |
| 4262296 | Human leukocyte antigen phenotyping | SNOMED | TRUE |  | 0.661 | 0 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.659 | 0 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.658 | 5,702,030 |
| 37208717 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Opioid total score | SNOMED | TRUE |  | 0.657 | 0 |
| 4095323 | Human leukocyte antigen isotype determination | SNOMED | TRUE |  | 0.656 | 0 |
| 647564 | Total score Reported.SARC-F | LOINC | FALSE |  | 0.656 | 0 |
| 40758359 | Immunophenotyping study | LOINC | TRUE |  | 0.652 | 31,640 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.648 | 0 |
| 1259585 | Total score Hendrich II | LOINC | TRUE |  | 0.647 | 0 |
| 36684305 | Assessment score | SNOMED | TRUE |  | 0.644 | 0 |
| 4014770 | HLA typing, primed lymphocyte culture | SNOMED | TRUE |  | 0.642 | 3,570 |
| 1175343 | PESI Total score | LOINC | TRUE |  | 0.640 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.637 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.637 | 247,690 |
| 4018612 | HLA serotyping | SNOMED | TRUE |  | 0.636 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.631 | 2,719,960 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.628 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.626 | 2,926,940 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.621 | 0 |
| 2213281 | Level II - Surgical pathology, gross and microscopic examination Appendix, incidental Fallopian tube, sterilization Fingers/toes, amputation, traumatic Foreskin, newborn Hernia sac, any location Hydrocele sac Nerve Skin, plastic repair Sympathetic gang... | CPT4 | TRUE |  | 0.614 | 4,487,300 |
| 4091748 | PUVA test | SNOMED | TRUE |  | 0.584 | 0 |
| 44791396 | Diagnostic ultraviolet skin test | SNOMED | TRUE |  | 0.567 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 675 | -ku72/86 |  |  | 1000 | 857 | 100% | name | 100 |  |  | A[13] | POS 2%, NEG 98% |  |  |  |  | Ku Ab [Presence] in Serum |
| 676 | -nudt15 |  |  | 3128 | 3023 | 100% | name+values | 97.63 | [16, 16, 16, 16, 16, 16, 16, 16, 16] |  | N[1450] |  |  |  |  |  | NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 677 | -tupa15 |  |  | 118 | 108 | 89% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology study |
| 678 | audit | form | form | 399 | 398 | 33% | name+unit+values | 0 | [0, 1, 2, 2, 3, 4, 5, 7, 9] |  |  |  |  |  |  |  | Total score [AUDIT] |
| 679 | audit |  |  | 826 | 730 | 67% | name+values | 4.12 | [0, 1, 1, 2, 3, 4, 4, 6, 8] |  | N[132] | BELOW <1% |  |  |  |  | Total score [AUDIT] |
| 680 | audit-c |  |  | 187 | 163 | 100% | name+values | 0 | [1, 1, 2, 2, 3, 3, 3, 4, 5] |  |  |  |  |  |  |  | Total score [AUDIT-C] |
| 681 | auditkysely | form | form | 414 | 411 | 100% | name+unit+values | 0 | [0, 1, 1, 2, 3, 3, 4, 6, 7] |  |  |  |  |  |  |  | Total score [AUDIT] |
| 682 | bup |  |  | 644 | 77 | 100% | name | 100 |  |  |  | NEG 33% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 683 | bup10 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Buprenorphine [Presence] in Urine |
| 684 | ku72/86 |  |  | 1514 | 1335 | 100% | name | 100 |  |  |  | POS <1%, NEG 90% |  |  |  |  | Ku Ab [Presence] in Serum |
| 685 | pt-aud-koj |  |  | 121 | 37 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 686 | pt-audio |  |  | 661 | 601 | 100% | name | 100 |  |  | N[60] |  |  |  | Patient |  | Audiometry panel |
| 687 | pt-audio, |  |  | 249 | 238 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 688 | pt-audio,tk |  |  | 446 | 407 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 689 | pt-audio-1 |  |  | 1337 | 1181 | 98% | name | 97.31 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 690 | pt-audio/i |  |  | 442 | 399 | 100% | name+values | 4.07 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  | Patient |  | Audiometry panel |
| 691 | pt-audit |  |  | 116 | 111 | 100% | name+values | 5.17 | [0, 1, 1, 2, 3, 3, 4, 5, 8] |  |  |  |  |  | Patient |  | Total score [AUDIT] |
| 692 | pt-kudsop |  |  | 614 | 604 | 100% | name | 100 |  |  | N[442] |  |  |  | Patient |  | Histocompatibility study |
| 693 | pt-uvb |  |  | 831 | 43 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Ultraviolet B phototherapy |
| 694 | pujo | u/ml | u/ml | 120 | 117 | 15% | name+unit+values | 0 | [0.05, 0.35, 0.45, 0.56, 0.82, 1.2, 1.7, 4.6, 7.4] |  | A[96] |  |  |  |  |  | Mugwort (Artemisia vulgaris) IgE Ab [Units/volume] in Serum |
| 695 | pujo |  |  | 649 | 625 | 80% | name+values | 81.51 | [0, 0.4, 0.49, 0.63, 0.81, 1, 1.4, 2.3, 4] | AF[,0.35] AM[,0.35] | N[14];A[104] | BELOW 82% |  |  |  |  | Mugwort (Artemisia vulgaris) IgE Ab [Units/volume] in Serum |
| 696 | s-kb-lop |  |  | 192 | 190 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 697 | s-kuab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 1%, NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Ku Ab [Presence] in Serum |
| 698 | s-kudosab |  |  | 1068 | 989 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Serum |  | Tissue Ab panel - Serum |
| 699 | s-pujospe | u/ml | u/ml | 646 | 624 | 67% | name+unit+values | 12.85 | [0.01, 0.02, 0.04, 0.1, 0.16, 0.29, 0.52, 1.06, 2.28] |  | A[136] |  |  |  | Serum |  | Mugwort (Artemisia vulgaris) IgE Ab [Units/volume] in Serum |
| 700 | s-pujospe |  |  | 313 | 300 | 33% | name | 83.39 |  |  | N[12];A[7] | BELOW 78% |  |  | Serum |  | Mugwort (Artemisia vulgaris) IgE Ab [Units/volume] in Serum |
| 701 | ts-tupa15 | form | form | 238 | 225 | 29% | name+unit | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study |
| 702 | ts-tupa15 |  |  | 583 | 526 | 71% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study |
| 703 | u-bup |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 704 | u-bupre-0 |  |  | 642 | 391 | 100% | name | 100 |  |  |  | POS 1%, NEG 97% |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 705 | u-tub.ep | u/field | u/field | 128 | 96 | 6% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[128] |  |  |  | Urine |  | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field |
| 706 | u-tub.ep |  |  | 2024 | 585 | 94% | name | 100 |  |  | N[2024] |  |  |  | Urine |  | Epithelial cells.renal [#/area] in Urine sediment |
| 707 | u-tubulep | u/field | u/field | 123 | 112 | 68% | name+unit+values | 7.32 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field |

