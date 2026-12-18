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
Here is group 26.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 36714577 | Fibrosis-4 index | SNOMED | TRUE |  | 1.000 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.972 | 3,649,880 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.956 | 2,410 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 3,940 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.947 | 26,150 |
| 40761545 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.946 | 151,950 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 52,460 |
| 3022008 | Streptococcus agalactiae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.943 | 46,680 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,380 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 2,160 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.937 | 1,760,430 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.928 | 17,080 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.926 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 1,550 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 13,580 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.907 | 358,790 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.905 | 176,770 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.905 | 196,250 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.904 | 0 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.903 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.902 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 1988124 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Computer assisted method | LOINC | TRUE |  | 0.896 | 0 |
| 3044928 | Microscopic observation [Identifier] in Specimen by Electron microscopy | LOINC | TRUE |  | 0.893 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.890 | 10,540 |
| 37173023 | D-dimer mass concentration in plasma expressed in FEU (fibrinogen equivalent units) | SNOMED | TRUE |  | 0.888 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 40,630 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 224,890 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.886 | 175,490 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.879 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.879 | 0 |
| 3003868 | Streptococcus agalactiae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.878 | 3,100 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.875 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3003155 | Microscopic observation [Identifier] in Specimen by Dark field examination | LOINC | TRUE |  | 0.874 | 0 |
| 46285889 | Plasma D-dimer (D-E-D) expressed in FEU (fibrinogen equivalent units) | SNOMED | TRUE |  | 0.873 | 0 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.872 | 107,300,520 |
| 3002638 | Streptococcus agalactiae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.871 | 182,970 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.869 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.869 | 0 |
| 3020066 | Coagulation factor XIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.868 | 5,040 |
| 37208754 | Fibrinogen mass concentration in plasma | SNOMED | TRUE |  | 0.868 | 0 |
| 3037320 | Microscopic observation [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.867 | 8,890 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.865 | 0 |
| 3018042 | Microscopic observation [Identifier] in Specimen by Wright Giemsa stain | LOINC | TRUE |  | 0.864 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.864 | 0 |
| 3043133 | Erythrocytes.dysmorphic [#/volume] in Urine by Light microscopy | LOINC | TRUE | 10*6/L | 0.863 | 63,330 |
| 3038315 | Erythrocytes.dysmorphic/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.862 | 94,110 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.860 | 0 |
| 3013178 | Coagulation factor XIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.859 | 0 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.859 | 1,060 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.859 | 10,082,680 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.856 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.855 | 134,970 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 1091604 | Streptococcus agalactiae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.852 | 0 |
| 3022380 | Streptococcus agalactiae Ag [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.851 | 8,740 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.849 | 228,960 |
| 3052074 | Coagulation factor VIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.849 | 2,770 |
| 723476 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.848 | 321,360 |
| 3034309 | Streptococcus agalactiae Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.845 | 14,530 |
| 1616312 | Fibrinogen [Mass/volume] in Blood by calculation | LOINC | TRUE | mg/L | 0.843 | 3,430,800 |
| 1988796 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Computer assisted method | LOINC | TRUE |  | 0.842 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.841 | 0 |
| 3024402 | Coagulation factor VII+Acarboxy Ag activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.839 | 0 |
| 1469950 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Bovine factor X substrate + Chromogenic | LOINC | TRUE | % | 0.837 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.834 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.833 | 116,475,150 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.833 | 124,890 |
| 3006109 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.833 | 44,230 |
| 3027408 | Cryofibrinogen [Mass/volume] in Blood | LOINC | TRUE |  | 0.833 | 2,690 |
| 1988449 | Erythrocytes.dysmorphic/Erythrocytes in Urine by Automated count | LOINC | TRUE | % | 0.832 | 0 |
| 3048882 | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.831 | 313,510 |
| 1617634 | SARS-CoV-2 (COVID-19) Ab [Presence] in Saliva (oral fluid) by Rapid immunoassay | LOINC | TRUE |  | 0.830 | 0 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.830 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.830 | 127,870 |
| 3004313 | Fibronectin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.830 | 6,310 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 16,821,960 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.829 | 1,340 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3031750 | Smear morphology panel - Blood | LOINC | TRUE |  | 0.827 | 65,850 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.827 | 0 |
| 715272 | SARS-CoV-2 (COVID-19) N gene [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.825 | 38,660 |
| 37174166 | Coagulation factor XIII arbitrary concentration in plasma | SNOMED | TRUE |  | 0.823 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.823 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.821 | 42,890 |
| 36304167 | Respiratory pathogens panel - Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.820 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.819 | 7,649,810 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.816 | 242,730 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.816 | 10,350 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.809 | 7,810 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.805 | 3,919,530 |
| 42869631 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.799 | 0 |
| 3052964 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation.derived | LOINC | TRUE | g/L | 0.797 | 243,480 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.796 | 66,690 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.795 | 765,260 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.794 | 5,787,200 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.781 | 0 |
| 3048264 | Fibrosis score | LOINC | TRUE | 1 | 0.779 | 181,520 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.778 | 684,850 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.777 | 0 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.776 | 0 |
| 40485063 | Detection of factor V Leiden mutation and prothrombin G20210A mutation | SNOMED | TRUE |  | 0.775 | 0 |
| 37174108 | Fibrinogen mass concentration in plasma by Clauss technique | SNOMED | TRUE |  | 0.775 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.774 | 58,160 |
| 3038980 | VWF gene.p.Thr791Met [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.769 | 0 |
| 43055134 | VKORC1 gene c.1173C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.769 | 0 |
| 42869627 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.768 | 0 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.763 | 212,050 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.762 | 10,600 |
| 36203349 | Presumptive Rh [Type] in Saliva (oral fluid) by Molecular genetics method | LOINC | TRUE |  | 0.762 | 0 |
| 40761509 | Erythrocyte morphology panel - Blood | LOINC | TRUE |  | 0.760 | 87,200 |
| 40761507 | Platelet morphology panel - Blood | LOINC | TRUE |  | 0.758 | 1,420 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.758 | 3,040 |
| 3030784 | F13A1 gene p.Val34Leu [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.756 | 0 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.755 | 0 |
| 3033744 | RHD and RHCE gene alleles [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.749 | 0 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 0.744 | 3,594,510 |
| 40758373 | HPFH-6 gene [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 1761572 | NUDT15 gene c.52G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.742 | 0 |
| 3034603 | RHD gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.742 | 0 |
| 42742303 | F5 (coagulation factor V) (eg, hereditary hypercoagulability) gene analysis, Leiden variant | CPT4 | TRUE |  | 0.741 | 1,603,720 |
| 745526 | Red blood cell antigen (fetal RhD gene analysis), next-generation sequencing of circulating cell-free DNA (cfDNA) of blood in pregnant individuals known to be RhD negative, reported as positive or negative | CPT4 | TRUE |  | 0.740 | 0 |
| 745568 | Red blood cell antigen (fetal rhd), pcr analysis of exon 4 of rhd gene and housekeeping control gene gapdh from whole blood in pregnant individuals at 10+ weeks gestation known to be rhd negative, reported as fetal rhd status (Deprecated) | CPT4 | TRUE |  | 0.740 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.739 | 33,030 |
| 3034569 | GBA gene p.Leu444Pro [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.738 | 0 |
| 3040586 | VWF gene.p.Arg854Gln [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.736 | 0 |
| 3037640 | RHD gene allele [Genotype] in Amniotic fluid by Molecular genetics method Nominal | LOINC | TRUE |  | 0.736 | 0 |
| 1092115 | Hereditary thrombosis disorders multigene analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.736 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.734 | 0 |
| 645983 | Clonal frequency in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.728 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 3037088 | Myocardial ischemia [Interpretation] by EKG | LOINC | TRUE |  | 0.723 | 0 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.721 | 0 |
| 46236730 | Fetal RhD antigen in Plasma cell-free DNA by MS.MALDI-TOF | LOINC | TRUE |  | 0.716 | 0 |
| 40767142 | KIR3DP1 gene full variant [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.715 | 0 |
| 37020923 | C Ag inferred phenotype [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.708 | 0 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.695 | 0 |
| 3009073 | Myocardial ischemia [Interpretation] Narrative by EKG | LOINC | TRUE |  | 0.692 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.691 | 1,518,890 |
| 3024126 | Macrophages/Leukocytes in Body fluid | LOINC | TRUE | % | 0.683 | 11,380 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.677 | 0 |
| 4229709 | Cardiac tissue perfusion status | SNOMED | TRUE |  | 0.676 | 0 |
| 4077498 | Leukocytes in urine | SNOMED | TRUE |  | 0.675 | 37,480 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.671 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.668 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.668 | 72,776,170 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.666 | 5,250 |
| 3010636 | Monocytes+Macrophages/Leukocytes in Specimen | LOINC | TRUE | % | 0.664 | 0 |
| 3012782 | Monocytes+Macrophages [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.661 | 0 |
| 3040478 | Histiocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.661 | 0 |
| 4236249 | Stress echocardiography test interpretation | SNOMED | TRUE |  | 0.660 | 0 |
| 3042247 | Macrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.660 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 3019313 | Myocardium Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.651 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.650 | 20,870 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.649 | 0 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.648 | 0 |
| 3050430 | Myocardium Ab pattern [Interpretation] in Serum Narrative | LOINC | TRUE |  | 0.646 | 0 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.644 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.642 | 2,600 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 37020111 | FLT3 gene internal tandem duplication/Normal [Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.636 | 0 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.633 | 7,310 |
| 43055275 | NPM1 gene c.960insCATG transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.633 | 0 |
| 3005476 | t(9;11)(p22;q23)(MLLT3,MLL) cells/Cells.total in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.633 | 0 |
| 43054950 | t(8;21)(q22;q22.3)(RUNX1T1,RUNX1) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.631 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 43055188 | t(12;21)(p13;q22.3)(ETV6,RUNX1) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.628 | 0 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 42528821 | Cardiac summed score panel Myocardium SPECT | LOINC | TRUE |  | 0.623 | 0 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.617 | 3,956,220 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.596 | 92,593,680 |
| 42528679 | Transient ischemic dilation Left ventricle SPECT | LOINC | TRUE |  | 0.595 | 0 |
| 42528813 | Phase entropy [Score] Left ventricle SPECT --resting | LOINC | TRUE |  | 0.594 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.590 | 34,900 |
| 21491379 | Acenocoumarol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.588 | 0 |
| 3034698 | Nitrate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.571 | 7,019,740 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1152 | -coinrsv |  |  | 2659 | 2138 | 100% | name | 100 |  |  | N[65] |  |  |  |  |  | SARS-CoV-2 (COVID-19) and Influenza virus A and B and Respiratory syncytial virus RNA panel - Respiratory specimen by NAA with probe detection |
| 1153 | -mikrx |  |  | 1664 | 908 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Light microscopy |
| 1154 | b-d-dimer | mg/l | mg/l | 538 | 423 | 92% | name+unit+values | 0 | [0.16, 0.2, 0.24, 0.3, 0.35, 0.48, 0.64, 0.89, 1.67] | AF[,0.5] AM[,0.5] | N[18];A[180];H[20] |  |  |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 1155 | b-difmorf |  |  | 650 | 274 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Differential and Morphology panel - Blood |
| 1156 | b-fiddp | mg/l | mg/l | 777 | 704 | 86% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 1] |  | H[151] |  |  |  | Blood |  | Fibrin D-dimer FEU [Mass/volume] in Blood |
| 1157 | b-fvfii-d |  |  | 765 | 704 | 94% | name | 100 |  |  | N[8] | POS 9%, NEG 71% |  |  | Blood | DNA test | Coagulation factor V Leiden and Prothrombin G20210A [Presence] in Blood by Molecular genetics method |
| 1158 | b-inrvieri |  |  | 978 | 41 | 100% | name | 0.31 |  |  |  |  |  |  | Blood |  | INR in Blood |
| 1159 | b-mkimer |  |  | 948 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chimerism [Ratio] in Blood by Molecular genetics method |
| 1160 | b-sikiörh |  |  | 6215 | 4009 | 100% | name | 100 |  |  | N[685];A[717] | POS 60%, NEG 31% |  |  | Blood |  | Fetal RhD [Presence] in Blood by Molecular genetics method |
| 1161 | cp-inr-hy |  |  | 913 | 108 | 100% | name+values | 0 | [1.7, 1.9, 2.1, 2.3, 2.4, 2.5, 2.7, 2.9, 3.5] |  |  |  |  |  |  |  | INR in Capillary blood |
| 1162 | cp-inr-vt |  |  | 1897 | 237 | 100% | name+values | 0.21 | [1.6, 1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 3, 3.4] |  |  |  |  | Tromboplastiiniaika, vieritutkimus |  |  | INR in Capillary blood |
| 1163 | crp-vieri |  |  | 1762 | 505 | 100% | name+values | 35.58 | [6, 8, 10, 15, 21, 30, 42, 64, 103] | AF[0,10] | N[955];H[807] | ABOVE <1%, BELOW 35% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1164 | crpvieri | mg/l | mg/l | 4902 | 2452 | 61% | name+unit+values | 0 | [4, 6, 10, 14, 20, 28, 42, 62, 94] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1165 | crpvieri |  |  | 3096 | 1956 | 39% | name+values | 82.27 | [1.3, 1.7, 2.3, 3.1, 4.1, 5.4, 7.2, 9, 24] |  |  | ABOVE 3%, BELOW 79% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1166 | crpvieritesti | mg/l | mg/l | 1671 | 1089 | 63% | name+unit+values | 0 | [2.2, 5.4, 9, 13, 21, 30, 44, 65, 96] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1167 | crpvieritesti |  |  | 993 | 794 | 37% | name+values | 48.04 | [1.3, 1.8, 2.7, 3.9, 5.5, 7.2, 11, 22, 49] |  | A[130] | ABOVE 3%, BELOW 45% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1168 | cv19infrs |  |  | 7934 | 4299 | 100% | name | 100 |  |  |  | NEG 2% |  |  |  |  | SARS-CoV-2 (COVID-19) and Influenza virus A and B and Respiratory syncytial virus RNA panel - Respiratory specimen by NAA with probe detection |
| 1169 | cv19vieri |  |  | 1789 | 1281 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 1170 | hba1cvieri | mmol/mol | mmol/mol | 593 | 293 | 46% | name+unit+values | 0 | [38, 42, 44, 47, 50, 54, 59, 64, 72] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Moles/mole] in Blood |
| 1171 | hbvieri | g/l | g/l | 1634 | 1035 | 98% | name+unit+values | 0.06 | [96, 106, 114, 120, 125, 130, 135, 141, 149] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1172 | inr-vieri |  |  | 8661 | 209 | 100% | name+values | 0.31 | [1.8, 2, 2.2, 2.3, 2.4, 2.6, 2.8, 3, 3.4] | AF[0.8,3.5] AM[0.8,3.5] | N[7305];L[21];H[513] |  |  |  |  |  | INR in Blood |
| 1173 | inrvieri | inr | inr | 1325 | 69 | 96% | name+unit+values | 0.08 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.3] |  |  |  |  |  |  |  | INR in Blood |
| 1174 | np-pinfrsv |  |  | 4505 | 3272 | 100% | name | 100 |  |  | A[515] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus Ag panel - Nasopharynx by Rapid immunoassay |
| 1175 | np-pkorsi |  |  | 11509 | 7315 | 100% | name | 100 |  |  | A[1483] |  |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Nasopharynx by Rapid immunoassay |
| 1176 | p-fibr. | g/l | g/l | 813 | 745 | 95% | name+unit+values | 0 | [2.1, 2.4, 2.7, 2.9, 3.2, 3.4, 3.7, 4.2, 5] | AF[2,4] | N[217];A[131];L[24];H[75] |  |  |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 1177 | p-fidd-lb | mg/l | mg/l | 808 | 613 | 93% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 1, 1.7] |  | A[305] |  |  |  | Plasma |  | Fibrin D-dimer FEU [Mass/volume] in Plasma |
| 1178 | p-fviii. | % | % | 28772 | 11058 | 93% | name+unit+values | 0 | [100, 128, 149, 171, 193, 217, 246, 283, 344] | AF[60,160] AM[60,160] MF[60,160] MM[60,160] | N[3856];A[9842];L[238];H[9486] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Plasma |
| 1179 | p-fviii. |  |  | 2054 | 1133 | 7% | name+values | 76.24 | [102, 122, 137, 154, 170, 188, 206, 229, 275] | AF[60,160] AM[60,160] MF[60,160] | N[575];A[195];L[6];H[342] | ABOVE 10%, BELOW <1% |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Plasma |
| 1180 | p-fxiii. | % | % | 814 | 746 | 97% | name+unit+values | 0 | [69, 81, 90, 100, 110, 120, 130, 139, 147] | AF[76,156] | N[250];A[88];L[44];H[17] |  |  |  | Plasma |  | Coagulation factor XIII activity actual/normal in Plasma |
| 1181 | pt-fib-4 |  |  | 12780 | 9829 | 100% | name+values | 2.62 | [0.55, 0.75, 0.91, 1.06, 1.21, 1.39, 1.6, 1.9, 2.38] | AF[,2.67] AM[,2.67] | N[5297];A[256];H[426] |  |  |  | Patient |  | Fibrosis-4 index |
| 1182 | pt-sydperq |  |  | 923 | 907 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Myocardial perfusion [Interpretation] |
| 1183 | strbvieri |  |  | 511 | 404 | 100% | name | 100 |  |  | A[28] | NEG 82% |  |  |  |  | Streptococcus agalactiae [Presence] in Specimen |
| 1184 | u-makrof. |  |  | 1958 | 577 | 91% | name | 100 |  |  | N[1958] |  |  |  | Urine |  | Macrophages in Urine |
| 1185 | u-morf-o |  |  | 561 | 62 | 100% | name | 100 |  |  | N[477] | NEG 98% |  |  | Urine | Qualitative test (also semi-quantitative) | Erythrocytes.dysmorphic [Presence] in Urine |

