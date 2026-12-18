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
Here is group 64.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3011927 | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,260 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 8,210 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,870 |
| 3020229 | Cytomegalovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 15,780 |
| 43055120 | Cytomegalovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 141,110 |
| 3030558 | Cytomegalovirus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 34,700 |
| 3043849 | Epstein Barr virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 6,480 |
| 648911 | Epstein Barr virus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 3022058 | Hepatitis B virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 18,100 |
| 3032567 | Hepatitis B virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 944,520 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 723,080 |
| 3018447 | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*6.[iU]/L | 1.000 | 2,322,600 |
| 3033564 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,340 |
| 3035069 | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 174,160 |
| 3007543 | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,550 |
| 3019978 | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 174,040 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,440 |
| 3020565 | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 214,260 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 649459 | Epstein Barr virus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | FALSE |  | 0.986 | 0 |
| 649109 | Epstein Barr virus DNA [log units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.982 | 0 |
| 37020352 | Herpes simplex virus 2 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.982 | 4,590 |
| 3002781 | Herpes simplex virus 1+2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.981 | 4,340 |
| 3966625 | Legionella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.981 | 0 |
| 36660536 | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.979 | 0 |
| 3048505 | Hepatitis B virus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.978 | 150,150 |
| 21493357 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.978 | 8,850 |
| 36031666 | Cytomegalovirus DNA [log units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.977 | 15,560 |
| 3034868 | Hepatitis C virus RNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.977 | 931,260 |
| 43055121 | Cytomegalovirus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.976 | 59,880 |
| 36660681 | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 3028369 | Herpes simplex virus 1+2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 52,990 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 21493356 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.972 | 8,850 |
| 1001833 | Epstein Barr virus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.971 | 0 |
| 3050079 | Epstein Barr virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.969 | 86,920 |
| 37020813 | Herpes simplex virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 3031625 | Herpes virus 6 DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.965 | 0 |
| 21493355 | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.965 | 8,860 |
| 1761722 | Cytomegalovirus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.965 | 10,980 |
| 3012381 | Cytomegalovirus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.963 | 114,420 |
| 3000453 | Epstein Barr virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.963 | 365,840 |
| 37019579 | Human papilloma virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 3027346 | Hepatitis B virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.962 | 131,840 |
| 37020750 | Herpes simplex virus 1 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 4,590 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.960 | 1,200 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 1761893 | Epstein Barr virus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.959 | 0 |
| 40765218 | Herpes virus 6A DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1469833 | Legionella pneumophila DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 3033230 | Cytomegalovirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.956 | 237,200 |
| 40765219 | Herpes virus 6B DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 1001594 | Epstein Barr virus DNA [log units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.953 | 0 |
| 1469726 | Herpes virus 7 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 3033240 | Hepatitis B virus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.952 | 81,480 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3046542 | Hepatitis B virus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.952 | 17,980 |
| 3016770 | Hepatitis C virus RNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.951 | 63,740 |
| 3008075 | Hepatitis C virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.951 | 765,570 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 37020902 | Legionella pneumophila DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,350 |
| 3049680 | Hepatitis C virus RNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.949 | 51,110 |
| 3003955 | Hepatitis B virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.949 | 47,380 |
| 3029536 | Hepatitis C virus RNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 11,770 |
| 40757337 | Cytomegalovirus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.949 | 22,160 |
| 36303340 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 40764154 | Human papilloma virus 6 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3022489 | Cytomegalovirus DNA [Units/volume] (viral load) in Specimen by Probe with signal amplification | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 69,910 |
| 3050637 | Epstein Barr virus DNA [Log #/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.948 | 24,690 |
| 40764139 | Human papilloma virus 39 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 40764155 | Human papilloma virus 11 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 332,100 |
| 40770181 | Legionella micdadei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1761538 | Legionella spp [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3038616 | Cytomegalovirus DNA [Log #/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.944 | 69,890 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3024429 | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by Probe with amplification | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 91,000 |
| 1761336 | Cytomegalovirus DNA [log units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.942 | 0 |
| 1259474 | Hepatitis B virus RNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.940 | 0 |
| 1761324 | Herpes virus 6 DNA [Log #/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.940 | 0 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 4,132,310 |
| 3965815 | Herpes virus 6 DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.939 | 0 |
| 1091275 | Cytomegalovirus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 21493358 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.938 | 8,850 |
| 3037329 | Epstein Barr virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.938 | 101,270 |
| 43534011 | Herpes simplex virus DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3032976 | Hepatitis B virus DNA [Units/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.935 | 0 |
| 37019632 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 7,490 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 109,410 |
| 3032151 | Hepatitis B virus DNA [log units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.933 | 0 |
| 3964883 | Cytomegalovirus DNA [Units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 0 |
| 3030141 | Hepatitis C virus RNA panel (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.932 | 13,080 |
| 3029564 | Herpes virus 6 DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.930 | 22,460 |
| 3006559 | Hepatitis B virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 1761344 | Epstein Barr virus DNA [Log #/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.930 | 0 |
| 3015451 | Hepatitis C virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 20,130 |
| 1176257 | Herpes simplex virus 1 DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 1,730 |
| 1259858 | Legionella pneumophila DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 3026432 | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by Probe with signal amplification | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 120,570 |
| 1176450 | Herpes simplex virus 2 DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3021884 | Cytomegalovirus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.927 | 97,540 |
| 3966472 | Herpes simplex virus 2 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 36305704 | Legionella pneumophila DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3023434 | Cytomegalovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3029015 | Hepatitis C virus RNA [log units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.924 | 2,650 |
| 3024974 | Cytomegalovirus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.924 | 380,060 |
| 3050934 | HIV 1+Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3031301 | Hepatitis C virus RNA [Units/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 0 |
| 3047596 | Herpes virus 6 DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.919 | 56,160 |
| 3032770 | Hepatitis B virus DNA [log units/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.919 | 0 |
| 3033027 | Herpes virus 6 DNA [#/volume] (viral load) in Bone marrow by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.919 | 0 |
| 3036097 | Cytomegalovirus DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 3,860 |
| 3032691 | Herpes virus 6 DNA [#/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.917 | 0 |
| 3022900 | Hepatitis B virus polymerase DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3029562 | Herpes virus 8 DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.916 | 0 |
| 3966532 | Herpes virus 6 DNA [Units/volume] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 0 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.914 | 2,410 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.913 | 0 |
| 3021488 | Cytomegalovirus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.912 | 49,050 |
| 3000409 | Cytomegalovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.911 | 3,940 |
| 3030394 | Hepatitis B virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.911 | 1,440 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 5,960 |
| 1260069 | Herpes virus 6A DNA [#/volume] (viral load) in Serum or Plasma by NAA with non-probe detection | LOINC | TRUE | 10*3/L | 0.908 | 0 |
| 40764144 | Human papilloma virus 53 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 1761862 | Herpes virus 6 DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.906 | 0 |
| 3965191 | Cytomegalovirus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.901 | 0 |
| 3006735 | Hepatitis A virus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3043907 | Cytomegalovirus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.900 | 5,380 |
| 36303912 | Cytomegalovirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3031287 | JC virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.896 | 0 |
| 3007514 | Hepatitis B virus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3039401 | Hepatitis C virus RNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3032233 | Herpes virus 6 DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.894 | 4,550 |
| 648359 | Cytomegalovirus DNA [Log #/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | FALSE |  | 0.894 | 0 |
| 647508 | Cytomegalovirus DNA [log units/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | FALSE |  | 0.894 | 0 |
| 3965246 | Cytomegalovirus DNA [Units/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 0 |
| 3031469 | Cytomegalovirus DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 1175245 | Hepatitis E virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3043396 | SARS coronavirus Urbani RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 36204254 | Human papilloma virus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3032390 | JC virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.890 | 0 |
| 1092389 | Cytomegalovirus DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.888 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 16,821,960 |
| 3044784 | Hepatitis B Virus YMDD [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.885 | 1,010 |
| 36304988 | Human coronavirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 42528658 | Hepatitis C virus genotype 3 [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 43055439 | Cytomegalovirus glycoprotein genotype in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3037947 | Hepatitis B virus S+pol gene [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 10,470 |
| 3032962 | Cytomegalovirus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.879 | 13,260 |
| 3050099 | BK virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.870 | 42,540 |
| 3031613 | Papova virus SV 40 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.870 | 0 |
| 3034629 | BK virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*6/L | 0.870 | 23,960 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 3032179 | Herpes virus 6 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.868 | 0 |
| 3049223 | Adenovirus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.868 | 1,840 |
| 3030415 | Papova virus SV 40 DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.866 | 0 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3028958 | Herpes virus 8 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.865 | 0 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.864 | 1,887,370 |
| 1761690 | JC virus DNA [Log #/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.858 | 0 |
| 3032682 | Adenovirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.855 | 30,470 |
| 3030407 | Herpes virus 8 DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.855 | 0 |
| 3965572 | JC virus DNA [Units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3028937 | Parvovirus B19 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.853 | 0 |
| 3033278 | JC virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.844 | 0 |
| 3029227 | Varicella zoster virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.842 | 17,420 |
| 3032185 | JC virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.841 | 0 |
| 3037636 | JC virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.834 | 4,570 |
| 1176173 | BK virus + JC virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.833 | 0 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 3034914 | Vaccinia virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.805 | 0 |
| 3050332 | BK virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.801 | 31,780 |
| 1761732 | Parapoxvirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.801 | 0 |
| 1761346 | Orf virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.799 | 0 |
| 3035401 | Herpes virus 6 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.798 | 9,070 |
| 3034305 | Orthopoxvirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.796 | 5,790 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.796 | 722,170 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.762 | 0 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.728 | 0 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.727 | 0 |
| 646357 | Human papilloma virus 16 panel - Plasma cell-free DNA | LOINC | FALSE |  | 0.727 | 0 |
| 42870371 | Human papilloma virus 16 and 18 and 31+33+35+39+45+51+52+56+58+59+66+68 DNA - Cervix | LOINC | TRUE |  | 0.725 | 59,200 |
| 42870370 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.723 | 412,320 |
| 745758 | Infectious agent detection by nucleic acid (DNA or RNA); Human Papillomavirus (HPV), separately reported high-risk types (eg, 16, 18, 31, 45, 51, 52) and high-risk pooled result(s) | CPT4 | TRUE |  | 0.721 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2958 | -cmvnh |  |  | 2595 | 1638 | 84% | name | 100 |  |  | N[211];A[64] | POS 3%, NEG 14%, BELOW 59% | -Cytomegalovirus, nukleiinihappo (kvant) |  |  |  | Cytomegalovirus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection |
| 2959 | -cmvnho |  |  | 1724 | 1417 | 100% | name | 99.59 |  |  | N[18];A[41] | POS 10%, NEG 58%, BELOW 2% | -Cytomegalovirus, nukleiinihappo (kval) |  |  |  | Cytomegalovirus DNA [Presence] in Specimen by NAA with probe detection |
| 2960 | -ebvnh |  |  | 1078 | 798 | 88% | name | 100 |  |  | N[68];A[34] | POS 6%, NEG 8%, BELOW 57% | -Epstein-Barrin virus, nukleiinihappo (kvant) |  |  |  | Epstein Barr virus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection |
| 2961 | -hhpvnho |  |  | 16728 | 8817 | 100% | name | 100 |  |  | N[3688];A[4225] | POS 33%, NEG 59% | -Papilloomavirus, nukleiinihappo, suuren riskin (kval) |  |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 2962 | -hmpvnho |  |  | 15805 | 10305 | 100% | name | 100 |  |  | N[970];A[95] | POS 1%, NEG 89% | -Humaani metapneumovirus, nukleiinihappo (kval) |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 2963 | -hpvnho |  |  | 25295 | 16952 | 100% | name | 100 |  |  | N[948];A[1367] | POS 10%, NEG 47% | -Papilloomavirus, nukleiinihappo (kval) |  |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 2964 | -hsv1nho |  |  | 817 | 697 | 100% | name | 100 |  |  | N[13];A[16] | POS 18%, NEG 79% |  |  |  |  | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection |
| 2965 | -hsv2nho |  |  | 816 | 697 | 100% | name | 100 |  |  | N[12];A[11] | POS 9%, NEG 87% |  |  |  |  | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection |
| 2966 | -hsvnho |  |  | 7973 | 6600 | 100% | name | 100 |  |  | N[1289];A[921] | POS 20%, NEG 49% | -Herpes simplex -virus, nukleiinihappo (kval) |  |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 2967 | -koronho |  |  | 9912 | 6346 | 100% | name | 100 |  |  | N[942];A[58] | POS 2%, NEG 82% | -Humaani koronavirus (muu kuin SARS-koronavirus-2), nukleiinihappo (kval) |  |  |  | Coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 2968 | -lepnnho |  |  | 10305 | 7270 | 100% | name | 100 |  |  | N[155] | POS <1%, NEG 86% | -Legionella pneumophila, nukleiinihappo (kval) |  |  |  | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection |
| 2969 | -papilloomavirus(hpv),nukleiinihappo(kval),suu |  |  | 551 | 392 | 100% | name | 100 |  |  | A[193] |  |  |  |  |  | Human papilloma virus DNA [Presence] in Mouth by NAA with probe detection |
| 2970 | -povnh |  |  | 1656 | 360 | 94% | name | 100 |  |  | A[73] | POS 7%, NEG 16% |  |  |  |  | Polyomavirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection |
| 2971 | b-hhv6nh |  |  | 1034 | 379 | 69% | name | 100 |  |  | N[263] | BELOW 94% | B -Human herpesvirus-6 (HHV-6), nukleiinihappo (kvant) |  | Blood |  | Human herpesvirus 6 DNA [#/volume] (viral load) in Blood by NAA with probe detection |
| 2972 | cytomegalovirus,nukleiinihappo |  |  | 534 | 121 | 95% | name | 100 |  |  | N[7];A[34] | NEG 1% |  |  |  |  | Cytomegalovirus DNA in Specimen by NAA with probe detection |
| 2973 | cytomegalovirus,nukleiinihappo(kvant),plasmasta |  |  | 720 | 174 | 85% | name | 100 |  |  |  |  |  |  |  |  | Cytomegalovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2974 | hhpvnho |  |  | 3412 | 1786 | 100% | name | 100 |  |  | A[967] | POS 23%, NEG 49% |  | -Papilloomavirus, nukleiinihappo, suuren riskin (kval) |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 2975 | hmpvnho |  |  | 3742 | 2020 | 100% | name | 100 |  |  | A[50] | POS 1%, NEG 98% |  | -Humaani metapneumovirus, nukleiinihappo (kval) |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 2976 | li-cmvnho |  |  | 886 | 771 | 100% | name | 100 |  |  |  | NEG 98% | Li-Cytomegalovirus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2977 | li-hhv6nh |  |  | 696 | 640 | 100% | name | 100 |  |  | N[224] | NEG 99% | Li -Human herpesvirus-6 (HHV-6), nukleiinihappo (kvant) |  | Cerebrospinal fluid |  | Human herpesvirus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2978 | li-hhv6nho |  |  | 1139 | 983 | 100% | name | 100 |  |  |  | NEG 98% | Li-Human herpesvirus-6, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Human herpesvirus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2979 | li-hsv1nho |  |  | 1066 | 892 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 98% | Li-Herpes simplex -virus 1, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2980 | li-hsv2nho |  |  | 1034 | 905 | 100% | name | 100 |  |  |  | POS <1%, NEG 98% | Li-Herpes simplex -virus 2, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2981 | li-hsvnho |  |  | 3115 | 2775 | 100% | name | 100 |  |  | N[576];A[22] | POS 2%, NEG 94% | Li-Herpes simplex -virus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2982 | p-cmvnh | iu/ml | iu/ml | 10470 | 1760 | 16% | name+unit+values | 0.55 | [42, 56, 76, 110, 160, 245, 440, 918, 3100] | AF[,20] AM[,20] | N[195];A[5892];H[39] |  | P -Cytomegalovirus, nukleiinihappo (kvant) |  | Plasma |  | Cytomegalovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2983 | p-cmvnh | u/ml | u/ml | 1466 | 268 | 2% | name+unit+values | 0 | [100, 150, 200, 250, 400, 600, 900, 1700, 4700] |  |  |  | P -Cytomegalovirus, nukleiinihappo (kvant) |  | Plasma |  | Cytomegalovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2984 | p-cmvnh |  |  | 52104 | 10294 | 81% | name | 99.91 |  | AF[,20] AM[,20] | N[9578];A[338] | POS 1%, NEG 8%, BELOW 83% | P -Cytomegalovirus, nukleiinihappo (kvant) |  | Plasma |  | Cytomegalovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2985 | p-ebvnh | iu/ml | iu/ml | 1536 | 454 | 6% | name+unit+values | 0 | [43, 59, 81, 120, 200, 330, 640, 1409, 5827] |  | N[21];A[1037] |  | P -Epstein-Barrin virus, nukleiinihappo (kvant) |  | Plasma |  | Epstein Barr virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2986 | p-ebvnh | u/ml | u/ml | 738 | 265 | 3% | name+unit+values | 8.81 | [50, 50, 100, 200, 300, 600, 1700, 5300, 35000] |  |  |  | P -Epstein-Barrin virus, nukleiinihappo (kvant) |  | Plasma |  | Epstein Barr virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2987 | p-ebvnh |  |  | 24349 | 7985 | 90% | name | 100 |  |  | N[5880];A[26] | NEG <1%, BELOW 94% | P -Epstein-Barrin virus, nukleiinihappo (kvant) |  | Plasma |  | Epstein Barr virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2988 | p-hcvnh |  |  | 1245 | 967 | 85% | name | 98.15 |  | AF[,12] AM[,12] | N[319];A[18] | NEG <1%, BELOW 89% | P -Hepatiitti C -virus, nukleiinihappo (kvant) |  | Plasma |  | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2989 | p-hcvnho |  |  | 1024 | 732 | 100% | name | 100 |  |  | A[35] | POS 13%, NEG 85% | P -Hepatiitti C-virus, nukleiinihappo (kval) |  | Plasma |  | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection |
| 2990 | papillomavirus,nukleiinihappo(kval) |  |  | 757 | 434 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 2991 | papilloomavirus(hpv),nukleiinihappo(kval) |  |  | 897 | 460 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 2992 | polyoomavirus,nukleiinihappo |  |  | 600 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  | Polyomavirus DNA in Specimen by NAA with probe detection |
| 2993 | povnh |  |  | 1238 | 240 | 100% | name | 100 |  |  | A[224] | POS 12%, NEG 32% |  | Polyoomavirus, nukleiinihappo (kvant) |  |  | Polyomavirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection |
| 2994 | pt-papahpv |  |  | 8850 | 4517 | 100% | name | 100 |  |  | N[2293];AA[3160] |  | Pt-Gynekologinen irtosolututkimus ja papilloomavirus, nukleiinihappo, suuren riskin (kval) |  | Patient |  | Cytology and Human papilloma virus high risk DNA panel - Cervix |
| 2995 | s-hbvnh |  |  | 2044 | 1246 | 93% | name | 100 |  |  | N[520];A[94] | NEG <1%, BELOW 77% | S -Hepatiitti B -virus, nukleiinihappo (kvant) |  | Serum |  | Hepatitis B virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2996 | s-hbvnho |  |  | 1384 | 1102 | 100% | name | 100 |  |  | N[121];A[12] | POS 2%, NEG 95%, BELOW 2% | S -Hepatiitti B -virus, nukleiinihappo (kval) |  | Serum |  | Hepatitis B virus DNA [Presence] in Serum or Plasma by NAA with probe detection |
| 2997 | s-hcvnh |  |  | 2853 | 1827 | 93% | name | 98.88 |  |  | N[187];A[62] | POS 7%, NEG 38%, BELOW 30% | S -Hepatiitti C -virus, nukleiinihappo (kvant) |  | Serum |  | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 2998 | s-hcvnho |  |  | 5371 | 3556 | 100% | name | 100 |  |  | N[1416];A[617] | POS 15%, NEG 71% | S -Hepatiitti C -virus, nukleiinihappo (kval) |  | Serum |  | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection |
| 2999 | u-povnh |  |  | 1014 | 227 | 100% | name | 100 |  |  | N[336] |  | U -Polyoomavirus, nukleiinihappo (kvant) |  | Urine |  | Polyomavirus DNA [#/volume] (viral load) in Urine by NAA with probe detection |

