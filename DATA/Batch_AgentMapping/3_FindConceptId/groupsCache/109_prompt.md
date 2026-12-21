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
Here is group 109.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,740,340 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,887,370 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,887,060 |
| 42870370 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 1.000 | 412,320 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 1.000 | 43,000 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 1.000 | 12,620 |
| 3028432 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 1,870,090 |
| 3051245 | Myoglobin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 9,000 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,417,220 |
| 42528835 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.971 | 49,900 |
| 1091437 | Human papilloma virus 35+39+51+56+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 46236080 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 48,200 |
| 36306016 | Hyaline casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.958 | 78,630 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.955 | 235,110 |
| 40759656 | Thyroglobulin Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 85,080 |
| 37020529 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36204253 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 332,100 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 331,840 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40759754 | Thyroglobulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 7,580 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.945 | 12,600 |
| 42529565 | Thyroglobulin IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 2,700 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3039869 | Mycoplasma pneumoniae Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 0 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 36031556 | Human papilloma virus 35+39+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 36031448 | Human papilloma virus 33+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 42528601 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.932 | 131,370 |
| 46235748 | Erythrocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.932 | 114,510 |
| 40762355 | Human papilloma virus 18 DNA [Presence] in Cervix by Probe with signal amplification | LOINC | TRUE |  | 0.927 | 48,200 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 5,960 |
| 3021200 | Thyroglobulin Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 234,560 |
| 3043722 | Hyaline casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.920 | 6,848,910 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.918 | 0 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.917 | 0 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3006219 | Thyroglobulin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.914 | 0 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 46236096 | Human papilloma virus 18 DNA [Presence] in Anorectal by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3031677 | Microscopic observation [Identifier] in Bronchial specimen by Cyto stain | LOINC | TRUE |  | 0.913 | 0 |
| 44787068 | Myelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.910 | 0 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.909 | 2,192,280 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.909 | 0 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 888,630 |
| 3046561 | Hyaline casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.907 | 1,335,990 |
| 3010986 | Microscopic observation [Identifier] in Sputum by Silver stain | LOINC | TRUE |  | 0.907 | 0 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 18,210 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.906 | 0 |
| 3022509 | Hyaline casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.905 | 15,340,670 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.905 | 0 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.905 | 813,770 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 0.904 | 3,097,840 |
| 3009486 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.904 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.903 | 0 |
| 3020175 | Myelocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.903 | 0 |
| 3036480 | Mycoplasma pneumoniae Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.902 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.902 | 0 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 17,990 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.900 | 2,530 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.900 | 0 |
| 3005895 | Myoglobin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.898 | 972,310 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.898 | 0 |
| 3005730 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.897 | 0 |
| 3011066 | Myoglobin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.895 | 42,840 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.893 | 0 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.893 | 417,360 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.892 | 8,706,620 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.892 | 0 |
| 3046246 | Microscopic observation [Identifier] in Tissue by Rapid stain | LOINC | TRUE |  | 0.891 | 0 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.891 | 66,940 |
| 1091227 | Hyaline casts [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.889 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 1988906 | Fluoroquinolone [Susceptibility] | LOINC | TRUE |  | 0.886 | 0 |
| 648243 | Thyroglobulin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3027379 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.882 | 0 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.882 | 7,261,480 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 2,990 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.881 | 2,280,550 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.880 | 0 |
| 3018042 | Microscopic observation [Identifier] in Specimen by Wright Giemsa stain | LOINC | TRUE |  | 0.879 | 0 |
| 40766091 | Thyroglobulin Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.879 | 0 |
| 40763587 | Mycoplasma pneumoniae Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.878 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.878 | 2,881,070 |
| 3021778 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.876 | 1,950 |
| 3033308 | Hyaline casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.875 | 710,990 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 3038328 | Microscopic observation [Identifier] in Sputum by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.871 | 0 |
| 3033320 | Enrofloxacin [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.870 | 520,380 |
| 3000600 | Renal tubular casts [#/area] in Urine by Light microscopy | LOINC | TRUE | /[LPF] | 0.864 | 24,490 |
| 3006899 | Norfloxacin [Susceptibility] | LOINC | TRUE |  | 0.863 | 76,070 |
| 1988325 | Hyaline-granular casts [#/area] in Urine sediment by Computer assisted method | LOINC | TRUE | /[HPF] | 0.862 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.860 | 0 |
| 46235795 | Erythrocytes.hyperchromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.860 | 0 |
| 3040034 | Microscopic observation [Identifier] in Urine by Wright stain | LOINC | TRUE |  | 0.860 | 0 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.860 | 1,470 |
| 3036628 | Sparfloxacin [Susceptibility] | LOINC | TRUE |  | 0.858 | 0 |
| 3009401 | levoFLOXacin [Susceptibility] | LOINC | TRUE |  | 0.857 | 1,671,670 |
| 3037474 | Gatifloxacin [Susceptibility] | LOINC | TRUE |  | 0.855 | 5,200 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.854 | 15,257,480 |
| 1988296 | Hyaline-granular casts [#/volume] in Urine sediment by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 0 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.854 | 0 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.847 | 545,280 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.846 | 0 |
| 3020837 | Myoglobin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.838 | 0 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 0.835 | 0 |
| 1091481 | Hyaline casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.834 | 0 |
| 40758731 | Microscopic observation [Identifier] in Pleural fluid by Cyto stain | LOINC | TRUE |  | 0.832 | 0 |
| 3039152 | Microscopic observation [Identifier] in Blood by Giemsa stain | LOINC | TRUE |  | 0.832 | 0 |
| 36305564 | Microscopic observation [Identifier] in Body fluid by Giemsa stain | LOINC | TRUE |  | 0.829 | 0 |
| 37171080 | Myoglobin mass concentration in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 647683 | Hyaline casts [Measurement] in Urine sediment | LOINC | FALSE |  | 0.822 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.820 | 71,900 |
| 40760006 | Myoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.817 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.815 | 0 |
| 4014032 | Coagulation factor assay | SNOMED | TRUE |  | 0.807 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.801 | 13,290 |
| 42529223 | Myoglobin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.800 | 0 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.800 | 83,690 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.798 | 404,041,080 |
| 43055496 | Extrinsic coagulation factor activity 4 panel - Platelet poor plasma | LOINC | TRUE |  | 0.791 | 0 |
| 43055495 | Intrinsic coagulation factor activity 4 panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.790 | 0 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.789 | 0 |
| 37171097 | Myoglobin mass concentration in urine | SNOMED | TRUE |  | 0.789 | 0 |
| 46235810 | Reticulocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.784 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.782 | 4,180 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.781 | 48,240 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.781 | 100,680 |
| 1176129 | Coagulation factor VII activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.779 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.776 | 0 |
| 36032236 | Coagulation factor II activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.776 | 0 |
| 44816659 | Microcytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.775 | 0 |
| 36032232 | Coagulation factor X activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.773 | 0 |
| 40761809 | Adulterants panel - Urine | LOINC | TRUE |  | 0.773 | 0 |
| 36031832 | Coagulation factor V activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.772 | 0 |
| 3038341 | Cocaine panel - Urine | LOINC | TRUE |  | 0.771 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.770 | 1,655,540 |
| 36032057 | Opioids panel - Urine by Screen method | LOINC | TRUE |  | 0.769 | 0 |
| 37393256 | Drug screening test | SNOMED | TRUE |  | 0.767 | 0 |
| 1988185 | Stimulants drug panel - Urine by Screen method | LOINC | TRUE |  | 0.766 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.763 | 207,270 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.762 | 0 |
| 1469848 | Drugs tested for in Blood by Screen method | LOINC | TRUE |  | 0.761 | 0 |
| 44802392 | Work ability index | SNOMED | TRUE |  | 0.761 | 0 |
| 40757556 | Weak D Ag [Presence] on Red Blood Cells from Fetus | LOINC | TRUE |  | 0.755 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 46235198 | Antipsychotics drug panel - Urine by Screen method | LOINC | TRUE |  | 0.752 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 4103460 | Oxygen measurement, partial pressure, arterial | SNOMED | TRUE |  | 0.748 | 0 |
| 1617361 | Intravascular coagulation and fibrinolysis panel | LOINC | TRUE |  | 0.748 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.745 | 1,136,100 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.745 | 0 |
| 4013965 | Oxygen saturation measurement, arterial | SNOMED | TRUE |  | 0.744 | 1,221,960 |
| 21494674 | Spasm stress test panel | LOINC | TRUE |  | 0.743 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.741 | 0 |
| 40758544 | Oxygen saturation and therapy panel | LOINC | TRUE |  | 0.739 | 0 |
| 37477253 | Work and Social Adjustment Scale ability to work score | SNOMED | FALSE |  | 0.738 | 0 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.736 | 220,900 |
| 4215550 | Percentage hypochromic cells | SNOMED | TRUE |  | 0.733 | 0 |
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 0.732 | 349,550 |
| 46235612 | Antipsychotics drug panel - Blood or Urine by Screen method | LOINC | TRUE |  | 0.731 | 0 |
| 4101774 | Coagulation pathway screening | SNOMED | TRUE |  | 0.728 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.726 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.726 | 0 |
| 3034157 | Drugs identified in Blood by Screen method Nominal | LOINC | TRUE |  | 0.726 | 306,530 |
| 37209031 | Hypochromic red blood cells percent count in blood | SNOMED | TRUE |  | 0.725 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.725 | 0 |
| 45890195 | Drug screen, qualitative | CPT4 | FALSE |  | 0.725 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.725 | 0 |
| 3040146 | Normoblasts Orthochromic/cells in Blood by Microscopy | LOINC | TRUE | % | 0.723 | 0 |
| 40757547 | Rh [Type] in Blood from Fetus | LOINC | TRUE |  | 0.723 | 0 |
| 44816588 | Weak D Ag [Presence] in Cord red blood cells | LOINC | TRUE |  | 0.719 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.718 | 0 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.717 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.715 | 2,080,280 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.713 | 0 |
| 4095047 | Measurement of oxygen dissolved in venous blood | SNOMED | TRUE |  | 0.713 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.710 | 17,430 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.707 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.706 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.705 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 4053165 | Electrocardiogram with maximal exercise test | SNOMED | TRUE |  | 0.703 | 0 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.703 | 0 |
| 3046305 | Fetal cell screen [Presence] in Blood by Rosette test | LOINC | TRUE |  | 0.702 | 6,300 |
| 600692 | Electrocardiogram with exercise test using Bruce protocol | SNOMED | TRUE |  | 0.700 | 0 |
| 4150682 | Electrocardiogram with sub-maximal exercise test | SNOMED | TRUE |  | 0.699 | 0 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.697 | 1,410 |
| 1002068 | D Ag [Presence] in Cord red blood cells | LOINC | TRUE |  | 0.697 | 0 |
| 40762372 | US Heart Transthoracic | LOINC | TRUE |  | 0.697 | 11,020 |
| 36203319 | US Heart Transesophageal | LOINC | TRUE |  | 0.694 | 0 |
| 3015745 | Hemoglobin F [Presence] in Blood | LOINC | TRUE |  | 0.694 | 8,370 |
| 3009481 | CD55 RBC [Presence] in Blood | LOINC | TRUE |  | 0.693 | 0 |
| 36769336 | Heart | Cancer Modifier | TRUE |  | 0.689 | 0 |
| 3034841 | Rh [Type] in Amniotic fluid | LOINC | TRUE |  | 0.684 | 0 |
| 3033840 | Weak D Ag [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.681 | 5,830 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.677 | 0 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.672 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 45772884 | Disabilities of the arm shoulder and hand outcome measure work module score | SNOMED | TRUE |  | 0.650 | 0 |
| 4012649 | Physical disability assessment score | SNOMED | TRUE |  | 0.638 | 0 |
| 37477252 | Work and Social Adjustment Scale total score | SNOMED | FALSE |  | 0.632 | 0 |
| 21491085 | Basic mobility score [AM-PAC] | LOINC | TRUE |  | 0.631 | 0 |
| 3019657 | Heart rate 12 hour | LOINC | TRUE |  | 0.629 | 0 |
| 1246932 | Mayo-Portland Adaptability Inventory version 4 Abilities subscale score | SNOMED | TRUE |  | 0.626 | 0 |
| 45771346 | Improving Access to Psychological Therapies programme Work and Social Adjustment Scale - work | SNOMED | TRUE |  | 0.623 | 0 |
| 21491091 | Applied cognitive score [AM-PAC] | LOINC | TRUE |  | 0.619 | 0 |
| 21493652 | Rating of perceived exertion [Score] | LOINC | TRUE |  | 0.617 | 0 |
| 3015006 | Heart rate 10 hour | LOINC | TRUE |  | 0.602 | 0 |
| 36768345 | Heart / mediastinum | Cancer Modifier | TRUE |  | 0.602 | 0 |
| 3011020 | Heart rate 8 hour | LOINC | TRUE |  | 0.601 | 0 |
| 3002473 | Heart rate measure duration | LOINC | TRUE |  | 0.599 | 0 |
| 4051958 | Heart sound | SNOMED | TRUE |  | 0.597 | 0 |
| 3013901 | Heart rate 1 hour | LOINC | TRUE |  | 0.595 | 0 |
| 3027018 | Heart rate | LOINC | TRUE |  | 0.589 | 821,913,490 |
| 40769110 | Heart rate 10 minutes mean [palpation] | LOINC | TRUE |  | 0.589 | 0 |
| 40762190 | Left ventricular Meridional wall stress [Pressure] by US | LOINC | TRUE |  | 0.587 | 0 |
| 42528484 | 2-minute Walk Endurance Test - scale score fully adjusted [NIH Toolbox] | LOINC | TRUE |  | 0.587 | 0 |
| 1988187 | Weight of Heart | LOINC | TRUE | g | 0.583 | 0 |
| 4108719 | Cardiovascular pressure | SNOMED | TRUE |  | 0.582 | 0 |
| 3021659 | Heart rate 24 hour | LOINC | TRUE |  | 0.580 | 0 |
| 3013905 | Stress study Stage by US | LOINC | TRUE |  | 0.575 | 0 |
| 42529361 | Walk distance score 2 minutes [NIH Toolbox] | LOINC | TRUE |  | 0.570 | 0 |
| 42529362 | 2-minute Walk Endurance Test - unadjusted scale score [NIH Toolbox] | LOINC | TRUE |  | 0.569 | 0 |
| 37208361 | WHODAS (World Health Organization Disability Assessment Schedule) 2.0 full version participation domain score | SNOMED | TRUE |  | 0.567 | 0 |
| 42529365 | 2-minute Walk Endurance Test - scale score age adjusted [NIH Toolbox] | LOINC | TRUE |  | 0.564 | 0 |
| 42528675 | Summed stress score Myocardium SPECT | LOINC | TRUE |  | 0.563 | 0 |
| 37477175 | King's Health Questionnaire Part 2 score | SNOMED | FALSE |  | 0.560 | 0 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.560 | 0 |
| 40762168 | Heart Cross-sectional, transverse [Area] by US | LOINC | TRUE |  | 0.556 | 0 |
| 40762216 | Heart valve Jet cross-section [Area] by US | LOINC | TRUE |  | 0.549 | 0 |
| 3006978 | Fetal Heart Activity US | LOINC | TRUE |  | 0.539 | 0 |
| 40762169 | Heart cross-sectional, transverse/Thorax, transverse by US | LOINC | TRUE |  | 0.535 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4899 | -myhecp |  |  | 528 | 347 | 100% | name | 100 |  |  | N[100] |  |  |  |  |  |  |
| 4900 | -myrkyt |  |  | 442 | 377 | 100% | name | 100 |  |  | N[94] |  |  |  |  |  | Drug screen panel |
| 4901 | -sytoblok |  |  | 226 | 186 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 4902 | -sytokiir |  |  | 252 | 220 | 100% | name | 100 |  |  | A[19] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 4903 | ab-het-oks |  |  | 583 | 395 | 100% | name | 100 |  |  | N[248] |  |  |  | Arterial blood |  | Oximetry panel - Arterial blood |
| 4904 | b-intoks |  |  | 1528 | 1112 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Drug screen panel - Blood |
| 4905 | b-myogl-v |  |  | 264 | 155 | 100% | name+values | 2.27 | [40.3, 49.3, 56.5, 65.8, 74.7, 86.2, 101, 118, 148] |  | A[71] |  |  |  | Blood | Free or unconjugated | Myoglobin [Mass/volume] in Blood |
| 4906 | b-myrkky |  |  | 108 | 77 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Drug screen panel - Blood |
| 4907 | b-myrkkyv |  |  | 653 | 478 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Drug screen panel - Blood |
| 4908 | b-myrkkyveri |  |  | 170 | 136 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Drug screen panel - Blood |
| 4909 | b-myrkyt |  |  | 220 | 172 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Drug screen panel - Blood |
| 4910 | b-sikiör |  |  | 110 | 66 | 100% | name | 100 |  |  |  | POS 56%, NEG 37% |  |  | Blood |  | Fetal RhD [Presence] in Maternal Blood |
| 4911 | b-sikiörh |  |  | 6215 | 4009 | 100% | name | 100 |  |  | N[685];A[717] | POS 60%, NEG 31% |  |  | Blood |  | Fetal RhD [Presence] in Maternal Blood |
| 4912 | e-hypokr | % | % | 350 | 81 | 95% | name+unit+values | 0 | [0.6, 1, 1.2, 1.7, 2.2, 2.9, 3.8, 5, 7.6] | AM[0,4] | A[92] |  |  |  | Erythrocyte |  | Erythrocytes.hypochromic/100 erythrocytes in Blood |
| 4913 | ex-syto-1 |  |  | 325 | 151 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Cyto stain |
| 4914 | ex-syto-1c |  |  | 435 | 144 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Cyto stain |
| 4915 | l-myel | % | % | 15503 | 4964 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 4] | AF[0,0] AM[0,0] MF[0,0] MM[,0] | N[288];A[6710];H[702] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4916 | l-myel |  |  | 516 | 292 | 3% | name | 100 |  |  | N[460] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4917 | l-myel-m | % | % | 2822 | 1038 | 80% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 2, 3, 5] | AF[,0] AM[,0] MF[,0] | N[20];A[1689] |  |  |  | Leukocyte | Supine (lying down) | Myelocytes/100 leukocytes in Blood by Manual count |
| 4918 | l-myel-m |  |  | 720 | 328 | 20% | name+values | 49.03 | [0, 0, 0, 0, 0, 0, 0, 0, 2] | AF[,0] AM[,0] MF[,0] | N[75];A[200] |  |  |  | Leukocyte | Supine (lying down) | Myelocytes/100 leukocytes in Blood by Manual count |
| 4919 | l-myelo | % | % | 173 | 68 | 72% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.5, 2.5] |  |  |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4920 | l-myelos | % | % | 23040 | 6213 | 13% | name+unit+values | 1.3 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[164];A[8829];H[1655] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4921 | l-myelos |  |  | 149001 | 33828 | 87% | name+values | 99.64 | [0, 0, 0, 0, 0, 0, 1, 1, 2] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[2274];A[82];H[128] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 4922 | ly-sytotuo |  |  | 102 | 74 | 100% | name | 100 |  |  | N[35] |  |  |  | Lymphocyte |  | Microscopic observation [Identifier] in Lymph by Cyto stain |
| 4923 | muuhpvtyyppikuin16/18 |  |  | 1348 | 1291 | 100% | name | 100 |  |  | A[67] | POS 10%, NEG 90% |  |  |  |  | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection |
| 4924 | myel | % | % | 5977 | 2105 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 3] | AF[,0] AM[,0] MF[,0] | N[39];A[2101] |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 4925 | p-hyyttek |  |  | 12999 | 4592 | 100% | name | 100 |  |  | N[66];A[6] |  |  |  | Plasma |  | Coagulation factor panel - Plasma |
| 4926 | pt-hyytek |  |  | 106 | 83 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Coagulation factor panel |
| 4927 | pt-spr |  |  | 752 | 437 | 100% | name | 100 |  |  | N[148] |  |  |  | Patient |  | Spirometry panel |
| 4928 | pt-sydperg |  |  | 117 | 117 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Exercise stress EKG panel |
| 4929 | pt-sydperq |  |  | 923 | 907 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Exercise stress EKG panel |
| 4930 | pt-sydrasq |  |  | 197 | 197 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Exercise stress EKG panel |
| 4931 | pt-sydrtuä |  |  | 139 | 132 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | US Heart stress |
| 4932 | pt-sydänuä |  |  | 3203 | 2652 | 100% | name | 100 |  |  | N[116] |  |  |  | Patient |  | US Heart |
| 4933 | s-myplcf | titre | titre | 111 | 99 | 10% | name+unit+values | 1.8 | [8, 8, 8, 8, 16, 16, 32, 32, 128] |  |  |  |  |  | Serum |  | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation |
| 4934 | s-myplcf |  |  | 978 | 845 | 90% | name | 100 |  |  | N[36] | BELOW 98% |  |  | Serum |  | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation |
| 4935 | s-sydämenikä |  |  | 267 | 245 | 100% | name+values | 0 | [37, 42.7, 46.4, 49.9, 54.3, 57, 60.4, 64.3, 69.5] |  | H[9] |  |  |  | Serum |  | Heart age [Time] |
| 4936 | s-tygl-va | u/ml | u/ml | 1189 | 437 | 11% | name+unit+values | 0.42 | [6.6, 8.5, 20, 24.7, 31.2, 42.3, 68.4, 143, 548] | AF[,40] AM[,40] | N[64];A[389];H[83] |  |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 4937 | s-tygl-va |  |  | 9327 | 1434 | 89% | name | 99.67 |  | AF[,40] AM[,40] | N[2651];A[17] | NEG 1%, BELOW 97% |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 4938 | sipro |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Ciprofloxacin [Susceptibility] |
| 4939 | sydämenuä |  |  | 359 | 346 | 100% | name | 100 |  |  |  |  |  |  |  |  | US Heart |
| 4940 | ts-sytobl |  |  | 116 | 101 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Cyto stain |
| 4941 | tyyppi16hpv |  |  | 1348 | 1291 | 100% | name | 100 |  |  | A[9] | POS 2%, NEG 98% |  |  |  |  | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection |
| 4942 | tyyppi18hpv |  |  | 1348 | 1291 | 100% | name | 100 |  |  | A[7] | POS <1%, NEG 99% |  |  |  |  | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection |
| 4943 | työkyky | form | form | 207 | 206 | 91% | name+unit+values | 0 | [7, 8, 8, 8, 9, 9, 9, 9, 10] |  |  |  |  |  |  |  | Work ability [Score] |
| 4944 | työkyky0-10 | form | form | 369 | 366 | 92% | name+unit+values | 0 | [7, 8, 8, 8, 9, 9, 9, 10, 10] |  |  |  |  |  |  |  | Work ability [Score] |
| 4945 | työkyky2 | form | form | 165 | 165 | 87% | name+unit+values | 0 | [2, 2, 2, 2, 2, 2, 7, 9, 9] |  |  |  |  |  |  |  | Work ability in 2 years [Score] |
| 4946 | työkyky2vuotta | form | form | 265 | 262 | 84% | name+unit+values | 0 | [1, 2, 2, 2, 2, 2, 8, 9, 10] |  |  |  |  |  |  |  | Work ability in 2 years [Score] |
| 4947 | työt |  |  | 534 | 326 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4948 | työteli1 |  |  | 126 | 126 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4949 | työteli5 |  |  | 119 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4950 | työtepe |  |  | 428 | 421 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4951 | u-hyalie | e6/l | e6/l | 15275 | 4893 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,1] AM[,1] MF[,1] | N[828];A[1403] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 4952 | u-hyalie |  |  | 467 | 333 | 3% | name | 98.07 |  | AF[,1] AM[,1] | N[20];A[54] | ABOVE 10% |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 4953 | u-hyalier | e6/l | e6/l | 11470 | 4233 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.1, 0.3, 0.6] | AF[,1] AM[,1] | N[1124];A[1014] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 4954 | u-hyalier | u/field | u/field | 109 | 104 | 1% | name+unit+values | 8.26 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Hyaline casts [#/area] in Urine sediment by Light microscopy |
| 4955 | u-hyalier |  |  | 816 | 595 | 7% | name+values | 30.88 | [0, 0, 0, 0, 0, 0, 0, 0, 0.3] | AF[,1] AM[,1] | N[487];A[65] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 4956 | u-hyallie | e6/l | e6/l | 146 | 99 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0.1, 0.1, 0.4, 0.6, 1] | AF[0,1] AM[0,1] | N[127];A[19] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 4957 | u-intoks |  |  | 158 | 150 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drug screen panel - Urine |
| 4958 | u-syto-1 |  |  | 10816 | 4978 | 100% | name | 100 |  |  | N[159];A[72] |  |  |  | Urine |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 4959 | vb-het-oks |  |  | 482 | 94 | 100% | name | 100 |  |  | N[8] |  |  |  | Venous blood |  | Oximetry panel - Venous blood |

