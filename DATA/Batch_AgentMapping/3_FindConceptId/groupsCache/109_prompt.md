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
Here is group 109.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,621,630 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 37,100 |
| 648961 | Respiratory pathogens DNA and RNA [Presence] in Respiratory specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.967 | 0 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 53,760 |
| 646572 | Respiratory pathogens DNA and RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.961 | 0 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 38,810 |
| 3017762 | Acid phosphatase tartrate resistant [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.940 | 0 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.937 | 14,810 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 0 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 43,860 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 199,410 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.923 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 21493881 | Respiratory pathogens DNA and RNA [Identifier] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 58,790 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 21493195 | Respiratory pathogens DNA and RNA tested for in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.909 | 3,200 |
| 648718 | Respiratory pathogens DNA and RNA [Identifier] in Respiratory specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.907 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 647900 | Respiratory pathogens DNA and RNA [Identifier] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.904 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.902 | 4,910 |
| 3013894 | Acid phosphatase tartrate resistant [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.902 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3966166 | Staphylococcus aureus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.893 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.891 | 15,420 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 37020998 | Streptococcus pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.885 | 3,990 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 36659989 | Staphylococcus aureus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3014053 | Glucose [Mass/volume] in Blood by Test strip manual | LOINC | TRUE | mg/L | 0.880 | 7,230,540 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.879 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 37020160 | Bordetella pertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 40762249 | Glucose [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.870 | 251,660 |
| 36659735 | Pseudomonas aeruginosa DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 1470022 | Streptococcus pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 36660155 | Escherichia coli DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3011424 | Glucose [Mass/volume] in Blood by Automated test strip | LOINC | TRUE | mg/L | 0.863 | 51,329,370 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.862 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.858 | 3,340 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.853 | 666,060 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.849 | 0 |
| 37020003 | Rhinovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.846 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.844 | 263,600 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.842 | 15,729,290 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.840 | 130,388,900 |
| 40487877 | 24 hour esophageal pH study | SNOMED | TRUE |  | 0.836 | 0 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.834 | 459,470 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.833 | 48,790 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.833 | 0 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.832 | 59,180 |
| 40757376 | Respiratory virus Ag [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.832 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.829 | 8,620 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.828 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.824 | 58,060 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.823 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.822 | 1,801,930 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.816 | 3,902,940 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3027992 | Acid phosphatase [Enzymatic activity/volume] in Blood by Tartrate inhibited | LOINC | TRUE | U/L | 0.805 | 0 |
| 3001197 | Acid phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.798 | 10,700 |
| 3035029 | Prostatic acid phosphatase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.798 | 5,740 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3044990 | Acid phosphatase tartrate resistant [Presence] in Blood | LOINC | TRUE |  | 0.791 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.791 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 4194579 | 24 hour blood pressure | SNOMED | TRUE |  | 0.786 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3027261 | Acid phosphatase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.778 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.766 | 0 |
| 4198875 | Tartrate resistant serum acid phosphatase measurement | SNOMED | TRUE |  | 0.764 | 124,390 |
| 1450301 | Ambulatory blood pressure | SNOMED | TRUE |  | 0.764 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.762 | 0 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.761 | 15,930 |
| 3009383 | Non prostatic acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.761 | 0 |
| 3024581 | Systolic blood pressure 24 hour mean | LOINC | TRUE |  | 0.760 | 0 |
| 1450303 | Average 24 hour blood pressure | SNOMED | TRUE |  | 0.759 | 0 |
| 1988260 | Cardiovascular disease 10Y risk [Likelihood] | LOINC | TRUE |  | 0.758 | 0 |
| 4065263 | Ambulatory blood pressure recording | SNOMED | TRUE |  | 0.753 | 981,970 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.751 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.744 | 0 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.743 | 0 |
| 40758230 | Respiratory syncytial virus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.742 | 2,590 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.740 | 2,326,960 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 36304928 | Liver fibrosis interpretation in Serum Qualitative | LOINC | TRUE |  | 0.723 | 43,080 |
| 4321858 | Esophagus acid reflux test with intraluminal pH electrode | SNOMED | TRUE |  | 0.723 | 6,930 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.709 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.701 | 0 |
| 3037088 | Myocardial ischemia [Interpretation] by EKG | LOINC | TRUE |  | 0.693 | 0 |
| 21492787 | Cardiovascular disease 10Y risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.692 | 1,430 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.686 | 0 |
| 4091267 | Point pH monitoring | SNOMED | TRUE |  | 0.685 | 0 |
| 4064928 | Chronic obstructive pulmonary disease screening | SNOMED | TRUE |  | 0.680 | 42,230 |
| 4049641 | Esophageal manometry | SNOMED | TRUE |  | 0.677 | 28,870 |
| 3009073 | Myocardial ischemia [Interpretation] Narrative by EKG | LOINC | TRUE |  | 0.675 | 0 |
| 40759590 | Cardiac heart disease risk [Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.672 | 447,790 |
| 36032156 | Cardiovascular disease lifetime risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.668 | 0 |
| 4201940 | Coronary heart disease risk | SNOMED | TRUE |  | 0.667 | 63,200 |
| 44808352 | QCancer lung cancer risk | SNOMED | TRUE |  | 0.666 | 0 |
| 3030793 | Esophageal manometry study | LOINC | TRUE |  | 0.662 | 0 |
| 4091268 | pH reflux test | SNOMED | TRUE |  | 0.647 | 0 |
| 4093122 | Period pH monitoring | SNOMED | TRUE |  | 0.646 | 0 |
| 1091995 | Prostate cancer risk [Likelihood] | LOINC | TRUE | 1 | 0.638 | 0 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.635 | 0 |
| 36770053 | Cirrhosis / fibrosis | Cancer Modifier | TRUE |  | 0.634 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.633 | 0 |
| 3050430 | Myocardium Ab pattern [Interpretation] in Serum Narrative | LOINC | TRUE |  | 0.632 | 0 |
| 36305063 | Lung cancer antibody [Interpretation] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.631 | 0 |
| 36031274 | Cardiovascular disease 10Y risk goal based on ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.630 | 0 |
| 36032200 | Hepatotocellular carcinoma risk [Score] GALAD | LOINC | TRUE | 1 | 0.626 | 0 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.622 | 0 |
| 36032381 | Probability of developing hepatocellular carcinoma [Likelihood] | LOINC | TRUE |  | 0.622 | 0 |
| 21494998 | Respiratory assessment [Interpretation] | LOINC | TRUE |  | 0.621 | 0 |
| 759437 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk... (Deprecated) | CPT4 | TRUE |  | 0.620 | 1,660 |
| 3019313 | Myocardium Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.619 | 0 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.618 | 10,600 |
| 37155033 | PLCOm2012 (Prostate, Lung, Colorectal, and Ovarian modified 2012) 6-year lung cancer risk calculator for smokers | SNOMED | TRUE |  | 0.618 | 0 |
| 3964661 | Solitary lung nod malignancy risk [Scale] Qualitative by Calculated.Nodify XL2 | LOINC | TRUE |  | 0.615 | 0 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.614 | 0 |
| 36031264 | Diabetes 8Y risk [Likelihood] Calculation | LOINC | TRUE |  | 0.614 | 0 |
| 36769529 | Fibrosis Score 5-6: Severe Fibrosis or Cirrhosis | Cancer Modifier | TRUE |  | 0.614 | 0 |
| 3965967 | Solitary lung nod malignancy risk [Scale] Qualitative by Calculated.Nodify CDT | LOINC | TRUE |  | 0.612 | 0 |
| 44808252 | QCancer lung cancer risk calculator | SNOMED | TRUE |  | 0.611 | 0 |
| 724763 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk score and ri... | CPT4 | TRUE |  | 0.607 | 0 |
| 1002226 | Nonalcoholic steatohepatitis interpretation in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.605 | 4,050 |
| 1091477 | Lung cancer screening [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.604 | 0 |
| 1001921 | Liver steatosis interpretation in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.601 | 0 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.601 | 0 |
| 36684442 | Chronic Obstructive Pulmonary Disease Assessment Test scale | SNOMED | TRUE |  | 0.595 | 0 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.594 | 0 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.593 | 0 |
| 3030177 | Glucose tolerance [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.590 | 1,220 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.588 | 5,901,020 |
| 1552126 | Hepatology (nonalcoholic fatty liver disease [NAFLD]), semiquantitative evaluation of 28 lipid markers by liquid chromatography with tandem mass spectrometry (LC-MS/MS), serum, reported as at-risk for nonalcoholic steatohepatitis (NASH) or not NASH | CPT4 | TRUE |  | 0.587 | 0 |
| 44786676 | Probability of developing disease assessed [Likelihood] | LOINC | TRUE |  | 0.586 | 0 |
| 1552100 | Oncology (lung cancer), four-probe FISH (3q29, 3p22.1, 10q22.3, 10cen) assay, whole blood, predictive algorithm-generated evaluation reported as decreased or increased risk for lung cancer | CPT4 | TRUE |  | 0.586 | 0 |
| 3048228 | Prostate cancer risk [Likelihood] by Estimated | LOINC | TRUE |  | 0.586 | 19,080 |
| 3002083 | Esophagoscopy study | LOINC | TRUE |  | 0.585 | 0 |
| 3007090 | Glucose tolerance [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.585 | 4,730 |
| 4152671 | Hemoglobin A1C - diabetic control interpretation | SNOMED | TRUE |  | 0.575 | 0 |
| 3032988 | Glucose tolerance [Interpretation] in Serum or Plasma Narrative--post 100 g glucose PO | LOINC | TRUE |  | 0.574 | 2,030 |
| 3032451 | Glucose tolerance [Interpretation] in Serum or Plasma Narrative--post 75 g glucose PO | LOINC | TRUE |  | 0.574 | 0 |
| 4236249 | Stress echocardiography test interpretation | SNOMED | TRUE |  | 0.573 | 0 |
| 3965464 | SMA residual risk [Interpretation] in Blood by Molecular genetics method Narrative | LOINC | TRUE |  | 0.573 | 0 |
| 3035542 | Esophagoscopy Study observation | LOINC | TRUE |  | 0.571 | 0 |
| 3046992 | HLA-DQ2 and HLA-DQ8 [Interpretation] | LOINC | TRUE |  | 0.571 | 1,750 |
| 40488922 | Revised cardiac risk index | SNOMED | TRUE |  | 0.565 | 0 |
| 4158471 | Respiratory function interpretation | SNOMED | TRUE |  | 0.562 | 0 |
| 44811212 | QDiabetes risk calculator | SNOMED | TRUE |  | 0.561 | 0 |
| 21494480 | Alcohol intake panel | LOINC | TRUE |  | 0.555 | 0 |
| 21490588 | Esophageal temperature | LOINC | TRUE |  | 0.554 | 6,600,210 |
| 40482942 | Clinical chronic obstructive pulmonary disease questionnaire | SNOMED | TRUE |  | 0.552 | 0 |
| 43021671 | Chronic respiratory disease questionnaire observable | SNOMED | TRUE |  | 0.533 | 0 |
| 608513 | QCovid risk calculator COVID associated death relative risk score | SNOMED | TRUE |  | 0.529 | 0 |
| 43527958 | Endocrinology (type 2 diabetes), biochemical assays of seven analytes (glucose, HbA1c, insulin, hs-CRP, adiponectin, ferritin, interleukin 2-receptor alpha), utilizing serum or plasma, algorithm reporting a risk score | CPT4 | TRUE |  | 0.529 | 0 |
| 4250005 | Forced expiratory volume 1 (FEV1)/ forced vital capacity (FVC) ratio after bronchodilator | SNOMED | TRUE |  | 0.527 | 0 |
| 36685447 | GOLD (Global Initiative for Chronic Obstructive Lung Disease) 2017 ABCD assessment tool | SNOMED | TRUE |  | 0.527 | 0 |
| 1077524 | Self-reported Chronic Respiratory Questionnaire dyspnoea subscale mean score | SNOMED | TRUE |  | 0.527 | 0 |
| 36685449 | GOLD (Global Initiative for Chronic Obstructive Lung Disease) 2017 spirometric grade | SNOMED | TRUE |  | 0.526 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4918 | -respiratorisetmikrobit,nukleiinihappo |  |  | 958 | 737 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory pathogens DNA and RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 4919 | -respiratorisetviruksetjabakteerit,nukleiinihappo |  |  | 785 | 528 | 100% | name | 100 |  |  |  | POS 26%, NEG 66% |  |  |  |  | Respiratory viral and bacterial pathogens [Presence] in Respiratory specimen by NAA with probe detection |
| 4920 | -respiratoristenmikrobientutkimus |  |  | 1236 | 903 | 100% | name | 100 |  |  | A[157] |  |  |  |  |  | Respiratory pathogens [Presence] in Respiratory specimen |
| 4921 | -rvirag |  |  | 3038 | 2142 | 100% | name | 100 |  |  | N[434] | NEG 1% | -Respiratoristen virusten antigeeni |  |  |  | Respiratory virus Ag [Presence] in Respiratory specimen |
| 4922 | alkoholimaksasairausriski |  |  | 19120 | 17703 | 100% | name | 100 |  |  | N[5713];A[83] |  |  |  |  |  | Alcoholic liver disease risk [Interpretation] |
| 4923 | alkoholimaksasairausriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[3723];A[251] |  |  |  |  |  | Alcoholic liver disease relative risk [Interpretation] |
| 4924 | b-glukoosi,hoitoyksikönvieritesti,kokoveri |  |  | 2421 | 1489 | 100% | name+values | 0.29 | [5.6, 6.1, 6.7, 7.3, 7.9, 8.7, 9.7, 11, 13.3] |  |  |  |  |  | Blood |  | Glucose [Moles/volume] in Blood by Test strip |
| 4925 | b-kreatiniini,hoitoyksikönvieritesti,veri |  |  | 1015 | 561 | 100% | name+values | 0.3 | [63, 71, 78, 84, 92, 103, 114, 132, 172] |  |  |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 4926 | crp-pitoisuus,hoitoyksikkömittaavieritestilaitteella | mg/l | mg/l | 1055 | 353 | 80% | name+unit+values | 0 | [2.5, 5, 9, 14, 21, 30, 45, 67, 104] |  | A[404] |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 4927 | esozpa |  |  | 838 | 760 | 100% | name | 100 |  |  |  |  | Esofaguksen pH:n ja impedanssin pitkäaikaisrekisteröinti |  |  |  | Esophageal pH and impedance 24 hour monitoring |
| 4928 | fs-rf | iu/ml | iu/ml | 1088 | 966 | 21% | name+unit+values | 0 | [7, 9, 10, 12, 15, 18, 25.2, 41, 107.9] | AF[0,14] AM[,14] | A[527];H[41] |  |  | Reumafaktori, määritys | Fasting serum |  | Rheumatoid factor [Units/volume] in Serum --fasting |
| 4929 | fs-rf |  |  | 3875 | 3364 | 77% | name+values | 91.02 | [6, 7, 8, 9, 9, 10, 12, 17, 29] | AF[,14] AM[,14] MF[,14] MM[,14] | A[88] | BELOW 90% |  | Reumafaktori, määritys | Fasting serum |  | Rheumatoid factor [Units/volume] in Serum --fasting |
| 4930 | kalium,hoitoyksikönvieritesti,veri | mmol/l | mmol/l | 1314 | 778 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4.1, 4.2, 4.3, 4.5, 4.7] | AF[3.3,4.8] AM[3.3,4.8] | N[147];L[11];H[8] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 4931 | keuhkoahtaumatautiriski(tupakoivilla) |  |  | 19123 | 17704 | 100% | name | 100 |  |  | A[5798] |  |  |  |  |  | Chronic obstructive pulmonary disease risk [Interpretation] |
| 4932 | keuhkoahtaumatautiriski(tupakoivilla),vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | A[3974] |  |  |  |  |  | Chronic obstructive pulmonary disease relative risk [Interpretation] |
| 4933 | keuhkosyöpäriski(tupakoivilla) |  |  | 19123 | 17704 | 100% | name | 100 |  |  | A[5797] |  |  |  |  |  | Lung cancer risk [Interpretation] |
| 4934 | keuhkosyöpäriski(tupakoivilla),vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | A[3974] |  |  |  |  |  | Lung cancer relative risk [Interpretation] |
| 4935 | maksanfibroosijakirroosiriski |  |  | 18613 | 17271 | 100% | name | 100 |  |  | N[4331];A[1466] |  |  |  |  |  | Liver fibrosis and cirrhosis risk [Interpretation] |
| 4936 | natrium,hoitoyksikönvieritesti,veri | mmol/l | mmol/l | 1315 | 778 | 100% | name+unit+values | 0.08 | [132, 135, 137, 138, 139, 140, 141, 142, 143] | AF[137,144] AM[137,144] | N[113];L[49] |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 4937 | p-reumafaktori | iu/ml | iu/ml | 1616 | 1459 | 29% | name+unit+values | 0 | [5, 6, 8, 10, 10.8, 12.1, 15, 22, 47.4] | AF[0,14] AM[0,14] | N[853];A[385];H[128] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4938 | p-reumafaktori |  |  | 3823 | 3355 | 69% | name | 99.48 |  | AF[0,14] AM[0,14] | N[3206];H[7] | BELOW 76% |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4939 | p-reumafaktori,määritys | iu/ml | iu/ml | 696 | 641 | 28% | name+unit+values | 0 | [6, 10, 11, 12, 13, 14, 16, 23, 50] | AF[0,15] AM[0,15] | N[307];A[228];H[7] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4940 | p-reumafaktori,määritys |  |  | 1763 | 1613 | 72% | name | 96.65 |  | AF[0,14] AM[0,14] | N[1397];A[33] | BELOW 85% |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4941 | p-reumafaktori,rf |  |  | 615 | 555 | 58% | name | 100 |  | AF[0,14] AM[0,14] |  |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4942 | p-rf | iu/ml | iu/ml | 18603 | 15479 | 31% | name+unit+values | 4.26 | [6, 8, 10, 11.2, 13.4, 17, 24, 43, 99] | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[3500];A[5095];H[3276] |  | P -Reumafaktori, määritys |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4943 | p-rf | u/ml | u/ml | 823 | 727 | 1% | name+unit+values | 0 | [10, 11, 13, 15, 20, 27, 42, 75, 145] | AF[,14] AM[,14] | N[42];A[513] |  | P -Reumafaktori, määritys |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4944 | p-rf |  |  | 40266 | 33643 | 67% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[9928];A[46];H[22] | ABOVE <1%, BELOW 99% | P -Reumafaktori, määritys |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 4945 | rasvamaksatautiriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[2123];A[1851] |  |  |  |  |  | Fatty liver disease relative risk [Interpretation] |
| 4946 | rasvapaketti(6027fp-lipidit) |  |  | 1291 | 934 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lipid panel - Serum or Plasma --fasting |
| 4947 | rasvapaketti(fp-lipidit) |  |  | 1715 | 1226 | 100% | name | 100 |  |  | N[1715] |  |  |  |  |  | Lipid panel - Serum or Plasma --fasting |
| 4948 | rasvapaketti(lipidit) |  |  | 1205 | 979 | 99% | name | 100 |  |  | N[1205] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 4949 | rasvapaketti,seuranta |  |  | 4111 | 2991 | 100% | name | 100 |  |  | N[2190] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 4950 | respiratorisetbakteerit,nukl |  |  | 510 | 416 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory bacteria DNA [Presence] in Respiratory specimen by NAA with probe detection |
| 4951 | respiratorisetmikrobit,nukleiinihappo(kval) |  |  | 802 | 672 | 100% | name | 100 |  |  | A[34] | POS 1%, NEG <1% |  |  |  |  | Respiratory pathogens DNA and RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 4952 | rr-pa |  |  | 1631 | 1529 | 100% | name | 100 |  |  | N[144] |  | Verenpaine, pitkäaikaisrekisteröinti (24 h) |  |  | Long-term / prolonged | Blood pressure 24 hour ambulatory panel |
| 4953 | s-hfostr | u/l | u/l | 948 | 352 | 97% | name+unit+values | 0.11 | [1.48, 1.7, 1.9, 2.1, 2.3, 2.51, 2.9, 3.4, 4.2] |  | N[148];A[24];L[10];H[25] |  | S -Hapan fosfataasi, tartraattiresistentti 5b |  | Serum |  | Acid phosphatase.tartrate resistant 5b [Enzymatic activity/volume] in Serum |
| 4954 | s-rf | iu/ml | iu/ml | 12892 | 11581 | 28% | name+unit+values | 0 | [7, 8.8, 9.6, 10.3, 11, 12, 14, 21, 52.8] | AF[0,14] AM[0,14] MF[0,14] MM[,14] | N[2060];A[1259];H[2112] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 4955 | s-rf | kiu/l | kiu/l | 6015 | 5299 | 13% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 34] | AF[,14] AM[,14] MF[,14] | N[724];A[1076];H[243] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 4956 | s-rf |  |  | 26737 | 23619 | 58% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[8175];A[61] | ABOVE <1%, BELOW 95% | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum |
| 4957 | sydän-javerisuonitautiriski |  |  | 19072 | 17664 | 100% | name | 100 |  |  | N[4047];A[1750] |  |  |  |  |  | Cardiovascular disease risk [Interpretation] |
| 4958 | sydän-javerisuonitautiriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[2274];A[1700] |  |  |  |  |  | Cardiovascular disease relative risk [Interpretation] |
| 4959 | sydäninfarktiriski |  |  | 19136 | 17713 | 100% | name | 100 |  |  | N[4806];A[997] |  |  |  |  |  | Myocardial infarction risk [Interpretation] |
| 4960 | sydäninfarktiriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[2325];A[1649] |  |  |  |  |  | Myocardial infarction relative risk [Interpretation] |
| 4961 | tyypin2diabetesriski |  |  | 19123 | 17704 | 100% | name | 100 |  |  | N[4119];A[1678] |  |  |  |  |  | Type 2 diabetes mellitus risk [Interpretation] |
| 4962 | tyypin2diabetesriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[1885];A[2089] |  |  |  |  |  | Type 2 diabetes mellitus relative risk [Interpretation] |

