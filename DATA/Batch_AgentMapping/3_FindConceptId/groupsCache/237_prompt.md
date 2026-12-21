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
Here is group 237.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 1.000 | 613,875,770 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 1.000 | 220,360 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 3,940 |
| 3031619 | Immune complex [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.957 | 0 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 1,380 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 2,160 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 1,001,130 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 13,580 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.932 | 0 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.928 | 44,330 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.920 | 2,510 |
| 3965715 | Neurofilament light chain [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.918 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 66,300 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.912 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.910 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.905 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.903 | 1,890 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 686,690 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.901 | 15,180,960 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.899 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.898 | 49,040 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.897 | 0 |
| 3041386 | Immune complex [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3045431 | Immune complex.IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.895 | 0 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.894 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 0 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.891 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.891 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.890 | 0 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 1,258,310 |
| 3017905 | Immune complex [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.887 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 3966310 | Neurofilament light chain [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.884 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.881 | 2,670 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3966513 | Influenza virus A and Influenza virus B and SARS coronavirus 2 RNA panel - Nose by NAA with non-probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.879 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.878 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.877 | 0 |
| 3045714 | Immune complex.IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.876 | 0 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 935,450 |
| 3002202 | Microscopic observation [Identifier] in Tissue by Dark field examination | LOINC | TRUE |  | 0.876 | 0 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.876 | 754,360 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.875 | 237,200 |
| 40763637 | TCRB gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 40759999 | TCRB gene+TCRD gene+TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.867 | 0 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.865 | 0 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.865 | 2,390 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.853 | 0 |
| 4033233 | Peripheral blood smear interpretation | SNOMED | TRUE |  | 0.853 | 2,052,220 |
| 3036551 | Spermatozoa [Morphology] in Semen | LOINC | TRUE |  | 0.853 | 79,420 |
| 3008423 | TCRB gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 3,550 |
| 647128 | Immune complex [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.853 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.853 | 116,475,150 |
| 3008178 | Immune complex [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 0 |
| 3966328 | TCRB gene and TCRG gene rearrangements in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 3017962 | TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 7,120 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.843 | 7,310 |
| 21491710 | Neurofilament medium chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.842 | 0 |
| 21491848 | Neurofilament heavy chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.841 | 0 |
| 3050998 | Immune Complex C3d [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.840 | 1,170 |
| 4095024 | Spermatozoa morphology | SNOMED | TRUE |  | 0.840 | 0 |
| 3017425 | TCRD gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 3017829 | Kappa LC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.833 | 8,130 |
| 3004674 | Lambda LC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 37174417 | Differential count of white blood cells by manual method | SNOMED | TRUE |  | 0.826 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.822 | 192,170 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 3052607 | Immune complex.IgG [Mass/volume] in Serum or Plasma by C1q binding assay | LOINC | TRUE | mg/L | 0.817 | 0 |
| 36032270 | Cell count and Differential panel - Sputum by Manual count | LOINC | TRUE |  | 0.815 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.815 | 2,600 |
| 37174403 | sFlt-1 (soluble fms-like tyrosine kinase 1)/PlGF (placental growth factor) mass concentration ratio in serum | SNOMED | TRUE |  | 0.815 | 0 |
| 648098 | Neurofilament light chain [Z-score] in Serum or Plasma | LOINC | FALSE |  | 0.814 | 0 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.814 | 0 |
| 3966516 | TCRB gene and TCRG gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.813 | 0 |
| 1616462 | Apolipoprotein E and beta amyloid Alzheimer's risk panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.812 | 0 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.812 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |
| 40489833 | Ankle brachial pressure index | SNOMED | TRUE |  | 0.810 | 39,950 |
| 3965517 | TCRB gene and TCRG gene rearrangements in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.809 | 0 |
| 40763635 | TCRB gene rearrangements [Presence] in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.807 | 5,977,360 |
| 36303911 | Respiratory pathogens panel - Bronchoalveolar lavage by Immunofluorescence | LOINC | TRUE |  | 0.804 | 0 |
| 4261983 | Complete blood count with white cell differential, manual | SNOMED | TRUE |  | 0.802 | 42,801,540 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.802 | 0 |
| 1617702 | Prion disease biomarker panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.801 | 0 |
| 3039150 | Biopsy [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.801 | 76,070 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.801 | 5,911,060 |
| 4016237 | Peripheral blood smear examination, light microscopy | SNOMED | TRUE |  | 0.799 | 0 |
| 709854 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer), genomic sequence analysis panel utilizing a combination of NGS, Sanger, MLPA, and array CGH, with mRNA analytics to res... | CPT4 | TRUE |  | 0.796 | 0 |
| 40763636 | TCRB gene rearrangements [Presence] in Cerebral spinal fluid by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 37174416 | Differential count of white blood cells by automated method | SNOMED | TRUE |  | 0.794 | 0 |
| 3051399 | Genetic variant clinical significance [Interpretation] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 1,100 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.792 | 5,701,050 |
| 3001226 | Respiratory syncytial virus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.791 | 6,820 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.788 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.788 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.785 | 17,650 |
| 4012477 | Glucose tolerance test | SNOMED | TRUE |  | 0.784 | 3,613,610 |
| 37021170 | Staphylococcus aureus DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.783 | 3,190 |
| 36659857 | Dementia autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.782 | 0 |
| 42627945 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer, hereditary pancreatic cancer, hereditary prostate cancer), genomic sequence analysis panel, 5 or more genes, interrogati... | CPT4 | TRUE |  | 0.782 | 49,720 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.781 | 1,518,890 |
| 709880 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer), genomic sequence analysis and deletion/duplication analysis panel (ATM, BRCA1, BRCA2, CDH1, CHEK2, PALB2, PTEN, and TP53) | CPT4 | TRUE |  | 0.781 | 0 |
| 3003234 | Neurophysin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.779 | 0 |
| 709855 | Hereditary ovarian cancer (eg, hereditary ovarian cancer, hereditary endometrial cancer), genomic sequence analysis panel utilizing a combination of NGS, Sanger, MLPA, and array CGH, with mRNA analytics to resolve variants of unknown significance when... | CPT4 | TRUE |  | 0.778 | 0 |
| 46237026 | Ankle-brachial index | LOINC | TRUE |  | 0.776 | 1,665,530 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.776 | 0 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.775 | 0 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.775 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.775 | 375,926,800 |
| 44805248 | Left ankle brachial pressure index | SNOMED | TRUE |  | 0.773 | 0 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.773 | 4,215,980 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.772 | 0 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.772 | 0 |
| 3037234 | Variant lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.772 | 2,936,410 |
| 40765095 | Chromosome analysis.metaphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.771 | 0 |
| 36204323 | Chromosome analysis in Amniotic fluid or Chorionic villus sample by Microarray | LOINC | TRUE |  | 0.770 | 0 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.769 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.769 | 72,776,170 |
| 44805247 | Right ankle brachial pressure index | SNOMED | TRUE |  | 0.767 | 0 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.767 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 3024557 | Granulocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.764 | 1,536,140 |
| 1002204 | Genetic variant diagnostic significance [Interpretation] in Blood or Tissue Narrative | LOINC | TRUE |  | 0.764 | 0 |
| 3049841 | Bordetella pertussis [Presence] in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.762 | 63,730 |
| 742194 | Hereditary pan cancer (eg, hereditary breast and ovarian cancer, hereditary endometrial cancer, hereditary colorectal cancer), genomic sequence analysis panel utilizing a combination of ngs, sanger, mlpa, and array cgh, with mrna analytics... (Deprecated) | CPT4 | TRUE |  | 0.762 | 0 |
| 3051257 | Erythrocyte morphology [Interpretation] in Urine sediment by Light microscopy Narrative | LOINC | TRUE |  | 0.762 | 154,800 |
| 3004649 | Leukocytes other/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.761 | 236,770 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.761 | 1,878,280 |
| 3018760 | Blood smear finding [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.761 | 998,290 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.756 | 716,020 |
| 44790867 | Extended glucose tolerance test | SNOMED | TRUE |  | 0.756 | 0 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.756 | 0 |
| 21493137 | IVD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.750 | 0 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.750 | 0 |
| 46234908 | INS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.749 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.749 | 0 |
| 4036357 | Evaluation of spermatozoa morphology | SNOMED | TRUE |  | 0.748 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.747 | 19,566,170 |
| 3009203 | Cardiac echo study Procedure | LOINC | TRUE |  | 0.747 | 0 |
| 1469804 | Lymphocytes/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.746 | 0 |
| 46234916 | AIP gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.745 | 0 |
| 21493419 | GATA1 gene exon 2 targeted mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.744 | 0 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 5,740 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.743 | 0 |
| 40765092 | Chromosome analysis panel - Amniotic fluid by G-banded | LOINC | TRUE |  | 0.743 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.741 | 684,850 |
| 42742290 | BRCA2 (BRCA2, DNA repair associated) (eg, hereditary breast and ovarian cancer) gene analysis; full sequence analysis | CPT4 | TRUE |  | 0.741 | 8,670 |
| 3011368 | Poikilocytosis [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.741 | 3,904,040 |
| 3033034 | Cytology report of Bronchoalveolar lavage Cyto stain | LOINC | TRUE |  | 0.741 | 0 |
| 46236823 | TAT gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.740 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.738 | 5,093,210 |
| 42627946 | Hereditary breast cancer-related disorders (eg, hereditary breast cancer, hereditary ovarian cancer, hereditary endometrial cancer); duplication/deletion analysis panel, must include analyses for BRCA1, BRCA2, MLH1, MSH2, and STK11 (Deprecated) | CPT4 | TRUE |  | 0.738 | 17,860 |
| 733021 | Neurofilament light chain, digital immunoassay, plasma, quantitative | CPT4 | TRUE |  | 0.737 | 0 |
| 46236291 | ENG gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.737 | 0 |
| 36659935 | BTD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.736 | 0 |
| 4258412 | Echocardiography test interpretation | SNOMED | TRUE |  | 0.735 | 0 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.735 | 5,921,990 |
| 3025682 | Biopsy [Interpretation] in Thyroid Narrative | LOINC | TRUE |  | 0.734 | 0 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.734 | 21,580 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.734 | 9,650 |
| 3037885 | Microcytes [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.732 | 2,759,100 |
| 1469835 | Neutrophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.732 | 0 |
| 3012757 | Neuronal thread protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.732 | 0 |
| 21493850 | Differential panel - Bronchial specimen | LOINC | TRUE |  | 0.732 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.732 | 0 |
| 3002061 | Neurotensin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.728 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 3043419 | Normocytic [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.728 | 263,390 |
| 3021502 | Macrocytes [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.727 | 3,057,410 |
| 1616849 | Chromosome analysis in Products of Conception by Microarray | LOINC | TRUE |  | 0.727 | 0 |
| 36305114 | Diastolic blood pressure--post exercise | LOINC | TRUE |  | 0.727 | 0 |
| 43055358 | Variant lymphocytes/Leukocytes [Pure number fraction] in Blood by Manual count | LOINC | TRUE |  | 0.726 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.726 | 0 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.725 | 11,507,800 |
| 3032885 | Biopsy [Interpretation] in Muscle Narrative | LOINC | TRUE |  | 0.725 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.725 | 213,920,280 |
| 4041970 | Spermatozoa morphology differential count | SNOMED | TRUE |  | 0.724 | 0 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.723 | 9,460 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.722 | 1,440 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.722 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.721 | 0 |
| 4014029 | Glucagon tolerance test | SNOMED | TRUE |  | 0.721 | 5,530 |
| 3040197 | Anisochromasia [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.721 | 0 |
| 21492882 | Spermatozoa.normal morphology [#] in Semen by Automated count | LOINC | TRUE | 10*6 | 0.721 | 0 |
| 40766217 | Epithelial cells.squamous [Presence] in Bronchoalveolar lavage | LOINC | TRUE |  | 0.720 | 0 |
| 745579 | Neurofilament light chain (nfl), chemiluminescent enzyme immunoassay, plasma, quantitative (Deprecated) | CPT4 | TRUE |  | 0.720 | 0 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.720 | 0 |
| 40769155 | Spermatozoa Abnormal head shape/Spermatozoa in Semen | LOINC | TRUE | % | 0.719 | 0 |
| 36303525 | Systolic blood pressure--post exercise | LOINC | TRUE |  | 0.719 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.718 | 2,900 |
| 44816653 | Placental growth factor [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.717 | 0 |
| 3036354 | Leukocytes other [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.716 | 1,720 |
| 37398286 | Sperm morphology: % normal | SNOMED | TRUE |  | 0.716 | 0 |
| 4197462 | Glucose load test | SNOMED | TRUE |  | 0.715 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.714 | 2,660 |
| 40765084 | Chromosome analysis copy number change panel by Microarray | LOINC | TRUE |  | 0.714 | 0 |
| 40766807 | Cells karyotyped.total [#] in Amniotic fluid | LOINC | TRUE | 1 | 0.713 | 0 |
| 37162931 | Morphologically abnormal sperm percent count in semen | SNOMED | TRUE |  | 0.713 | 0 |
| 3010322 | Cardiac catheterization study | LOINC | TRUE |  | 0.712 | 0 |
| 1469942 | Alveolar macrophages/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.712 | 0 |
| 40766218 | Epithelial cells.ciliated [Presence] in Bronchoalveolar lavage | LOINC | TRUE |  | 0.711 | 0 |
| 3034112 | Fetal cell screen [Interpretation] in Blood | LOINC | TRUE |  | 0.711 | 13,630 |
| 1091820 | Cells.CD3+HLA DR+/Lymphocytes in Bronchoalveolar lavage | LOINC | TRUE | % | 0.710 | 0 |
| 1617401 | Alzheimer's disease risk [Score] in Cerebral spinal fluid by calculation | LOINC | TRUE | 1 | 0.709 | 0 |
| 3053078 | Spermatozoa Amorphous Head [Presence] in Semen | LOINC | TRUE |  | 0.709 | 0 |
| 1988986 | Epithelial cells [Presence] in Bronchoalveolar lavage by Light microscopy | LOINC | TRUE |  | 0.709 | 0 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.709 | 280,910 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.708 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.707 | 0 |
| 46236280 | Toe brachial index - left | LOINC | TRUE |  | 0.707 | 0 |
| 1616445 | Thymic stromal lymphopoietin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.705 | 0 |
| 36660602 | Encephalopathy autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.704 | 0 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.704 | 0 |
| 3965684 | Tumor necrosis factor ligand superfamily member 10 [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ng/L | 0.704 | 0 |
| 3020174 | Platelet aggregation [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.702 | 15,580 |
| 3014424 | Cardiac echo study Procedure stress method | LOINC | TRUE |  | 0.702 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.701 | 4,080 |
| 648566 | Sodium/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.700 | 0 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.699 | 0 |
| 645498 | Muscle specific receptor tyrosine kinase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.698 | 0 |
| 45768715 | Toe brachial pressure index | SNOMED | TRUE |  | 0.698 | 0 |
| 3042392 | Prothrombin time (PT) PIVKA insensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.698 | 0 |
| 35609584 | Left posterior tibial ankle brachial pressure index | SNOMED | TRUE |  | 0.697 | 0 |
| 40768803 | Thyroid Pathology biopsy report | LOINC | TRUE |  | 0.697 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.697 | 3,700 |
| 4089620 | Nasal resistance | SNOMED | TRUE |  | 0.696 | 0 |
| 1259914 | Soluble triggering receptor expressed on myeloid cells-1 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.696 | 0 |
| 3041276 | Muscle specific receptor tyrosine kinase Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.695 | 3,130 |
| 36660133 | Platelet aggregation [Interpretation] in Platelet rich plasma | LOINC | TRUE |  | 0.695 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 1175360 | ST2.soluble [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.694 | 1,760 |
| 40766810 | Karyotype [Identifier] in Amniotic fluid Narrative | LOINC | TRUE |  | 0.693 | 0 |
| 3052985 | von Willebrand evaluation [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.693 | 2,920 |
| 3032411 | Platelet function (closure time) [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.693 | 6,980 |
| 40768790 | Lung Pathology biopsy report | LOINC | TRUE |  | 0.692 | 0 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.691 | 5,430 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.689 | 10,175,810 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.688 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.687 | 0 |
| 21492525 | Creatine, guanidinoacetate and creatinine panel - Urine | LOINC | TRUE |  | 0.685 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.683 | 0 |
| 44783612 | Glucose tolerance test, antenatal | SNOMED | TRUE |  | 0.682 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.678 | 1,280 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.678 | 0 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.677 | 0 |
| 4236565 | Transthoracic echocardiography test interpretation | SNOMED | TRUE |  | 0.677 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.676 | 0 |
| 3053274 | Subtelomere analysis [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.676 | 0 |
| 745556 | Obstetrics (preeclampsia), sflt-1/plgf ratio, immunoassay, utilizing serum or plasma, reported as a value (Deprecated) | CPT4 | TRUE |  | 0.676 | 0 |
| 745491 | -amyloid (Abeta42) and total tau (tTau), electrochemiluminescent immunoassay (ECLIA), cerebral spinal fluid, ratio reported as positive or negative for amyloid pathology | CPT4 | TRUE |  | 0.675 | 0 |
| 3047005 | Sodium/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.674 | 45,960 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.673 | 0 |
| 3031335 | Mixing studies [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.673 | 32,660 |
| 3003481 | Cardiac echo study Transducer site Narrative | LOINC | TRUE |  | 0.673 | 0 |
| 745535 | Neurology (Alzheimer disease), beta amyloid (A40, A42, A42/40 ratio) and tau-protein (ptau217, np-tau217, ptau217/np-tau217 ratio), blood, immunoprecipitation with quantitation by liquid chromatography with tandem mass spectrometry (LC-MS/MS), algor... | CPT4 | TRUE |  | 0.672 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.672 | 0 |
| 3008766 | Fibrinogen [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.671 | 0 |
| 3965876 | Thrombin generation test [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.671 | 0 |
| 710001 | Cytogenomic neoplasia (genome-wide) microarray analysis, interrogation of genomic regions for copy number and loss-of-heterozygosity variants for chromosomal abnormalities | CPT4 | TRUE |  | 0.671 | 4,530 |
| 3002200 | Cardiac echo study Transducer site | LOINC | TRUE |  | 0.668 | 0 |
| 745514 | Obstetrics (preeclampsia), biochemical assay of soluble fms-like tyrosine kinase 1 (sFlt-1) and placental growth factor (PlGF), serum, ratio reported for sFlt-1/PlGF, with risk of progression for preeclampsia with severe features within 2 weeks | CPT4 | TRUE |  | 0.668 | 0 |
| 40760099 | Sodium/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | mol/kg | 0.667 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.665 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.665 | 0 |
| 3027771 | Heart chambers Study observation by US | LOINC | TRUE |  | 0.664 | 0 |
| 4152369 | Hematology interpretation | SNOMED | TRUE |  | 0.663 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.663 | 34,900 |
| 21493439 | Airway resistance --post bronchodilation | LOINC | TRUE |  | 0.660 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.658 | 0 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.657 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.657 | 57,870 |
| 1617671 | Fibroblast growth factor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.657 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 35946692 | PGF (placental growth factor) gene variant measurement | OMOP Genomic | FALSE |  | 0.650 | 0 |
| 35961048 | FLT1 (fms related receptor tyrosine kinase 1) gene variant measurement | OMOP Genomic | FALSE |  | 0.647 | 0 |
| 4055678 | Glucose tolerance test within reference range | SNOMED | TRUE |  | 0.643 | 5,260 |
| 44813798 | International normalised ratio above target range | SNOMED | TRUE |  | 0.642 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 46285118 | Prothrombin time ratio | SNOMED | TRUE |  | 0.641 | 818,670 |
| 37168645 | Normal meal tolerance test | SNOMED | TRUE |  | 0.633 | 0 |
| 21493440 | Airway resistance --pre bronchodilation | LOINC | TRUE |  | 0.633 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 440216 | Glucose tolerance test outside reference range | SNOMED | TRUE |  | 0.626 | 29,250 |
| 4196718 | International normalized ratio above reference range | SNOMED | TRUE |  | 0.625 | 4,030 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 4306446 | Thrombin time within reference range | SNOMED | TRUE |  | 0.623 | 0 |
| 4307180 | Partial thromboplastin time ratio | SNOMED | TRUE |  | 0.622 | 155,810 |
| 37168644 | Mixed meal tolerance test | SNOMED | TRUE |  | 0.622 | 0 |
| 4091592 | Glucagon stimulation test | SNOMED | TRUE |  | 0.618 | 0 |
| 44793006 | International normalised ratio below target range | SNOMED | TRUE |  | 0.614 | 0 |
| 4306577 | International normalized ratio outside reference range | SNOMED | TRUE |  | 0.606 | 12,160 |
| 1617019 | Specific effective resistance.airway mean Calculated --post bronchodilation | LOINC | TRUE |  | 0.605 | 0 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.601 | 92,593,680 |
| 43533840 | Percent heparin inhibition [Ratio] in Serum | LOINC | TRUE | % | 0.598 | 2,760 |
| 4088664 | Nasal pressure | SNOMED | TRUE |  | 0.597 | 0 |
| 4307179 | Activated partial thromboplastin time ratio | SNOMED | TRUE |  | 0.596 | 6,090 |
| 4094367 | Evoked stimulus response testing | SNOMED | TRUE |  | 0.594 | 0 |
| 4089618 | Nasal peak flow | SNOMED | TRUE |  | 0.590 | 0 |
| 1617183 | Specific effective resistance.airway mean Calculated --pre bronchodilation | LOINC | TRUE |  | 0.587 | 0 |
| 1989394 | Sensory nerve action potential amplitude Left sural nerve | LOINC | TRUE |  | 0.583 | 0 |
| 4088663 | Nasal air flow | SNOMED | TRUE |  | 0.580 | 0 |
| 46270732 | Intraoperative brainstem auditory evoked potential test | SNOMED | TRUE |  | 0.575 | 0 |
| 37020970 | INR goal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.575 | 0 |
| 1989489 | Sensory nerve action potential amplitude Right sural nerve | LOINC | TRUE |  | 0.574 | 0 |
| 4142216 | Electrocorticogram with photic stimulation | SNOMED | TRUE |  | 0.571 | 0 |
| 4175460 | Evoked response audiometry with EEG | SNOMED | TRUE |  | 0.570 | 0 |
| 1988302 | Sensory nerve action potential area [Area under the curve] Left sural nerve | LOINC | TRUE |  | 0.560 | 0 |
| 4092175 | Transnasal pressure | SNOMED | TRUE |  | 0.557 | 0 |
| 3000295 | Airway resistance mean Calculated | LOINC | TRUE |  | 0.554 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10213 | -s.aureus-viljely,nenästä |  |  | 233 | 216 | 100% | name | 100 |  |  |  |  |  |  |  |  | Staphylococcus aureus [Presence] in Nose by Organism specific culture |
| 10214 | abiras |  |  | 102 | 95 | 100% | name | 100 |  |  |  |  | Alaraajavaltimoiden verenkierron mittaus rasituksen yhteydessä |  |  |  | Ankle-brachial blood pressure index --post exercise |
| 10215 | alzheimerintaudindiag.merkkiaineet |  |  | 121 | 120 | 100% | name | 100 |  |  | N[29] |  |  |  |  |  | Alzheimer disease biomarkers panel - Cerebral spinal fluid |
| 10216 | am-mksyn |  |  | 128 | 122 | 100% | name | 100 |  |  | N[78] |  |  | Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) | Amniotic fluid |  | Chromosomal microarray [Interpretation] in Amniotic fluid |
| 10217 | b-mksyn |  |  | 614 | 605 | 99% | name | 100 |  |  | N[92];A[9] |  | B -Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) |  | Blood |  | Chromosomal microarray [Interpretation] in Blood |
| 10218 | b-morfo | form | form | 144 | 130 | 3% | name+unit | 100 |  |  |  |  | B -Solujen morfologinen tarkastelu |  | Blood |  | Peripheral blood smear morphology [Interpretation] in Blood by Light microscopy |
| 10219 | b-morfo |  |  | 5181 | 4507 | 97% | name | 100 |  |  | N[677];A[30] |  | B -Solujen morfologinen tarkastelu |  | Blood |  | Peripheral blood smear morphology [Interpretation] in Blood by Light microscopy |
| 10220 | b-mycobacteriumtuberculosis-herkistyneetsolut,gammainterferoni,eritys,igra,b-mycobacteriumtuberculosis-herkistyneetsolutb-mykobacteriumtuberkulosis-herkistyneetsolut | iu/ml | iu/ml | 114 | 106 | 43% | name+unit+values | 0 | [0.01, 0.01, 0.01, 0.01, 0.02, 0.02, 0.04, 0.1, 0.35] |  | H[11] |  |  |  | Blood |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 10221 | b-mycobacteriumtuberculosis-herkistyneetsolut,gammainterferoni,eritys,igra,b-mycobacteriumtuberculosis-herkistyneetsolutb-mykobacteriumtuberkulosis-herkistyneetsolut |  |  | 150 | 127 | 57% | name+values | 23.33 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 10222 | b-nakkrea(na,k,krea),vieritesti(klooni) |  |  | 128 | 110 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Sodium and Potassium and Creatinine panel - Blood |
| 10223 | b-pvk+tmd | % | % | 108 | 33 | 0% | name+unit | 0 |  |  | L[8];H[12] |  | B -Perusverenkuva, minidiffi, trombosyytit (erytrosyytit, Hb, leukosyytit, 2-3 leukosyyttiryhmää) |  | Blood |  | Leukocyte differential [Volume Fraction] in Blood |
| 10224 | b-pvk+tmd |  |  | 32630 | 14922 | 100% | name | 100 |  |  | N[5011] |  | B -Perusverenkuva, minidiffi, trombosyytit (erytrosyytit, Hb, leukosyytit, 2-3 leukosyyttiryhmää) |  | Blood |  | CBC W Auto Differential panel - Blood |
| 10225 | b-solujenmorfologinentarkastelu |  |  | 101 | 81 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Peripheral blood smear morphology [Interpretation] in Blood by Light microscopy |
| 10226 | b-tcrg-d |  |  | 158 | 120 | 100% | name | 100 |  |  | N[66] |  | B -T-solureseptorin gammaketjun geenin uudelleenjärjestymä |  | Blood | DNA test | T-cell receptor gamma gene rearrangement [Presence] in Blood by Molecular genetics method |
| 10227 | bl-bal |  |  | 919 | 556 | 100% | name | 100 |  |  | N[17] |  | Bl-Bronkoalveolaarinen lavaationäyte sairaalakohtainen ryhmätutkimus, jonka sisältö vaihtelee |  | Bronchoalveolar lavage |  | Bronchoalveolar lavage panel - Bronchoalveolar lavage |
| 10228 | bm-tcrg-d |  |  | 289 | 274 | 100% | name | 100 |  |  | N[251] |  | Bm -T-solureseptorin gammaketjun geenin uudelleenjärjestymä |  | Bone marrow | DNA test | T-cell receptor gamma gene rearrangement [Presence] in Bone marrow by Molecular genetics method |
| 10229 | ennaltamääritellyngeenineksonienemäsmuutostenjapientenkopiolukumuutostentutkimusngs-menetelmällä |  |  | 271 | 270 | 100% | name | 100 |  |  | N[58] |  |  |  |  |  | Targeted gene variant analysis [Interpretation] in Blood or Tissue by Sequencing |
| 10230 | gluk-r,rasituksenvalmistelut |  |  | 450 | 406 | 100% | name | 100 |  |  |  |  |  |  |  |  | Glucose tolerance test preparation |
| 10231 | lausunto,hemostaasi-jatrombosyyttitutkimukset |  |  | 337 | 295 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  | Hemostasis and platelet studies [Interpretation] |
| 10232 | marevan-hoidonseur.tatesti,hoitoyksikkötekeesormenpäänäyte |  |  | 208 | 13 | 100% | name | 0 |  |  |  |  |  |  |  |  | INR in Capillary blood by Coagulation assay |
| 10233 | n-terminaalinenpro-bnp(nt-probnp) | ng/l | ng/l | 3619 | 2432 | 99% | name+unit+values | 0 | [68, 125, 212, 345, 634, 1133, 1858, 2879, 5490] | AF[0,1800] | N[2397] |  |  |  |  |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 10234 | normaaliekgrekisteröinti,osastollaotettava |  |  | 778 | 586 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 10235 | p-plasmanneurofilamentti,kevytketju |  |  | 150 | 146 | 86% | name+values | 6.67 | [4.99, 9.2, 12, 13.6, 15.7, 19.3, 23.4, 31.2, 41.1] |  |  |  |  |  | Plasma |  | Neurofilament light chain [Mass/volume] in Plasma |
| 10236 | perinnöllinenrinta-jaovariosyöpäalttius,perusgeenipaneelings-menetelmällä |  |  | 120 | 118 | 100% | name | 100 |  |  | N[22] |  |  |  |  |  | Hereditary breast and ovarian cancer gene panel by Sequencing |
| 10237 | pienikudoskoepala,enintään1-3samankokonaisuudennäytettä |  |  | 337 | 206 | 100% | name | 100 |  |  | A[22] |  |  |  |  |  | Surgical pathology biopsy [Interpretation] in Tissue |
| 10238 | pika:m10inabnhp,rsvnhp,cv19nhp,yhdistelmävierit. |  |  | 398 | 380 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus and SARS-CoV-2 RNA panel - Respiratory specimen by NAA with probe detection |
| 10239 | pt-abiras |  |  | 244 | 233 | 100% | name | 100 |  |  |  |  |  | Alaraajavaltimoiden verenkierron mittaus rasituksen yhteydessä | Patient |  | Ankle-brachial blood pressure index --post exercise |
| 10240 | pt-rinomanometria,supistavallalääkkeellä |  |  | 109 | 105 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Nasal airway resistance by Rhinomanometry --post decongestant |
| 10241 | pt-sep |  |  | 187 | 134 | 94% | name | 63.64 |  |  | H[32] | BELOW 39% | Pt-Somatosensorinen herätevastetutkimus (SEP), yksi hermo molemmin puolin |  | Patient |  | Somatosensory evoked potential study |
| 10242 | pt-sydämenkattavarakenteellinenjatoiminnallinenuä(fm1ee) |  |  | 306 | 250 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Echocardiography study |
| 10243 | s-cic | ugeq/ml | ugeq/ml | 764 | 678 | 96% | name+unit+values | 0 | [2, 2, 3, 4, 5, 7, 10, 13, 20] |  | N[172];A[36];H[10] |  | S -Immunokompleksit, kiertävät |  | Serum |  | Immune complexes [Mass/volume] in Serum |
| 10244 | s-fit/pgf |  |  | 164 | 123 | 100% | name+values | 0 | [6, 9, 18, 27, 38, 57, 69, 108, 138] |  | N[27] |  | S -Endoteelikasvutekijän liukoisen reseptorin (S -sFlt-1) ja plasentaalisen kasvutekijän (S -PlGF) suhde |  | Serum |  | FMS-like tyrosine kinase 1.soluble/Placental growth factor [Ratio] in Serum |
| 10245 | s-sfit1 | ng/l | ng/l | 164 | 123 | 100% | name+unit+values | 0 | [1847, 2430, 3047, 3717, 4194, 5110, 6310, 8838, 11190] |  | N[27] |  | S -Endoteelikasvutekijän liukoinen reseptori |  | Serum |  | FMS-like tyrosine kinase 1.soluble [Mass/volume] in Serum |
| 10246 | sp-morfo |  |  | 108 | 100 | 100% | name | 100 |  |  |  |  |  | Solujen morfologinen tarkastelu; -Solujen morfologinen tarkastelu | Sperm / semen |  | Spermatozoa morphology [Interpretation] in Semen |
| 10247 | suppealeikkausnäyte,kudosnos |  |  | 201 | 144 | 100% | name | 100 |  |  | A[38] |  |  |  |  |  | Surgical pathology study [Interpretation] in Tissue |
| 10248 | timeintherapeuticrange(sis.inr:n) | % | % | 1524 | 92 | 73% | name+unit+values | 0 | [47, 57, 65, 71, 76, 81, 85, 89, 95] |  | N[1032] |  |  |  |  |  | Time in therapeutic range INR [Ratio] |
| 10249 | timeintherapeuticrange(sis.inr:n) |  |  | 555 | 161 | 27% | name | 100 |  |  | N[371] |  |  |  |  |  | Time in therapeutic range INR |
| 10250 | ts-elektronimikrosk.tutk.edeltävämuovil.valomikrosk.tutkimus |  |  | 107 | 101 | 100% | name | 100 |  |  | N[15] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 10251 | ts-mksyn |  |  | 429 | 411 | 100% | name | 100 |  |  | N[58] |  | Ts-Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) |  | Tissue |  | Chromosomal microarray [Interpretation] in Tissue |
| 10252 | ts-tcrg-d |  |  | 175 | 144 | 100% | name | 100 |  |  | N[67] |  | T s -T-solureseptorin gammaketjun geenin uudelleenjärjestymä |  | Tissue | DNA test | T-cell receptor gamma gene rearrangement [Presence] in Tissue by Molecular genetics method |
| 10253 | täydellinennimi:pt-näytteenotto0maksu,kierronulkopuolisetnäytteet |  |  | 1688 | 890 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10254 | täydellinenverenkuva,sis.perusverenkuvanjaleukosyyttienerittelylaskennan |  |  | 13262 | 3064 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC W Differential panel - Blood |
| 10255 | verenvalkosolujenerittelylaskennanmikrosk.tarkistus |  |  | 4601 | 1496 | 100% | name | 100 |  |  | N[840] |  |  |  |  |  | Leukocyte differential panel - Blood by Manual count |

