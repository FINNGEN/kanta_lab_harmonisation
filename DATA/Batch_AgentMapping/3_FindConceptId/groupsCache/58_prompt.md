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
Here is group 58.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3031569 | Natriuretic peptide B [Mass/volume] in Blood | LOINC | TRUE | ng/L | 1.000 | 11,995,540 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3011363 | Streptococcus pneumoniae Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 153,240 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 38,655,570 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.952 | 16,525,740 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 11,465,700 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 7,690 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.935 | 17,890 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.933 | 6,430 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.929 | 6,007,880 |
| 3004484 | Streptococcus pneumoniae Ag [Presence] in Sputum | LOINC | TRUE |  | 0.922 | 0 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.913 | 2,507,330 |
| 3966310 | Neurofilament light chain [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.913 | 0 |
| 46236341 | Streptococcus pneumoniae Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 4,040 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.903 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.899 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.899 | 562,590 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.897 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.895 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.892 | 1,614,860 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 33,370 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.882 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3014286 | Streptococcus pneumoniae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.875 | 5,680 |
| 3052295 | Natriuretic peptide B [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.875 | 23,020 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.875 | 0 |
| 3009873 | Streptococcus pneumoniae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.873 | 4,590 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 3006358 | Streptococcus pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.869 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.868 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 43533710 | Streptococcus pneumoniae Ag [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.864 | 0 |
| 3015683 | Streptococcus pneumoniae Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.862 | 0 |
| 3965715 | Neurofilament light chain [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.861 | 0 |
| 4038339 | Gene mutation analysis | SNOMED | TRUE |  | 0.860 | 154,250 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.858 | 1,516,890 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3012734 | Streptococcus pneumoniae Ag [Presence] in Sputum by Immunofluorescence | LOINC | TRUE |  | 0.856 | 0 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.854 | 1,465,220 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 7,356,980 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.847 | 3,960 |
| 1617093 | Nuclear antibody panel - Serum | LOINC | TRUE |  | 0.846 | 0 |
| 1469998 | Natriuretic peptide B [Mass/volume] adjusted for eGFR in Serum or Plasma | LOINC | TRUE | ng/L | 0.843 | 0 |
| 3029058 | Nuclear matrix protein 22 [Presence] in Urine | LOINC | TRUE |  | 0.840 | 20,130 |
| 3042547 | Nuclear matrix Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 4248677 | Paroxysmal nocturnal hemoglobinuria cell marker analysis | SNOMED | TRUE |  | 0.835 | 0 |
| 648098 | Neurofilament light chain [Z-score] in Serum or Plasma | LOINC | FALSE |  | 0.834 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.833 | 116,475,150 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.833 | 280,910 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.829 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.828 | 242,680 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.828 | 3,361,380 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 1246792 | Detection of Streptococcus pneumoniae antigen in urine | SNOMED | TRUE |  | 0.826 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.826 | 0 |
| 646953 | Natriuretic peptide B [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.824 | 0 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.819 | 1,077,500 |
| 3003234 | Neurophysin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.819 | 0 |
| 37393172 | Paroxysmal nocturnal haemoglobinuria cell marker analysis | SNOMED | TRUE |  | 0.816 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.812 | 4,390 |
| 3012537 | Nuclear Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.811 | 781,830 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.810 | 652,380 |
| 21491848 | Neurofilament heavy chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.808 | 0 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.807 | 7,670 |
| 21491710 | Neurofilament medium chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.806 | 0 |
| 3042232 | Nuclear matrix Ab pattern [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.804 | 0 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 23,910 |
| 3041395 | Nucleosome Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 0 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.803 | 76,260 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 7,730 |
| 3050945 | Nuclear pore protein gp210 Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.797 | 1,370 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.794 | 3,370,090 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.792 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.790 | 5,740 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 645117 | Mini nutritional assessment - short form 3 months Reported.MNA-SF | LOINC | FALSE |  | 0.776 | 0 |
| 36032206 | TERT gene promotor region targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.776 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.773 | 644,840 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.772 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.771 | 0 |
| 646654 | Melanoma-associated antigen 4 panel - Tissue by Immune stain | LOINC | FALSE |  | 0.769 | 0 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 0.764 | 3,594,510 |
| 44806471 | Paroxysmal nocturnal haemoglobinuria glycosyl-PI measurement | SNOMED | TRUE |  | 0.762 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.762 | 655,680 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.762 | 2,160 |
| 1617175 | Brain-derived neurotrophic factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.759 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.759 | 0 |
| 619477 | MNA - Mini Nutritional Assessment | SNOMED | TRUE |  | 0.757 | 0 |
| 1988190 | Norepinephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.756 | 0 |
| 3000288 | Sodium/Potassium [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 40484179 | Targeted analysis for gene mutation | SNOMED | TRUE |  | 0.755 | 0 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.755 | 0 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.753 | 6,330 |
| 42870543 | ENG gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.753 | 0 |
| 1092341 | POLE targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.749 | 0 |
| 40769162 | HBA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.749 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.749 | 0 |
| 1091504 | H3C14 gene targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.749 | 0 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.748 | 0 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.748 | 1,840 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.747 | 0 |
| 3028531 | Enolase.neuron specific [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.747 | 29,420 |
| 1175525 | PNH GPI-Linked WBC and RBC Ag Panel - Blood | LOINC | TRUE |  | 0.747 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.747 | 404,120 |
| 36304516 | KIT gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.746 | 0 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.745 | 1,660 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 1092160 | HBG2 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.744 | 0 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.743 | 0 |
| 3037063 | GBA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 44816923 | CEBPA gene full mutation analysis in Bone marrow by Sequencing | LOINC | TRUE |  | 0.743 | 0 |
| 46236291 | ENG gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.743 | 0 |
| 3044283 | MT-TK gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 646557 | Potassium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.741 | 0 |
| 1001555 | Platelet surface glycoprotein disorders panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.741 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.740 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.739 | 136,230 |
| 3036128 | AR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.739 | 0 |
| 3042456 | RET gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.738 | 0 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.735 | 18,000 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.735 | 163,440 |
| 1001826 | Large B-cell lymphoma classification panel - Tissue | LOINC | TRUE |  | 0.730 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.730 | 0 |
| 733021 | Neurofilament light chain, digital immunoassay, plasma, quantitative | CPT4 | TRUE |  | 0.730 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.730 | 0 |
| 21494671 | JAK2 gene exon 14 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.727 | 0 |
| 4092631 | Maximum mid-expiratory flow rate | SNOMED | TRUE |  | 0.727 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.723 | 0 |
| 4211232 | Semen analysis, motility and count | SNOMED | TRUE |  | 0.720 | 113,630 |
| 44816924 | MPL gene mutations tested for in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.720 | 0 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.717 | 0 |
| 42528767 | Chromosome painting analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.715 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.712 | 0 |
| 3039618 | Terminal deoxyribonucleotidyl transferase cells/cells in Tissue by Flow cytometry (FC) | LOINC | TRUE | % | 0.709 | 0 |
| 4043595 | Semen examination - general | SNOMED | TRUE |  | 0.709 | 232,050 |
| 3004540 | DNA index in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.708 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.708 | 17,050 |
| 3051270 | Natural killer cell panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.707 | 2,270 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.707 | 0 |
| 46236490 | Tumor morphology panel Cancer | LOINC | TRUE |  | 0.705 | 0 |
| 36659666 | Hemoglobin panel - Blood by HPLC | LOINC | TRUE |  | 0.705 | 0 |
| 3042039 | Cytokeratin Cam5.2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.699 | 0 |
| 3049551 | Pancytokeratin Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.696 | 0 |
| 43533931 | D2-40 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.693 | 0 |
| 3051332 | CD31 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.692 | 0 |
| 37398967 | DNA (deoxyribonucleic acid) studies | SNOMED | TRUE |  | 0.692 | 0 |
| 37477084 | Rapid Eating Assessment for Participants - Shortened Version score | SNOMED | FALSE |  | 0.691 | 0 |
| 36032103 | Hematopoietic progenitor cell product characterization panel - Blood product unit by Flow cytometry (FC) | LOINC | TRUE |  | 0.690 | 0 |
| 3030442 | WT-1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.686 | 0 |
| 1989221 | p40 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.686 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.686 | 82,760 |
| 40763308 | DNA index 4 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.686 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.686 | 220,360 |
| 42529558 | PD-L1 by clone 22C3 [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.686 | 0 |
| 3031196 | DNA index 2 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.685 | 0 |
| 646204 | Terminal deoxyribonucleotidyl transferase cells/Cells in Specimen by Flow cytometry (FC) | LOINC | FALSE |  | 0.685 | 0 |
| 648972 | Terminal deoxyribonucleotidyl transferase cells/Cells in Bone marrow by Flow cytometry (FC) | LOINC | FALSE |  | 0.683 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.675 | 33,030 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.674 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.673 | 0 |
| 3044640 | Blood type and Crossmatch panel - Blood | LOINC | TRUE |  | 0.670 | 318,400 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.670 | 684,850 |
| 1450894 | Mini-Addenbrooke's Cognitive Examination total score | SNOMED | TRUE |  | 0.669 | 0 |
| 507530 | Dietetic Intervention for Adult Undernutrition TOM (Therapy Outcome Measure) participation score | SNOMED | TRUE |  | 0.665 | 0 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.664 | 0 |
| 4165125 | Modified mini-mental state examination | SNOMED | TRUE |  | 0.663 | 0 |
| 1450896 | Mini-Addenbrooke's Cognitive Examination memory score | SNOMED | TRUE |  | 0.659 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.659 | 1,518,890 |
| 4169175 | Mini-mental state examination | SNOMED | TRUE |  | 0.657 | 1,615,960 |
| 37175417 | FRAIL (fatigue, resistance, ambulation, illness, and loss of weight) scale score | SNOMED | TRUE |  | 0.653 | 0 |
| 40758337 | DNA analysis discrete sequence variation panel | LOINC | TRUE |  | 0.648 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.638 | 0 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.629 | 0 |
| 4192546 | Blood porphyrin DNA analysis | SNOMED | TRUE |  | 0.623 | 0 |
| 3038762 | Genetic disease DNA analysis panel | LOINC | TRUE |  | 0.623 | 0 |
| 3966309 | Genetic disease DNA and RNA analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.618 | 0 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.617 | 3,956,220 |
| 4322045 | Polymerase chain reaction analysis | SNOMED | TRUE |  | 0.613 | 29,670 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.610 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.605 | 72,776,170 |
| 3051367 | DNA change type | LOINC | TRUE |  | 0.602 | 1,620 |
| 4101773 | Blood cell analysis | SNOMED | TRUE |  | 0.597 | 0 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.596 | 92,593,680 |
| 3040246 | Genetic analysis report | LOINC | TRUE |  | 0.596 | 273,750 |
| 3966771 | DNAI1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.596 | 0 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.592 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.590 | 34,900 |
| 21491379 | Acenocoumarol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.588 | 0 |
| 44807544 | Adenovirus genotype determination by DNA (deoxyribonucleic acid) analysis | SNOMED | TRUE |  | 0.583 | 0 |
| 3034698 | Nitrate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.571 | 7,019,740 |
| 4098497 | PCR for genomic fingerprinting | SNOMED | TRUE |  | 0.506 | 0 |
| 43055123 | DNA double strand [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.500 | 11,070 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2693 | -nxp2 |  |  | 874 | 765 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Nuclear matrix protein 2 Ab [Presence] in Serum |
| 2694 | b-bnp-v |  |  | 126 | 66 | 100% | name+values | 2.38 | [27.5, 63.5, 113, 276, 389, 537, 801, 932, 1860] |  | A[88] |  |  |  | Blood | Free or unconjugated | Natriuretic peptide B [Mass/volume] in Blood |
| 2695 | b-dnabpg |  |  | 104 | 88 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | DNA analysis in Blood |
| 2696 | b-dnamut | form | form | 581 | 551 | 27% | name+unit | 100 |  |  |  |  |  |  | Blood |  | Gene mutation analysis in Blood |
| 2697 | b-dnamut |  |  | 1586 | 1422 | 73% | name | 100 |  |  | A[9] |  |  |  | Blood |  | Gene mutation analysis in Blood |
| 2698 | b-na-pt | mmol/l | mmol/l | 514 | 415 | 82% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 140, 141, 142] | AF[137,144] AM[137,144] | N[354];A[128] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 2699 | b-na-pt |  |  | 113 | 93 | 18% | name+values | 0.88 | [133, 136, 137, 138, 138, 139, 140, 141, 142] | AF[137,144] | N[82] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 2700 | b-na-v | mmol/l | mmol/l | 130 | 95 | 100% | name+unit+values | 0 | [128, 131, 132, 134, 135, 136, 137, 138, 140] |  | A[81] |  |  |  | Blood | Free or unconjugated | Sodium [Moles/volume] in Blood |
| 2701 | b-nil |  |  | 5239 | 4643 | 100% | name | 100 |  |  | N[2355] |  |  |  | Blood |  |  |
| 2702 | b-panel-l |  |  | 163 | 153 | 100% | name | 100 |  |  | N[77] |  |  |  | Blood |  | Panel - Blood |
| 2703 | b-panel-m |  |  | 306 | 294 | 100% | name | 100 |  |  | N[72] |  |  |  | Blood | Supine (lying down) | Panel - Blood |
| 2704 | b-panel-s |  |  | 1102 | 1070 | 100% | name | 100 |  |  | N[537] |  |  |  | Blood | Stimulation, stimulated | Panel - Blood |
| 2705 | b-pnh-la |  |  | 566 | 412 | 100% | name | 100 |  |  | N[153] |  |  |  | Blood |  | Paroxysmal nocturnal hemoglobinuria panel - Blood by Flow cytometry |
| 2706 | b-tni-v |  |  | 272 | 161 | 100% | name | 85.66 |  |  | A[7] | BELOW 86% |  |  | Blood | Free or unconjugated | Troponin I.cardiac [Mass/volume] in Blood |
| 2707 | bm-dnamut |  |  | 120 | 100 | 78% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Gene mutation analysis in Bone marrow |
| 2708 | dna-läh |  |  | 273 | 268 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA analysis |
| 2709 | dnauut1 |  |  | 166 | 165 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA extraction |
| 2710 | mna-lyhyt |  |  | 116 | 82 | 100% | name | 75 |  |  |  |  |  |  |  |  | Mini nutritional assessment short form score |
| 2711 | nxp2 |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  |  | Nuclear matrix protein 2 Ab [Presence] in Serum |
| 2712 | p-na-pa | mmol/l | mmol/l | 200 | 168 | 100% | name+unit+values | 0 | [136, 138, 140, 141, 142, 142, 143, 144, 145] | AF[137,144] AM[137,144] | L[27];H[28] |  |  |  | Plasma | Long-term / prolonged | Sodium [Moles/volume] in Serum or Plasma |
| 2713 | p-na-pt | mmol/l | mmol/l | 530 | 309 | 100% | name+unit+values | 0 | [135, 137, 138, 139, 139, 140, 141, 141, 142] |  | A[99] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2714 | p-na. | mmol/l | mmol/l | 1467 | 727 | 100% | name+unit+values | 0 | [135, 137, 138, 140, 141, 141, 142, 143, 144] | AF[137,145] | A[295] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2715 | p-na: | mmol/l | mmol/l | 621 | 280 | 100% | name+unit+values | 0 | [132, 134, 135, 136, 138, 139, 140, 141, 142] |  | A[266] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2716 | p-nak |  |  | 261989 | 31393 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Sodium and Potassium panel - Serum or Plasma |
| 2717 | p-nap | mmol/l | mmol/l | 342 | 109 | 100% | name+unit+values | 0.29 | [133, 135, 137, 139, 140, 141, 142, 143, 145] | AF[137,145] AM[137,145] | N[224];L[91];H[27] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2718 | p-nfl | ng/l | ng/l | 114 | 103 | 91% | name+unit+values | 0 | [7, 8.7, 11, 13.9, 16.8, 20.7, 24.5, 37.8, 61.9] |  | N[23];H[13] |  |  |  | Plasma |  | Neurofilament light polypeptide [Mass/volume] in Serum or Plasma |
| 2719 | p-pbnp-lb | ng/l | ng/l | 1243 | 583 | 88% | name+unit+values | 0 | [112, 182, 286, 449, 697, 1048, 1454, 2139, 3782] | AF[,125] AM[,125] | A[1103] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 2720 | p-pbnp-lb |  |  | 174 | 141 | 12% | name | 100 |  | AM[,125] | A[37] | ABOVE 20%, BELOW 76% |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 2721 | peak |  |  | 104 | 95 | 90% | name | 100 |  |  | L[31] |  |  |  |  |  | Peak expiratory flow [Volume/time] |
| 2722 | pneag |  |  | 244 | 174 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Streptococcus pneumoniae Ag [Presence] |
| 2723 | ps-nieluag |  |  | 2330 | 2108 | 100% | name | 100 |  |  |  | NEG 4% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2724 | pt-nselv |  |  | 381 | 138 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2725 | pt-näesiv |  |  | 482 | 156 | 100% | name | 100 |  |  | N[48] |  |  |  | Patient |  |  |
| 2726 | s-anaty-jt |  |  | 273 | 245 | 100% | name | 100 |  |  | A[14] |  |  |  | Serum | Follow-up test | Nuclear Ab panel - Serum |
| 2727 | s-nfl | ng/l | ng/l | 120 | 113 | 100% | name+unit+values | 0 | [8.75, 12.4, 13.5, 16.6, 21.2, 24.6, 28.4, 40.2, 64.2] |  | N[85];H[22] |  |  |  | Serum |  | Neurofilament light polypeptide [Mass/volume] in Serum or Plasma |
| 2728 | s-nxp2-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | Nuclear matrix protein 2 Ab [Presence] in Serum |
| 2729 | snabb-crp |  |  | 2149 | 653 | 100% | name+values | 40.07 | [3.7, 7, 10, 15, 22, 30, 41, 57, 84] | AF[0,8] AM[0,8] | N[1159];A[990] | ABOVE <1%, BELOW 34% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 2730 | snabb-inr |  |  | 6286 | 104 | 100% | name+values | 0.37 | [1.8, 2, 2.1, 2.2, 2.4, 2.5, 2.7, 2.9, 3.2] |  |  |  |  |  |  |  | INR in Blood |
| 2731 | sp-anal-s |  |  | 685 | 558 | 100% | name | 100 |  |  |  |  |  |  | Sperm / semen | Stimulation, stimulated | Semen analysis panel - Semen |
| 2732 | ts-dnaflow |  |  | 349 | 194 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | DNA analysis in Tissue by Flow cytometry |
| 2733 | ts-dnamut | form | form | 104 | 102 | 24% | name+unit | 100 |  |  |  |  |  |  | Tissue |  | Gene mutation analysis in Tissue |
| 2734 | ts-dnamut |  |  | 322 | 287 | 76% | name | 100 |  |  |  |  |  |  | Tissue |  | Gene mutation analysis in Tissue |
| 2735 | ts-fnab-p |  |  | 220 | 212 | 100% | name | 100 |  |  |  |  |  |  | Tissue | Upright (standing) | Microscopic observation [Identifier] in Fine needle aspirate |
| 2736 | ts-panel-l |  |  | 558 | 451 | 100% | name | 100 |  |  | N[363] |  |  |  | Tissue |  | Immunohistochemistry panel - Tissue |
| 2737 | u-pneuag |  |  | 2059 | 1665 | 100% | name | 100 |  |  | A[118] | POS 6%, NEG 94% |  |  | Urine |  | Streptococcus pneumoniae Ag [Presence] in Urine |

