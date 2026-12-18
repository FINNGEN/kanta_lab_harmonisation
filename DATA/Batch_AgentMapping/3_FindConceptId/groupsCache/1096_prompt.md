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
Here is group 1096.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3021322 | Cryoglobulin [Presence] in Serum | LOINC | TRUE |  | 1.000 | 96,950 |
| 3024193 | Cryoglobulin [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 4,188,400 |
| 3005322 | IgE [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 6,386,470 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,866,830 |
| 3028026 | IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,325,670 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 705,000 |
| 3004269 | Kappa light chains [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 3,360 |
| 3035082 | Kappa light chains [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 170,960 |
| 3002067 | Lambda light chains [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 3,060 |
| 3006969 | Lambda light chains [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 27,060 |
| 3036535 | Thyroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 473,520 |
| 21491868 | Cryoglobulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 1.000 | 10,370 |
| 3043544 | IgE [Presence] in Serum | LOINC | TRUE |  | 1.000 | 40,510 |
| 3047185 | IgG [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 0 |
| 1091621 | Kappa light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.986 | 0 |
| 3047169 | Lambda light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 745,680 |
| 3004640 | Lambda light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 184,340 |
| 3019812 | Kappa light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 189,920 |
| 3025035 | Cryoglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.976 | 0 |
| 3017831 | Lambda light chains [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.971 | 12,920 |
| 3004677 | Kappa light chains [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.971 | 13,080 |
| 3016135 | IgD [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.970 | 13,240 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.970 | 651,890 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.970 | 325,930 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.966 | 0 |
| 3028490 | Cryoglobulin [Mass/volume] in Blood | LOINC | TRUE |  | 0.965 | 0 |
| 40758969 | Cryoglobulin.IgG [Presence] in Serum | LOINC | TRUE |  | 0.961 | 0 |
| 21493214 | Lambda light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.960 | 37,830 |
| 21493213 | Kappa light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.959 | 3,420 |
| 3036727 | Kappa light chains.free [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.959 | 5,020 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.958 | 12,450,240 |
| 3034597 | Kappa light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.952 | 53,540 |
| 3008143 | IgG [Presence] in Serum | LOINC | TRUE |  | 0.950 | 1,210 |
| 3042829 | Cryoglobulin.IgG [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.950 | 1,200 |
| 3037010 | Lambda light chains.free [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.948 | 10,590 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.947 | 6,660 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.944 | 5,787,200 |
| 42529219 | IgE [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.944 | 158,440 |
| 648652 | Kappa light chains [Measurement] in Urine | LOINC | FALSE |  | 0.942 | 0 |
| 21492876 | Cryoglobulin.IgM [Presence] in Serum | LOINC | TRUE |  | 0.939 | 0 |
| 3046475 | Kappa light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.939 | 1,000 |
| 36304449 | IgA, IgA1 and IgA2 panel - Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 648002 | Kappa light chains [Measurement] in Serum | LOINC | FALSE |  | 0.937 | 0 |
| 3037043 | Lambda light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.937 | 76,090 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 0 |
| 3051636 | IgG [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3017855 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.932 | 111,330 |
| 3040323 | Lambda light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.931 | 0 |
| 646723 | Lambda light chains [Measurement] in Urine | LOINC | FALSE |  | 0.930 | 0 |
| 21493397 | A IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3045710 | Cryoglobulin.IgM [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.928 | 1,170 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 46234776 | IgM [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.927 | 0 |
| 3007446 | Thyroglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.927 | 0 |
| 37208995 | Cryoglobulin presence in serum | SNOMED | TRUE |  | 0.927 | 0 |
| 21492875 | Cryoglobulin.IgA [Presence] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 3038045 | IgG [Mass/volume] in Urine by Immunoassay | LOINC | TRUE | mg/L | 0.926 | 0 |
| 3039686 | IgE Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.925 | 5,030 |
| 21493399 | B IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.925 | 0 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.924 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 0 |
| 44816758 | IgM.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.923 | 1,930 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 3032480 | Kappa light chains/Lambda light chains [Mass Ratio] in 24 hour Urine | LOINC | TRUE | 1 | 0.921 | 0 |
| 3016604 | IgE [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.920 | 334,980 |
| 46234775 | IgG [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.918 | 0 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.918 | 2,270 |
| 646666 | Lambda light chains [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 37160008 | Kappa light chain/lambda light chain mass concentration ratio in serum | SNOMED | TRUE |  | 0.918 | 0 |
| 37172908 | Kappa free light chains mass concentration in serum | SNOMED | TRUE |  | 0.915 | 0 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.914 | 0 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.914 | 0 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 2,350 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.913 | 0 |
| 1761631 | Thyroglobulin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.912 | 0 |
| 42869914 | Cryoglobulin [Presence] in Serum by Hypotonic dilution | LOINC | TRUE |  | 0.912 | 0 |
| 3047175 | Kappa light chains/Lambda light chains [Mass Ratio] in Urine | LOINC | TRUE | 1 | 0.912 | 26,160 |
| 3045685 | Cryoglobulin.IgA [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 1,170 |
| 3046340 | Immune complex IgE [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 28,190 |
| 3048569 | Kappa light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.910 | 0 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 9,720 |
| 40760888 | Immunoglobulin light chains.free panel - Serum | LOINC | TRUE |  | 0.907 | 39,850 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.907 | 0 |
| 40759510 | Sole IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.907 | 0 |
| 3053300 | Lambda light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.906 | 0 |
| 37172759 | Kappa free light chains mass concentration in urine | SNOMED | TRUE |  | 0.905 | 0 |
| 3000279 | Paper IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.904 | 32,790 |
| 3037452 | IgG [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.904 | 0 |
| 37173526 | Cryoglobulin mass concentration in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 647948 | Kappa light chains.free [Measurement] in Urine | LOINC | FALSE |  | 0.903 | 0 |
| 46235426 | IgG [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.903 | 0 |
| 646715 | IgG [Measurement] in Urine | LOINC | FALSE |  | 0.902 | 0 |
| 40759365 | Dates IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3050117 | Kappa light chains [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.901 | 0 |
| 40759807 | IgD [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.901 | 2,270 |
| 3053022 | Lambda light chains [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.901 | 0 |
| 44816759 | IgM.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.900 | 1,940 |
| 3045582 | Kappa light chains [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.900 | 0 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.899 | 3,390 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 6,330 |
| 3008815 | Elder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 0 |
| 3001234 | IgE [Moles/volume] in Serum | LOINC | TRUE |  | 0.897 | 10,570 |
| 645702 | IgE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.895 | 0 |
| 3024139 | IgG subclass 3 [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.895 | 119,340 |
| 37168109 | Thyroglobulin mass concentration in serum | SNOMED | TRUE |  | 0.895 | 0 |
| 40759044 | IgG [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.894 | 0 |
| 3050039 | IgG subclass panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.893 | 2,760 |
| 40759242 | IgA [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.893 | 0 |
| 3021479 | IgA [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.893 | 14,020 |
| 46234773 | IgE [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3042702 | Immunoglobulin light chains [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.892 | 0 |
| 40758968 | Cryoglobulin.IgG.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.890 | 0 |
| 3028192 | IgG subclass 2 [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.890 | 119,360 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3000841 | IgE [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.888 | 0 |
| 3024980 | IgG subclass 4 [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.888 | 133,420 |
| 40758970 | Cryoglobulin.IgM.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3047220 | Lambda light chains [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.886 | 0 |
| 44816755 | IgG.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.886 | 2,280 |
| 3036328 | Cryoglobulin.IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 40759023 | IgA [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.885 | 75,210 |
| 646532 | Cryoglobulin [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 37173136 | Lambda free light chains mass concentration in urine | SNOMED | TRUE |  | 0.885 | 0 |
| 3027135 | IgG subclass 1 [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.885 | 120,460 |
| 40759881 | Oligoclonal Bands IgG [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 0 |
| 37169162 | Thyroglobulin mass concentration in plasma | SNOMED | TRUE |  | 0.884 | 0 |
| 3045865 | IgA IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 0 |
| 645975 | Lambda light chains.free [Measurement] in Urine | LOINC | FALSE |  | 0.883 | 0 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 29,680 |
| 646158 | Fig IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.882 | 0 |
| 3047387 | IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 485,610 |
| 3048864 | Kappa light chains.free/Albumin in Serum and CSF | LOINC | TRUE | 1 | 0.880 | 0 |
| 1091698 | Immunoglobulin light chains.free panel - Serum or Plasma | LOINC | TRUE |  | 0.879 | 0 |
| 3016365 | IgD.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 0 |
| 37172973 | Lambda free light chains mass concentration in serum | SNOMED | TRUE |  | 0.878 | 0 |
| 3006031 | Cryoglobulin [Presence] in Serum by 4 hour cold incubation | LOINC | TRUE |  | 0.878 | 0 |
| 40759244 | IgM [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.877 | 0 |
| 3051607 | IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.875 | 0 |
| 3050996 | IgG and IgG subclass panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.875 | 0 |
| 21492159 | IGH gene rearrangements [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.875 | 2,410 |
| 649081 | IgD [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 44816754 | IgG.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 2,450 |
| 40759531 | Vanilla IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3025467 | IgA.secretory [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 37208784 | IgA (immunoglobulin A) mass concentration in serum | SNOMED | TRUE |  | 0.872 | 0 |
| 3015390 | IgG [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.872 | 10,800 |
| 40763460 | Sole IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.871 | 0 |
| 3044169 | IgA Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.871 | 1,000 |
| 3049500 | Kappa light chains/Lambda light chains [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.870 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3041192 | Cryoglobulin.IgG [Mass/volume] in Serum by Cold incubation | LOINC | TRUE | g/L | 0.869 | 0 |
| 40759585 | Sage IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3018810 | IgG.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.865 | 1,936,440 |
| 3038887 | Thyroglobulin [Mass/volume] in Tissue fine needle aspirate | LOINC | TRUE | ug/L | 0.865 | 1,720 |
| 37208788 | IgM (immunoglobulin M) mass concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3045714 | Immune complex.IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 0 |
| 21493862 | Immunoglobulin light chains.free panel - Serum by Nephelometry | LOINC | TRUE |  | 0.863 | 0 |
| 3031696 | IgD [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.863 | 0 |
| 37208786 | IgG (immunoglobulin G) mass concentration in serum | SNOMED | TRUE |  | 0.863 | 0 |
| 40759459 | Orange IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.863 | 0 |
| 3035472 | Albumin/Protein.total in Serum or Plasma | LOINC | TRUE | % | 0.862 | 2,091,870 |
| 646947 | IgE [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 3016475 | IgM [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.862 | 149,740 |
| 3048484 | Oligoclonal bands [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 1,720 |
| 3022077 | Beta globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.861 | 417,520 |
| 40759576 | Gelatin IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.861 | 0 |
| 4027681 | Cerebrospinal fluid IgG ratio and IgG index | SNOMED | TRUE |  | 0.860 | 0 |
| 3024516 | IgM.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.860 | 0 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 1,417,220 |
| 36031650 | Thyroglobulin [Mass/volume] in Serum or Plasma by Immunoassay --post thyroglobulin antibody neutralization | LOINC | TRUE | ug/L | 0.859 | 0 |
| 37208769 | Globulin mass concentration in serum | SNOMED | TRUE |  | 0.858 | 0 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.857 | 0 |
| 3042976 | IgA IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.857 | 0 |
| 3026658 | IgG.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.855 | 0 |
| 3027970 | Globulin [Mass/volume] in Serum by calculation | LOINC | TRUE | g/L | 0.855 | 82,530,300 |
| 1617493 | Conalbumin IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.854 | 0 |
| 3016991 | Thyroxine (T4) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.853 | 7,550,590 |
| 40759562 | Latex IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.852 | 0 |
| 3019781 | Globulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.850 | 9,140 |
| 3045975 | IgA [Presence] in Serum | LOINC | TRUE |  | 0.850 | 4,580 |
| 3046862 | IgG/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.849 | 0 |
| 3047350 | Kappa light chains.free [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.848 | 0 |
| 3022011 | Globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.846 | 70,590 |
| 3015759 | IgM [Presence] in Serum | LOINC | TRUE |  | 0.846 | 0 |
| 3045431 | Immune complex.IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.845 | 0 |
| 3008613 | IgG [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.844 | 4,040 |
| 40759025 | IgE.monoclonal [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.842 | 0 |
| 1259904 | Immunoglobulins and heavy-light chain panel - Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 40760776 | Oligoclonal Bands IgG [Presence] in Serum or Plasma by Isoelectric focusing | LOINC | TRUE |  | 0.837 | 0 |
| 36031555 | Immunoglobulin light chains.free panel - Urine | LOINC | TRUE |  | 0.837 | 0 |
| 40759754 | Thyroglobulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 7,580 |
| 3025180 | Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.835 | 401,930 |
| 3015964 | IgM [Mass/volume] in Urine by Immunoassay | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.830 | 99,000 |
| 3005006 | IgA subclass 2 [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.830 | 6,750 |
| 3007798 | IgG/Albumin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.828 | 28,440 |
| 648592 | Complement C3+C4+ C1q Ab.IgG panel - Serum or Plasma | LOINC | FALSE |  | 0.826 | 0 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3008257 | IgM.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.824 | 0 |
| 1091483 | SP100 and GP210 Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 40758524 | Phospholipid IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.823 | 7,260 |
| 3025246 | Cytomegalovirus IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 3034046 | IgD [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.822 | 0 |
| 3044358 | IgD [Presence] in Serum | LOINC | TRUE |  | 0.822 | 21,030 |
| 3043176 | Beta globulin+Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.822 | 0 |
| 43055420 | Beta globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.822 | 49,490 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.821 | 99,000 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 37170755 | IgG antibody subclass 3 mass concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 3017024 | Kappa light chains [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.816 | 0 |
| 3050740 | Protein fractions.oligoclonal bands.intrathecal [Presence] in Serum and CSF | LOINC | TRUE |  | 0.812 | 2,050 |
| 40760777 | Oligoclonal Bands IgM [Presence] in Serum or Plasma by Isoelectric focusing | LOINC | TRUE |  | 0.812 | 0 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.812 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.810 | 2,600 |
| 3002182 | Oligoclonal bands [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.809 | 9,520 |
| 44816671 | Immunoglobulin light chains and heavy chains panel - Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3027785 | IgA.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.805 | 0 |
| 3044070 | Beta 2 globulin+Gamma globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.805 | 0 |
| 43055416 | Gamma globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.805 | 49,490 |
| 3007368 | IgG [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.802 | 25,880 |
| 3033455 | IgG in CSF/IgG in serum | LOINC | TRUE | 1 | 0.802 | 1,500 |
| 21492166 | IGH gene rearrangements [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.801 | 0 |
| 1175452 | Monoclonal gammopathy panel - Serum or Plasma | LOINC | TRUE |  | 0.796 | 0 |
| 44787052 | MICA IgG panel - Serum | LOINC | TRUE |  | 0.794 | 0 |
| 3003304 | Beta globulin/Protein.total in Body fluid by Electrophoresis | LOINC | TRUE | % | 0.794 | 196,090 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.794 | 7,310 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.788 | 76,920 |
| 37174509 | IgG antibody/albumin mass concentration ratio in CSF | SNOMED | TRUE |  | 0.787 | 0 |
| 4098560 | Immunoglobulin G subclass measurement | SNOMED | TRUE |  | 0.782 | 5,090 |
| 35976995 | IGH gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.781 | 0 |
| 3020222 | IgG clearance/Albumin clearance [Ratio] in Serum and CSF | LOINC | TRUE |  | 0.779 | 15,800 |
| 40758424 | Protein electrophoresis and Immunoglobulins panel - Serum | LOINC | TRUE |  | 0.775 | 0 |
| 3000911 | Albumin/Globulin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.771 | 0 |
| 3017962 | TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.768 | 7,120 |
| 3016782 | Immunoelectrophoresis panel - Serum | LOINC | TRUE |  | 0.765 | 76,720 |
| 3012487 | Cardiolipin IgG and IgM panel - Serum | LOINC | TRUE |  | 0.765 | 11,570 |
| 21492770 | IgM clearance/Albumin clearance [Ratio] in Serum and CSF | LOINC | TRUE | 1 | 0.763 | 0 |
| 3046513 | Cardiolipin IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.761 | 26,040 |
| 3011615 | MYC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 3041582 | Gamma globulin/Beta globulin [Mass Ratio] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE |  | 0.760 | 0 |
| 4060130 | Immunoglobulin G subclass, G4 measurement | SNOMED | TRUE |  | 0.759 | 19,350 |
| 3052861 | Borrelia burgdorferi IgG Ab index [Units/volume] in Serum and CSF | LOINC | TRUE | 10*3.[arb'U]/L | 0.758 | 5,040 |
| 3031197 | HC gene rearrangements [Presence] in Cerebral spinal fluid by Molecular genetics method | LOINC | TRUE |  | 0.757 | 0 |
| 648406 | IGH mutation status [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | FALSE |  | 0.755 | 0 |
| 4209157 | Immunoglobulin G subclass, G2 measurement | SNOMED | TRUE |  | 0.752 | 9,790 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.748 | 2,390 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4240 | -igg |  |  | 313 | 259 | 100% | name+values | 63.9 | [1, 1, 1, 1, 1, 1, 2, 3, 3] |  |  | NEG 60% |  |  |  |  | IgG [Presence] in Serum or Plasma |
| 4241 | -immunoglobuliini,alaluokkag1 | g/l | g/l | 111 | 62 | 100% | name+unit+values | 0 | [3.96, 4.52, 5.09, 5.71, 6.06, 6.34, 7.23, 8.19, 9.69] |  | A[41] |  |  |  |  |  | IgG1 [Mass/volume] in Serum or Plasma |
| 4242 | -immunoglobuliini,alaluokkag2 | g/l | g/l | 112 | 62 | 100% | name+unit+values | 0 | [1.84, 2.21, 2.63, 2.76, 2.89, 3.16, 3.46, 3.91, 4.46] |  | A[6] |  |  |  |  |  | IgG2 [Mass/volume] in Serum or Plasma |
| 4243 | -immunoglobuliinig |  |  | 141 | 117 | 100% | name | 54.61 |  |  |  | NEG 54% |  |  |  |  | IgG [Presence] in Serum or Plasma |
| 4244 | cu-igg |  |  | 137 | 99 | 66% | name | 100 |  |  | A[8] | BELOW 9% | cU-Immunoglobuliini G keräysvirtsasta |  | Collected urine |  | IgG [Mass/volume] in Urine |
| 4245 | du-iglck | g | g | 149 | 101 | 6% | name+unit+values | 0 | [0.012, 0.018, 0.026, 0.039, 0.069, 0.12, 0.203, 0.326, 1.235] | AF[0,0.01] AM[0,0.01] | A[112];H[29] |  | dU-Immunoglobuliini, kevyet ketjut, Kappa |  | 24-hour urine |  | Kappa light chains [Mass/time] in 24 hour Urine |
| 4246 | du-iglck | mg | mg | 500 | 221 | 21% | name+unit+values | 0 | [17, 22, 29, 39, 52, 81, 182, 492, 1334] |  | N[27] |  | dU-Immunoglobuliini, kevyet ketjut, Kappa |  | 24-hour urine |  | Kappa light chains [Mass/time] in 24 hour Urine |
| 4247 | du-iglck |  |  | 1773 | 565 | 73% | name+values | 83.47 | [0.017, 0.025, 0.03, 0.04, 0.053, 0.079, 0.132, 0.258, 0.989] |  | N[16];A[617] | BELOW 39% | dU-Immunoglobuliini, kevyet ketjut, Kappa |  | 24-hour urine |  | Kappa light chains [Mass/time] in 24 hour Urine |
| 4248 | du-iglcl | g | g | 116 | 80 | 5% | name+unit+values | 0 | [0.007, 0.013, 0.02, 0.036, 0.049, 0.076, 0.113, 0.25, 0.829] | AF[0,0] AM[0,0] | A[81];H[27] |  | dU-Immunoglobuliini, kevyet ketjut, Lambda |  | 24-hour urine |  | Lambda light chains [Mass/time] in 24 hour Urine |
| 4249 | du-iglcl | mg | mg | 375 | 139 | 16% | name+unit+values | 0 | [10, 15, 22, 36, 69, 136, 294, 673, 1232] |  | N[13] |  | dU-Immunoglobuliini, kevyet ketjut, Lambda |  | 24-hour urine |  | Lambda light chains [Mass/time] in 24 hour Urine |
| 4250 | du-iglcl |  |  | 1921 | 649 | 80% | name+values | 90.63 | [0.009, 0.014, 0.021, 0.028, 0.036, 0.051, 0.067, 0.107, 0.484] |  | N[28];A[645] | BELOW 48% | dU-Immunoglobuliini, kevyet ketjut, Lambda |  | 24-hour urine |  | Lambda light chains [Mass/time] in 24 hour Urine |
| 4251 | globuliini | % | % | 151 | 148 | 19% | name+unit+values | 0 | [43, 60, 70, 74, 77, 80, 82, 84, 87] |  |  |  |  |  |  |  | Globulin/Protein.total in Serum or Plasma |
| 4252 | globuliini | mg/l | mg/l | 488 | 155 | 62% | name+unit+values | 0 | [18, 31, 49, 69, 96, 148, 223, 482, 943] |  |  |  |  |  |  |  | Globulin [Mass/volume] in Serum or Plasma |
| 4253 | globuliini |  |  | 143 | 59 | 18% | name | 100 |  |  |  |  |  |  |  |  | Globulin [Mass/volume] in Serum or Plasma |
| 4254 | iga | g/l | g/l | 156 | 140 | 100% | name+unit+values | 0 | [1.12, 1.42, 1.71, 1.94, 2.1, 2.33, 2.66, 3, 3.85] |  | A[10] |  |  | Immunoglobuliini A |  |  | IgA [Mass/volume] in Serum or Plasma |
| 4255 | immunoglobuliini,kevyetketjut,kappa-lambda-suhde,osatutk. |  |  | 204 | 54 | 100% | name | 1.96 |  |  | A[8];H[93] |  |  |  |  |  | Kappa light chains/Lambda light chains [Ratio] in Serum or Plasma |
| 4256 | immunoglobuliini,kevyetketjut,vapaat,seerumi |  |  | 229 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  | Kappa and Lambda light chains.free panel - Serum |
| 4257 | immunoglobuliinia | g/l | g/l | 358 | 354 | 98% | name+unit+values | 0 | [1.08, 1.36, 1.67, 1.87, 2.16, 2.4, 2.83, 3.26, 3.98] | AF[0.52,4.02] AM[0.88,4.84] | N[331] |  |  |  |  |  | IgA [Mass/volume] in Serum or Plasma |
| 4258 | immunoglobuliinia,gjam,plasma |  |  | 217 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgA and IgG and IgM panel - Serum or Plasma |
| 4259 | immunoglobuliinie,perusseulonta,seerumista |  |  | 170 | 168 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgE [Presence] in Serum |
| 4260 | immunoglobuliinie,plasma | u/ml | u/ml | 233 | 211 | 97% | name+unit+values | 0 | [6, 13, 20, 30, 48, 65, 103, 185, 385] |  | A[71] |  |  |  |  |  | IgE [Units/volume] in Serum or Plasma |
| 4261 | immunoglobuliinig | g/l | g/l | 244 | 211 | 97% | name+unit+values | 0 | [6.42, 7.93, 8.71, 9.44, 10.3, 11.1, 11.96, 13.1, 15.76] | AF[6.77,15] AM[6.77,15] | N[52];L[7];H[9] |  |  |  |  |  | IgG [Mass/volume] in Serum or Plasma |
| 4262 | immunoglobuliinig,alaluokat |  |  | 116 | 65 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgG subclasses panel - Serum or Plasma |
| 4263 | immunoglobuliinim,plasma | g/l | g/l | 251 | 215 | 96% | name+unit+values | 0 | [0.42, 0.57, 0.72, 0.87, 1, 1.17, 1.46, 2.01, 4.57] |  | A[64] |  |  |  |  |  | IgM [Mass/volume] in Serum or Plasma |
| 4264 | li-igg-ind | osuus | ratio | 3723 | 3481 | 77% | name+unit+values | 0 | [0.41, 0.45, 0.47, 0.49, 0.51, 0.54, 0.58, 0.67, 0.96] | AF[0.2,0.6] AM[,0.6] | N[439];A[708];L[29];H[199] |  | Li-Immunoglobuliini G, indeksi |  | Cerebrospinal fluid | Index | IgG index [Ratio] in Serum and Cerebral spinal fluid |
| 4265 | li-igg-ind | index | ratio | 111 | 108 | 2% | name+unit+values | 0 | [0.4, 0.43, 0.45, 0.47, 0.48, 0.5, 0.54, 0.64, 0.93] |  | N[10];A[14];H[6] |  | Li-Immunoglobuliini G, indeksi |  | Cerebrospinal fluid | Index | IgG index [Ratio] in Serum and Cerebral spinal fluid |
| 4266 | li-igg-ind |  |  | 866 | 759 | 18% | name | 100 |  |  | N[15];A[18] |  | Li-Immunoglobuliini G, indeksi |  | Cerebrospinal fluid | Index | IgG index [Ratio] in Serum and Cerebral spinal fluid |
| 4267 | li-iglck-i |  |  | 122 | 118 | 100% | name | 61.48 |  |  |  |  | Li-Immunoglobuliini, kevytketjut, Kappa-indeksi |  | Cerebrospinal fluid |  | Kappa light chains.free index [Ratio] in Serum and Cerebral spinal fluid |
| 4268 | p-ige | u/ml | u/ml | 6133 | 4642 | 94% | name+unit+values | 0.34 | [6.2, 12.1, 21, 34, 51, 82, 136, 241, 618] | AF[0,100] AM[0,100] MF[0,100] MM[0,100] | N[740];A[1337];H[838] |  | P -Immunoglobuliini E |  | Plasma |  | IgE [Units/volume] in Serum or Plasma |
| 4269 | p-ige |  |  | 404 | 367 | 6% | name+values | 34.65 | [6, 12.8, 23, 31, 40.3, 70, 112, 182, 303] | AF[0,100] AM[0,100] | N[185];A[32];H[57] | BELOW 25% | P -Immunoglobuliini E |  | Plasma |  | IgE [Units/volume] in Serum or Plasma |
| 4270 | p-igg | g/l | g/l | 84759 | 28258 | 100% | name+unit+values | 0 | [5.1, 6.6, 7.8, 8.8, 9.7, 10.7, 11.8, 13.4, 16.6] | AF[6.8,15] AM[6.8,15] MF[6.8,15] MM[6.8,15] | N[17307];A[18306];L[6657];H[4000] |  | P -Immunoglobuliini G |  | Plasma |  | IgG [Mass/volume] in Serum or Plasma |
| 4271 | p-igg |  |  | 396 | 298 | 0% | name | 100 |  | AF[6.8,15] AM[6.8,15] | A[97];L[28] | BELOW 30% | P -Immunoglobuliini G |  | Plasma |  | IgG [Mass/volume] in Serum or Plasma |
| 4272 | p-immunoglobuliinia | g/l | g/l | 313 | 269 | 90% | name+unit+values | 0 | [1.1, 1.39, 1.67, 1.92, 2.2, 2.49, 2.88, 3.22, 3.85] | AF[0.52,4.02] | N[8];A[38] |  |  |  | Plasma |  | IgA [Mass/volume] in Serum or Plasma |
| 4273 | p-immunoglobuliinim | g/l | g/l | 378 | 285 | 96% | name+unit+values | 0 | [0.29, 0.5, 0.69, 0.83, 0.97, 1.11, 1.4, 1.84, 3.22] |  | A[100] |  |  |  | Plasma |  | IgM [Mass/volume] in Serum or Plasma |
| 4274 | p-kryog-o |  |  | 421 | 371 | 100% | name | 100 |  |  | N[24] | POS 7%, NEG 91% | P -Kryoglobuliini (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Cryoglobulin [Presence] in Serum or Plasma |
| 4275 | s-igd | mg/l | mg/l | 197 | 111 | 33% | name+unit+values | 3.05 | [13, 17.9, 21, 27, 38, 54, 79, 164, 391] |  | N[22];A[31] |  | S -Immunoglobuliini D |  | Serum |  | IgD [Mass/volume] in Serum or Plasma |
| 4276 | s-igd |  |  | 372 | 285 | 62% | name | 91.13 |  |  | N[88];A[10] | BELOW 79% | S -Immunoglobuliini D |  | Serum |  | IgD [Mass/volume] in Serum or Plasma |
| 4277 | s-ige-ss |  |  | 120 | 118 | 56% | name | 100 |  |  | N[6] | BELOW 85% | S -Immunoglobuliini E, suunnattu seulonta |  | Serum | Targeted screening | IgE [Units/volume] in Serum |
| 4278 | s-igg-oc | g/l | g/l | 999 | 936 | 82% | name+unit+values | 0 | [6.9, 7.8, 8.5, 9.2, 9.8, 10.3, 11, 11.8, 13.3] |  |  |  |  | Immunoglobuliini G, oligoklonaalinen | Serum | Oligoclonal | IgG [Mass/volume] in Serum |
| 4279 | s-igg-oc |  |  | 220 | 212 | 18% | name | 75 |  |  |  |  |  | Immunoglobuliini G, oligoklonaalinen | Serum | Oligoclonal | IgG.oligoclonal [Presence] in Serum |
| 4280 | s-igg4 | g/l | g/l | 13137 | 8248 | 98% | name+unit+values | 0 | [0.11, 0.21, 0.317, 0.44, 0.583, 0.786, 1.07, 1.58, 2.72] | AF[0.08,1.4] AM[0.08,1.4] | N[3168];A[2248];L[277];H[966] |  | S -Immunoglobuliini G, alaluokka 4 |  | Serum |  | IgG4 [Mass/volume] in Serum |
| 4281 | s-igg4 |  |  | 319 | 256 | 2% | name | 100 |  | AF[0.08,1.4] AM[0.08,1.4] | A[153];L[77] | ABOVE 3%, BELOW 82% | S -Immunoglobuliini G, alaluokka 4 |  | Serum |  | IgG4 [Mass/volume] in Serum |
| 4282 | s-immunoglobuliini,alaluokkag3 | g/l | g/l | 111 | 62 | 100% | name+unit+values | 0 | [0.13, 0.15, 0.18, 0.22, 0.25, 0.3, 0.33, 0.38, 0.43] |  | A[6] |  |  |  | Serum |  | IgG3 [Mass/volume] in Serum |
| 4283 | s-immunoglobuliini,kev.ketjut,vapaat,kappa | mg/l | mg/l | 319 | 174 | 91% | name+unit+values | 0 | [7.8, 11.7, 16.2, 20.1, 27.6, 36.3, 45.1, 58.3, 80.4] |  | A[196] |  |  |  | Serum |  | Kappa light chains.free [Mass/volume] in Serum |
| 4284 | s-immunoglobuliini,kev.ketjut,vapaat,lambda | mg/l | mg/l | 325 | 174 | 93% | name+unit+values | 0 | [5.8, 14.3, 20.2, 29.7, 36.6, 44.5, 62.9, 99.5, 433] |  | A[253] |  |  |  | Serum |  | Lambda light chains.free [Mass/volume] in Serum |
| 4285 | s-immunoglobuliini,kev.ketjutvap.kappa/lambda | ratio | ratio | 381 | 203 | 92% | name+unit+values | 0 | [0.04, 0.48, 0.66, 0.76, 0.87, 0.96, 1.06, 1.54, 6.24] |  | A[114];H[20] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 4286 | s-immunoglobuliini,kevyetketjut,k | mg/l | mg/l | 124 | 50 | 100% | name+unit | 0 |  |  | H[86] |  |  |  | Serum |  | Kappa light chains [Mass/volume] in Serum |
| 4287 | s-immunoglobuliini,kevyetketjut,k/l |  |  | 124 | 50 | 100% | name | 0 |  |  | H[49] |  |  |  | Serum |  | Kappa light chains/Lambda light chains [Ratio] in Serum |
| 4288 | s-immunoglobuliini,kevyetketjut,l | mg/l | mg/l | 124 | 50 | 100% | name+unit | 0 |  |  | L[14];H[51] |  |  |  | Serum |  | Lambda light chains [Mass/volume] in Serum |
| 4289 | s-immunoglobuliini,kevyetketjut,vapaat,kappa- | ratio | ratio | 292 | 54 | 100% | name+unit | 0 |  |  | A[194] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 4290 | s-immunoglobuliini,kevyetketjut,vapaat,seerumista |  |  | 137 | 118 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Kappa and Lambda light chains.free panel - Serum |
| 4291 | s-immunoglobuliini-g,summa | g/l | g/l | 112 | 62 | 100% | name+unit+values | 0 | [6.49, 8.15, 9.38, 9.87, 10.36, 11.09, 12.48, 13.47, 19.71] |  |  |  |  |  | Serum |  | IgG [Mass/volume] in Serum |
| 4292 | s-immunoglobuliinia | g/l | g/l | 454 | 444 | 100% | name+unit+values | 0 | [1.14, 1.36, 1.6, 1.79, 1.96, 2.19, 2.42, 2.7, 3.33] | AF[0.52,4.02] AM[0.88,4.84] | N[414];A[16] |  |  |  | Serum |  | IgA [Mass/volume] in Serum |
| 4293 | s-immunoglobuliinig,alaluokat |  |  | 174 | 148 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | IgG subclasses panel - Serum |
| 4294 | s-immunoglobuliinig,alaluokka1 | g/l | g/l | 255 | 196 | 100% | name+unit+values | 0 | [4.02, 4.6, 5.4, 5.98, 6.5, 7.14, 7.6, 8.64, 10.1] |  | A[70] |  |  |  | Serum |  | IgG1 [Mass/volume] in Serum |
| 4295 | s-immunoglobuliinig,alaluokka2 | g/l | g/l | 253 | 194 | 100% | name+unit+values | 0 | [1.46, 1.86, 2.2, 2.5, 2.74, 2.99, 3.48, 4.21, 5.17] |  | A[43] |  |  |  | Serum |  | IgG2 [Mass/volume] in Serum |
| 4296 | s-immunoglobuliinig,alaluokka3 | g/l | g/l | 252 | 195 | 100% | name+unit+values | 0 | [0.16, 0.19, 0.23, 0.27, 0.33, 0.38, 0.46, 0.57, 0.79] |  | A[40] |  |  |  | Serum |  | IgG3 [Mass/volume] in Serum |
| 4297 | s-immunoglobuliinig,alaluokka4 | g/l | g/l | 380 | 301 | 98% | name+unit+values | 0 | [0.1, 0.216, 0.34, 0.46, 0.61, 0.79, 1.1, 1.73, 2.71] |  | A[98] |  |  |  | Serum |  | IgG4 [Mass/volume] in Serum |
| 4298 | s-immunoglobuliinig4 | g/l | g/l | 112 | 62 | 100% | name+unit+values | 0 | [0.127, 0.206, 0.352, 0.451, 0.547, 1.12, 1.37, 1.79, 3.83] |  | A[21] |  |  |  | Serum |  | IgG4 [Mass/volume] in Serum |
| 4299 | s-immunoglobuliinit,kevyetketjut,vapaat,seerumista |  |  | 145 | 47 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Kappa and Lambda light chains.free panel - Serum |
| 4300 | s-immunoglobuliiti,kappa/lamdasuhdeseerumista |  |  | 145 | 47 | 100% | name | 2.07 |  |  | A[90] |  |  |  | Serum |  | Kappa light chains/Lambda light chains [Ratio] in Serum |
| 4301 | s-kryog | g/l | g/l | 284 | 190 | 14% | name+unit+values | 38.03 | [0.03, 0.07, 0.1, 0.14, 0.25, 0.42, 0.75, 1.1, 2.9] |  | N[49] |  | S -Kryoglobuliini |  | Serum |  | Cryoglobulin [Mass/volume] in Serum |
| 4302 | s-kryog |  |  | 1797 | 1593 | 86% | name | 100 |  |  | N[438] | NEG 95% | S -Kryoglobuliini |  | Serum |  | Cryoglobulin [Presence] in Serum |
| 4303 | s-tyreoglobuliini | ug/l | ug/l | 341 | 161 | 45% | name+unit+values | 0.59 | [0.1, 0.2, 0.4, 0.7, 1.1, 2, 6, 14, 48.7] | AF[,111] | N[12];A[53] |  |  |  | Serum |  | Thyroglobulin [Mass/volume] in Serum |
| 4304 | s-tyreoglobuliini |  |  | 418 | 177 | 55% | name | 100 |  | AF[,111] | N[38];A[28] | BELOW 63% |  |  | Serum |  | Thyroglobulin [Mass/volume] in Serum |
| 4305 | ts-igh-d |  |  | 238 | 214 | 100% | name | 100 |  |  | N[43] |  | Ts-Immunoglobuliinigeenit; Ts -Immunoglobuliinin raskaan ketjun geenin uudelleenjärjestymä |  | Tissue | DNA test | IGH gene rearrangement [Presence] in Tissue by Molecular genetics method |
| 4306 | tyreoglobuliini | ug/l | ug/l | 101 | 28 | 40% | name+unit | 0 |  |  |  |  |  |  |  |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4307 | tyreoglobuliini |  |  | 150 | 49 | 60% | name | 100 |  |  |  | BELOW 83% |  |  |  |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 4308 | u-iglck |  |  | 130 | 107 | 62% | name | 80 |  |  |  | BELOW 68% | U-Immunoglobuliini, kevyet ketjut, Kappa |  | Urine |  | Kappa light chains [Mass/volume] in Urine |
| 4309 | u-iglcl |  |  | 106 | 85 | 53% | name | 100 |  |  |  | BELOW 89% | U-Immunoglobuliini, kevyet ketjut, Lambda |  | Urine |  | Lambda light chains [Mass/volume] in Urine |

