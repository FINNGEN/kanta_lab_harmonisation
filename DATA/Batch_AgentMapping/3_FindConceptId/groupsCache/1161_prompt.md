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
Here is group 1161.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 332,100 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 1.000 | 220,360 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,332,170 |
| 42868425 | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 320,080 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,621,630 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 1.000 | 3,560 |
| 3007286 | Helminth identified in Specimen | LOINC | TRUE |  | 1.000 | 304,920 |
| 3002653 | Hepatitis C virus genotype [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 656,620 |
| 3048542 | Hepatitis C virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,170 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 331,840 |
| 3003310 | Rh [Type] in Blood | LOINC | TRUE |  | 1.000 | 5,309,100 |
| 3042552 | Rheumatoid factor [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 37020007 | Mycoplasma genitalium DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.995 | 2,260 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 0 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 170,440 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 37,100 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 5,960 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 53,760 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,887,370 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,887,060 |
| 37020188 | Mycoplasma genitalium DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 36306032 | Mycoplasma genitalium DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.947 | 20,340 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3053003 | Hepatitis C virus genotype [Identifier] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.943 | 3,600 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.942 | 0 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 38,810 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 42528657 | Hepatitis C virus genotype 1 [Type] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37019579 | Human papilloma virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 40764144 | Human papilloma virus 53 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 40764139 | Human papilloma virus 39 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 36304050 | Mycoplasma genitalium DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.935 | 3,460 |
| 40764154 | Human papilloma virus 6 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1761869 | Mycoplasma genitalium rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 40764155 | Human papilloma virus 11 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 0 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 645339 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.934 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 1470006 | Mycoplasma genitalium DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 43,860 |
| 36306023 | Mycoplasma genitalium DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.932 | 5,030 |
| 3011030 | Human papilloma virus rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 6,100 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.932 | 288,870 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 199,410 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 40764145 | Human papilloma virus 58 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 1091533 | Mycoplasma genitalium DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.923 | 0 |
| 37019507 | Mycoplasma genitalium DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3010133 | Helminth identified in Specimen by Macro/micro identification | LOINC | TRUE |  | 0.915 | 3,990 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3031927 | Hepatitis C virus genotype [Identifier] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 3020138 | Lactate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 1,082,580 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 58,790 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.911 | 5,502,240 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.910 | 5,546,280 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.909 | 3,200 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 21491077 | Lactyl lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 0.906 | 543,550 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 42528658 | Hepatitis C virus genotype 3 [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 40762097 | Lactate [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3020156 | D-Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.894 | 544,330 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3027293 | Helminth identified in Specimen by Permanent mount | LOINC | TRUE |  | 0.893 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 33,370 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.890 | 2,402,890 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 46234833 | Bacteria identified in Abscess by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.887 | 0 |
| 3020978 | Hepatitis B virus genotype [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.887 | 6,930 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.885 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 44816651 | Blood group antigens present [Identifier] in Blood by IAT | LOINC | TRUE |  | 0.883 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.883 | 144,830 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3006108 | Helminth+Arthropod identified in Specimen | LOINC | TRUE |  | 0.881 | 1,340 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.881 | 197,850 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.880 | 152,390 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.873 | 0 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.873 | 151,960 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.873 | 0 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.873 | 723,080 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.871 | 107,300,520 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.871 | 151,950 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.871 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 43055440 | Hepatitis D virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3011797 | Bacteria identified in Abscess by Aerobe culture | LOINC | TRUE |  | 0.868 | 26,320 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 40762910 | Lactate [Moles/volume] in Serum or Plasma --post exercise | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 1470002 | Bacteria identified in Abscess by Anaerobe culture | LOINC | TRUE |  | 0.867 | 0 |
| 3008193 | Fungus identified in Specimen by Fungus stain | LOINC | TRUE |  | 0.866 | 72,430 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.860 | 7,220 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.858 | 0 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3015667 | Rh [Type] in Cord blood | LOINC | TRUE |  | 0.858 | 17,960 |
| 4007816 | Helminth identification | SNOMED | TRUE |  | 0.854 | 0 |
| 3027969 | Bacteria identified in Wound by Anaerobe culture | LOINC | TRUE |  | 0.854 | 10,420 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.853 | 116,475,150 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3025602 | Rheumatoid factor [Units/volume] in Synovial fluid by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.852 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 37021073 | Hepatitis C virus genotype in Serum or Plasma by Sequencing | LOINC | TRUE |  | 0.848 | 455,660 |
| 3008778 | Blood group antigens present [Identifier] in Blood product unit | LOINC | TRUE |  | 0.848 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 3015451 | Hepatitis C virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 20,130 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 40763485 | Hepatitis E virus genotype [Identifier] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3011259 | Rheumatoid factor [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3027452 | Rheumatoid factor [Units/volume] in Body fluid by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.841 | 11,970 |
| 1091871 | Bacteria identified in Surgical wound by Anaerobe culture | LOINC | TRUE |  | 0.841 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 36304293 | Hepatitis A virus genotype in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 0 |
| 44816652 | Blood group antigens present [Identifier] in Blood by Immediate spin | LOINC | TRUE |  | 0.839 | 0 |
| 46234834 | Bacteria identified in Bone by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.839 | 62,530 |
| 3017227 | Bacteria identified in Wound deep by Anaerobe culture | LOINC | TRUE |  | 0.838 | 18,330 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 3012966 | Bacteria identified in Tissue by Anaerobe culture | LOINC | TRUE |  | 0.837 | 17,250 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.835 | 3,020 |
| 646959 | Rheumatoid factor [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 3017403 | Rh [Type] in Blood from Newborn | LOINC | TRUE |  | 0.834 | 0 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.832 | 124,890 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.829 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.828 | 3,361,380 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.822 | 192,170 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 1175944 | Helminth identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 3004018 | Blood group antigens present [Identifier] on Red Blood Cells from Donor | LOINC | TRUE |  | 0.820 | 0 |
| 40768449 | Lymphocyte subset interpretation in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.819 | 2,090 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.818 | 242,730 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 40757547 | Rh [Type] in Blood from Fetus | LOINC | TRUE |  | 0.816 | 0 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.807 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.807 | 3,919,530 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.804 | 795,060 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.801 | 0 |
| 3008474 | Rh [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.800 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.799 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.797 | 0 |
| 3034841 | Rh [Type] in Amniotic fluid | LOINC | TRUE |  | 0.795 | 0 |
| 42869631 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.794 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.791 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.790 | 2,250 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.787 | 212,050 |
| 3051995 | Rh [Type] in Blood--after transfusion reaction | LOINC | TRUE |  | 0.787 | 0 |
| 4248677 | Paroxysmal nocturnal hemoglobinuria cell marker analysis | SNOMED | TRUE |  | 0.787 | 0 |
| 3009597 | Helminth+Arthropod identified in Specimen by Rearing/Culture | LOINC | TRUE |  | 0.785 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.784 | 765,260 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.779 | 0 |
| 3015498 | Blood group antigens absent [Identifier] in Blood product unit | LOINC | TRUE |  | 0.779 | 0 |
| 3020039 | Parasite identified in Specimen by Inspection | LOINC | TRUE |  | 0.779 | 0 |
| 645594 | Blasts assessment in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.774 | 0 |
| 36304260 | Rh group Ag [Type] on Red Blood Cells | LOINC | TRUE |  | 0.771 | 93,450 |
| 37393172 | Paroxysmal nocturnal haemoglobinuria cell marker analysis | SNOMED | TRUE |  | 0.770 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.769 | 0 |
| 42869627 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.767 | 0 |
| 3035653 | Mycoplasma pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.766 | 9,960 |
| 4036360 | Helminth OR arthropod identification | SNOMED | TRUE |  | 0.761 | 0 |
| 647840 | CLL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.760 | 0 |
| 648844 | B-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.760 | 0 |
| 3011423 | Mycobacterium sp identified in Isolate | LOINC | TRUE |  | 0.759 | 9,020 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.757 | 0 |
| 648549 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.756 | 0 |
| 3032359 | Rh [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.756 | 0 |
| 3012323 | Lymphocytes/Leukocytes in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.755 | 8,090 |
| 647524 | CD19-CD3-CD56+ (NK)/Cells in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.746 | 0 |
| 3007276 | Blood group antigens absent [Identifier] on Red Blood Cells from Donor | LOINC | TRUE |  | 0.744 | 0 |
| 646164 | Blasts/Cells in Blood by Flow cytometry (FC) | LOINC | FALSE |  | 0.741 | 0 |
| 648522 | CD3 cells/Lymphocytes in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.741 | 0 |
| 37020063 | Plasma cells [#] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.739 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.738 | 0 |
| 646688 | Cells.CD3-CD19+/Cells in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.738 | 0 |
| 3006874 | Mycobacterial strain [Type] in Isolate by Mycobacterial subtyping | LOINC | TRUE |  | 0.737 | 0 |
| 648104 | CD3+CD5+ cells/Cells in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.737 | 0 |
| 645119 | Cells.CD20+/Cells.CD19+ in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.735 | 0 |
| 37019535 | Polyclonal plasma cells [#] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.733 | 0 |
| 649383 | Cells.CD3+CD19- (T cells)/Lymphocytes in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.732 | 0 |
| 4214425 | Immunophenotyping | SNOMED | TRUE |  | 0.731 | 0 |
| 1616886 | Cycloheximide [Susceptibility] in Isolate Qualitative | LOINC | TRUE |  | 0.730 | 0 |
| 3029549 | Blood group antibody titered [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.730 | 39,820 |
| 3017604 | Mycoplasma capricolum ss capripneumonia Ag [Presence] in Specimen | LOINC | TRUE |  | 0.729 | 0 |
| 3011061 | Mycoplasma sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.729 | 0 |
| 3016009 | Mycoplasma pneumoniae rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.729 | 19,710 |
| 3007039 | Tobramycin [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.728 | 0 |
| 3015950 | Clofazimine [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.727 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.727 | 0 |
| 3010213 | Para aminosalicylate [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.727 | 0 |
| 3003862 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.725 | 0 |
| 3005863 | Doxycycline [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.725 | 0 |
| 43533831 | B cell+T cell crossmatch [Interpretation] Qualitative by Flow cytometry (FC) | LOINC | TRUE |  | 0.723 | 1,840 |
| 36305444 | Trichomonas vaginalis and Mycoplasma genitalium DNA panel - Specimen | LOINC | TRUE |  | 0.723 | 0 |
| 3039554 | Mycoplasma sp identified in Specimen | LOINC | TRUE |  | 0.722 | 4,640 |
| 1091957 | CD3+ CD14+ CD19+CD20+ CD45+CD56+CD123+HLA-DR [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.721 | 0 |
| 1001624 | Platelet glycoprotein disorder [Interpretation] in Blood by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.719 | 0 |
| 40758286 | Minocycline [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.717 | 0 |
| 40769761 | Cellularity assessment [Interpretation] in Specimen by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.717 | 21,120 |
| 3023503 | Ofloxacin [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.716 | 0 |
| 40763884 | Lymphocytes/Leukocytes in Specimen by Flow cytometry (FC) | LOINC | TRUE | % | 0.715 | 0 |
| 1092354 | Mycoplasma pneumoniae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.714 | 0 |
| 3044366 | Platelet associated Ab [Presence] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.713 | 0 |
| 44806471 | Paroxysmal nocturnal haemoglobinuria glycosyl-PI measurement | SNOMED | TRUE |  | 0.709 | 0 |
| 3033167 | Mycoplasma sp [Presence] in Specimen by Hoechst stain | LOINC | TRUE |  | 0.707 | 0 |
| 3966144 | Mycoplasma hyopneumoniae [Titer] in Specimen | LOINC | TRUE |  | 0.705 | 0 |
| 1761645 | Mycoplasma genitalium rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.705 | 0 |
| 3018455 | Mycoplasma gallisepticum Ag [Presence] in Specimen | LOINC | TRUE |  | 0.704 | 0 |
| 3036506 | Platelet associated IgG Ab [Presence] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.704 | 5,560 |
| 3032282 | I group phenotype [Identifier] in Blood | LOINC | TRUE |  | 0.704 | 0 |
| 3012430 | Mycoplasma pneumoniae rRNA [Presence] in Sputum by Probe | LOINC | TRUE |  | 0.703 | 0 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.699 | 0 |
| 3042392 | Prothrombin time (PT) PIVKA insensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.698 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.695 | 0 |
| 1092272 | CD3+CD11c+CD14+CD19+CD20+CD45+CD56+HLA-DR+ [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.689 | 0 |
| 40763494 | Large granular lymphocytes/Leukocytes in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.686 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.683 | 0 |
| 3023072 | Platelet associated IgM Ab [Presence] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.681 | 13,750 |
| 3035988 | Platelet associated IgA Ab [Presence] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.675 | 0 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.673 | 0 |
| 43533421 | Erythropoietin (EPO) induced platelet IgM Ab [Presence] in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE |  | 0.671 | 0 |
| 3035289 | Platelet Ab [Presence] in Serum by Flow cytometry (FC) | LOINC | TRUE |  | 0.671 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7047 | -hcvnhty |  |  | 136 | 115 | 100% | name | 53.68 |  |  |  |  | -Hepatiitti C -virus, genotyypitys |  |  |  | Hepatitis C virus genotype [Identifier] in Specimen by NAA with probe detection |
| 7048 | -hpvnhty |  |  | 130 | 116 | 100% | name | 100 |  |  | N[20];A[43] | POS 39%, NEG 45% | -Papilloomavirus, genotyypin määritys |  |  |  | Human papilloma virus [Presence] in Specimen by NAA with probe detection |
| 7049 | -humanpapillomavirusgenotyyppi16 |  |  | 468 | 302 | 100% | name | 100 |  |  | N[16];A[17] | NEG 93% |  |  |  |  | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection |
| 7050 | -humanpapillomavirusgenotyyppi18 |  |  | 467 | 302 | 100% | name | 100 |  |  | N[17] | NEG 98% |  |  |  |  | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection |
| 7051 | -humanpapillomavirusgenotyyppimuupatogeeninenhpv |  |  | 252 | 183 | 100% | name | 100 |  |  | N[16];A[44] | NEG 82% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 7052 | -matolm |  |  | 166 | 136 | 100% | name | 100 |  |  | N[28];A[8] | NEG 14% | -Mato, lajimääritys |  |  |  | Helminth identified in Specimen |
| 7053 | -mycohe |  |  | 332 | 242 | 100% | name | 100 |  |  | N[171] |  | -Mycobacterium, herkkyysmääritys |  |  |  | Mycobacterium [Susceptibility] in Isolate |
| 7054 | -mycoplasmagenitalium,nukleiinihappo(kval),refleksinäherkkyysmääritys |  |  | 260 | 181 | 100% | name | 100 |  |  | N[89] |  |  |  |  |  | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection |
| 7055 | -mygehe |  |  | 279 | 231 | 100% | name | 100 |  |  | N[122] |  | -Mycoplasma genitalium, herkkyysmääritys |  |  |  | Mycoplasma genitalium [Susceptibility] in Specimen |
| 7056 | -mypnhe |  |  | 205 | 184 | 100% | name | 100 |  |  | N[101] |  | -Mycoplasma pneumoniae, herkkyysmääritys |  |  |  | Mycoplasma pneumoniae [Susceptibility] in Specimen |
| 7057 | -sienlm |  |  | 200 | 162 | 100% | name | 100 |  |  | N[37] |  | -Sieni, lajimääritys |  |  |  | Fungus identified in Specimen |
| 7058 | b-hemoglobiini-a1c,(mmol/mol)pika,hoitoyksiköt | mmol/mol | mmol/mol | 327 | 165 | 100% | name+unit+values | 0 | [46, 51, 53, 56, 58, 62, 66, 74, 85] |  | H[313] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 7059 | b-pahanlaatuisenveritaudinimmunofenotyypitys |  |  | 115 | 95 | 100% | name | 100 |  |  | N[28] |  |  |  | Blood |  | Immunophenotyping [Interpretation] in Blood by Flow cytometry (FC) |
| 7060 | b-pnhfc |  |  | 102 | 82 | 89% | name | 100 |  |  |  |  | B -PNH, Immunofenotyypitys |  | Blood |  | Paroxysmal nocturnal hemoglobinuria [Interpretation] in Blood by Flow cytometry (FC) |
| 7061 | bm-pahanlaatuisenveritaudinimmunofenotyypitys |  |  | 299 | 260 | 100% | name | 100 |  |  | N[62] |  |  |  | Bone marrow |  | Immunophenotyping [Interpretation] in Bone marrow by Flow cytometry (FC) |
| 7062 | bm-pahanlaatuisenveritaudinimmunofenotyyppinenjäännöstautianalyysi |  |  | 217 | 69 | 100% | name | 100 |  |  | N[72] |  |  |  | Bone marrow |  | Minimal residual disease [Interpretation] in Bone marrow by Flow cytometry (FC) |
| 7063 | cb-inr,pikamääritys |  |  | 201 | 198 | 100% | name+values | 0.5 | [1, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2] |  | N[181];A[20] |  |  |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 7064 | crp-pikamääritys | mg/l | mg/l | 670 | 289 | 86% | name+unit+values | 0 | [2, 6, 10, 17, 27, 40, 54, 80, 107] | AF[0,8] AM[0,8] | N[185];H[485] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 7065 | crp-pikamääritys |  |  | 106 | 95 | 14% | name | 100 |  | AF[0,8] AM[0,8] | N[87];H[19] | ABOVE 16%, BELOW 84% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 7066 | e-abo-jarh-veriryhmämääritys |  |  | 294 | 253 | 100% | name | 100 |  |  | N[252] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 7067 | e-abo-jarh-veriryhmämääritys,neuvolanäyte |  |  | 273 | 219 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 7068 | e-rh-ty |  |  | 365 | 351 | 100% | name | 100 |  |  |  |  | E -Rh, antigeenityypitys |  | Erythrocyte | Typing | Rh [Type] in Blood |
| 7069 | e-vr-ty |  |  | 175 | 175 | 100% | name | 100 |  |  | N[58] |  | E -Veriryhmä antigeenityypitys |  | Erythrocyte | Typing | Blood group antigens [Identifier] in Blood |
| 7070 | fp-rf |  |  | 130 | 119 | 79% | name | 95.38 |  |  | A[6] | BELOW 95% |  | Reumafaktori, määritys | Fasting plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 7071 | fs-reumafaktori |  |  | 228 | 215 | 83% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 7072 | ln-imusolmukkeenimmunofenotyypitys |  |  | 143 | 132 | 100% | name | 100 |  |  | N[24] |  |  |  | Lymph node |  | Immunophenotyping [Interpretation] in Lymph node by Flow cytometry (FC) |
| 7073 | p-glukoosipikahoitoyksiköt | mmol/l | mmol/l | 300 | 198 | 39% | name+unit+values | 0 | [5, 5.5, 6, 6.4, 7.1, 8.5, 9.4, 11, 15] |  | A[9] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 7074 | p-glukoosipikahoitoyksiköt |  |  | 465 | 327 | 61% | name+values | 0 | [5.1, 5.5, 5.9, 6.4, 6.7, 7.2, 8.2, 9.3, 11.1] |  | A[8] |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 7075 | p-hcvnhty |  |  | 201 | 173 | 94% | name+values | 25.87 | [1, 1, 2, 3, 3, 3, 3, 3, 3] |  | A[23] | NEG 10% |  | Hepatiitti C virus, genotyypin määritys; -Hepatiitti C -virus, genotyypitys | Plasma |  | Hepatitis C virus genotype [Identifier] in Serum or Plasma by NAA with probe detection |
| 7076 | p-inr-hy,hoitoyksikkö | 1 | 1 | 573 | 56 | 65% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 7077 | p-inr-hy,hoitoyksikkö |  |  | 312 | 55 | 35% | name | 0.32 |  |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 7078 | p-kaliumpikahoitoyksiköt | mmol/l | mmol/l | 111 | 98 | 27% | name+unit+values | 0 | [3.3, 3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.7] |  | L[7];H[8] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 7079 | p-kaliumpikahoitoyksiköt |  |  | 306 | 212 | 73% | name+values | 0.65 | [3.2, 3.5, 3.6, 3.8, 3.9, 4, 4.2, 4.3, 4.7] |  | A[55] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 7080 | p-kalsium,ionisoitunutpika,hoitoyksiköt |  |  | 278 | 188 | 83% | name+values | 0 | [1.11, 1.14, 1.16, 1.18, 1.2, 1.22, 1.24, 1.26, 1.31] |  | A[91] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 7081 | p-kloridipika,hoitoyksiköt | mmol/l | mmol/l | 326 | 215 | 100% | name+unit+values | 0 | [96, 100, 101, 102, 104, 105, 106, 107, 109] |  | L[27];H[14] |  |  |  | Plasma |  | Chloride [Moles/volume] in Serum or Plasma |
| 7082 | p-kreatiniinipikahoitoyksiköt | umol/l | umol/l | 418 | 281 | 100% | name+unit+values | 0 | [51, 58, 66, 73, 79, 90, 102, 119, 156] |  | L[52];H[154] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 7083 | p-laktaattipikahoitoyksiköt |  |  | 288 | 201 | 80% | name+values | 1.04 | [0.72, 0.85, 0.97, 1.12, 1.28, 1.46, 1.69, 1.92, 2.51] |  | A[48] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 7084 | p-natriumpika,hoitoyksiköt | mmol/l | mmol/l | 425 | 281 | 100% | name+unit+values | 0 | [132, 135, 137, 138, 139, 140, 141, 143, 145] |  | L[126];H[45] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 7085 | p-reumafaktori,plasmasta | iu/ml | iu/ml | 279 | 262 | 41% | name+unit+values | 0 | [5, 5, 6, 6, 7, 9, 10, 19, 49] |  | A[66] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7086 | p-reumafaktori,plasmasta |  |  | 403 | 384 | 59% | name | 100 |  |  |  |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7087 | p-reumafaktori,rf | iu/ml | iu/ml | 441 | 367 | 42% | name+unit+values | 0 | [10.3, 10.9, 11.6, 12.6, 14.5, 17.3, 24.7, 38.7, 85.8] | AF[0,14] AM[0,14] | H[231] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7088 | p-reumafaktori,rf |  |  | 615 | 555 | 58% | name | 100 |  | AF[0,14] AM[0,14] |  |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7089 | p-troponiinitpika,hoitoyksiköt |  |  | 343 | 293 | 91% | name | 100 |  |  |  | BELOW 90% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 7090 | pf-rf | iu/ml | iu/ml | 127 | 117 | 37% | name+unit+values | 19.69 | [0, 0, 3, 5, 7, 9, 16, 27, 57] |  | A[18] |  |  | Reumafaktori, määritys | Pleural fluid |  | Rheumatoid factor [Units/volume] in Pleural fluid |
| 7091 | pf-rf |  |  | 218 | 210 | 63% | name | 100 |  |  |  | BELOW 37% |  | Reumafaktori, määritys | Pleural fluid |  | Rheumatoid factor [Units/volume] in Pleural fluid |
| 7092 | ps-streptokokkia,antigeeni,hoitoyksiköt |  |  | 407 | 342 | 100% | name | 100 |  |  | A[83] | NEG 79% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 7093 | pu-aerobinenjaanaerobinenbakteerityypitysjaan |  |  | 230 | 151 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria identified in Pus by Aerobe and anaerobe culture |
| 7094 | reumafaktori | iu/ml | iu/ml | 126 | 113 | 22% | name+unit+values | 0 | [11, 13, 14, 17, 21, 27, 37, 57, 104] |  | A[87] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7095 | reumafaktori |  |  | 451 | 433 | 78% | name | 100 |  | AF[0,] AM[0,] | N[34] | BELOW 97% |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7096 | reumafaktori,määritys,seerumista | kiu/l | kiu/l | 148 | 140 | 52% | name+unit+values | 0 | [4, 5, 5, 6, 7, 9, 13, 20, 42] |  | A[33];H[10] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum |
| 7097 | reumafaktori,määritys,seerumista |  |  | 134 | 127 | 48% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum |
| 7098 | reumafaktori,plasmasta |  |  | 171 | 162 | 87% | name | 100 |  |  | N[171] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 7099 | s-reumafaktori,määritys | kiu/l | kiu/l | 249 | 236 | 39% | name+unit+values | 0 | [4, 5, 5, 6, 7, 8, 9, 16, 41] |  | N[10];A[56] |  |  |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 7100 | s-reumafaktori,määritys |  |  | 352 | 343 | 56% | name | 100 |  | AF[0,14] AM[0,14] | N[104] | BELOW 82% |  |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 7101 | s-rf | iu/ml | iu/ml | 12892 | 11581 | 28% | name+unit+values | 0 | [7, 8.8, 9.6, 10.3, 11, 12, 14, 21, 52.8] | AF[0,14] AM[0,14] MF[0,14] MM[,14] | N[2060];A[1259];H[2112] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 7102 | s-rf | kiu/l | kiu/l | 6015 | 5299 | 13% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 34] | AF[,14] AM[,14] MF[,14] | N[724];A[1076];H[243] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 7103 | s-rf | u/ml | u/ml | 275 | 261 | 1% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 15.8, 36] | AF[0,14] | N[26];A[47] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 7104 | s-rf |  |  | 26737 | 23619 | 58% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[8175];A[61] | ABOVE <1%, BELOW 95% | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |

