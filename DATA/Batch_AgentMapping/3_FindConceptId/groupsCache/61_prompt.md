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
Here is group 61.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3009008 | Bacteria identified in Burn by Culture | LOINC | TRUE |  | 1.000 | 0 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,584,440 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3004716 | Salmonella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 1,086,600 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 3008486 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 1,747,240 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 0.983 | 3,660 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.951 | 1,465,220 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 3008598 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.949 | 29,415,200 |
| 3014620 | Thyroxine (T4) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.948 | 16,320 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.943 | 68,020 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.937 | 547,870 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 42529232 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 36304115 | Bacteria identified in Burn by Aerobe culture | LOINC | TRUE |  | 0.933 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.932 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 3025073 | Bacteria # 2 identified in Burn by Culture | LOINC | TRUE |  | 0.930 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.929 | 0 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.928 | 44,330 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.922 | 0 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 278,560 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 3025913 | Bacteria # 3 identified in Burn by Culture | LOINC | TRUE |  | 0.919 | 0 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.918 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.917 | 0 |
| 3012147 | Bacteria # 4 identified in Burn by Culture | LOINC | TRUE |  | 0.916 | 0 |
| 36304976 | Bacteria identified in Burn by Anaerobe culture | LOINC | TRUE |  | 0.915 | 0 |
| 3006293 | Bacteria # 5 identified in Burn by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 1,001,130 |
| 3022042 | Bacteria # 6 identified in Burn by Culture | LOINC | TRUE |  | 0.907 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.900 | 5,977,360 |
| 3026989 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.900 | 153,240 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.899 | 0 |
| 1761558 | Vancomycin resistant enterococcus [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.899 | 0 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.898 | 3,370,090 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.897 | 5,460 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.896 | 0 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.896 | 0 |
| 646156 | Thyroxine (T4) free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.895 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.894 | 0 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.894 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.894 | 0 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 149,390 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 66,300 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.889 | 1,363,370 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 1259916 | Salmonella and Shigella and Campylobacter and E. coli sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 686,690 |
| 42868691 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma by Dialysis | LOINC | TRUE | pmol/L | 0.887 | 0 |
| 3032530 | Salmonella and Shigella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.886 | 0 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.885 | 14,704,950 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.885 | 32,580 |
| 40762243 | Vancomycin resistant enterococcus [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 40761932 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.882 | 0 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.882 | 1,178,870 |
| 42529233 | Thyroxine (T4) free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.881 | 502,830 |
| 42529231 | Thyroxine (T4) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.880 | 0 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.878 | 0 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.877 | 0 |
| 3016800 | Salmonella sp identified in Egg by Organism specific culture | LOINC | TRUE |  | 0.876 | 0 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3017339 | Salmonella sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.872 | 0 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.872 | 0 |
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.871 | 30,284,470 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.869 | 24,690 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.868 | 16,821,960 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 1259619 | Campylobacter and Salmonella and Shigella and Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.865 | 0 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.864 | 101,230 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.861 | 3,361,380 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 1,258,310 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.856 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.856 | 754,360 |
| 3042274 | Mycobacterium bovis tuberculin stimulated gamma interferon-Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 0 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 935,450 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 15,930 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.853 | 127,870 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.853 | 232,970 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.852 | 0 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.852 | 1,460,670 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.852 | 96,860 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 36031213 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.850 | 0 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.848 | 644,840 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.847 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.847 | 17,080 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.845 | 3,880,820 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 723465 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 0 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.839 | 0 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.839 | 404,140 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.838 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 3036814 | Helicobacter pylori [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.834 | 22,400 |
| 3003714 | Bacteria identified in Wound by Culture | LOINC | TRUE |  | 0.834 | 1,260,350 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.834 | 41,320 |
| 36306097 | Fungus identified in Burn by Culture | LOINC | TRUE |  | 0.832 | 0 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.831 | 5,200 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.830 | 7,350 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.830 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.829 | 0 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.825 | 0 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.825 | 3,283,860 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.821 | 0 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.814 | 163,440 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 275,340 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.814 | 0 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.811 | 114,250 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.810 | 67,010 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 4304958 | Vancomycin resistant Enterococcus culture | SNOMED | TRUE |  | 0.803 | 0 |
| 4328024 | Vancomycin resistant Enterococcus isolated by culture | SNOMED | TRUE |  | 0.802 | 0 |
| 4193585 | Peak expiratory flow rate before bronchodilation | SNOMED | TRUE |  | 0.800 | 646,890 |
| 4015191 | Sputum culture for mycobacterium | SNOMED | TRUE |  | 0.796 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.795 | 0 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.794 | 0 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.793 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.791 | 28,990,570 |
| 3001226 | Respiratory syncytial virus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.791 | 6,820 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.790 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.786 | 682,320 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.784 | 0 |
| 37021170 | Staphylococcus aureus DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.783 | 3,190 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.775 | 2,250 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.775 | 196,250 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.772 | 0 |
| 46235561 | Vancomycin resistance vanD gene [Presence] by Molecular method | LOINC | TRUE |  | 0.770 | 0 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.769 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.769 | 0 |
| 43055052 | Vancomycin resistance vanB gene [Presence] by Molecular method | LOINC | TRUE |  | 0.768 | 1,260 |
| 4047151 | Beta-hemolytic Streptococcus culture | SNOMED | TRUE |  | 0.767 | 25,440 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.766 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.766 | 0 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 3049841 | Bordetella pertussis [Presence] in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.762 | 63,730 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 4015189 | Microbial culture of sputum | SNOMED | TRUE |  | 0.753 | 8,660 |
| 21492788 | Serial sputum smears for diagnosing pulmonary tuberculosis panel - by Acid fast stain | LOINC | TRUE |  | 0.752 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.752 | 0 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.748 | 0 |
| 4264337 | Mycobacteria culture | SNOMED | TRUE |  | 0.743 | 451,430 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 648549 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.738 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.733 | 0 |
| 648844 | B-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.732 | 0 |
| 36659890 | Mycobacterial identification panel - Specimen by Molecular genetics method | LOINC | TRUE |  | 0.731 | 0 |
| 4231942 | Mycobacterium tuberculosis culture | SNOMED | TRUE |  | 0.715 | 78,690 |
| 4270018 | Mycobacteria microscopy, culture and sensitivities | SNOMED | TRUE |  | 0.714 | 0 |
| 1175890 | Mycobacterium preliminary growth [Presence] in Sputum by Organism specific culture | LOINC | TRUE |  | 0.713 | 0 |
| 3027544 | Mycobacterium sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.711 | 513,680 |
| 3037952 | Mycoplasma sp and Ureaplasma sp panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.709 | 0 |
| 4039896 | Sputum smear examination | SNOMED | TRUE |  | 0.706 | 0 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.700 | 162,980 |
| 44792847 | Tuberculosis culture | SNOMED | TRUE |  | 0.697 | 0 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.694 | 2,450 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.689 | 0 |
| 4090318 | kt/V - iteration | SNOMED | TRUE |  | 0.617 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.600 | 0 |
| 4166597 | Renal index | SNOMED | TRUE |  | 0.591 | 0 |
| 36304044 | Isotopic Tubular extraction rate/1.73 sq M [Volume Rate/Area] in Serum or Blood | LOINC | TRUE | mL/min | 0.591 | 0 |
| 40757510 | Cystatin C/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.584 | 0 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.584 | 20,650 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2829 | -palovvi |  |  | 715 | 174 | 100% | name | 100 |  |  | N[199];A[89] |  |  |  |  |  | Bacteria identified in Burn by Culture |
| 2830 | -stauvi |  |  | 681 | 635 | 100% | name | 100 |  |  | A[123] | NEG 9% |  |  |  |  | Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 2831 | -tbvrvi |  |  | 10031 | 6360 | 100% | name | 100 |  |  | N[2634];A[44] |  |  |  |  |  | Mycobacterium smear and culture panel - Specimen |
| 2832 | b-cl-vt | mmol/l | mmol/l | 26055 | 3633 | 100% | name+unit+values | 0 | [98, 102, 104, 105, 106, 108, 109, 110, 112] | AF[99,111] AM[99,111] MM[99,111] | N[20046];L[2712];H[3297] |  |  |  | Blood |  | Chloride [Moles/volume] in Blood |
| 2833 | b-tb1 |  |  | 5401 | 4790 | 100% | name | 100 |  |  | N[2356] | BELOW 5% |  |  | Blood |  | Mycobacterium tuberculosis TB1 antigen stimulated gamma interferon [Units/volume] in Blood |
| 2834 | b-tb2 |  |  | 5402 | 4791 | 100% | name | 100 |  |  | N[2356] | BELOW 5% |  |  | Blood |  | Mycobacterium tuberculosis TB2 antigen stimulated gamma interferon [Units/volume] in Blood |
| 2835 | bm-mrd-vs |  |  | 666 | 185 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Minimal residual disease [Presence] in Bone marrow by Flow cytometry |
| 2836 | ex-kolonvi |  |  | 2250 | 997 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 2837 | ex-tbvivr |  |  | 808 | 250 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Mycobacterium smear and culture panel - Sputum |
| 2838 | ex-tbvrvi |  |  | 16995 | 4296 | 100% | name | 100 |  |  | N[5169];A[586] |  |  |  | Expectorate (sputum) |  | Mycobacterium smear and culture panel - Sputum |
| 2839 | f-salm-vi |  |  | 607 | 410 | 100% | name | 100 |  |  |  | NEG 18% |  |  | Feces | Culture | Salmonella sp identified in Stool by Organism specific culture |
| 2840 | kt/v |  |  | 1964 | 191 | 100% | name+values | 0.36 | [1.15, 1.26, 1.32, 1.37, 1.42, 1.46, 1.51, 1.57, 1.64] |  |  |  |  |  |  |  | Kt/V [Ratio] |
| 2841 | l-sauv | % | % | 4062 | 1063 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 6] | AF[0,5] AM[0,5] | A[464] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2842 | l-sauva | % | % | 4828 | 1346 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3.5, 6] | AF[1,6] AM[1,6] MM[1,5] | N[63];A[1648] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2843 | l-sauvat | % | % | 3143 | 1179 | 93% | name+unit+values | 0.03 | [0, 0, 0, 0, 1, 1, 2, 3, 4] | AF[1,6] AM[1,6] | A[1334] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2844 | nottocovid |  |  | 1701 | 945 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2845 | ns-staurvi |  |  | 1641 | 1211 | 100% | name | 100 |  |  | A[73] |  |  |  | Nasal secretion |  | Staphylococcus aureus [Presence] in Nose by Organism specific culture |
| 2846 | oma-covid-o |  |  | 1412 | 975 | 100% | name | 100 |  |  |  | POS 19%, NEG 78% |  |  |  | Qualitative test (also semi-quantitative) | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 2847 | p-t4v | pmol/l | pmol/l | 110932 | 30444 | 95% | name+unit+values | 0 | [12.6, 13.7, 14.5, 15.2, 15.9, 16.6, 17.4, 18.4, 20] | AF[11,22] AM[11,22] MF[11.4,21] MM[11.4,21] | N[630];A[1939];L[1526];LL[14];H[2842] |  |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 2848 | p-t4v |  |  | 5757 | 4154 | 5% | name | 100 |  | AF[11,22] AM[11,22] | A[19] | ABOVE <1%, BELOW <1% |  |  | Plasma |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 2849 | ps-str-vi |  |  | 2795 | 1824 | 100% | name | 100 |  |  | A[84] | POS <1%, NEG 3% |  |  | Pharyngeal secretion | Culture | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 2850 | pt-kt/v |  |  | 2375 | 150 | 100% | name+values | 4.17 | [1.18, 1.28, 1.32, 1.36, 1.39, 1.41, 1.45, 1.49, 1.53] |  | N[6];A[48] |  |  |  | Patient |  | Kt/V [Ratio] |
| 2851 | pt-kt/v1 |  |  | 6200 | 635 | 100% | name+values | 5.34 | [1.107, 1.28, 1.398, 1.487, 1.568, 1.655, 1.744, 1.853, 2.025] |  | N[1925] |  |  |  | Patient |  | Kt/V [Ratio] |
| 2852 | pt-pef-vrk |  |  | 1075 | 865 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Peak expiratory flow |
| 2853 | s-t4v | pmol/l | pmol/l | 1087 | 647 | 100% | name+unit+values | 0 | [13, 13, 14, 14, 15, 16, 16, 17, 18] | AF[10.2,21] AM[10.2,21] MF[10.2,21] | A[37] |  |  |  | Serum |  | Thyroxine (T4) free [Moles/volume] in Serum or Plasma |
| 2854 | s-tes-vlik | pmol/l | pmol/l | 3054 | 2284 | 98% | name+unit+values | 0 | [132, 163, 184, 200, 217, 234, 255, 280, 327] | AM[220,800] | L[1402];H[13] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2855 | strvi1.vrk |  |  | 508 | 312 | 100% | name | 100 |  |  |  | POS 7%, NEG 59% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture |
| 2856 | strvi1vrk |  |  | 1079 | 921 | 100% | name | 100 |  |  |  | NEG 82% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture |
| 2857 | strvi2vrk |  |  | 977 | 840 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture |
| 2858 | tb1 |  |  | 5855 | 5165 | 98% | name+values | 98.26 | [0.43, 0.61, 0.77, 0.84, 1.37, 1.93, 2.81, 3.85, 6.35] | AF[,0.35] AM[,0.35] | A[104] | BELOW 80% |  |  |  |  | Mycobacterium tuberculosis TB1 antigen stimulated gamma interferon [Units/volume] in Blood |
| 2859 | tb2 |  |  | 5800 | 5126 | 98% | name+values | 98.09 | [0.4, 0.47, 0.59, 0.84, 1.11, 1.74, 2.68, 3.62, 5.12] | AF[,0.35] AM[,0.35] | A[113] | BELOW 81% |  |  |  |  | Mycobacterium tuberculosis TB2 antigen stimulated gamma interferon [Units/volume] in Blood |
| 2860 | vb-be-vt |  |  | 649 | 422 | 62% | name+values | 0.92 | [-3.3, -2, -1.2, -0.6, -0.2, 0.4, 1.2, 1.8, 3.2] |  | A[159] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 2861 | vb-pco2-vt |  |  | 817 | 605 | 70% | name+values | 1.47 | [4.42, 4.83, 5.17, 5.45, 5.66, 5.93, 6.38, 7.17, 24] |  | A[187] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 2862 | vb-ph-vt |  |  | 1058 | 647 | 98% | name+values | 0.38 | [7.345, 7.368, 7.379, 7.39, 7.4, 7.413, 7.422, 7.438, 7.457] |  | N[30];A[219] |  |  |  | Venous blood |  | pH of Venous blood |
| 2863 | vre-vi |  |  | 1349 | 498 | 100% | name | 100 |  |  |  | NEG 1% |  |  |  | Culture | Enterococcus sp.vancomycin resistant [Presence] in Specimen by Organism specific culture |

