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
Here is group 1079.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 76,040 |
| 3015171 | Extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,570 |
| 3023150 | Myeloperoxidase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 97,590 |
| 3027238 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 2,028,510 |
| 3049804 | Myeloperoxidase IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.979 | 23,810 |
| 3033818 | Extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 3,440 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.959 | 47,090 |
| 40759598 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 99,600 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 17,990 |
| 3049398 | Myeloperoxidase Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 249,390 |
| 3049792 | Myeloperoxidase [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 0.946 | 5,640 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 3020148 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 187,330 |
| 1616672 | Myeloperoxidase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 3015352 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 97,480 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.925 | 0 |
| 648215 | Thyroperoxidase Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.921 | 0 |
| 40766119 | Extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3043429 | Thyroperoxidase Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.920 | 73,150 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 559,850 |
| 3025760 | Thyroperoxidase IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 42529566 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 2,990 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 117,310 |
| 649563 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 40759660 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 62,960 |
| 40766264 | Myeloperoxidase Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 0 |
| 646428 | Myeloperoxidase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.904 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.904 | 2,440 |
| 40766121 | Extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.902 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 1,116,270 |
| 3045792 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 192,760 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.891 | 0 |
| 40761552 | Glutamate decarboxylase 65 Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.889 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.889 | 2,990 |
| 40766093 | Thyroperoxidase Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 95,280 |
| 3026156 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.887 | 8,160 |
| 40765970 | Extractable nuclear Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.886 | 0 |
| 648849 | Myeloperoxidase IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.882 | 0 |
| 3000502 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.878 | 0 |
| 645430 | Glutamate decarboxylase 65 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 1,417,220 |
| 3002035 | Myeloperoxidase Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.872 | 14,060 |
| 36660332 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.870 | 0 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.867 | 10,370 |
| 1988928 | Myeloperoxidase [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.850 | 0 |
| 3037941 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.848 | 0 |
| 42528825 | Glutamate decarboxylase Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.846 | 0 |
| 36660219 | Glutamate decarboxylase 65 IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.844 | 3,010 |
| 3017071 | Smith extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.842 | 7,790 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.836 | 0 |
| 649184 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | FALSE |  | 0.836 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3596 | glutamaattidekarboksylaasi(gad),vasta-aineet,seerumista |  |  | 118 | 96 | 84% | name | 100 |  |  |  | BELOW 78% |  |  |  |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 3597 | glutamaattidekarboksylaasi,vasta-aineet |  |  | 118 | 115 | 91% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Glutamate decarboxylase Ab [Units/volume] in Serum or Plasma |
| 3598 | myeloperoksidaasi,vasta-aine |  |  | 152 | 108 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Myeloperoxidase Ab [Units/volume] in Serum or Plasma |
| 3599 | p-tyreoideaperoksidaasi,vasta-aineet |  |  | 117 | 107 | 58% | name | 100 |  |  | N[12] |  |  |  | Plasma |  | Thyroperoxidase Ab [Units/volume] in Serum or Plasma |
| 3600 | s-enaab | ratio | ratio | 288 | 224 | 1% | name+unit+values | 0 | [0.22, 0.7, 0.9, 1.3, 1.9, 2.9, 4.1, 6.4, 14] | AF[,0.7] AM[,0.7] | N[58];A[119];H[100] |  | S -Tuma, liukoiset antigeenit, vasta-aineet |  | Serum |  | Extractable nuclear Ab [Ratio] in Serum |
| 3601 | s-enaab | u/ml | u/ml | 3667 | 3151 | 15% | name+unit+values | 0 | [0.1, 0.1, 0.17, 0.2, 0.2, 0.2, 0.3, 0.4, 0.9] | AF[,0.7] AM[,0.7] | N[39];A[247];H[167] |  | S -Tuma, liukoiset antigeenit, vasta-aineet |  | Serum |  | Extractable nuclear Ab [Units/volume] in Serum |
| 3602 | s-enaab |  |  | 20345 | 16357 | 84% | name | 100 |  | AF[,0.7] AM[,0.7] | N[1879];A[410];H[11] | POS 10%, NEG 56%, ABOVE <1%, BELOW 6% | S -Tuma, liukoiset antigeenit, vasta-aineet |  | Serum |  | Extractable nuclear Ab [Units/volume] in Serum |
| 3603 | s-gadab | iu/ml | iu/ml | 1838 | 1679 | 20% | name+unit+values | 0.44 | [1, 1, 1, 1, 1, 3, 22.8, 71.4, 233] | AF[0,10] AM[,10] MF[,10] MM[,10] | N[79];A[408];H[218] |  | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 3604 | s-gadab | ru | ru | 495 | 448 | 5% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.25, 14.32] | AF[,5.35] AM[0,5.35] | N[41];A[55] |  | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 3605 | s-gadab |  |  | 7001 | 6361 | 75% | name+values | 86.83 | [0.1, 0.1, 0.23, 1, 1, 1, 1, 5, 55] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[2625];A[326];H[99] | NEG <1%, ABOVE 5%, BELOW 78% | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 3606 | s-glutamaattidekarboksylaasi(gad),vasta-aineet |  |  | 286 | 271 | 80% | name | 100 |  |  | N[9];A[7] | ABOVE 2%, BELOW 58% |  |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 3607 | s-mpoab | iu/ml | iu/ml | 301 | 73 | 3% | name+unit+values | 0 | [1, 3.9, 5.5, 8, 12, 17, 22, 35, 66] | AF[,3.5] AM[,3.5] | A[225];H[25] |  | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  | Myeloperoxidase Ab [Units/volume] in Serum |
| 3608 | s-mpoab | u/ml | u/ml | 585 | 113 | 5% | name+unit+values | 11.28 | [5, 6.8, 8.9, 11, 15, 21, 29, 40, 60] | AF[0,3.5] AM[0,3.5] | A[495];H[20] |  | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  | Myeloperoxidase Ab [Units/volume] in Serum |
| 3609 | s-mpoab |  |  | 10154 | 7435 | 91% | name+values | 98.76 | [3.1, 3.9, 4.5, 5.4, 6.8, 8, 9.9, 14, 28] | AF[0,3.5] AM[0,3.5] MF[,3.5] MM[,3.5] | N[949];A[132] | ABOVE <1%, BELOW 92% | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  | Myeloperoxidase Ab [Units/volume] in Serum |
| 3610 | s-myeloperoksidaasi,iggvasta-aineet |  |  | 310 | 282 | 94% | name | 100 |  |  |  | BELOW 3% |  |  | Serum |  | Myeloperoxidase Ab.IgG [Units/volume] in Serum |
| 3611 | s-negadab |  |  | 119 | 115 | 81% | name | 100 |  |  | N[40];H[9] | BELOW 61% | S -Neuronaaliset glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 3612 | s-tuma,liukoisetantig,vasta-aineet |  |  | 466 | 302 | 100% | name | 100 |  |  |  | POS 13%, NEG 65% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 3613 | s-tuma,liukoisetantigeenit,seulonta,vasta-aineet |  |  | 209 | 200 | 100% | name | 100 |  |  | N[7] | NEG 90% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 3614 | s-tuma,liukoisetantigeenit,vasta-aineet,laaja |  |  | 263 | 247 | 100% | name | 100 |  |  | N[10] | POS 11%, NEG 83% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 3615 | s-tyreoideaperoksidaasi,vasta-aineet | iu/ml | iu/ml | 272 | 253 | 37% | name+unit+values | 0.74 | [9, 10, 13, 18, 36, 66, 135, 227, 528] | AF[0,34] AM[,34] | N[140];A[94] |  |  |  | Serum |  | Thyroperoxidase Ab [Units/volume] in Serum |
| 3616 | s-tyreoideaperoksidaasi,vasta-aineet |  |  | 368 | 353 | 50% | name | 100 |  | AF[0,25] AM[0,25] | N[96];A[20] | ABOVE 6%, BELOW 55% |  |  | Serum |  | Thyroperoxidase Ab [Units/volume] in Serum |
| 3617 | tuma,liukoisetantigeenit,vasta-aineet |  |  | 252 | 206 | 100% | name | 100 |  |  | N[44] | POS 18%, NEG 76% |  |  |  |  | Extractable nuclear Ab [Presence] in Serum or Plasma |
| 3618 | tyreoideaperoksidaasi,vasta-aineet | u/ml | u/ml | 113 | 105 | 33% | name+unit+values | 0 | [16, 19, 26, 37, 53, 89, 130, 217, 346] | AF[0,] | N[10];A[67] |  |  |  |  |  | Thyroperoxidase Ab [Units/volume] in Serum or Plasma |
| 3619 | tyreoideaperoksidaasi,vasta-aineet |  |  | 215 | 205 | 62% | name | 100 |  | AF[0,] | N[39];A[10] | BELOW 93% |  |  |  |  | Thyroperoxidase Ab [Units/volume] in Serum or Plasma |
| 3620 | tyreoideaperoksidaasi,vasta-aineet,plasma |  |  | 101 | 99 | 60% | name | 100 |  |  |  |  |  |  |  |  | Thyroperoxidase Ab [Units/volume] in Serum or Plasma |
| 3621 | tyroideaperoksidaasi,vasta-aineet | u/ml | u/ml | 448 | 393 | 50% | name+unit+values | 0 | [8, 11, 13, 16, 21, 37, 81, 164, 268] | AF[0,] | N[259];A[189] |  |  |  |  |  | Thyroperoxidase Ab [Units/volume] in Serum or Plasma |
| 3622 | tyroideaperoksidaasi,vasta-aineet |  |  | 438 | 395 | 49% | name | 100 |  | AF[0,] | N[420];A[18] | ABOVE 4%, BELOW 92% |  |  |  |  | Thyroperoxidase Ab [Units/volume] in Serum or Plasma |

