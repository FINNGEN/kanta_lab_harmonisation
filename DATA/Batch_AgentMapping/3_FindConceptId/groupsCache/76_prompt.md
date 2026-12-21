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
Here is group 76.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 1.000 | 0 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 349,580 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 1.000 | 1,978,170 |
| 3000809 | Color of Pleural fluid | LOINC | TRUE |  | 1.000 | 120,830 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 1.000 | 149,080 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 162,900 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 740,310,710 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 118,510 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 500,840 |
| 44816672 | Glucose [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.962 | 8,397,100 |
| 3015137 | Wheat dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.958 | 0 |
| 3026097 | Wheat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 2,330 |
| 648440 | Wheat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 40762533 | Calcium.ionized [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.944 | 1,691,830 |
| 3002329 | Wheat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,060 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.937 | 0 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.937 | 14,810 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.936 | 0 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 0.935 | 0 |
| 1091356 | Transitional cells [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.935 | 0 |
| 1002230 | Glucose [Mass/volume] mean in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3016377 | Wheat Bran IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 6,220 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.932 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.932 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.929 | 0 |
| 3046246 | Microscopic observation [Identifier] in Tissue by Rapid stain | LOINC | TRUE |  | 0.929 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.929 | 0 |
| 3027827 | Cultivated Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 57,540 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.924 | 49,040 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.923 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.922 | 0 |
| 3032271 | Calcium.ionized [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.922 | 68,400 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.921 | 5,502,240 |
| 1989265 | Glucose [Mass/volume] in Interstitial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.918 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.915 | 0 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.915 | 544,330 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.914 | 229,070 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.911 | 15,852,820 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.910 | 5,546,280 |
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 2,055,570 |
| 647451 | Wheat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 3039291 | Wheat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 1,504,690 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3035851 | Transitional cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.904 | 2,001,330 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.903 | 772,800 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.902 | 4,910 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 2,453,870 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.902 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.902 | 613,875,770 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 3015440 | Wheat Stem Rust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3007101 | Color of Spun Cerebral spinal fluid | LOINC | TRUE |  | 0.897 | 71,770 |
| 3002666 | Glucose [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.895 | 29,890 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.894 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.894 | 5,911,060 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 3046266 | Transitional cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.893 | 20,680 |
| 647796 | Glucose [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 1260114 | Color of Spun Pleural fluid | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.886 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.885 | 161,860 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.882 | 544,340 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.881 | 1,440,160 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.881 | 0 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3048585 | Glucose [Mass/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mg/L | 0.881 | 0 |
| 3014053 | Glucose [Mass/volume] in Blood by Test strip manual | LOINC | TRUE | mg/L | 0.880 | 7,230,540 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.876 | 69,300 |
| 3032230 | Glucose [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.873 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.873 | 35,200 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.871 | 0 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 40762249 | Glucose [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.870 | 251,660 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3029431 | Calcium.ionized [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.867 | 0 |
| 1988285 | Superficial transitional cells [#/area] in Urine sediment by Computer assisted method | LOINC | TRUE | /[HPF] | 0.866 | 0 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 3011424 | Glucose [Mass/volume] in Blood by Automated test strip | LOINC | TRUE | mg/L | 0.863 | 51,329,370 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 4094913 | Color of fluid | SNOMED | TRUE |  | 0.860 | 0 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.860 | 237,200 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.859 | 12,736,890 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.858 | 3,340 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 410,617,930 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 648169 | Glucose [Measurement] in Interstitial fluid | LOINC | FALSE |  | 0.857 | 0 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.856 | 15,180,960 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 37173165 | 6-Thioguanine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.851 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.851 | 598,290 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.850 | 1,226,520 |
| 46235209 | Color of Cerebral spinal fluid--3rd tube | LOINC | TRUE |  | 0.848 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3021660 | Color of Peritoneal fluid | LOINC | TRUE |  | 0.843 | 170,480 |
| 3043681 | Transitional cells [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.843 | 880,120 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.842 | 1,890 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.842 | 8,950 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.842 | 15,729,290 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.840 | 130,388,900 |
| 3005332 | Color of Pericardial fluid | LOINC | TRUE |  | 0.840 | 3,100 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.840 | 55,840 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.838 | 162,840 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.838 | 0 |
| 46235208 | Color of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.837 | 0 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 3010739 | Spermatozoa Viable/Spermatozoa in Semen | LOINC | TRUE | % | 0.837 | 3,890 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.834 | 0 |
| 46235207 | Color of Cerebral spinal fluid--1st tube | LOINC | TRUE |  | 0.833 | 0 |
| 1091681 | Glucose [Moles/volume] in Reporting Period mean Interstitial fluid by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.832 | 0 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 0.831 | 114,780 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.830 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.829 | 463,900 |
| 37172964 | 6-TGN (thioguanine nucleotide) molar concentration in red blood cells | SNOMED | TRUE |  | 0.829 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.828 | 0 |
| 46235210 | Color of Cerebral spinal fluid--4th tube | LOINC | TRUE |  | 0.828 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3039501 | Color of Spun Body fluid | LOINC | TRUE |  | 0.827 | 26,470 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.826 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.826 | 2,430 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.825 | 0 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.825 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.824 | 58,060 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.822 | 34,440 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.822 | 2,670 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 0.821 | 117,320 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.816 | 4,832,210 |
| 3020044 | Glucose [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.815 | 7,120 |
| 3040806 | Glucose [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.815 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.811 | 10,082,680 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 36031945 | La Crosse virus Ab.IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |
| 3031850 | Echovirus Ab panel - Serum | LOINC | TRUE |  | 0.808 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 44809312 | 6-thioguanine nucleotide level | SNOMED | TRUE |  | 0.807 | 0 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.806 | 6,280 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.802 | 0 |
| 3023044 | Glucose [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 3037942 | Herpes simplex virus Ab panel - Serum | LOINC | TRUE |  | 0.801 | 0 |
| 42596485 | Discoloration of cerebrospinal fluid | SNOMED Veterinary | FALSE |  | 0.800 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.799 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.797 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 3050159 | Arbovirus IgG and IgM panel - Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.797 | 0 |
| 40763953 | Color of Pleural fluid from Fetus | LOINC | TRUE |  | 0.796 | 0 |
| 1259679 | Color of Spun Pericardial fluid | LOINC | TRUE |  | 0.795 | 0 |
| 3043838 | 6-Thioguanine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.795 | 1,970 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.795 | 11,072,790 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 3041891 | Gross blood [Presence] of Body fluid Qualitative | LOINC | TRUE |  | 0.792 | 0 |
| 36660602 | Encephalopathy autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.790 | 0 |
| 36203185 | Blood pressure panel with all children optional | LOINC | TRUE |  | 0.787 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 36304490 | Epstein Barr virus Ab panel - Serum | LOINC | TRUE |  | 0.787 | 0 |
| 36303541 | Mumps virus Ab.IgG and IgM panel - Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.786 | 0 |
| 36660231 | Paraneoplastic Ab panel - Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.786 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.785 | 0 |
| 3031482 | Herpes virus 6 IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.785 | 0 |
| 36031335 | HIV 1 and 2 Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.784 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.784 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 0.782 | 117,490 |
| 706179 | SARS-CoV-2 (COVID-19) Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.780 | 0 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.779 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3034856 | Hepatitis E virus Ab panel - Serum | LOINC | TRUE |  | 0.778 | 0 |
| 1259551 | Color of Spun Peritoneal fluid | LOINC | TRUE |  | 0.776 | 0 |
| 42868499 | Enterovirus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.775 | 0 |
| 42868412 | Herpes simplex virus 1 IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.775 | 0 |
| 36031928 | Blood pressure panel mean systolic and mean diastolic | LOINC | TRUE |  | 0.775 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.774 | 45,060 |
| 40760563 | CV2 Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.774 | 0 |
| 3032093 | Cytomegalovirus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.774 | 0 |
| 3023464 | Influenza virus A Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.773 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.773 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.773 | 7,160 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.771 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 4319466 | Complete blood count with white cell differential, automated | SNOMED | TRUE |  | 0.769 | 241,509,740 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.768 | 0 |
| 1175765 | Influenza virus A Ab/Positive control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.767 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.766 | 1,250 |
| 44812020 | Red blood cell 6-thioguanine nucleotides measurement | SNOMED | TRUE |  | 0.764 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 3014429 | Appearance of Body fluid | LOINC | TRUE |  | 0.762 | 2,701,720 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.762 | 0 |
| 3030951 | 6-Thioguanine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.760 | 39,640 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.759 | 0 |
| 3045483 | Thioguanine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3046990 | Bile [Presence] in Body fluid | LOINC | TRUE |  | 0.757 | 0 |
| 36032301 | SARS-CoV-2 (COVID-19) Ab panel - DBS by Immunoassay | LOINC | TRUE |  | 0.755 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 37170240 | Thioguanine mass concentration in plasma | SNOMED | TRUE |  | 0.752 | 0 |
| 44804921 | Thioguanine measurement | SNOMED | TRUE |  | 0.749 | 0 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.749 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.747 | 1,655,540 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.747 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.745 | 554,540 |
| 4092643 | Urinary flow rate | SNOMED | TRUE |  | 0.744 | 0 |
| 4065661 | Cerebrospinal fluid appearance | SNOMED | TRUE |  | 0.743 | 0 |
| 4328657 | Color of urine | SNOMED | TRUE |  | 0.743 | 89,200 |
| 1988822 | Erythrocytes [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.742 | 0 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.741 | 1,355,120 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.740 | 38,093,470 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.738 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.735 | 207,270 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.734 | 0 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.733 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.733 | 2,080,280 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.731 | 5,934,010 |
| 3049954 | Spermatozoa Nonviable/Spermatozoa in Semen | LOINC | TRUE | % | 0.730 | 0 |
| 37174416 | Differential count of white blood cells by automated method | SNOMED | TRUE |  | 0.730 | 0 |
| 4090666 | Flow volume loop flow rate | SNOMED | TRUE |  | 0.723 | 157,940 |
| 36031673 | Clot [Presence] of Body fluid Qualitative | LOINC | TRUE |  | 0.723 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.716 | 52,490 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.714 | 34,470 |
| 4193645 | Gas flow rate (v) | SNOMED | TRUE |  | 0.713 | 0 |
| 3023258 | Spermatozoa Normal/Spermatozoa in Semen | LOINC | TRUE | % | 0.712 | 13,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.707 | 37,530 |
| 4326744 | Blood pressure | SNOMED | TRUE |  | 0.705 | 108,936,140 |
| 3029083 | Spermatozoa Motile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.704 | 44,440 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.703 | 8,430 |
| 1259891 | Spermatozoa Viable/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.699 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.694 | 0 |
| 4064992 | Respiratory flow rate | SNOMED | TRUE |  | 0.693 | 0 |
| 44809215 | Maximum peak flow rate | SNOMED | TRUE |  | 0.644 | 0 |
| 4090801 | Average urinary flow rate | SNOMED | TRUE |  | 0.644 | 0 |
| 4141684 | Delivered oxygen flow rate | SNOMED | TRUE |  | 0.636 | 20,019,860 |
| 40488828 | Average peak flow rate | SNOMED | TRUE |  | 0.625 | 0 |
| 4197461 | Peak flow rate (respiratory) | SNOMED | TRUE |  | 0.622 | 214,050 |
| 45769787 | Substitution flow rate | SNOMED | TRUE |  | 0.621 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3336 | -vainajansäilytys |  |  | 329 | 329 | 100% | name | 100 |  |  | N[66] |  |  |  |  |  |  |
| 3337 | -väri |  |  | 1757 | 1266 | 100% | name | 100 |  |  | N[801] |  |  |  |  |  | Color of Body fluid |
| 3338 | ab-vklaaja |  |  | 4877 | 2373 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolytes panel - Arterial blood |
| 3339 | b-6-tgn | pmol/02ml | pmol/02ml | 369 | 251 | 25% | name+unit+values | 0 | [77, 102, 129, 148, 176, 201, 226, 271, 363] |  |  |  |  |  | Blood |  | 6-Thioguanine nucleotide [Moles/volume] in Blood |
| 3340 | b-6-tgn | umol/l | umol/l | 116 | 83 | 8% | name+unit+values | 0 | [1.5, 2, 2.5, 2.7, 3, 3.2, 3.8, 4.4, 6.1] |  | A[9] |  |  |  | Blood |  | 6-Thioguanine nucleotide [Moles/volume] in Blood |
| 3341 | b-6-tgn |  |  | 967 | 554 | 67% | name+values | 23.68 | [79, 110, 130, 157, 182, 211, 242, 289, 386] |  | N[317] | BELOW 6% |  |  | Blood |  | 6-Thioguanine nucleotide [Moles/volume] in Blood |
| 3342 | b-verensokeripikatesti |  |  | 146 | 118 | 100% | name+values | 0.68 | [5.9, 6.3, 6.7, 7.6, 8.1, 9.2, 10.3, 12.7, 17.3] |  | N[94] |  |  |  | Blood |  | Glucose [Moles/volume] in Blood by Test strip |
| 3343 | b-vervi1 |  |  | 514 | 328 | 100% | name | 100 |  |  | A[14] | NEG 93% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3344 | b-vervi2 |  |  | 575 | 363 | 100% | name | 100 |  |  | A[9] | NEG 95% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3345 | b-xveri |  |  | 896 | 442 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 3346 | cb-vklaaja |  |  | 1672 | 576 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas and electrolytes panel - Capillary blood |
| 3347 | e-vr-ty2 |  |  | 113 | 111 | 100% | name | 100 |  |  | N[36] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 3348 | e-vrtark |  |  | 285513 | 116230 | 100% | name | 100 |  |  | N[75863] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 3349 | hb-vieri |  |  | 396 | 229 | 100% | name+values | 0 | [97, 109, 118, 126, 131, 135, 140, 145, 152] | AF[117,168] | N[280];L[108];H[8] |  |  |  | Hemoglobin |  | Hemoglobin [Mass/volume] in Blood |
| 3350 | li-vireia |  |  | 173 | 164 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Virus Ab panel - Cerebral spinal fluid by Immunoassay |
| 3351 | li-väri |  |  | 162 | 135 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Color of Cerebral spinal fluid |
| 3352 | li-värinat |  |  | 393 | 254 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Color of Cerebral spinal fluid |
| 3353 | li-värisup |  |  | 139 | 113 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Color of Cerebral spinal fluid |
| 3354 | pf-väri |  |  | 163 | 119 | 100% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Color of Pleural fluid |
| 3355 | pt-vainaja |  |  | 1763 | 1750 | 100% | name | 100 |  |  | N[612] |  |  |  | Patient |  |  |
| 3356 | pt-vitrif |  |  | 276 | 147 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 3357 | rr |  |  | 7446 | 4591 | 100% | name | 100 |  |  | N[8] |  | Verenpaine |  |  |  | Blood pressure panel |
| 3358 | s-vehnjae | u/ml | u/ml | 480 | 439 | 56% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.09, 0.14, 0.28, 0.61, 1.2, 3.13] | AF[0,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[28];A[133];H[43] |  |  |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 3359 | s-vehnjae |  |  | 372 | 366 | 44% | name | 84.95 |  | AF[0,0.35] AM[,0.35] | N[51];H[17] | BELOW 38% |  |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 3360 | s-verensokeri |  |  | 267 | 245 | 100% | name+values | 0 | [74, 80, 84, 86, 90, 91, 92, 93, 95] |  |  |  |  |  | Serum |  | Glucose [Mass/volume] in Serum or Plasma |
| 3361 | s-verialt |  |  | 169 | 137 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis B and C and HIV panel - Serum |
| 3362 | s-verikoh |  |  | 793 | 452 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis B and C and HIV panel - Serum |
| 3363 | s-veriläh |  |  | 936 | 824 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis B and C and HIV panel - Serum |
| 3364 | s-vet-koh |  |  | 875 | 475 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis B and C and HIV panel - Serum |
| 3365 | s-vireia |  |  | 224 | 207 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Virus Ab panel - Serum by Immunoassay |
| 3366 | sensori | mmol/l | mmol/l | 1257 | 501 | 28% | name+unit+values | 0.08 | [5.6, 6.7, 7.4, 8.3, 8.9, 9.8, 10.7, 11.9, 13.9] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 3367 | sensori |  |  | 3215 | 2140 | 72% | name | 99.07 |  |  |  |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 3368 | sp-vital |  |  | 115 | 102 | 86% | name | 100 |  |  |  |  |  |  | Sperm / semen |  | Spermatozoa.viable/Spermatozoa.total in Semen |
| 3369 | sy-väri |  |  | 507 | 309 | 100% | name | 100 |  |  | N[9] |  |  |  | Synovial fluid |  | Color of Synovial fluid |
| 3370 | ts-värj |  |  | 4902 | 3986 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Stain |
| 3371 | u-veri-0 |  |  | 129 | 83 | 100% | name | 100 |  |  | A[24] | POS 19%, NEG 81% |  |  | Urine |  | Blood [Presence] in Urine |
| 3372 | u-veri-ou |  |  | 1081 | 562 | 100% | name | 100 |  |  | A[295] | NEG 72% |  |  | Urine |  | Blood [Presence] in Urine |
| 3373 | u-väliepi | u/field | u/field | 194 | 155 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Transitional epithelial cells [#/area] in Urine sediment by Microscopy |
| 3374 | u-välimep | u/field | u/field | 200 | 179 | 71% | name+unit+values | 4.5 | [1, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Transitional epithelial cells [#/area] in Urine sediment by Microscopy |
| 3375 | v-ica |  |  | 294 | 171 | 100% | name+values | 0.68 | [1.08, 1.12, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.27] |  | N[294] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Venous blood |
| 3376 | v-na |  |  | 265 | 149 | 100% | name+values | 0.75 | [130, 134, 136, 138, 138, 139, 140, 141, 142] |  | N[265] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous blood |
| 3377 | vainaja |  |  | 148 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3378 | varanäytepyyntö,likvori |  |  | 301 | 155 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3379 | varanäytepyyntö,seerumi |  |  | 354 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3380 | vb-vklaaja |  |  | 1213 | 527 | 100% | name | 100 |  |  | A[494] |  |  |  | Venous blood |  | Blood gas and electrolytes panel - Venous blood |
| 3381 | vehnä,ruok |  |  | 144 | 143 | 77% | name | 90.28 |  |  | A[14] | BELOW 90% |  |  |  |  | Wheat IgE Ab [Units/volume] in Serum |
| 3382 | verenkuva+konediffi |  |  | 262 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC with differential panel - Blood by Automated count |
| 3383 | verensokeri,tk:ntekemä |  |  | 300 | 255 | 100% | name+values | 0 | [5.1, 5.5, 5.9, 6.2, 6.5, 7, 7.6, 8.7, 10.8] |  | N[52] |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 3384 | verenvalkosolut | e9/l | e9/l | 3682 | 868 | 100% | name+unit+values | 0 | [4.7, 5.5, 6.2, 6.7, 7.3, 7.9, 8.6, 9.7, 11.2] | AF[3.4,8.2] AM[3.4,8.2] | N[2321];L[53];H[1308] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 3385 | veri |  |  | 140 | 113 | 100% | name | 86.43 |  |  | N[57] | POS 6%, NEG 77% |  |  |  |  | Blood [Presence] in Body fluid |
| 3386 | veri-toim |  |  | 198 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3387 | veritapaturma,kohde |  |  | 137 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B and C and HIV panel - Serum |
| 3388 | veritapaturma,lähde |  |  | 127 | 120 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B and C and HIV panel - Serum |
| 3389 | veritapaturmatutk,kohde |  |  | 264 | 150 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B and C and HIV panel - Serum |
| 3390 | veritartunnankohde |  |  | 347 | 190 | 100% | name | 100 |  |  | N[31] |  |  |  |  |  | Hepatitis B and C and HIV panel - Serum |
| 3391 | vieri-crp |  |  | 624 | 228 | 100% | name+values | 11.86 | [2, 3.1, 5.2, 7.8, 11, 16, 27, 45, 77] |  |  | BELOW 11% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 3392 | vieri-inr | inr | inr | 564 | 534 | 93% | name+unit+values | 1.6 | [0.9, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.4] |  | A[65] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 3393 | virtaus |  |  | 157 | 75 | 96% | name | 100 |  |  |  |  |  |  |  |  | Flow rate |
| 3394 | virtsam. | ml | ml | 1044 | 503 | 75% | name+unit+values | 0.48 | [460, 650, 900, 1100, 1500, 1700, 2000, 2400, 2900] |  | N[11] |  |  |  |  |  | Volume of 24 hour Urine |
| 3395 | virtsam. |  |  | 348 | 209 | 25% | name+values | 12.07 | [300, 440, 510, 600, 700, 850, 1100, 1700, 2400] |  | N[312] |  |  |  |  |  | Volume of 24 hour Urine |
| 3396 | virtsamärä? | ml | ml | 710 | 375 | 100% | name+unit+values | 0 | [1050, 1400, 1600, 1800, 2000, 2200, 2450, 2660, 3000] |  |  |  |  |  |  |  | Volume of 24 hour Urine |
| 3397 | virtsamäärä | ml | ml | 5138 | 3021 | 100% | name+unit+values | 0 | [1100, 1400, 1600, 1800, 2000, 2200, 2410, 2700, 3160] |  |  |  |  |  |  |  | Volume of 24 hour Urine |
| 3398 | zb-vklaaja |  |  | 1833 | 586 | 100% | name | 100 |  |  |  |  |  |  | Central blood |  | Blood gas and electrolytes panel - Central venous blood |

