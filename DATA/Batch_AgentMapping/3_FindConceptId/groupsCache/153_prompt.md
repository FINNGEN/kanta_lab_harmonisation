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
Here is group 153.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006999 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 548,880 |
| 3018658 | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.984 | 195,350 |
| 3014300 | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.984 | 391,760 |
| 3039805 | Beta 2 glycoprotein 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 0 |
| 3038792 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.967 | 12,900 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.966 | 0 |
| 3044355 | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 31,050 |
| 3046171 | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 30,940 |
| 3018114 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | [arb'U] | 0.951 | 28,760 |
| 40759658 | Beta 2 glycoprotein 1 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3003332 | Smith extractable nuclear Ab+Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 73,490 |
| 3000194 | Beta 2 glycoprotein 1 IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 208,680 |
| 3042331 | Ribonucleoprotein extractable nuclear Ab [Mass/volume] in Serum | LOINC | TRUE |  | 0.931 | 0 |
| 3045305 | Beta 2 glycoprotein 1 IgA Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 15,780 |
| 40766129 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 647473 | Ribonucleoprotein extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3018510 | Ribonucleoprotein extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 27,420 |
| 3027113 | Smith extractable nuclear Ab+Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 197,170 |
| 3021168 | Ribonucleoprotein extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.907 | 12,290 |
| 40762119 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 2,880 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 98,550 |
| 3043270 | Ribosomal P IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 1,990 |
| 645601 | Beta 2 glycoprotein 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.878 | 0 |
| 40766048 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 3037492 | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 759,510 |
| 3012584 | Beta 2 glycoprotein 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.862 | 0 |
| 3036549 | Beta 2 glycoprotein 1 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.858 | 1,560 |
| 3040829 | Ribosomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.858 | 0 |
| 36303483 | Ribosomal Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.855 | 0 |
| 3043181 | Beta 2 glycoprotein 1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 38,580 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 190,160 |
| 21494143 | U1 small nuclear ribonucleoprotein 70kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 2,640 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.847 | 0 |
| 3000336 | Ribosomal Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.845 | 0 |
| 649272 | U1 small nuclear ribonucleoprotein 70kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.841 | 0 |
| 40766058 | Ribosomal P Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.835 | 0 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 0 |
| 3043986 | U1 small nuclear ribonucleoprotein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.821 | 22,910 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6870 | beeta-2-glykoproteiini,iggvasta-aineet,plasma | u/ml | u/ml | 133 | 118 | 40% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 2, 3, 7] |  | A[12] |  |  |  |  |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum or Plasma |
| 6871 | beeta-2-glykoproteiini,iggvasta-aineet,plasma |  |  | 202 | 171 | 60% | name | 100 |  |  |  | BELOW 85% |  |  |  |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum or Plasma |
| 6872 | beeta-2-glykoproteiini,igmvasta-aineet,plasma |  |  | 203 | 179 | 79% | name | 100 |  |  |  | BELOW 91% |  |  |  |  | Beta 2 glycoprotein 1 Ab.IgM [Units/volume] in Serum or Plasma |
| 6873 | p-b2gpabg | u/ml | u/ml | 3972 | 3168 | 37% | name+unit+values | 3.37 | [1, 1, 1, 1, 1, 2, 2, 3, 11] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1528];A[222];H[182] |  | P -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum or Plasma |
| 6874 | p-b2gpabg |  |  | 6623 | 5528 | 62% | name+values | 98.85 | [1, 1, 1, 2, 2, 2, 3, 4, 22] | AF[,10] AM[,10] MF[,10] MM[,10] | N[2286];A[43];H[42] | ABOVE 1%, BELOW 94% | P -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum or Plasma |
| 6875 | p-b2gpabm | u/ml | u/ml | 444 | 373 | 31% | name+unit+values | 40.77 | [3, 3, 4, 4, 5, 6, 9, 13, 29] |  | N[18];A[81];H[7] |  | P -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 Ab.IgM [Units/volume] in Serum or Plasma |
| 6876 | p-b2gpabm |  |  | 1009 | 873 | 69% | name | 98.32 |  | AF[,7] AM[,7] | N[113] | BELOW 96% | P -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 Ab.IgM [Units/volume] in Serum or Plasma |
| 6877 | p-beeta-2-glykoproteiini,iggvasta-aine | u/ml | u/ml | 134 | 127 | 46% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 2, 3, 6] |  | N[59] |  |  |  | Plasma |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum or Plasma |
| 6878 | p-beeta-2-glykoproteiini,iggvasta-aine |  |  | 156 | 136 | 54% | name | 100 |  |  | N[51] | BELOW 65% |  |  | Plasma |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum or Plasma |
| 6879 | ribonukleoproteiini,nukleaarinen,vasta-aineet,seerumista |  |  | 238 | 219 | 81% | name | 100 |  |  |  |  |  |  |  |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 6880 | s-b2gpabg | u/ml | u/ml | 383 | 307 | 15% | name+unit+values | 17.23 | [1, 1, 1, 1, 2, 2, 4, 9, 26] |  | N[55];A[67] |  | S -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum |
| 6881 | s-b2gpabg |  |  | 2112 | 1894 | 83% | name | 97.16 |  | AF[0,7] AM[0,7] | N[21];A[13] | BELOW 85% | S -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 Ab.IgG [Units/volume] in Serum |
| 6882 | s-b2gpabm | u/ml | u/ml | 111 | 95 | 10% | name+unit | 57.66 |  |  | A[46] |  | S -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 Ab.IgM [Units/volume] in Serum |
| 6883 | s-b2gpabm |  |  | 1017 | 893 | 90% | name | 98.92 |  | AF[0,7] AM[0,7] | N[18];A[11] | BELOW 78% | S -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 Ab.IgM [Units/volume] in Serum |
| 6884 | s-ribonukeliiniproteiini70,vasta-aineet | u/ml | u/ml | 219 | 182 | 15% | name+unit+values | 0 | [1, 1, 2, 2, 2, 2, 3, 3, 4] |  | N[208] |  |  |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 6885 | s-ribonukeliiniproteiini70,vasta-aineet |  |  | 1235 | 1155 | 85% | name | 100 |  |  | N[400] | BELOW 11% |  |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 6886 | s-ribonukleoproteiini,70kdaantigeeni,vasta-aineet |  |  | 115 | 110 | 95% | name | 100 |  |  | N[51] | BELOW 68% |  |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 6887 | s-ribonukleoproteiini,70kdaantigeenivasta-ain |  |  | 266 | 223 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 6888 | s-ribonukleoproteiini,70kdaantigeenivasta-aineet |  |  | 184 | 165 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 6889 | s-ribonukleoproteiini,nukleaarinen,vasta-aineet |  |  | 630 | 563 | 89% | name | 100 |  | AF[,5] | N[101] | BELOW 16% |  |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 6890 | s-ribonukleoproteiini,nukleaarinen,vasta-aineet(u1rnp) | u/ml | u/ml | 146 | 105 | 79% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.7, 1.8, 2.1, 2.5, 3, 16] |  | A[20] |  |  |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 6891 | s-ribonukleoproteiini,vasta-aineet |  |  | 312 | 158 | 97% | name | 100 |  |  | N[21] |  |  |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 6892 | s-ribonukleoproteiinit,nukleaarinen,vasta-ainee |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 6893 | s-ribosomip-proteiini,vasta-aineet,immunoblott |  |  | 244 | 224 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Serum |  | Ribosomal P protein Ab [Presence] in Serum by Immunoblot |
| 6894 | s-rnp70ab |  |  | 5107 | 4444 | 98% | name | 100 |  | AF[,7] AM[,7] | N[2516] | BELOW 30% | S -Ribonukleoproteiini, 70 kDa -antigeeni, vasta-aineet |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 6895 | s-rnpab | u/ml | u/ml | 3029 | 1975 | 17% | name+unit+values | 0.07 | [1, 1.3, 1.9, 2, 2, 3, 4, 7, 22] | AF[,5] AM[,5] | N[492];A[524];H[191] |  | S -Ribonukleoproteiini, nukleaarinen, vasta-aineet |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 6896 | s-rnpab |  |  | 15002 | 12399 | 83% | name+values | 94 | [1, 1.2, 1.4, 1.6, 1.9, 2, 2.6, 3.2, 6] | AF[,5] AM[,5] MF[,5] MM[,5] | N[3652];A[192];H[20] | NEG <1%, ABOVE <1%, BELOW 35% | S -Ribonukleoproteiini, nukleaarinen, vasta-aineet |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |

