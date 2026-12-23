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
Here is group 116.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020710 | Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 7,400 |
| 3000690 | Aldosterone [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 1.000 | 0 |
| 3001788 | Aldosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 3,460 |
| 3003171 | Aldosterone [Moles/volume] in Serum or Plasma --upright | LOINC | TRUE | pmol/L | 1.000 | 0 |
| 3034838 | Amoxicillin [Susceptibility] | LOINC | TRUE |  | 1.000 | 58,660 |
| 3022411 | Androstenedione [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 4,720 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 2,568,390 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 2,042,340 |
| 3047826 | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 221,180 |
| 3005082 | Progesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 47,990 |
| 3023709 | Somatotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 815,480 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.974 | 8,950 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 3014339 | Estrone (E1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.971 | 0 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.970 | 25,920 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.964 | 69,300 |
| 3019985 | Aldosterone [Moles/volume] in 24 hour Urine | LOINC | TRUE | pmol/L | 0.962 | 0 |
| 42529221 | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.956 | 12,120 |
| 3000831 | Aldosterone [Mass/volume] in Serum or Plasma --upright | LOINC | TRUE | ng/L | 0.954 | 5,470 |
| 42529215 | Follitropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.953 | 58,900 |
| 3004280 | Aldosterone [Moles/volume] in Serum or Plasma --supine | LOINC | TRUE | pmol/L | 0.950 | 0 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.949 | 116,490 |
| 3049799 | Mullerian inhibiting substance [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.947 | 0 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 20,000 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.945 | 4,824,320 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.943 | 2,920 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 3025119 | Lutropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | [iU]/L | 0.935 | 0 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.934 | 2,330 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,525,740 |
| 3052240 | Parathyrin.intact [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 645118 | Mullerian inhibiting substance [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.934 | 0 |
| 3011337 | Aldosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.934 | 319,330 |
| 40758972 | Androstenediol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3004675 | Lutropin [Units/volume] in Serum or Plasma by 1st IRP | LOINC | TRUE | [iU]/L | 0.931 | 0 |
| 3019677 | Aldosterone [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.930 | 19,790 |
| 3046904 | Somatotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.927 | 4,980 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.927 | 150,640 |
| 3014157 | Somatotropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.927 | 3,820 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.926 | 0 |
| 3019531 | Acetone [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 27,080 |
| 3001796 | Lutropin [Units/volume] in Urine | LOINC | TRUE | 10*3.[iU]/L | 0.925 | 0 |
| 3035366 | Amoxicillin+Clavulanate [Susceptibility] | LOINC | TRUE |  | 0.923 | 1,324,550 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.922 | 565,670 |
| 3002278 | Androstenedione [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 62,670 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.921 | 0 |
| 40760102 | Somatotropin [Mass/volume] in Serum or Plasma --1 hour post resting | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3966784 | Somatotropin [Mass/volume] in Serum or Plasma --Fasting post dose insulin IV | LOINC | TRUE | mg/L | 0.920 | 0 |
| 42529222 | Mullerian inhibiting substance [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 42529227 | Progesterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 3045716 | Anion gap in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.918 | 284,864,180 |
| 3004198 | Follitropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | [iU]/L | 0.917 | 33,880 |
| 3011825 | Androstenedione [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.916 | 0 |
| 3023640 | Estrone (E1) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.916 | 244,410 |
| 3029681 | Lutropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | [iU]/L | 0.916 | 0 |
| 40760100 | Somatotropin [Mass/volume] in Serum or Plasma --30 minutes post resting | LOINC | TRUE | ug/L | 0.914 | 0 |
| 40760101 | Somatotropin [Mass/volume] in Serum or Plasma --90 minutes post resting | LOINC | TRUE | ug/L | 0.913 | 0 |
| 3033544 | Somatotropin [Mass/volume] in Serum or Plasma --pre 1 g/kg glucose PO | LOINC | TRUE | ug/L | 0.912 | 0 |
| 40761970 | Somatotropin [Mass/volume] in Serum or Plasma --31st specimen | LOINC | TRUE | ug/L | 0.911 | 0 |
| 647169 | Follitropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.911 | 0 |
| 3030754 | Lutropin [Units/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | [iU]/L | 0.911 | 0 |
| 3041144 | Somatotropin [Mass/volume] in Serum or Plasma --pre or post dose glucose | LOINC | TRUE | ug/L | 0.910 | 0 |
| 40758636 | Somatotropin [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3029044 | Parathyrin.intact [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.910 | 0 |
| 40758637 | Somatotropin [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | ug/L | 0.909 | 0 |
| 1175563 | Parathyrin.1-84 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.909 | 0 |
| 3006361 | Follitropin [Units/volume] in Serum or Plasma by 2nd IRP | LOINC | TRUE | [iU]/L | 0.909 | 106,020 |
| 3029641 | Lutropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | [iU]/L | 0.908 | 0 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.907 | 1,859,200 |
| 40762042 | Somatotropin [Mass/volume] in Serum or Plasma --12th specimen | LOINC | TRUE | ug/L | 0.907 | 0 |
| 3023183 | Ammonium ion [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.906 | 0 |
| 40761978 | Somatotropin [Mass/volume] in Serum or Plasma --21st specimen | LOINC | TRUE | ug/L | 0.906 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.906 | 0 |
| 3027144 | Progesterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.905 | 1,865,960 |
| 3052251 | Progesterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.904 | 6,429,010 |
| 36031886 | Parathyrin.1-84 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.904 | 0 |
| 3053259 | Parathyrin [Mass/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | ng/L | 0.904 | 0 |
| 40761971 | Somatotropin [Mass/volume] in Serum or Plasma --30th specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 40761939 | Somatotropin [Mass/volume] in Serum or Plasma --19th specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 40761976 | Somatotropin [Mass/volume] in Serum or Plasma --23rd specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 40761937 | Somatotropin [Mass/volume] in Serum or Plasma --24th specimen | LOINC | TRUE | ug/L | 0.903 | 0 |
| 3028961 | Parathyrin.intact [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.901 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3031604 | Parathyrin.intact [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3045060 | Bacteria identified in Blood by Anaerobe culture 25 degree C incubation | LOINC | TRUE |  | 0.900 | 0 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.900 | 2,507,330 |
| 3009403 | Ampicillin [Susceptibility] | LOINC | TRUE |  | 0.900 | 1,371,460 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 926,070 |
| 3005294 | Aldosterone [Mass/volume] in Serum or Plasma --supine | LOINC | TRUE | ng/L | 0.899 | 2,930 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.899 | 0 |
| 1175942 | Bovine Mullerian inhibiting substance [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.899 | 0 |
| 40761952 | Parathyrin.intact [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ng/L | 0.898 | 0 |
| 3035526 | Acetoacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.897 | 17,930 |
| 43533877 | Aldosterone-18-glucuronide [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.897 | 0 |
| 3031028 | Follitropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | [iU]/L | 0.896 | 0 |
| 3026725 | Estradiol (E2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.895 | 50,210 |
| 3007225 | Aldosterone free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.895 | 0 |
| 3052201 | Parathyrin.intact [Moles/volume] in Serum or Plasma --5 minutes post excision | LOINC | TRUE | pmol/L | 0.894 | 0 |
| 3045264 | Bacteria identified in Blood by Aerobe culture 25 degree C incubation | LOINC | TRUE |  | 0.894 | 0 |
| 3024457 | Aldosterone [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.893 | 1,820 |
| 3052320 | Parathyrin.intact [Moles/volume] in Serum or Plasma --10 minutes post excision | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 3004541 | Aldosterone [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.892 | 1,700 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.892 | 38,655,570 |
| 3029896 | Follitropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | [iU]/L | 0.892 | 0 |
| 3029258 | Somatotropin [Units/volume] in Serum or Plasma --1 AM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.891 | 0 |
| 3039000 | Anion gap in Blood by calculation | LOINC | TRUE | mmol/L | 0.888 | 68,480,970 |
| 3027759 | Bacteria # 2 identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.887 | 0 |
| 3029050 | Somatotropin [Units/volume] in Serum or Plasma --1:30 am specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.887 | 0 |
| 3027536 | Estrone sulfate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.887 | 5,430 |
| 3016437 | Bacteria identified in Aspirate by Anaerobe culture | LOINC | TRUE |  | 0.887 | 5,930 |
| 40758600 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | pmol/L | 0.887 | 0 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 3017954 | Androsterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.886 | 0 |
| 3006406 | Somatotropin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 1616938 | Parathyrin.intact [Moles/volume] in Body fluid | LOINC | TRUE | pmol/L | 0.886 | 0 |
| 3016585 | Aldosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.885 | 8,420 |
| 3036188 | Follitropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 104,110 |
| 645314 | Parathyrin.intact [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3052040 | Somatotropin [Units/volume] in Serum or Plasma --pre dose glucagon | LOINC | TRUE | 10*-3.[iU]/L | 0.884 | 0 |
| 648209 | Aldosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3030705 | Follitropin [Units/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | [iU]/L | 0.884 | 0 |
| 3027095 | Bacteria # 2 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.883 | 0 |
| 3009475 | Histone H2a+H2b Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 1,180 |
| 3030430 | Somatotropin [Units/volume] in Serum or Plasma --2:30 am specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.882 | 0 |
| 36305022 | Bacteria identified in Blood product unit by Anaerobe culture | LOINC | TRUE |  | 0.882 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.881 | 0 |
| 3032750 | Somatotropin [Units/volume] in Serum or Plasma --5 AM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.880 | 0 |
| 3033031 | Aldosterone [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.880 | 0 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.880 | 125,120 |
| 3028953 | Somatotropin [Units/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.879 | 0 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.878 | 0 |
| 3012631 | Estriol (E3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.878 | 0 |
| 3030146 | Somatotropin [Units/volume] in Serum or Plasma --3 AM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.878 | 0 |
| 3024543 | Bacteria # 3 identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.878 | 0 |
| 3032176 | Somatotropin [Units/volume] in Serum or Plasma --10 PM specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.877 | 0 |
| 3012966 | Bacteria identified in Tissue by Anaerobe culture | LOINC | TRUE |  | 0.876 | 17,250 |
| 37019773 | Bacteria identified in Genital specimen by Anaerobe culture | LOINC | TRUE |  | 0.876 | 0 |
| 1616521 | Androstenedione [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.876 | 0 |
| 3008464 | Androstenedione [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.875 | 0 |
| 646956 | Acetone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.875 | 0 |
| 3017879 | Bacteria # 4 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 3015719 | Androstanediol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.875 | 0 |
| 3004730 | Bacteria # 5 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.874 | 0 |
| 3044387 | Bacteria # 2 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.872 | 0 |
| 43533876 | Aldosterone-18-glucuronide [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.871 | 0 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 3024588 | Androstanolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.870 | 0 |
| 3011958 | Ammonia [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.870 | 2,536,340 |
| 3046547 | Bacteria # 3 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.869 | 0 |
| 3030162 | Aldosterone [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | pmol/L | 0.868 | 0 |
| 3022592 | Ammonium ion [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.868 | 0 |
| 40758743 | Amoxicillin+Sulbactam [Susceptibility] | LOINC | TRUE |  | 0.868 | 0 |
| 3008692 | Estrone (E1) [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.868 | 0 |
| 3017348 | Bacteria # 3 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.867 | 0 |
| 46234794 | Acetone [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3007827 | Bacteria # 6 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.864 | 12,736,890 |
| 3009623 | Estrone (E1).unconjugated [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 0 |
| 3016977 | Bacteria identified in Blood product unit by Aerobe culture | LOINC | TRUE |  | 0.864 | 0 |
| 3043307 | Bacteria # 4 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.862 | 0 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 37019938 | Bacteria identified in Upper respiratory specimen by Anaerobe culture | LOINC | TRUE |  | 0.862 | 0 |
| 3023530 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 3,310 |
| 3043573 | Bacteria # 7 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.860 | 0 |
| 3043007 | Bacteria # 6 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.860 | 0 |
| 648630 | Androstenedione [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3005347 | Ammonia [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.858 | 483,680 |
| 3046504 | Bacteria # 5 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.857 | 0 |
| 3002322 | Acetone [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3021391 | Anion gap in Serum or Plasma by Calculated.3Ions | LOINC | TRUE | mmol/L | 0.856 | 27,381,980 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.855 | 0 |
| 3029311 | Acetone [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.852 | 0 |
| 3003581 | Estrone (E1).bioavailable [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.851 | 0 |
| 42870622 | 2-Methylacetoacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.851 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.851 | 60,350 |
| 3029348 | Methyl ethyl ketone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 40765995 | Histone Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.850 | 0 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.850 | 957,190 |
| 3040682 | Aldosterone [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.850 | 0 |
| 3022859 | Acetone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 169,680 |
| 3034213 | Progesterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | g/L | 0.849 | 0 |
| 3030028 | Progesterone [Moles/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.848 | 0 |
| 645424 | Progesterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.848 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.847 | 29,610 |
| 3025242 | Penicillin [Susceptibility] | LOINC | TRUE |  | 0.847 | 225,940 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 45,150 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.845 | 0 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 3004705 | Oxacillin [Susceptibility] | LOINC | TRUE |  | 0.845 | 247,910 |
| 3037278 | Anion gap in Serum or Plasma by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.845 | 8,222,180 |
| 3010774 | Pregnenolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.842 | 0 |
| 37173398 | Aldosterone mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.842 | 0 |
| 3026402 | Cephalexin [Susceptibility] | LOINC | TRUE |  | 0.842 | 0 |
| 42529226 | Progesterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.841 | 15,450 |
| 646173 | Estrone (E1) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.840 | 0 |
| 3025195 | Pivampicillin [Susceptibility] | LOINC | TRUE |  | 0.839 | 0 |
| 3036902 | Amoxicillin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.837 | 0 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 44817158 | Bacteria identified in Genital specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.834 | 1,650 |
| 3026551 | Bacteria identified in Unknown substance by Aerobe culture | LOINC | TRUE |  | 0.834 | 72,580 |
| 3012622 | Cloxacillin [Susceptibility] | LOINC | TRUE |  | 0.834 | 0 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.833 | 4,675,240 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.833 | 0 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 46236046 | Anion gap in Serum, Plasma or Blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.828 | 2,650 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 1002144 | Ammonia [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.824 | 0 |
| 3036887 | Ammonia [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.818 | 733,350 |
| 3025762 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.816 | 0 |
| 3008493 | Amino acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.813 | 4,900 |
| 37173598 | Plasma anion gap molar concentration in plasma | SNOMED | TRUE |  | 0.812 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.810 | 0 |
| 36032372 | Anion gap in Blood by Calculated.3Ions | LOINC | TRUE | mmol/L | 0.808 | 0 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.808 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3030942 | Ammonia [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.806 | 43,940 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.803 | 20,710 |
| 3000092 | Ammonia [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.803 | 0 |
| 43533607 | Anion gap in Blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.803 | 91,720 |
| 3052641 | Anion gap in Body fluid by calculation | LOINC | TRUE | mmol/L | 0.800 | 0 |
| 3012620 | Inhibin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.800 | 2,850 |
| 3016238 | Ammonia [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.800 | 6,240 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.799 | 0 |
| 3045781 | Inhibin B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.794 | 14,490 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 3003823 | Parathyrin.intact and Calcium panel - Serum or Plasma | LOINC | TRUE |  | 0.792 | 23,980 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 3018595 | Inhibin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | pg/L | 0.779 | 219,340 |
| 4019456 | Aspartate amino transferase/alanine amino transferase ratio measurement | SNOMED | TRUE |  | 0.776 | 0 |
| 43533606 | Anion gap in Arterial blood by Calculated.4Ions | LOINC | TRUE | mmol/L | 0.775 | 4,090 |
| 3035959 | Ammonia [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.771 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 37172902 | Ammonia molar concentration in blood | SNOMED | TRUE |  | 0.769 | 0 |
| 649292 | Ammonia [Measurement] in Plasma | LOINC | FALSE |  | 0.768 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 44806062 | Aspartate transaminase/alanine transaminase ratio measurement | SNOMED | TRUE |  | 0.768 | 0 |
| 43054946 | Parathyrin.intact intraoperative panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 13,940 |
| 40760059 | Inhibin B [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.761 | 1,380 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.746 | 244,847,400 |
| 3005435 | Aspartate aminotransferase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | U/L | 0.729 | 0 |
| 37208565 | Aspartate aminotransferase enzyme activity in plasma | SNOMED | TRUE |  | 0.726 | 0 |
| 3037081 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.726 | 5,489,070 |
| 37208512 | Aspartate aminotransferase enzyme activity in serum | SNOMED | TRUE |  | 0.721 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5232 | -aerobivi |  |  | 314 | 200 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Unspecified specimen by Aerobic culture |
| 5233 | -anaerobi |  |  | 320 | 204 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Unspecified specimen by Anaerobic culture |
| 5234 | ammonium-ioni | umol/l | umol/l | 436 | 211 | 93% | name+unit+values | 0 | [15, 20, 24, 28, 33, 39, 51, 66, 83] | AF[0,50] AM[0,50] | N[294];A[37];H[95] |  |  |  |  |  | Ammonium [Moles/volume] in Serum or Plasma |
| 5235 | amoxycilli |  |  | 180 | 177 | 97% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Amoxicillin [Susceptibility] |
| 5236 | angap |  |  | 178 | 85 | 100% | name+values | 0.56 | [14.8, 15.9, 16.9, 17.6, 18.5, 19.1, 19.8, 20.8, 22.5] |  |  |  |  | Anionivaje |  |  | Anion gap [Moles/volume] in Serum or Plasma |
| 5237 | annosvoim |  |  | 182 | 78 | 100% | name | 65.93 |  |  |  |  |  |  |  |  |  |
| 5238 | b-aivoinr | inr | inr | 203 | 188 | 100% | name+unit+values | 0 | [0.9, 1, 1, 1, 1, 1, 1.1, 1.1, 1.6] |  |  |  |  |  | Blood |  | INR in Blood by Coagulation assay |
| 5239 | b-angap | mmol/l | mmol/l | 51727 | 8124 | 86% | name+unit+values | 0 | [7, 8, 9, 10, 11, 12, 13, 14, 16] | AF[8,16] AM[8,16] MF[8,16] MM[8,16] | A[11853] |  |  | Anionivaje | Blood |  | Anion gap [Moles/volume] in Blood |
| 5240 | b-angap |  |  | 8184 | 1531 | 14% | name+values | 98.31 | [-4, -3, -3, -2, -2, -2, -1, -1, -1] | AF[8,16] AM[8,16] | A[122] |  |  | Anionivaje | Blood |  | Anion gap [Moles/volume] in Blood |
| 5241 | b-anionivaje | mmol/l | mmol/l | 11673 | 2774 | 99% | name+unit+values | 0 | [8, 9, 11, 12, 13, 13, 14, 16, 18] | AF[8,16] AM[8,16] | N[2698];A[2128];L[253];H[503] |  |  |  | Blood |  | Anion gap [Moles/volume] in Blood |
| 5242 | b-auria10 |  |  | 1807 | 1774 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 5243 | b-baktvi-aerobi |  |  | 15163 | 7043 | 100% | name | 100 |  |  | N[2945] | POS 7%, NEG 93% |  |  | Blood |  | Bacteria identified in Blood by Aerobic culture |
| 5244 | b-baktvi-anaerobi |  |  | 15319 | 7086 | 100% | name | 100 |  |  | N[2964] | POS 7%, NEG 92% |  |  | Blood |  | Bacteria identified in Blood by Anaerobic culture |
| 5245 | du-aldos | nmol | nmol | 1171 | 1019 | 81% | name+unit+values | 1.2 | [10.3, 16, 20, 25, 31, 37, 43, 54, 75] | AF[2.1,40] AM[,40] | N[155];A[263];H[116] |  | dU-Aldosteroni |  | 24-hour urine |  | Aldosterone [Moles/time] in 24 hour Urine |
| 5246 | du-aldos |  |  | 197 | 179 | 14% | name+values | 50.25 | [8, 16, 20, 25, 30, 35, 49, 71, 89] | AF[,40] AM[,40] | N[21];A[29];H[13] | BELOW 23% | dU-Aldosteroni |  | 24-hour urine |  | Aldosterone [Moles/time] in 24 hour Urine |
| 5247 | eivoitu |  |  | 216 | 193 | 100% | name | 100 |  |  | N[36] |  |  |  |  |  |  |
| 5248 | f-aurvi |  |  | 120 | 117 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Staphylococcus aureus [Presence] in Stool by Organism specific culture |
| 5249 | fb-nh4-ion | umol/l | umol/l | 302 | 156 | 81% | name+unit+values | 0 | [11, 14, 17, 25, 32, 42, 55, 71, 101] | AF[20,65] AM[20,65] | N[14];A[87];L[11] |  | fB-Ammonium-ioni |  | Fasting blood; Foreign body / implant | Ionized | Ammonium [Moles/volume] in Blood --fasting |
| 5250 | follikkeliastimuloivahormoni | u/l | u/l | 167 | 155 | 100% | name+unit+values | 0 | [3, 4.7, 6.3, 8.2, 10.1, 17.2, 33.2, 54.5, 71.9] |  | N[41] |  |  |  |  |  | Follitropin [Units/volume] in Serum or Plasma |
| 5251 | fp-aldos | pmol/l | pmol/l | 829 | 686 | 91% | name+unit+values | 0.12 | [100, 179, 233, 290, 346, 411, 483, 599, 839] | AF[60,980] AM[60,980] | N[85];A[53];H[27] |  | fP-Aldosteroni |  | Fasting plasma |  | Aldosterone [Moles/volume] in Serum or Plasma --fasting |
| 5252 | fp-ammonium-ioni | umol/l | umol/l | 291 | 152 | 75% | name+unit+values | 0 | [16, 19, 23, 28, 32, 37, 49, 64, 85] | AM[0,50] | N[8];A[60];H[19] |  |  |  | Fasting plasma |  | Ammonium [Moles/volume] in Serum or Plasma --fasting |
| 5253 | fp-nh4-ion | umol/l | umol/l | 24289 | 8931 | 90% | name+unit+values | 0.13 | [17, 22, 27, 32, 38, 45, 55, 69, 93] | AF[0,50] AM[0,50] MF[,50] MM[,50] | N[4036];A[5943];H[2323] |  | fP-Ammonium-ioni |  | Fasting plasma | Ionized | Ammonium [Moles/volume] in Serum or Plasma --fasting |
| 5254 | fp-nh4-ion |  |  | 2639 | 1871 | 10% | name+values | 69.65 | [18, 24, 30, 37, 46, 56, 65, 79, 103] | AF[0,50] AM[0,50] MF[,50] MM[,50] | N[761];A[285];H[134] | BELOW 46% | fP-Ammonium-ioni |  | Fasting plasma | Ionized | Ammonium [Moles/volume] in Serum or Plasma --fasting |
| 5255 | fp-parathormoni | ng/l | ng/l | 4358 | 2110 | 74% | name+unit+values | 0 | [40.1, 54, 66, 78, 94, 113, 140, 191, 314] | AF[18,80] AM[18,80] MM[18,80] | N[378];A[2468];H[307] |  |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5256 | fp-parathormoni | pmol/l | pmol/l | 1214 | 525 | 21% | name+unit+values | 0 | [4.1, 5.5, 7.2, 8.8, 11, 14.4, 18.4, 24.2, 42.2] | AF[1.6,6.9] AM[1.6,6.9] | N[8];A[878] |  |  |  | Fasting plasma |  | Parathyrin.intact [Moles/volume] in Serum or Plasma --fasting |
| 5257 | fp-parathormoni |  |  | 313 | 282 | 5% | name+values | 28.12 | [32, 41, 47, 56, 61, 71, 85, 102, 129] | AF[15,65] AM[15,65] | N[122];A[132] | BELOW 10% |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5258 | fp-pth | ng/l | ng/l | 143203 | 34759 | 79% | name+unit+values | 0 | [32, 48, 64, 80, 100, 128, 169, 239, 390] | AF[15,70] AM[15,70] MF[18,80] MM[18,80] | N[17267];A[61404];L[1304];H[34211];HH[50] |  | fP-Parathormoni |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5259 | fp-pth | pmol/l | pmol/l | 33183 | 9376 | 18% | name+unit+values | 0.24 | [3.7, 5, 6.5, 8.2, 10.5, 13.6, 18.6, 27.1, 44] | AF[1.6,6.9] AM[1.6,6.9] MF[1.6,6.9] MM[1.6,6.9] | N[1714];A[16851];L[135];H[5364] |  | fP-Parathormoni |  | Fasting plasma |  | Parathyrin.intact [Moles/volume] in Serum or Plasma --fasting |
| 5260 | fp-pth |  |  | 4086 | 2302 | 2% | name | 100 |  | AF[18,80] AM[18,80] MF[18,80] MM[18,80] | N[95];A[1316];L[469] | BELOW 28% | fP-Parathormoni |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5261 | fs-gh | mu/l | mu/l | 238 | 92 | 4% | name+unit+values | 0 | [0.43, 0.61, 0.84, 1.17, 1.61, 2.63, 3.61, 5.46, 19.3] | AF[0,14.3] |  |  | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Units/volume] in Serum or Plasma --fasting |
| 5262 | fs-gh | ug/l | ug/l | 4555 | 1662 | 85% | name+unit+values | 1.45 | [0.1, 0.19, 0.32, 0.51, 0.76, 1.17, 1.75, 2.86, 5.01] | AF[0.13,9.9] AM[0.05,2.5] | N[721];A[235];L[12];H[46] |  | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Mass/volume] in Serum or Plasma --fasting |
| 5263 | fs-gh |  |  | 536 | 421 | 10% | name+values | 84.33 | [0.12, 0.19, 0.32, 0.48, 0.72, 1.06, 1.85, 3.1, 5.2] | AF[0,8] AM[0,3] | N[53];A[90];L[11] | BELOW 73% | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Mass/volume] in Serum or Plasma --fasting |
| 5264 | fs-pth | ng/l | ng/l | 1065 | 588 | 69% | name+unit+values | 0 | [30, 42, 54, 65, 88, 116, 157, 232, 408] | AF[15,65] AM[15,65] | N[13];A[595];H[43] |  | fS-Parathormoni |  | Fasting serum |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5265 | fs-pth |  |  | 475 | 277 | 31% | name+values | 5.26 | [35, 48, 61, 74, 86, 99, 118, 136, 183] |  | A[164];H[142] |  | fS-Parathormoni |  | Fasting serum |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5266 | histoni-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 6%, NEG 88% |  |  |  |  | Histone Ab [Presence] in Serum by Immunoblot |
| 5267 | p-aldos | pmol/l | pmol/l | 983 | 793 | 93% | name+unit+values | 0 | [87, 146, 189, 236, 289, 348, 418, 543, 781] | AF[60,980] AM[60,980] | N[90];A[98] |  | P -Aldosteroni |  | Plasma |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 5268 | p-angap | mmol/l | mmol/l | 5888 | 3222 | 96% | name+unit+values | 0 | [6, 7, 8, 8, 9, 9, 10, 11, 13] | AF[8,16] AM[8,16] MM[8,16] | A[1802] |  | P -Anionivaje |  | Plasma |  | Anion gap [Moles/volume] in Serum or Plasma |
| 5269 | p-angap |  |  | 270 | 223 | 4% | name | 100 |  | AF[8,16] AM[8,16] |  |  | P -Anionivaje |  | Plasma |  | Anion gap [Moles/volume] in Serum or Plasma |
| 5270 | p-asetoni | mmol/l | mmol/l | 172 | 127 | 36% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1.1, 1.7, 3.4] |  | A[49] |  |  | Asetoni | Plasma |  | Acetone [Moles/volume] in Serum or Plasma |
| 5271 | p-asetoni |  |  | 308 | 255 | 64% | name | 100 |  |  |  | BELOW 10% |  | Asetoni | Plasma |  | Acetone [Moles/volume] in Serum or Plasma |
| 5272 | p-follikkeliastimuloivahormoni | u/l | u/l | 671 | 574 | 100% | name+unit+values | 0 | [2.9, 4.4, 5.5, 7, 9, 13.9, 29.2, 51.7, 70.9] |  | N[215] |  |  |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 5273 | p-fsh | u/l | u/l | 10687 | 7906 | 98% | name+unit+values | 0 | [3.4, 4.8, 5.9, 7.1, 9.1, 14.3, 28.7, 50, 73] | AF[26,135] AM[1.5,12.4] | N[912];A[878] |  | P -Follikkelia stimuloiva hormoni |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 5274 | p-fsh |  |  | 194 | 179 | 2% | name | 100 |  |  | N[6];A[37] | BELOW 29% | P -Follikkelia stimuloiva hormoni |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 5275 | p-hstni | ng/l | ng/l | 3259 | 1193 | 100% | name+unit+values | 0 | [1, 2, 3, 4, 6, 9, 14, 26, 62] | AF[0,16] AM[0,34] | A[709] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 5276 | p-lh | u/l | u/l | 4926 | 3708 | 81% | name+unit+values | 0 | [2.7, 4, 5, 6, 7.2, 8.7, 11.1, 17, 31] | AF[7.7,59] AM[1.7,8.6] | N[418];A[734];L[15];H[54] |  | P -Luteinisoiva hormoni |  | Plasma |  | Lutropin [Units/volume] in Serum or Plasma |
| 5277 | p-lh |  |  | 1128 | 918 | 19% | name+values | 19.15 | [2.8, 4, 5, 6, 7.1, 8.8, 11, 16, 27] | AF[7.7,59] AM[1.7,8.6] | N[25];A[315];L[10];H[8] | BELOW 15% | P -Luteinisoiva hormoni |  | Plasma |  | Lutropin [Units/volume] in Serum or Plasma |
| 5278 | p-luteinisoivahormoni | u/l | u/l | 285 | 244 | 95% | name+unit+values | 0 | [2.8, 3.8, 4.8, 5.4, 6.4, 8.2, 10.5, 14.5, 27.6] |  | N[66];A[22];H[12] |  |  |  | Plasma |  | Lutropin [Units/volume] in Serum or Plasma |
| 5279 | p-nh4-ion | umol/l | umol/l | 1298 | 450 | 86% | name+unit+values | 0.62 | [24, 30, 35, 41, 47, 55, 66, 83, 111] | AF[0,50] AM[0,50] | A[581] |  |  | Ammonium-ioni | Plasma | Ionized | Ammonium [Moles/volume] in Serum or Plasma |
| 5280 | p-nh4-ion |  |  | 208 | 91 | 14% | name+values | 33.65 | [23, 30, 34, 41, 50, 58, 72, 90, 125] | AF[0,50] AM[0,50] | A[68] |  |  | Ammonium-ioni | Plasma | Ionized | Ammonium [Moles/volume] in Serum or Plasma |
| 5281 | pt-apri |  |  | 1030 | 809 | 100% | name+values | 5.05 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 0.9, 1.5] | AF[,0.5] AM[,0.5] | N[173];A[187];H[173] |  |  |  | Patient |  | Aspartate aminotransferase/Platelets [Ratio] |
| 5282 | s-adioni | nmol/l | nmol/l | 1321 | 857 | 93% | name+unit+values | 0.38 | [0.9, 1.9, 2.8, 3.7, 4.7, 5.7, 6.8, 8.3, 11] | AF[0.3,10.3] | N[240];A[138];L[9];H[91] |  | S -Androstendioni |  | Serum |  | Androstenedione [Moles/volume] in Serum or Plasma |
| 5283 | s-aldos | pmol/l | pmol/l | 5875 | 4547 | 81% | name+unit+values | 0.78 | [83, 118, 155, 198, 242, 298, 368, 467, 681] | AF[0,520] AM[0,520] MF[0,520] MM[0,520] | N[1512];A[325];H[385] |  | S -Aldosteroni |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 5284 | s-aldos |  |  | 1378 | 1143 | 19% | name+values | 72.79 | [93, 129, 170, 215, 272, 341, 443, 556, 862] | AF[0,520] AM[0,520] MF[,520] | N[403];A[28];H[25] | BELOW 68% | S -Aldosteroni |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 5285 | s-aldos-p | pmol/l | pmol/l | 824 | 707 | 71% | name+unit+values | 0 | [78, 113, 152, 192, 235, 291, 365, 472, 643] | AF[,520] AM[,520] | N[7];A[126];H[14] |  | S -Aldosteroni, pysty |  | Serum | Upright (standing) | Aldosterone [Moles/volume] in Serum or Plasma --upright |
| 5286 | s-aldos-p |  |  | 329 | 271 | 29% | name+values | 21.88 | [81, 123, 173, 225, 283, 335, 403, 554, 806] | AF[,520] AM[,520] | A[30];H[23] | BELOW 21% | S -Aldosteroni, pysty |  | Serum | Upright (standing) | Aldosterone [Moles/volume] in Serum or Plasma --upright |
| 5287 | s-aldosteroni | pmol/l | pmol/l | 153 | 137 | 69% | name+unit+values | 0 | [95, 134, 172, 208, 250, 288, 376, 464, 602] | AF[0,520] AM[,520] | N[30];A[12] |  |  |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 5288 | s-amh | ug/l | ug/l | 10355 | 7851 | 87% | name+unit+values | 0.4 | [0.42, 0.86, 1.3, 1.75, 2.23, 2.86, 3.62, 4.73, 7.06] | AF[0.58,8.1] | N[3443];A[424];L[224];H[251] |  | S -Anti-Muller hormoni |  | Serum |  | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma |
| 5289 | s-amh |  |  | 1490 | 893 | 13% | name+values | 93.56 | [0.71, 1.1, 1.6, 2.1, 2.7, 3.46, 4.28, 5.21, 6.65] | AF[0.1,7.5] | N[320];A[108];L[95] | BELOW 83% | S -Anti-Muller hormoni |  | Serum |  | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma |
| 5290 | s-asetoni |  |  | 429 | 302 | 90% | name | 100 |  |  | N[138] | BELOW 98% | S -Asetoni |  | Serum |  | Acetone [Moles/volume] in Serum or Plasma |
| 5291 | s-e1 | pmol/l | pmol/l | 125 | 111 | 80% | name+unit+values | 0 | [70, 112, 137, 181, 225, 281, 351, 433, 625] |  | N[17];A[14] |  | S -Estroni |  | Serum |  | Estrone [Moles/volume] in Serum or Plasma |
| 5292 | s-follikkeliastimuloivahormoni | iu/l | iu/l | 659 | 573 | 81% | name+unit+values | 0 | [3.3, 4.7, 5.9, 7.5, 10.7, 18.7, 33.4, 54.3, 76] |  | N[8];A[23] |  |  |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 5293 | s-follikkeliastimuloivahormoni | u/l | u/l | 138 | 125 | 17% | name+unit+values | 0 | [3.3, 4.8, 5.6, 6.6, 7.8, 11, 30.3, 50.4, 76] |  | N[30] |  |  |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 5294 | s-fsh | iu/l | iu/l | 22329 | 16326 | 57% | name+unit+values | 0 | [3.2, 4.6, 5.9, 7.3, 9.5, 15, 29.1, 49, 71.2] | AF[0.2,8] AM[1,12] MF[0.2,8] | N[5419];A[513];L[54];H[608] |  | S -Follikkelia stimuloiva hormoni |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 5295 | s-fsh | u/l | u/l | 15568 | 12032 | 40% | name+unit+values | 0.57 | [3.4, 4.9, 6.1, 7.3, 9.1, 13, 25, 46.9, 72.1] | AM[1.5,12.4] | N[1796];A[261];L[43];H[107] |  | S -Follikkelia stimuloiva hormoni |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 5296 | s-fsh |  |  | 1279 | 1052 | 3% | name | 100 |  | AM[1,12] | N[84];A[53];L[201] | BELOW 53% | S -Follikkelia stimuloiva hormoni |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 5297 | s-gh | ug/l | ug/l | 221 | 118 | 73% | name+unit+values | 1.36 | [0.12, 0.2, 0.4, 0.63, 0.96, 1.3, 1.9, 2.5, 3.3] |  |  |  |  | Kasvuhormoni | Serum |  | Somatotropin [Mass/volume] in Serum or Plasma |
| 5298 | s-kilpirauhashormonit |  |  | 1727 | 1255 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Thyroid panel - Serum or Plasma |
| 5299 | s-lh | iu/l | iu/l | 9111 | 6481 | 47% | name+unit+values | 0 | [1.4, 2.23, 2.9, 3.65, 4.4, 5.4, 6.9, 10, 19.8] | AF[0.5,9] AM[0.6,12.1] | N[3103];A[388];L[295];H[341] |  | S -Luteinisoiva hormoni |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 5300 | s-lh | u/l | u/l | 7843 | 5840 | 41% | name+unit+values | 1.71 | [2.1, 3.2, 4, 4.8, 5.7, 6.8, 8.3, 11.2, 20.4] | AM[1.5,9] | N[712];A[274];L[49];H[153] |  | S -Luteinisoiva hormoni |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 5301 | s-lh |  |  | 2285 | 1717 | 12% | name+values | 68.49 | [1.9, 3, 3.9, 4.9, 6, 7.7, 9.8, 15.1, 24.1] | AM[0.6,12.1] | N[184];A[295];L[463];H[17] | BELOW 55% | S -Luteinisoiva hormoni |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 5302 | s-luteinisoivahormoni | iu/l | iu/l | 280 | 235 | 76% | name+unit+values | 0 | [1.8, 2.5, 3.2, 3.7, 4.7, 6.3, 8.7, 13.1, 26.9] |  | A[21] |  |  |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 5303 | s-prog | nmol/l | nmol/l | 4601 | 3131 | 91% | name+unit+values | 0 | [1.4, 8.1, 20.3, 27.7, 35, 41.3, 49.7, 61.4, 82.8] |  | N[861];A[35] |  | S -Progesteroni |  | Serum |  | Progesterone [Moles/volume] in Serum or Plasma |
| 5304 | s-prog |  |  | 431 | 378 | 9% | name+values | 65.43 | [0.5, 1.6, 4.1, 12.9, 23.9, 29.6, 35.9, 45, 52.9] |  | N[18];A[7] | ABOVE 2%, BELOW 35% | S -Progesteroni |  | Serum |  | Progesterone [Moles/volume] in Serum or Plasma |

