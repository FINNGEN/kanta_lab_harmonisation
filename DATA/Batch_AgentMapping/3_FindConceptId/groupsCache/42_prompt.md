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
Here is group 42.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,062,850 |
| 3029306 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 85,140 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,062,860 |
| 3019464 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 87,190 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 143,900 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 1.000 | 3,403,090 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 44816653 | Placental growth factor [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.981 | 0 |
| 3033203 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.968 | 2,067,450 |
| 3013702 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.964 | 3,226,740 |
| 1259807 | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum | LOINC | TRUE | % | 0.959 | 0 |
| 3042462 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.954 | 0 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.954 | 404,140 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3019240 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.951 | 63,360 |
| 3004529 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.950 | 194,680 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.944 | 0 |
| 42529590 | Platelet-derived growth factor receptor Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.941 | 0 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.940 | 0 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 554,860 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.932 | 3,062,840 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.932 | 2,510 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 529,850 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.930 | 84,960 |
| 3032759 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.926 | 19,920 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.923 | 13,990 |
| 3028593 | House dust Hausstaub IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 0 |
| 3033333 | House dust AP IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 4,990 |
| 3966585 | Oxygen/Gas total [Partial pressure] adjusted to patient's actual temperature in Arterial blood and Inhaled gas | LOINC | TRUE | mm[Hg] | 0.907 | 0 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 5,030 |
| 3029246 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.902 | 0 |
| 3023560 | House dust Greer IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 22,230 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3053227 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.898 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.898 | 22,460 |
| 3052598 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.897 | 0 |
| 43055280 | Platelet-derived growth factor receptor IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.888 | 20,710 |
| 3014146 | American house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.885 | 0 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.884 | 2,047,740 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.883 | 0 |
| 1617447 | pH of Central venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.883 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.883 | 404,160 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.879 | 67,960 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.874 | 0 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 8,420 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.869 | 2,658,390 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.866 | 8,120 |
| 3022426 | Pepsinogen II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.863 | 22,490 |
| 42529589 | Platelet-derived growth factor receptor Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [iU]/L | 0.863 | 0 |
| 3030894 | Polymorphonuclear cells [#/volume] in Body fluid | LOINC | FALSE |  | 0.863 | 30,340 |
| 3033888 | Pepsinogen I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.861 | 22,490 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.860 | 6,450 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3031767 | Vascular endothelial growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.851 | 16,400 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 14,500 |
| 3013364 | Pepsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.846 | 14,780 |
| 44786800 | Granulocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.844 | 186,000 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.842 | 28,650 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 14,560 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3032186 | pH of Venous cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.835 | 0 |
| 43055310 | Granulocytes/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.834 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.834 | 14,850 |
| 46235359 | Vascular endothelial growth factor A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.833 | 17,700 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.831 | 8,540 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.831 | 0 |
| 3049451 | pH of Cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.822 | 0 |
| 3005627 | Granulocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.821 | 56,710 |
| 42869453 | Granulocytes/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.821 | 1,800 |
| 1616748 | Vascular endothelial growth factor C [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.821 | 0 |
| 40764019 | European house dust mite IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.821 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.820 | 25,690 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 4304626 | House dust specific IgE antibody measurement | SNOMED | TRUE |  | 0.819 | 0 |
| 3015292 | Granulocytes [Presence] in Synovial fluid by Wright stain | LOINC | TRUE |  | 0.818 | 0 |
| 40764035 | House dust Greer IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.818 | 0 |
| 37174403 | sFlt-1 (soluble fms-like tyrosine kinase 1)/PlGF (placental growth factor) mass concentration ratio in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3013427 | Granulocytes [Presence] in Body fluid by Wright stain | LOINC | TRUE |  | 0.816 | 0 |
| 4303717 | House dust (Greer Labs) specific IgE antibody measurement | SNOMED | TRUE |  | 0.816 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.816 | 11,070 |
| 42529047 | Vascular endothelial growth factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 0 |
| 1617671 | Fibroblast growth factor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.813 | 0 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.812 | 0 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.812 | 8,540 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.812 | 31,430 |
| 42529058 | PL-7 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.811 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.806 | 1,537,530 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 12,370 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.802 | 680,130 |
| 4017223 | Pepsinogen I measurement | SNOMED | TRUE |  | 0.801 | 0 |
| 4189086 | House dust (Hollister-Stier Labs) specific IgE antibody measurement | SNOMED | TRUE |  | 0.801 | 0 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.801 | 0 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 4020557 | Pepsinogen II measurement | SNOMED | TRUE |  | 0.799 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.799 | 682,320 |
| 3034260 | Hydrogen ion [Moles/volume] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | nmol/L | 0.799 | 0 |
| 42869455 | Granulocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.796 | 1,400 |
| 3044767 | Platelet glycoprotein Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.795 | 9,980 |
| 3038198 | Pepsinogen [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.794 | 0 |
| 1617162 | Platelet-derived growth factor B+BB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.790 | 0 |
| 3034423 | Pepsinogen I [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.789 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.788 | 3,876,790 |
| 3032767 | Platelet glycoprotein IIb/IIIa Ab [Presence] in Serum | LOINC | TRUE |  | 0.786 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 21492672 | Hepatocyte growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.783 | 0 |
| 3002728 | Epidermal growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.781 | 57,770 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 1617222 | Ryanodine receptor Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.780 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.779 | 28,990,570 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.776 | 397,450 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 40760552 | Platelet Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.769 | 0 |
| 3033365 | Platelet IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.769 | 5,390 |
| 3049325 | Muscle specific receptor tyrosine kinase Ab [Presence] in Serum | LOINC | TRUE |  | 0.764 | 71,380 |
| 3052587 | Platelet glycoprotein IIb/IIIa Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.760 | 11,710 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.759 | 0 |
| 3000219 | Insulin receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.756 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.754 | 409,190 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.750 | 190,160 |
| 1091223 | PL-12 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.750 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.746 | 0 |
| 4021127 | Pepsinogen measurement | SNOMED | TRUE |  | 0.745 | 0 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 647596 | PL-7 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.742 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.740 | 1,610 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.738 | 98,550 |
| 3051588 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum | LOINC | TRUE |  | 0.737 | 0 |
| 1091206 | PL-7 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.737 | 0 |
| 40757292 | Cytoplasmic Ab pattern.PL-7+PL-12 [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.736 | 0 |
| 3021925 | Trypsin+Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.733 | 0 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 745556 | Obstetrics (preeclampsia), sflt-1/plgf ratio, immunoassay, utilizing serum or plasma, reported as a value (Deprecated) | CPT4 | TRUE |  | 0.716 | 0 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 745514 | Obstetrics (preeclampsia), biochemical assay of soluble fms-like tyrosine kinase 1 (sFlt-1) and placental growth factor (PlGF), serum, ratio reported for sFlt-1/PlGF, with risk of progression for preeclampsia with severe features within 2 weeks | CPT4 | TRUE |  | 0.692 | 0 |
| 1616827 | Angiopoietin receptor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.674 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.671 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.670 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.660 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.638 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 43055249 | Skin assessment panel | LOINC | TRUE |  | 0.627 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1939 | -pdgfr(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 100% |  |  |  |  | Platelet derived growth factor receptor Ab [Presence] in Serum by Immunoblot |
| 1940 | -pl-12 |  |  | 867 | 759 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | PL-12 (alanyl-tRNA synthetase) Ab [Presence] in Serum |
| 1941 | -pl-7 |  |  | 867 | 759 | 100% | name | 100 |  |  | A[20] | POS 3%, NEG 97% |  |  |  |  | PL-7 (threonyl-tRNA synthetase) Ab [Presence] in Serum |
| 1942 | ab-pco2(t) | kpa | kpa | 5147 | 1547 | 98% | name+unit+values | 0 | [3.8, 4.2, 4.53, 4.8, 5, 5.3, 5.6, 6.1, 7.1] | AF[4.5,6] AM[4.5,6] | A[2480] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 1943 | ab-pco2(t) |  |  | 127 | 103 | 2% | name | 70.08 |  | AF[4.5,6] AM[4.5,6] | A[25] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 1944 | ab-ph(t) |  |  | 5275 | 1584 | 100% | name+values | 1.73 | [7.31, 7.37, 7.4, 7.42, 7.43, 7.45, 7.46, 7.48, 7.5] | AF[7.35,7.45] AM[7.35,7.45] | A[2407] |  |  |  | Arterial blood |  | pH adjusted to patient's actual temperature in Arterial blood |
| 1945 | ab-po2(t) | kpa | kpa | 5149 | 1547 | 98% | name+unit+values | 0 | [7.6, 8.6, 9.3, 9.9, 10.5, 11.2, 12, 13.1, 15.1] | AF[11,14.4] AM[11,14.4] | A[3499] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 1946 | ab-po2(t) |  |  | 123 | 100 | 2% | name | 69.92 |  | AF[11,14.4] AM[11,14.4] | A[34] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 1947 | p-pg1/pg2 |  |  | 214 | 208 | 100% | name+values | 3.27 | [5.71, 7.28, 7.9, 8.44, 9.13, 9.67, 10.2, 11.31, 12.54] |  | N[15] |  |  |  | Plasma |  | Pepsinogen I/Pepsinogen II [Ratio] in Serum or Plasma |
| 1948 | pdgfr |  |  | 466 | 436 | 100% | name | 100 |  |  |  |  |  |  |  |  | Platelet derived growth factor receptor Ab [Presence] in Serum |
| 1949 | ph(akt) | ph | ph | 16095 | 6589 | 98% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  | N[776] |  |  |  |  |  | pH of Blood |
| 1950 | ph(akt) |  |  | 402 | 273 | 2% | name | 95.52 |  |  |  |  |  |  |  |  | pH of Blood |
| 1951 | phakt. | ph | ph | 142 | 76 | 100% | name+unit+values | 0 | [7.35, 7.37, 7.38, 7.39, 7.4, 7.4, 7.42, 7.43, 7.44] |  |  |  |  |  |  |  | pH of Blood |
| 1952 | polynuk | osuus | osuus | 181 | 148 | 73% | name+unit+values | 0 | [0.03, 0.05, 0.09, 0.14, 0.17, 0.25, 0.43, 0.63, 0.82] |  |  |  |  |  |  |  | Polymorphonuclear cells/Leukocytes in Body fluid |
| 1953 | pt-polambl |  |  | 350 | 341 | 100% | name | 100 |  |  | N[9] |  |  |  | Patient |  | Polysomnography panel |
| 1954 | pt-polambs |  |  | 698 | 695 | 100% | name | 100 |  |  | N[43] |  |  |  | Patient |  | Sleep study panel |
| 1955 | pöly-er |  |  | 123 | 108 | 100% | name | 100 |  |  |  |  |  |  |  |  | House dust IgE panel - Serum |
| 1956 | s-flt/pgf |  |  | 326 | 204 | 100% | name+values | 1.23 | [2.25, 4.49, 7.49, 14.06, 24.98, 41.76, 56.32, 84.19, 135.5] |  |  |  |  |  | Serum |  | Fms-like tyrosine kinase-1.soluble/Placental growth factor [Ratio] in Serum or Plasma |
| 1957 | s-ph(akt) | ph | ph | 116414 | 29619 | 99% | name+unit+values | 0.44 | [7.34, 7.36, 7.38, 7.39, 7.4, 7.41, 7.42, 7.43, 7.45] |  | N[1883] |  |  |  | Serum |  | pH of Serum or Plasma |
| 1958 | s-ph(akt) |  |  | 1357 | 1036 | 1% | name | 100 |  |  | N[10] |  |  |  | Serum |  | pH of Serum or Plasma |
| 1959 | s-pl12-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | PL-12 (alanyl-tRNA synthetase) Ab [Presence] in Serum |
| 1960 | s-plgf | ng/l | ng/l | 289 | 185 | 100% | name+unit+values | 0 | [58.5, 79.1, 106.6, 128, 157, 207, 288, 412, 651] |  |  |  |  |  | Serum |  | Placental growth factor [Mass/volume] in Serum or Plasma |
| 1961 | s-pöly-s | u/ml | u/ml | 165 | 144 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.07, 0.1, 0.28, 1.04, 9.36] |  | A[48] |  |  |  | Serum | Stimulation, stimulated | House dust IgE Ab [Units/volume] in Serum |
| 1962 | s-pölyryh | u/ml | u/ml | 228 | 225 | 64% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.07, 0.12, 0.36, 1.24, 3.44, 10] | AF[,0.35] AM[,0.35] | A[48];H[44] |  |  |  | Serum |  | House dust mix IgE Ab [Units/volume] in Serum |
| 1963 | s-pölyryh |  |  | 129 | 128 | 36% | name+values | 38.76 | [0.02, 0.03, 0.05, 0.06, 0.11, 0.25, 0.78, 4.02, 21.2] | AF[0,0.35] | A[16];H[14] | BELOW 35% |  |  | Serum |  | House dust mix IgE Ab [Units/volume] in Serum |
| 1964 | s-pölyt | u/ml | u/ml | 223 | 223 | 45% | name+unit+values | 0 | [0.14, 0.21, 0.42, 0.87, 1.5, 2.5, 4.49, 10, 17.1] |  | N[20];A[36];H[124] |  |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 1965 | s-pölyt |  |  | 272 | 254 | 55% | name | 100 |  |  | N[91] | BELOW 93% |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 1966 | sy-polymor | osuus | osuus | 274 | 188 | 77% | name+unit+values | 0 | [0.14, 0.35, 0.48, 0.62, 0.72, 0.8, 0.87, 0.91, 0.94] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/Leukocytes in Synovial fluid |
| 1967 | u-ph-0 |  |  | 1802 | 446 | 100% | name+values | 4.94 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] | AF[5,7] AM[5,7] | N[1719];A[74] |  |  |  | Urine |  | pH of Urine by Test strip |
| 1968 | u-ph-huu |  |  | 13759 | 5238 | 100% | name+values | 3.15 | [5, 5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5] |  | N[4021] | ABOVE <1% |  |  | Urine |  | pH of Urine by Test strip |
| 1969 | u-ph-hy |  |  | 2442 | 1331 | 100% | name+values | 0.25 | [5.5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 1970 | u-ph. |  |  | 25786 | 11483 | 100% | name+values | 1.59 | [5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  | N[6983] | ABOVE <1% |  |  | Urine |  | pH of Urine by Test strip |
| 1971 | u-phhu |  |  | 214 | 141 | 100% | name | 90.19 |  |  | N[14];A[8] |  |  |  | Urine |  | pH of Urine |
| 1972 | u-phv |  |  | 737 | 515 | 100% | name+values | 0.27 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 1973 | zb-pco2(t) | kpa | kpa | 157 | 17 | 100% | name+unit | 0 |  |  |  |  |  |  | Central blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood |
| 1974 | zb-ph(t) |  |  | 158 | 17 | 100% | name | 0.63 |  |  | A[30] |  |  |  | Central blood |  | pH adjusted to patient's actual temperature in Mixed venous blood |
| 1975 | zb-po2(t) | kpa | kpa | 157 | 17 | 100% | name+unit | 0 |  |  | A[124] |  |  |  | Central blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood |

