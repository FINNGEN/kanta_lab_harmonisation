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
Here is group 72.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 252,300 |
| 3012920 | Ethanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 8,811,250 |
| 3020191 | Ethanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 167,900 |
| 3008402 | Methanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3029080 | Hemoglobin [Entitic mass] in Reticulocytes | LOINC | TRUE | pg | 1.000 | 265,960 |
| 40763480 | Human metapneumovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,830 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 11,300 |
| 3035055 | Methadone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 59,900 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3011069 | Methylphenidate [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,700 |
| 3034147 | Methylphenidate [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 388,170 |
| 3012602 | Metanephrines [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.979 | 13,150 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.963 | 9,018,420 |
| 3044583 | Methadone.R [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.953 | 0 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 3032155 | Metanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.947 | 4,520 |
| 3014230 | Methadone [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.946 | 0 |
| 40763814 | Methylphenidate [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 1,790 |
| 3051382 | Methadone+Metabolite [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 9,520 |
| 3015200 | Metanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.936 | 58,940 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3039848 | Human metapneumovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.934 | 5,330 |
| 3026179 | Normetanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.928 | 14,960 |
| 3010884 | Ethanol [Mass/volume] in Serum or Plasma by Gas chromatography | LOINC | TRUE | mg/L | 0.924 | 154,780 |
| 3018173 | Methanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.924 | 15,100 |
| 3015737 | Metanephrines [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.923 | 40,600 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 649415 | Methadone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.921 | 0 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 26,740 |
| 3044327 | Metanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 3034169 | Methylphenidate [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | mg/L | 0.917 | 68,060 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.917 | 634,720 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.915 | 0 |
| 645949 | Ethanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.914 | 0 |
| 42869451 | Hemoglobin [Entitic mass] in Reticulocytes by Automated count | LOINC | TRUE | pg | 0.911 | 182,920 |
| 3052633 | Methadone.R [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.911 | 0 |
| 3024604 | Methylphenidate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.909 | 0 |
| 37021263 | Human metapneumovirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 3033843 | Methylphenidate [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.907 | 0 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 3,980,010 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.904 | 0 |
| 36768123 | Metamyelocytes | Cancer Modifier | TRUE |  | 0.904 | 0 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 246,110 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 155,360 |
| 3021531 | Metanephrines [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3037013 | Methadone [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | ug/L | 0.903 | 15,440 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 37021514 | Human metapneumovirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 159,220 |
| 3042027 | Normetanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.896 | 21,900 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 51,190 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.894 | 0 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.892 | 7,261,480 |
| 21493230 | Methadone [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3011419 | Ethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.889 | 30,200 |
| 648306 | Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 4306418 | Metamyelocytes present | SNOMED | TRUE |  | 0.888 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 648586 | Methylphenidate [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3052796 | Metanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 80,110 |
| 3053018 | Methadone [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.884 | 10,190 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 114,070 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 5,360 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.883 | 0 |
| 3015953 | Ethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.883 | 21,600 |
| 3025767 | Methamphetamine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.882 | 0 |
| 3039014 | Metamyelocytes [Presence] in Blood | LOINC | TRUE |  | 0.880 | 2,796,900 |
| 3026400 | Ethanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 50,870 |
| 36203839 | Methicillin resistance mecA+mecC genes [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 37168954 | Ethanol mass concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 646946 | Methanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.877 | 0 |
| 36305650 | Human metapneumovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.876 | 0 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 330,480 |
| 3001626 | Ethanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.875 | 19,090 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 3008938 | Methanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 23,120 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.870 | 7,261,480 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 3009337 | Methadone [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.864 | 8,431,750 |
| 44788839 | Urine methadone positive | SNOMED | TRUE |  | 0.861 | 0 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 648732 | Reticulocyte - RBC Hemoglobin [Entitic mass difference] in Blood | LOINC | FALSE |  | 0.859 | 0 |
| 3018965 | Methylphenidate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.859 | 37,690 |
| 37174446 | Metamyelocyte count in blood | SNOMED | TRUE |  | 0.859 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.859 | 0 |
| 1450282 | Methadone in urine qualitative result | SNOMED | TRUE |  | 0.858 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.857 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 3008781 | MethylePHEDrine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.856 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 37165157 | Methadone mass concentration in urine | SNOMED | TRUE |  | 0.855 | 0 |
| 4154346 | Methadone measurement, urine | SNOMED | TRUE |  | 0.850 | 102,450 |
| 40763846 | Methylphenidate [Presence] in Gastric fluid | LOINC | TRUE |  | 0.850 | 0 |
| 43533918 | Hemoglobin [Entitic substance] in Reticulocytes by Automated count | LOINC | TRUE | fmol | 0.849 | 81,850 |
| 3001888 | Ethyl acetate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 3008285 | Methyprylon [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.848 | 0 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 3016106 | Ethanol [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 26,390 |
| 3017085 | Methionine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.845 | 30,640 |
| 4192887 | Urine methadone screen | SNOMED | TRUE |  | 0.844 | 0 |
| 37168981 | Ethanol mass concentration in plasma | SNOMED | TRUE |  | 0.843 | 0 |
| 40770436 | Mephedrone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.843 | 51,670 |
| 3017633 | Methanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 8,430 |
| 3016147 | Phenmetrazine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.842 | 323,990 |
| 4077505 | Myelocytes in blood | SNOMED | TRUE |  | 0.841 | 0 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 44816751 | Ethanol [Mass/volume] in Blood Estimated from serum or plasma level | LOINC | TRUE | mg/L | 0.840 | 10,740 |
| 3029348 | Methyl ethyl ketone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.839 | 0 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.838 | 754,790 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.837 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.836 | 0 |
| 44810724 | Urine methadone metabolites positive | SNOMED | TRUE |  | 0.833 | 0 |
| 1091727 | Methylphenidate [Mass/volume] in Urine by LC/MS/MS | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3040834 | Methadone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.830 | 81,090 |
| 3023886 | Methylphenidate [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.829 | 0 |
| 37020591 | Staphylococcus aureus DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.826 | 1,280 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.826 | 0 |
| 3024507 | Metamyelocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.823 | 3,715,250 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.823 | 51,210 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.822 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.820 | 3,770 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.816 | 0 |
| 46235542 | Methicillin susceptible Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.814 | 63,560 |
| 36203568 | Staphylococcus aureus DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.813 | 8,740 |
| 4016392 | Metamyelocyte count, blood | SNOMED | TRUE |  | 0.812 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.811 | 17,280 |
| 37021439 | Staphylococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.809 | 2,910 |
| 43534066 | MRSA SCCmec and mecA genes panel - Nose by NAA with probe detection | LOINC | TRUE |  | 0.809 | 2,840 |
| 40484615 | Measurement of blood gases in arterial cord blood | SNOMED | TRUE |  | 0.807 | 34,410 |
| 46234968 | Reticulocyte cellular hemoglobin distribution width [Entitic mass] in Blood by calculation | LOINC | TRUE | pg | 0.804 | 65,900 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.779 | 1,655,540 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.776 | 0 |
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 0.772 | 938,260 |
| 40766250 | Carboxyhemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.772 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.767 | 207,270 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.760 | 7,160 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.760 | 0 |
| 44806427 | Umbilical cord blood gas | SNOMED | TRUE |  | 0.755 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.754 | 0 |
| 40757364 | Metabolic panel.small animal - Serum or Plasma | LOINC | TRUE |  | 0.751 | 0 |
| 42868693 | Basic metabolic 2008 panel with ionized calcium - Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.748 | 4,140 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.747 | 0 |
| 46235811 | Reticulocyte corpuscular hemoglobin concentration mean [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.747 | 2,797,090 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.746 | 37,530 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.743 | 48,240 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.743 | 0 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.741 | 0 |
| 648698 | Glucose [Measurement] in Venous blood | LOINC | FALSE |  | 0.739 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.737 | 554,540 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.730 | 4,632,130 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.729 | 0 |
| 40766251 | Carboxyhemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.727 | 0 |
| 37398528 | Reticulocyte haemoglobin content | SNOMED | TRUE |  | 0.726 | 0 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.726 | 5,934,010 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.724 | 0 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.724 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.720 | 0 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.719 | 412,003,450 |
| 40757363 | Metabolic panel.large animal - Serum or Plasma | LOINC | TRUE |  | 0.717 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.716 | 20,170 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.715 | 2,080,280 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.714 | 1,350 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.713 | 2,101,220 |
| 3051365 | Ferritin [Entitic mass] in Red Blood Cells | LOINC | TRUE | 1 | 0.713 | 0 |
| 46235809 | Reticulocyte hemoglobin distribution width [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.711 | 0 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.705 | 0 |
| 3661905 | Comprehensive metabolic panel | SNOMED | TRUE |  | 0.703 | 204,470,460 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.698 | 2,080 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.694 | 2,073,500 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.691 | 3,837,440 |
| 3034072 | Total metabolism [Mass] 24 hour | LOINC | TRUE |  | 0.588 | 0 |
| 21493634 | Activity metabolic rate/Standard resting metabolic rate [Relative Energy/Time] adjusted for age+sex+race+BMI 1 minute mean Estimated | LOINC | TRUE |  | 0.586 | 0 |
| 21493637 | Estimated metabolic rate/Predicted RMR [Relative energy/Time] | LOINC | TRUE |  | 0.586 | 0 |
| 21493625 | Estimated activity metabolic rate/Standard RMR [Relative energy/Time] | LOINC | TRUE |  | 0.577 | 0 |
| 21493628 | Measured Activity metabolic rate/Measured RMR [Relative energy/Time] | LOINC | TRUE |  | 0.573 | 0 |
| 21493629 | Estimated Activity metabolic rate/Measured RMR [Relative energy/Time] | LOINC | TRUE |  | 0.572 | 0 |
| 21493639 | Measured Activity metabolic rate/Predicted RMR [Relative energy/Time] | LOINC | TRUE |  | 0.568 | 0 |
| 21493624 | Measured activity metabolic rate/Standard RMR [Relative energy/Time] | LOINC | TRUE |  | 0.566 | 0 |
| 21493633 | Measured Activity metabolic rate/Population RMR [Relative energy/Time] | LOINC | TRUE |  | 0.559 | 0 |
| 21493638 | Reported Activity metabolic rate/Predicted RMR [Relative energy/Time] | LOINC | TRUE |  | 0.559 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3206 | -metpnag |  |  | 370 | 356 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 3207 | ab-hetiogl |  |  | 3335 | 1276 | 100% | name | 100 |  |  | N[15] |  |  |  | Arterial blood |  | Blood gas and Glucose panel - Arterial blood |
| 3208 | ab-veka+el |  |  | 425 | 189 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and Electrolytes panel - Arterial blood |
| 3209 | amfetam |  |  | 115 | 25 | 100% | name | 100 |  |  |  | POS 20%, NEG 58% |  |  |  |  | Amphetamine [Presence] in Urine |
| 3210 | b-meca/cjamrej |  |  | 323 | 275 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Staphylococcus aureus mecA and mecC and mreJ genes [Presence] in Blood by NAA with probe detection |
| 3211 | b-rethe | pg | pg | 3994 | 1501 | 95% | name+unit+values | 0 | [26, 29, 31, 32, 33, 34, 35, 36, 37] | AF[28,35] AM[28,35] | N[162];A[1401] |  |  |  | Blood |  | Reticulocyte hemoglobin [Entitic mass] in Blood |
| 3212 | b-rethe |  |  | 228 | 176 | 5% | name+values | 35.96 | [24, 27, 28, 30, 32, 35, 36, 36, 38] | AF[28,35] AM[28,35] | N[16];A[106] |  |  |  | Blood |  | Reticulocyte hemoglobin [Entitic mass] in Blood |
| 3213 | cb-heta+el |  |  | 277 | 131 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas and Electrolytes panel - Capillary blood |
| 3214 | cb-hetaypk |  |  | 429 | 298 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas and Electrolytes panel - Capillary blood |
| 3215 | cb-hetiong |  |  | 1030 | 398 | 100% | name | 100 |  |  | N[603] |  |  |  | Capillary blood |  | Blood gas and Ionized calcium and Glucose panel - Capillary blood |
| 3216 | e-rethe | pg | pg | 12794 | 6012 | 98% | name+unit+values | 0.53 | [28, 30, 32, 33, 34, 35, 35, 36, 38] | AF[32,39] AM[32,39] MF[32,39] MM[32,39] | N[1091];A[2490];L[1202];H[118] |  |  |  | Erythrocyte |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 3217 | e-rethe |  |  | 275 | 199 | 2% | name | 90.55 |  | AF[32,39] AM[32,39] | A[29] |  |  |  | Erythrocyte |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 3218 | fs-metabol |  |  | 9480 | 6841 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Metabolic panel - Serum --fasting |
| 3219 | l-meta | % | % | 6157 | 1882 | 86% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 2, 2.5, 4] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[127];A[2340];H[622] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3220 | l-meta |  |  | 962 | 498 | 14% | name+values | 51.46 | [0, 0, 0, 0, 1, 1, 2, 3, 5] |  | N[611];A[207] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3221 | l-meta-m | % | % | 2522 | 908 | 78% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 2, 2.5, 4] | AF[,0] AM[,0] MF[,0] | N[21];A[1350] |  |  |  | Leukocyte | Supine (lying down) | Metamyelocytes/100 leukocytes in Blood |
| 3222 | l-meta-m |  |  | 716 | 326 | 22% | name+values | 48.74 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] MF[,0] | N[76];A[136] |  |  |  | Leukocyte | Supine (lying down) | Metamyelocytes/100 leukocytes in Blood |
| 3223 | l-metam | % | % | 8994 | 2905 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[,0] AM[,0] MF[,0] | A[4311] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3224 | l-metamy | % | % | 153 | 81 | 75% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.5, 1] |  |  |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3225 | l-metamye | % | % | 19420 | 5216 | 13% | name+unit+values | 1.54 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[180];A[6514];H[1401] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3226 | l-metamye |  |  | 135660 | 32538 | 87% | name+values | 99.64 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[2187];A[26];H[87] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3227 | l-metamyel | % | % | 2522 | 753 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[,0] AM[,0] MF[,0] | A[678] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3228 | l-metmye | % | % | 992 | 411 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 2] | AF[0,0] AM[0,0] | A[285] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3229 | l-metmye |  |  | 13287 | 3085 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[142] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 3230 | met |  |  | 251 | 65 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metamyelocytes in Blood |
| 3231 | meta | % | % | 1219 | 376 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  | A[309] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 3232 | metabolinenikä |  |  | 4000 | 3943 | 100% | name+values | 3.3 | [35, 40, 45, 50, 53, 57, 61, 64, 69] |  | N[1759];H[2215] | ABOVE <1%, BELOW 2% |  |  |  |  | Metabolic age [Time] |
| 3233 | metadoni |  |  | 104 | 53 | 100% | name | 100 |  |  |  | NEG 73% |  |  |  |  | Methadone [Presence] in Urine |
| 3234 | metam | % | % | 4666 | 1698 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 3] | AF[,0] AM[,0] MF[,0] | N[6];A[1728] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 3235 | p-etanoli | promille | promille | 213 | 158 | 49% | name+unit+values | 0 | [0.23, 0.91, 1.6, 2, 2.3, 2.7, 2.9, 3.4, 3.8] |  | A[37] |  |  |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3236 | p-etanoli |  |  | 209 | 186 | 48% | name | 100 |  |  | A[17] | BELOW 78% |  |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3237 | p-etoh | mmol/l | mmol/l | 1073 | 821 | 10% | name+unit+values | 25.82 | [18.8, 31, 39.7, 47.3, 52, 58.4, 65, 74.8, 88.7] |  | A[153] |  | P -Etanoli |  | Plasma |  | Ethanol [Moles/volume] in Serum or Plasma |
| 3238 | p-etoh | promille | promille | 4635 | 2768 | 45% | name+unit+values | 0.45 | [0, 0, 0, 0.63, 1.57, 2.1, 2.6, 3, 3.7] |  | N[559];A[651];H[105] |  | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3239 | p-etoh | promillea | promillea | 196 | 152 | 2% | name+unit+values | 0 | [1, 1.4, 1.8, 2.1, 2.4, 2.6, 3, 3.5, 4] |  |  |  | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3240 | p-etoh |  |  | 4309 | 3508 | 42% | name | 99.61 |  | AM[,0.11] | N[477];A[97];H[97] | BELOW 87% | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3241 | p-meoh | mmol/l | mmol/l | 332 | 256 | 49% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[20] |  | P -Metanoli |  | Plasma |  | Methanol [Moles/volume] in Serum or Plasma |
| 3242 | p-meoh |  |  | 347 | 281 | 51% | name | 100 |  |  |  | BELOW 12% | P -Metanoli |  | Plasma |  | Methanol [Moles/volume] in Serum or Plasma |
| 3243 | pt-meet2 |  |  | 144 | 142 | 100% | name | 100 |  |  | N[22];AA[72] |  |  |  | Patient |  |  |
| 3244 | pt-meetin |  |  | 191 | 178 | 100% | name | 100 |  |  | N[29];A[83];AA[26] |  |  |  | Patient |  |  |
| 3245 | s-etoh | promille | promille | 1634 | 1239 | 50% | name+unit+values | 0 | [0, 0, 0.1, 0.5, 1.3, 1.9, 2.3, 2.8, 3.6] |  | N[212] |  | S -Etanoli |  | Serum |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3246 | s-etoh |  |  | 1454 | 1208 | 45% | name+values | 50.89 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[113] | NEG 5%, BELOW 45% | S -Etanoli |  | Serum |  | Ethanol [Mass/volume] in Serum or Plasma |
| 3247 | s-meoh |  |  | 690 | 534 | 93% | name | 100 |  |  | N[153] | NEG 21%, BELOW 77% | S -Metanoli |  | Serum |  | Methanol [Moles/volume] in Serum or Plasma |
| 3248 | s-metad | mg/l | mg/l | 215 | 82 | 69% | name+unit+values | 0 | [0.13, 0.16, 0.18, 0.21, 0.25, 0.28, 0.32, 0.37, 0.46] |  | N[29] |  | S -Metadoni |  | Serum |  | Methadone [Mass/volume] in Serum or Plasma |
| 3249 | s-metanef | nmol/l | nmol/l | 146 | 117 | 83% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3, 0.3] | AF[,0.5] AM[,0.5] |  |  |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 3250 | u-menetel |  |  | 15742 | 4928 | 100% | name | 100 |  |  | N[894] |  |  |  | Urine |  |  |
| 3251 | u-met |  |  | 143 | 10 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methadone in Urine |
| 3252 | u-metaf-o |  |  | 128 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Methamphetamine [Presence] in Urine |
| 3253 | u-metamf-o |  |  | 224 | 49 | 100% | name | 100 |  |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Methamphetamine [Presence] in Urine |
| 3254 | u-metfe-o |  |  | 364 | 90 | 100% | name | 100 |  |  | N[221];A[13] | POS 4%, NEG 89% |  |  | Urine | Qualitative test (also semi-quantitative) | Methylphenidate [Presence] in Urine |
| 3255 | u-metfect |  |  | 174 | 41 | 100% | name | 100 |  |  |  | NEG 25% |  |  | Urine |  | Methylphenidate [Presence] in Urine by Confirmatory method |
| 3256 | ua-hetashb |  |  | 175 | 175 | 100% | name | 100 |  |  | N[51] |  |  |  | Umbilical artery blood |  | Blood gas and Hemoglobin panel - Arterial cord blood |
| 3257 | vb-hetiogl |  |  | 1993 | 1194 | 100% | name | 100 |  |  | N[114] |  |  |  | Venous blood |  | Blood gas and Glucose panel - Venous blood |
| 3258 | vb-hetiong |  |  | 680 | 379 | 100% | name | 100 |  |  | N[347] |  |  |  | Venous blood |  | Blood gas and Ionized calcium and Glucose panel - Venous blood |
| 3259 | vb-veka+el |  |  | 477 | 57 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas and Electrolytes panel - Venous blood |

