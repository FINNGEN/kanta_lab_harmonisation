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
Here is group 197.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 0.983 | 3,660 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.975 | 32,580 |
| 42868691 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | pmol/L | 0.948 | 0 |
| 3008486 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.944 | 1,747,240 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3026989 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.932 | 153,240 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.922 | 0 |
| 3024675 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | ng/L | 0.921 | 186,110 |
| 3014620 | Thyroxine (T4) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.917 | 16,320 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3010657 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | ng/L | 0.909 | 43,110 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3008304 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.897 | 8,360 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.897 | 3,283,860 |
| 3008598 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.896 | 29,415,200 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.890 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3026925 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.884 | 4,863,590 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 42529232 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.880 | 0 |
| 42529255 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.876 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.872 | 7,350 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3966641 | Thyroxine.free.gestational [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.865 | 0 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.864 | 0 |
| 3036566 | Thyroxine binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 0 |
| 3027828 | Triiodothyronine (T3).reverse [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 1,580 |
| 3016991 | Thyroxine (T4) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.859 | 7,550,590 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 40761932 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.850 | 0 |
| 42529254 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.849 | 0 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 3010340 | Triiodothyronine (T3) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.844 | 3,023,810 |
| 42529231 | Thyroxine (T4) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.843 | 0 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.839 | 0 |
| 647113 | Triiodothyronine (T3) Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.832 | 0 |
| 40761934 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.829 | 1,260 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 42529256 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.803 | 62,250 |
| 42529233 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.802 | 502,830 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8630 | p-t3-v | pmol/l | pmol/l | 87185 | 23356 | 99% | name+unit+values | 0.04 | [3.5, 3.8, 4.1, 4.3, 4.6, 4.8, 5.1, 5.5, 6.2] | AF[3.1,6.8] AM[3.1,6.8] MF[2.6,6] MM[2.6,6] | N[21329];A[7221];L[575];H[2877] |  | P -Trijodityroniini, vapaa |  | Plasma | Free or unconjugated | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8631 | p-t3-v |  |  | 1023 | 798 | 1% | name | 100 |  | AF[2.6,6.3] AM[2.6,6.3] | A[198];L[70];H[45] | ABOVE 6%, BELOW 24% | P -Trijodityroniini, vapaa |  | Plasma | Free or unconjugated | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8632 | p-t4-v | pmol/l | pmol/l | 1186699 | 282178 | 98% | name+unit+values | 0.01 | [12, 13, 14, 14.7, 15.3, 16, 17, 18, 19.6] | AF[11,22] AM[11,22] MF[11,21] MM[11,21] | N[343489];A[56460];AA[9];L[8558];LL[26];H[10561];HH[285] |  | P -Tyroksiini, vapaa |  | Plasma | Free or unconjugated | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8633 | p-t4-v |  |  | 21077 | 13804 | 2% | name | 100 |  | AF[10.2,21] AM[10.2,21] MF[10.2,21] | N[733];A[714];L[120];LL[100];H[16] | ABOVE <1%, BELOW 2% | P -Tyroksiini, vapaa |  | Plasma | Free or unconjugated | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8634 | p-trijodityroniini,vapaa | pmol/l | pmol/l | 887 | 465 | 92% | name+unit+values | 0 | [3.6, 3.9, 4.2, 4.4, 4.6, 4.7, 4.9, 5.2, 5.6] | AF[3.1,6.8] AM[3.1,6.8] | N[374];A[44];L[8];H[7] |  |  |  | Plasma |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8635 | p-trijodityroniini,vapaa,plasmasta | pmol/l | pmol/l | 685 | 296 | 100% | name+unit+values | 0 | [3.8, 4.2, 4.4, 4.6, 4.8, 5, 5.2, 5.5, 6.3] | AF[2.6,6] | N[29];A[67] |  |  |  | Plasma |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8636 | p-tyroksiini,vapaa | pmol/l | pmol/l | 43759 | 25054 | 100% | name+unit+values | 0 | [12.8, 14, 14.6, 15.1, 16, 16.7, 17.4, 18.3, 20] | AF[11,22] AM[11,22] MF[11,23] | N[20876];A[1664];L[230];H[393] |  |  |  | Plasma |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8637 | p-tyroksiini,vapaa |  |  | 120 | 98 | 0% | name | 100 |  | AF[11,23] AM[11,23] | A[20] | BELOW 16% |  |  | Plasma |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8638 | p-tyroksiini,vapaa(ko) | pmol/l | pmol/l | 214 | 153 | 100% | name+unit+values | 0 | [13, 13, 14, 14, 15, 16, 16, 17, 18] | AF[10.2,21] AM[10.2,21] |  |  |  |  | Plasma |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8639 | p-tyroksiini,vapaa(pi) | pmol/l | pmol/l | 114 | 88 | 100% | name+unit+values | 0 | [8.9, 9.2, 9.8, 10.2, 10.6, 11.1, 11.5, 12.1, 13.3] | AF[7,16] AM[7,16] |  |  |  |  | Plasma |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8640 | s-t3-v | pmol/l | pmol/l | 20430 | 8986 | 92% | name+unit+values | 0 | [3.7, 4, 4.3, 4.5, 4.7, 4.9, 5.1, 5.4, 6] | AF[3.5,6.5] AM[3.5,6.5] MF[3.2,6.5] | N[4448];A[1410];L[151];H[513] |  | S -Trijodityroniini, vapaa |  | Serum | Free or unconjugated | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8641 | s-t3-v |  |  | 1716 | 1016 | 8% | name+values | 53.9 | [3.5, 3.8, 4.1, 4.3, 4.5, 4.7, 4.9, 5.2, 6] | AF[3.2,6.5] AM[3.2,6.5] | N[24];A[199];L[28];H[39] | ABOVE 2%, BELOW <1% | S -Trijodityroniini, vapaa |  | Serum | Free or unconjugated | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8642 | s-t3-vdi | pmol/l | pmol/l | 576 | 492 | 80% | name+unit+values | 0 | [4.1, 4.5, 4.8, 5, 5.3, 5.5, 5.8, 6.2, 6.9] | AF[3.5,7.5] AM[3.5,7.5] | N[162];A[37];L[7];H[19] |  | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma by Dialysis |
| 8643 | s-t3-vdi |  |  | 143 | 109 | 20% | name+values | 15.38 | [4, 4.5, 4.8, 5, 5.2, 5.3, 5.6, 6, 6.4] | AF[3.5,7.5] AM[3.5,7.5] | N[11];A[12] | BELOW 4% | S -Trijodityroniini, vapaa, dialyysimenetelmä |  | Serum |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma by Dialysis |
| 8644 | s-t4-v | pmol/l | pmol/l | 273104 | 125040 | 96% | name+unit+values | 0 | [11, 12, 12.8, 13, 14, 14.36, 15, 16, 17.4] | AF[10,21] AM[10,21] MF[10,21] MM[10,21] | N[84633];A[1728];L[2965];H[3362] |  | S -Tyroksiini, vapaa |  | Serum | Free or unconjugated | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8645 | s-t4-v |  |  | 11016 | 8414 | 4% | name | 100 |  | AF[9,19] AM[9,19] | N[8208];A[23];L[79] | BELOW <1% | S -Tyroksiini, vapaa |  | Serum | Free or unconjugated | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8646 | s-t4-vdi | pmol/l | pmol/l | 1969 | 1406 | 82% | name+unit+values | 0.2 | [9.7, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[231];A[134];L[8];H[38] |  | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  | Thyroxine.free [Moles/volume] in Serum or Plasma by Dialysis |
| 8647 | s-t4-vdi |  |  | 421 | 316 | 18% | name+values | 19.71 | [9.5, 11, 12, 14, 15, 16, 17, 18, 21] | AF[8,21] AM[8,21] | N[10];A[56] | BELOW 7% | S -Tyroksiini, vapaa, dialyysimenetelmä |  | Serum |  | Thyroxine.free [Moles/volume] in Serum or Plasma by Dialysis |
| 8648 | s-testo | nmol/l | nmol/l | 96487 | 41948 | 93% | name+unit+values | 0.02 | [1.8, 6.8, 9.1, 11, 13, 14.9, 17, 20, 24.7] | AF[0.4,2] AM[10,38] MF[0.4,2] MM[10,38] | N[26050];A[16355];L[11107];H[1829] |  | S -Testosteroni |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8649 | s-testo |  |  | 6963 | 4275 | 7% | name | 100 |  | AF[0.4,2] AM[10,38] | N[326];A[1916];L[2091];H[102] | ABOVE 4%, BELOW 59% | S -Testosteroni |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8650 | s-testo-v | pmol/l | pmol/l | 1396 | 1083 | 75% | name+unit+values | 0 | [12, 20.1, 25.3, 29.5, 34.3, 41.8, 56.2, 121, 214] | AF[2.9,11.8] AM[24.3,104] | N[93];A[253];L[91];H[74] |  | S -Testosteroni, vapaa |  | Serum | Free or unconjugated | Testosterone.free [Moles/volume] in Serum or Plasma |
| 8651 | s-testo-v |  |  | 449 | 253 | 24% | name+values | 62.81 | [15.3, 20.8, 27, 41.6, 82, 104, 145, 175, 244] | AM[135,360] | N[42];A[86] | BELOW 2% | S -Testosteroni, vapaa |  | Serum | Free or unconjugated | Testosterone.free [Moles/volume] in Serum or Plasma |
| 8652 | s-testosteroni | nmol/l | nmol/l | 1119 | 730 | 97% | name+unit+values | 0.18 | [4.7, 7.2, 9.1, 11, 13, 14.7, 17, 20, 24] | AF[0.4,2] AM[10,38] | N[609];A[200];L[141];H[13] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8653 | s-testosteroni,herkkä | nmol/l | nmol/l | 166 | 158 | 90% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 10.8] | AM[10,38] | N[153] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8654 | s-testosteroni,seerumista | nmol/l | nmol/l | 596 | 357 | 79% | name+unit+values | 0 | [1.9, 5.5, 8.3, 10.1, 12, 14.3, 16.9, 19.8, 25.4] | AM[10,38] | N[12];A[217] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8655 | s-testosteroni,seerumista |  |  | 154 | 95 | 21% | name | 100 |  |  | A[137] | BELOW 23% |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8656 | s-testosteroni,vapaa,laskettu | pmol/l | pmol/l | 3508 | 2575 | 97% | name+unit+values | 0 | [127, 162, 184, 205, 225, 245, 271, 300, 361] | AF[9,30] AM[220,800] | N[1931];A[165];L[1265];H[19] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8657 | s-testosteroni,vapaa,laskettu |  |  | 119 | 99 | 3% | name | 74.79 |  |  | N[43];A[7] | ABOVE 31%, BELOW 10% |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8658 | s-testosteroni,vapaa,laskettuimmunok | pmol/l | pmol/l | 1557 | 1370 | 99% | name+unit+values | 0 | [133, 165, 186, 202, 219, 237, 260, 293, 340] | AF[9,30] AM[220,800] | N[794];L[755];H[8] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8659 | s-testosteronivapaalaskettu | pmol/l | pmol/l | 102 | 77 | 100% | name+unit+values | 0 | [45, 132, 155, 185, 208, 231, 255, 284, 340] | AF[9,30] AM[155,800] | N[81];A[21] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8660 | s-testosterooni,vapaa,lask. | pmol/l | pmol/l | 209 | 143 | 100% | name+unit+values | 0 | [107, 141, 162, 181, 195, 215, 234, 276, 330] |  | N[153] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8661 | s-testostervapaalaske | pmol/l | pmol/l | 208 | 138 | 100% | name+unit+values | 0 | [128, 155, 182, 203, 226, 254, 281, 329, 431] | AF[9,30] AM[220,800] | N[112] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8662 | s-testovl | pmol/l | pmol/l | 16124 | 9269 | 87% | name+unit+values | 0.09 | [81, 128, 153, 174, 196, 219, 246, 284, 364] | AF[9,30] AM[155,800] | N[2537];A[2255];L[3081];H[164] |  | S -Testosteroni, vapaa, laskettu |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8663 | s-testovl |  |  | 2320 | 1476 | 13% | name+values | 66.47 | [80, 126, 152, 175, 193, 215, 239, 278, 354] | AF[9,30] AM[155,800] | N[529];A[191];L[149];H[32] | ABOVE 2%, BELOW 1% | S -Testosteroni, vapaa, laskettu |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8664 | s-tyroksiini,vapaa | pmol/l | pmol/l | 697 | 522 | 99% | name+unit+values | 0.14 | [12, 12.9, 13.55, 14, 14.66, 15.34, 15.93, 16.9, 18.3] | AF[10,21] AM[10,21] | N[674] |  |  |  | Serum |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8665 | testosteroni | nmol/l | nmol/l | 249 | 156 | 86% | name+unit+values | 0 | [7.9, 10.2, 12, 13.5, 15.2, 17.2, 19.4, 22.5, 29.1] | AF[0.4,2] AM[10,38] | N[200];A[49] |  |  |  |  |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8666 | testosteroni,herkkä | nmol/l | nmol/l | 128 | 99 | 100% | name+unit+values | 0 | [2.7, 7.6, 9.5, 10.8, 12.2, 14, 17.2, 21.9, 24.9] | AM[10,38] | N[88];L[32] |  |  |  |  |  | Testosterone [Moles/volume] in Serum or Plasma |
| 8667 | testosteroni,vapaalask | pmol/l | pmol/l | 1066 | 805 | 99% | name+unit+values | 0 | [117, 155, 178, 200, 223, 246, 271, 319, 407] | AM[155,800] | N[880];L[161];H[25] |  |  |  |  |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8668 | testosteroni,vapaalaskettu | pmol/l | pmol/l | 586 | 339 | 85% | name+unit+values | 0 | [112, 153, 180, 205, 229, 259, 292, 351, 449] | AF[9,30] AM[155,800] | N[387];A[175] |  |  |  |  |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8669 | testosteroni,vapaalaskettu |  |  | 103 | 69 | 15% | name | 100 |  |  | N[90] |  |  |  |  |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 8670 | trijodityroniini,vapaa | pmol/l | pmol/l | 591 | 292 | 93% | name+unit+values | 0 | [3.4, 3.8, 4.1, 4.3, 4.5, 4.7, 4.9, 5.4, 5.8] | AF[3.1,6.8] AM[3.1,6.8] | N[102];A[49] |  |  |  |  |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8671 | trijodityroniini,vapaa(t3v) | pmol/l | pmol/l | 491 | 318 | 99% | name+unit+values | 0 | [3.8, 4, 4.2, 4.4, 4.6, 4.8, 5, 5.3, 5.8] | AF[3.1,6.8] AM[3.1,6.8] | N[466];A[25] |  |  |  |  |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 8672 | tyreotropiini,plasmasta,erimenetelmällä | mu/l | mu/l | 120 | 88 | 70% | name+unit+values | 0 | [1.1, 1.7, 2.5, 3, 3.9, 5.4, 6.7, 8.5, 11.1] |  | A[56] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 8673 | tyroksiini,vapaa | pmol/l | pmol/l | 808 | 704 | 56% | name+unit+values | 0 | [12.6, 13.7, 14.3, 15, 15.7, 16.3, 17.1, 18, 19.1] | AF[11,22] AM[11,22] | N[761];A[47] |  |  |  |  |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8674 | tyroksiini,vapaa |  |  | 643 | 224 | 44% | name | 100 |  |  | N[305] |  |  |  |  |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8675 | tyroksiini,vapaa(t4v) | pmol/l | pmol/l | 782 | 578 | 94% | name+unit+values | 0 | [12.9, 13.6, 14.3, 15, 15.6, 16.2, 17, 18.1, 19.7] | AF[11,22] AM[11,22] | N[748];A[34] |  |  |  |  |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8676 | tyroksiini,vapaa,plasmasta | pmol/l | pmol/l | 180 | 107 | 100% | name+unit+values | 0 | [12.5, 13.6, 14, 14.6, 15.3, 15.9, 16.8, 17.8, 19] | AF[11.5,22.7] AM[11.5,22.7] | N[169] |  |  |  |  |  | Thyroxine.free [Moles/volume] in Serum or Plasma |
| 8677 | tyroksiini,vapaaseerumista | pmol/l | pmol/l | 136 | 87 | 100% | name+unit+values | 0 | [12.8, 14.6, 15.1, 15.8, 16.3, 16.9, 17.8, 18.6, 20.1] | AF[11.5,22.7] AM[11.5,22.7] | N[125];A[11] |  |  |  |  |  | Thyroxine.free [Moles/volume] in Serum or Plasma |

