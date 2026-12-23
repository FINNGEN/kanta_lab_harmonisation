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
Here is group 103.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041293 | ARIPiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 0 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 607590 | Body height | SNOMED | TRUE |  | 1.000 | 7,489,310 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 1469793 | Spermatozoa [#] in Semen | LOINC | TRUE | 10*6 | 1.000 | 0 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 1.000 | 52,490 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 3001894 | Volume of Semen | LOINC | TRUE | mL | 1.000 | 73,370 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 9,620 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.936 | 0 |
| 3012767 | Neuronal Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 3026240 | Neuronal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 44816822 | ARIPiprazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.929 | 0 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 21491453 | ARIPiprazole [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 0 |
| 646969 | Neuronal Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.913 | 0 |
| 646079 | Neuronal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3025275 | Neuronal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3046854 | Neuronal IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 0 |
| 3029083 | Spermatozoa Motile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.898 | 44,440 |
| 36659620 | Liver diseases autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.897 | 0 |
| 646343 | ARIPiprazole [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.895 | 2,420 |
| 3030628 | Neuronal nuclear type 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 5,380 |
| 3026305 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 21492422 | ARIPiprazole [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.888 | 0 |
| 3007902 | Neuronal Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 3964621 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.888 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.887 | 0 |
| 3032813 | Neuronal nuclear type 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.887 | 6,720 |
| 43055144 | Spermatozoa [#] in Semen --post ejaculate | LOINC | TRUE | 10*6 | 0.885 | 14,940 |
| 3040432 | Spermatozoa [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.879 | 0 |
| 3013435 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.876 | 0 |
| 645540 | Spermatozoa Motile [#] in Semen | LOINC | FALSE |  | 0.874 | 0 |
| 21494110 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3044947 | aPTT.lupus sensitive in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.870 | 11,420 |
| 3051230 | Paraneoplastic Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.869 | 0 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3050238 | Crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.867 | 29,520 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 1617607 | Gastrointestinal dysmotility autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3015514 | Body height --standing | LOINC | TRUE |  | 0.859 | 0 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 3031705 | Inflammatory bowel disease Ab panel - Serum | LOINC | TRUE |  | 0.857 | 1,120 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.856 | 142,730 |
| 3008919 | Primary Spermatocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.856 | 0 |
| 3036684 | Cells other than spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 3022981 | Spermatogonia [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.854 | 0 |
| 1761539 | Cariprazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.854 | 0 |
| 3048015 | Spermatozoa [#/volume] in Semen --pre washing | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 36304010 | Dehydroaripiprazole [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.850 | 0 |
| 4177340 | Body height measure | SNOMED | TRUE |  | 0.849 | 6,959,870 |
| 3044009 | aPTT.lupus sensitive (LA screen) | LOINC | TRUE | s | 0.849 | 285,390 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 40761995 | Spermatozoa Progressive [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 4093975 | Standing height | SNOMED | TRUE |  | 0.844 | 0 |
| 3023540 | Body height Measured | LOINC | TRUE |  | 0.843 | 10,059,280 |
| 3019448 | Volume of Seminal plasma | LOINC | TRUE | mL | 0.843 | 0 |
| 3038606 | aPTT.lupus insensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.843 | 0 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 3003771 | Antithrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.842 | 114,000 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.841 | 16,880 |
| 40763938 | Paraneoplastic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.841 | 3,100 |
| 36031617 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.841 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.839 | 0 |
| 36032410 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.838 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 3019171 | Body height Stated | LOINC | TRUE |  | 0.835 | 506,340 |
| 3044609 | Paraneoplastic Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 3,040 |
| 1761365 | Brexpiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.833 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.830 | 4,390 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.826 | 2,790 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.823 | 4,360 |
| 42527659 | Body height method | LOINC | TRUE |  | 0.822 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 4268541 | Semen volume - finding | SNOMED | TRUE |  | 0.822 | 0 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.818 | 113,720 |
| 46235123 | aPTT.lupus sensitive with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.818 | 90,980 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 0.818 | 621,310 |
| 40758705 | QUEtiapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 40762152 | Inflammatory bowel disease Ab 7 panel - Serum | LOINC | TRUE |  | 0.812 | 0 |
| 37174447 | Patient height | SNOMED | TRUE |  | 0.812 | 0 |
| 3035463 | Body height Estimated | LOINC | TRUE |  | 0.810 | 18,930 |
| 4055560 | Semen volume measurement | SNOMED | TRUE |  | 0.809 | 0 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.807 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.807 | 0 |
| 1002269 | aPTT.lupus sensitive in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.805 | 61,100 |
| 46235799 | aPTT.lupus sensitive W excess phospholipid (LA confirm) | LOINC | TRUE | s | 0.805 | 10,040 |
| 42870326 | Spermatozoa Motile [#] in Semen --post ejaculate | LOINC | TRUE | 10*6 | 0.805 | 3,630 |
| 40765090 | Chromosome analysis panel - Blood from Fetus by G-banded | LOINC | TRUE |  | 0.804 | 0 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.804 | 0 |
| 1002376 | aPTT.lupus sensitive.excess phospholipid actual/normal in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | % | 0.803 | 0 |
| 46235122 | aPTT.lupus sensitive with 1:1 PNP actual/Normal (normalized LA mix) | LOINC | TRUE | % | 0.803 | 2,050 |
| 3040370 | OLANZapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.802 | 0 |
| 21495040 | Spermatozoa Motile [#] in Semen by Automated count | LOINC | TRUE | 10*6 | 0.802 | 0 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 3002453 | Volume of 6 hour Urine | LOINC | TRUE | mL | 0.796 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.795 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.795 | 540,620 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.794 | 0 |
| 36660028 | Movement disorder autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.794 | 0 |
| 3022683 | Crystals [type] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.792 | 158,900 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.792 | 0 |
| 3036363 | Urate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.791 | 24,490 |
| 3015227 | Volume of 5 hour Urine | LOINC | TRUE | mL | 0.789 | 0 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.786 | 1,998,680 |
| 3014149 | Body height --lying | LOINC | TRUE |  | 0.786 | 0 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.784 | 11,590 |
| 3000430 | Pyrophosphate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.784 | 11,990 |
| 3005020 | Calcium carbonate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.782 | 0 |
| 4268295 | Plasma antithrombin III activity | SNOMED | TRUE |  | 0.781 | 1,162,770 |
| 3039557 | Volume of Semen--post washing | LOINC | TRUE | mL | 0.780 | 0 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.780 | 5,430 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.780 | 0 |
| 3002082 | risperiDONE+9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.779 | 2,870 |
| 42527969 | Liver diseases autoimmune IgG panel - Serum or Plasma by Line blot | LOINC | TRUE |  | 0.779 | 0 |
| 40760554 | Volume of Semen--post concentration | LOINC | TRUE | mL | 0.778 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.776 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3036551 | Spermatozoa [Morphology] in Semen | LOINC | TRUE |  | 0.774 | 79,420 |
| 3041348 | Volume of Semen--pre washing | LOINC | TRUE | mL | 0.774 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.772 | 0 |
| 37394218 | Plasma antithrombin III level | SNOMED | TRUE |  | 0.771 | 0 |
| 3031160 | Spermatozoa Immotile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.771 | 0 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.770 | 6,280 |
| 4268621 | Lupus anticoagulant assay | SNOMED | TRUE |  | 0.769 | 62,750 |
| 42870499 | Thrombin time actual/Normal | LOINC | TRUE | % | 0.767 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.766 | 1,370 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.765 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.765 | 613,875,770 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.765 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.765 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.763 | 130,020 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.762 | 0 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.760 | 30,113,660 |
| 21493693 | Estimated Non-liquefied volume [Volume Fraction] in Semen | LOINC | TRUE | % | 0.757 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.757 | 702,620 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.756 | 0 |
| 3031800 | Alpha 1 antitrypsin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.755 | 0 |
| 43055243 | Volume of Prostatic fluid | LOINC | TRUE | mL | 0.755 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.753 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.752 | 9,650 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.752 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.752 | 41,598,930 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.752 | 3,640 |
| 1091453 | Primary biliary cholangitis comprehensive Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.751 | 0 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.751 | 0 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.751 | 0 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.750 | 28,000 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.750 | 237,200 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.748 | 58,100 |
| 1092350 | aPTT.factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.748 | 0 |
| 3032249 | Soluble liver Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.748 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.745 | 684,850 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.744 | 2,440 |
| 1091208 | aPTT.factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE |  | 0.743 | 0 |
| 3040997 | Urate crystals [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.743 | 1,170 |
| 3052968 | aPTT in Platelet poor plasma by Coagulation assay --after addition of APC | LOINC | TRUE | s | 0.742 | 10,610 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.742 | 15,100 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.741 | 0 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.741 | 0 |
| 3035484 | aPTT in Pooled Platelet poor plasma by Coagulation assay --1 hour post incubation | LOINC | TRUE | s | 0.739 | 1,530 |
| 3030572 | Parvovirus B19 IgG and IgM panel - Serum | LOINC | TRUE |  | 0.737 | 2,090 |
| 40758309 | Sodium urate crystals [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.736 | 5,810 |
| 3031587 | Crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.736 | 76,000 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 14,030 |
| 3013176 | aPTT normal/actual in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.734 | 1,148,610 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.733 | 2,670 |
| 3028333 | Cardiolipin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.733 | 13,040 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.733 | 48,490 |
| 3015149 | Testosterone [Mass/volume] in Semen | LOINC | TRUE | ng/L | 0.732 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.731 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.731 | 1,890 |
| 40762900 | Urate crystals [Presence] in Tissue by Light microscopy | LOINC | TRUE |  | 0.729 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.727 | 142,340 |
| 3019347 | Crystals [type] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.726 | 58,630 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.723 | 0 |
| 1259690 | Tick-borne Ab panel - Serum | LOINC | TRUE |  | 0.723 | 0 |
| 3044036 | Mitochondria M4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.722 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.718 | 190,160 |
| 3043277 | Bacterial Ag panel - Serum | LOINC | TRUE |  | 0.718 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.716 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.712 | 0 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.712 | 0 |
| 3016156 | Mitochondria M2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.707 | 190,200 |
| 3965145 | Mitochondria M2-3E Ab [Presence] in Serum | LOINC | TRUE |  | 0.705 | 0 |
| 3049132 | MT-ND4 gene c.G15257A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.698 | 0 |
| 3021679 | MT-TL1 gene m.3243A>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.695 | 0 |
| 3010362 | MT-ND4 gene m.11696G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.684 | 0 |
| 3041626 | MT-TL1 gene m.3271T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.683 | 0 |
| 3045356 | aPTT.factor substitution in Control Platelet poor plasma by Coagulation assay --1H post incubation with normal plasma | LOINC | TRUE | s | 0.682 | 7,890 |
| 3040522 | Hemoglobin M [Presence] in Blood | LOINC | TRUE |  | 0.682 | 0 |
| 3045994 | aPTT.factor substitution in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:4 normal plasma | LOINC | TRUE | s | 0.682 | 0 |
| 3038179 | aPTT.factor substitution in Control Platelet poor plasma by Coagulation assay --1 hour post incubation | LOINC | TRUE | s | 0.682 | 0 |
| 3046304 | aPTT.factor substitution in Control Platelet poor plasma by Coagulation assay --1H post incubation with 1:4 normal plasma | LOINC | TRUE | s | 0.679 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4642 | -diagn. |  |  | 1487 | 1124 | 100% | name | 100 |  |  | N[709] |  |  |  |  |  |  |
| 4643 | -diagn.. |  |  | 311 | 216 | 100% | name | 100 |  |  | N[99] |  |  |  |  |  |  |
| 4644 | -s.yht. | e6 | e6 | 1580 | 1182 | 94% | name+unit+values | 0 | [1.75, 9.8, 23.2, 45, 69, 95, 132, 173.8, 260] | AM[39,] MM[39,] | N[529];A[217];L[368] |  |  |  |  |  | Spermatozoa [#] in Semen |
| 4645 | -siitt. | e6/ml | e6/ml | 3162 | 1458 | 95% | name+unit+values | 0 | [1.8, 6.2, 15, 23, 31, 40, 51, 68, 96] | AM[15,] MM[15,] | N[1331];A[330];L[610] |  |  |  |  |  | Spermatozoa [#/volume] in Semen |
| 4646 | -siitt. |  |  | 184 | 115 | 5% | name | 100 |  | AM[15,] | N[21];A[115];L[24] | BELOW 76% |  |  |  |  | Spermatozoa [#/volume] in Semen |
| 4647 | -tilav. | ml | ml | 1937 | 1317 | 100% | name+unit+values | 0 | [1, 1.5, 2, 2.2, 2.5, 3, 3.5, 4, 4.8] | AM[1.5,] MM[1.5,] | N[998];A[104];L[180] |  |  |  |  |  | Volume of Semen |
| 4648 | ab-artkaas |  |  | 698 | 421 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 4649 | b-diflave |  |  | 1310 | 141 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | WBC differential panel - Blood |
| 4650 | b-mito |  |  | 1191 | 978 | 100% | name | 100 |  |  | N[12] |  |  |  | Blood |  | Mitochondrial DNA [Presence] in Blood |
| 4651 | b-mito. |  |  | 4095 | 3713 | 100% | name | 100 |  |  | N[2343] |  |  |  | Blood |  | Mitochondrial DNA [Presence] in Blood |
| 4652 | b-niptseu |  |  | 215 | 208 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Fetal chromosome aneuploidy panel - Blood |
| 4653 | cu-tilav | ml | ml | 2549 | 1068 | 71% | name+unit+values | 0.04 | [340, 440, 550, 630, 710, 800, 950, 1100, 1350] |  | N[14] |  |  |  | Collected urine |  | Volume of timed Urine |
| 4654 | cu-tilav |  |  | 1023 | 703 | 29% | name+values | 22.58 | [320, 430, 500, 580, 665, 760, 870, 990, 1260] |  |  |  |  |  | Collected urine |  | Volume of timed Urine |
| 4655 | diabetes | form | form | 187 | 187 | 76% | name+unit+values | 0 | [3, 6, 7, 9, 10, 11, 13, 15, 17] |  |  |  |  |  |  |  |  |
| 4656 | diabetes-p |  |  | 477 | 390 | 100% | name | 100 |  |  |  |  |  |  |  | Upright (standing) |  |
| 4657 | du-tilav | ml | ml | 3559 | 1921 | 89% | name+unit+values | 0.93 | [800, 1150, 1400, 1650, 1900, 2150, 2400, 2700, 3150] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 4658 | du-tilav |  |  | 462 | 335 | 11% | name+values | 22.08 | [1150, 1400, 1620, 1810, 2010, 2200, 2400, 2720, 3500] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 4659 | du-tilavu | ml | ml | 611 | 317 | 96% | name+unit+values | 0 | [1200, 1500, 1770, 2000, 2200, 2400, 2550, 2860, 3200] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 4660 | li-aitneu |  |  | 469 | 449 | 100% | name | 100 |  |  | N[185];A[7] | POS 6%, NEG 91% |  |  | Cerebrospinal fluid |  | Neuronal Ab [Presence] in Cerebral spinal fluid |
| 4661 | li-aitpara |  |  | 318 | 310 | 100% | name | 100 |  |  | N[131] | POS 6%, NEG 70% |  |  | Cerebrospinal fluid |  | Paraneoplastic neuronal Ab [Presence] in Cerebral spinal fluid |
| 4662 | mittaustulos(mg/l) |  |  | 467 | 349 | 100% | name+values | 14.56 | [62.75, 79.01, 114, 156.7, 233.8, 344.7, 558, 985.6, 2003] |  |  | BELOW 15% |  |  |  |  |  |
| 4663 | mittaustulos(mmol/l) |  |  | 727 | 450 | 100% | name+values | 0.69 | [1.285, 2.011, 2.47, 3.02, 3.821, 5.13, 8.645, 31.46, 62.89] |  |  |  |  |  |  |  |  |
| 4664 | p-aptt-l |  |  | 1906 | 1521 | 100% | name | 100 |  |  | N[34] | POS 3%, NEG 88% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Plasma |
| 4665 | p-aptt. | s | s | 829 | 761 | 96% | name+unit+values | 0 | [25, 26, 28, 29, 30, 31, 32, 34, 39] | AF[28,37] | N[204];A[171];L[74];H[42] |  |  |  | Plasma |  | aPTT in Plasma |
| 4666 | p-apttm/m |  |  | 1907 | 1520 | 100% | name+values | 95.6 | [0.9, 0.93, 0.95, 0.96, 0.97, 1, 1.04, 1.06, 1.11] |  | N[33] |  |  |  | Plasma |  | aPTT.patient/aPTT.control [Relative time] in Plasma |
| 4667 | p-apttspr | s | s | 146 | 137 | 78% | name+unit+values | 0.68 | [31.4, 32.3, 33.4, 34.9, 35.8, 36.3, 37.3, 38.5, 43.4] | AF[32,39] |  |  |  |  | Plasma |  | aPTT.lupus sensitive in Plasma |
| 4668 | p-at3. | % | % | 4852 | 4357 | 95% | name+unit+values | 0 | [83, 91, 96, 100, 104, 108, 112, 117, 124] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[1515];A[658];L[246];H[221] |  |  |  | Plasma |  | Antithrombin actual/normal in Plasma |
| 4669 | p-at3. |  |  | 272 | 260 | 5% | name+values | 21.32 | [88, 93, 98, 100, 105, 109, 113, 118, 123] | AF[84,108] AM[85,125] | N[15];A[36];L[8];H[46] |  |  |  | Plasma |  | Antithrombin actual/normal in Plasma |
| 4670 | p-sit3.1 |  |  | 774 | 694 | 100% | name | 100 |  |  | N[23] |  |  |  | Plasma |  |  |
| 4671 | p-sitr3.8 |  |  | 1063 | 790 | 100% | name | 100 |  |  | N[104] |  |  |  | Plasma |  |  |
| 4672 | pituus | cm | cm | 2089 | 2016 | 98% | name+unit+values | 0 | [160, 162, 165, 168, 170, 173, 176, 179, 183] |  |  |  |  |  |  |  | Body height |
| 4673 | pituus(cm) |  |  | 4193 | 3439 | 100% | name+values | 0.02 | [158, 161, 163, 165, 166, 168, 170, 172, 174.5] |  |  |  |  |  |  |  | Body height |
| 4674 | pt-diabet |  |  | 135 | 114 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 4675 | pt-pituus | cm | cm | 348 | 334 | 100% | name+unit+values | 0.29 | [160, 163, 165, 167, 169.5, 172, 175, 179, 183] |  |  |  |  |  | Patient |  | Body height |
| 4676 | s-aitma |  |  | 2064 | 1741 | 100% | name | 100 |  |  | N[861] |  |  |  | Serum |  | Autoimmune liver disease Ab panel - Serum |
| 4677 | s-aitneu |  |  | 1009 | 875 | 100% | name | 100 |  |  | N[481];A[33] | POS 9%, NEG 85% |  |  | Serum |  | Neuronal Ab [Presence] in Serum |
| 4678 | s-aitpara |  |  | 897 | 789 | 100% | name | 100 |  |  | N[304];A[23] | POS 6%, NEG 71% |  |  | Serum |  | Paraneoplastic neuronal Ab [Presence] in Serum |
| 4679 | s-aitsu |  |  | 248 | 227 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Autoimmune gastrointestinal disease Ab panel - Serum |
| 4680 | s-aridhas | ug/l | ug/l | 106 | 89 | 67% | name+unit+values | 0 | [141, 203, 233, 284, 324, 360, 420, 485, 645] |  | N[37];A[17];H[7] |  |  |  | Serum |  | Aripiprazole+Dehydroaripiprazole [Mass/volume] in Serum or Plasma |
| 4681 | s-aripi | nmol/l | nmol/l | 778 | 381 | 69% | name+unit+values | 0.13 | [195, 272.1, 341, 403, 481, 562, 636, 771, 1010] | AF[340,1100] | N[70];A[158];L[26];H[47] |  | S -Aripipratsoli |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 4682 | s-aripi | ug/l | ug/l | 131 | 95 | 12% | name+unit+values | 0 | [75.9, 115, 138, 176, 199, 221, 258, 317, 475] |  | N[47] |  | S -Aripipratsoli |  | Serum |  | Aripiprazole [Mass/volume] in Serum or Plasma |
| 4683 | s-aripi |  |  | 216 | 137 | 19% | name+values | 46.3 | [162, 238, 370, 500, 584, 649, 776, 963, 1220] | AF[340,1100] AM[340,1100] | N[21];A[39] | BELOW 10% | S -Aripipratsoli |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 4684 | s-aripipr | nmol/l | nmol/l | 316 | 174 | 65% | name+unit+values | 0 | [234, 358, 426, 515, 602, 669, 774, 890, 1170] |  | N[195];L[29];H[92] |  |  |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 4685 | s-aripipr | ug/l | ug/l | 156 | 91 | 32% | name+unit+values | 0 | [79.3, 121, 153, 180, 226, 261, 318, 444, 580] |  | N[92] |  |  |  | Serum |  | Aripiprazole [Mass/volume] in Serum or Plasma |
| 4686 | s-pisto1 |  |  | 533 | 426 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Bloodborne pathogen screening panel - Serum |
| 4687 | s-pisto2 |  |  | 912 | 358 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Bloodborne pathogen screening panel - Serum |
| 4688 | sitrver3.8 |  |  | 650 | 637 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4689 | sy-alitsvr |  |  | 181 | 133 | 100% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Crystals [Presence] in Synovial fluid by Alizarin red stain |
| 4690 | til.yks. |  |  | 253 | 250 | 100% | name+values | 73.91 | [2143000, 2435000, 7835000, 7835000, 7835000, 7835000, 7835000, 7835000, 21160000] |  |  |  |  |  |  |  |  |

