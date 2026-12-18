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
Here is group 1149.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 42870529 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mmol/L | 1.000 | 316,650 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 17,620 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3052961 | Cannabinoids [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 1.000 | 25,500 |
| 3003245 | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 28,390 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 770,660 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 1,023,680 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 1.000 | 63,960 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.987 | 21,080 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.986 | 18,180 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.982 | 0 |
| 44816653 | Placental growth factor [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.981 | 0 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.978 | 3,940 |
| 43533584 | Insulin-like growth factor-I [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.969 | 156,640 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.964 | 14,460 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.964 | 0 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.962 | 15,340 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.945 | 54,260 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.939 | 14,770 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.937 | 15,729,290 |
| 3009966 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mg/L | 0.937 | 28,910,310 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 397,450 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.935 | 576,000 |
| 3003398 | Neutrophil Cytoplasmic Ab atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.933 | 31,030 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.930 | 121,560 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.930 | 193,180 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 4,600 |
| 3000391 | Complement C1 esterase inhibitor.functional [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.926 | 1,780 |
| 3004339 | Complement C1 esterase inhibitor.functional [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 13,380 |
| 3014941 | Methadone [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.921 | 260,110 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.920 | 2,510 |
| 3034447 | Opiates [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.920 | 84,550 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.919 | 0 |
| 3051872 | Methadone [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.916 | 0 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3036165 | Opiates [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.914 | 0 |
| 3016361 | Cannabinoids [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.913 | 0 |
| 3000756 | Opiates [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.912 | 0 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 3039655 | Complement C1 esterase inhibitor bound Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.911 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.909 | 3,110,520 |
| 3036758 | Complement C1 esterase inhibitor [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.909 | 0 |
| 44787012 | Nitric oxide [Moles/volume] in Exhaled gas | LOINC | TRUE | umol/L | 0.909 | 63,810 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.909 | 188,700 |
| 3023659 | Complement C1 esterase inhibitor.functional/Complement C1 esterase inhibitor.total in Serum or Plasma | LOINC | TRUE | % | 0.908 | 19,650 |
| 3013041 | Opiates [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.906 | 319,260 |
| 40769760 | Cannabinoids synthetic [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.905 | 17,350 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.904 | 42,820 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.903 | 2,606,180 |
| 3003131 | Neutrophil cytoplasmic Ab.classic.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.902 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.900 | 9,850 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.899 | 6,300 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3043568 | Methadone+Metabolite [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.898 | 0 |
| 44816554 | Opiates [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.896 | 20,840 |
| 3032223 | Cannabinoids [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.893 | 0 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.892 | 9,729,720 |
| 37174072 | Complement C1 esterase inhibitor mass concentration in plasma | SNOMED | TRUE |  | 0.892 | 0 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.891 | 8,070 |
| 3023817 | Cannabinoids [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.891 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.891 | 6,580,830 |
| 43055018 | Methadone [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.889 | 20,140 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3008221 | Opiates positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.888 | 0 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.887 | 155,360 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 1092282 | Methadone Confirmatory panel - Urine | LOINC | TRUE |  | 0.884 | 0 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 817,620 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.883 | 25,430,930 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.881 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3025552 | Complement C1 esterase inhibitor free IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.877 | 1,440 |
| 3006448 | Complement C1 esterase inhibitor bound IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.875 | 0 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.874 | 3,902,940 |
| 3007361 | Insulin-like growth factor-I [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3002818 | Complement C1s [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3023286 | Complement C1 esterase inhibitor bound IgM Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 0 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.866 | 14,810 |
| 43055010 | Cannabinoids synthetic [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.864 | 14,150 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.864 | 0 |
| 3017703 | Fasting glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3007922 | Insulin-like growth factor-I [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.861 | 447,590 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.859 | 4,080 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.858 | 298,720 |
| 3036477 | Cannabinoids positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.858 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.857 | 0 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 124,476,490 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 3043414 | Insulin-like growth factor binding protein 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.854 | 0 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3047107 | Calcium [Mass/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mg/L | 0.852 | 734,480 |
| 3031767 | Vascular endothelial growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.851 | 16,400 |
| 3012131 | Cannabinoids [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.850 | 1,600,880 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.848 | 20,704,000 |
| 3045532 | Bacteria [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.846 | 0 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 0.845 | 1,849,520 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.845 | 48,660 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.844 | 439,500 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.842 | 6,801,420 |
| 3030970 | Complement C1s actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.840 | 0 |
| 3034962 | Glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.839 | 105,889,160 |
| 3007393 | Calcium/Albumin [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.839 | 26,150 |
| 3033186 | Complement C1 esterase inhibitor.functional [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.839 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 1092005 | Glucose [Mass/volume] in Venous blood by Glucometer | LOINC | TRUE | mg/L | 0.838 | 0 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.836 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 3042871 | Bacteria [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.833 | 3,160 |
| 46235359 | Vascular endothelial growth factor A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.833 | 17,700 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 1091312 | Glucose [Mass/volume] in Arterial blood by Glucometer | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3044000 | Complement C1r actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.832 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.831 | 0 |
| 37020879 | Carbon monoxide [Mass/volume] in Air | LOINC | TRUE | /10*6 | 0.830 | 0 |
| 3034739 | Osmolality of Serum or Plasma by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.829 | 13,986,230 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.828 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.824 | 0 |
| 37174403 | sFlt-1 (soluble fms-like tyrosine kinase 1)/PlGF (placental growth factor) mass concentration ratio in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.822 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.822 | 0 |
| 1616748 | Vascular endothelial growth factor C [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.821 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.820 | 0 |
| 3015093 | Bacteria [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.818 | 8,220 |
| 37162939 | Fractional concentration of nitric oxide in exhaled breath | SNOMED | TRUE |  | 0.817 | 0 |
| 42529047 | Vascular endothelial growth factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 0 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 37174203 | Calcium adjusted molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 1617671 | Fibroblast growth factor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.813 | 0 |
| 3037766 | Nitrogen [Mass/volume] in Exhaled gas | LOINC | TRUE |  | 0.813 | 0 |
| 40762874 | Glucose [Moles/volume] in Capillary blood by Glucometer --7 AM specimen | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.812 | 288,870 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.812 | 1,440,160 |
| 37170350 | Calcium adjusted molar concentration in plasma | SNOMED | TRUE |  | 0.811 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.809 | 0 |
| 3046121 | Yeast.hyphae [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.809 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 37174160 | Complement C1 esterase inhibitor, functional percent in plasma | SNOMED | TRUE |  | 0.807 | 0 |
| 3032782 | Calcium.ionized/Calcium.total corrected for albumin in Serum or Plasma | LOINC | TRUE | % | 0.807 | 0 |
| 1469562 | Drug toxicology panel - Specimen | LOINC | TRUE |  | 0.805 | 0 |
| 3965452 | Osmolality of Arterial blood by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.804 | 0 |
| 4182565 | Diurnal variation of peak expiratory flow rate | SNOMED | TRUE |  | 0.802 | 0 |
| 3046905 | Bacteria [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.802 | 1,030 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 4218581 | Osmolality measurement, calculated | SNOMED | TRUE |  | 0.799 | 29,870 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.797 | 0 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.793 | 93,320 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.793 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3005470 | Maximum expiratory gas flow Respiratory system airway --post therapy | LOINC | TRUE |  | 0.792 | 0 |
| 3964627 | Osmolality of Venous blood by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.792 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.791 | 3,700 |
| 1617162 | Platelet-derived growth factor B+BB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.790 | 0 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.788 | 1,465,220 |
| 3019794 | Maximum expiratory gas flow Respiratory system airway by Peak flow meter --post therapy | LOINC | TRUE |  | 0.788 | 0 |
| 4238668 | Drug of abuse, qualitative screen | SNOMED | TRUE |  | 0.788 | 0 |
| 42528767 | Chromosome painting analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.787 | 0 |
| 46235198 | Antipsychotics drug panel - Urine by Screen method | LOINC | TRUE |  | 0.787 | 0 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.786 | 86,190 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.785 | 0 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.784 | 340,180 |
| 21492672 | Hepatocyte growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.783 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.782 | 3,590 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.781 | 27,900 |
| 3002728 | Epidermal growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.781 | 57,770 |
| 3043729 | Maximum expiratory gas flow Respiratory system airway | LOINC | TRUE |  | 0.781 | 1,590 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 37473904 | Insulin-like growth factor 1 mass concentration in serum | SNOMED | FALSE |  | 0.780 | 0 |
| 3053274 | Subtelomere analysis [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.778 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.778 | 15,520 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.778 | 0 |
| 40762358 | Karyotype [Identifier] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.778 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.777 | 817,190 |
| 3020057 | Protein [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.775 | 1,940 |
| 1988866 | Antipsychotics drug panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.775 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.774 | 0 |
| 1988185 | Stimulants drug panel - Urine by Screen method | LOINC | TRUE |  | 0.773 | 0 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.772 | 5,030 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 42868465 | Maximum expiratory gas flow Respiratory system airway --post bronchodilation | LOINC | TRUE |  | 0.770 | 11,080 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.769 | 61,170 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3023329 | Maximum expiratory gas flow Respiratory system airway by Peak flow meter | LOINC | TRUE |  | 0.766 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 44816886 | Osteocalcin [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.765 | 0 |
| 40758432 | Fungus [Presence] in Skin by KOH preparation | LOINC | TRUE |  | 0.765 | 0 |
| 3043217 | Albumin [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.764 | 0 |
| 40758447 | Fungus [Presence] in Bronchial specimen by KOH preparation | LOINC | TRUE |  | 0.763 | 24,540 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.762 | 5,086,180 |
| 40758436 | Fungus [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.761 | 0 |
| 44806451 | Calculated osmolarity measurement | SNOMED | TRUE |  | 0.760 | 0 |
| 1988607 | Carbon monoxide [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.759 | 0 |
| 42528497 | Personal best peak expiratory gas flow Respiratory system airway | LOINC | TRUE |  | 0.759 | 0 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.758 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3038563 | Respiratory rate --post exercise | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3000853 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --1.5 hours post XXX challenge | LOINC | TRUE | ug/L | 0.755 | 0 |
| 1469516 | Myelodysplastic neoplasm chromosome analysis in Blood or Marrow by FISH | LOINC | TRUE |  | 0.754 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 21493444 | Maximum expiratory pressure Respiratory system --post bronchodilation | LOINC | TRUE |  | 0.754 | 0 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.753 | 7,890 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 1616954 | Amphetamines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.752 | 0 |
| 4020714 | Drug, confirmation assay | SNOMED | TRUE |  | 0.752 | 1,600,860 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.752 | 1,250 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 36032404 | Carbon monoxide/Gas total corrected for ambient CO Exhaled gas --at end expiration | LOINC | TRUE |  | 0.751 | 0 |
| 3021344 | Bacteria [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.750 | 1,110 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.750 | 10,800 |
| 36031807 | Fractional concentration of exhaled nitric oxide | LOINC | TRUE |  | 0.749 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.749 | 2,430 |
| 42868463 | Maximum expiratory gas flow Respiratory system airway Predicted | LOINC | TRUE |  | 0.747 | 0 |
| 3017380 | Methane [Mass/volume] in Exhaled gas | LOINC | TRUE |  | 0.742 | 0 |
| 42869549 | Maximum expiratory gas flow Respiratory system airway --pre therapy | LOINC | TRUE |  | 0.741 | 0 |
| 42868467 | Maximum expiratory gas flow/Predicted maximum expiratory gas flow Respiratory system airway --post bronchodilation | LOINC | TRUE |  | 0.740 | 8,640 |
| 3044378 | FEV1 --10 minutes post exercise | LOINC | TRUE |  | 0.739 | 0 |
| 3046526 | FEV1 --5 minutes post exercise | LOINC | TRUE |  | 0.738 | 0 |
| 21490649 | Peak inspiratory flow Respiratory system airway | LOINC | TRUE |  | 0.735 | 0 |
| 21490559 | Maximum expiratory gas flow Respiratory system airway --on ventilator | LOINC | TRUE |  | 0.735 | 0 |
| 46236997 | Fibers [Presence] in Body fluid | LOINC | TRUE |  | 0.734 | 0 |
| 42868464 | Maximum expiratory gas flow Respiratory system airway --pre bronchodilation | LOINC | TRUE |  | 0.734 | 41,880 |
| 3033545 | Rheumatoid factor [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.734 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3052625 | Hemoglobin [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.731 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 3966389 | Mitochondrial metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.727 | 0 |
| 3003246 | Oxygen [Partial pressure] in Exhaled gas | LOINC | TRUE | mm[Hg] | 0.722 | 0 |
| 3011550 | Carboxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 260,670 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.721 | 0 |
| 40480257 | Measurement of expired nitric oxide | SNOMED | TRUE |  | 0.721 | 9,518,850 |
| 3005920 | Turbidity [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.721 | 156,630 |
| 1001633 | Methane/Expired gas [Volume Fraction] in Exhaled gas --post dose carbohydrate | LOINC | TRUE | /10*6 | 0.721 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.719 | 0 |
| 3028338 | Mesothelial cells [Presence] in Cerebral spinal fluid by Light microscopy | LOINC | TRUE |  | 0.717 | 0 |
| 3012178 | Ethanol [Mass/volume] in Exhaled gas | LOINC | TRUE | mg/L | 0.717 | 25,840 |
| 42868466 | Maximum expiratory gas flow/Predicted maximum expiratory gas flow Respiratory system airway --pre bronchodilation | LOINC | TRUE |  | 0.713 | 34,140 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 646943 | Cough peak flow Respiratory system airway | LOINC | FALSE |  | 0.712 | 0 |
| 21490824 | Nitric oxide [VFr/PPres] Gas delivery system | LOINC | TRUE |  | 0.710 | 0 |
| 21490812 | Nitric oxide [VFr/PPres] Gas delivery system.expiratory limb --during expiration | LOINC | TRUE |  | 0.709 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 745556 | Obstetrics (preeclampsia), sflt-1/plgf ratio, immunoassay, utilizing serum or plasma, reported as a value (Deprecated) | CPT4 | TRUE |  | 0.708 | 0 |
| 21493443 | Maximum expiratory pressure Respiratory system --pre bronchodilation | LOINC | TRUE |  | 0.707 | 3,500 |
| 3964942 | Vitamin B3 and metabolites panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.707 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 1616827 | Angiopoietin receptor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.699 | 0 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 2,101,220 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 40762372 | US Heart Transthoracic | LOINC | TRUE |  | 0.697 | 11,020 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 36203319 | US Heart Transesophageal | LOINC | TRUE |  | 0.694 | 0 |
| 21490806 | Nitric oxide [VFr/PPres] Airway adaptor | LOINC | TRUE |  | 0.692 | 0 |
| 36769336 | Heart | Cancer Modifier | TRUE |  | 0.689 | 0 |
| 21490828 | Nitric oxide [VFr/PPres] Airway adaptor --at end expiration | LOINC | TRUE |  | 0.687 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 21492520 | Carnitine biosynthesis intermediates panel - Serum or Plasma | LOINC | TRUE |  | 0.684 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.650 | 4,632,130 |
| 3047123 | Acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.645 | 104,100 |
| 3037023 | Hydrocarbon and Oxygenated Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.644 | 0 |
| 3025200 | Comprehensive metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.642 | 159,590 |
| 21492522 | Carnitine biosynthesis intermediates panel - Urine | LOINC | TRUE |  | 0.641 | 0 |
| 36768345 | Heart / mediastinum | Cancer Modifier | TRUE |  | 0.602 | 0 |
| 4265708 | Temperature of skin | SNOMED | TRUE |  | 0.588 | 1,922,310 |
| 1988187 | Weight of Heart | LOINC | TRUE | g | 0.583 | 0 |
| 4051958 | Heart sound | SNOMED | TRUE |  | 0.577 | 0 |
| 21490585 | Toe temperature | LOINC | TRUE |  | 0.573 | 0 |
| 21493955 | Temperature of Extremity | LOINC | TRUE |  | 0.572 | 0 |
| 40762168 | Heart Cross-sectional, transverse [Area] by US | LOINC | TRUE |  | 0.556 | 0 |
| 40762216 | Heart valve Jet cross-section [Area] by US | LOINC | TRUE |  | 0.549 | 0 |
| 44802592 | Semmes-Weinstein monofilament score | SNOMED | TRUE |  | 0.546 | 0 |
| 3043501 | Temperature of Skin palpation | LOINC | TRUE |  | 0.543 | 0 |
| 3006978 | Fetal Heart Activity US | LOINC | TRUE |  | 0.539 | 0 |
| 40762169 | Heart cross-sectional, transverse/Thorax, transverse by US | LOINC | TRUE |  | 0.535 | 0 |
| 21490584 | Finger temperature | LOINC | TRUE |  | 0.529 | 0 |
| 3025163 | Tympanic membrane temperature | LOINC | TRUE |  | 0.519 | 0 |
| 21490591 | Skin temperature --in microenvironment | LOINC | TRUE |  | 0.517 | 0 |
| 4093109 | Electrocochleography threshold measurement | SNOMED | TRUE |  | 0.517 | 0 |
| 4265702 | Temperature of foot | SNOMED | TRUE |  | 0.517 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6577 | -hematologisenpotilaandiagnoosivaiheenfish-tutkimus |  |  | 156 | 145 | 100% | name | 100 |  |  | N[28] |  |  |  |  |  | Chromosome analysis [Interpretation] in Specimen by Fluorescence in situ hybridization (FISH) |
| 6578 | -sieni,natiivivalmiste |  |  | 244 | 205 | 100% | name | 100 |  |  | N[211] | NEG 54% |  |  |  |  | Fungi [Presence] in Specimen by Wet mount |
| 6579 | b-fishhem |  |  | 134 | 118 | 100% | name | 100 |  |  |  |  | B -Hematologinen fluoresenssi in situ hybridisaatio, veri |  | Blood |  | Chromosome analysis [Interpretation] in Blood by Fluorescence in situ hybridization (FISH) |
| 6580 | b-hematologisenpotilaanperuskaryotyypinmääritys |  |  | 194 | 189 | 100% | name | 100 |  |  | N[38] |  |  |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 6581 | bm-fishhem |  |  | 430 | 347 | 98% | name | 100 |  |  |  |  | Bm-Hematologinen fluoresenssi in situ hybridisaatio, luuydin |  | Bone marrow |  | Chromosome analysis [Interpretation] in Bone marrow by Fluorescence in situ hybridization (FISH) |
| 6582 | fl-baktna |  |  | 154 | 140 | 100% | name | 100 |  |  |  | POS 81%, NEG 19% |  | Bakteeri, natiivivalmiste | Vaginal discharge |  | Bacteria [Presence] in Vaginal fluid by Wet mount |
| 6583 | glukoosinpikamittaus | 1 | 1 | 987 | 427 | 69% | name+unit+values | 0 | [5.4, 5.8, 6.2, 6.7, 7.3, 8.1, 8.9, 10.1, 11.4] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood by Glucometer |
| 6584 | glukoosinpikamittaus |  |  | 446 | 124 | 31% | name+values | 0 | [5.3, 5.9, 6.7, 7.4, 8.2, 9.2, 10.7, 12.3, 15.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood by Glucometer |
| 6585 | hemoglobiininpikamittaus | g/l | g/l | 157 | 125 | 100% | name+unit+values | 0 | [82, 95, 106, 115, 121, 127, 133, 140, 152] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 6586 | huumeseula(amfet,bents,opiaat,kannab,koka) |  |  | 129 | 120 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel - Specimen |
| 6587 | insuliininkaltainenkasvutekijä1 | nmol/l | nmol/l | 226 | 154 | 100% | name+unit+values | 0 | [7, 10, 11, 13, 15, 17, 20, 24, 29] |  |  |  |  |  |  |  | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma |
| 6588 | insuliininkaltainenkasvutekijä1,sd-score,seerumi |  |  | 177 | 118 | 100% | name+values | 2.26 | [-2.3, -1.8, -1.5, -0.8, -0.3, 0.3, 0.6, 1.2, 2.2] |  | A[44] |  |  |  |  |  | Insulin-like growth factor-I [Z-score] in Serum |
| 6589 | kannabis,varmistus |  |  | 113 | 39 | 100% | name | 100 |  |  |  | POS 81% |  |  |  |  | Cannabinoids [Presence] in Specimen by Confirmatory method |
| 6590 | kemiallinenseulontapika,valinnanvapauskokeilu |  |  | 124 | 121 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 6591 | no-ex | ppb | ppb | 349 | 237 | 9% | name+unit+values | 0 | [8, 11, 13, 15, 18, 22, 28, 36, 58] |  | H[34] |  | Uloshengityskaasun typpioksidi |  |  |  | Nitric oxide [Volume Fraction] in Exhaled gas |
| 6592 | no-ex |  |  | 3488 | 2256 | 91% | name | 99.63 |  |  | N[122] |  | Uloshengityskaasun typpioksidi |  |  |  | Nitric oxide [Volume Fraction] in Exhaled gas |
| 6593 | näytteenottomaksuvalinnanvapauskokeilu65v. |  |  | 362 | 316 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6594 | p-c1inh | g/l | g/l | 188 | 171 | 84% | name+unit+values | 0 | [0.21, 0.23, 0.25, 0.26, 0.28, 0.3, 0.33, 0.34, 0.38] | AF[0.15,0.45] AM[0.15,0.45] | N[18];A[6] |  | P -C1-Esteraasin inhibiittori |  | Plasma |  | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 6595 | p-c1inhbk | % | % | 1496 | 1236 | 87% | name+unit+values | 0.07 | [78, 91, 99, 105, 111, 118, 125, 131, 144] | AF[70,130] AM[70,] | N[123];A[85];H[23] |  | P -C1-Esteraasin inhibiittori, aktiivisuus |  | Plasma |  | Complement C1 esterase inhibitor.functional [Actual/normal] in Serum or Plasma |
| 6596 | p-c1inhbk |  |  | 213 | 196 | 12% | name+values | 61.03 | [73, 86, 95, 101, 110, 113, 118, 128, 139] | AF[70,] AM[70,] | N[12];A[20] | ABOVE 23% | P -C1-Esteraasin inhibiittori, aktiivisuus |  | Plasma |  | Complement C1 esterase inhibitor.functional [Actual/normal] in Serum or Plasma |
| 6597 | p-ca-albk(laskennallinentutkimus) | mmol/l | mmol/l | 161 | 138 | 100% | name+unit+values | 0 | [2.31, 2.35, 2.39, 2.41, 2.44, 2.45, 2.47, 2.5, 2.53] | AF[2.15,2.51] AM[2.15,2.51] | N[138];A[23] |  |  |  | Plasma |  | Calcium.albumin adjusted [Moles/volume] in Serum or Plasma |
| 6598 | p-inr(pikamittari) |  |  | 481 | 69 | 100% | name+values | 0.42 | [1.7, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] |  |  |  |  |  | Plasma |  | INR in Blood by Coagulation assay |
| 6599 | p-ldl-kolesteroli,suoramittaus | mmol/l | mmol/l | 191 | 162 | 100% | name+unit+values | 0 | [2.2, 2.4, 2.8, 3, 3.3, 3.6, 3.8, 4.2, 4.5] |  | N[77];A[114] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 6600 | patologianlaskutus,päijät-häme |  |  | 167 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6601 | patologianlisälausunto |  |  | 117 | 107 | 100% | name | 100 |  |  | N[51] |  |  |  |  |  |  |
| 6602 | patologianlisävastaus |  |  | 111 | 64 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6603 | pco-ex |  |  | 344 | 305 | 100% | name | 100 |  |  |  |  | Uloshengityskaasun hiilimonoksidipitoisuus |  |  |  | Carbon monoxide [Volume Fraction] in Exhaled gas |
| 6604 | pef-ras |  |  | 266 | 239 | 100% | name | 100 |  |  |  |  | Uloshengityksen huippuvirtaus, sarjamittaus, rasituskoe |  |  |  | Peak expiratory flow [Volume/time] Respiratory system --post exercise |
| 6605 | pt-pef |  |  | 126 | 90 | 52% | name | 100 |  |  | N[20] |  |  | Uloshengityksen huippuvirtaus | Patient |  | Peak expiratory flow [Volume/time] Respiratory system |
| 6606 | pt-potilastap.kliinispatologinenkäsittelyeilisälaus |  |  | 159 | 82 | 100% | name | 100 |  |  | A[92] |  |  |  | Patient |  |  |
| 6607 | pt-potilastapkliinispat.käsitt.kokous,eilisälau |  |  | 192 | 144 | 100% | name | 100 |  |  | A[127] |  |  |  | Patient |  |  |
| 6608 | pt-st-temp |  |  | 117 | 113 | 100% | name | 100 |  |  |  |  | Pt-Terminen tuntokynnysmittaus |  | Patient |  | Thermal sensory threshold |
| 6609 | pt-sydämenkattavarakenteellinenjatoiminnallinenuä(fm1ee) |  |  | 306 | 250 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | US Heart |
| 6610 | pt-uloshengityksenhuippuvirtaus,vuorokausivaihtelunseuranta |  |  | 474 | 410 | 100% | name | 100 |  |  | N[474] |  |  |  | Patient |  | Peak expiratory flow diurnal variation Respiratory system |
| 6611 | s-anca,perinukleaarinenvärjäytymiskuvio |  |  | 461 | 377 | 98% | name | 100 |  |  | N[40] | BELOW 1% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence |
| 6612 | s-anca,sytoplasminenvärjäytymiskuvio |  |  | 467 | 380 | 100% | name | 100 |  |  | N[44] | BELOW 2% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Presence] in Serum by Immunofluorescence |
| 6613 | s-c1inh | g/l | g/l | 1672 | 1394 | 79% | name+unit+values | 0.12 | [0.23, 0.25, 0.27, 0.28, 0.3, 0.31, 0.33, 0.35, 0.4] | AF[0.21,0.39] AM[0.2,0.45] | N[449];A[90];L[26];H[27] |  | S -C1-Esteraasin inhibiittori |  | Serum |  | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 6614 | s-c1inh |  |  | 438 | 362 | 21% | name+values | 10.05 | [0.22, 0.25, 0.26, 0.28, 0.29, 0.31, 0.33, 0.35, 0.38] | AF[0.2,0.45] AM[0.2,0.45] | N[14];A[19] |  | S -C1-Esteraasin inhibiittori |  | Serum |  | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 6615 | s-c1inhbk | % | % | 462 | 415 | 95% | name+unit+values | 0 | [88, 97, 100, 105, 107, 109, 114, 117, 123] | AF[67,130] | N[309];L[13] |  | S -C1-Esteraasin inhibiittori, aktiivisuus |  | Serum |  | Complement C1 esterase inhibitor.functional [Actual/normal] in Serum or Plasma |
| 6616 | s-fit/pgf |  |  | 164 | 123 | 100% | name+values | 0 | [6, 9, 18, 27, 38, 57, 69, 108, 138] |  | N[27] |  | S -Endoteelikasvutekijän liukoisen reseptorin (S -sFlt-1) ja plasentaalisen kasvutekijän (S -PlGF) suhde |  | Serum |  | Fms-like tyrosine kinase-1 soluble/Placental growth factor [Mass Ratio] in Serum or Plasma |
| 6617 | s-igf1 | nmol/l | nmol/l | 10402 | 4140 | 97% | name+unit+values | 0.03 | [9, 12, 15, 17, 20, 22.1, 26, 31, 41] | AF[6,30] AM[7,33] | N[2359];A[914];L[158];H[326] |  | S -Insuliinin kaltainen kasvutekijä 1 |  | Serum |  | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma |
| 6618 | s-igf1 |  |  | 370 | 311 | 3% | name+values | 45.41 | [11, 14, 16, 18, 21, 23, 25, 28, 32] | AF[5,30] AM[9,35] | N[12];A[46];L[13] | BELOW 15% | S -Insuliinin kaltainen kasvutekijä 1 |  | Serum |  | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma |
| 6619 | s-nightingale-mittaus |  |  | 267 | 245 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Metabolomics panel - Serum by NMR |
| 6620 | s-pigf | ng/l | ng/l | 193 | 142 | 100% | name+unit+values | 0 | [51, 66.5, 85.5, 109, 129, 152.7, 193, 264, 380] |  | N[27] |  | S -Plasentaalinen kasvutekijä |  | Serum |  | Placental growth factor [Mass/volume] in Serum or Plasma |
| 6621 | se-likvo-o |  |  | 136 | 113 | 95% | name | 100 |  |  | N[13] |  | Se-Selkäydinnesteen osoitus (kval) |  | Secretion | Qualitative test (also semi-quantitative) | Cerebrospinal fluid [Presence] in Body fluid |
| 6622 | spirometria,tavall.dyn.aikatilavuusmittaus |  |  | 111 | 108 | 100% | name | 100 |  |  |  |  |  |  |  |  | Spirometry panel |
| 6623 | työpaikanhuumetutkimus6a(amfetamiini,bentsodiatsepiinit,buprenorfiini,kannabis,kokaiini,opi |  |  | 108 | 100 | 100% | name | 100 |  |  | N[108] |  |  |  |  |  | Drugs of abuse screen panel |
| 6624 | u-huum6a:amfetamiinit,bentsodiatsepiinit,buprenorfiini,kannabis,kokaiinijaopiaatit.vainsop. |  |  | 219 | 208 | 100% | name | 100 |  |  | N[219] | NEG 92% |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 6625 | u-huume-jalääkeaineseulonta,laaja(seulontajavarmistus) |  |  | 204 | 68 | 100% | name | 100 |  |  |  | NEG 12% |  |  | Urine |  | Drugs and medications screen panel - Urine |
| 6626 | u-huume-jalääkeainetutkimus,laaja,varmistus |  |  | 329 | 183 | 100% | name | 100 |  |  | N[9] | NEG 8% |  |  | Urine |  | Drugs and medications confirmation panel - Urine |
| 6627 | u-kemseul,kemiallisetosoituskokeet |  |  | 418 | 276 | 100% | name | 100 |  |  | N[308] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 6628 | u-metadct |  |  | 374 | 132 | 100% | name | 100 |  |  | N[46];A[45] | POS 17%, NEG 48% | U -Metadoni, varmistus |  | Urine |  | Methadone [Presence] in Urine by Confirmatory method |
| 6629 | u-opiaact |  |  | 248 | 167 | 100% | name | 100 |  |  | N[17];A[13] | POS 21%, NEG 20% | U -Opiaatit, varmistus |  | Urine |  | Opiates [Presence] in Urine by Confirmatory method |
| 6630 | u-osmolaliteettilaskennallinenosatutkuf1000 | mosm/kgh2o | mosm/kgh2o | 144 | 107 | 100% | name+unit+values | 0 | [327, 376, 423, 459, 489, 546, 606, 662, 733] |  | N[49];A[10] |  |  |  | Urine |  | Osmolality in Urine by calculation |

