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
Here is group 103.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020891 | Body temperature | LOINC | TRUE |  | 1.000 | 1,936,061,220 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,062,850 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,062,860 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 487,440 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,866,830 |
| 43533584 | Insulin-like growth factor-I [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 156,640 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3012110 | Lysozyme [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 16,840 |
| 3017937 | Magnesium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 19,690 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 4,765,280 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 184,260 |
| 3011423 | Mycobacterium sp identified in Isolate | LOINC | TRUE |  | 1.000 | 9,020 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,356,980 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 1.000 | 3,062,840 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 90,660 |
| 3033203 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.968 | 2,067,450 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3013702 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.964 | 3,226,740 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 3042462 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.954 | 0 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3025734 | Magnesium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.951 | 1,830 |
| 3019240 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.951 | 63,360 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.942 | 404,140 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.939 | 242,680 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3010973 | Magnesium [Moles/time] in 4 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.936 | 0 |
| 3013561 | Magnesium [Moles/time] in 2 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.935 | 0 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3022529 | Lysozyme [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.932 | 0 |
| 3004529 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.931 | 194,680 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 1,077,500 |
| 40765808 | Cat dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 3032759 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.926 | 19,920 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 40759331 | Cat dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.925 | 0 |
| 3018601 | Magnesium [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.924 | 88,550 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.923 | 13,990 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.923 | 0 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3029306 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.923 | 85,140 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 1,001,130 |
| 3035514 | Cat dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 36304322 | Mycobacterium sp identified in Isolate by Sequencing | LOINC | TRUE |  | 0.919 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 3019464 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.917 | 87,190 |
| 3001420 | Magnesium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 79,472,720 |
| 3004740 | Lysozyme [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.917 | 0 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.911 | 0 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.911 | 0 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 249,540 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.908 | 0 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.908 | 2,047,740 |
| 3966585 | Oxygen/Gas total [Partial pressure] adjusted to patient's actual temperature in Arterial blood and Inhaled gas | LOINC | TRUE | mm[Hg] | 0.907 | 0 |
| 3003888 | Timothy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 340,140 |
| 21492476 | Cat dander native (nFel d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,600 |
| 46235426 | IgG [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 66,300 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 8,190 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.899 | 280,910 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.899 | 0 |
| 3053227 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.898 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 44816594 | Magnesium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 3052598 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.897 | 0 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 649285 | Lysozyme [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.896 | 404,160 |
| 21490769 | Venous blood temperature | LOINC | TRUE |  | 0.895 | 0 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 3017683 | Nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.894 | 2,700 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.893 | 0 |
| 3029246 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 0 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 686,690 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3007755 | Magnesium [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.891 | 0 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.890 | 0 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.890 | 0 |
| 3019999 | Cat serum albumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 1,620 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.889 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.888 | 0 |
| 40770335 | Mycobacterium sp identified in Isolate by HPLC | LOINC | TRUE |  | 0.888 | 0 |
| 3006828 | Magnesium [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.887 | 11,350 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.887 | 76,260 |
| 44816755 | IgG.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.886 | 2,280 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 37170334 | Timothy grass pollen specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.882 | 312,000 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 42,560 |
| 1617447 | pH of Central venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.879 | 22,460 |
| 3028026 | IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.878 | 2,325,670 |
| 40760482 | Magnesium [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.878 | 0 |
| 37170500 | Cat dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 76,040 |
| 37169906 | Magnesium molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.874 | 84,960 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.874 | 0 |
| 44816754 | IgG.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 2,450 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.871 | 1,258,310 |
| 3011492 | Wormwood IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 26,820 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.868 | 0 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3023949 | Allscale IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 7,730 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.865 | 2,450 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 935,450 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 40768058 | Magnesium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.862 | 0 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.860 | 754,360 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 645764 | Timothy IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.858 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.857 | 0 |
| 3013960 | Nuclear Ab [Presence] in Synovial fluid | LOINC | TRUE |  | 0.857 | 0 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 4,188,400 |
| 3015390 | IgG [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.855 | 10,800 |
| 3047387 | IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.854 | 485,610 |
| 646694 | Magnesium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.853 | 0 |
| 3025665 | Magnesium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.852 | 7,170 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.851 | 0 |
| 3032186 | pH of Venous cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.850 | 0 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 2,350 |
| 4213300 | Timothy grass specific IgE antibody measurement | SNOMED | TRUE |  | 0.847 | 0 |
| 3012683 | Lysozyme [Mass/volume] in Body fluid | LOINC | TRUE | kg/L | 0.847 | 1,040 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.847 | 0 |
| 3045431 | Immune complex.IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.845 | 0 |
| 3042811 | Magnesium Ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 2,808,100 |
| 3001389 | Timothy recombinant (rPhl p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3049451 | pH of Cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.842 | 0 |
| 3014551 | Thyme IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3007438 | Timothy recombinant (rPhl p) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3044591 | Timothy recombinant (rPhl p) 12 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.841 | 0 |
| 3013708 | Smelt IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.839 | 0 |
| 3013902 | Perch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 2,340 |
| 3019708 | Timothy recombinant (rPhl p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3044598 | Timothy recombinant (rPhl p) 1 + 5b IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3008343 | Lysozyme [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.836 | 0 |
| 40759058 | Magnesium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.836 | 0 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.834 | 21,710 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 4,600 |
| 40758226 | Nocardia sp identified in Isolate | LOINC | TRUE |  | 0.832 | 0 |
| 3015711 | Magnesium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.828 | 18,910 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.823 | 397,450 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 17,620 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.818 | 0 |
| 1175764 | Mycobacterium sp identified in Specimen by Sequencing | LOINC | TRUE |  | 0.817 | 0 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 0.814 | 0 |
| 4293725 | Lymphocyte subsets | SNOMED | TRUE |  | 0.814 | 0 |
| 3044506 | Streptococcus sp identified in Isolate | LOINC | TRUE |  | 0.813 | 0 |
| 3005702 | Mycobacterium sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.809 | 492,150 |
| 40758047 | Lysozyme [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.806 | 0 |
| 4044967 | Mycobacterium identification | SNOMED | TRUE |  | 0.799 | 4,810 |
| 3044293 | Lysozyme [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 0 |
| 1617210 | Lysozyme IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.797 | 0 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.797 | 42,820 |
| 44816886 | Osteocalcin [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.796 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.795 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.795 | 14,730 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.792 | 0 |
| 3016649 | Mycobacterium sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.791 | 12,170 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.787 | 3,940 |
| 40759160 | Lysozyme [Units/volume] in Urine | LOINC | TRUE | [arb'U]/L | 0.785 | 0 |
| 37473904 | Insulin-like growth factor 1 mass concentration in serum | SNOMED | FALSE |  | 0.781 | 0 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.779 | 0 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.779 | 0 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.772 | 0 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.772 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.771 | 0 |
| 44806758 | Red cell phenotyping | SNOMED | TRUE |  | 0.771 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.768 | 0 |
| 1175604 | T-cell regulatory (Treg) subsets panel - Blood | LOINC | TRUE |  | 0.761 | 0 |
| 36031400 | T-cell naive and memory and activated subsets panel - Blood | LOINC | TRUE |  | 0.759 | 0 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.756 | 0 |
| 21490688 | Body surface temperature | LOINC | TRUE |  | 0.747 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.743 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.742 | 519,720 |
| 4174894 | Core body temperature | SNOMED | TRUE |  | 0.738 | 1,367,330 |
| 3004750 | Body temperature 10 hour | LOINC | TRUE |  | 0.735 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.733 | 0 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.731 | 0 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.729 | 1,250 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.728 | 2,069,150 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.727 | 0 |
| 40761509 | Erythrocyte morphology panel - Blood | LOINC | TRUE |  | 0.721 | 87,200 |
| 1175525 | PNH GPI-Linked WBC and RBC Ag Panel - Blood | LOINC | TRUE |  | 0.720 | 0 |
| 44809207 | Target body temperature | SNOMED | TRUE |  | 0.720 | 0 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.718 | 0 |
| 44806458 | Leukaemia/lymphoma cell marker test | SNOMED | TRUE |  | 0.713 | 0 |
| 37398156 | Rhesus blood group phenotyping | SNOMED | TRUE |  | 0.703 | 0 |
| 4016084 | Red cell antigen phenotyping, blood product unit | SNOMED | TRUE |  | 0.701 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.700 | 3,040 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.699 | 0 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.699 | 1,080,290 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.698 | 66,260 |
| 40762372 | US Heart Transthoracic | LOINC | TRUE |  | 0.697 | 11,020 |
| 36203319 | US Heart Transesophageal | LOINC | TRUE |  | 0.694 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.693 | 3,100,570 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.691 | 28,990,570 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.689 | 0 |
| 36769336 | Heart | Cancer Modifier | TRUE |  | 0.689 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.686 | 1,537,530 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.679 | 52,179,580 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.667 | 30,240,600 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.666 | 3,880,820 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.641 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.637 | 415,320 |
| 4090318 | kt/V - iteration | SNOMED | TRUE |  | 0.617 | 0 |
| 36768345 | Heart / mediastinum | Cancer Modifier | TRUE |  | 0.602 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.600 | 0 |
| 4166597 | Renal index | SNOMED | TRUE |  | 0.591 | 0 |
| 36304044 | Isotopic Tubular extraction rate/1.73 sq M [Volume Rate/Area] in Serum or Blood | LOINC | TRUE | mL/min | 0.591 | 0 |
| 40757510 | Cystatin C/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.584 | 0 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.584 | 20,650 |
| 1988187 | Weight of Heart | LOINC | TRUE | g | 0.583 | 0 |
| 4051958 | Heart sound | SNOMED | TRUE |  | 0.577 | 0 |
| 40762168 | Heart Cross-sectional, transverse [Area] by US | LOINC | TRUE |  | 0.556 | 0 |
| 40762216 | Heart valve Jet cross-section [Area] by US | LOINC | TRUE |  | 0.549 | 0 |
| 3006978 | Fetal Heart Activity US | LOINC | TRUE |  | 0.539 | 0 |
| 40762169 | Heart cross-sectional, transverse/Thorax, transverse by US | LOINC | TRUE |  | 0.535 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4633 | -genläh |  |  | 812 | 750 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4634 | -genpyy |  |  | 835 | 761 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4635 | -mycoty |  |  | 540 | 342 | 100% | name | 100 |  |  | N[52] |  | -Mycobacterium, tyypitys |  |  |  | Mycobacterium sp identified in Isolate |
| 4636 | ab-happamuusaste,lämpötilakorjattu |  |  | 664 | 404 | 100% | name+values | 0.9 | [7.32, 7.37, 7.39, 7.41, 7.42, 7.44, 7.45, 7.47, 7.49] |  | A[21];L[87];H[187] |  |  |  | Arterial blood |  | pH of Arterial blood adjusted to patient's actual temperature |
| 4637 | ab-happiosapaine,lämpötilakorjattu | kpa | kpa | 655 | 404 | 99% | name+unit+values | 0 | [7.4, 8.2, 8.8, 9.3, 9.9, 10.6, 11.3, 12.3, 14.4] |  | L[454];H[89] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 4638 | ab-hiilidioksidiosapaine,lämpötilakorjattu | kpa | kpa | 658 | 404 | 99% | name+unit+values | 0 | [3.73, 4.13, 4.39, 4.63, 4.84, 5.08, 5.37, 5.75, 6.65] |  | L[267];H[97] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 4639 | ab-lämpö | °c | °c | 1072 | 605 | 100% | name+unit+values | 0 | [36.8, 37, 37, 37, 37, 37, 37, 37, 37.7] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 4640 | ab-lämpöti | °c | °c | 942 | 358 | 99% | name+unit+values | 0 | [36.4, 36.8, 37, 37, 37, 37, 37, 37, 37.4] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 4641 | b-ly-tyyps |  |  | 3886 | 1249 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Lymphocyte subsets panel - Blood |
| 4642 | b-lydiff-t |  |  | 2267 | 1104 | 100% | name | 100 |  |  | N[738] |  |  |  | Blood |  | Lymphocyte subsets panel - Blood |
| 4643 | b-lydikll |  |  | 737 | 589 | 100% | name | 100 |  |  | N[265] |  |  |  | Blood |  | Leukemia and lymphoma immunophenotyping panel - Blood |
| 4644 | bm-lydikll |  |  | 521 | 450 | 100% | name | 100 |  |  | N[166] |  |  |  | Bone marrow |  | Leukemia and lymphoma immunophenotyping panel - Bone marrow |
| 4645 | dialysointiteho |  |  | 1069 | 82 | 100% | name+values | 7.48 | [1.2, 1.3, 1.4, 1.4, 1.4, 1.4, 1.5, 1.5, 1.5] |  | A[382] |  |  |  |  |  | Kt/V [Ratio] |
| 4646 | dialyysiaedeltäväp-urea | mmol/l | mmol/l | 798 | 43 | 97% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 4647 | dialyysinjälkeinenp-urea | mmol/l | mmol/l | 768 | 43 | 92% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 4648 | du-mg | mmol | mmol | 609 | 556 | 79% | name+unit+values | 0.33 | [2.1, 2.6, 3.1, 3.5, 4, 4.4, 5, 5.7, 7] | AF[1,12] AM[1,12] | N[197];A[20] |  | dU-Magnesium |  | 24-hour urine |  | Magnesium [Moles/time] in 24 hour Urine |
| 4649 | e-fenoty |  |  | 5197 | 1528 | 100% | name | 100 |  |  | N[744] |  | E -Fenotyypitys |  | Erythrocyte |  | RBC phenotyping panel - Blood |
| 4650 | e-fenotyypitys |  |  | 554 | 232 | 100% | name | 100 |  |  | N[28] |  |  |  | Erythrocyte |  | RBC phenotyping panel - Blood |
| 4651 | lymängd | e9/l | e9/l | 10719 | 1993 | 100% | name+unit+values | 0 | [1, 1.3, 1.5, 1.68, 1.85, 2.03, 2.26, 2.56, 3.01] | AF[1.3,3.6] AM[1.3,3.6] | N[8211];A[2508] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 4652 | p-magnesium | mmol/l | mmol/l | 3339 | 1668 | 95% | name+unit+values | 0 | [0.63, 0.7, 0.74, 0.77, 0.8, 0.82, 0.85, 0.88, 0.93] | AF[0.71,0.94] AM[0.71,0.94] | N[384];A[912];L[70];H[46] |  |  |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 4653 | p-mg | mmol/l | mmol/l | 278449 | 73965 | 99% | name+unit+values | 0.03 | [0.64, 0.7, 0.74, 0.77, 0.8, 0.83, 0.86, 0.89, 0.94] | AF[0.71,0.94] AM[0.71,0.94] MF[0.7,1] MM[0.7,1] | N[56509];A[53948];L[21250];LL[231];H[8795];HH[36] |  | P -Magnesium |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 4654 | p-mg |  |  | 2373 | 1508 | 1% | name | 100 |  | AF[0.71,0.94] AM[0.71,0.94] MF[0.71,0.94] MM[0.71,0.94] | N[24];A[442];L[12];LL[35] | BELOW 4% | P -Magnesium |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 4655 | p-psa,leikattupotilas | ug/l | ug/l | 825 | 224 | 40% | name+unit+values | 0 | [0.007, 0.008, 0.01, 0.012, 0.015, 0.018, 0.023, 0.031, 0.046] |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 4656 | p-psa,leikattupotilas |  |  | 1227 | 290 | 60% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 4657 | p-psa,sädehoidettupotilas |  |  | 1498 | 268 | 100% | name+values | 19.83 | [0.016, 0.033, 0.055, 0.087, 0.12, 0.16, 0.22, 0.301, 0.47] |  | N[10] | BELOW 20% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 4658 | poikkeavalämpötila | °c | °c | 21354 | 2714 | 100% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  |  |  | Body temperature |
| 4659 | potilaanlämpötila | °c | °c | 10187 | 4794 | 95% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  |  |  | Body temperature |
| 4660 | potilaanlämpötila |  |  | 586 | 485 | 5% | name | 100 |  |  |  |  |  |  |  |  | Body temperature |
| 4661 | pt-lämpöt | °c | °c | 66463 | 12750 | 100% | name+unit+values | 0 | [36.3, 36.7, 37, 37, 37, 37, 37, 37.3, 37.7] |  |  |  |  |  | Patient |  | Body temperature |
| 4662 | pt-lämpötila | °c | °c | 23035 | 7270 | 100% | name+unit+values | 0 | [36.8, 37, 37, 37, 37, 37, 37, 37, 37] |  | N[23] |  |  |  | Patient |  | Body temperature |
| 4663 | pt-sydänuä |  |  | 3203 | 2652 | 100% | name | 100 |  |  | N[116] |  |  |  | Patient |  | US Heart |
| 4664 | s-allige,cladosporiumherbarum,home/mögel |  |  | 730 | 725 | 96% | name | 100 |  |  | N[608] | NEG 5%, BELOW 82% |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 4665 | s-allige,hevonen(hilse)/häst(mjäll) |  |  | 615 | 609 | 87% | name | 100 |  |  | N[516] | NEG 4%, BELOW 81% |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 4666 | s-allige,kissa(hilse)/katt(mjäll) |  |  | 518 | 513 | 78% | name | 100 |  |  | N[448] | NEG 75%, BELOW 6% |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 4667 | s-allige,koira(hilse)/hund(mjäl) |  |  | 510 | 505 | 77% | name | 100 |  |  | N[442] | NEG 75%, BELOW 6% |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 4668 | s-allige,koivu/björk |  |  | 519 | 513 | 67% | name | 100 |  |  | N[471] | NEG 2%, ABOVE 1%, BELOW 79% |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 4669 | s-allige,pujo/grabo |  |  | 651 | 645 | 83% | name | 100 |  |  | N[564] | NEG 4%, BELOW 81% |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 4670 | s-allige,timotei/timotej |  |  | 544 | 538 | 70% | name | 100 |  |  | N[499] | NEG 3%, BELOW 80% |  |  | Serum |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 4671 | s-ana-ty |  |  | 8293 | 6160 | 100% | name | 100 |  | AF[0,7] | N[733];A[819] | POS 17%, NEG 62%, BELOW <1% | S -Tuma, vasta-aineet, tyypitys |  | Serum | Typing | Nuclear Ab [Presence] in Serum |
| 4672 | s-ige2pöl | u/ml | u/ml | 504 | 460 | 77% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.07, 0.16, 0.77, 3.6, 10] |  | N[18];A[170] |  |  |  | Serum |  | Allergen mix IgE Ab [Units/volume] in Serum |
| 4673 | s-igf1sds | nmol/l | nmol/l | 1410 | 857 | 100% | name+unit+values | 0 | [-2.3, -1.4, -0.9, -0.4, 0, 0.4, 0.9, 1.4, 2.3] | AF[-2,2] AM[-2,2] MF[-2,2] MM[-2,2] | A[351] |  |  |  | Serum |  | Insulin-like growth factor-I [Z-score] in Serum or Plasma |
| 4674 | s-igg-sum | g/l | g/l | 1912 | 1318 | 99% | name+unit+values | 0 | [7.06, 8.28, 9.14, 9.9, 10.77, 11.67, 12.78, 14.31, 17.39] |  |  |  |  |  | Serum |  | IgG [Mass/volume] in Serum or Plasma |
| 4675 | s-lzm | mg/l | mg/l | 27437 | 12861 | 99% | name+unit+values | 0.02 | [1.9, 8.3, 10, 11.3, 12.6, 14, 15, 17, 20] | AF[0,12] AM[0,12] MF[0.4,12] MM[,12] | N[1729];A[11287];H[4759] |  | S -Lysotsyymi |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 4676 | s-mg | mmol/l | mmol/l | 7304 | 5834 | 100% | name+unit+values | 0 | [0.77, 0.8, 0.83, 0.85, 0.86, 0.88, 0.9, 0.92, 0.95] | AF[0.71,0.94] AM[0.71,0.94] MF[0.71,0.94] | N[3288];A[209];L[152];H[642] |  | S -Magnesium |  | Serum |  | Magnesium [Moles/volume] in Serum or Plasma |
| 4677 | s-pölyerittely |  |  | 778 | 724 | 73% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[586] | BELOW 98% |  |  | Serum |  | Allergen mix IgE Ab [Units/volume] in Serum |
| 4678 | tb1antigen-putki |  |  | 944 | 895 | 97% | name | 100 |  |  |  | BELOW 96% |  |  |  |  | Mycobacterium tuberculosis TB1 stimulated gamma interferon [Units/volume] in Blood |
| 4679 | tb2antigen-putki |  |  | 947 | 898 | 97% | name | 100 |  |  |  | BELOW 96% |  |  |  |  | Mycobacterium tuberculosis TB2 stimulated gamma interferon [Units/volume] in Blood |
| 4680 | vb-lämpöti | °c | °c | 545 | 84 | 93% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  | Venous blood |  | Temperature of Venous blood |

