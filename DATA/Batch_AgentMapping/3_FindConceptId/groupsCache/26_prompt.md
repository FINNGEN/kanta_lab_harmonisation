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
Here is group 26.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40771025 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 340,880 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 534,400 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,788,950 |
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,588,590 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,563,770 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 11,539,260 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 705,000 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 1.000 | 28,990,570 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 1.000 | 682,320 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,817,960 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,832,210 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 544,310 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 2,453,870 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 544,340 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 118,510 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 1091621 | Kappa light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.986 | 0 |
| 3047169 | Lambda light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 745,680 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.971 | 146,190 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.970 | 651,890 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.966 | 0 |
| 21493214 | Lambda light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.960 | 37,830 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.959 | 254,950 |
| 21493213 | Kappa light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.959 | 3,420 |
| 40759756 | Mi-2 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 2,521,900 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 3,411,940 |
| 40765040 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.949 | 12,297,920 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.947 | 6,660 |
| 3051659 | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.944 | 0 |
| 3024390 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 14,300 |
| 3019812 | Kappa light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.941 | 189,920 |
| 1092020 | Mi-2 Ab [Units/volume] in Serum Qualitative | LOINC | TRUE |  | 0.941 | 0 |
| 42529188 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 3042118 | Hepatitis B virus core IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 86,640 |
| 3043974 | Hepatitis B virus core IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 1469740 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3036282 | Hepatitis B virus core Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 2,115,360 |
| 43054969 | NPM1 gene c.956dupTCTG transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.928 | 0 |
| 3013637 | Mi-2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 15,100 |
| 43054968 | NPM1 gene c.960insCATG transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.926 | 0 |
| 43054970 | NPM1 gene c.960insCCTG transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.925 | 0 |
| 3034597 | Kappa light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.924 | 53,540 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.922 | 5,099,370 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 0 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.918 | 5,576,950 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 3004640 | Lambda light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 184,340 |
| 647101 | Mi-2 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 646074 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 0 |
| 37172908 | Kappa free light chains mass concentration in serum | SNOMED | TRUE |  | 0.915 | 0 |
| 3037043 | Lambda light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.915 | 76,090 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.914 | 229,070 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.914 | 15,852,820 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.912 | 0 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 24,450 |
| 3048569 | Kappa light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.910 | 0 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.910 | 12,020 |
| 3046475 | Kappa light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.910 | 1,000 |
| 3024474 | Albumin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.910 | 109,580 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 1,970,780 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.909 | 7,525,580 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.908 | 325,930 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 3053300 | Lambda light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.906 | 0 |
| 648002 | Kappa light chains [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.905 | 6,720,790 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.905 | 228,640 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.904 | 32,790 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3002302 | Hepatitis C virus Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.900 | 261,620 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.899 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.899 | 3,390 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.899 | 25,960 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 3004563 | Hepatitis B virus surface Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.898 | 496,700 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.897 | 0 |
| 3003980 | Hepatitis C virus 5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.897 | 0 |
| 3000911 | Albumin/Globulin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.896 | 0 |
| 40771901 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript (International Scale) [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.896 | 41,100 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.895 | 0 |
| 3029271 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.895 | 3,090 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 0 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.894 | 28,840 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.893 | 25,960 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.892 | 332,110 |
| 3044442 | Hepatitis C virus c100p+5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3049536 | 25-hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.890 | 446,260 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 3040323 | Lambda light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.888 | 0 |
| 36659751 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.885 | 0 |
| 43055276 | NPM1 gene c.956dupTCTG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.884 | 0 |
| 43055275 | NPM1 gene c.960insCATG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.884 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.884 | 0 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.884 | 11,600 |
| 3020149 | 25-hydroxyvitamin D3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.883 | 36,451,450 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 42529125 | Mi-2 alpha IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 0 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.882 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 43055274 | NPM1 gene c.960insCCTG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.878 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.876 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.876 | 78,560 |
| 3043499 | Albumin/Creatinine [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.875 | 0 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.875 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.873 | 35,200 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.871 | 3,040,140 |
| 37172973 | Lambda free light chains mass concentration in serum | SNOMED | TRUE |  | 0.870 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 36303431 | Mi-2 beta Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.868 | 8,030 |
| 42529041 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | 1 | 0.868 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.867 | 421,865,550 |
| 42868452 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.866 | 0 |
| 646099 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.865 | 0 |
| 42529124 | Mi-2 beta IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.864 | 0 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.864 | 5,250 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 3,894,180 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 410,617,930 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3037010 | Lambda light chains.free [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.856 | 10,590 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.855 | 1,096,240 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.854 | 1,125,480 |
| 36304323 | Mi-2 alpha Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.853 | 8,030 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.852 | 404,041,080 |
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.850 | 19,740 |
| 37169128 | Albumin mass concentration in CSF | SNOMED | TRUE |  | 0.850 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.850 | 1,226,520 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.849 | 394,272,380 |
| 648938 | Albumin [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.846 | 0 |
| 3030327 | pH of Capillary blood from Fetus | LOINC | TRUE | [pH] | 0.845 | 0 |
| 3007798 | IgG/Albumin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.844 | 28,440 |
| 3010279 | Albumin [Mass/volume] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | mg/L | 0.843 | 17,700 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 40771471 | Albumin/Globulin [Mass Ratio] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | % | 0.840 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.838 | 10,283,980 |
| 42529039 | t(15;17)(q24.1;q21.1)(PML,RARA) fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.837 | 2,490 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.835 | 350,670 |
| 46234765 | Albumin [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.835 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.835 | 9,793,470 |
| 44816925 | NPM1 gene mutations found [Identifier] in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.835 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.833 | 545,330 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 24,831,800 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.828 | 33,200 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.824 | 34,440 |
| 3013247 | Albumin in CSF/Albumin in Serum or Plasma | LOINC | TRUE | 1 | 0.823 | 13,310 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.823 | 34,820 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.819 | 1,240,060 |
| 43054955 | t(15;17)(q24.1;q21.1)(PML,RARA) bcr1 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.818 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.817 | 0 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.815 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.815 | 32,160 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.815 | 589,080 |
| 43054951 | t(8;21)(q22;q22.3)(RUNX1T1,RUNX1) fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.814 | 0 |
| 43054956 | t(15;17)(q24.1;q21.1)(PML,RARA) bcr3 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.813 | 0 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.810 | 2,130 |
| 42868647 | JC virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.810 | 39,110 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.808 | 0 |
| 37474014 | 6-methylmercaptopurine molar concentration in red blood cell | SNOMED | FALSE |  | 0.808 | 0 |
| 40766008 | Mi-2 Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.807 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 0 |
| 37172591 | 6-Methylmercaptopurine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 37399731 | Pleural fluid adenosine deaminase level | SNOMED | TRUE |  | 0.799 | 0 |
| 44786981 | MICA*011 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 0 |
| 44786988 | MICA*002 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 3044992 | 6-Methylmercaptopurine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.790 | 0 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.785 | 0 |
| 649111 | JC virus DNA [Measurement] in Blood | LOINC | FALSE |  | 0.784 | 0 |
| 3007691 | PM-1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 40757579 | NPM1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.781 | 0 |
| 37172766 | 6-Mercaptopurine molar concentration in red blood cells | SNOMED | TRUE |  | 0.780 | 0 |
| 1091223 | PL-12 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.778 | 0 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 3042717 | Mercaptopurine [Presence] in Blood | LOINC | TRUE |  | 0.771 | 0 |
| 3029213 | Adenosine deaminase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.771 | 22,240 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3007796 | Mercaptopurine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.769 | 1,780 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 36204263 | JC virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.766 | 0 |
| 3033252 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.766 | 7,600 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.763 | 3,062,840 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.759 | 0 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.753 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 3035923 | BK virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.752 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 21492232 | Plethysmogram Arterial blood Pulse oximetry | LOINC | TRUE |  | 0.751 | 0 |
| 3043632 | Herpes virus 8 Ab [Presence] in Serum | LOINC | TRUE |  | 0.750 | 0 |
| 44812021 | Red blood cell 6-methylmercaptopurine measurement | SNOMED | TRUE |  | 0.748 | 0 |
| 3029161 | 6-Methylmercaptopurine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.748 | 14,820 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.744 | 4,130 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.743 | 0 |
| 44809313 | 6-methylmercaptopurine nucleotide measurement | SNOMED | TRUE |  | 0.743 | 0 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.740 | 0 |
| 4354254 | Non-invasive arterial pressure | SNOMED | TRUE |  | 0.740 | 2,706,550 |
| 3038427 | Herpes virus 8 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.738 | 0 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.736 | 9,710 |
| 3046440 | Herpes virus 6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.732 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.731 | 415,320 |
| 40766205 | BK virus DNA [Presence] in Blood | LOINC | TRUE |  | 0.730 | 7,370 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.730 | 0 |
| 648040 | JC virus DNA [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.728 | 0 |
| 3004270 | JC virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.728 | 4,750 |
| 645983 | Clonal frequency in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.728 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.727 | 1,650 |
| 3011732 | Aspartate aminotransferase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.723 | 0 |
| 1988459 | Total score NRS_2002 | LOINC | TRUE |  | 0.722 | 0 |
| 4098042 | Strain gauge plethysmography | SNOMED | TRUE |  | 0.722 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.722 | 0 |
| 37395535 | Peritoneal fluid adenosine deaminase level | SNOMED | TRUE |  | 0.720 | 0 |
| 4101912 | Pulse volume recorder plethysmography | SNOMED | TRUE |  | 0.719 | 0 |
| 3965290 | Total score (0 to 7) | LOINC | TRUE |  | 0.715 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.712 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.712 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.709 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 44786698 | BCR-ABL1 p210 Major Molecular Response (MMR) [Presence] in Blood or Tissue by Molecular genetics method --post treatment | LOINC | TRUE |  | 0.706 | 0 |
| 4090485 | Arterial pressure index | SNOMED | TRUE |  | 0.706 | 282,720 |
| 4226401 | Taking arterial blood pressure | SNOMED | TRUE |  | 0.706 | 573,020 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.705 | 0 |
| 4354252 | Non-invasive systolic arterial pressure | SNOMED | TRUE |  | 0.705 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 4082379 | Plethysmographic monitoring | SNOMED | TRUE |  | 0.701 | 0 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.701 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.700 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.697 | 0 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.696 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.695 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.695 | 9,650 |
| 648844 | B-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.694 | 0 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.692 | 0 |
| 1259761 | Pulse pressure by Noninvasive | LOINC | TRUE |  | 0.691 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.691 | 0 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.689 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.688 | 0 |
| 1469704 | Measurable residual disease analysis in Specimen Qualitative by Sequencing | LOINC | TRUE |  | 0.686 | 0 |
| 36659643 | Aldosterone and sodium panel - 24 hour Urine | LOINC | TRUE |  | 0.685 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.682 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.680 | 2,250 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.679 | 0 |
| 647564 | Total score Reported.SARC-F | LOINC | FALSE |  | 0.674 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.673 | 0 |
| 42742321 | Chimerism (engraftment) analysis, post transplantation specimen (eg, hematopoietic stem cell), includes comparison to previously performed baseline analyses; with cell selection (eg, CD3, CD33), each cell type | CPT4 | TRUE |  | 0.671 | 111,620 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.670 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3966288 | Total score Schmid fall risk assessment | LOINC | TRUE |  | 0.666 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 37154860 | DSMQ (Diabetes Self Management Questionnaire) total score | SNOMED | TRUE |  | 0.659 | 0 |
| 1617389 | Total score Barthel Index | LOINC | TRUE |  | 0.654 | 0 |
| 36305620 | Total score Revised Geneva Score | LOINC | TRUE |  | 0.653 | 0 |
| 1988902 | Total score age adjusted | LOINC | TRUE |  | 0.651 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.650 | 20,870 |
| 37021251 | Total score ORT | LOINC | TRUE |  | 0.643 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.642 | 2,600 |
| 37020111 | FLT3 gene internal tandem duplication/Normal [Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.636 | 0 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.633 | 7,310 |
| 3005476 | t(9;11)(p22;q23)(MLLT3,MLL) cells/Cells.total in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.633 | 0 |
| 43054950 | t(8;21)(q22;q22.3)(RUNX1T1,RUNX1) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.631 | 0 |
| 43055188 | t(12;21)(p13;q22.3)(ETV6,RUNX1) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.628 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1191 | -mi-2a |  |  | 874 | 765 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mi-2 alpha Ab [Presence] in Serum |
| 1192 | -mi-2b |  |  | 874 | 765 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  | Mi-2 beta Ab [Presence] in Serum |
| 1193 | 3990ts-fnab |  |  | 202 | 125 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Fine needle aspirate |
| 1194 | ap-cl | mmol/l | mmol/l | 271 | 208 | 76% | name+unit+values | 0 | [96, 102, 104, 106, 107, 109, 110, 111, 114] |  | A[141] |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Arterial blood |
| 1195 | ap-k | mmol/l | mmol/l | 50273 | 10798 | 100% | name+unit+values | 0.04 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.6] | AF[3.4,4.7] AM[3.4,4.7] MF[3.4,4.7] MM[3.4,4.7] | A[6416];L[916];H[633];HH[66] |  |  | Kalium |  |  | Potassium [Moles/volume] in Arterial blood |
| 1196 | ap-k |  |  | 226 | 212 | 0% | name | 92.48 |  | AM[3.4,4.7] |  |  |  | Kalium |  |  | Potassium [Moles/volume] in Arterial blood |
| 1197 | ap-na | mmol/l | mmol/l | 50288 | 10809 | 100% | name+unit+values | 0.07 | [131, 133, 135, 136, 137, 138, 139, 140, 142] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | N[16];A[18534];L[4460];LL[632];H[452] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Arterial blood |
| 1198 | ap-na |  |  | 240 | 225 | 0% | name | 92.92 |  | AM[137,144] | A[11];L[6] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Arterial blood |
| 1199 | ap-nak |  |  | 155 | 70 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sodium and Potassium panel - Arterial blood |
| 1200 | ap-ph |  |  | 265 | 190 | 100% | name+values | 1.89 | [7.35, 7.38, 7.41, 7.43, 7.44, 7.45, 7.46, 7.48, 7.5] |  | A[132] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Arterial blood |
| 1201 | b-6-me-mp | pmol/02ml | pmol/02ml | 346 | 243 | 26% | name+unit+values | 0 | [147, 251, 406, 647, 933, 1440, 2270, 3850, 6950] |  |  |  |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 1202 | b-6-me-mp | umol/l | umol/l | 111 | 79 | 8% | name+unit+values | 0.9 | [8, 10, 12, 15, 18, 34, 40, 66, 99] | AF[,50] AM[,50] | A[12] |  |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 1203 | b-6-me-mp |  |  | 880 | 594 | 66% | name+values | 12.73 | [109, 227, 358, 566, 868, 1410, 2258, 3820, 7307] |  | N[317] | BELOW 11% |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 1204 | b-aso2-qd |  |  | 102 | 12 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Minimal residual disease [Ratio] in Blood by Molecular genetics method |
| 1205 | b-jcv-ab |  |  | 434 | 185 | 100% | name | 100 |  |  |  | POS 27%, NEG 65% |  |  | Blood | Antibodies | JC polyomavirus Ab [Presence] in Blood |
| 1206 | b-kim-d |  |  | 246 | 65 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Chimerism [Ratio] in Blood by Molecular genetics method |
| 1207 | b-kim-fd |  |  | 1600 | 179 | 100% | name | 100 |  |  | N[767] |  |  |  | Blood |  | Chimerism panel - Blood |
| 1208 | b-kml-qr |  |  | 1947 | 206 | 100% | name | 100 |  |  | N[550] |  |  |  | Blood |  | BCR-ABL1 fusion transcript/Control transcript [Ratio] in Blood by Molecular genetics method |
| 1209 | bm-aso-qd |  |  | 233 | 37 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Minimal residual disease [Ratio] in Bone marrow by Molecular genetics method |
| 1210 | bm-aso2-qd |  |  | 522 | 85 | 100% | name | 100 |  |  | N[89] |  |  |  | Bone marrow |  | Minimal residual disease [Ratio] in Bone marrow by Molecular genetics method |
| 1211 | bm-npm1-qd |  |  | 183 | 27 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | NPM1 gene mutation [Ratio] in Bone marrow by Molecular genetics method |
| 1212 | bm-npm1-qr |  |  | 108 | 16 | 100% | name | 100 |  |  | N[70] |  |  |  | Bone marrow |  | NPM1 gene mutation/Control transcript [Ratio] in Bone marrow by Molecular genetics method |
| 1213 | cp-k | mmol/l | mmol/l | 307 | 134 | 94% | name+unit+values | 0 | [3.7, 3.9, 4.1, 4.2, 4.4, 4.5, 4.7, 4.9, 5.2] |  | A[16] |  |  | Kalium |  |  | Potassium [Moles/volume] in Capillary blood |
| 1214 | cp-na | mmol/l | mmol/l | 305 | 133 | 94% | name+unit+values | 0 | [132, 134, 136, 137, 138, 139, 140, 142, 143] |  | A[13] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Capillary blood |
| 1215 | cp-ph |  |  | 204 | 115 | 100% | name+values | 0.49 | [7.35, 7.38, 7.4, 7.41, 7.42, 7.43, 7.44, 7.46, 7.48] |  | A[63] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Capillary blood |
| 1216 | fs-tp-1 |  |  | 1698 | 1432 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 1217 | fs-tp-3 |  |  | 868 | 693 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 1218 | fs-tp-4 |  |  | 927 | 845 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 1219 | fs-tp-7 |  |  | 399 | 369 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 1220 | gds-15 |  |  | 136 | 98 | 100% | name | 83.09 |  |  |  |  |  | EKG, 15 kytkentää |  |  | Total score [GDS.short] |
| 1221 | li-/s-alb | mg/g | mg/g | 1163 | 1082 | 95% | name+unit+values | 0 | [2.91, 3.56, 4.04, 4.49, 4.99, 5.66, 6.58, 8.29, 11.29] |  | N[435];A[136];H[76] |  |  |  | Cerebrospinal fluid |  | Albumin [Mass Ratio] in Cerebral spinal fluid/Serum |
| 1222 | mi-2a |  |  | 1482 | 1327 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 91% |  |  |  |  | Mi-2 alpha Ab [Presence] in Serum |
| 1223 | mi-2b |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | POS 1%, NEG 89% |  |  |  |  | Mi-2 beta Ab [Presence] in Serum |
| 1224 | pf-ada/s-ada |  |  | 202 | 175 | 100% | name+values | 2.97 | [0.3, 0.4, 0.5, 0.7, 0.8, 0.9, 1.1, 1.4, 1.8] |  | N[136] |  |  |  | Pleural fluid |  | Adenosine deaminase [Ratio] in Pleural fluid/Serum |
| 1225 | pt-klr-spi |  |  | 372 | 342 | 100% | name | 100 |  |  | N[25] |  |  |  | Patient |  | Spirometry panel |
| 1226 | pt-klr-tau |  |  | 661 | 612 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1227 | pt-klr-tje | form | form | 111 | 111 | 3% | name+unit | 100 |  |  |  |  |  |  | Patient |  |  |
| 1228 | pt-klr-tje |  |  | 3301 | 3035 | 97% | name | 100 |  |  | N[83] |  |  |  | Patient |  |  |
| 1229 | pt-klr-tjm |  |  | 393 | 369 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1230 | pt-utp-1 |  |  | 3450 | 3164 | 100% | name | 100 |  |  | N[362];A[75];AA[1548] |  |  |  | Patient |  |  |
| 1231 | pt-utp-2 |  |  | 369 | 358 | 100% | name | 100 |  |  | N[70];AA[139] |  |  |  | Patient |  |  |
| 1232 | pt-utp-3 |  |  | 183 | 177 | 100% | name | 100 |  |  | N[20];AA[60] |  |  |  | Patient |  |  |
| 1233 | pt-vp-ple |  |  | 104 | 101 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Arterial pressure by Plethysmography |
| 1234 | s-d-25-32 | nmol/l | nmol/l | 1987 | 1223 | 95% | name+unit+values | 0 | [43, 53, 60, 66, 72, 79, 85, 94, 108] | AF[50,] AM[50,] MF[50,] MM[50,] | N[246];A[241];L[24];H[14] |  |  |  | Serum |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 1235 | s-d-25-32 |  |  | 110 | 106 | 5% | name+values | 31.82 | [39, 42, 47, 52, 63, 66, 76, 85, 101] | AF[50,] | A[16];H[10] |  |  |  | Serum |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 1236 | s-hbc-ab |  |  | 149 | 134 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Serum | Antibodies | Hepatitis B virus core Ab [Presence] in Serum |
| 1237 | s-hbs-ag |  |  | 1216 | 859 | 100% | name | 100 |  |  | N[20] | NEG 96% |  |  | Serum | Antigen | Hepatitis B virus surface Ag [Presence] in Serum |
| 1238 | s-hcv-ab |  |  | 438 | 333 | 100% | name | 100 |  |  | A[6] | POS 2%, NEG 83% |  |  | Serum | Antibodies | Hepatitis C virus Ab [Presence] in Serum |
| 1239 | s-k/l-ex |  |  | 163 | 122 | 92% | name+values | 0 | [0.11, 0.84, 1.05, 1.24, 1.52, 1.97, 3.16, 6.25, 17.07] |  | A[95] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1240 | s-k/l-s-v | ratio | ratio | 42563 | 13253 | 98% | name+unit+values | 0 | [0.18, 0.77, 1.01, 1.2, 1.39, 1.62, 2.01, 3.55, 14.9] | AF[0.52,1.4] AM[0.52,1.4] | N[4614];A[17001];L[1950];H[6733] |  |  |  | Serum | Free or unconjugated | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1241 | s-k/l-s-v |  |  | 889 | 279 | 2% | name | 100 |  | AF[0.52,1.4] AM[0.52,1.4] | N[72];A[219] | BELOW 3% |  |  | Serum | Free or unconjugated | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1242 | s-kap-ex |  |  | 172 | 124 | 91% | name+values | 3.49 | [10.3, 13.1, 18.9, 23.7, 32.4, 44.6, 68.8, 107, 267] |  | A[122] |  |  |  | Serum |  | Kappa light chains.free [Mass/volume] in Serum |
| 1243 | s-lam-ex |  |  | 174 | 124 | 92% | name+values | 3.45 | [5.9, 8.8, 10, 12.3, 15.7, 19.9, 30.4, 49.5, 186] |  | A[79] |  |  |  | Serum |  | Lambda light chains.free [Mass/volume] in Serum |
| 1244 | s-mi-2 |  |  | 207 | 202 | 72% | name | 100 |  | AF[,7] |  |  |  |  | Serum |  | Mi-2 Ab [Units/volume] in Serum |
| 1245 | s-mi-2a-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | Mi-2 alpha Ab [Presence] in Serum |
| 1246 | s-mi-2b-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Mi-2 beta Ab [Presence] in Serum |
| 1247 | sms-1mak |  |  | 1192 | 288 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1248 | u-hcgo-lb |  |  | 122 | 102 | 100% | name | 100 |  |  | A[12] | POS 10%, NEG 90% |  |  | Urine |  | Choriogonadotropin [Presence] in Urine |
| 1249 | v-hb |  |  | 253 | 142 | 100% | name+values | 17 | [109, 119, 126, 133, 136, 143, 150, 156, 163] |  |  |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Venous blood |
| 1250 | v-k |  |  | 265 | 149 | 100% | name+values | 0.75 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.2, 4.3, 4.6] |  | N[265] |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous blood |
| 1251 | vp-cl | mmol/l | mmol/l | 10891 | 4603 | 98% | name+unit+values | 0 | [100, 102, 104, 105, 106, 107, 108, 110, 111] | AF[100,110] AM[100,110] MF[96,107] MM[100,110] | A[3297] |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Venous blood |
| 1252 | vp-cl |  |  | 175 | 170 | 2% | name | 100 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Venous blood |
| 1253 | vp-k | mmol/l | mmol/l | 10892 | 4606 | 98% | name+unit+values | 0 | [3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5, 4.7] | AF[3.5,4.8] AM[3.5,4.8] | A[1524] |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous blood |
| 1254 | vp-k |  |  | 176 | 171 | 2% | name | 100 |  | AM[3.5,4.8] |  |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous blood |
| 1255 | vp-na | mmol/l | mmol/l | 10895 | 4607 | 98% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 140, 141, 143] | AF[137,145] AM[137,145] MF[137,145] MM[137,145] | A[3165] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous blood |
| 1256 | vp-na |  |  | 174 | 169 | 2% | name | 100 |  |  |  |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous blood |
| 1257 | vp-ph |  |  | 5129 | 1015 | 100% | name+values | 1.38 | [7.27, 7.3, 7.32, 7.33, 7.35, 7.36, 7.37, 7.39, 7.42] | AF[7.32,7.42] AM[7.32,7.42] | A[2027] | BELOW <1% |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Venous blood |

