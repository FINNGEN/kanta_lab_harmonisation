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
Here is group 35.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,297,670 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 163,120 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 315,360 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 5,430 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 5,430 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 1.000 | 3,040 |
| 3021043 | Morphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 183,730 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3006899 | Norfloxacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 76,070 |
| 3052592 | Norovirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 7,250 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3024995 | Toxoplasma gondii IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 27,570 |
| 21494261 | Hazelnut recombinant (rCor a) 14 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.989 | 13,680 |
| 40761847 | Hazelnut recombinant (rCor a) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.983 | 13,890 |
| 42870531 | Hazelnut recombinant (rCor a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.982 | 13,920 |
| 3012749 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.977 | 1,980 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.974 | 362,220 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 68,920 |
| 40767664 | Hazelnut recombinant (rCor a) 1.0401 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 0 |
| 40767668 | Hazelnut recombinant (rCor a) 1.0101 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 0 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.966 | 0 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,430 |
| 3015707 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.965 | 1,720 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 2,360 |
| 3032511 | Borrelia burgdorferi 37kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.963 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.962 | 250,920 |
| 3024900 | Borrelia burgdorferi 28kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.959 | 0 |
| 3016924 | Borrelia burgdorferi 29kD Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.959 | 0 |
| 3032709 | Borrelia burgdorferi 31kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.958 | 0 |
| 3027883 | Borrelia burgdorferi 30kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.958 | 0 |
| 3028721 | Borrelia burgdorferi 93kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.957 | 3,870 |
| 3016388 | Borrelia burgdorferi 25kD Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.957 | 0 |
| 3031883 | Borrelia burgdorferi 35kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.956 | 0 |
| 3027672 | Toxoplasma gondii IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.956 | 0 |
| 1091408 | Human coronavirus OC43 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.955 | 0 |
| 3011392 | Toxoplasma gondii Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 4,840 |
| 3038536 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.952 | 35,450 |
| 3034844 | Toxoplasma gondii IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 34,720 |
| 40761025 | Borrelia burgdorferi C6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 21,440 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 1259564 | Norovirus genogroup II Ag [Presence] in Stool | LOINC | TRUE |  | 0.946 | 0 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.944 | 138,650 |
| 3000145 | Toxoplasma gondii IgE Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 0 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3030642 | Toxoplasma gondii IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 0 |
| 3042198 | Norovirus genogroup I Ag [Presence] in Stool | LOINC | TRUE |  | 0.937 | 0 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.936 | 555,580 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 79,990 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 249,450 |
| 3049806 | Human bocavirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.933 | 0 |
| 3033181 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.931 | 0 |
| 3000535 | Borrelia burgdorferi IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 547,830 |
| 42529122 | Norovirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.931 | 0 |
| 3011327 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 44,690 |
| 1259627 | Norovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 0 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 4,940 |
| 3019417 | Norclozapine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 1,420 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.926 | 0 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 35,440 |
| 21491428 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.920 | 0 |
| 40758036 | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.919 | 10,430 |
| 3050423 | Human bocavirus IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 1617117 | Hazelnut recombinant (rCor a) 9 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.918 | 0 |
| 40758035 | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.917 | 10,430 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.917 | 0 |
| 3011207 | Borrelia burgdorferi Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.916 | 3,320 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 1091339 | Norovirus genogroup I+II RNA [Presence] in Specimen | LOINC | TRUE |  | 0.915 | 0 |
| 3011745 | Borrelia burgdorferi Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.915 | 0 |
| 1616436 | Hazelnut recombinant (rCor a) 14 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 44816739 | Toxoplasma gondii IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.912 | 0 |
| 44816722 | Toxoplasma gondii IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.911 | 0 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 13,850 |
| 3003917 | Morphine [Presence] in Specimen | LOINC | TRUE |  | 0.908 | 14,920 |
| 37019702 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 3030802 | Norclozapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 714,800 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 174,410 |
| 21493479 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.903 | 69,620 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 37020098 | Human bocavirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3015454 | Morphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.897 | 80,900 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.896 | 0 |
| 3036246 | Morphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 172,140 |
| 3024784 | Borrelia burgdorferi Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.893 | 16,930 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 3001681 | Morphine Free [Presence] in Urine | LOINC | TRUE |  | 0.891 | 0 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.889 | 0 |
| 3049750 | Human bocavirus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 714,730 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 1092072 | Human coronavirus NL63 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.884 | 0 |
| 1091978 | Human coronavirus HKU1 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.883 | 0 |
| 37021256 | Human bocavirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.883 | 0 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.882 | 0 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.882 | 66,940 |
| 1616915 | Norovirus genogroup II RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 720,260 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 1616677 | Norovirus genogroup I RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3027961 | Borrelia burgdorferi IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.877 | 0 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.877 | 21,030 |
| 46235167 | Norovirus genogroup I and II RNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.875 | 43,150 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 720,310 |
| 3000378 | Morphine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.875 | 25,750 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3964683 | Hazelnut recombinant (rCor a) 14 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.873 | 0 |
| 646729 | Morphine [Measurement] in Urine | LOINC | FALSE |  | 0.873 | 0 |
| 3965440 | Hazelnut recombinant (rCor a) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.873 | 0 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 1175308 | Norovirus genogroup II RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 3015406 | Norfloxacin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.871 | 162,790 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.871 | 0 |
| 3005167 | Morphine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.870 | 1,132,900 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.869 | 0 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 2,720 |
| 3013482 | Morphine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.867 | 1,280 |
| 1176399 | Norovirus genogroup I RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 343,340 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 308,090 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 59,790 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 316,240 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.862 | 1,740,340 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 44786740 | Norolanzapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 3036919 | Norfloxacin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.860 | 0 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 3,100 |
| 3016480 | Norfloxacin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.856 | 0 |
| 37168991 | Norclozapine mass concentration in plasma | SNOMED | TRUE |  | 0.855 | 0 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.854 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 2,720 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.851 | 2,720 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.851 | 9,400 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.851 | 87,530 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 1450284 | Morphine in urine qualitative result | SNOMED | TRUE |  | 0.850 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 3016443 | Nalidixate [Susceptibility] | LOINC | TRUE |  | 0.849 | 58,180 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.849 | 388,100 |
| 3001624 | Enoxacin [Susceptibility] | LOINC | TRUE |  | 0.847 | 0 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.845 | 0 |
| 40768324 | cloZAPine and Norclozapine panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 4005840 | Norclozapine measurement | SNOMED | TRUE |  | 0.845 | 0 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.844 | 110,260 |
| 3005635 | Borrelia burgdorferi IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.844 | 6,810 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.840 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.839 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.839 | 0 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.838 | 0 |
| 44812093 | Serum norclozapine measurement | SNOMED | TRUE |  | 0.836 | 0 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.834 | 110,260 |
| 37019802 | Human coronavirus HKU1+OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.833 | 0 |
| 3015162 | Norovirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.832 | 0 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 19,790 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.831 | 0 |
| 3034661 | Human coronavirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.825 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 3008284 | Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.823 | 42,410 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.822 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 3036235 | Cytomegalovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.819 | 0 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.811 | 8,540 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.801 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.800 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.800 | 0 |
| 3003330 | Adenovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.798 | 0 |
| 3021215 | N Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 2,210 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.795 | 15,930 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.795 | 48,790 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.794 | 8,540 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.793 | 0 |
| 40766171 | PCA-Tr Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.793 | 1,320 |
| 3002707 | Influenza virus C Ag [Presence] in Specimen | LOINC | TRUE |  | 0.790 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.789 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.786 | 0 |
| 3039547 | Neutrophil Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.785 | 0 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.785 | 0 |
| 3966430 | Hro Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.784 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.783 | 17,080 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.780 | 0 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.779 | 0 |
| 40768031 | Sc1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.779 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 1,610 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 648992 | SAE-1 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.775 | 0 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 7,470 |
| 40762159 | sp100 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.768 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.762 | 33,030 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.739 | 684,850 |
| 3012441 | Differential panel - Pleural fluid | LOINC | TRUE |  | 0.726 | 0 |
| 3021788 | Differential panel - Synovial fluid | LOINC | TRUE |  | 0.719 | 7,630 |
| 3016018 | Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.719 | 15,140 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 0.712 | 3,594,510 |
| 3033799 | Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.711 | 0 |
| 21493850 | Differential panel - Bronchial specimen | LOINC | TRUE |  | 0.709 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1608 | -bokaag |  |  | 274 | 263 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human bocavirus Ag [Presence] in Specimen |
| 1609 | -koroag |  |  | 538 | 478 | 100% | name | 100 |  |  | N[52] | NEG 96% |  |  |  |  | Coronavirus Ag [Presence] in Specimen |
| 1610 | -nor90(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | NOR-90 Ab [Presence] in Serum by Immunoblot |
| 1611 | -norfloksasiini |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Norfloxacin [Susceptibility] |
| 1612 | bm-morflkl |  |  | 278 | 73 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Differential panel - Bone marrow |
| 1613 | corona229e |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus 229E RNA [Presence] in Specimen |
| 1614 | coronahku1 |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Coronavirus HKU1 RNA [Presence] in Specimen |
| 1615 | coronanl63 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus NL63 RNA [Presence] in Specimen |
| 1616 | coronaoc43 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus OC43 RNA [Presence] in Specimen |
| 1617 | f-noroag |  |  | 1048 | 800 | 100% | name | 100 |  |  |  | POS 6%, NEG 84% |  |  | Feces |  | Norovirus Ag [Presence] in Stool |
| 1618 | f-norogi |  |  | 261 | 219 | 100% | name | 100 |  |  | N[37] |  |  |  | Feces |  | Norovirus genogroup I RNA [Presence] in Stool |
| 1619 | f-norogii |  |  | 261 | 219 | 100% | name | 100 |  |  | N[24];A[27] | NEG 86% |  |  | Feces |  | Norovirus genogroup II RNA [Presence] in Stool |
| 1620 | li-borrabl |  |  | 560 | 519 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Borrelia burgdorferi Ab [Presence] in Cerebral spinal fluid by Immunoblot |
| 1621 | mor/opi300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Opiates [Presence] in Urine |
| 1622 | nor90 |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | NOR-90 Ab [Presence] in Serum |
| 1623 | norfloksas |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Norfloxacin [Susceptibility] |
| 1624 | norfloxaci |  |  | 511 | 213 | 100% | name | 100 |  |  | N[511] |  |  |  |  |  | Norfloxacin [Susceptibility] |
| 1625 | norogi |  |  | 139 | 113 | 100% | name | 100 |  |  |  |  |  |  |  |  | Norovirus genogroup I RNA [Presence] in Stool |
| 1626 | norogii |  |  | 139 | 113 | 100% | name | 100 |  |  |  | NEG 85% |  |  |  |  | Norovirus genogroup II RNA [Presence] in Stool |
| 1627 | s-bor-abg |  |  | 262 | 232 | 87% | name | 100 |  | AF[0,10] | N[41] | NEG 73%, BELOW 21% |  |  | Serum | IgG antibodies | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 1628 | s-bor-abm |  |  | 258 | 225 | 84% | name | 100 |  |  | N[41];A[18] | POS 7%, NEG 82%, BELOW 6% |  |  | Serum | IgM antibodies | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 1629 | s-borabgjt |  |  | 752 | 635 | 100% | name | 100 |  |  | N[7];A[10] | POS 32%, NEG 57% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Presence] in Serum |
| 1630 | s-borabgv | au/ml | au/ml | 321 | 261 | 30% | name+unit+values | 0 | [8, 12, 22, 32, 48, 66, 91, 121, 155] |  | A[180];H[65] |  |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 1631 | s-borabgv |  |  | 754 | 643 | 70% | name+values | 74.54 | [9, 15, 24, 35, 47, 60, 95, 133, 190] | AF[,10] AM[,10] | N[9];A[255] | ABOVE 13%, BELOW 59% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 1632 | s-borabjt |  |  | 2551 | 2269 | 100% | name | 100 |  |  | N[295];A[10] | POS 7%, NEG 12% |  |  | Serum |  | Borrelia burgdorferi Ab [Presence] in Serum |
| 1633 | s-borabmjt |  |  | 768 | 647 | 100% | name | 100 |  |  | N[7];A[8] | POS 20%, NEG 74% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 1634 | s-borabmv | au/ml | au/ml | 622 | 514 | 58% | name+unit+values | 0 | [3, 5, 7, 9, 12, 15, 18, 29, 50] |  | A[116];H[52] |  |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 1635 | s-borabmv |  |  | 459 | 393 | 42% | name+values | 37.25 | [3, 5, 6, 8, 12, 16, 21, 30, 60] | AF[,18] AM[,18] | A[152] | ABOVE 15%, BELOW 18% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 1636 | s-borc6ab |  |  | 1957 | 1778 | 100% | name | 100 |  |  | N[238];A[239] | POS 13%, NEG 7% |  |  | Serum |  | Borrelia burgdorferi C6 peptide Ab [Presence] in Serum |
| 1637 | s-borrab-l |  |  | 404 | 352 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Borrelia burgdorferi Ab in Serum |
| 1638 | s-cora14e | u/ml | u/ml | 832 | 746 | 85% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.01, 0.02, 0.06, 0.62] |  | N[265];A[47];H[50] |  |  |  | Serum |  | Hazelnut recombinant (rCor a 14) IgE Ab [Units/volume] in Serum |
| 1639 | s-cora14e |  |  | 143 | 141 | 15% | name+values | 17.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] |  |  | BELOW 14% |  |  | Serum |  | Hazelnut recombinant (rCor a 14) IgE Ab [Units/volume] in Serum |
| 1640 | s-cora9e | u/ml | u/ml | 503 | 477 | 80% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.16, 1.19] |  | N[32];A[67];H[19] |  |  |  | Serum |  | Hazelnut recombinant (rCor a 9) IgE Ab [Units/volume] in Serum |
| 1641 | s-cora9e |  |  | 124 | 123 | 20% | name+values | 13.71 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] |  |  | BELOW 12% |  |  | Serum |  | Hazelnut recombinant (rCor a 9) IgE Ab [Units/volume] in Serum |
| 1642 | s-norklot | nmol/l | nmol/l | 27127 | 1140 | 98% | name+unit+values | 0 | [345, 488, 609, 731, 858, 997, 1160, 1380, 1709] |  | N[8927] |  |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1643 | s-norklot |  |  | 665 | 276 | 2% | name | 100 |  |  | N[180] | BELOW 78% |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1644 | s-norklots |  |  | 161 | 41 | 75% | name | 2.48 |  |  | A[13] |  |  |  | Serum |  | Norclozapine in Serum or Plasma |
| 1645 | s-tox-abg |  |  | 114 | 72 | 94% | name | 100 |  |  |  | NEG 94% |  |  | Serum | IgG antibodies | Toxoplasma gondii IgG Ab [Presence] in Serum |
| 1646 | u-morf-o |  |  | 561 | 62 | 100% | name | 100 |  |  | N[477] | NEG 98% |  |  | Urine | Qualitative test (also semi-quantitative) | Morphine [Presence] in Urine |

