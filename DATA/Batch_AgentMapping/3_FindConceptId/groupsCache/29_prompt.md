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
Here is group 29.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 53,260 |
| 3008105 | Epstein Barr virus capsid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 867,410 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3016650 | Hepatitis A virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 637,090 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 11,539,260 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 723,080 |
| 3003867 | Hepatitis E virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 3,790 |
| 3002222 | Hepatitis E virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,580 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,461,530 |
| 3034719 | Porphobilinogen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.986 | 0 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.975 | 0 |
| 3006585 | Epstein Barr virus capsid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 823,320 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 0.970 | 13,563,770 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.965 | 17,610 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.959 | 254,950 |
| 3029795 | Epstein Barr virus capsid Ab [Presence] in Serum | LOINC | TRUE |  | 0.959 | 0 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.958 | 676,320 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.956 | 2,860 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.955 | 6,811,540 |
| 3019209 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.954 | 29,500 |
| 3029023 | Hepatitis E virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.954 | 1,850 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.952 | 150,100 |
| 3006922 | Hepatitis E virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 0 |
| 3008075 | Hepatitis C virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.951 | 765,570 |
| 3035456 | Hepatitis A virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 1,345,810 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,099,370 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,576,950 |
| 3040400 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.946 | 2,200 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.946 | 0 |
| 3012732 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 0 |
| 3003974 | HIV 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 133,950 |
| 3006631 | Hepatitis A virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 505,620 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.939 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 16,821,960 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.934 | 0 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 36304328 | Hepatitis E virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 3019231 | Epstein Barr virus capsid IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.931 | 32,010 |
| 3013327 | Hepatitis A virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 847,290 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 1,444,800 |
| 3009672 | Porphobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.929 | 0 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 69,100 |
| 3015451 | Hepatitis C virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 20,130 |
| 3038554 | Epstein Barr virus capsid IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.926 | 9,520 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 2,521,900 |
| 3048929 | Epstein Barr virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 72,210 |
| 3050934 | HIV 1+Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.923 | 332,110 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.922 | 602,210 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 1,447,250 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.918 | 604,090 |
| 3021849 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 31,380 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 127,870 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 0 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 40762029 | Hepatitis E virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.911 | 0 |
| 3040257 | Hepatitis A virus Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 0 |
| 4077657 | Porphobilinogen in urine - finding | SNOMED | TRUE |  | 0.910 | 0 |
| 3039319 | Hepatitis A virus IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 256,030 |
| 40768325 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.908 | 36,640 |
| 3040363 | Hepatitis A virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.907 | 35,720 |
| 3030141 | Hepatitis C virus RNA panel (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.906 | 13,080 |
| 3040890 | HIV 1 p24 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.906 | 1,020 |
| 646215 | Hepatitis A virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 36660550 | Hepatitis B virus surface Ag [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.904 | 0 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 0 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.901 | 110,020 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3002302 | Hepatitis C virus Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.900 | 261,620 |
| 3006735 | Hepatitis A virus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 648393 | HIV 1+2 Ab+HIV1 p24 Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.899 | 0 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.899 | 648,660 |
| 3039218 | Hepatitis A virus Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.897 | 67,970 |
| 43055007 | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.897 | 13,340 |
| 3003980 | Hepatitis C virus 5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.897 | 0 |
| 3039401 | Hepatitis C virus RNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 36659788 | Hepatitis C virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 29,280 |
| 3965717 | Hepatitis E virus IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.894 | 0 |
| 649586 | Hepatitis B virus surface Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.893 | 24,450 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 1,970,780 |
| 46234931 | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3966021 | Hepatitis E virus IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.893 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3044442 | Hepatitis C virus c100p+5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.891 | 0 |
| 1175245 | Hepatitis E virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3018447 | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*6.[iU]/L | 0.890 | 2,322,600 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 42528658 | Hepatitis C virus genotype 3 [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 645629 | Porphobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.882 | 0 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.881 | 0 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 3,411,940 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.874 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.872 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 37169005 | Porphobilinogen molar concentration in urine | SNOMED | TRUE |  | 0.868 | 0 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.859 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 37169875 | Porphobilinogen molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.855 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.852 | 0 |
| 21492332 | Hepatitis C virus core Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.849 | 0 |
| 3017750 | Porphobilinogen [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.848 | 2,060 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.844 | 6,280 |
| 40758989 | Choriogonadotropin.beta subunit [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.840 | 12,870 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.839 | 0 |
| 3046071 | Choriogonadotropin.intact+Beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.838 | 977,420 |
| 37020905 | Hepatitis B virus core Ab and surface and little e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3002395 | Porphobilinogen [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.835 | 4,200 |
| 3015021 | Porphobilinogen [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.829 | 0 |
| 3020207 | Porphobilinogen [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.819 | 0 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.811 | 7,868,940 |
| 3044592 | Porphobilinogen [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.811 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1369 | -covidjt |  |  | 396 | 390 | 100% | name | 100 |  |  | N[41] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 1370 | -hcgbsuh | % | % | 349 | 86 | 13% | name+unit+values | 0 | [2, 3.5, 5.1, 7.3, 10.1, 13.7, 18, 34.3, 53.8] |  | N[105] |  |  |  |  |  | Choriogonadotropin.beta subunit/Choriogonadotropin.total [Ratio] in Serum or Plasma |
| 1371 | -hcgbsuh |  |  | 2317 | 410 | 87% | name | 100 |  |  | N[841] |  |  |  |  |  | Choriogonadotropin.beta subunit/Choriogonadotropin.total [Ratio] in Serum or Plasma |
| 1372 | b-hemat |  |  | 382 | 77 | 100% | name | 100 |  |  | N[42] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 1373 | hbsag-o/ko |  |  | 156 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 1374 | hbsag-o/lä |  |  | 130 | 117 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 1375 | hcvab-o/ko |  |  | 157 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 1376 | hcvab-o/lä |  |  | 108 | 100 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 1377 | hgb | g/l | g/l | 3107 | 564 | 100% | name+unit+values | 0 | [114, 122, 128, 131, 135, 139, 144, 148, 155] | AF[117,155] AM[134,167] | A[723] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1378 | hivagab/ko |  |  | 159 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  | HIV 1+2 Ab + HIV 1 p24 Ag [Presence] in Serum or Plasma |
| 1379 | hivagab/lä |  |  | 132 | 119 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | HIV 1+2 Ab + HIV 1 p24 Ag [Presence] in Serum or Plasma |
| 1380 | p-hcvnhjt |  |  | 899 | 672 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Plasma |  | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection |
| 1381 | pgb |  |  | 350 | 68 | 100% | name | 100 |  |  |  | POS 6%, NEG 94% |  |  |  |  | Porphobilinogen [Presence] in Urine |
| 1382 | s-ebvabmo |  |  | 433 | 399 | 100% | name | 100 |  |  | A[59] | POS 14%, NEG 78% |  |  | Serum |  | Epstein Barr virus capsid IgM Ab [Presence] in Serum |
| 1383 | s-havtot |  |  | 3887 | 3646 | 100% | name | 100 |  |  | N[1394];A[417] | POS 57%, NEG 43% |  |  | Serum |  | Hepatitis A virus Ab [Presence] in Serum |
| 1384 | s-hbvtut |  |  | 509 | 449 | 100% | name | 100 |  |  |  | NEG 39% |  |  | Serum |  | Hepatitis B virus panel - Serum |
| 1385 | s-hcg-b/d | ug/l | ug/l | 205 | 199 | 81% | name+unit+values | 0 | [6.98, 9.24, 12.19, 13.99, 16.62, 19.82, 23.52, 27.81, 38.22] |  | N[75] |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 1386 | s-hcgbsuh |  |  | 101 | 38 | 92% | name | 100 |  |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit/Choriogonadotropin.total [Ratio] in Serum or Plasma |
| 1387 | s-hcgbv | ug/l | ug/l | 3404 | 2622 | 82% | name+unit+values | 0.06 | [23, 32.8, 41.4, 49.1, 58, 68, 80, 99, 128.4] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 1388 | s-hcgbv |  |  | 762 | 708 | 18% | name+values | 9.32 | [26.5, 34.6, 42.5, 49.7, 57.7, 66, 79.4, 95.3, 122] |  |  | BELOW 1% |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 1389 | s-hcgbv/d | ug/l | ug/l | 19832 | 12675 | 99% | name+unit+values | 0 | [22.5, 30.9, 38.3, 45.8, 54.3, 64.3, 76.9, 93.3, 124] |  | N[4634] |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 1390 | s-hcgbv/d |  |  | 125 | 119 | 1% | name | 100 |  |  | N[19] | BELOW 20% |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 1391 | s-hcgbvtr | ug/l | ug/l | 1332 | 1081 | 100% | name+unit+values | 0 | [21, 30, 39, 47, 57, 69, 83, 102, 134] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 1392 | s-hcvabjt |  |  | 124 | 112 | 100% | name | 100 |  |  | A[14] | POS 13% |  |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum |
| 1393 | s-hcvagab |  |  | 2974 | 2471 | 100% | name | 100 |  |  | N[8];A[8] | POS 3%, NEG 95% |  |  | Serum |  | Hepatitis C virus Ag + Ab [Presence] in Serum |
| 1394 | s-hevabg |  |  | 3728 | 3469 | 99% | name | 99.28 |  |  | N[834];A[33] | POS 9%, NEG 87% |  |  | Serum |  | Hepatitis E virus IgG Ab [Presence] in Serum |
| 1395 | s-hevabm |  |  | 3741 | 3482 | 100% | name | 99.79 |  |  | N[822];A[27] | POS 2%, NEG 93%, BELOW <1% |  |  | Serum |  | Hepatitis E virus IgM Ab [Presence] in Serum |
| 1396 | s-hivab+tod |  |  | 172 | 128 | 100% | name | 100 |  |  | N[87] | NEG 100% |  |  | Serum |  | HIV 1+2 Ab [Presence] in Serum |
| 1397 | s-hivagabt |  |  | 683 | 514 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HIV 1+2 Ab + HIV 1 p24 Ag [Presence] in Serum or Plasma |
| 1398 | u-pgb |  |  | 144 | 11 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Porphobilinogen in Urine |

