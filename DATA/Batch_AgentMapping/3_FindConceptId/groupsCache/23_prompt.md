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
Here is group 23.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3052318 | Alpha-1-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3013201 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 409,800 |
| 3021322 | Cryoglobulin [Presence] in Serum | LOINC | TRUE |  | 1.000 | 96,950 |
| 3012336 | Haptoglobin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 605,260 |
| 3006217 | Methemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 1.000 | 4,375,210 |
| 3007930 | Methemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 785,300 |
| 3024889 | Methemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 1.000 | 331,590 |
| 3005895 | Myoglobin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 972,310 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 1.000 | 682,180 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 1.000 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 1.000 | 3,100,570 |
| 3036535 | Thyroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 473,520 |
| 3024193 | Cryoglobulin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.974 | 0 |
| 40758969 | Cryoglobulin.IgG [Presence] in Serum | LOINC | TRUE |  | 0.961 | 0 |
| 3052615 | Alpha-1-Microglobulin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.958 | 0 |
| 1988513 | Alpha-1-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.949 | 0 |
| 3025412 | Methemoglobin/Hemoglobin.total in Red Blood Cells | LOINC | TRUE | % | 0.945 | 0 |
| 42529195 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.942 | 13,620 |
| 21492876 | Cryoglobulin.IgM [Presence] in Serum | LOINC | TRUE |  | 0.939 | 0 |
| 3024966 | Hemoglobin.gastrointestinal [Mass/mass] in Stool | LOINC | TRUE | /10*9 | 0.939 | 192,270 |
| 46237005 | Alpha-1-Microglobulin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.938 | 0 |
| 3006278 | Deoxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.932 | 81,480 |
| 3004839 | Deoxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.928 | 555,650 |
| 3007446 | Thyroglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.927 | 0 |
| 37208995 | Cryoglobulin presence in serum | SNOMED | TRUE |  | 0.927 | 0 |
| 21492875 | Cryoglobulin.IgA [Presence] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 46234769 | Beta-2-Microglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.925 | 0 |
| 40760006 | Myoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.924 | 0 |
| 42529223 | Myoglobin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3043000 | Haptoglobin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.921 | 33,980 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.920 | 126,150 |
| 3049125 | Alpha-1-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3025543 | Methemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.916 | 4,740 |
| 646324 | Alpha-1-Microglobulin [Measurement] in Urine | LOINC | FALSE |  | 0.916 | 0 |
| 3018081 | Beta-2-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.913 | 142,840 |
| 42869914 | Cryoglobulin [Presence] in Serum by Hypotonic dilution | LOINC | TRUE |  | 0.912 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.909 | 0 |
| 3031282 | Methemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.908 | 2,840 |
| 1616557 | Methemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.908 | 0 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3048467 | Beta-2-Microglobulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.907 | 0 |
| 648835 | Beta-2-Microglobulin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.907 | 0 |
| 42868683 | Haptoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.906 | 8,270 |
| 1761631 | Thyroglobulin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.905 | 0 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 42869637 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.899 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3009759 | Haptoglobin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 3,400 |
| 647588 | Myoglobin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.898 | 0 |
| 3051245 | Myoglobin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.898 | 9,000 |
| 42529193 | Beta-2-Microglobulin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3025890 | Beta-2-Microglobulin [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.896 | 2,190 |
| 3016703 | Haptoglobin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.892 | 0 |
| 42869634 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.892 | 0 |
| 43054992 | Methemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.891 | 0 |
| 40758968 | Cryoglobulin.IgG.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.890 | 0 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 646803 | Haptoglobin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 43054993 | Methemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.888 | 0 |
| 40758970 | Cryoglobulin.IgM.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3051409 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.886 | 0 |
| 37169162 | Thyroglobulin mass concentration in plasma | SNOMED | TRUE |  | 0.884 | 0 |
| 37171080 | Myoglobin mass concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 37168109 | Thyroglobulin mass concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3005166 | Alpha 1 globulin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.883 | 55,930 |
| 3006919 | Alpha-2-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.883 | 0 |
| 42869591 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE |  | 0.882 | 12,030 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 29,680 |
| 40757487 | Beta-2-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.882 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 42869594 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.880 | 5,200 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.879 | 0 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 0.878 | 29,550 |
| 3006031 | Cryoglobulin [Presence] in Serum by 4 hour cold incubation | LOINC | TRUE |  | 0.878 | 0 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.878 | 1,080,290 |
| 3011066 | Myoglobin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.878 | 42,840 |
| 36306084 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.876 | 0 |
| 42869638 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE | % | 0.874 | 0 |
| 1616573 | Alpha-2-Macroglobulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.874 | 0 |
| 40759063 | Methemoglobin/Hemoglobin.total in Cord blood | LOINC | TRUE | % | 0.871 | 0 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 1617410 | Deoxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.865 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3022023 | Deoxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.864 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 37163394 | Haptoglobin mass concentration in serum | SNOMED | TRUE |  | 0.861 | 0 |
| 37169096 | Haptoglobin mass concentration in plasma | SNOMED | TRUE |  | 0.860 | 0 |
| 1988702 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.859 | 0 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 1,417,220 |
| 1469947 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --1st specimen | LOINC | TRUE | ug/L | 0.859 | 0 |
| 36031650 | Thyroglobulin [Mass/volume] in Serum or Plasma by Immunoassay --post thyroglobulin antibody neutralization | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42869636 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.855 | 0 |
| 3006346 | Myoglobin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 132,490 |
| 3016991 | Thyroxine (T4) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.853 | 7,550,590 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 42869635 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3038887 | Thyroglobulin [Mass/volume] in Tissue fine needle aspirate | LOINC | TRUE | ug/L | 0.851 | 1,720 |
| 646927 | Hemoglobin [Measurement] in Stool from gastrointestinal | LOINC | FALSE |  | 0.850 | 0 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.848 | 328,480 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.846 | 3,919,530 |
| 3040752 | Haptoglobin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 8,010 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.844 | 0 |
| 36305091 | Oxyhemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3000173 | Oxyhemoglobin/Hemoglobin.total (8 hour minimum) in Arterial blood | LOINC | TRUE |  | 0.844 | 0 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.842 | 4,826,990 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.841 | 2,218,670 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.840 | 107,300,520 |
| 42869592 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.840 | 0 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.839 | 104,540 |
| 1470053 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --2nd specimen | LOINC | TRUE | ug/L | 0.839 | 0 |
| 3020837 | Myoglobin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.837 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 3001257 | Free Hemoglobin [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.836 | 1,036,190 |
| 1469504 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --3rd specimen | LOINC | TRUE | ug/L | 0.836 | 0 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.836 | 0 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.833 | 32,190 |
| 3038170 | Oxyhemoglobin/Hemoglobin.total (8 hour maximum) in Arterial blood | LOINC | TRUE |  | 0.832 | 110,050 |
| 36303940 | Free Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.832 | 0 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.831 | 1,070 |
| 40761554 | Hemoglobin.gastrointestinal.lower [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.830 | 389,550 |
| 3011689 | Deoxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.829 | 336,840 |
| 3007998 | Deoxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.828 | 0 |
| 42869609 | Deoxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.827 | 0 |
| 1616855 | Fractional oxyhemoglobin in Central venous blood | LOINC | TRUE | % | 0.819 | 0 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.817 | 242,730 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.815 | 3,880,820 |
| 42869595 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.814 | 149,840 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 42869593 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.813 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.804 | 11,360,700 |
| 1469805 | Hemoglobin-haptoglobin complex [Mass/volume] in Stool | LOINC | TRUE | ug/L | 0.802 | 0 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 4095045 | Capillary oxygen saturation measurement | SNOMED | TRUE |  | 0.801 | 7,127,730 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.796 | 124,890 |
| 37017020 | Central venous oxygenation saturation | SNOMED | TRUE |  | 0.793 | 0 |
| 3039986 | Oxygen saturation Calculated from oxygen partial pressure in Capillary blood | LOINC | TRUE | % | 0.793 | 544,030 |
| 37171097 | Myoglobin mass concentration in urine | SNOMED | TRUE |  | 0.792 | 0 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.790 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.788 | 55,160 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.786 | 682,270 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.784 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.783 | 855,820 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.781 | 37,940 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 3028671 | Hemopexin [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.776 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.771 | 0 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.753 | 8,500,280 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 919 | ab-happikyllästeisyys(hemoglobiini),eitilattava | % | % | 11655 | 2802 | 100% | name+unit+values | 0 | [94.1, 96.2, 97.1, 98, 98.7, 99, 99, 99.8, 100] | AF[94,98] AM[94,98] | N[1482];A[5159];L[325];H[1785] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 920 | ab-hb | g/l | g/l | 329964 | 31049 | 97% | name+unit+values | 0 | [87, 94, 99, 104, 109, 116, 122, 130, 140] | AF[117,155] AM[134,167] MF[116,154] MM[116,154] | N[64637];A[6488];L[200019];H[1805] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 921 | ab-hb |  |  | 9323 | 2128 | 3% | name | 99.84 |  | AF[117,155] AM[134,167] | N[75] | BELOW <1% |  | Hemoglobiini; Hemoglobiini, kokonais | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 922 | ab-hb-met | % | % | 319219 | 29708 | 100% | name+unit+values | 0 | [0.1, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1] | AF[0,2] AM[0,2] MF[0,2] MM[0,2] | N[261576];A[41];L[6542];H[1085] |  |  | Methemoglobiini | Arterial blood |  | Methemoglobin/Hemoglobin.total in Arterial blood |
| 923 | ab-hb-met |  |  | 561 | 431 | 0% | name+values | 82.71 | [-1, -0.6, -0.3, -0.1, 0.1, 0.2, 0.3, 0.4, 0.9] | AF[0,1.5] AM[0,2] | N[41];A[26] | BELOW 13% |  | Methemoglobiini | Arterial blood |  | Methemoglobin/Hemoglobin.total in Arterial blood |
| 924 | ab-hbo2 | % | % | 323634 | 30441 | 100% | name+unit+values | 0 | [90.7, 93, 94, 95, 95.5, 96, 97, 97, 98] | AF[94,98] AM[94,98] MF[94,98] MM[94,98] | N[163379];A[6366];L[78133];H[25017] |  | aB-Oksihemoglobiini |  | Arterial blood |  | Oxyhemoglobin/Hemoglobin.total in Arterial blood |
| 925 | ab-hbo2sat | % | % | 126419 | 27477 | 92% | name+unit+values | 0 | [92, 94.7, 96, 97, 97.7, 98.2, 98.8, 99.2, 99.6] | AF[95,98.5] AM[95,98] MF[97,100] MM[94,98] | N[2188];A[60961];L[6117];H[81];HH[205] |  | aB-Happikyllästeisyys (hemoglobiini) |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 926 | ab-hbo2sat |  |  | 10975 | 3238 | 8% | name+values | 98.03 | [79.8, 88, 91.4, 93.5, 94.4, 95.3, 96.6, 98, 99] | AF[91.9,98.5] AM[91.9,98.5] MM[91.9,98.5] | N[12];A[5507];L[66] | ABOVE 9% | aB-Happikyllästeisyys (hemoglobiini) |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 927 | ab-hemoglobiini | g/l | g/l | 13076 | 3504 | 100% | name+unit+values | 0 | [88, 95, 102, 108, 114, 121, 127, 134, 144] | AF[117,155] AM[134,167] | N[1306];A[4113];L[2575];H[77] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 928 | ab-methemoglobiini | % | % | 5709 | 2666 | 97% | name+unit+values | 0 | [0.2, 0.4, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] | AF[0,1] AM[0,1] | N[2886];A[250];H[14] |  |  |  | Arterial blood |  | Methemoglobin/Hemoglobin.total in Arterial blood |
| 929 | b-hb | e9/l | e9/l | 1228 | 686 | 0% | name+unit+values | 0 | [106, 114, 121, 126, 132, 136, 141, 146, 152] |  | N[793] |  | B -Hemoglobiini |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 930 | b-hb | g/l | g/l | 11790216 | 477115 | 99% | name+unit+values | 0.02 | [99, 111, 119, 125, 131, 135, 140, 145, 152] | AF[117,155] AM[134,167] MF[116,154] MM[116,154] | N[2081934];A[2983161];AA[181];L[1425414];LL[25924];H[107624] |  | B -Hemoglobiini |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 931 | b-hb |  |  | 95871 | 43925 | 1% | name | 100 |  | AF[117,155] AM[134,167] MF[117,155] MM[130,161] | N[2584];A[24002];AA[16];L[302];H[20] |  | B -Hemoglobiini |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 932 | b-hb-met | % | % | 83981 | 17246 | 90% | name+unit+values | 0 | [0.4, 0.6, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.5] | AF[,3] AM[,3] MF[,2] MM[,2] | N[3490];A[706];H[24] |  | B -Methemoglobiini |  | Blood |  | Methemoglobin/Hemoglobin.total in Blood |
| 933 | b-hb-met |  |  | 9025 | 2256 | 10% | name+values | 98.98 | [-0.9, -0.4, -0.3, -0.2, -0.1, -0.1, -0.1, 0.5, 0.8] | AF[,3] AM[,3] MM[,3] | A[22] |  | B -Methemoglobiini |  | Blood |  | Methemoglobin/Hemoglobin.total in Blood |
| 934 | b-hemoglobiini | g/l | g/l | 298093 | 74632 | 100% | name+unit+values | 0 | [103, 114, 122, 128, 132, 137, 141, 146, 153] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | N[89287];A[82782];L[18249];LL[31];H[2278] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 935 | b-hemoglobiini |  |  | 829 | 693 | 0% | name | 100 |  | AF[117,155] AM[134,167] | N[100];A[16] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 936 | cb-hb | g/l | g/l | 16463 | 6313 | 87% | name+unit+values | 0 | [97, 107, 115, 121, 128, 134, 140, 147, 157] | AF[125,160] MF[114,145] | N[128];A[141];L[16] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 937 | cb-hb |  |  | 2547 | 2040 | 13% | name | 100 |  |  | N[18] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 938 | cb-hbo2sat | % | % | 30431 | 9811 | 96% | name+unit+values | 0 | [81.5, 86, 88.7, 90.4, 92, 93, 94.2, 95.3, 96.6] | AF[95,100] AM[95,100] MF[95,98] MM[95,98] | N[1190];A[15044];L[7260] |  | cB-Happikyllästeisyys (hemoglobiini) |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 939 | cb-hbo2sat |  |  | 1426 | 1072 | 4% | name+values | 80.08 | [81, 86, 88.6, 90.4, 91.9, 93, 94, 94.6, 95.7] | AF[95,100] AM[95,100] MF[95,100] MM[95,100] | N[20];A[155];L[102] |  | cB-Happikyllästeisyys (hemoglobiini) |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 940 | cu-a1miglo | ug/min | ug/min | 1437 | 498 | 38% | name+unit+values | 0 | [9, 13, 17, 22, 28, 35, 45, 62, 90] | AF[0,7] AM[0,7] | N[12];A[1187];H[170] |  | cU-Alfa-1-mikroglobuliini |  | Collected urine |  | Alpha-1-microglobulin [Mass/time] in Urine |
| 941 | cu-a1miglo |  |  | 2310 | 666 | 62% | name | 100 |  |  | N[12];A[231];H[28] | BELOW 11% | cU-Alfa-1-mikroglobuliini |  | Collected urine |  | Alpha-1-microglobulin [Mass/time] in Urine |
| 942 | happikyllästeisyys(hemoglobiini),laskimoveri | % | % | 3123 | 1590 | 93% | name+unit+values | 0 | [25.7, 34.3, 41.9, 49, 56.5, 63.2, 70.9, 78.8, 88.3] | AF[65,80] AM[65,80] | A[2532] |  |  |  |  |  | Oxygen saturation in Venous blood |
| 943 | hb |  |  | 969 | 702 | 98% | name+values | 0.62 | [102, 112, 120, 125, 129, 134, 138, 143, 149] |  |  |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Blood |
| 944 | hemoglobiini | g/l | g/l | 1399 | 1069 | 95% | name+unit+values | 0 | [122, 128, 133, 136, 139, 142, 145, 148, 154] | AF[117,155] AM[134,167] | N[1196];A[203] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 945 | hoitajienhemoglobiini-a1c |  |  | 605 | 320 | 83% | name+values | 0 | [46, 50, 53, 56, 58, 61, 65, 70, 78] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 946 | methemoglobiini,veri | % | % | 8243 | 4095 | 95% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2] | AF[,2] AM[,2] MF[,2] MM[,2] | N[298];A[89] |  |  |  |  |  | Methemoglobin/Hemoglobin.total in Blood |
| 947 | p-haptog | g/l | g/l | 21792 | 13387 | 87% | name+unit+values | 0 | [0.43, 0.71, 0.93, 1.13, 1.34, 1.56, 1.81, 2.15, 2.67] | AF[0.29,2] AM[0.29,2] MF[0.29,2] MM[0.29,2] | N[7607];A[2586];L[940];H[3042] |  |  | Haptoglobiini | Plasma |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 948 | p-haptog |  |  | 3246 | 1323 | 13% | name | 100 |  | AF[0.29,2] AM[0.29,2] MM[0.29,2] | A[1271];L[1611];H[286] | ABOVE 10%, BELOW 88% |  | Haptoglobiini | Plasma |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 949 | p-haptoglobiini | g/l | g/l | 3202 | 2485 | 87% | name+unit+values | 0 | [0.5, 0.8, 1, 1.2, 1.4, 1.65, 1.9, 2.3, 2.9] | AF[0.3,2] AM[0.3,2] | N[1449];A[893];L[7];H[91] |  |  |  | Plasma |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 950 | p-hb | mg/l | mg/l | 8610 | 1572 | 91% | name+unit+values | 0.12 | [31, 39, 46, 53, 60, 69, 80, 96, 133] | AF[,50] AM[,50] MF[,50] MM[,50] | N[867];A[3808];H[1657] |  | P -Hemoglobiini |  | Plasma |  | Hemoglobin [Mass/volume] in Plasma |
| 951 | p-hb |  |  | 857 | 678 | 9% | name+values | 53.91 | [58, 89, 111, 124, 133, 140, 148, 153, 159] | AF[10,50] AM[10,50] | N[82];A[63];H[16];HH[10] | BELOW 4% | P -Hemoglobiini |  | Plasma |  | Hemoglobin [Mass/volume] in Plasma |
| 952 | p-myogl | ug/l | ug/l | 36693 | 16044 | 95% | name+unit+values | 0.22 | [35, 48, 66, 93, 135, 212, 362, 694, 1848] | AF[0,50] AM[0,70] MF[0,50] MM[0,70] | N[3255];A[18090];L[64];H[8232] |  | P -Myoglobiini |  | Plasma |  | Myoglobin [Mass/volume] in Serum or Plasma |
| 953 | p-myogl |  |  | 1989 | 1432 | 5% | name+values | 63 | [34, 45, 58, 79, 106, 141, 214, 359, 929] | AF[25,58] AM[28,72] MF[,58] MM[,70] | N[55];A[725];L[71];H[163] | ABOVE 3%, BELOW 44% | P -Myoglobiini |  | Plasma |  | Myoglobin [Mass/volume] in Serum or Plasma |
| 954 | p-myoglobiini | ug/l | ug/l | 760 | 468 | 97% | name+unit+values | 0 | [38, 52, 70, 105, 151, 264, 478, 989, 2086] |  | A[587] |  |  |  | Plasma |  | Myoglobin [Mass/volume] in Serum or Plasma |
| 955 | s-b2miglo | mg/l | mg/l | 6171 | 3523 | 94% | name+unit+values | 0.02 | [1.6, 1.8, 2.1, 2.3, 2.6, 3, 3.5, 4.4, 6.5] | AF[0.8,2.2] AM[0.8,2.2] | N[528];A[2617];H[1005] |  | S -Beeta-2-mikroglobuliini |  | Serum |  | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma |
| 956 | s-haptog | g/l | g/l | 12218 | 7873 | 87% | name+unit+values | 0.67 | [0.48, 0.71, 0.93, 1.12, 1.32, 1.55, 1.8, 2.16, 2.7] | AF[0.3,2] AM[0.29,2] MF[0.3,2] | N[590];A[3282];L[46];H[188] |  | S -Haptoglobiini |  | Serum |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 957 | s-haptog |  |  | 1766 | 838 | 13% | name | 100 |  | AF[0.29,2] AM[0.29,2] | A[1446];L[114] | ABOVE 3%, BELOW 84% | S -Haptoglobiini |  | Serum |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 958 | s-kryog |  |  | 1797 | 1593 | 86% | name | 100 |  |  | N[438] | NEG 95% | S -Kryoglobuliini |  | Serum |  | Cryoglobulin [Presence] in Serum |
| 959 | s-kryog-o |  |  | 1690 | 1550 | 100% | name | 100 |  | AF[0,0] | N[114];A[17] | POS 2%, NEG 93% | S -Kryoglobuliini (kval) |  | Serum | Qualitative test (also semi-quantitative) | Cryoglobulin [Presence] in Serum |
| 960 | s-myogl | ug/l | ug/l | 583 | 318 | 94% | name+unit+values | 0 | [43, 57, 76, 108, 175, 318, 677, 1617, 5510] | AF[19,55] AM[23,65] | A[371];H[12];HH[69] |  | S -Myoglobiini |  | Serum |  | Myoglobin [Mass/volume] in Serum or Plasma |
| 961 | s-tygl | ug/l | ug/l | 9453 | 1812 | 48% | name+unit+values | 2.59 | [0.3, 0.4, 0.7, 1.1, 1.9, 3.4, 7.2, 18, 75.7] | AF[0,55] AM[0,55] MF[,55] | N[2373];A[793];L[82];H[348] |  | S -Tyreoglobuliini |  | Serum |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 962 | s-tygl |  |  | 10238 | 1923 | 52% | name+values | 97.53 | [0.2, 0.3, 0.4, 0.6, 1.4, 2.3, 4.6, 13.4, 45.4] | AF[0,55] AM[0,55] | N[3069];A[140];L[19];H[13] | ABOVE <1%, BELOW 92% | S -Tyreoglobuliini |  | Serum |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 963 | u-a1miglo | mg/l | mg/l | 1822 | 688 | 76% | name+unit+values | 0.49 | [6.9, 9.1, 11.4, 14.7, 18.9, 25.2, 33.6, 45.5, 69.8] | AF[0,8] AM[0,8] | N[57];A[114];H[270] |  | U -Alfa-1-mikroglobuliini, kertavirtsa |  | Urine |  | Alpha-1-microglobulin [Mass/volume] in Urine |
| 964 | u-a1miglo |  |  | 587 | 314 | 24% | name | 100 |  |  | N[69] | BELOW 72% | U -Alfa-1-mikroglobuliini, kertavirtsa |  | Urine |  | Alpha-1-microglobulin [Mass/volume] in Urine |
| 965 | ulosteenhemoglobiini |  |  | 1281 | 950 | 93% | name | 100 |  |  | N[1252];H[14] | ABOVE 2%, BELOW 90% |  |  |  |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool |
| 966 | vb-happikyllästeisyys(hemoglobiini) | % | % | 1633 | 875 | 100% | name+unit+values | 0 | [23, 32, 40, 48.3, 57, 65, 72, 80, 87] | AF[65,80] AM[65,80] | N[18];L[87];H[29] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |
| 967 | vb-hb | g/l | g/l | 65623 | 18443 | 96% | name+unit+values | 0 | [89, 96, 103, 109, 116, 124, 133, 141, 152] | AF[117,155] AM[134,167] MF[116,154] MM[116,154] | N[11704];A[10466];L[22081];H[1472] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 968 | vb-hb |  |  | 2888 | 1181 | 4% | name+values | 96.05 | [113, 121, 129, 132, 135, 139, 143, 146, 154] | AF[117,155] AM[134,167] | N[19];A[30] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 969 | vb-hb-met | % | % | 66702 | 21355 | 99% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1] | AF[0,2] AM[0,2] MF[0,2] MM[0,2] | N[35134];A[36];L[357];H[91] |  |  | Methemoglobiini | Venous blood |  | Methemoglobin/Hemoglobin.total in Venous blood |
| 970 | vb-hbo2 | % | % | 36606 | 10881 | 100% | name+unit+values | 0 | [41, 54, 61, 66, 70, 74, 79, 86, 94] | AF[64,80] AM[64,80] MF[64,80] MM[64,80] | N[12702];A[429];L[12820];H[9891] |  | vB-Oksihemoglobiini |  | Venous blood |  | Oxyhemoglobin/Hemoglobin.total in Venous blood |
| 971 | vb-hbo2sat | % | % | 80099 | 23883 | 98% | name+unit+values | 0 | [27.2, 36.6, 45, 53, 60.5, 67.6, 74.6, 81.9, 89.6] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[2450];A[48423];L[7561];H[2773] |  | vB-Happikyllästeisyys (hemoglobiini) |  | Venous blood |  | Oxygen saturation in Venous blood |
| 972 | vb-hbo2sat |  |  | 1578 | 1267 | 2% | name+values | 89.67 | [32.9, 45, 52.3, 64.1, 70, 74.9, 80.8, 87.3, 92.5] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[26];A[80];L[16];H[13] |  | vB-Happikyllästeisyys (hemoglobiini) |  | Venous blood |  | Oxygen saturation in Venous blood |
| 973 | vb-hemoglobiini | g/l | g/l | 2782 | 988 | 98% | name+unit+values | 0 | [89, 97, 103, 109, 115, 121, 129, 139, 150] | AM[134,167] | N[407];A[611];L[717];H[46] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 974 | vb-methemoglobiini | % | % | 17874 | 6409 | 99% | name+unit+values | 0.01 | [0.3, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 0.9, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[9942];A[877] |  |  |  | Venous blood |  | Methemoglobin/Hemoglobin.total in Venous blood |
| 975 | zb-hbo2sat | % | % | 4476 | 606 | 80% | name+unit+values | 0 | [58, 62.5, 65.8, 68.4, 71, 73.4, 76.1, 79.3, 84] | AF[70,80] AM[70,80] | A[2667] |  |  | Happikyllästeisyys (hemoglobiini) | Central blood |  | Oxygen saturation in Central venous blood |
| 976 | zb-hbo2sat |  |  | 1107 | 148 | 20% | name | 100 |  |  | A[41] | ABOVE 4% |  | Happikyllästeisyys (hemoglobiini) | Central blood |  | Oxygen saturation in Central venous blood |

