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
Here is group 1041.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3000068 | oxyCODONE [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,962,540 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 1.000 | 29,550 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 493,640 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 35,110 |
| 3027162 | Color of Urine | LOINC | TRUE |  | 1.000 | 145,418,810 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 1.000 | 0 |
| 3009401 | levoFLOXacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,671,670 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.944 | 0 |
| 3010385 | Legionella sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.937 | 6,800 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.937 | 14,810 |
| 3049806 | Human bocavirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.933 | 0 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 1,000 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3019417 | Norclozapine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 1,420 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3007534 | oxyCODONE [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 34,800 |
| 3006270 | Folate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.926 | 0 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3019309 | Folate [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.920 | 5,340 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3050423 | Human bocavirus IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.918 | 3,753,820 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.918 | 49,040 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 487,440 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.915 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3020326 | Toxoplasma gondii Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.912 | 0 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 0 |
| 1091210 | Legionella pneumophila 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.904 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.902 | 4,910 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.902 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.901 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.899 | 0 |
| 40764032 | Soybean IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 37020098 | Human bocavirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.896 | 0 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.896 | 817,620 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.896 | 0 |
| 3001977 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Mayers progressive stain | LOINC | TRUE |  | 0.895 | 0 |
| 3052979 | Cocaine [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.895 | 0 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.892 | 14,571,980 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.891 | 0 |
| 3021889 | Green Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 14,090 |
| 3012868 | oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 6,670 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3006637 | Toxoplasma gondii IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.888 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.887 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.887 | 0 |
| 3049750 | Human bocavirus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.887 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3018411 | Mung Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 37021256 | Human bocavirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.883 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3008042 | Lomefloxacin [Susceptibility] | LOINC | TRUE |  | 0.882 | 7,260 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 0.881 | 125,130 |
| 3050794 | Legionella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 1,220 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3014053 | Glucose [Mass/volume] in Blood by Test strip manual | LOINC | TRUE | mg/L | 0.880 | 7,230,540 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 0.878 | 682,180 |
| 3016123 | Toxoplasma gondii IgG Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.878 | 1,700 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.877 | 66,940 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.877 | 0 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.877 | 0 |
| 3038992 | Legionella sp Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 0 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.875 | 4,450 |
| 3036628 | Sparfloxacin [Susceptibility] | LOINC | TRUE |  | 0.875 | 0 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.874 | 35,440 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 43533856 | Legionella sp Ab [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.871 | 0 |
| 40762249 | Glucose [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.870 | 251,660 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3034223 | HYDROcodone [Presence] in Urine | LOINC | TRUE |  | 0.868 | 178,920 |
| 3036563 | Toxoplasma gondii Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.868 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.867 | 0 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.865 | 0 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 25,400 |
| 3035551 | levoFLOXacin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.865 | 92,580 |
| 3016719 | Toxoplasma gondii IgM Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.864 | 0 |
| 648044 | oxyCODONE [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 59,790 |
| 3011424 | Glucose [Mass/volume] in Blood by Automated test strip | LOINC | TRUE | mg/L | 0.863 | 51,329,370 |
| 3017620 | Toxoplasma gondii IgM Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.862 | 0 |
| 40761531 | oxyCODONE+oxyMORphone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.862 | 354,240 |
| 1761538 | Legionella spp [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3000158 | Legionella pneumophila Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.861 | 0 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 0.861 | 44,050 |
| 3044904 | Oxygen content in Blood | LOINC | TRUE | mol/L | 0.861 | 655,970 |
| 40763483 | Toxoplasma gondii IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 0 |
| 3034172 | Ethylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.860 | 0 |
| 3034399 | Trovafloxacin [Susceptibility] | LOINC | TRUE |  | 0.860 | 52,510 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.858 | 3,340 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.858 | 1,740,340 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3000472 | levoFLOXacin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 37168991 | Norclozapine mass concentration in plasma | SNOMED | TRUE |  | 0.855 | 0 |
| 37169874 | Oxycodone mass concentration in urine | SNOMED | TRUE |  | 0.855 | 0 |
| 3020889 | Mobiluncus sp rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.854 | 55,650 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3021960 | Folate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.852 | 172,080 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 40763958 | oxyCODONE+oxyMORphone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.852 | 0 |
| 1450285 | Oxycodone in urine qualitative result | SNOMED | TRUE |  | 0.851 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.851 | 21,010 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.849 | 682,270 |
| 3025644 | oxyMORphone [Presence] in Urine | LOINC | TRUE |  | 0.849 | 26,370 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.847 | 1,070 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 40768324 | cloZAPine and Norclozapine panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 4005840 | Norclozapine measurement | SNOMED | TRUE |  | 0.845 | 0 |
| 3035569 | Folate [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.844 | 903,400 |
| 4231374 | Measurement of oxycodone in urine | SNOMED | TRUE |  | 0.844 | 0 |
| 3027753 | Salmonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.843 | 0 |
| 3002112 | Folate [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.842 | 9,457,600 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.842 | 15,729,290 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.840 | 130,388,900 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.839 | 0 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.839 | 9,400 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.837 | 0 |
| 3027166 | Cocaine [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.837 | 63,880 |
| 44812093 | Serum norclozapine measurement | SNOMED | TRUE |  | 0.836 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.833 | 5,203,540 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 19,790 |
| 3010687 | Cocaine [Presence] in Unknown substance | LOINC | TRUE |  | 0.827 | 0 |
| 3007876 | Appearance of Urine | LOINC | TRUE |  | 0.826 | 72,146,970 |
| 3029925 | Color of Urine by Auto | LOINC | TRUE |  | 0.825 | 3,711,250 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.825 | 617,240 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.824 | 58,060 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.824 | 1,080,290 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.822 | 98,620 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.822 | 0 |
| 3038412 | Benzoylecgonine [Presence] in Specimen | LOINC | TRUE |  | 0.821 | 35,310 |
| 3004088 | Toxoplasma gondii Ab [Presence] in Serum by Sabin dye test | LOINC | TRUE |  | 0.821 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 4234909 | Screening for oxycodone in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3035177 | Toxoplasma gondii AC Ab [Units/volume] in Serum by Agglutination | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3037402 | Toxoplasma gondii Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.819 | 0 |
| 3040389 | Salmonella gallinarum Ab [Presence] in Blood | LOINC | TRUE |  | 0.818 | 0 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.816 | 0 |
| 3023360 | Microscopic observation [Identifier] in Stool by Trichrome stain | LOINC | TRUE |  | 0.816 | 81,430 |
| 21491354 | Glycolate [Mass/volume] in Serum or Plasma by Gas chromatography | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3020475 | Ethylene glycol [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.814 | 13,640 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.806 | 0 |
| 3027318 | Ethylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.806 | 0 |
| 37169328 | Ethylene glycol mass concentration in serum | SNOMED | TRUE |  | 0.806 | 0 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.805 | 59,780 |
| 647715 | Toxoplasma gondii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.804 | 0 |
| 3033181 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.803 | 0 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.802 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.802 | 2,069,150 |
| 645985 | Folate [Measurement] in Blood | LOINC | FALSE |  | 0.800 | 0 |
| 3024741 | oxyCODONE [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.799 | 7,393,830 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.796 | 544,310 |
| 44810913 | Serum ethylene glycol concentration measurement | SNOMED | TRUE |  | 0.795 | 0 |
| 4080327 | Ethylene glycol measurement | SNOMED | TRUE |  | 0.793 | 76,720 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.791 | 0 |
| 3022806 | Fractional oxyhemoglobin in Capillary blood | LOINC | TRUE | % | 0.791 | 50,250 |
| 3035008 | HYDROcodone [Presence] in Specimen | LOINC | TRUE |  | 0.788 | 16,080 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.788 | 0 |
| 3002048 | Salmonella typhimurium Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 0 |
| 40760974 | oxyCODONE [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.784 | 0 |
| 36032369 | Salmonella sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.784 | 5,950 |
| 3036987 | Folate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.784 | 15,426,500 |
| 37172678 | Folate molar concentration in whole blood | SNOMED | TRUE |  | 0.783 | 0 |
| 3010884 | Ethanol [Mass/volume] in Serum or Plasma by Gas chromatography | LOINC | TRUE | mg/L | 0.782 | 154,780 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.781 | 0 |
| 37151755 | Ethylene glycol mass concentration in plasma | SNOMED | TRUE |  | 0.779 | 0 |
| 3965064 | Circulating tumor cells [#/volume] in Plasma or Blood by Sequencing | LOINC | TRUE | mol/L | 0.778 | 0 |
| 1001596 | Salmonella sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.777 | 0 |
| 42529407 | Salmonella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.777 | 11,640 |
| 3003751 | Salmonella paratyphi B O Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 0 |
| 3001432 | Salmonella paratyphi A O Ab [Presence] in Serum | LOINC | TRUE |  | 0.776 | 0 |
| 3005794 | Folate [Presence] in Blood | LOINC | TRUE |  | 0.775 | 0 |
| 37208755 | Folate mass concentration in red blood cells | SNOMED | TRUE |  | 0.775 | 0 |
| 3023220 | Salmonella paratyphi B Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 1450238 | Oxycodone in oral fluid qualitative result | SNOMED | TRUE |  | 0.770 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 40763819 | Oxazepam [Presence] in Specimen | LOINC | TRUE |  | 0.768 | 2,970 |
| 3005825 | Salmonella arizonae Ab [Presence] in Serum | LOINC | TRUE |  | 0.766 | 0 |
| 3964757 | Glycolate [Moles/volume] in Serum or Plasma by Gas chromatography-mass spectrometry | LOINC | TRUE | umol/L | 0.765 | 0 |
| 3045043 | Propoxyphene [Presence] in Specimen | LOINC | TRUE |  | 0.764 | 17,100 |
| 3033826 | Folate [Interpretation] in Blood | LOINC | TRUE |  | 0.764 | 0 |
| 3031349 | 5-Methyltetrahydrofolate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.756 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3015002 | Electrolytes 3 panel - Urine | LOINC | TRUE |  | 0.752 | 237,680 |
| 3013885 | Electrolytes 3 panel - Body fluid | LOINC | TRUE |  | 0.749 | 0 |
| 4046149 | Mobiluncus species rRNA assay | SNOMED | TRUE |  | 0.743 | 0 |
| 4143063 | Urine appearance | SNOMED | TRUE |  | 0.743 | 1,027,580 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 0.738 | 1,978,170 |
| 3037490 | Color of Stool | LOINC | TRUE |  | 0.738 | 28,360 |
| 1091477 | Lung cancer screening [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.734 | 0 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.729 | 0 |
| 46235449 | Electrolytes 3 panel - 24 hour Urine | LOINC | TRUE |  | 0.727 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.722 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40768498 | SEPT9 gene methylation [Presence] in Plasma by Molecular genetics method | LOINC | TRUE |  | 0.718 | 137,060 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3008684 | Color of Semen | LOINC | TRUE |  | 0.708 | 7,050 |
| 3008204 | Clarity of Urine | LOINC | TRUE |  | 0.703 | 13,394,490 |
| 3028632 | Character of Urine | LOINC | TRUE |  | 0.702 | 745,320 |
| 40770720 | Circulating tumor cells.colon [#/volume] in Blood | LOINC | TRUE |  | 0.701 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3016401 | Ureaplasma urealyticum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.696 | 29,760 |
| 745485 | Oncology (colorectal cancer), cell-free DNA (cfDNA), methylation-based quantitative PCR assay (SEPTIN9, IKZF1, BCAT1, Septin9-2, VAV3, BCAN), plasma, reported as presence or absence of circulating tumor DNA (ctDNA) | CPT4 | TRUE |  | 0.696 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 3046596 | Color of Specimen | LOINC | TRUE |  | 0.694 | 1,045,520 |
| 3033621 | Mycoplasma hominis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.691 | 34,760 |
| 3033167 | Mycoplasma sp [Presence] in Specimen by Hoechst stain | LOINC | TRUE |  | 0.691 | 0 |
| 36769664 | Circulating tumor cells | Cancer Modifier | TRUE |  | 0.686 | 0 |
| 40770183 | Circulating tumor cells.breast [#/volume] in Blood | LOINC | TRUE |  | 0.686 | 0 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.685 | 81,010 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.684 | 0 |
| 3011061 | Mycoplasma sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.683 | 0 |
| 3039554 | Mycoplasma sp identified in Specimen | LOINC | TRUE |  | 0.680 | 4,640 |
| 3004924 | Cancer Ag 242 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.678 | 0 |
| 3022050 | Cancer Ag 549 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.672 | 0 |
| 40758891 | EGFR gene exon 20 insertion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.672 | 2,430 |
| 35951406 | SLC6A3 (solute carrier family 6 member 3) gene variant measurement | OMOP Genomic | FALSE |  | 0.543 | 0 |
| 4139269 | Dopamine measurement | SNOMED | TRUE |  | 0.533 | 1,460 |
| 3011401 | DOPamine [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.533 | 0 |
| 44806452 | Free dopamine measurement | SNOMED | TRUE |  | 0.533 | 0 |
| 647709 | DOPamine [Measurement] in Urine | LOINC | FALSE |  | 0.532 | 0 |
| 3008090 | DOPamine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.531 | 55,080 |
| 35946036 | DOP1B (DOP1 leucine zipper like protein B) gene variant measurement | OMOP Genomic | FALSE |  | 0.525 | 0 |
| 3018686 | DOPamine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.524 | 29,540 |
| 35957330 | DOP1A (DOP1 leucine zipper like protein A) gene variant measurement | OMOP Genomic | FALSE |  | 0.523 | 0 |
| 37174308 | Dopamine, total molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.521 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1786 | -bokaag |  |  | 274 | 263 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human bocavirus Ag [Presence] in Specimen |
| 1787 | -legi-o |  |  | 363 | 335 | 100% | name | 100 |  |  |  | NEG 66% | -Legionella (kval) |  |  | Qualitative test (also semi-quantitative) | Legionella sp [Presence] in Specimen |
| 1788 | b-salmonellasp. |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Salmonella sp [Presence] in Blood |
| 1789 | bioctdna |  |  | 257 | 247 | 100% | name | 100 |  |  |  |  |  |  |  |  | Circulating tumor DNA [Presence] in Plasma |
| 1790 | biopctdna |  |  | 486 | 470 | 100% | name | 100 |  |  |  |  |  |  |  |  | Circulating tumor DNA [Presence] in Plasma |
| 1791 | biopplasma |  |  | 111 | 110 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1792 | cb-to2c | % | % | 7533 | 2851 | 45% | name+unit+values | 0 | [11.8, 13.2, 14.2, 15.1, 15.9, 16.8, 17.7, 18.6, 20] |  |  |  |  |  | Capillary blood |  | Oxygen content [Volume Fraction] in Capillary blood |
| 1793 | cb-to2c | ml/dl | ml/dl | 8900 | 4949 | 53% | name+unit+values | 2.22 | [12, 13.5, 14.7, 15.6, 16.5, 17.4, 18.1, 19, 20.2] |  |  |  |  |  | Capillary blood |  | Oxygen content [Volume Fraction] in Capillary blood |
| 1794 | cb-to2c |  |  | 391 | 346 | 2% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Oxygen content in Capillary blood |
| 1795 | coc |  |  | 197 | 61 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Cocaine [Presence] in Specimen |
| 1796 | eo |  |  | 117 | 63 | 100% | name+values | 0 | [1.1, 1.4, 1.9, 2.3, 2.8, 3.4, 3.9, 5.3, 7.3] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 1797 | eosin | % | % | 18343 | 13259 | 97% | name+unit+values | 0 | [1, 1.5, 1.9, 2.3, 2.7, 3.2, 3.8, 4.5, 5.9] | AF[1,6] AM[1,6] MF[1,6] | L[1633];H[1698] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 1798 | eosin |  |  | 495 | 60 | 3% | name | 9.7 |  | AF[1,6] AM[1,6] | A[462];L[17] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 1799 | erikois-nä |  |  | 210 | 171 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1800 | fb-folat | nmol/l | nmol/l | 247 | 218 | 96% | name+unit+values | 0 | [116, 141, 164, 203, 256, 338, 384, 444, 579] | AF[150,] AM[150,] | N[247] |  |  |  | Fasting blood; Foreign body / implant |  | Folate [Moles/volume] in Blood --fasting |
| 1801 | fe-folaatt | nmol/l | nmol/l | 173 | 154 | 100% | name+unit+values | 0 | [1045, 1127, 1208, 1331, 1453, 1567, 1823, 2041, 2545] |  | A[34] |  |  |  | Fasting erythrocyte |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 1802 | hoicrp | mg/l | mg/l | 235 | 215 | 6% | name+unit+values | 0 | [7, 10, 13, 18, 24, 32, 40, 49, 84] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1803 | hoicrp |  |  | 3458 | 2394 | 94% | name+values | 45.26 | [7, 9, 12, 17, 23, 32, 43, 61, 95] |  |  | ABOVE <1%, BELOW 41% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1804 | hoigluk |  |  | 123 | 116 | 100% | name+values | 4.07 | [5, 5.4, 5.8, 6.1, 6.4, 7.1, 8.1, 9.7, 12.5] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 1805 | hoiglukstx |  |  | 475 | 340 | 100% | name+values | 2.95 | [5.1, 5.4, 5.8, 6.2, 6.6, 7.1, 7.7, 8.8, 11.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood by Test strip |
| 1806 | hoihb |  |  | 410 | 341 | 99% | name+values | 0 | [91, 104, 113, 119, 124, 130, 136, 143, 150] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1807 | hoiinr |  |  | 436 | 55 | 100% | name | 0 |  |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 1808 | koira,hils | u/ml | u/ml | 165 | 163 | 22% | name+unit+values | 0 | [0.37, 0.48, 0.61, 0.88, 1.8, 2.4, 3.8, 9.5, 29] | AF[,0.35] | A[151] |  |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1809 | koira,hils |  |  | 596 | 565 | 78% | name+values | 78.86 | [0.39, 0.55, 0.82, 1.2, 2.2, 3, 4.5, 7.5, 16] | AF[,0.35] AM[,0.35] | A[120] | BELOW 79% |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1810 | koirae | u/ml | u/ml | 219 | 197 | 70% | name+unit+values | 0 | [0, 0.03, 0.06, 0.14, 0.27, 0.61, 1.26, 3.4, 13] | AF[,0.35] | A[100] |  |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 1811 | koivu | u/ml | u/ml | 204 | 197 | 23% | name+unit+values | 0 | [0.44, 0.8, 1.3, 2.4, 3.65, 6.5, 11, 18, 29] |  | A[196] |  |  |  |  |  | Silver birch IgE Ab [Units/volume] in Serum |
| 1812 | koivu |  |  | 647 | 619 | 73% | name+values | 67.7 | [0.4, 0.76, 1.4, 2.6, 3.9, 6, 9.4, 20, 37] | AF[,0.35] AM[,0.35] MF[,0.35] | N[12];A[216] | ABOVE 4%, BELOW 64% |  |  |  |  | Silver birch IgE Ab [Units/volume] in Serum |
| 1813 | l-eos-hy | % | % | 144 | 121 | 96% | name+unit+values | 1.39 | [0, 0, 1, 1, 1, 2, 2, 3, 3] |  | A[39] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1814 | l-eos-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[1,6] | N[63];L[35];H[13] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1815 | l-eosin | % | % | 103921 | 22348 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | A[24712] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1816 | l-eosin |  |  | 303 | 216 | 0% | name | 100 |  | AF[1,5] AM[1,5] | A[9] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 1817 | levofloxac |  |  | 421 | 192 | 100% | name | 100 |  |  | N[421] |  |  |  |  |  | Levofloxacin [Susceptibility] |
| 1818 | mobiuncusspp. |  |  | 131 | 120 | 100% | name | 100 |  |  | N[36];A[86] | POS 72% |  |  |  |  | Mobiluncus sp [Presence] in Specimen |
| 1819 | oxy |  |  | 290 | 71 | 100% | name | 100 |  |  |  |  |  |  |  |  | Oxycodone in Specimen |
| 1820 | p-hok |  |  | 409 | 171 | 100% | name | 100 |  |  | N[152] |  |  |  | Plasma |  |  |
| 1821 | pt-dopatrg |  |  | 219 | 216 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Brain Dopamine transporter |
| 1822 | pt-skoorah |  |  | 463 | 451 | 100% | name | 100 |  |  | N[14] |  |  |  | Patient |  |  |
| 1823 | s-etglygc |  |  | 108 | 99 | 74% | name | 100 |  |  |  |  |  |  | Serum |  | Ethylene glycol in Serum or Plasma by Gas chromatography |
| 1824 | s-koivspe | u/ml | u/ml | 788 | 744 | 75% | name+unit+values | 8.12 | [0.01, 0.1, 0.31, 0.87, 2.15, 4.85, 9.9, 17, 40.9] |  | N[6];A[377] |  |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 1825 | s-koivspe |  |  | 265 | 255 | 25% | name+values | 74.72 | [0.15, 0.38, 0.88, 1.35, 3.25, 6.17, 9.23, 12.8, 44.4] |  | A[24] | ABOVE 5%, BELOW 62% |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 1826 | s-norklots |  |  | 161 | 41 | 75% | name | 2.48 |  |  | A[13] |  |  |  | Serum |  | Norclozapine in Serum or Plasma |
| 1827 | s-soijae | u/ml | u/ml | 320 | 296 | 50% | name+unit+values | 0 | [0.01, 0.01, 0.03, 0.05, 0.11, 0.18, 0.39, 0.86, 2.77] | AF[0,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[24];A[68];H[31] |  |  |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 1828 | s-soijae |  |  | 319 | 312 | 50% | name | 87.15 |  | AF[0,0.35] AM[,0.35] | N[53];H[14] | BELOW 32% |  |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 1829 | s-toxabcf |  |  | 107 | 95 | 82% | name | 100 |  |  |  |  |  |  | Serum |  | Toxoplasma gondii Ab in Serum by Complement fixation |
| 1830 | s-toxocf | titre | titre | 122 | 109 | 12% | name+unit+values | 1.64 | [8, 8, 8, 8, 16, 16, 32, 32, 32] |  | N[6] |  |  |  | Serum |  | Toxoplasma gondii Ab [Titer] in Serum by Complement fixation |
| 1831 | s-toxocf |  |  | 924 | 787 | 88% | name | 99.03 |  |  | N[32] | BELOW 97% |  |  | Serum |  | Toxoplasma gondii Ab [Titer] in Serum by Complement fixation |
| 1832 | ts-colotk |  |  | 160 | 155 | 100% | name | 100 |  |  | N[84] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Colon by Histology |
| 1833 | ts-host |  |  | 251 | 246 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Histology |
| 1834 | u-color |  |  | 160 | 159 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Color of Urine |
| 1835 | u-oxy |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Oxycodone in Urine |
| 1836 | u-oxy-o |  |  | 284 | 163 | 100% | name | 100 |  |  | A[20] | POS 7%, NEG 90% |  |  | Urine | Qualitative test (also semi-quantitative) | Oxycodone [Presence] in Urine |
| 1837 | u-proj.nä |  |  | 121 | 24 | 100% | name | 100 |  |  | N[34] |  |  |  | Urine |  |  |
| 1838 | vb-ionpak |  |  | 149 | 126 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Electrolytes panel - Venous blood |

