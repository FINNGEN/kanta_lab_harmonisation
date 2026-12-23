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
Here is group 113.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 535,060 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 1.000 | 1,760,430 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 3,649,880 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.964 | 52,460 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.950 | 176,770 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.948 | 2,507,330 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.947 | 26,150 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3022008 | Streptococcus agalactiae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.943 | 46,680 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 2,410 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.931 | 228,960 |
| 3043649 | Fibrin monomer [Presence] in Platelet poor plasma by Hemagglutination | LOINC | TRUE |  | 0.923 | 3,280 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.912 | 17,080 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.905 | 196,250 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.903 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.902 | 16,525,740 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3002937 | Fibrinogen [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.897 | 134,990 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.896 | 1,355,120 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 649086 | Fibrin monomer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.895 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.893 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.890 | 1,516,890 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.886 | 4,275,810 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.885 | 1,498,510 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.881 | 3,550 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3003868 | Streptococcus agalactiae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.878 | 3,100 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.876 | 0 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.875 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3002638 | Streptococcus agalactiae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.871 | 182,970 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 37173023 | D-dimer mass concentration in plasma expressed in FEU (fibrinogen equivalent units) | SNOMED | TRUE |  | 0.871 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.864 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3038383 | Fibrin D-dimer [Titer] in Platelet poor plasma | LOINC | TRUE | 1 | 0.860 | 26,440 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.859 | 3,590 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.855 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.854 | 16,821,960 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.854 | 127,870 |
| 648018 | Fibrin D-dimer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.853 | 0 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 1091604 | Streptococcus agalactiae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.852 | 0 |
| 3022380 | Streptococcus agalactiae Ag [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.852 | 1,614,860 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.849 | 407,940 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.849 | 379,610 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 73,560,830 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 46285889 | Plasma D-dimer (D-E-D) expressed in FEU (fibrinogen equivalent units) | SNOMED | TRUE |  | 0.847 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 3034309 | Streptococcus agalactiae Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 3015823 | Fibrin D-dimer [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.843 | 524,360 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.837 | 94,940 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.834 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.832 | 0 |
| 3048882 | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.831 | 313,510 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.827 | 0 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.826 | 101,230 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 220,570 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.811 | 1,410 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.811 | 2,545,970 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.809 | 29,280 |
| 1001737 | Fibrin monomer [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | g/L | 0.809 | 0 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.804 | 3,715,660 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3020276 | Fibrin monomer [Units/volume] in Platelet poor plasma by Latex agglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 4,110 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.796 | 0 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3008766 | Fibrinogen [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.788 | 0 |
| 646825 | Fibrinogen [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.786 | 0 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.782 | 0 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3043136 | Platelet factor 4 [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.767 | 32,850 |
| 3000401 | Fibrin+Fibrinogen fragments [Mass/volume] in Platelet poor plasma | LOINC | TRUE | mg/L | 0.766 | 54,090 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.750 | 0 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.746 | 212,050 |
| 42869628 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.738 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5078 | -fidd-vt |  |  | 110 | 85 | 100% | name+values | 6.36 | [0.14, 0.2, 0.23, 0.28, 0.33, 0.43, 0.54, 0.82, 1.5] |  | A[23] |  |  |  |  |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5079 | b-fidd | mg/l | mg/l | 1820 | 1414 | 82% | name+unit+values | 0.16 | [0.16, 0.2, 0.25, 0.3, 0.37, 0.47, 0.59, 0.8, 1.4] | AF[0,0.5] AM[0,0.49] | N[898];A[525];H[133] |  | B -Fibriinin D-dimeerit |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5080 | b-fidd |  |  | 391 | 330 | 18% | name+values | 39.64 | [0.17, 0.24, 0.31, 0.38, 0.47, 0.6, 0.85, 1.1, 1.98] | AF[0,0.5] AM[0,0.5] | N[73];A[100] | NEG 3%, ABOVE 9%, BELOW 25% | B -Fibriinin D-dimeerit |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5081 | b-fidd-o | mg/l | mg/l | 814 | 627 | 67% | name+unit+values | 0 | [0.16, 0.21, 0.27, 0.32, 0.4, 0.5, 0.62, 0.9, 1.51] | AF[0.1,0.5] AM[0.1,0.5] | N[342];A[64];H[208] |  |  | Fibriinin D-dimeerit (kval) | Blood | Qualitative test (also semi-quantitative) | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5082 | b-fidd-o |  |  | 392 | 343 | 33% | name+values | 32.91 | [0.1, 0.2, 0.3, 0.35, 0.45, 0.56, 0.7, 0.9, 1.77] | AF[0,0.4] AM[0,0.4] | N[124];H[73] | ABOVE 4%, BELOW 20% |  | Fibriinin D-dimeerit (kval) | Blood | Qualitative test (also semi-quantitative) | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5083 | b-fidd-vt | mg/l | mg/l | 2438 | 2239 | 73% | name+unit+values | 0.12 | [0.13, 0.16, 0.2, 0.23, 0.28, 0.33, 0.4, 0.53, 0.89] | AF[,0.5] AM[,0.5] | N[1862];A[16];H[539] |  | B -Fibriinin D-dimeerit, vieritutkimus |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5084 | b-fidd-vt |  |  | 922 | 852 | 27% | name+values | 63.99 | [0.18, 0.25, 0.31, 0.37, 0.45, 0.58, 0.77, 1.08, 1.82] | AF[,0.5] AM[,0.5] | N[407];A[66];H[34] | ABOVE 5%, BELOW 57% | B -Fibriinin D-dimeerit, vieritutkimus |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5085 | b-inrvieri |  |  | 978 | 41 | 100% | name | 0.31 |  |  |  |  |  |  | Blood |  | INR in Blood by Coagulation assay |
| 5086 | crp-vieri |  |  | 1762 | 505 | 100% | name+values | 35.58 | [6, 8, 10, 15, 21, 30, 42, 64, 103] | AF[0,10] | N[955];H[807] | ABOVE <1%, BELOW 35% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 5087 | crpvieri | mg/l | mg/l | 4902 | 2452 | 61% | name+unit+values | 0 | [4, 6, 10, 14, 20, 28, 42, 62, 94] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 5088 | crpvieri |  |  | 3096 | 1956 | 39% | name+values | 82.27 | [1.3, 1.7, 2.3, 3.1, 4.1, 5.4, 7.2, 9, 24] |  |  | ABOVE 3%, BELOW 79% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 5089 | cv19vieri |  |  | 1789 | 1281 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay |
| 5090 | ekgvieri |  |  | 429 | 346 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 5091 | fibriinind-dimeerit,pikatesti,veri | mg/l | mg/l | 281 | 258 | 83% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.6, 0.8, 1.2] |  | A[92] |  |  |  |  |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 5092 | hba1c-vieri | mmol/mol | mmol/mol | 111 | 65 | 100% | name+unit+values | 0 | [38, 41, 43, 48, 51, 54, 59, 64, 77] | AF[20,42] AM[20,42] | N[31];H[80] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood by IFCC protocol |
| 5093 | hba1cvieri | % | % | 243 | 126 | 19% | name+unit+values | 0 | [5.6, 5.8, 6.1, 6.3, 6.6, 6.9, 7.4, 7.8, 8.3] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 5094 | hba1cvieri | mmol/mol | mmol/mol | 593 | 293 | 46% | name+unit+values | 0 | [38, 42, 44, 47, 50, 54, 59, 64, 72] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood by IFCC protocol |
| 5095 | hba1cvieri |  |  | 467 | 213 | 36% | name | 96.79 |  |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 5096 | hbvieri | g/l | g/l | 1634 | 1035 | 98% | name+unit+values | 0.06 | [96, 106, 114, 120, 125, 130, 135, 141, 149] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 5097 | inr-vieri |  |  | 8661 | 209 | 100% | name+values | 0.31 | [1.8, 2, 2.2, 2.3, 2.4, 2.6, 2.8, 3, 3.4] | AF[0.8,3.5] AM[0.8,3.5] | N[7305];L[21];H[513] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 5098 | inrvieri | inr | inr | 1325 | 69 | 96% | name+unit+values | 0.08 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.3] |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 5099 | multistix-vieri,alb |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 37%, NEG 63% |  |  |  |  | Albumin [Presence] in Urine by Test strip |
| 5100 | multistix-vieri,eryt |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 48%, NEG 52% |  |  |  |  | Erythrocytes [Presence] in Urine by Test strip |
| 5101 | multistix-vieri,gluk |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 15%, NEG 85% |  |  |  |  | Glucose [Presence] in Urine by Test strip |
| 5102 | multistix-vieri,keto |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 10%, NEG 90% |  |  |  |  | Ketones [Presence] in Urine by Test strip |
| 5103 | multistix-vieri,leuk |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 39%, NEG 61% |  |  |  |  | Leukocytes [Presence] in Urine by Test strip |
| 5104 | multistix-vieri,nitr |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 13%, NEG 87% |  |  |  |  | Nitrite [Presence] in Urine by Test strip |
| 5105 | multistix-vieri,ph |  |  | 134 | 97 | 100% | name+values | 1.49 | [5, 5, 5, 6, 6, 6, 6, 6.5, 7] |  |  |  |  |  |  |  | pH of Urine by Test strip |
| 5106 | na-hepveri |  |  | 102 | 83 | 100% | name | 100 |  |  |  |  |  |  | Nail |  | Sodium [Moles/volume] in Blood |
| 5107 | p-fibriinidimeerit | mg/l | mg/l | 591 | 536 | 91% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.4, 0.5, 0.7, 0.9, 1.4, 2.3] | AF[0,0.5] AM[0,0.5] | N[317];H[274] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5108 | p-fibriinind-dimeerit | mg/l | mg/l | 1586 | 1358 | 86% | name+unit+values | 0.19 | [0.3, 0.3, 0.4, 0.6, 0.7, 0.9, 1.3, 1.9, 3.8] | AF[,0.5] AM[,0.5] | N[22];A[1021];H[16] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5109 | p-fibriinind-dimeerit |  |  | 250 | 234 | 14% | name | 100 |  | AF[0,0.5] AM[,0.5] | N[14] | BELOW 91% |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5110 | p-fibriinind-dimeerit,laskimon.vierit.lab:ssa | mg/l | mg/l | 127 | 105 | 93% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.4, 0.5, 0.6, 0.8, 1.1, 1.9] |  | H[61] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5111 | p-fibriinind-dimeeritpika,hoitoyksiköt | mg/l | mg/l | 120 | 118 | 58% | name+unit+values | 0 | [0.16, 0.22, 0.3, 0.34, 0.38, 0.45, 0.66, 0.87, 1.22] |  | H[45] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5112 | p-fidd | mg/l | mg/l | 135920 | 75985 | 81% | name+unit+values | 0.52 | [0.22, 0.3, 0.4, 0.53, 0.7, 1, 1.4, 2.1, 4.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[14555];A[48914];AA[14];H[35105];HH[242] |  | P -Fibriinin D-dimeerit |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5113 | p-fidd |  |  | 30907 | 23342 | 19% | name | 100 |  | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[7782];A[903];AA[18];L[8];H[118];HH[9] | POS <1%, NEG 2%, ABOVE 2%, BELOW 90% | P -Fibriinin D-dimeerit |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5114 | p-fidd-o | mg/l | mg/l | 13715 | 11102 | 82% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.6, 1] | AF[0,0.5] AM[0,0.5] | N[1006];A[291];H[2580] |  | P -Fibriinin D-dimeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5115 | p-fidd-o |  |  | 2981 | 2625 | 18% | name+values | 77.52 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 0.9, 1.6] | AF[,0.5] AM[,0.5] | N[59];A[48];H[265] | POS 1%, NEG 4%, ABOVE 4%, BELOW 61% | P -Fibriinin D-dimeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5116 | p-fidd-vt | mg/l | mg/l | 624 | 504 | 71% | name+unit+values | 0.8 | [0.16, 0.2, 0.3, 0.35, 0.4, 0.5, 0.7, 1.1, 2] |  | N[57];A[246] |  |  | Fibriinin D-dimeerit, vieritutkimus | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5117 | p-fidd-vt |  |  | 256 | 228 | 29% | name+values | 25 | [0.14, 0.19, 0.26, 0.38, 0.44, 0.52, 0.72, 1.1, 1.83] | AF[,0.5] AM[,0.5] | N[14];A[70] | ABOVE 7%, BELOW 14% |  | Fibriinin D-dimeerit, vieritutkimus | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 5118 | p-fimo-o |  |  | 129 | 118 | 100% | name | 100 |  |  | A[9] | NEG 87% | P -Fibriinimonomeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Fibrin monomer [Presence] in Platelet poor plasma |
| 5119 | s-aspvere | u/ml | u/ml | 106 | 106 | 52% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.01, 0.01, 0.03] |  | N[9] |  |  |  | Serum |  |  |
| 5120 | strbvieri |  |  | 511 | 404 | 100% | name | 100 |  |  | A[28] | NEG 82% |  |  |  |  | Streptococcus agalactiae [Presence] in Specimen |
| 5121 | tntvieri |  |  | 185 | 146 | 89% | name | 100 |  |  |  | BELOW 86% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Blood |

