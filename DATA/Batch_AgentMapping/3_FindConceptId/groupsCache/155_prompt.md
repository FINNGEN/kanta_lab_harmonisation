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
Here is group 155.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006257 | Acetylcholine receptor Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 1.000 | 23,290 |
| 3041942 | Cyclic citrullinated peptide Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 26,660 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 100,380 |
| 3015302 | Jo-1 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 296,730 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 190,160 |
| 3017044 | Thyrotropin receptor Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 1.000 | 268,030 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 1,540 |
| 3047171 | Jo-1 extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 68,440 |
| 3036086 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 74,590 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 7,800 |
| 40760528 | Thyrotropin receptor Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [iU]/L | 0.964 | 42,380 |
| 3034717 | Cyclic citrullinated peptide Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 125,560 |
| 40771478 | Acetylcholine receptor Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.961 | 0 |
| 3030367 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 470,630 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 2,990 |
| 3010454 | Acetylcholine receptor binding Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.954 | 70,260 |
| 3001102 | Acetylcholine receptor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 3,310 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 14,630 |
| 40759879 | Liver kidney microsomal Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 8,580 |
| 3042927 | Acetylcholine receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 2,060 |
| 3030190 | Liver kidney microsomal IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.940 | 0 |
| 3021759 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 3,690 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.938 | 27,120 |
| 43533761 | Phospholipase A2 receptor IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 12,910 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 42528754 | Cyclic citrullinated peptide IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 0 |
| 36660500 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 9,480 |
| 21494860 | Phospholipase A2 receptor IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.931 | 2,540 |
| 3039592 | Liver kidney microsomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.929 | 5,280 |
| 1989242 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 1,600 |
| 40766097 | Thyrotropin receptor Ab [Units/volume] in Body fluid | LOINC | TRUE | [iU]/L | 0.926 | 0 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3044779 | Acetylcholine receptor binding Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 3003265 | Liver kidney microsomal Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.922 | 8,970 |
| 3046118 | Liver kidney microsomal 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.922 | 3,560 |
| 40766124 | Jo-1 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 23,240 |
| 3028091 | Thyrotropin blocking Ab [Units/volume] in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3043403 | Acetylcholine receptor blocking Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.919 | 1,270 |
| 3027171 | Acetylcholine receptor binding Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 4,490 |
| 40760212 | Cyclic citrullinated peptide IgA+IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 552,920 |
| 40766262 | Jo-1 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.918 | 0 |
| 40762165 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.916 | 0 |
| 3035283 | Acetylcholine receptor ganglionic neuronal Ab [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.915 | 16,610 |
| 646053 | Cyclic citrullinated peptide Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 40766007 | Liver kidney microsomal 2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.911 | 0 |
| 645669 | Acetylcholine receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.910 | 0 |
| 40760546 | Liver kidney microsomal 1 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.910 | 0 |
| 646425 | Liver kidney microsomal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 648694 | Thyrotropin receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 648742 | Phospholipase A2 receptor IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3043428 | Acetylcholine receptor modulation Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.905 | 1,220 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3043853 | Acetylcholine receptor blocking Ab [Presence] in Serum | LOINC | TRUE |  | 0.905 | 0 |
| 40762001 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 9,820 |
| 3019307 | Liver kidney microsomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 7,500 |
| 40766006 | Liver kidney microsomal 2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 0 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.902 | 0 |
| 1616941 | Acetylcholine receptor binding IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.898 | 1,540 |
| 1469770 | Acetylcholine receptor Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 0 |
| 3965120 | NMDAR Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.894 | 0 |
| 42868441 | Liver kidney microsomal 1 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 40766096 | Thyrotropin receptor Ab [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.892 | 0 |
| 648641 | Acetylcholine receptor binding Ab [Measurement] in Serum | LOINC | FALSE |  | 0.890 | 0 |
| 647277 | Liver kidney microsomal 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.883 | 0 |
| 3052186 | Liver kidney microsomal IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.883 | 5,390 |
| 40766095 | Thyrotropin receptor Ab [Units/volume] in Blood from Fetus | LOINC | TRUE | [iU]/L | 0.880 | 0 |
| 3041391 | Cyclic citrullinated peptide Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 11,260 |
| 42529119 | NMDAR IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.874 | 0 |
| 3017843 | Thyroxine (T4) Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 647998 | Glycine receptor Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.874 | 0 |
| 3032560 | Acetylcholine receptor blocking Ab/Acetylcholine Ab.total in Serum | LOINC | TRUE | % | 0.874 | 11,040 |
| 40765949 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 648648 | Acetylcholine receptor blocking Ab [Measurement] in Serum | LOINC | FALSE |  | 0.870 | 0 |
| 36031870 | Glycine receptor Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.866 | 0 |
| 36031528 | Glycine receptor Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.865 | 0 |
| 40766098 | Thyrotropin receptor Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | [iU]/L | 0.863 | 0 |
| 42528688 | Phospholipase A2 receptor IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.862 | 5,440 |
| 42529060 | Phospholipase A2 receptor IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.858 | 0 |
| 3032018 | Cyclic citrullinated peptide IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 37,360 |
| 1175969 | NMDAR subunit 1 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.851 | 0 |
| 37172297 | NMDA (N-methyl-D-aspartate) receptor antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.851 | 0 |
| 3966764 | NMDAR Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 1002432 | NMDAR subunit 1 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.850 | 0 |
| 36032124 | Glycine receptor Ab [Titer] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.850 | 0 |
| 42528889 | AMPAR1+AMPAR2 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.844 | 0 |
| 42529112 | NMDAR IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.844 | 0 |
| 42527811 | NMDAR subunit 1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.843 | 1,070 |
| 42528892 | AMPAR1 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.840 | 0 |
| 42529118 | AMPAR2 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.832 | 0 |
| 46284252 | Serum phospholipase-A2 receptor antibody measurement | SNOMED | TRUE |  | 0.830 | 0 |
| 36031574 | Glycine receptor alpha-1 subunit IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.828 | 0 |
| 36031502 | Glycine receptor Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.828 | 0 |
| 37172965 | Glycine receptor antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 37170086 | AMPA (alpha-amino-3-hydroxy-5-methyl-4-isoxazolepropionic acid) receptor IgG antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.823 | 0 |
| 21494813 | NMDAR IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.823 | 1,630 |
| 1176116 | AMPAR1 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.823 | 0 |
| 3018481 | Phospholipase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 0 |
| 42529115 | GABABR IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.820 | 0 |
| 1002129 | NMDAR subunit 1 IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.819 | 0 |
| 1176485 | GABABR Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.819 | 0 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.819 | 0 |
| 36032091 | Glycine receptor Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.817 | 0 |
| 645626 | AMPAR2 IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.816 | 0 |
| 3001322 | Phospholipid Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.815 | 2,660 |
| 36032314 | Glycine receptor Ab [Titer] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.815 | 0 |
| 1002193 | AMPAR2 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.815 | 0 |
| 1259910 | GABAAR IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.814 | 0 |
| 45770654 | AMPA (alpha-amino-3-hydroxy-5-methyl-4-isoxazolepropionic acid) receptor IgG antibody measurement | SNOMED | TRUE |  | 0.814 | 0 |
| 646120 | Glycine receptor Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.812 | 0 |
| 1175415 | AMPAR2 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.811 | 0 |
| 1002090 | NMDAR subunit 1 Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.811 | 1,860 |
| 42528890 | AMPAR1+AMPAR2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.809 | 0 |
| 37173246 | AMPA2 (alpha-amino-3-hydroxy-5-methyl-4-isoxazolepropionic acid 2) receptor antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.808 | 0 |
| 37172950 | AMPA1 (alpha-amino-3-hydroxy-5-methyl-4-isoxazolepropionic acid 1) receptor antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.808 | 0 |
| 21494812 | NMDAR IgG Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.805 | 1,060 |
| 1176496 | NMDAR subunit 1 Ab [Titer] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.804 | 0 |
| 42527812 | AMPAR1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.803 | 0 |
| 37174343 | NMDA (N-methyl-D-aspartate) receptor antibody arbitrary concentration in plasma | SNOMED | TRUE |  | 0.802 | 0 |
| 646814 | GABABR IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.801 | 0 |
| 645354 | AMPAR2 IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.801 | 0 |
| 1001879 | GABABR IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.801 | 0 |
| 37171070 | NMDA (N-methyl-D-aspartate) receptor antibody arbitrary concentration in CSF | SNOMED | TRUE |  | 0.799 | 0 |
| 3009831 | Phospholipid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 0 |
| 647636 | AMPAR1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.797 | 0 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.797 | 0 |
| 36659771 | Metabotropic glutamate receptor 1 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.796 | 0 |
| 42529111 | AMPAR2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.796 | 0 |
| 40483325 | Measurement of N-methyl-D-aspartate receptor antibody | SNOMED | TRUE |  | 0.796 | 0 |
| 42528891 | AMPAR1 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.796 | 0 |
| 37172723 | PLA2R (phospholipase A2 receptor) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.792 | 0 |
| 42529108 | GABABR IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.791 | 0 |
| 647173 | GABABR IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.789 | 0 |
| 42527814 | GABABR Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.789 | 0 |
| 1002058 | Metabotropic glutamate receptor 1 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.783 | 0 |
| 36031483 | Glycine receptor alpha-1 subunit IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.781 | 0 |
| 3965069 | GABAAR IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.780 | 0 |
| 3023048 | Platelet Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.766 | 1,020 |
| 1002421 | GABABR IgG Ab [Presence] in Serum or Plasma by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.764 | 0 |
| 1002201 | GABABR IgG Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.763 | 0 |
| 37172900 | PLA2R (phospholipase A2 receptor) antibody arbitrary concentration in plasma | SNOMED | TRUE |  | 0.762 | 0 |
| 1002197 | GABABR Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.762 | 1,980 |
| 648279 | GABABR Ab [Measurement] in Serum | LOINC | FALSE |  | 0.758 | 0 |
| 3965094 | GABAAR IgG Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.757 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6925 | asetyylikoliinireseptori,vasta-aineet |  |  | 114 | 107 | 92% | name | 100 |  |  |  |  |  |  |  |  | Acetylcholine receptor Ab in Serum |
| 6926 | histidyyli-trna-syntetaasi,vasta-aineet,seerumista |  |  | 237 | 224 | 100% | name | 100 |  |  |  | BELOW 22% |  |  |  |  | Jo-1 extractable nuclear Ab in Serum |
| 6927 | li-amparab |  |  | 128 | 125 | 100% | name | 100 |  |  |  | NEG 95% | Li-AMPA-reseptori (GluR1, GluR2), vasta-aineet |  | Cerebrospinal fluid |  | AMPA receptor Ab [Presence] in Cerebral spinal fluid |
| 6928 | li-gabarab |  |  | 126 | 124 | 100% | name | 100 |  |  |  | NEG 95% | Li-GABA-b-reseptori, vasta-aineet |  | Cerebrospinal fluid |  | GABA B receptor Ab [Presence] in Cerebral spinal fluid |
| 6929 | li-nmdarab |  |  | 167 | 161 | 100% | name | 100 |  |  |  | NEG 92% | Li-NMDA-reseptori (NR1), vasta-aineet |  | Cerebrospinal fluid |  | NMDA receptor Ab [Presence] in Cerebral spinal fluid |
| 6930 | maksa-jamunuaismikrosomi,vasta-aineet,seerumista |  |  | 111 | 105 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Liver kidney microsomal Ab [Presence] in Serum |
| 6931 | s-achr-ab | nmol/l | nmol/l | 633 | 561 | 20% | name+unit+values | 4.9 | [0.07, 0.08, 0.09, 0.1, 0.12, 0.25, 1.09, 5.8, 13.84] | AF[,0.25] AM[,0.25] | N[56];A[176];H[58] |  | S -Asetyylikoliinireseptori, vasta-aineet |  | Serum | Antibodies | Acetylcholine receptor Ab [Moles/volume] in Serum |
| 6932 | s-achr-ab |  |  | 2551 | 2410 | 80% | name+values | 94.59 | [0.07, 0.08, 0.08, 0.09, 0.09, 0.1, 0.14, 2.17, 14.2] | AF[,0.25] AM[,0.25] | N[835];A[47] | ABOVE <1%, BELOW 93% | S -Asetyylikoliinireseptori, vasta-aineet |  | Serum | Antibodies | Acetylcholine receptor Ab [Moles/volume] in Serum |
| 6933 | s-amparab |  |  | 176 | 170 | 100% | name | 100 |  |  |  | NEG 71%, BELOW 22% | S -AMPA-reseptori (GluR1, GluR2), vasta-aineet |  | Serum |  | AMPA receptor Ab in Serum |
| 6934 | s-asetyylikoliinireseptori,vasta-aineet |  |  | 107 | 101 | 90% | name | 100 |  |  |  | BELOW 41% |  |  | Serum |  | Acetylcholine receptor Ab in Serum |
| 6935 | s-ccpab | eliau/ml | eliau/ml | 5660 | 5286 | 5% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.4, 1.7, 2.3] | AF[,7] AM[,7] | N[31];H[200] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6936 | s-ccpab | form | form | 446 | 383 | 0% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.3, 1.6, 2.2] | AF[0,6.9] AM[0,6.9] | N[424];A[15] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6937 | s-ccpab | u/ml | u/ml | 40167 | 31859 | 38% | name+unit+values | 0.05 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 2.1, 16] | AF[0.4,7] AM[0.4,7] MF[0.4,7] MM[0.4,7] | N[9999];A[3366];H[1535] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6938 | s-ccpab |  |  | 58708 | 47264 | 56% | name | 100 |  | AF[,7] AM[,7] MF[,7] MM[,7] | N[19815];A[3708];H[522] | ABOVE 4%, BELOW 92% | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6939 | s-fosfolipaasi-a2-reseptori,vasta-aineet |  |  | 114 | 83 | 72% | name | 100 |  |  | N[86] | BELOW 88% |  |  | Serum |  | Phospholipase A2 receptor Ab [Units/volume] in Serum |
| 6940 | s-gabarab |  |  | 188 | 180 | 100% | name | 100 |  |  |  | NEG 72%, BELOW 20% | S -GABA-b-reseptori, vasta-aineet |  | Serum |  | GABA B receptor Ab in Serum |
| 6941 | s-glyrab |  |  | 108 | 105 | 100% | name | 100 |  |  |  | NEG 77% | S -Glysiinireseptori, vasta-aineet |  | Serum |  | Glycine receptor Ab in Serum |
| 6942 | s-histidyyli-trna-syntetaasi,vasta-aineet |  |  | 703 | 623 | 100% | name | 100 |  |  | N[18] | BELOW 11% |  |  | Serum |  | Jo-1 extractable nuclear Ab in Serum |
| 6943 | s-jo1ab | u/ml | u/ml | 162 | 115 | 1% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.7, 1, 7, 19, 52, 92] | AF[,7] AM[,7] | N[8];A[43];H[18] |  | S -Histidyyli-tRNA -syntetaasi, vasta-aineet |  | Serum |  | Jo-1 extractable nuclear Ab [Units/volume] in Serum |
| 6944 | s-jo1ab |  |  | 12731 | 10562 | 99% | name+values | 99.35 | [0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.8, 8.7] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[12] | NEG <1%, BELOW 39% | S -Histidyyli-tRNA -syntetaasi, vasta-aineet |  | Serum |  | Jo-1 extractable nuclear Ab [Units/volume] in Serum |
| 6945 | s-jo1ab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 2%, NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Jo-1 extractable nuclear Ab [Presence] in Serum |
| 6946 | s-lkmab |  |  | 6436 | 4911 | 100% | name | 100 |  | AF[,10] AM[,10] MF[,10] MM[,10] | N[2468] | NEG 35%, BELOW 62% | S -Maksa- ja munuaismikrosomi, vasta-aineet |  | Serum |  | Liver kidney microsomal Ab [Titer] in Serum |
| 6947 | s-lkmab-o |  |  | 3147 | 2270 | 100% | name | 100 |  |  | N[1094] |  |  |  | Serum | Qualitative test (also semi-quantitative) | Liver kidney microsomal Ab [Presence] in Serum |
| 6948 | s-maksa-jamunuaismikrosomi,vasta-aineet |  |  | 161 | 158 | 100% | name | 100 |  | AF[,40] | N[17] | NEG 53%, BELOW 6% |  |  | Serum |  | Liver kidney microsomal Ab in Serum |
| 6949 | s-nmdarab |  |  | 409 | 374 | 100% | name | 100 |  | AF[,10] | N[21] | NEG 72%, BELOW 18% | S -NMDA-reseptori (NR1), vasta-aineet |  | Serum |  | NMDA receptor Ab in Serum |
| 6950 | s-pla2rab | titre | titre | 459 | 55 | 20% | name+unit | 0 |  | AF[,10] AM[,10] | N[27];A[249];H[61] |  | S -Fosfolipaasi-A2-reseptori, vasta-aineet |  | Serum |  | Phospholipase A2 receptor Ab [Titer] in Serum |
| 6951 | s-pla2rab |  |  | 1852 | 1250 | 79% | name | 100 |  | AF[,10] AM[,10] | N[767];A[7] | BELOW 99% | S -Fosfolipaasi-A2-reseptori, vasta-aineet |  | Serum |  | Phospholipase A2 receptor Ab [Titer] in Serum |
| 6952 | s-sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 2385 | 2215 | 51% | name+unit+values | 0.04 | [0.7, 0.8, 1, 1.1, 1.2, 1.3, 1.5, 2, 19] | AF[0,7] AM[0,7] | N[161];A[295];H[13] | POS <1%, NEG 9% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6953 | s-sitrulliinipeptidi,vasta-aineet |  |  | 2289 | 2149 | 49% | name | 100 |  | AF[,7] AM[0,7] | N[169];A[51] | POS <1%, NEG <1%, ABOVE 5%, BELOW 57% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6954 | s-syklinensitrullinoitupeptidi,vasta-aineet |  |  | 599 | 585 | 96% | name | 100 |  | AF[,7] AM[,7] | N[158] | BELOW 99% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6955 | s-tsh-reseptori,vasta-aineet | iu/l | iu/l | 681 | 437 | 48% | name+unit+values | 0 | [1.8, 2, 2.3, 2.6, 3.1, 3.4, 4.1, 5.9, 11] | AF[,2.9] | A[320];H[31] |  |  |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 6956 | s-tsh-reseptori,vasta-aineet |  |  | 744 | 640 | 52% | name | 100 |  | AF[,2.9] AM[,2.9] | N[75] | BELOW 66% |  |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 6957 | s-tshrab | iu/l | iu/l | 10816 | 5490 | 45% | name+unit+values | 0.31 | [1.7, 2.1, 2.6, 3.1, 3.5, 4.3, 5.4, 8, 14] | AF[0,2.9] AM[0,2.9] MF[,2.9] MM[,2.9] | N[779];A[4235];H[2761] |  | S -TSH-reseptori, vasta-aineet |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 6958 | s-tshrab | u/l | u/l | 1279 | 745 | 5% | name+unit+values | 0 | [0.5, 0.6, 0.9, 1.3, 1.8, 2.5, 3.7, 5.5, 10] | AF[,0.4] AM[,0.4] MF[,0.4] MM[,0.4] | N[26];A[1043];H[123] |  | S -TSH-reseptori, vasta-aineet |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 6959 | s-tshrab |  |  | 12010 | 8768 | 50% | name | 100 |  | AF[0,2.9] AM[,2.9] MF[,2.9] MM[,2.9] | N[4148];A[173];H[47] | ABOVE 2%, BELOW 95% | S -TSH-reseptori, vasta-aineet |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 6960 | sitruliinipeptidi,vasta-aineet | u/ml | u/ml | 613 | 589 | 95% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.7] | AF[,7] AM[,7] | N[599];H[14] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6961 | sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 593 | 557 | 71% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2.1] | AF[0.4,] AM[0.4,] | N[69];A[31] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6962 | sitrulliinipeptidi,vasta-aineet |  |  | 237 | 214 | 29% | name | 100 |  |  | A[31] | ABOVE 13%, BELOW 57% |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6963 | sitrulliinipeptidi,vasta-aineet,seerumista | u/ml | u/ml | 800 | 713 | 97% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.4, 1.7, 2.3] |  | A[36] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6964 | tsh-reseptori,vasta-aineet | iu/l | iu/l | 161 | 130 | 67% | name+unit+values | 0 | [1.6, 1.8, 2, 2.1, 2.3, 2.7, 3.2, 3.7, 4.7] |  | A[50] |  |  |  |  |  | Thyrotropin receptor Ab [Units/volume] in Serum |

