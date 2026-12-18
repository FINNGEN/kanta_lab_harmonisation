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
Here is group 35.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40760849 | Centromere Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 76,040 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3015171 | Extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,570 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3004176 | fentaNYL [Presence] in Urine | LOINC | TRUE |  | 1.000 | 357,830 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 280,910 |
| 40759843 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.975 | 0 |
| 3033818 | Extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 3,440 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.969 | 0 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.966 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.963 | 117,310 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.962 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.962 | 1,116,270 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.959 | 47,090 |
| 3008914 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 138,580 |
| 3019633 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.952 | 1,523,910 |
| 3000925 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.952 | 4,490 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 96,340 |
| 3015154 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 166,710 |
| 3019371 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.949 | 2,570 |
| 3005307 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 1,454,760 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.947 | 3,200 |
| 3003379 | Centromere Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.946 | 30,750 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 20,000 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.943 | 2,920 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 121,560 |
| 40763806 | fentaNYL [Presence] in Specimen | LOINC | TRUE |  | 0.938 | 27,440 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.937 | 3,270 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 1,651,460 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.933 | 9,600 |
| 3005228 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.933 | 16,270 |
| 3002398 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 16,210 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 7,356,980 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 20,970 |
| 3022594 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 20,770 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 1,077,500 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.928 | 1,058,290 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.925 | 0 |
| 40762735 | fentaNYL [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.922 | 405,930 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.921 | 242,680 |
| 40766119 | Extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 559,850 |
| 3008477 | fentaNYL [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.916 | 11,300 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.916 | 8,580 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3051553 | Smith extractable nuclear B Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 3042448 | fentaNYL [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 716,980 |
| 3051565 | Smith extractable nuclear D Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3003055 | Smith extractable nuclear Ab [Presence] in Serum by Counterimmunoelectrophoresis (CIE) | LOINC | TRUE |  | 0.909 | 0 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3030077 | Nuclear Ab [Titer] in Serum by Hep2 substrate | LOINC | TRUE | 1 | 0.907 | 211,240 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.907 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 36303881 | Smith extractable nuclear D Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.905 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.904 | 2,440 |
| 3031774 | Centromere IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 1,860 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.903 | 0 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 28,420 |
| 40766121 | Extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.902 | 0 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.901 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 21,080 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3003927 | Nuclear Ab [Titer] in Synovial fluid | LOINC | TRUE | 1 | 0.898 | 0 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 98,550 |
| 645697 | fentaNYL [Measurement] in Urine | LOINC | FALSE |  | 0.896 | 0 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 72,970 |
| 3045792 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 192,760 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 40759269 | Smith extractable nuclear Ab and Ribonucleoprotein extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.885 | 0 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.885 | 114,160 |
| 645609 | Neutrophil cytoplasmic Ab [Measurement] in Serum | LOINC | FALSE |  | 0.884 | 0 |
| 3018904 | Nuclear Ab [Titer] in Pleural fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 186,780 |
| 1176189 | Extractable nuclear antigen Ab.IgG panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3009475 | Histone H2a+H2b Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 1,180 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.882 | 3,300 |
| 3043270 | Ribosomal P IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 1,990 |
| 3012718 | DNA double strand Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 106,310 |
| 3007785 | fentaNYL [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.881 | 1,089,430 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.880 | 0 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 33,100 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.880 | 20,170 |
| 3000502 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.878 | 0 |
| 40766252 | Centromere Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.878 | 0 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.878 | 15,340 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 123,400 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 3015818 | Centromere Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.874 | 40,400 |
| 3005878 | Neutrophil cytoplasmic IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 42529048 | Centromere protein B IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.872 | 2,660 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 1,540 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 59,620 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 100,380 |
| 40761480 | fentaNYL+Norfentanyl [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.866 | 82,920 |
| 3033229 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 14,980 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.865 | 76,260 |
| 43533958 | fentaNYL [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.864 | 22,720 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 40768812 | fentaNYL+Norfentanyl [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.859 | 44,810 |
| 3040829 | Ribosomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.858 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3002118 | Nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.856 | 20,650 |
| 36303483 | Ribosomal Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.855 | 0 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.854 | 14,630 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.852 | 2,420 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 40765995 | Histone Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.850 | 0 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 190,160 |
| 3007916 | DNA double strand Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.850 | 99,720 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 40769147 | DNA single strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.846 | 0 |
| 3000336 | Ribosomal Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.845 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3000458 | DNA double strand Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.840 | 71,410 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 471,230 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.838 | 1,220 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3041381 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.837 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.837 | 0 |
| 40766058 | Ribosomal P Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 40766110 | DNA double strand IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 6,650 |
| 21493993 | DNA double strand Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.835 | 0 |
| 3019942 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.830 | 996,760 |
| 40766285 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.830 | 8,410 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3013159 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.829 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 42528596 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.826 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.822 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.818 | 0 |
| 648514 | Signal Recognition Particle (SRP) Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.817 | 0 |
| 3041080 | DNA double strand Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.815 | 0 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.815 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3008025 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.814 | 103,210 |
| 42529067 | Signal Recognition Particle (SRP) IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 1616762 | Signal Recognition Particle (SRP) IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.809 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 1092447 | Signal Recognition Particle (SRP) Ab [Units/volume] in Serum Qualitative | LOINC | TRUE |  | 0.806 | 0 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 23,910 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.803 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.799 | 27,120 |
| 3012466 | DNA double strand Ab [Presence] in Serum by Farr method | LOINC | TRUE |  | 0.797 | 2,910 |
| 40761566 | DNA double strand IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.797 | 8,510 |
| 3040824 | Signal Recognition Particle (SRP) Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.790 | 0 |
| 44805829 | Signal recognition particle IgG antibody measurement | SNOMED | TRUE |  | 0.786 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.781 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.762 | 655,680 |
| 3000288 | Sodium/Potassium [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 646557 | Potassium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.741 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.740 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.739 | 136,230 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1596 | -srp |  |  | 819 | 714 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 98% |  |  |  |  | Signal recognition particle Ab [Presence] in Serum |
| 1597 | p-k+na |  |  | 69170 | 16951 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 1598 | p-k,na |  |  | 2517 | 601 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 1599 | p-k-na | mmol/l | mmol/l | 594 | 240 | 76% | name+unit | 100 |  |  |  |  |  |  | Plasma | Native preparation | Sodium and Potassium panel - Serum or Plasma |
| 1600 | p-na. | mmol/l | mmol/l | 1467 | 727 | 100% | name+unit+values | 0 | [135, 137, 138, 140, 141, 141, 142, 143, 144] | AF[137,145] | A[295] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 1601 | p-na: | mmol/l | mmol/l | 621 | 280 | 100% | name+unit+values | 0 | [132, 134, 135, 136, 138, 139, 140, 141, 142] |  | A[266] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 1602 | p-nak |  |  | 261989 | 31393 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 1603 | s-anaab | titre | titre | 703 | 642 | 13% | name+unit+values | 0 | [80, 80, 80, 320, 320, 320, 320, 640, 1280] | AF[,320] AM[,320] | N[7];A[65];H[79] |  |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 1604 | s-anaab |  |  | 4512 | 4035 | 87% | name+values | 88.72 | [80, 80, 80, 80, 320, 320, 320, 1280, 1280] | AF[,320] AM[,320] MF[,320] | N[92];A[60];H[99] | ABOVE 1%, BELOW 84% |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 1605 | s-anaab-a |  |  | 1886 | 1743 | 100% | name | 100 |  |  | N[869] |  |  |  | Serum |  | Nuclear Ab in Serum |
| 1606 | s-anaabbl |  |  | 2609 | 2218 | 100% | name | 100 |  |  | N[967] | POS 2%, NEG 10% |  |  | Serum |  | Nuclear Ab [Presence] in Serum by Immunoblot |
| 1607 | s-ancaab |  |  | 935 | 620 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Neutrophil cytoplasmic Ab in Serum |
| 1608 | s-dnaab | iu/ml | iu/ml | 1338 | 347 | 17% | name+unit+values | 0 | [11, 14, 18, 23, 29, 38, 50, 66, 93] | AF[,10] AM[,10] | N[21];A[674];H[589] |  |  |  | Serum |  | DNA.double stranded Ab [Units/volume] in Serum |
| 1609 | s-dnaab |  |  | 6421 | 4632 | 83% | name | 100 |  | AF[,10] AM[,10] MF[,10] MM[,10] | N[3216];H[11] | ABOVE <1%, BELOW 99% |  |  | Serum |  | DNA.double stranded Ab [Units/volume] in Serum |
| 1610 | s-dnan-ab |  |  | 612 | 489 | 78% | name | 100 |  |  | A[9] | BELOW 49% |  |  | Serum | Antibodies | DNA.double stranded Ab in Serum |
| 1611 | s-dnanab. | kiu/l | kiu/l | 3598 | 2057 | 89% | name+unit+values | 0 | [0.6, 0.8, 1, 1.3, 1.8, 2.6, 4.5, 11, 32] | AF[0,10] AM[0,10] | A[754] |  |  |  | Serum |  | DNA.double stranded Ab [Units/volume] in Serum |
| 1612 | s-ena |  |  | 1476 | 1345 | 100% | name+values | 62.4 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.5, 1.2] |  | N[56];A[49];H[66] | POS 8%, NEG 53%, BELOW <1% |  |  | Serum |  | Extractable nuclear Ab [Units/volume] in Serum |
| 1613 | s-enaabj |  |  | 1078 | 652 | 100% | name | 100 |  |  | N[12] |  |  |  | Serum |  | Extractable nuclear Ab panel - Serum |
| 1614 | s-enaabla |  |  | 3357 | 3031 | 100% | name | 99.79 |  |  | N[1634] | POS 14%, NEG 80% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 1615 | s-enaabse |  |  | 627 | 566 | 100% | name | 100 |  |  | N[27] | POS 13%, NEG 82% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 1616 | s-enal |  |  | 841 | 730 | 100% | name | 100 |  |  | N[117];A[121] | POS 16%, NEG 80% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 1617 | s-hisabbl |  |  | 4581 | 3899 | 100% | name | 100 |  |  | N[1999] | POS 5%, NEG 94% |  |  | Serum |  | Histone Ab [Presence] in Serum by Immunoblot |
| 1618 | s-jo1abbl |  |  | 4637 | 3953 | 100% | name | 100 |  |  | N[2001] | POS <1%, NEG 99% |  |  | Serum |  | Jo-1 Ab [Presence] in Serum by Immunoblot |
| 1619 | s-rnpabbl |  |  | 4640 | 3956 | 100% | name | 100 |  |  | N[2001];A[6] | POS 2%, NEG 97% |  |  | Serum |  | RNP Ab [Presence] in Serum by Immunoblot |
| 1620 | s-rrnpabb |  |  | 4600 | 3917 | 100% | name | 100 |  |  | N[1999] | POS <1%, NEG 100% |  |  | Serum |  | Ribosomal P protein Ab [Presence] in Serum by Immunoblot |
| 1621 | s-sentabb |  |  | 4619 | 3935 | 100% | name | 100 |  |  | N[2000] | POS 4%, NEG 96% |  |  | Serum |  | Centromere Ab [Presence] in Serum by Immunoblot |
| 1622 | s-smabbl |  |  | 4587 | 3905 | 100% | name | 100 |  |  | N[2001];A[7] | POS 2%, NEG 97% |  |  | Serum |  | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1623 | s-srpab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS <1%, NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | Signal recognition particle Ab [Presence] in Serum |
| 1624 | s-ssaabbl |  |  | 4637 | 3953 | 100% | name | 100 |  |  | N[2001];A[14] | POS 9%, NEG 91% |  |  | Serum |  | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1625 | s-ssbabbl |  |  | 4644 | 3959 | 100% | name | 99.85 |  |  | N[2001];A[12] | POS 3%, NEG 96% |  |  | Serum |  | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1626 | snabb-crp |  |  | 2149 | 653 | 100% | name+values | 40.07 | [3.7, 7, 10, 15, 22, 30, 41, 57, 84] | AF[0,8] AM[0,8] | N[1159];A[990] | ABOVE <1%, BELOW 34% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1627 | snabb-inr |  |  | 6286 | 104 | 100% | name+values | 0.37 | [1.8, 2, 2.1, 2.2, 2.4, 2.5, 2.7, 2.9, 3.2] |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 1628 | srp |  |  | 1434 | 1287 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 91% |  |  |  |  | Signal recognition particle Ab [Presence] in Serum |
| 1629 | u-fenta-o |  |  | 4023 | 1802 | 100% | name | 100 |  |  | N[1545];A[15] | POS 3%, NEG 96% |  |  | Urine | Qualitative test (also semi-quantitative) | Fentanyl [Presence] in Urine |

