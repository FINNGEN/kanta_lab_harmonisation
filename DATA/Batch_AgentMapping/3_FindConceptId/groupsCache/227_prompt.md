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
Here is group 227.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 1.000 | 0 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 1.000 | 63,960 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 42868423 | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 11,210 |
| 3039962 | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 78,520 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.987 | 21,080 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.982 | 0 |
| 42870505 | Ureaplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.978 | 46,570 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.969 | 18,042,310 |
| 37020575 | Ureaplasma urealyticum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 42868424 | Ureaplasma urealyticum+Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.964 | 14,460 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.964 | 0 |
| 37021540 | Ureaplasma parvum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 332,100 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.962 | 15,340 |
| 1091334 | Ureaplasma urealyticum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 1092379 | Ureaplasma urealyticum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 1091626 | Ureaplasma parvum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 645864 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.948 | 0 |
| 40762897 | Mycoplasma sp+Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.947 | 0 |
| 44786869 | Apixaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.947 | 0 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.945 | 54,260 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.945 | 0 |
| 645339 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.942 | 0 |
| 44816763 | Rivaroxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.941 | 0 |
| 1091702 | Ureaplasma parvum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3003398 | Neutrophil Cytoplasmic Ab atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.933 | 31,030 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.930 | 121,560 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.930 | 193,180 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 331,840 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.929 | 137,720 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3011030 | Human papilloma virus rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 6,100 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 5,960 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.925 | 1,086,630 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 69,620 |
| 1091672 | Ureaplasma parvum DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3019309 | Folate [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.920 | 5,340 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.918 | 0 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.915 | 1,887,370 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.914 | 69,620 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.912 | 0 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 1469656 | Human papilloma virus 18+45 mRNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.909 | 188,700 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 759,030 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 42870512 | Rivaroxaban [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3003131 | Neutrophil cytoplasmic Ab.classic.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.902 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.902 | 0 |
| 3027341 | Human papilloma virus rRNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 2,320 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.901 | 1,499,880 |
| 40764141 | Human papilloma virus 45 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 170,440 |
| 44786873 | Apixaban [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.898 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.897 | 0 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 46235476 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 93,330 |
| 3007104 | Heparinoid [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 8,520 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.892 | 1,887,060 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.888 | 0 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.886 | 80,210 |
| 3006792 | LMW Heparin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 397,150 |
| 40764140 | Human papilloma virus 44 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 40764132 | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 78,290 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.885 | 5,310 |
| 43055442 | Apixaban [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.884 | 1,020 |
| 36660114 | Human papilloma virus E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 1,520 |
| 43534100 | Urea [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 44786870 | Rivaroxaban [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.882 | 0 |
| 3014594 | Urea [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.876 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.875 | 0 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 667,050 |
| 43055458 | Rivaroxaban [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.869 | 1,050 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.866 | 19,700 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.865 | 71,900 |
| 3034204 | Urea [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 2,687,660 |
| 3001802 | Microalbumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.863 | 17,752,190 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 40762632 | Urea nitrogen [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.860 | 57,380 |
| 3006270 | Folate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.860 | 0 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.857 | 0 |
| 37172564 | Rivaroxaban mass concentration in plasma by anti-factor Xa assay | SNOMED | TRUE |  | 0.855 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.848 | 253,240 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.846 | 83,690 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.844 | 248,480 |
| 3035569 | Folate [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.844 | 903,400 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 36660577 | Edoxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.842 | 0 |
| 37169890 | Apixaban mass concentration in plasma | SNOMED | TRUE |  | 0.842 | 0 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 149,080 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 1091428 | Vibrio cholerae DNA [Presence] in Specimen | LOINC | TRUE |  | 0.839 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.837 | 295,160 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.837 | 13,290 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.835 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 44786872 | Fondaparinux [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | mg/L | 0.829 | 0 |
| 3007957 | LMW Heparin [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.828 | 39,720 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.827 | 139,050 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.826 | 211,150 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.826 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.825 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 21494067 | Heparin unfractionated [Units/volume] in Blood by Heparin protamine titration | LOINC | TRUE | 10*3.[arb'U]/L | 0.825 | 204,200 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.824 | 17,590 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 37169092 | Rivaroxaban mass concentration in plasma | SNOMED | TRUE |  | 0.819 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.815 | 0 |
| 1091779 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.813 | 0 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.808 | 168,540 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.807 | 0 |
| 3021960 | Folate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.806 | 172,080 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.806 | 0 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.805 | 4,420 |
| 3045452 | LMW Heparin [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.804 | 75,490 |
| 3005988 | Vibrio sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.804 | 0 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 42870513 | Dabigatran [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.803 | 0 |
| 3031022 | Hirudin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.801 | 0 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 7,160 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.799 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.797 | 1,960 |
| 3002112 | Folate [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.796 | 9,457,600 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 0.796 | 621,310 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.789 | 44,370 |
| 4238668 | Drug of abuse, qualitative screen | SNOMED | TRUE |  | 0.788 | 0 |
| 36203185 | Blood pressure panel with all children optional | LOINC | TRUE |  | 0.787 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 1092282 | Methadone Confirmatory panel - Urine | LOINC | TRUE |  | 0.786 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.784 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.782 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.782 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.780 | 205,910 |
| 1091760 | Bivalirudin [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.780 | 0 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 3006863 | Aeromonas sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.778 | 80,560 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.777 | 125,271,600 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.776 | 0 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 37208755 | Folate mass concentration in red blood cells | SNOMED | TRUE |  | 0.775 | 0 |
| 36031928 | Blood pressure panel mean systolic and mean diastolic | LOINC | TRUE |  | 0.775 | 0 |
| 4014026 | Specimen volume measurement for timed urine collection | SNOMED | TRUE |  | 0.774 | 1,795,890 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.774 | 9,020 |
| 3029521 | Vibrio sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.774 | 78,350 |
| 3002453 | Volume of 6 hour Urine | LOINC | TRUE | mL | 0.774 | 0 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.772 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3009949 | Aeromonas salmonicida [Presence] in Specimen | LOINC | TRUE |  | 0.770 | 0 |
| 40760502 | Volume [Flow] of 12 hour Urine | LOINC | TRUE | L/(24.h) | 0.770 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.769 | 415,320 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 3015227 | Volume of 5 hour Urine | LOINC | TRUE | mL | 0.769 | 0 |
| 36660149 | OxyCODONE and metabolites panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.768 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.764 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 37393255 | Triple screening test | SNOMED | TRUE |  | 0.763 | 0 |
| 37172678 | Folate molar concentration in whole blood | SNOMED | TRUE |  | 0.761 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.761 | 0 |
| 3036987 | Folate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.758 | 15,426,500 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.757 | 3,737,220 |
| 40768795 | Lymph node Pathology biopsy report | LOINC | TRUE |  | 0.755 | 0 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 645985 | Folate [Measurement] in Blood | LOINC | FALSE |  | 0.752 | 0 |
| 4020714 | Drug, confirmation assay | SNOMED | TRUE |  | 0.751 | 1,600,860 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.750 | 1,300 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.749 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 40488869 | Measurement of blood pressure at anterior tibial pulse using Doppler | SNOMED | TRUE |  | 0.748 | 0 |
| 1091690 | Plesiomonas shigelloides DNA [Presence] in Specimen | LOINC | TRUE |  | 0.748 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.745 | 38,260 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.745 | 257,130 |
| 3039727 | Vibrio cholerae toxin Ag [Presence] in Isolate | LOINC | TRUE |  | 0.744 | 0 |
| 1259919 | Clostridium butyricum [Presence] in Specimen | LOINC | TRUE |  | 0.743 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.743 | 7,280 |
| 3005794 | Folate [Presence] in Blood | LOINC | TRUE |  | 0.743 | 0 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.742 | 1,920 |
| 709875 | Fetal congenital abnormalities, biochemical assays of 3 analytes (free beta-hCG, PAPP-A, AFP), time-resolved fluorescence immunoassay, maternal dried-blood spot, algorithm reported as risk scores for fetal trisomies 13/18 and 21 (Deprecated) | CPT4 | TRUE |  | 0.742 | 0 |
| 3051868 | Trisomy 21 risk based on maternal age+Alpha-1-Fetoprotein+Choriogonadotropin+Estriol.unconjugated [Likelihood] in Fetus | LOINC | TRUE |  | 0.741 | 5,420 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.738 | 0 |
| 36203349 | Presumptive Rh [Type] in Saliva (oral fluid) by Molecular genetics method | LOINC | TRUE |  | 0.733 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.728 | 4,160 |
| 43533992 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.727 | 4,840 |
| 3033744 | RHD and RHCE gene alleles [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.725 | 0 |
| 40758373 | HPFH-6 gene [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.725 | 0 |
| 4295152 | Right brachial Doppler pressure | SNOMED | TRUE |  | 0.725 | 0 |
| 21492232 | Plethysmogram Arterial blood Pulse oximetry | LOINC | TRUE |  | 0.724 | 0 |
| 4226401 | Taking arterial blood pressure | SNOMED | TRUE |  | 0.722 | 573,020 |
| 3034603 | RHD gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.720 | 0 |
| 745526 | Red blood cell antigen (fetal RhD gene analysis), next-generation sequencing of circulating cell-free DNA (cfDNA) of blood in pregnant individuals known to be RhD negative, reported as positive or negative | CPT4 | TRUE |  | 0.718 | 0 |
| 745568 | Red blood cell antigen (fetal rhd), pcr analysis of exon 4 of rhd gene and housekeeping control gene gapdh from whole blood in pregnant individuals at 10+ weeks gestation known to be rhd negative, reported as fetal rhd status (Deprecated) | CPT4 | TRUE |  | 0.717 | 0 |
| 3037640 | RHD gene allele [Genotype] in Amniotic fluid by Molecular genetics method Nominal | LOINC | TRUE |  | 0.716 | 0 |
| 4268434 | Left brachial Doppler pressure | SNOMED | TRUE |  | 0.713 | 0 |
| 4326744 | Blood pressure | SNOMED | TRUE |  | 0.705 | 108,936,140 |
| 46236730 | Fetal RhD antigen in Plasma cell-free DNA by MS.MALDI-TOF | LOINC | TRUE |  | 0.694 | 0 |
| 40758366 | HBA2 gene c.427T>C [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.694 | 0 |
| 3000276 | Heart rate Peripheral artery by US.doppler | LOINC | TRUE |  | 0.694 | 0 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.694 | 0 |
| 40767142 | KIR3DP1 gene full variant [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.694 | 0 |
| 1259674 | Pulmonary artery Pressure by US.doppler | LOINC | TRUE |  | 0.693 | 0 |
| 21492240 | Diastolic blood pressure by Noninvasive | LOINC | TRUE |  | 0.692 | 17,581,220 |
| 4293858 | Right dorsalis pedis Doppler pressure | SNOMED | TRUE |  | 0.690 | 0 |
| 3026099 | Radial artery Diastolic blood pressure | LOINC | TRUE |  | 0.687 | 0 |
| 4101912 | Pulse volume recorder plethysmography | SNOMED | TRUE |  | 0.684 | 0 |
| 4082379 | Plethysmographic monitoring | SNOMED | TRUE |  | 0.665 | 0 |
| 4354254 | Non-invasive arterial pressure | SNOMED | TRUE |  | 0.662 | 2,706,550 |
| 3001180 | Physical findings of Lymph node | LOINC | TRUE |  | 0.660 | 0 |
| 43531208 | Microscopic examination of bacterial smear of specimen from lymph node | SNOMED | TRUE |  | 0.654 | 0 |
| 43531402 | Microscopic examination of cell block of specimen from lymph node | SNOMED | TRUE |  | 0.652 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.642 | 0 |
| 44787054 | Consistency of Lymph node | LOINC | TRUE |  | 0.627 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.618 | 0 |
| 43531321 | Microscopic cytologic examination of smear of specimen from lymph node prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.617 | 0 |
| 3036515 | Lymph node involvement Cancer | LOINC | TRUE |  | 0.614 | 0 |
| 40768801 | Spleen Pathology biopsy report | LOINC | TRUE |  | 0.612 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9996 | b-sikiönrhd-veriryhmäsuojaustavarten |  |  | 717 | 585 | 100% | name | 100 |  |  | N[48];A[57] | POS 51%, NEG 26% |  |  | Blood |  | Fetal RhD [Presence] in Blood by Molecular genetics |
| 9997 | b-sopivuuskoelaskutustavarten |  |  | 422 | 239 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 9998 | f-vibriospp.(vulnificus/parahaemolyticus/cholerae)nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Vibrio sp DNA [Presence] in Stool by NAA with probe detection |
| 9999 | folaatti(fe-folaat) | nmol/l | nmol/l | 320 | 288 | 96% | name+unit+values | 0 | [1455, 1637, 1740, 1864, 2017, 2153, 2306, 2524, 2767] | AF[1187,2854] AM[1187,2854] | N[292];A[28] |  |  |  |  |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 10000 | hpv-gt16aptimapanther,apututkimustulostensiirtoon |  |  | 244 | 152 | 100% | name | 100 |  |  |  | POS 19%, NEG 81% |  |  |  |  | Human papilloma virus 16 RNA [Presence] in Specimen by NAA with probe detection |
| 10001 | hpv-gt18-45aptimapanther,apututkimustulostensiirtoon |  |  | 244 | 152 | 100% | name | 100 |  |  |  | POS 13%, NEG 87% |  |  |  |  | Human papilloma virus 18+45 RNA [Presence] in Specimen by NAA with probe detection |
| 10002 | hpvaptimapanther,apututkimustulostensiirtoon |  |  | 649 | 447 | 100% | name | 100 |  |  |  | POS 37%, NEG 63% |  |  |  |  | Human papilloma virus high risk RNA [Presence] in Specimen by NAA with probe detection |
| 10003 | ln-padsent |  |  | 3157 | 2991 | 100% | name | 100 |  |  | N[151];A[61];AA[75] |  | Ln-Vartijaimusolmuketutkimus (sentinel node) |  | Lymph node |  | Pathology study in Lymph node |
| 10004 | p-afxaapi | ug/l | ug/l | 1052 | 644 | 83% | name+unit+values | 0.19 | [28, 41, 54, 69, 88, 114, 138, 177, 252] |  | N[780] |  | P -Apiksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Apixaban [Mass/volume] in Plasma by Chromogenic method |
| 10005 | p-afxaapi |  |  | 208 | 189 | 17% | name | 100 |  |  | N[128] | BELOW 95% | P -Apiksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Apixaban [Mass/volume] in Plasma by Chromogenic method |
| 10006 | p-afxariv | ug/l | ug/l | 289 | 248 | 60% | name+unit+values | 5.54 | [23, 31, 37, 46, 58, 73, 109, 174, 265] |  | N[139] |  | P -Rivaroksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Rivaroxaban [Mass/volume] in Plasma by Chromogenic method |
| 10007 | p-afxariv |  |  | 191 | 173 | 40% | name | 100 |  |  | N[96] | BELOW 96% | P -Rivaroksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Rivaroxaban [Mass/volume] in Plasma by Chromogenic method |
| 10008 | p-antifactorix-aktiivisuus(hep.estovaikutusak | iu/ml | iu/ml | 135 | 63 | 79% | name+unit+values | 0 | [0.13, 0.15, 0.17, 0.22, 0.28, 0.34, 0.46, 0.59, 0.78] |  |  |  |  |  | Plasma |  | Heparin [Units/volume] in Plasma by Chromogenic method |
| 10009 | p-antifxa | iu/ml | iu/ml | 25470 | 7465 | 52% | name+unit+values | 0 | [0.13, 0.17, 0.21, 0.25, 0.3, 0.36, 0.43, 0.52, 0.69] |  | N[9364];A[10];HH[68] |  | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  | Heparin [Units/volume] in Plasma by Chromogenic method |
| 10010 | p-antifxa | u/ml | u/ml | 11380 | 3835 | 23% | name+unit+values | 1.7 | [0.14, 0.2, 0.27, 0.31, 0.4, 0.5, 0.59, 0.7, 0.9] |  | N[87];A[23] |  | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  | Heparin [Units/volume] in Plasma by Chromogenic method |
| 10011 | p-antifxa |  |  | 12120 | 6784 | 25% | name | 100 |  |  | N[5337];HH[8] | ABOVE 2%, BELOW 93% | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  | Heparin [Units/volume] in Plasma by Chromogenic method |
| 10012 | p-urea,resirkulaatio | mmol/l | mmol/l | 314 | 77 | 100% | name+unit+values | 0 | [4.3, 9.1, 13.3, 15.1, 16.2, 17.9, 19.4, 21.3, 23.5] |  | N[56] |  |  |  | Plasma |  | Urea [Moles/volume] in Plasma |
| 10013 | pt-down,trisomianmääritettyriskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk [Ratio] |
| 10014 | pt-down,äidiniänmukainenriskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk based on maternal age [Ratio] |
| 10015 | pt-rr |  |  | 228 | 182 | 100% | name | 100 |  |  |  |  |  | Valtimopaine, auskultoiden; Verenpaine | Patient |  | Blood pressure panel |
| 10016 | s-anca,perinukleaarinenvärjäytymiskuvio |  |  | 461 | 377 | 98% | name | 100 |  |  | N[40] | BELOW 1% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence |
| 10017 | s-anca,sytoplasminenvärjäytymiskuvio |  |  | 467 | 380 | 100% | name | 100 |  |  | N[44] | BELOW 2% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Presence] in Serum by Immunofluorescence |
| 10018 | s-apututkimusneuvolalletr1seulvarten |  |  | 214 | 195 | 100% | name | 100 |  |  | N[49] |  |  |  | Serum |  | First trimester trisomy screening panel - Serum |
| 10019 | tehtyposantutk.rek.siirtoavarten | ug/l | ug/l | 426 | 281 | 100% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 2.2] |  |  |  |  |  |  |  |  |
| 10020 | tilavuus,keräysvirtsa | ml | ml | 446 | 278 | 92% | name+unit+values | 0 | [360, 450, 550, 650, 700, 800, 900, 1060, 1400] |  | N[70] |  |  |  |  |  | Volume of Timed urine |
| 10021 | tilavuus,vuorokausivirtsa | ml | ml | 433 | 316 | 96% | name+unit+values | 0 | [900, 1150, 1400, 1600, 1850, 2150, 2450, 2750, 3217] |  | N[13] |  |  |  |  |  | Volume of 24 hour Urine |
| 10022 | työpaikanhuumeseulontajavarmistus,4yhdistettä |  |  | 471 | 395 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen and confirmation panel |
| 10023 | työpaikanhuumeseulontajavarmistus,7yhdistettä |  |  | 330 | 267 | 100% | name | 100 |  |  | N[268] |  |  |  |  |  | Drugs of abuse screen and confirmation panel |
| 10024 | työpaikanhuumetutkimus4a |  |  | 141 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel |
| 10025 | u-työpaikanhuumeseul6sisalv |  |  | 121 | 115 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse screen and confirmation panel - Urine |
| 10026 | u-virtsanominaispainohuumemäärityksissä |  |  | 359 | 291 | 100% | name+values | 5.01 | [1.005, 1.006, 1.009, 1.011, 1.014, 1.017, 1.019, 1.021, 1.024] |  | N[44] |  |  |  | Urine |  | Specific gravity of Urine |
| 10027 | ureaplasmaparvum |  |  | 167 | 142 | 100% | name | 100 |  |  | N[24];A[14] | POS 27%, NEG 73% |  |  |  |  | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection |
| 10028 | ureaplasmaurealyticum |  |  | 167 | 142 | 100% | name | 100 |  |  | N[33] | POS 11%, NEG 89% |  |  |  |  | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection |
| 10029 | vartijaimusolmuketutkimus,for |  |  | 137 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Lymph node |
| 10030 | vartijaimusolmuketutkimus,formaliinifiksaatio |  |  | 140 | 110 | 100% | name | 100 |  |  | A[11];AA[13] |  |  |  |  |  | Pathology study in Lymph node |
| 10031 | vibriospp.(vulnificus/parahaemolyticus/cholerae) |  |  | 2561 | 2017 | 100% | name | 100 |  |  | N[395] | NEG 100% |  |  |  |  | Vibrio sp [Presence] in Specimen |
| 10032 | virtsanalb/kreasuhde | mg/mmol | mg/mmol | 6300 | 4828 | 65% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.9, 1.2, 1.7, 2.7, 4.7, 10.9] | AF[0,3] AM[0,3] | N[4571];H[1729] |  |  |  |  |  | Albumin/Creatinine [Mass/Moles] in Urine |
| 10033 | virtsanalb/kreasuhde |  |  | 3329 | 2825 | 35% | name | 100 |  |  |  |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 10034 | virtsanhappamuus/emäksisyys |  |  | 112 | 68 | 100% | name+values | 0 | [5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  |  |  |  |  |  |  | pH of Urine |
| 10035 | virtsanmikroalbumiini:u-albumiininja-kreatiniininsuhde |  |  | 118 | 77 | 100% | name | 37.29 |  | AF[,3] AM[,3] | N[92];A[26] | BELOW 14% |  |  |  |  | Albumin/Creatinine [Mass/Moles] in Urine |
| 10036 | virtsansolujenhl7-siirtoon | e6/l | e6/l | 5530 | 3080 | 94% | name+unit+values | 0 | [0.1, 0.3, 0.6, 0.9, 1.3, 2.1, 3.3, 5.9, 12.6] | AF[0,10] AM[0,10] MM[0,10] | N[1911];A[618];H[472] |  |  |  |  |  | Cells [#/volume] in Urine |
| 10037 | virtsansolujenhl7-siirtoon |  |  | 353 | 273 | 6% | name+values | 11.05 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,10] AM[0,10] | N[14] | ABOVE 3% |  |  |  |  | Cells [#/volume] in Urine |
| 10038 | vp-dop |  |  | 177 | 159 | 100% | name | 100 |  |  |  |  | Valtimopaine, dopplermittaus |  |  |  | Arterial blood pressure by Doppler |
| 10039 | vp-ple |  |  | 839 | 588 | 100% | name | 100 |  |  | N[9] |  | Valtimopaine ja verenvirtaus, pletysmografi |  |  |  | Arterial blood pressure and blood flow panel by Plethysmography |

