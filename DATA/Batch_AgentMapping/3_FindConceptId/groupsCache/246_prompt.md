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
Here is group 246.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 7,008,090 |
| 3001686 | Cold agglutinin [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 14,620 |
| 1469856 | Bacteria identified in Mother's milk by Culture | LOINC | TRUE |  | 0.951 | 0 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 0.937 | 9,230,980 |
| 3026531 | Cold agglutinin [Titer] in Serum or Plasma by Agglutination | LOINC | TRUE | 1 | 0.936 | 12,240 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.924 | 35,660 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.917 | 0 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.905 | 813,770 |
| 3011089 | Cold agglutinin [Titer] in Serum or Plasma by Cord RBC agglutination | LOINC | TRUE | 1 | 0.903 | 0 |
| 36306016 | Hyaline casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.903 | 78,630 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.903 | 0 |
| 4017913 | Cold agglutinin titer | SNOMED | TRUE |  | 0.901 | 93,670 |
| 3010554 | Cold agglutinin [Titer] in Serum or Plasma by Adult RBC Agglutination | LOINC | TRUE | 1 | 0.900 | 0 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.900 | 5,860 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 3025059 | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.896 | 39,050 |
| 21492226 | Cold agglutinin [Titer] in Serum by 4 deg C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.895 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.895 | 1,859,200 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 646220 | Cold agglutinin [Measurement] in Serum | LOINC | FALSE |  | 0.890 | 0 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 21492225 | Cold agglutinin [Titer] in Serum by 22 degree C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.887 | 0 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.883 | 308,110 |
| 1988962 | Transferrin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.881 | 0 |
| 3029847 | von Willebrand factor (vWf).collagen binding activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.880 | 4,520 |
| 21492227 | Cold agglutinin [Titer] in Serum by 4 deg C incubation --24 hour post incubation | LOINC | TRUE | 1 | 0.880 | 0 |
| 21492224 | Cold agglutinin [Titer] in Serum by 37 degree C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.879 | 0 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.878 | 0 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.876 | 10,830 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.874 | 166,840 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.873 | 6,870 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.872 | 16,300 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.871 | 0 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.871 | 0 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.870 | 0 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 26,540 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.866 | 17,440 |
| 3007886 | Transferrin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.865 | 0 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.864 | 49,160 |
| 37392231 | von Willebrand factor activity | SNOMED | TRUE |  | 0.861 | 0 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.861 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.860 | 17,170,840 |
| 37174131 | von Willebrand factor collagen binding activity arbitrary concentration in plasma | SNOMED | TRUE |  | 0.855 | 0 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.855 | 0 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.854 | 0 |
| 1988296 | Hyaline-granular casts [#/volume] in Urine sediment by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 0 |
| 3965477 | Pathologic casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.852 | 0 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.847 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.846 | 16,730,830 |
| 3043722 | Hyaline casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.845 | 6,848,910 |
| 37170975 | Carbohydrate deficient transferrin arbitrary concentration in plasma | SNOMED | TRUE |  | 0.845 | 0 |
| 3001919 | Transferrin.carbohydrate deficient.monosialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.843 | 0 |
| 21491691 | Coronary artery disease risk factor panel | LOINC | TRUE |  | 0.843 | 0 |
| 3030929 | Transferrin.carbohydrate deficient.XXX/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.838 | 0 |
| 3000587 | Transferrin.carbohydrate deficient.pentasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.834 | 0 |
| 21491692 | Cardiovascular disease history panel | LOINC | TRUE |  | 0.834 | 0 |
| 1469900 | von Willebrand factor activity.glycoprotein Ib gain of function (GPIbM) in Platelet poor plasma by Turbidimetry | LOINC | TRUE | % | 0.834 | 0 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.834 | 11,270 |
| 1091481 | Hyaline casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.834 | 0 |
| 3000163 | Transferrin.carbohydrate deficient.asialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.833 | 0 |
| 37173016 | von Willebrand factor collagen binding activity arbitrary concentration in blood | SNOMED | TRUE |  | 0.833 | 0 |
| 3003291 | Casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.833 | 4,190,140 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.832 | 0 |
| 645565 | von Willebrand factor activity.glycoprotein Ib gain of function (GPIbM)von Willebrand factor activity.glycoprotein Ib gain of function (GPIbM) actual/normal in Platelet poor plasma by Immunoassay | LOINC | FALSE |  | 0.827 | 0 |
| 3046561 | Hyaline casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.825 | 1,335,990 |
| 1091227 | Hyaline casts [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.823 | 0 |
| 647683 | Hyaline casts [Measurement] in Urine sediment | LOINC | FALSE |  | 0.822 | 0 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.822 | 5,460 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 1175635 | Transferrin.carbohydrate deficient.trisialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.817 | 0 |
| 1469953 | von Willebrand factor activity.ristocetin cofactor (GPIbR) actual/normal in Platelet poor plasma by Turbidimetry | LOINC | TRUE | % | 0.814 | 0 |
| 3006210 | Bacteria identified in Milk by Aerobe culture | LOINC | TRUE |  | 0.814 | 0 |
| 37173020 | von Willebrand factor antigen arbitrary concentration in plasma | SNOMED | TRUE |  | 0.812 | 0 |
| 3031627 | von Willebrand factor (vWf).collagen binding activity/von Willebrand factor Ag [Ratio] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 1 | 0.811 | 3,970 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.810 | 358,790 |
| 3036413 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.809 | 1,040 |
| 3031847 | von Willebrand factor (vWf) Ag [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.809 | 3,910 |
| 3043266 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.disialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 37394397 | von Willebrand factor level | SNOMED | TRUE |  | 0.806 | 1,660 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 43534000 | von Willebrand factor (vWf).activity [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.804 | 6,840 |
| 43055193 | Pathologic casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.802 | 14,660 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.797 | 324,020 |
| 1988260 | Cardiovascular disease 10Y risk [Likelihood] | LOINC | TRUE |  | 0.797 | 0 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.797 | 14,530 |
| 4252203 | von Willebrand factor antigen level | SNOMED | TRUE |  | 0.796 | 308,550 |
| 3037533 | von Willebrand factor (vWf) ristocetin cofactor actual/normal in Platelet poor plasma by Platelet aggregation | LOINC | TRUE | % | 0.793 | 45,690 |
| 37174018 | von Willebrand factor arbitrary concentration in plasma | SNOMED | TRUE |  | 0.793 | 0 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.790 | 0 |
| 3046399 | Transferrin.carbohydrate deficient.monosialo/Transferrin.carbohydrate deficient.disialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.789 | 0 |
| 3015055 | Bacteria identified in Amniotic fluid by Culture | LOINC | TRUE |  | 0.782 | 0 |
| 40759590 | Cardiac heart disease risk [Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.780 | 447,790 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.778 | 0 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.775 | 6,429,010 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 0.773 | 307,380 |
| 3038590 | Bacteria identified in Semen by Culture | LOINC | TRUE |  | 0.767 | 0 |
| 3045769 | Mixed cellular casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.765 | 32,960 |
| 43533982 | Bacteria identified in Mouth by Culture | LOINC | TRUE |  | 0.765 | 58,690 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.763 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.762 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.760 | 598,290 |
| 3038106 | Epithelial casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.753 | 83,140 |
| 3001873 | Granular casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.752 | 407,740 |
| 36304449 | IgA, IgA1 and IgA2 panel - Serum or Plasma | LOINC | TRUE |  | 0.741 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.739 | 0 |
| 21492787 | Cardiovascular disease 10Y risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.739 | 1,430 |
| 21492304 | Cold agglutinin panel - Serum | LOINC | TRUE |  | 0.737 | 0 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.737 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.734 | 0 |
| 46236303 | HLA-A and B and C (class I) IgG panel [Identifier] - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.727 | 0 |
| 36659790 | HLA-A and B and C (class I) IgG panel - Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE |  | 0.724 | 0 |
| 36660489 | Hepatitis B virus core IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.718 | 0 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.717 | 0 |
| 36032156 | Cardiovascular disease lifetime risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.716 | 0 |
| 1091483 | SP100 and GP210 Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.713 | 0 |
| 44786995 | Cryoglobulin and cryofibrinogen panel - Serum and Plasma | LOINC | TRUE |  | 0.708 | 0 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.707 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.707 | 18,220 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.706 | 0 |
| 3019601 | Blood group antibody investigation [Interpretation] in Plasma or RBC | LOINC | TRUE |  | 0.706 | 33,330 |
| 645489 | Gastric cancer risk [Score] in Serum by calculation | LOINC | FALSE |  | 0.700 | 0 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 0 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.696 | 0 |
| 3037088 | Myocardial ischemia [Interpretation] by EKG | LOINC | TRUE |  | 0.693 | 0 |
| 3029945 | B IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.692 | 14,340 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.689 | 0 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.688 | 0 |
| 40758524 | Phospholipid IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.688 | 7,260 |
| 3025246 | Cytomegalovirus IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.686 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.684 | 0 |
| 37021342 | Insulin resistance score in Serum by Calculated.CardioIQ | LOINC | TRUE | 1 | 0.676 | 33,110 |
| 3009073 | Myocardial ischemia [Interpretation] Narrative by EKG | LOINC | TRUE |  | 0.675 | 0 |
| 43527958 | Endocrinology (type 2 diabetes), biochemical assays of seven analytes (glucose, HbA1c, insulin, hs-CRP, adiponectin, ferritin, interleukin 2-receptor alpha), utilizing serum or plasma, algorithm reporting a risk score | CPT4 | TRUE |  | 0.671 | 0 |
| 4037130 | Lipid panel | SNOMED | TRUE |  | 0.670 | 84,851,320 |
| 4201940 | Coronary heart disease risk | SNOMED | TRUE |  | 0.667 | 63,200 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.663 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.661 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.660 | 61,285,320 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.658 | 0 |
| 3032984 | Metabolic syndrome [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.657 | 14,240 |
| 36031264 | Diabetes 8Y risk [Likelihood] Calculation | LOINC | TRUE |  | 0.650 | 0 |
| 1001921 | Liver steatosis interpretation in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.647 | 0 |
| 36304949 | Omega-3 (EPA+DHA) index risk in Serum or Plasma | LOINC | TRUE |  | 0.644 | 10,250 |
| 724533 | Cardiovascular disease, plasma, analysis of protein biomarkers by aptamer-based microarray and algorithm reported as 4-year likelihood of coronary event in high-risk populations | CPT4 | TRUE |  | 0.644 | 0 |
| 1552126 | Hepatology (nonalcoholic fatty liver disease [NAFLD]), semiquantitative evaluation of 28 lipid markers by liquid chromatography with tandem mass spectrometry (LC-MS/MS), serum, reported as at-risk for nonalcoholic steatohepatitis (NASH) or not NASH | CPT4 | TRUE |  | 0.643 | 0 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.632 | 0 |
| 3050430 | Myocardium Ab pattern [Interpretation] in Serum Narrative | LOINC | TRUE |  | 0.632 | 0 |
| 36031274 | Cardiovascular disease 10Y risk goal based on ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.630 | 0 |
| 21490871 | Type of arrhythmia on EKG | LOINC | TRUE |  | 0.629 | 0 |
| 1002226 | Nonalcoholic steatohepatitis interpretation in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.628 | 4,050 |
| 37394055 | Leicester Diabetes Risk Score | SNOMED | TRUE |  | 0.628 | 0 |
| 1001586 | Ceramide risk score in Plasma by calculation | LOINC | TRUE | 1 | 0.627 | 0 |
| 3000219 | Insulin receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.624 | 0 |
| 3019313 | Myocardium Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.619 | 0 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.612 | 0 |
| 40765141 | PhenX - arrhythmia protocol 041101 | LOINC | TRUE |  | 0.609 | 0 |
| 3026560 | Insulin Ab [Presence] in Serum | LOINC | TRUE |  | 0.606 | 5,990 |
| 3966172 | AGA gene [Likelihood] in Serum by Calculation | LOINC | TRUE | % | 0.605 | 0 |
| 3005928 | Insulin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.605 | 1,070 |
| 1091995 | Prostate cancer risk [Likelihood] | LOINC | TRUE | 1 | 0.602 | 0 |
| 40765474 | PhenX - sleep disorders screener protocol 121001 | LOINC | TRUE |  | 0.597 | 0 |
| 3046052 | Fatty acids pattern [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.597 | 1,670 |
| 3050743 | Fatty acids pattern [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.595 | 1,780 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.593 | 0 |
| 3030177 | Glucose tolerance [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.590 | 1,220 |
| 3014761 | Prosthetic cardiac pacemaker [Interpretation] by EKG | LOINC | TRUE |  | 0.589 | 0 |
| 36304928 | Liver fibrosis interpretation in Serum Qualitative | LOINC | TRUE |  | 0.589 | 43,080 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.588 | 5,901,020 |
| 3007090 | Glucose tolerance [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.585 | 4,730 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.584 | 2,673,820 |
| 44817003 | Fatty acids pattern [Interpretation] in Red Blood Cells Narrative | LOINC | TRUE |  | 0.583 | 0 |
| 3015175 | Prosthetic cardiac pacemaker [Interpretation] Narrative by EKG | LOINC | TRUE |  | 0.579 | 0 |
| 4152671 | Hemoglobin A1C - diabetic control interpretation | SNOMED | TRUE |  | 0.575 | 0 |
| 3032988 | Glucose tolerance [Interpretation] in Serum or Plasma Narrative--post 100 g glucose PO | LOINC | TRUE |  | 0.574 | 2,030 |
| 3032451 | Glucose tolerance [Interpretation] in Serum or Plasma Narrative--post 75 g glucose PO | LOINC | TRUE |  | 0.574 | 0 |
| 4236249 | Stress echocardiography test interpretation | SNOMED | TRUE |  | 0.573 | 0 |
| 3965464 | SMA residual risk [Interpretation] in Blood by Molecular genetics method Narrative | LOINC | TRUE |  | 0.573 | 0 |
| 3046992 | HLA-DQ2 and HLA-DQ8 [Interpretation] | LOINC | TRUE |  | 0.571 | 1,750 |
| 40765482 | PhenX - attention-deficit - hyperactivity disorder symptoms protocol - adult 121501 | LOINC | TRUE |  | 0.548 | 0 |
| 40765483 | PhenX - attention-deficit - hyperactivity disorder symptoms protocol - child 121502 | LOINC | TRUE |  | 0.536 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10561 | -cdt |  | mg/l | 292 | 278 | 63% | name+unit+values | 1.37 | [30.8, 33.8, 36.7, 38.9, 40.5, 42.8, 44.9, 48, 58.9] |  | N[66] |  |  |  |  |  | Carbohydrate deficient transferrin [Mass/volume] in Serum or Plasma |
| 10562 | -cdt | mg/l | mg/l | 173 | 112 | 37% | name+unit+values | 1.73 | [31.3, 35, 38.7, 42.1, 45, 48.1, 52.8, 59.8, 77] |  | N[16] |  |  |  |  |  | Carbohydrate deficient transferrin [Mass/volume] in Serum or Plasma |
| 10563 | -glutamyylitransferaasi-desialotransferriini-indeksi |  |  | 1029 | 732 | 100% | name+values | 1.07 | [2.5, 2.7, 2.9, 3.1, 3.3, 3.6, 3.8, 4.2, 4.6] |  | N[685] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 10564 | -hygvi |  |  | 276 | 39 | 100% | name | 100 |  |  |  |  | -Hygienianäyte, viljely |  |  |  | Bacteria identified in Specimen by Culture |
| 10565 | -transf | g/l | g/l | 148 | 87 | 32% | name+unit+values | 3.38 | [2.02, 2.28, 2.41, 2.52, 2.62, 2.75, 2.93, 3.1, 3.29] |  | N[16] |  |  |  |  |  | Transferrin [Mass/volume] in Serum or Plasma |
| 10566 | -transf |  |  | 316 | 300 | 68% | name+values | 0.32 | [2.01, 2.21, 2.31, 2.44, 2.54, 2.63, 2.76, 2.88, 3.12] |  | N[65] |  |  |  |  |  | Transferrin [Mass/volume] in Serum or Plasma |
| 10567 | :glutamyylitransferaasi-desialotransferriini-indeksi |  |  | 291 | 214 | 100% | name+values | 0.69 | [2.4, 2.7, 2.9, 3.1, 3.3, 3.5, 3.8, 4, 4.5] |  | H[78] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 10568 | biopankkinäyte,veri,helsinginbiobankki |  |  | 700 | 692 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10569 | biopankkinäyte,veri,helsinginbiopankki |  |  | 312 | 308 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10570 | fp-transf | g/l | g/l | 175849 | 64067 | 99% | name+unit+values | 0.02 | [1.55, 1.77, 1.9, 2.07, 2.2, 2.35, 2.5, 2.7, 3] | AF[1.9,3.3] AM[1.9,3.3] MF[1.75,3.13] MM[1.9,3.3] | N[54646];A[30506];L[16595];LL[12];H[3276] |  | fP-Transferriini |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10571 | fp-transf |  |  | 1254 | 1047 | 1% | name | 100 |  | AF[1.9,3.5] AM[1.9,3.5] | N[27];A[12] | BELOW <1% | fP-Transferriini |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10572 | fp-transferriini | g/l | g/l | 6103 | 3403 | 92% | name+unit+values | 0 | [1.6, 1.8, 1.98, 2.1, 2.25, 2.4, 2.55, 2.75, 3] | AF[1.75,3.13] AM[1.75,3.13] | N[204];A[1526];H[7] |  |  |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10573 | fp-transferriini |  |  | 528 | 462 | 8% | name+values | 11.55 | [1.8, 2.1, 2.2, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1] | AF[2,3.6] AM[2,3.6] | N[385];A[82] |  |  |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10574 | fs-transf | % | % | 518 | 427 | 2% | name+unit+values | 0 | [13, 18, 21, 24, 27, 30, 33, 38, 45] | AF[15,50] AM[15,50] | N[449] |  | fS-Transferriini |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 10575 | fs-transf | g/l | g/l | 31803 | 15728 | 96% | name+unit+values | 0 | [1.7, 1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 2.83, 3.11] | AF[1.8,3.2] AM[1.8,3.2] MF[2,3.6] MM[2,3.6] | N[4729];A[5619];L[571];H[541] |  | fS-Transferriini |  | Fasting serum |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10576 | fs-transf |  |  | 769 | 507 | 2% | name+values | 77.37 | [1.9, 2.16, 2.35, 2.49, 2.67, 2.79, 2.98, 3.3, 3.6] | AF[1.8,3.2] AM[1.8,3.2] | N[9];A[160];L[14];H[17] |  | fS-Transferriini |  | Fasting serum |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10577 | fs-transferriini | g/l | g/l | 183 | 139 | 95% | name+unit+values | 0 | [2.1, 2.3, 2.4, 2.5, 2.7, 2.8, 3, 3.1, 3.4] | AF[2,3.6] AM[1.8,3.2] | N[162] |  |  |  | Fasting serum |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 10578 | glutamyylitransferaasi-desialotransferriini,seerumista |  |  | 146 | 54 | 91% | name | 4.11 |  |  | N[13];A[41] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum |
| 10579 | glutamyylitransferaasi-desialotransferriini-indeks |  |  | 164 | 78 | 100% | name+values | 2.44 | [2.7, 3.1, 3.4, 3.7, 4, 4.3, 4.5, 4.8, 5.3] |  | N[41];A[86] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 10580 | glutamyylitransferaasi-desialotransferriini-indeksi |  |  | 275 | 219 | 88% | name+values | 2.18 | [2.6, 3, 3.3, 3.6, 3.8, 4.1, 4.4, 4.7, 5.2] |  | N[38];A[125] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 10581 | hygienianäyte,viljely,äidinmaito |  |  | 111 | 16 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Breast milk by Culture |
| 10582 | hyperkineettisethäiriöt |  |  | 106 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hyperkinetic disorder [Presence] |
| 10583 | mm-hygienianäyte,viljely(äidinmaito) |  |  | 190 | 12 | 100% | name | 100 |  |  |  |  |  |  | Maternal milk |  | Bacteria identified in Breast milk by Culture |
| 10584 | mm-hygvi |  |  | 732 | 110 | 100% | name | 100 |  |  | A[130] |  | Mm-Hygienianäyte, viljely (äidinmaito) |  | Maternal milk |  | Bacteria identified in Breast milk by Culture |
| 10585 | p-aboabg |  |  | 490 | 61 | 100% | name | 100 |  |  | N[237] |  | P -Veriryhmä, isoagglutiniinit, IgG; P -Veriryhmä, isoagglutiinit, IgG |  | Plasma |  | Anti-A and Anti-B IgG panel - Plasma |
| 10586 | p-aboabm |  |  | 183 | 169 | 100% | name | 100 |  |  | N[32] |  | P -Veriryhmä, isoagglutiniinit, IgM; P -Veriryhmä, isoagglutiinit, IgM |  | Plasma |  | Anti-A and Anti-B IgM panel - Plasma |
| 10587 | p-vonwillebrand-tekijä,aktiivisuus(t) | % | % | 142 | 44 | 100% | name+unit | 0 |  |  | N[101] |  |  |  | Plasma |  | von Willebrand factor activity actual/normal in Plasma |
| 10588 | p-vwf-ag | % | % | 3542 | 1785 | 95% | name+unit+values | 0.03 | [48, 69, 91, 108, 131, 155, 190, 221, 249] | AF[50,190] AM[50,190] | N[913];A[712];L[168];H[553] |  | P -von Willebrand-tekijä, antigeeni |  | Plasma | Antigen | von Willebrand factor Ag actual/normal in Plasma |
| 10589 | p-vwf-ag |  |  | 168 | 139 | 5% | name+values | 48.21 | [42, 62, 79, 92, 115, 131, 161, 185, 221] | AF[50,190] AM[50,190] | N[13];A[39];H[8] | ABOVE 6% | P -von Willebrand-tekijä, antigeeni |  | Plasma | Antigen | von Willebrand factor Ag actual/normal in Plasma |
| 10590 | p-vwf-akt | % | % | 4679 | 2463 | 93% | name+unit+values | 0.06 | [39, 62, 79.1, 94, 110, 127, 153, 186, 244] | AF[50,190] AM[50,190] | N[1118];A[773];L[238];H[434] |  | P -von Willebrand -tekijä, aktiivisuus (GPIb sitoutuminen) |  | Plasma |  | von Willebrand factor.GPIb binding activity actual/normal in Plasma |
| 10591 | p-vwf-akt |  |  | 350 | 244 | 7% | name+values | 76.57 | [56, 74, 82, 95, 101, 109, 130, 153, 220] | AF[50,190] AM[50,190] | N[21];A[83];L[18];H[62] | ABOVE 25%, BELOW 17% | P -von Willebrand -tekijä, aktiivisuus (GPIb sitoutuminen) |  | Plasma |  | von Willebrand factor.GPIb binding activity actual/normal in Plasma |
| 10592 | p-vwfcb | % | % | 102 | 69 | 93% | name+unit+values | 0 | [20, 34, 41, 47, 52, 61, 72, 85, 94] |  | N[14];A[37];L[12] |  | P -von Willebrand -tekijä, kollageenin sitomiskyky |  | Plasma |  | von Willebrand factor.collagen binding activity actual/normal in Plasma |
| 10593 | patologisetlieriöt |  |  | 508 | 307 | 100% | name | 100 |  |  | N[96] | POS 95% |  |  |  |  | Casts.pathologic [Presence] in Urine sediment |
| 10594 | rasvamaksatautiriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[2123];A[1851] |  |  |  |  |  | Fatty liver disease risk [Interpretation] |
| 10595 | rytmihäiriöt |  |  | 139 | 137 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiac arrhythmia [Presence] |
| 10596 | s-cdt | % | % | 104813 | 59642 | 97% | name+unit+values | 0.03 | [0.8, 1.1, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9, 2.3] | AF[0,2.5] AM[0,2.5] MF[0,2.5] MM[,2.5] | N[21738];A[6025];H[4601];HH[10] |  | S -Desialotransferriini |  | Serum |  | Carbohydrate deficient transferrin/Transferrin.total in Serum |
| 10597 | s-cdt |  |  | 3140 | 2549 | 3% | name | 100 |  | AF[0,2.5] AM[0,2.5] | N[332];A[16] | BELOW 7% | S -Desialotransferriini |  | Serum |  | Carbohydrate deficient transferrin/Transferrin.total in Serum |
| 10598 | s-desialotransferriin | % | % | 107 | 81 | 100% | name+unit+values | 0 | [1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.7, 1.7, 2] |  |  |  |  |  | Serum |  | Carbohydrate deficient transferrin/Transferrin.total in Serum |
| 10599 | s-desialotransferriini | % | % | 1109 | 849 | 93% | name+unit+values | 0.09 | [0.6, 0.7, 0.9, 1.1, 1.3, 1.5, 1.6, 1.8, 2.1] | AF[0,1.29] AM[0,2.5] | N[818];A[67];H[17] |  |  |  | Serum |  | Carbohydrate deficient transferrin/Transferrin.total in Serum |
| 10600 | s-desialotransferriini,-osuus | % | % | 111 | 93 | 100% | name+unit+values | 0 | [1.3, 1.3, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8, 2.1] |  |  |  |  |  | Serum |  | Carbohydrate deficient transferrin/Transferrin.total in Serum |
| 10601 | s-desialotransferriini,kontrollitutkimus | mg/l | mg/l | 185 | 138 | 95% | name+unit+values | 0 | [30.4, 32.9, 35.3, 37.3, 39.5, 41.8, 44.1, 47.1, 53.2] |  |  |  |  |  | Serum |  | Carbohydrate deficient transferrin [Mass/volume] in Serum |
| 10602 | s-glutamyylitransferaasi-desialotransferriini |  |  | 755 | 482 | 100% | name+values | 34.04 | [2.7, 3, 3.2, 3.4, 3.5, 3.7, 3.9, 4.1, 4.5] |  | N[151];A[89];H[40] |  |  |  | Serum |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum |
| 10603 | s-kyhemag | titre | titre | 184 | 105 | 17% | name+unit+values | 1.63 | [8, 16, 16, 32, 32, 64, 128, 500, 1024] |  | N[14];A[64];H[38] |  | S -Kylmähemagglutiniinit |  | Serum |  | Cold agglutinin [Titer] in Serum |
| 10604 | s-kyhemag |  |  | 877 | 724 | 83% | name | 100 |  | AF[,16] | N[160];A[71];H[68] | NEG 44%, ABOVE 16%, BELOW 33% | S -Kylmähemagglutiniinit |  | Serum |  | Cold agglutinin [Titer] in Serum |
| 10605 | s-sydäntautiriski | % | % | 267 | 245 | 100% | name+unit+values | 0 | [0.98, 1.71, 2.26, 3.04, 4.68, 5.91, 8.61, 11.54, 18.36] | AF[0,100] AM[0,100] | N[260];H[7] |  |  |  | Serum |  | Cardiovascular disease risk [Likelihood] in Serum |
| 10606 | s-sydäntautiriskinpisteytys |  |  | 267 | 245 | 100% | name+values | 0 | [50, 56, 61, 66, 72, 76, 80, 83, 87] |  | L[6] |  |  |  | Serum |  | Cardiovascular disease risk [Score] in Serum |
| 10607 | s-tyypin2diabetesriski | % | % | 267 | 245 | 100% | name+unit+values | 0 | [1.03, 1.51, 1.74, 2.37, 2.96, 3.77, 4.83, 7.21, 11.68] | AF[0,100] AM[0,100] |  |  |  |  | Serum |  | Type 2 diabetes mellitus risk [Likelihood] in Serum |
| 10608 | s-tyypin2diabetesriskinpisteytys |  |  | 267 | 245 | 100% | name+values | 0 | [60, 68, 73, 77, 82, 86, 88, 90, 93] |  |  |  |  |  | Serum |  | Type 2 diabetes mellitus risk [Score] in Serum |
| 10609 | sydän-javerisuonitaudit-tutkimuspaketti |  |  | 138 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiovascular disease risk panel |
| 10610 | sydän-javerisuonitautiriski |  |  | 19072 | 17664 | 100% | name | 100 |  |  | N[4047];A[1750] |  |  |  |  |  | Cardiovascular disease risk [Interpretation] |
| 10611 | sydän-javerisuonitautiriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[2274];A[1700] |  |  |  |  |  | Cardiovascular disease risk [Interpretation] |
| 10612 | sydäninfarktiriski |  |  | 19136 | 17713 | 100% | name | 100 |  |  | N[4806];A[997] |  |  |  |  |  | Myocardial infarction risk [Interpretation] |
| 10613 | sydäninfarktiriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[2325];A[1649] |  |  |  |  |  | Myocardial infarction risk [Interpretation] |
| 10614 | transferriini | g/l | g/l | 383 | 281 | 100% | name+unit+values | 0 | [1.8, 1.99, 2.1, 2.22, 2.4, 2.56, 2.7, 2.9, 3.16] | AF[1.9,3.3] AM[1.9,3.3] | N[312];L[49] |  |  |  |  |  | Transferrin [Mass/volume] in Serum or Plasma |
| 10615 | tyypin2diabetesriski |  |  | 19123 | 17704 | 100% | name | 100 |  |  | N[4119];A[1678] |  |  |  |  |  | Type 2 diabetes mellitus risk [Interpretation] |
| 10616 | tyypin2diabetesriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[1885];A[2089] |  |  |  |  |  | Type 2 diabetes mellitus risk [Interpretation] |
| 10617 | u-hyaliinilieriöt | e6/l | e6/l | 742 | 437 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.1, 0.3, 0.7] |  | N[361];A[18];H[27] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 10618 | unihäiriöt |  |  | 101 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sleep disorder [Presence] |

