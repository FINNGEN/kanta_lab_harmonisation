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
Here is group 97.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 1.000 | 938,260 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3042086 | Cefuroxime [Susceptibility] | LOINC | TRUE |  | 1.000 | 81,560 |
| 3026402 | Cephalexin [Susceptibility] | LOINC | TRUE |  | 1.000 | 0 |
| 3000620 | Complement C3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 1,461,830 |
| 3017766 | Complement C4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 1,555,450 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3029080 | Hemoglobin [Entitic mass] in Reticulocytes | LOINC | TRUE | pg | 1.000 | 265,960 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 4,188,400 |
| 3044943 | Nickel [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3017013 | Tricyclic antidepressants [Presence] in Urine | LOINC | TRUE |  | 1.000 | 292,880 |
| 3050218 | Voriconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,710 |
| 3020717 | Zinc [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 29,220 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.983 | 5,620,990 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.974 | 8,950 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3022126 | Complement C3b [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.966 | 0 |
| 40761055 | Complement C4c [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.965 | 2,670 |
| 3000581 | Complement C3c [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.964 | 12,770 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.964 | 69,300 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.953 | 185,449,030 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.948 | 512,980 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3027464 | Nickel [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.948 | 0 |
| 3021348 | Complement C4 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 11,060 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 3036120 | Cefuroxime Oral [Susceptibility] | LOINC | TRUE |  | 0.946 | 21,990 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3025942 | Nickel [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.940 | 0 |
| 46234781 | Complement C4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.940 | 0 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 4,360 |
| 40758355 | Pancreatic polypeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.936 | 0 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 0 |
| 36031546 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.936 | 0 |
| 3045762 | Complement C3d [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 1,620 |
| 3025812 | Tricyclic antidepressants [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 10,960 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 407,178,970 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3012190 | Cefuroxime Parenteral [Susceptibility] | LOINC | TRUE |  | 0.931 | 103,480 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.931 | 0 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3036203 | Isopropanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.930 | 6,080 |
| 43533701 | Voriconazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.929 | 300,519,620 |
| 3027141 | Cefotaxime [Susceptibility] | LOINC | TRUE |  | 0.928 | 269,690 |
| 21493536 | Voriconazole N-oxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.927 | 0 |
| 3041293 | ARIPiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 0 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 3034141 | Complement C3a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 7,860 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 3006006 | Tricyclic antidepressants [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.920 | 271,410 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.918 | 2,270 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 487,440 |
| 3001793 | Complement C2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.916 | 8,240 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3044003 | Tricyclic antidepressants [Presence] in Specimen | LOINC | TRUE |  | 0.914 | 34,920 |
| 3038267 | risperiDONE+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 645164 | Isopropanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3011269 | Cephradine [Susceptibility] | LOINC | TRUE |  | 0.912 | 0 |
| 42869451 | Hemoglobin [Entitic mass] in Reticulocytes by Automated count | LOINC | TRUE | pg | 0.911 | 182,920 |
| 3017394 | Zinc [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 272,840 |
| 649040 | Complement C4 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.909 | 0 |
| 3033834 | Cefmenoxime [Susceptibility] | LOINC | TRUE |  | 0.908 | 0 |
| 3007110 | Nickel [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.908 | 0 |
| 3002818 | Complement C1s [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.907 | 0 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 648579 | Nickel [Measurement] in Urine | LOINC | FALSE |  | 0.905 | 0 |
| 3024814 | Ceftizoxime [Susceptibility] | LOINC | TRUE |  | 0.905 | 8,230 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.904 | 6,429,010 |
| 3052851 | Hemolysis interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 1,095,980 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3028103 | Tricyclic antidepressants [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.904 | 11,570 |
| 3017692 | Complement C5 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.904 | 1,420 |
| 3003738 | Nickel [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.904 | 0 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.901 | 2,270 |
| 3045060 | Bacteria identified in Blood by Anaerobe culture 25 degree C incubation | LOINC | TRUE |  | 0.900 | 0 |
| 3045531 | Complement C3 and C4 panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.900 | 5,670 |
| 3002695 | Complement C4 [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3009710 | Isopropanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.896 | 22,650 |
| 3024141 | Cephalothin [Susceptibility] | LOINC | TRUE |  | 0.894 | 51,760 |
| 3045264 | Bacteria identified in Blood by Aerobe culture 25 degree C incubation | LOINC | TRUE |  | 0.894 | 0 |
| 3007374 | Cefoperazone [Susceptibility] | LOINC | TRUE |  | 0.893 | 10,670 |
| 3006713 | Cefprozil [Susceptibility] | LOINC | TRUE |  | 0.893 | 6,060 |
| 1988957 | Cefteram [Susceptibility] | LOINC | TRUE |  | 0.892 | 0 |
| 37155455 | Copeptin molar concentration in serum | SNOMED | TRUE |  | 0.892 | 0 |
| 3016143 | Cefixime [Susceptibility] | LOINC | TRUE |  | 0.892 | 52,640 |
| 3004689 | Complement C3 [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 648131 | Tricyclic antidepressants [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 1470014 | Isavuconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3027759 | Bacteria # 2 identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.887 | 0 |
| 3016437 | Bacteria identified in Aspirate by Anaerobe culture | LOINC | TRUE |  | 0.887 | 5,930 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 3051611 | Lipemic interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 22,570 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3039753 | Posaconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 10,160 |
| 3025478 | Tricyclic antidepressants [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 76,860 |
| 37169124 | Voriconazole mass concentration in serum | SNOMED | TRUE |  | 0.884 | 0 |
| 3027095 | Bacteria # 2 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.883 | 0 |
| 36305022 | Bacteria identified in Blood product unit by Anaerobe culture | LOINC | TRUE |  | 0.882 | 0 |
| 37169095 | Copeptin molar concentration in plasma | SNOMED | TRUE |  | 0.881 | 0 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 9,720 |
| 648775 | risperiDONE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.879 | 0 |
| 43055490 | risperiDONE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.878 | 0 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.878 | 565,670 |
| 3024543 | Bacteria # 3 identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.878 | 0 |
| 3012966 | Bacteria identified in Tissue by Anaerobe culture | LOINC | TRUE |  | 0.876 | 17,250 |
| 3023589 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.876 | 2,670 |
| 3017879 | Bacteria # 4 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 37169155 | Nickel molar concentration in urine | SNOMED | TRUE |  | 0.875 | 0 |
| 3004730 | Bacteria # 5 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.874 | 0 |
| 3000012 | Reticulocyte production index | LOINC | TRUE | % | 0.874 | 202,730 |
| 21491589 | Tricyclic antidepressants [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.873 | 0 |
| 3004191 | Cefonicid [Susceptibility] | LOINC | TRUE |  | 0.873 | 0 |
| 3024729 | Cephapirin [Susceptibility] | LOINC | TRUE |  | 0.873 | 0 |
| 44816822 | ARIPiprazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.873 | 0 |
| 3025467 | IgA.secretory [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 36714577 | Fibrosis-4 index | SNOMED | TRUE |  | 0.872 | 0 |
| 3041280 | Borrelia burgdorferi IgG Ab/IgM Ab [Ratio] in Serum | LOINC | TRUE | 1 | 0.869 | 7,320 |
| 3021479 | IgA [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.869 | 14,020 |
| 3015792 | Cefadroxil [Susceptibility] | LOINC | TRUE |  | 0.868 | 0 |
| 3000051 | Isopropanol [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.868 | 3,360 |
| 3023920 | Nickel [Presence] in Urine | LOINC | TRUE |  | 0.868 | 0 |
| 40759242 | IgA [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3015486 | Cefaclor [Susceptibility] | LOINC | TRUE |  | 0.867 | 0 |
| 3013666 | Nickel [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | ug/L | 0.867 | 0 |
| 3019885 | Itraconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.867 | 5,080 |
| 3017348 | Bacteria # 3 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.867 | 0 |
| 646343 | ARIPiprazole [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3024145 | Nickel [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.867 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.867 | 1,859,200 |
| 3007827 | Bacteria # 6 identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 3033987 | Borrelia burgdorferi C6 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.865 | 19,200 |
| 3016977 | Bacteria identified in Blood product unit by Aerobe culture | LOINC | TRUE |  | 0.864 | 0 |
| 646935 | Zinc [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 3003419 | risperiDONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 21491434 | Tricyclic antidepressants [Presence] in Urine by Screen method >1000 ng/mL | LOINC | TRUE |  | 0.862 | 0 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.862 | 0 |
| 3009736 | Fluconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.861 | 0 |
| 21494637 | Tricyclic antidepressants [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.861 | 0 |
| 648732 | Reticulocyte - RBC Hemoglobin [Entitic mass difference] in Blood | LOINC | FALSE |  | 0.859 | 0 |
| 3002082 | risperiDONE+9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.859 | 2,870 |
| 37169088 | Voriconazole mass concentration in plasma | SNOMED | TRUE |  | 0.856 | 0 |
| 3044532 | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.849 | 0 |
| 43533918 | Hemoglobin [Entitic substance] in Reticulocytes by Automated count | LOINC | TRUE | fmol | 0.849 | 81,850 |
| 3005319 | Miconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 3046746 | Zinc [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3044223 | Zinc [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3031270 | Borrelia burgdorferi C6 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.845 | 0 |
| 36032414 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --10M post sham feeding | LOINC | TRUE | ng/L | 0.839 | 0 |
| 36031351 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --30M post sham feeding | LOINC | TRUE | ng/L | 0.839 | 0 |
| 36032407 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --25M post sham feeding | LOINC | TRUE | ng/L | 0.838 | 0 |
| 36031231 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --20M post sham feeding | LOINC | TRUE | ng/L | 0.836 | 0 |
| 37174475 | Haemolysis index | SNOMED | TRUE |  | 0.836 | 0 |
| 36031916 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --15M post sham feeding | LOINC | TRUE | ng/L | 0.834 | 0 |
| 36031951 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --5M post sham feeding | LOINC | TRUE | ng/L | 0.832 | 0 |
| 21491453 | ARIPiprazole [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.831 | 0 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 6,430 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.822 | 324,020 |
| 4041553 | Electrophoresis: paraprotein | SNOMED | TRUE |  | 0.822 | 0 |
| 3046820 | Borrelia burgdorferi Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.822 | 0 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.818 | 10,600 |
| 3020269 | Mesoridazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.817 | 0 |
| 40758705 | QUEtiapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.814 | 250,920 |
| 21492422 | ARIPiprazole [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.814 | 0 |
| 3013059 | Manganese [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.814 | 0 |
| 40761025 | Borrelia burgdorferi C6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.813 | 21,440 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.811 | 0 |
| 4186275 | Paraprotein detected | SNOMED | TRUE |  | 0.809 | 19,550 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.808 | 249,450 |
| 37171040 | Isopropanol mass concentration in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.804 | 138,650 |
| 46234968 | Reticulocyte cellular hemoglobin distribution width [Entitic mass] in Blood by calculation | LOINC | TRUE | pg | 0.804 | 65,900 |
| 3001186 | Copper [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.804 | 10,320 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.804 | 0 |
| 3045527 | Zinc [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.803 | 0 |
| 3040370 | OLANZapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.802 | 0 |
| 1761598 | Borrelia burgdorferi.VlsE1+pepC10 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.802 | 1,500 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.794 | 4,765,280 |
| 1616828 | Hemolysis interference index of Urine | LOINC | TRUE | 1 | 0.792 | 0 |
| 3964676 | Basic metabolic and hematocrit panel - Blood | LOINC | TRUE |  | 0.790 | 0 |
| 3025343 | Gammopathy [Interpretation] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.787 | 6,570 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 4042050 | Serum paraprotein measurement | SNOMED | TRUE |  | 0.785 | 0 |
| 3031296 | Isopropyl ether [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.784 | 0 |
| 3041631 | Isopropanol [Presence] in Blood | LOINC | TRUE |  | 0.781 | 0 |
| 1617428 | Lipemic interference index of Urine | LOINC | TRUE | 1 | 0.779 | 0 |
| 37170083 | Paraprotein percent in serum | SNOMED | TRUE |  | 0.778 | 0 |
| 4101789 | Paraprotein profile | SNOMED | TRUE |  | 0.777 | 0 |
| 4198129 | Calculus uric acid content measurement | SNOMED | TRUE |  | 0.774 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.774 | 952,780 |
| 40759042 | IgG.monoclonal [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.770 | 0 |
| 4095212 | Paraprotein measurement | SNOMED | TRUE |  | 0.767 | 0 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.765 | 0 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.763 | 0 |
| 3022859 | Acetone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.763 | 169,680 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.757 | 0 |
| 3001006 | Isopropanol [Presence] in Urine | LOINC | TRUE |  | 0.756 | 92,890 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.747 | 0 |
| 46235811 | Reticulocyte corpuscular hemoglobin concentration mean [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.747 | 2,797,090 |
| 3020080 | Proinsulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.746 | 14,800 |
| 3034858 | Corticotropin releasing hormone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.745 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 2212090 | Basic metabolic panel (Calcium, total) This panel must include the following: Calcium, total (82310) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Potassium (84132) Sodium (84295) Urea nitrogen (BUN) (84520) | CPT4 | TRUE |  | 0.741 | 475,502,670 |
| 4043924 | Calculus = uric acid | SNOMED | TRUE |  | 0.739 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.737 | 1,050,440 |
| 3036481 | Cortisol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.735 | 59,840 |
| 1616752 | Hemolysis interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.734 | 0 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.733 | 11,300 |
| 40479551 | Quantitative chemical analysis of calculus | SNOMED | TRUE |  | 0.732 | 474,200 |
| 3024303 | Vasopressin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 14,800 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.731 | 4,632,130 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.730 | 20,170 |
| 37398528 | Reticulocyte haemoglobin content | SNOMED | TRUE |  | 0.726 | 0 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.724 | 0 |
| 3051651 | Icteric interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.723 | 24,380 |
| 647819 | Reticulocytes [Measurement] in Blood | LOINC | FALSE |  | 0.723 | 0 |
| 44789158 | Calculus ammonium urate content | SNOMED | TRUE |  | 0.722 | 0 |
| 1616892 | Lipemic interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.721 | 0 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.719 | 412,003,450 |
| 3023520 | Reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.718 | 2,797,090 |
| 2212089 | Basic metabolic panel (Calcium, ionized) This panel must include the following: Calcium, ionized (82330) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Potassium (84132) Sodium (84295) Urea Nitrogen (BUN) (84520) | CPT4 | TRUE |  | 0.717 | 17,103,930 |
| 4193413 | Calculus cystine content | SNOMED | TRUE |  | 0.715 | 0 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.714 | 1,350 |
| 3661905 | Comprehensive metabolic panel | SNOMED | TRUE |  | 0.714 | 204,470,460 |
| 3051365 | Ferritin [Entitic mass] in Red Blood Cells | LOINC | TRUE | 1 | 0.713 | 0 |
| 3004905 | Lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.712 | 23,907,220 |
| 42528881 | Intravenous lipid emulsion [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | g/L | 0.711 | 0 |
| 3003624 | Lipids [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.711 | 282,740 |
| 46235809 | Reticulocyte hemoglobin distribution width [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.711 | 0 |
| 37208697 | Reticulocyte count in blood | SNOMED | TRUE |  | 0.710 | 0 |
| 3002536 | Hemolysin cold [Mass/volume] in Plasma | LOINC | TRUE |  | 0.706 | 0 |
| 40765016 | Lipoprotein insulin resistance score in Serum or Plasma | LOINC | TRUE | 1 | 0.704 | 446,620 |
| 3002656 | Lipoproteins [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.704 | 33,730 |
| 3004309 | Sample hemolyzed [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.704 | 6,822,150 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.703 | 13,400 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.703 | 0 |
| 3003150 | Sample lipemic [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.703 | 7,122,300 |
| 4313003 | Autopsy review for teaching | SNOMED | TRUE |  | 0.701 | 0 |
| 46284058 | ELF (Enhanced Liver Fibrosis) score | SNOMED | TRUE |  | 0.700 | 0 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.698 | 2,080 |
| 4246842 | Calculus calcium non-oxalate content measurement | SNOMED | TRUE |  | 0.694 | 0 |
| 4095345 | Determination of amount of hemolysis | SNOMED | TRUE |  | 0.694 | 0 |
| 3044303 | Reticulocytes.mid/Reticulocytes.total in Blood | LOINC | TRUE | % | 0.693 | 0 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.693 | 0 |
| 4235098 | Calculus xanthine content measurement | SNOMED | TRUE |  | 0.692 | 0 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.691 | 3,837,440 |
| 3001446 | Hemolysin warm [Mass/volume] in Plasma | LOINC | TRUE |  | 0.691 | 0 |
| 4198128 | Calculus calcium content measurement | SNOMED | TRUE |  | 0.688 | 0 |
| 3037637 | Reticulocytes [#/volume] in Blood by calculation | LOINC | TRUE |  | 0.684 | 0 |
| 3042375 | Immature reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.683 | 16,060 |
| 37174474 | Reticulocyte percent count in blood | SNOMED | TRUE |  | 0.682 | 0 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.680 | 0 |
| 4195508 | Calculus oxalate content measurement | SNOMED | TRUE |  | 0.677 | 0 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.677 | 5,250 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.674 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.672 | 2,719,960 |
| 4271853 | Calculus analysis | SNOMED | TRUE |  | 0.666 | 43,720 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.656 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.644 | 57,870 |
| 3043468 | Neutrophil oxidative burst/unstimulated in Blood | LOINC | TRUE | % | 0.643 | 0 |
| 4263852 | Autopsy review for conference | SNOMED | TRUE |  | 0.643 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.641 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.636 | 0 |
| 37018329 | Histologic test | SNOMED | TRUE |  | 0.635 | 219,150 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.634 | 430,610 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.632 | 65,290 |
| 3043029 | Superoxide dismutase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.626 | 0 |
| 3043251 | Glutathione peroxidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.620 | 0 |
| 1616808 | Oxidants [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.605 | 0 |
| 37173173 | Glutathione peroxidase enzyme activity in whole blood | SNOMED | TRUE |  | 0.602 | 0 |
| 40761808 | Oxidants [Presence] in Urine | LOINC | TRUE |  | 0.601 | 595,370 |
| 37020938 | Glutathione [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.599 | 0 |
| 3008110 | Glutathione.oxidized [Mass/volume] in Red Blood Cells | LOINC | TRUE | mg/L | 0.592 | 0 |
| 3022198 | Neutrophil oxidative burst [Presence] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.583 | 0 |
| 3026641 | Ascorbate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4376 | b-baktvi-aerobi |  |  | 15163 | 7043 | 100% | name | 100 |  |  | N[2945] | POS 7%, NEG 93% |  |  | Blood |  | Bacteria identified in Blood by Aerobic culture |
| 4377 | b-baktvi-anaerobi |  |  | 15319 | 7086 | 100% | name | 100 |  |  | N[2964] | POS 7%, NEG 92% |  |  | Blood |  | Bacteria identified in Blood by Anaerobic culture |
| 4378 | b-retikulos.hb-ekvivalentti | pg | pg | 1858 | 642 | 95% | name+unit+values | 0 | [27, 30, 31, 32, 33, 34, 35, 36, 37] | AM[28,35] | A[619] |  |  |  | Blood |  | Reticulocyte hemoglobin [Entitic mass] in Blood |
| 4379 | b-retikulosyytit,tuotantoindeksi | osuus | osuus | 617 | 393 | 78% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.8] |  |  |  |  |  | Blood |  | Reticulocyte production index [Ratio] in Blood |
| 4380 | b-retikulosyyttientuotantoindeksi | osuus | osuus | 526 | 340 | 72% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4, 2.4] |  |  |  |  |  | Blood |  | Reticulocyte production index [Ratio] in Blood |
| 4381 | c6-indeksi |  |  | 1795 | 1205 | 100% | name+values | 1.62 | [0.19, 0.33, 0.49, 0.82, 1.63, 3.4, 6.12, 7.96, 9.34] | AF[,1.09] AM[,1.09] | N[7];A[982] | ABOVE <1% |  |  |  |  | Borrelia burgdorferi C6 peptide Ab [Ratio] in Serum by Immunoassay |
| 4382 | cefalexin |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  | Cephalexin [Susceptibility] |
| 4383 | ckd-epi-yhtälö | ml/min/173m2 | ml/min/173m2 | 12952 | 2200 | 100% | name+unit+values | 0 | [38, 50, 59, 66, 72, 79, 85, 91, 99] | AF[59,] AM[59,] | N[134];A[4541] |  |  |  |  |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 4384 | e-retikulosyyttienkeskimääräinenhemoglobiininmäärä | pg | pg | 756 | 507 | 98% | name+unit+values | 0 | [27, 30, 32, 33, 34, 34, 35, 36, 37] |  | A[243] |  |  |  | Erythrocyte |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 4385 | fibrosis-4-indeksi |  |  | 4511 | 3678 | 100% | name+values | 1.31 | [0.74, 0.93, 1.08, 1.23, 1.4, 1.57, 1.79, 2.07, 2.55] |  | N[225] |  |  |  |  |  | Fibrosis-4 (FIB-4) index |
| 4386 | fibrosis-4indeksi |  |  | 1024 | 896 | 100% | name+values | 22.56 | [0.54, 0.72, 0.85, 0.99, 1.17, 1.35, 1.6, 1.87, 2.53] |  | N[481];A[66] |  |  |  |  |  | Fibrosis-4 (FIB-4) index |
| 4387 | fras,oksidatiivinenstressi |  |  | 508 | 407 | 100% | name | 100 |  |  |  |  |  |  |  |  | Oxidative stress in Blood |
| 4388 | fs-pp | pmol/l | pmol/l | 1224 | 500 | 77% | name+unit+values | 0.33 | [17.2, 24.5, 31.7, 40, 49.1, 64.8, 80.4, 112, 161] | AF[,100] AM[,100] | N[265];A[192];H[91] |  | fS-Haimaperäinen peptidi |  | Fasting serum |  | Pancreatic polypeptide [Moles/volume] in Serum or Plasma --fasting |
| 4389 | hemolyysi-indeksi |  |  | 1432 | 872 | 100% | name+values | 0.98 | [0, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.1] |  | N[1432] |  |  |  |  |  | Hemolysis index in Serum or Plasma |
| 4390 | kefaleks |  |  | 601 | 291 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cephalexin [Susceptibility] |
| 4391 | kefuksoks |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cefuroxime [Susceptibility] |
| 4392 | kemiachem8 |  |  | 899 | 725 | 100% | name | 100 |  |  |  |  |  |  |  |  | Basic metabolic panel - Blood |
| 4393 | kiirelisä |  |  | 3981 | 3370 | 100% | name | 100 |  |  | N[28] |  |  |  |  |  |  |
| 4394 | koira,hils |  |  | 596 | 565 | 78% | name+values | 78.86 | [0.39, 0.55, 0.82, 1.2, 2.2, 3, 4.5, 7.5, 16] | AF[,0.35] AM[,0.35] | A[120] | BELOW 79% |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 4395 | linkkiweblabiin |  |  | 35766 | 19363 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4396 | lipemia-indeksi |  |  | 1100 | 797 | 100% | name+values | 1 | [-0.04, -0.02, 0, 0.02, 0.04, 0.06, 0.08, 0.12, 0.17] |  | N[1100] |  |  |  |  |  | Lipemia index in Serum or Plasma |
| 4397 | np-päivinf |  |  | 1290 | 1025 | 100% | name | 100 |  |  | A[207] |  |  |  |  |  |  |
| 4398 | p-c3 | g/l | g/l | 15252 | 8809 | 95% | name+unit+values | 0.05 | [0.75, 0.87, 0.95, 1.03, 1.1, 1.18, 1.26, 1.36, 1.5] | AF[0.71,1.41] AM[0.71,1.41] MF[0.71,1.41] MM[0.71,1.41] | N[1418];A[2814];L[327];H[357] |  | P -Komplementti C3 |  | Plasma |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 4399 | p-c3 |  |  | 757 | 655 | 5% | name+values | 9.51 | [0.8, 0.89, 0.96, 1.02, 1.1, 1.15, 1.23, 1.33, 1.48] | AF[0.71,1.41] AM[0.71,1.41] | N[6];A[121];L[7];H[16] |  | P -Komplementti C3 |  | Plasma |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 4400 | p-c4 | g/l | g/l | 14858 | 8584 | 94% | name+unit+values | 0.23 | [0.1, 0.13, 0.16, 0.18, 0.2, 0.22, 0.24, 0.27, 0.31] | AF[0.12,0.34] AM[0.12,0.34] MF[0.12,0.34] MM[0.12,0.34] | N[1626];A[2235];L[375];H[105] |  | P -Komplementti C4 |  | Plasma |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 4401 | p-c4 |  |  | 983 | 726 | 6% | name+values | 33.57 | [0.1, 0.14, 0.17, 0.19, 0.2, 0.23, 0.25, 0.28, 0.32] | AF[0.12,0.34] AM[0.12,0.34] | N[9];A[291];L[76];H[12] | BELOW 26% | P -Komplementti C4 |  | Plasma |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 4402 | p-kopept | pmol/l | pmol/l | 951 | 747 | 82% | name+unit+values | 0 | [1.99, 2.6, 3.2, 3.87, 4.9, 7.04, 10.5, 16, 33.2] | AF[0.8,28.2] AM[0.8,28.2] | N[148];A[32];H[29] |  | P -Kopeptiini |  | Plasma |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4403 | p-zn | umol/l | umol/l | 4140 | 2587 | 93% | name+unit+values | 0.19 | [8.6, 9.6, 10.3, 11, 11.7, 12.1, 13, 14, 15.8] | AF[9,22] AM[12,26] | N[1306];A[718];L[167];H[66] |  | P -Sinkki |  | Plasma |  | Zinc [Moles/volume] in Serum or Plasma |
| 4404 | pt-fibrosis-4indeksi | 1 | 1 | 1084 | 941 | 90% | name+unit+values | 0 | [0.65, 0.8, 0.96, 1.1, 1.25, 1.41, 1.62, 1.94, 2.52] | AF[,2.67] AM[,2.67] | N[201];A[220];H[11] |  |  |  | Patient |  | Fibrosis-4 (FIB-4) index |
| 4405 | pt-obd-his |  |  | 877 | 877 | 100% | name | 100 |  |  | N[316];A[7];AA[60] |  |  |  | Patient |  | Autopsy histology study |
| 4406 | retikulosyytit,indeksi | osuus | osuus | 680 | 343 | 65% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.7, 0.9, 1, 1.1, 1.3, 1.7] |  | N[40] |  |  |  |  |  | Reticulocyte production index [Ratio] in Blood |
| 4407 | retikulosyytit,tuotantoindeksi | osuus | osuus | 1676 | 816 | 70% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.7, 2.4] |  | N[39] |  |  |  |  |  | Reticulocyte production index [Ratio] in Blood |
| 4408 | retikulosyytit,tuotantoindeksi |  |  | 735 | 435 | 30% | name | 100 |  |  | N[10] |  |  |  |  |  | Reticulocyte production index [Ratio] in Blood |
| 4409 | retikulosyyttienkeskimääräine | pg | pg | 1374 | 691 | 96% | name+unit+values | 0 | [28, 30, 32, 33, 34, 34, 35, 36, 38] | AM[32,39] | N[936];A[48];L[330] |  |  |  |  |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 4410 | retikulosyyttienkeskimääräinenhemoglobiininmäärä | pg | pg | 1706 | 1050 | 97% | name+unit+values | 0 | [26, 29, 31, 32, 33, 34, 35, 36, 37] | AF[32,39] AM[32,39] | N[495];A[332];L[253];H[30] |  |  |  |  |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 4411 | s-aripi | nmol/l | nmol/l | 778 | 381 | 69% | name+unit+values | 0.13 | [195, 272.1, 341, 403, 481, 562, 636, 771, 1010] | AF[340,1100] | N[70];A[158];L[26];H[47] |  | S -Aripipratsoli |  | Serum |  | Aripiprazole [Moles/volume] in Serum or Plasma |
| 4412 | s-c-pept | nmol/l | nmol/l | 1585 | 1171 | 84% | name+unit+values | 0 | [0.25, 0.44, 0.63, 0.79, 0.94, 1.13, 1.38, 1.73, 2.34] | AF[0.25,0.7] AM[0.25,0.7] | N[34];A[62] |  | S -C-peptidi |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 4413 | s-c3 | g/l | g/l | 11698 | 7171 | 97% | name+unit+values | 0 | [0.78, 0.91, 0.99, 1.06, 1.14, 1.22, 1.31, 1.41, 1.57] | AF[0.71,1.41] AM[0.71,1.41] MF[0.5,1.5] MM[0.5,1.5] | N[4199];A[1240];L[404];H[1252] |  | S -Komplementti C3 |  | Serum |  | Complement C3 [Mass/volume] in Serum or Plasma |
| 4414 | s-c4 | g/l | g/l | 11512 | 7027 | 96% | name+unit+values | 0 | [0.11, 0.14, 0.17, 0.2, 0.22, 0.25, 0.27, 0.3, 0.35] | AF[0.12,0.34] AM[0.12,0.34] MF[0.12,0.42] MM[0.12,0.42] | N[4404];A[994];L[737];H[687] |  | S -Komplementti C4 |  | Serum |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 4415 | s-c4 |  |  | 527 | 369 | 4% | name+values | 58.44 | [0.11, 0.15, 0.18, 0.2, 0.22, 0.24, 0.26, 0.27, 0.31] | AF[0.12,0.34] AM[0.12,0.34] | N[16];A[117];L[67] | BELOW 25% | S -Komplementti C4 |  | Serum |  | Complement C4 [Mass/volume] in Serum or Plasma |
| 4416 | s-igakeli |  |  | 45286 | 37030 | 100% | name | 100 |  | AF[0.07,] AM[0.07,] MF[0.07,] MM[0.07,] | N[11440];A[49] | ABOVE 21%, BELOW <1% |  |  | Serum |  | IgA [Mass/volume] in Serum or Plasma |
| 4417 | s-ipro |  |  | 686 | 530 | 93% | name | 100 |  |  | N[156] | NEG 21%, BELOW 77% | S -Isopropanoli |  | Serum |  | Isopropanol in Serum or Plasma |
| 4418 | s-kemkäs |  |  | 696 | 171 | 100% | name | 100 |  |  | N[87] |  |  |  | Serum |  |  |
| 4419 | s-m-komponentti-2 |  |  | 776 | 403 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Paraprotein in Serum by Electrophoresis |
| 4420 | s-risper |  |  | 841 | 362 | 65% | name+values | 84.9 | [3.9, 5.4, 7.6, 10.2, 11.7, 16.3, 20.5, 30.7, 56.1] |  | N[83] | BELOW 50% | S -Risperidoni |  | Serum |  | Risperidone [Moles/volume] in Serum or Plasma |
| 4421 | s-vorikon | mg/l | mg/l | 508 | 109 | 88% | name+unit+values | 0.59 | [0.6, 0.9, 1.3, 1.7, 2.1, 2.6, 3.3, 4.2, 5.5] |  | N[93];A[145];L[70];H[13] |  | S -Vorikonatsoli |  | Serum |  | Voriconazole [Mass/volume] in Serum or Plasma |
| 4422 | s-zn | umol/l | umol/l | 586 | 461 | 84% | name+unit+values | 0 | [10, 10.6, 11, 11.9, 12, 13, 13, 14, 15] | AF[9,18] AM[9,18] | N[29];A[43] |  |  | Sinkki | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 4423 | sprkiirlis |  |  | 1318 | 714 | 100% | name | 100 |  |  | N[658] |  |  |  |  |  |  |
| 4424 | u-kivi |  |  | 1999 | 1739 | 97% | name | 100 |  |  | N[280];A[6] |  | U -Kivianalyysi |  | Urine |  | Calculus analysis in Urine |
| 4425 | u-ni | umol/l | umol/l | 785 | 359 | 60% | name+unit+values | 0.89 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.04, 0.06] | AF[,0.05] AM[,0.05] | N[132];H[51] |  | U -Nikkeli |  | Urine |  | Nickel [Moles/volume] in Urine |
| 4426 | u-trisy-o |  |  | 4459 | 2259 | 100% | name | 100 |  |  | N[1044];A[57] | POS 6%, NEG 89% |  | Trisykliset antidepressantit (kval) | Urine | Qualitative test (also semi-quantitative) | Tricyclic antidepressants [Presence] in Urine |

