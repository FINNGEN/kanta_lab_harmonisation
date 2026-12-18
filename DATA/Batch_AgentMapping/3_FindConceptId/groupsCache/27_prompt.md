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
Here is group 27.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013244 | Adenovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 3,730 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3038553 | Body mass index (BMI) [Ratio] | LOINC | TRUE |  | 1.000 | 1,359,599,690 |
| 3025315 | Body weight | LOINC | TRUE |  | 1.000 | 2,198,610,450 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 647,870 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 576,000 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3021070 | Enterovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 121,560 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 1.000 | 21,080 |
| 3043453 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 18,110 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 1.000 | 193,180 |
| 3030125 | Parainfluenza virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 3040147 | Neutrophil cytoplasmic Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.982 | 13,500 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.982 | 28,420 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3019801 | Parainfluenza virus 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.967 | 19,420 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.964 | 188,700 |
| 3004631 | Parainfluenza virus 2 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.962 | 0 |
| 3012668 | Parainfluenza virus 3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.959 | 0 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.958 | 0 |
| 40769760 | Cannabinoids synthetic [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.955 | 17,350 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.949 | 116,490 |
| 3004383 | Neutrophil cytoplasmic Ab.classic [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.949 | 189,950 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.948 | 54,260 |
| 3018757 | Neutrophil cytoplasmic IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.947 | 12,500 |
| 3003398 | Neutrophil Cytoplasmic Ab atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.942 | 31,030 |
| 3040548 | Neutrophil Cytoplasmic Ab atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.941 | 10,640 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.941 | 63,960 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.941 | 0 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.939 | 186,780 |
| 3027617 | Adenovirus Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.937 | 0 |
| 3052961 | Cannabinoids [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.935 | 25,500 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,525,740 |
| 3052240 | Parathyrin.intact [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 3003894 | Parainfluenza virus 1 Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.934 | 0 |
| 3046294 | Neutrophil cytoplasmic Ab.classic [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 2,610 |
| 3030796 | Parainfluenza virus 1+2+3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.933 | 0 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.933 | 6,430 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.932 | 0 |
| 3004443 | Parainfluenza virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.929 | 0 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.929 | 0 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.927 | 20,170 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.927 | 0 |
| 3043221 | Adenovirus Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.926 | 0 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.926 | 0 |
| 3018030 | Neutrophil cytoplasmic Ab.perinuclear [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 5,380 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,139,390 |
| 3045899 | Adenovirus Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.924 | 14,460 |
| 3000012 | Reticulocyte production index | LOINC | TRUE | % | 0.922 | 202,730 |
| 37171253 | Adenovirus antibody titre in serum by complement fixation | SNOMED | TRUE |  | 0.922 | 0 |
| 40766024 | Neutrophil cytoplasmic Ab [Titer] in Body fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.922 | 0 |
| 3005878 | Neutrophil cytoplasmic IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.920 | 0 |
| 3033095 | Parainfluenza virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 3011265 | Neutrophil cytoplasmic Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 0 |
| 646231 | Neutrophil cytoplasmic Ab.perinuclear [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3006365 | Parainfluenza virus 3 Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.918 | 0 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.917 | 15,340 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 3007523 | Parainfluenza virus 2 Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.914 | 0 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.913 | 0 |
| 3012131 | Cannabinoids [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.913 | 1,600,880 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.913 | 0 |
| 3021592 | Neutrophil cytoplasmic IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.912 | 0 |
| 36203196 | Neutrophil membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 4086522 | Weight change | SNOMED | TRUE |  | 0.909 | 7,919,630 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.908 | 113,860 |
| 3016122 | Echovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.908 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 113,860 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.906 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.906 | 0 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.906 | 12,690 |
| 3024715 | Adenovirus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.906 | 0 |
| 3019968 | Adenovirus Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.905 | 0 |
| 3003071 | Tetrahydrocannabinol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.905 | 18,060 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.905 | 5,450 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.905 | 20,704,000 |
| 3052851 | Hemolysis interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 1,095,980 |
| 3016361 | Cannabinoids [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.904 | 0 |
| 36031886 | Parathyrin.1-84 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.904 | 0 |
| 3001540 | Adenovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 6,690 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.904 | 113,860 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.902 | 4,824,320 |
| 3036477 | Cannabinoids positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.900 | 0 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.900 | 2,507,330 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.900 | 2,330 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.899 | 0 |
| 3011892 | Adenovirus Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.899 | 0 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.898 | 0 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 7,470 |
| 3036274 | Echovirus 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.897 | 0 |
| 40762154 | Adulterants [Interpretation] in Urine | LOINC | TRUE |  | 0.896 | 0 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.895 | 0 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 123,400 |
| 3032223 | Cannabinoids [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.894 | 0 |
| 3052201 | Parathyrin.intact [Moles/volume] in Serum or Plasma --5 minutes post excision | LOINC | TRUE | pmol/L | 0.894 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.893 | 0 |
| 3052320 | Parathyrin.intact [Moles/volume] in Serum or Plasma --10 minutes post excision | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.892 | 38,655,570 |
| 3001460 | Echovirus 30 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.891 | 0 |
| 3034270 | Neutrophil cytoplasmic Ab.perinuclear [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 6,940 |
| 3020638 | Echovirus 3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.890 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.889 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.889 | 0 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.889 | 2,660 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3026731 | Adenovirus Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.888 | 0 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.887 | 0 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.887 | 0 |
| 646979 | Cannabinoids [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.886 | 0 |
| 1616938 | Parathyrin.intact [Moles/volume] in Body fluid | LOINC | TRUE | pmol/L | 0.886 | 0 |
| 3051611 | Lipemic interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 22,570 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 645314 | Parathyrin.intact [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 36304833 | Body mass index (BMI) [Ratio] Estimated | LOINC | TRUE |  | 0.884 | 6,565,270 |
| 3036911 | Echovirus 4 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.883 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.883 | 49,040 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.883 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.882 | 1,599,510 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.881 | 0 |
| 3015037 | Echovirus 9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.881 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.878 | 0 |
| 40758227 | Parainfluenza virus 1 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.878 | 2,580 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 6,797,280 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 40758228 | Parainfluenza virus 2 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.874 | 2,740 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 3027772 | Cannabinoids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 55,780 |
| 40758229 | Parainfluenza virus 3 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.868 | 2,580 |
| 43533388 | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.867 | 371,900 |
| 3039228 | Parainfluenza virus 4 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.867 | 0 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.865 | 7,830 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 42868626 | Cannabinoids [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.865 | 35,110 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 3027146 | Parainfluenza virus 1+2+3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.864 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 1091289 | Parainfluenza virus 2 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.862 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3028183 | Cannabinoids [Presence] in Unknown substance | LOINC | TRUE |  | 0.860 | 0 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.860 | 36,120 |
| 1092022 | Parainfluenza virus 4 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.859 | 0 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 3019247 | Parainfluenza virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.858 | 1,100 |
| 40760095 | Renin [Mass/volume] in Plasma --upright+1 hour post XXX challenge | LOINC | TRUE | ug/L | 0.858 | 0 |
| 1092030 | Parainfluenza virus 1 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.856 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 125,403,880 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.856 | 0 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 1092103 | Parainfluenza virus 3 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.851 | 0 |
| 3009449 | Parainfluenza virus 3 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.850 | 0 |
| 3026121 | Parainfluenza virus 2 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.850 | 0 |
| 3023817 | Cannabinoids [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.848 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.847 | 3,960 |
| 645902 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.846 | 0 |
| 37174452 | Icterus index ordinal value in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 328,080 |
| 649299 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.843 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.842 | 28,650 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.840 | 3,073,020 |
| 3012158 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 329,480 |
| 645627 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.840 | 0 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.839 | 0 |
| 43055010 | Cannabinoids synthetic [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.838 | 14,150 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.838 | 483,670 |
| 645603 | Microscopic observation [Identifier] in Lymph node by Acid fast stain.Kinyoun modified | LOINC | FALSE |  | 0.838 | 0 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.838 | 3,110,520 |
| 37019984 | Parainfluenza virus 4 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.837 | 0 |
| 647882 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.836 | 0 |
| 37174475 | Haemolysis index | SNOMED | TRUE |  | 0.836 | 0 |
| 36305893 | Parainfluenza virus 3 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.835 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.835 | 3,020 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.834 | 0 |
| 3006262 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.834 | 329,480 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.833 | 0 |
| 36304243 | Parainfluenza virus 2 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.833 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.833 | 0 |
| 3024427 | Cannabinoids [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.831 | 0 |
| 40761809 | Adulterants panel - Urine | LOINC | TRUE |  | 0.830 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.822 | 1,550 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.820 | 13,580 |
| 3045280 | Tetrahydrocannabinol [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 46,710 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.815 | 85,160 |
| 3051651 | Icteric interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 24,380 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.814 | 3,642,490 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.810 | 652,380 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.807 | 7,670 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.804 | 795,060 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.804 | 0 |
| 42536495 | Current body weight | SNOMED | TRUE |  | 0.800 | 0 |
| 4178502 | Body weight measure | SNOMED | TRUE |  | 0.800 | 0 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.799 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.798 | 0 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.798 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 3033740 | Microorganism or agent identified in Specimen | LOINC | TRUE |  | 0.797 | 132,650 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.797 | 0 |
| 3013762 | Body weight Measured | LOINC | TRUE |  | 0.797 | 8,206,560 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.797 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.796 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.795 | 0 |
| 4014887 | Adenosine deaminase measurement | SNOMED | TRUE |  | 0.795 | 41,080 |
| 1616828 | Hemolysis interference index of Urine | LOINC | TRUE | 1 | 0.792 | 0 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.789 | 0 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.788 | 1,650 |
| 3023166 | Body weight Stated | LOINC | TRUE |  | 0.783 | 424,400 |
| 36304096 | Influenza virus types A and B panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.781 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.781 | 0 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 1617428 | Lipemic interference index of Urine | LOINC | TRUE | 1 | 0.779 | 0 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.779 | 3,940 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.779 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.775 | 0 |
| 21494892 | Influenza virus types A and B and subtypes RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.774 | 0 |
| 4181041 | Body weight characteristic | SNOMED | TRUE |  | 0.772 | 0 |
| 40762636 | Body mass index (BMI) [Percentile] | LOINC | TRUE |  | 0.771 | 7,757,210 |
| 3012013 | Amoeba identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.767 | 0 |
| 4093979 | Weight trend | SNOMED | TRUE |  | 0.767 | 0 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 0.764 | 3,594,510 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.764 | 9,710 |
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.764 | 19,740 |
| 3051052 | Adenosine deaminase [Entitic Catalytic Activity] in Leukocytes | LOINC | TRUE |  | 0.763 | 0 |
| 21493884 | Suspected organism [Identifier] in Specimen | LOINC | TRUE |  | 0.761 | 0 |
| 3026600 | Body weight Estimated | LOINC | TRUE |  | 0.758 | 6,120 |
| 4245997 | Body mass index | SNOMED | TRUE |  | 0.756 | 10,684,780 |
| 37172534 | Adenosine deaminase enzyme activity in whole blood | SNOMED | TRUE |  | 0.756 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.756 | 3,560 |
| 3039554 | Mycoplasma sp identified in Specimen | LOINC | TRUE |  | 0.755 | 4,640 |
| 1091745 | Staphylococcus sp identified in Specimen | LOINC | TRUE |  | 0.753 | 0 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.753 | 6,330 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.750 | 0 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.750 | 5,200 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.749 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.747 | 404,120 |
| 37208697 | Reticulocyte count in blood | SNOMED | TRUE |  | 0.746 | 0 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.745 | 1,660 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.745 | 0 |
| 37173073 | ADA (adenosine deaminase) enzyme activity in fluid | SNOMED | TRUE |  | 0.745 | 0 |
| 21492815 | Adenosine deaminase [Enzymatic activity/mass] in Leukocytes | LOINC | TRUE | mmol/h/kg | 0.744 | 0 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.742 | 4,130 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.742 | 12,736,890 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.736 | 0 |
| 4181668 | Usual body weight | SNOMED | TRUE |  | 0.734 | 0 |
| 1616752 | Hemolysis interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.734 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.733 | 116,475,150 |
| 1616803 | Icteric interference index of Urine | LOINC | TRUE | 1 | 0.731 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.730 | 0 |
| 40762637 | Body mass index (BMI) [Percentile] Per age | LOINC | TRUE |  | 0.729 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.722 | 9,018,420 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.722 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.721 | 0 |
| 1616892 | Lipemic interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.721 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.721 | 0 |
| 4211232 | Semen analysis, motility and count | SNOMED | TRUE |  | 0.720 | 113,630 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.719 | 0 |
| 3004905 | Lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.712 | 23,907,220 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.712 | 14,571,980 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.712 | 0 |
| 37174474 | Reticulocyte percent count in blood | SNOMED | TRUE |  | 0.712 | 0 |
| 42528881 | Intravenous lipid emulsion [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | g/L | 0.711 | 0 |
| 3003624 | Lipids [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.711 | 282,740 |
| 4043595 | Semen examination - general | SNOMED | TRUE |  | 0.709 | 232,050 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.708 | 1,972,810 |
| 4093980 | Percentage change in weight | SNOMED | TRUE |  | 0.706 | 2,714,230 |
| 3002536 | Hemolysin cold [Mass/volume] in Plasma | LOINC | TRUE |  | 0.706 | 0 |
| 37160500 | Body mass index prime ratio | SNOMED | TRUE |  | 0.705 | 0 |
| 40765016 | Lipoprotein insulin resistance score in Serum or Plasma | LOINC | TRUE | 1 | 0.704 | 446,620 |
| 3002656 | Lipoproteins [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.704 | 33,730 |
| 3004309 | Sample hemolyzed [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.704 | 6,822,150 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.703 | 13,400 |
| 3003150 | Sample lipemic [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.703 | 7,122,300 |
| 4263581 | Reticulocyte count | SNOMED | TRUE |  | 0.700 | 1,205,270 |
| 3007359 | Bilirubin.indirect [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.700 | 5,673,930 |
| 3011054 | Body weight Measured --without clothes | LOINC | TRUE |  | 0.699 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.699 | 34,900 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.699 | 633,900 |
| 4089852 | Adequacy of dialysis | SNOMED | TRUE |  | 0.698 | 0 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.698 | 159,220 |
| 40762638 | Body mass index (BMI) [Percentile] Per age and sex | LOINC | TRUE |  | 0.696 | 55,780 |
| 3005279 | Oxymetholone [Presence] in Urine | LOINC | TRUE |  | 0.696 | 0 |
| 4268890 | Weight loss from baseline weight | SNOMED | TRUE |  | 0.695 | 5,260 |
| 4197837 | Reticulocyte percent count | SNOMED | TRUE |  | 0.695 | 31,450 |
| 36031458 | Eutylone [Presence] in Urine | LOINC | TRUE |  | 0.694 | 0 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.694 | 3,837,440 |
| 3044303 | Reticulocytes.mid/Reticulocytes.total in Blood | LOINC | TRUE | % | 0.694 | 0 |
| 4095345 | Determination of amount of hemolysis | SNOMED | TRUE |  | 0.694 | 0 |
| 647819 | Reticulocytes [Measurement] in Blood | LOINC | FALSE |  | 0.693 | 0 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.692 | 239,247,560 |
| 44802820 | Haemodialysis ultrafiltration rate | SNOMED | TRUE |  | 0.691 | 0 |
| 3001446 | Hemolysin warm [Mass/volume] in Plasma | LOINC | TRUE |  | 0.691 | 0 |
| 44783982 | Measurement of body mass index | SNOMED | TRUE |  | 0.691 | 564,169,340 |
| 3004173 | Bilirubin.delta [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.690 | 31,030 |
| 3035521 | Bilirubin.direct/Bilirubin.total in Serum or Plasma | LOINC | TRUE | % | 0.689 | 1,532,330 |
| 3031639 | Reticulocytes panel - Blood | LOINC | TRUE |  | 0.689 | 79,990 |
| 3044599 | Bilirubin.conjugated/Bilirubin.total in Serum or Plasma | LOINC | TRUE | 1 | 0.688 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.686 | 82,760 |
| 3023520 | Reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.683 | 2,797,090 |
| 45757790 | Hemodialysis residual renal function | SNOMED | TRUE |  | 0.683 | 0 |
| 44802821 | Haemodialysis ultrafiltration volume | SNOMED | TRUE |  | 0.680 | 0 |
| 37311268 | Weight gain | SNOMED | TRUE |  | 0.677 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.675 | 33,030 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.674 | 0 |
| 45757782 | Hemodialysis blood flow | SNOMED | TRUE |  | 0.671 | 0 |
| 3044640 | Blood type and Crossmatch panel - Blood | LOINC | TRUE |  | 0.670 | 318,400 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.670 | 684,850 |
| 37311267 | Weight loss | SNOMED | TRUE |  | 0.667 | 20,206,620 |
| 4306446 | Thrombin time within reference range | SNOMED | TRUE |  | 0.666 | 0 |
| 762485 | Hemodialysis session time | SNOMED | TRUE |  | 0.665 | 0 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.664 | 0 |
| 44802816 | Haemodialysis blood flow rate | SNOMED | TRUE |  | 0.661 | 0 |
| 43533733 | Body fat [Mass] Calculated | LOINC | TRUE |  | 0.653 | 709,200 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.650 | 164,060 |
| 44813798 | International normalised ratio above target range | SNOMED | TRUE |  | 0.648 | 0 |
| 43055123 | DNA double strand [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.645 | 11,070 |
| 4196718 | International normalized ratio above reference range | SNOMED | TRUE |  | 0.643 | 4,030 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 44807883 | Baseline body mass index | SNOMED | TRUE |  | 0.639 | 0 |
| 21493953 | Tissue perfusion assessment panel | LOINC | TRUE |  | 0.639 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 607832 | Serum phenytoin within therapeutic range | SNOMED | TRUE |  | 0.628 | 0 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 4306577 | International normalized ratio outside reference range | SNOMED | TRUE |  | 0.624 | 12,160 |
| 4056127 | Specimen no organism isolated | SNOMED | TRUE |  | 0.617 | 0 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.614 | 0 |
| 645605 | Blood pathogen DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.612 | 0 |
| 4094914 | Color of tissue | SNOMED | TRUE |  | 0.610 | 0 |
| 46236490 | Tumor morphology panel Cancer | LOINC | TRUE |  | 0.604 | 0 |
| 1091202 | Proteus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.603 | 0 |
| 40763308 | DNA index 4 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.601 | 0 |
| 647219 | Blood pathogen DNA [Identifier] in Specimen by NAA with non-probe detection Nominal | LOINC | FALSE |  | 0.596 | 0 |
| 1469965 | Proteus sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.596 | 0 |
| 1001826 | Large B-cell lymphoma classification panel - Tissue | LOINC | TRUE |  | 0.594 | 0 |
| 3031183 | DNA index 3 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.594 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.593 | 0 |
| 40764963 | XXX microorganism DNA [Identifier] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.592 | 0 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.590 | 0 |
| 3031454 | DNA index 2 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.590 | 0 |
| 36303584 | Wound bed panel | LOINC | TRUE |  | 0.583 | 0 |
| 3020366 | Weight of Tissue | LOINC | TRUE | mg | 0.579 | 1,810 |
| 43055251 | Wound dressing panel | LOINC | TRUE |  | 0.577 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.572 | 3,040 |
| 3031196 | DNA index 2 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.572 | 0 |
| 3031431 | DNA index 3 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.569 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.560 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.553 | 0 |
| 3015081 | Mycobacterium tuberculosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.552 | 0 |
| 3966771 | DNAI1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.550 | 0 |
| 3035405 | HTLV I+II DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.547 | 1,270 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1186 | -dnaex |  |  | 2880 | 2661 | 100% | name | 100 |  |  | N[317] |  | -DNA, eristys |  |  |  | DNA isolation in Unspecified specimen |
| 1187 | -h-ind |  | index | 41191 | 12426 | 100% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.03, 0.05, 0.09, 2, 6] |  | N[9267] |  |  |  |  | Index | Hemolysis index in Serum or Plasma |
| 1188 | -i-ind |  | index | 9851 | 2548 | 100% | name+unit+values | 0.02 | [0, 0, 0, 1, 1, 1, 1, 1, 2] |  | N[58] |  |  |  |  | Index | Icterus index in Serum or Plasma |
| 1189 | -inabrsv |  |  | 19140 | 13563 | 100% | name | 100 |  |  | N[1267];A[388] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus panel - Unspecified specimen |
| 1190 | -l-ind |  | index | 15091 | 4295 | 100% | name+unit+values | 0.01 | [0.01, 0.09, 0.25, 7, 8, 10, 13, 16, 22] |  | N[4749] |  |  |  |  | Index | Lipemia index in Serum or Plasma |
| 1191 | -pakfin1 |  |  | 914 | 818 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1192 | -tunnist |  |  | 812 | 123 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism identified in Unspecified specimen |
| 1193 | b-dnaex |  |  | 766 | 731 | 65% | name | 100 |  |  |  |  |  | -DNA, eristys | Blood |  | DNA isolation in Blood |
| 1194 | b-nil |  |  | 5239 | 4643 | 100% | name | 100 |  |  | N[2355] |  |  |  | Blood |  |  |
| 1195 | b-panel-s |  |  | 1102 | 1070 | 100% | name | 100 |  |  | N[537] |  |  |  | Blood | Stimulation, stimulated | Panel - Blood |
| 1196 | b-retind | osuus | % | 11249 | 5142 | 82% | name+unit+values | 0.61 | [0.4, 0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.9] |  | N[165] |  |  |  | Blood |  | Reticulocyte production index in Blood |
| 1197 | b-retind |  |  | 2429 | 1626 | 18% | name | 100 |  |  | N[18] |  |  |  | Blood |  | Reticulocyte production index in Blood |
| 1198 | bmind | kg/m2 | kg/m2 | 2203 | 2104 | 100% | name+unit+values | 0 | [22.3, 23.9, 25.3, 26.7, 28.1, 29.6, 31.3, 33.6, 37.4] | AF[19,25] AM[19,25] | L[13];H[1600] |  |  |  |  |  | Body mass index (BMI) [Ratio] |
| 1199 | cb-inr-o |  |  | 711 | 32 | 100% | name | 0 |  |  |  |  |  |  | Capillary blood | Qualitative test (also semi-quantitative) | INR in Capillary blood |
| 1200 | fp-kol-ind |  | mmol/l | 5096 | 3107 | 100% | name+unit+values | 0.55 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.6, 4, 4.4, 5.2] | AF[,4] AM[,4] MF[,4] MM[,4] | N[1887];A[1486] |  |  |  | Fasting plasma | Index | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 1201 | fp-pthint | pmol/l | pmol/l | 1198 | 304 | 98% | name+unit+values | 0 | [4.2, 6, 8.2, 10.4, 13.6, 18.8, 25.6, 37.5, 60.4] | AF[1,6.8] AM[1,6.8] | A[819] |  |  |  | Fasting plasma |  | Parathyrin.intact [Moles/volume] in Serum or Plasma --fasting |
| 1202 | fp-renin-p | mu/l | mu/l | 848 | 648 | 75% | name+unit+values | 0 | [5.6, 9.6, 14, 19.8, 28, 39, 59.4, 100, 218.4] | AF[4.4,46.1] | A[308] |  | fP-Reniini, pysty |  | Fasting plasma | Upright (standing) | Renin [Units/volume] in Plasma --fasting upright |
| 1203 | kannabis(kval) |  |  | 965 | 445 | 100% | name | 100 |  |  |  | POS 8%, NEG 86% |  |  |  |  | Cannabinoids [Presence] in Unspecified specimen |
| 1204 | ln-padsenf |  |  | 1320 | 1273 | 100% | name | 100 |  |  |  |  |  |  | Lymph node |  | Microscopic observation [Identifier] in Lymph node |
| 1205 | p-einr | inr | inr | 2709 | 90 | 100% | name+unit+values | 0 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] |  | A[844] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1206 | p-inr | inr | inr | 1170946 | 50327 | 99% | name+unit+values | 0 | [1.5, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] | AF[2,3] AM[2,3] MF[2,3] MM[2,3.5] | N[39049];A[230470];AA[45];L[107874];H[77827];HH[968] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1207 | p-inr |  |  | 10278 | 6206 | 1% | name | 100 |  | AF[2,3.5] AM[2,3] | N[126];A[1233];L[249];H[46];HH[185] | ABOVE 5%, BELOW 10% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1208 | p-inr-o |  |  | 1061 | 870 | 100% | name+values | 37.13 | [1, 1, 1.1, 1.1, 1.3, 1.6, 1.8, 2.2, 2.8] |  |  |  |  |  | Plasma | Qualitative test (also semi-quantitative) | INR in Platelet poor plasma by Coagulation assay |
| 1209 | p-tnih | ng/l | ng/l | 1972 | 1012 | 82% | name+unit+values | 0 | [4, 6, 8, 11, 16, 28, 54, 162, 1644] | AM[,57] | A[621] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 1210 | p-varainr |  |  | 8333 | 4533 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1211 | paino | kg | kg | 3076 | 459 | 99% | name+unit+values | 0 | [53.1, 60.8, 67, 72.9, 77.6, 81.9, 88.2, 94.3, 105.6] |  |  |  |  |  |  |  | Body weight |
| 1212 | painonmitt | kg | kg | 2018 | 1947 | 99% | name+unit+values | 0 | [61, 68, 73, 78, 83, 88, 94, 101, 112] |  |  |  |  |  |  |  | Body weight |
| 1213 | painonmuutoskg | kg | kg | 3004 | 383 | 100% | name+unit+values | 0 | [0.4, 0.8, 1.2, 1.4, 1.7, 2, 2.2, 2.5, 3] |  |  |  |  |  |  |  | Body weight change |
| 1214 | parainf1 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 1 [Presence] in Unspecified specimen |
| 1215 | parainf2 |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Parainfluenza virus 2 [Presence] in Unspecified specimen |
| 1216 | parainf3 |  |  | 619 | 441 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% |  |  |  |  | Parainfluenza virus 3 [Presence] in Unspecified specimen |
| 1217 | parainf4 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 [Presence] in Unspecified specimen |
| 1218 | pt-ada-ind |  |  | 626 | 455 | 100% | name+values | 2.56 | [0.3, 0.5, 0.6, 0.7, 0.9, 1, 1.2, 1.5, 2.3] |  | A[226] |  |  |  | Patient | Index | Adenosine deaminase [Ratio] |
| 1219 | pt-paino | kg | kg | 2695 | 905 | 95% | name+unit+values | 0.19 | [60.7, 67, 72, 75, 80, 83, 87, 93, 102] |  |  |  |  |  | Patient |  | Body weight |
| 1220 | pt-ttr+inr | % | % | 1974 | 196 | 76% | name+unit+values | 0 | [36, 52, 60, 68, 73, 78, 83, 91, 99] |  |  |  |  |  | Patient |  | INR time in therapeutic range |
| 1221 | pt-ttr+inr |  |  | 609 | 202 | 24% | name | 100 |  |  |  |  |  |  | Patient |  | INR time in therapeutic range |
| 1222 | pt-ureaind |  |  | 790 | 85 | 100% | name+values | 11.39 | [1.2, 1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.6, 1.6] |  |  |  |  |  | Patient |  | Hemodialysis Kt/V |
| 1223 | s-adencf |  |  | 565 | 496 | 54% | name | 92.57 |  |  | N[29] | BELOW 86% |  |  | Serum |  | Adenovirus Ab [Titer] in Serum by Complement fixation |
| 1224 | s-albind | g/l | g/l | 815 | 754 | 84% | name+unit+values | 0.12 | [34.4, 37.6, 39.4, 40.8, 42.1, 43.1, 44.1, 45.2, 47.1] |  | A[186] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 1225 | s-anca-t |  |  | 5079 | 4224 | 100% | name | 100 |  |  | N[26] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab [Presence] in Serum |
| 1226 | s-ancatut |  |  | 603 | 510 | 100% | name | 100 |  |  | N[6] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab [Presence] in Serum |
| 1227 | s-ancif |  |  | 627 | 536 | 89% | name | 100 |  |  | N[271] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence |
| 1228 | s-c-anca |  |  | 9249 | 7627 | 97% | name | 99.68 |  | AF[0,20] AM[0,20] MF[0,20] | N[75];A[35] | NEG 16%, ABOVE <1%, BELOW 38% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 1229 | s-c-ancif |  |  | 4710 | 3901 | 96% | name | 99.81 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[1608];A[13];H[7] | ABOVE <1%, BELOW 99% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum by Immunofluorescence |
| 1230 | s-evircf |  |  | 644 | 562 | 61% | name | 95.81 |  |  | N[31] | BELOW 91% |  |  | Serum |  | Enterovirus Ab [Titer] in Serum by Complement fixation |
| 1231 | s-p-anca | titre | titre | 894 | 558 | 9% | name+unit+values | 0 | [40, 40, 80, 80, 160, 160, 160, 320, 640] | AF[0,20] AM[0,20] | A[821];H[23] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum |
| 1232 | s-p-anca |  |  | 8663 | 7281 | 91% | name | 99.17 |  | AF[0,20] AM[0,20] | N[63];A[82];H[13] | NEG 15%, ABOVE <1%, BELOW 36% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum |
| 1233 | s-p-ancif | titre | titre | 1256 | 955 | 26% | name+unit+values | 0 | [20, 20, 50, 50, 50, 80, 200, 200, 320] | AF[,20] AM[,20] MF[,20] MM[,20] | N[328];A[562];H[101] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence |
| 1234 | s-p-ancif |  |  | 3652 | 3191 | 74% | name | 99.04 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[745];A[52];H[21] | ABOVE 2%, BELOW 97% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence |
| 1235 | s-pincf | titre | titre | 711 | 609 | 68% | name+unit+values | 0 | [8, 8, 8, 16, 16, 16, 32, 32, 64] |  | N[11];H[8] |  |  |  | Serum |  | Parainfluenza virus Ab [Titer] in Serum by Complement fixation |
| 1236 | sp-anal-s |  |  | 685 | 558 | 100% | name | 100 |  |  |  |  |  |  | Sperm / semen | Stimulation, stimulated | Semen analysis panel - Semen |
| 1237 | ts-padlis1 |  |  | 594 | 574 | 100% | name | 100 |  |  | N[23] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue |
| 1238 | ts-panel-l |  |  | 558 | 451 | 100% | name | 100 |  |  | N[363] |  |  |  | Tissue |  | Panel - Tissue |
| 1239 | u-annat |  |  | 2048 | 590 | 95% | name | 100 |  |  | N[2048] |  |  |  | Urine |  |  |
| 1240 | u-canna-o |  |  | 55784 | 26226 | 100% | name | 100 |  |  | N[8058];A[842] | POS 5%, NEG 91% | U -Kannabis (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cannabinoids [Presence] in Urine |
| 1241 | u-cannact |  |  | 674 | 268 | 99% | name | 100 |  |  | N[28];A[33] | POS 15%, NEG 5% | U -Kannabis, varmistus |  | Urine |  | Cannabinoids [Presence] in Urine by Confirmatory method |
| 1242 | u-inf |  |  | 51643 | 20041 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |  |
| 1243 | u-kannabis(kval) |  |  | 2227 | 1753 | 100% | name | 100 |  |  | N[1361];A[8] | POS 3%, NEG 91% |  |  | Urine |  | Cannabinoids [Presence] in Urine |
| 1244 | u-kreintp | mmol/l | mmol/l | 913 | 606 | 98% | name+unit+values | 0 | [2.4, 3.3, 4, 4.9, 5.9, 6.9, 8.3, 10.3, 13.5] | AF[2.7,19] | N[443];A[42];L[138];H[56] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 1245 | u-manip |  |  | 1799 | 447 | 100% | name | 100 |  |  | N[28] |  |  |  | Urine |  | Adulterants [Presence] in Urine |

