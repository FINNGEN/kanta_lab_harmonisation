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
Here is group 1035.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 11,270 |
| 42870529 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mmol/L | 1.000 | 316,650 |
| 3027018 | Heart rate | LOINC | TRUE |  | 1.000 | 821,913,490 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 1.000 | 216,800 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 1,086,600 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 1.000 | 1,136,100 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3044539 | Alkaline phosphatase.intestinal [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 1.000 | 35,050 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 15,300 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 1.000 | 6,430 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 174,950 |
| 3017906 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.966 | 5,070 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.956 | 0 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.955 | 15,257,480 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.951 | 0 |
| 3009966 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mg/L | 0.937 | 28,910,310 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.935 | 3,119,440 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.931 | 30,610 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.930 | 15,780 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 33,370 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 3044478 | Alkaline phosphatase.intestinal+renal [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.922 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.921 | 130,020 |
| 1091027 | Streptococcus pyogenes DNA [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 0 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 0.921 | 993,040 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 233,686,740 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.909 | 3,110,520 |
| 3003736 | Streptococcus agalactiae [Presence] in Cervix by Organism specific culture | LOINC | TRUE |  | 0.902 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.901 | 0 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.899 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.898 | 0 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 196,250 |
| 3049318 | Spermatozoa Motile/Spermatozoa in Semen --post washing | LOINC | TRUE | % | 0.898 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.897 | 5,460 |
| 3018201 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.897 | 73,410 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.896 | 3,960 |
| 3002638 | Streptococcus agalactiae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.896 | 182,970 |
| 40757361 | Cell count and Diff panel with Gluc and Prot - Cerebral spinal fluid | LOINC | TRUE |  | 0.893 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.892 | 16,160 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.889 | 96,860 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.887 | 64,100 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.886 | 0 |
| 43055441 | Streptococcus agalactiae [Presence] in Vag+Rectum by Organism specific culture | LOINC | TRUE |  | 0.886 | 195,930 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 17,390 |
| 3047233 | Neisseria sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.880 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.878 | 225,450 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.876 | 4,280 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.875 | 3,361,380 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 667,050 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.873 | 0 |
| 40757365 | Cell count and Diff panel with Gluc and Prot - Body fluid | LOINC | TRUE |  | 0.872 | 0 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.871 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3010629 | Chlamydia sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.868 | 0 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.868 | 0 |
| 3019512 | Cardiac stress study Procedure | LOINC | TRUE |  | 0.867 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.866 | 18,074,310 |
| 3053028 | Streptococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.866 | 5,980 |
| 3048658 | Spermatozoa Motile [Presence] in Semen --post washing | LOINC | TRUE |  | 0.864 | 0 |
| 3044715 | Alkaline phosphatase.liver [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 37020272 | Bordetella sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.862 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 0.860 | 12,620 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.858 | 298,720 |
| 40771492 | Microscopic observation [Identifier] in Urine by KOH preparation | LOINC | TRUE |  | 0.857 | 0 |
| 3042479 | Alkaline phosphatase.bone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.857 | 2,200 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 124,476,490 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 3048015 | Spermatozoa [#/volume] in Semen --pre washing | LOINC | TRUE | 10*9/L | 0.856 | 0 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3044696 | Spermatozoa Progressive [Presence] in Semen --post washing | LOINC | TRUE |  | 0.855 | 0 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.855 | 0 |
| 4241221 | Cell count, body fluid | SNOMED | TRUE |  | 0.855 | 2,502,160 |
| 3040034 | Microscopic observation [Identifier] in Urine by Wright stain | LOINC | TRUE |  | 0.854 | 0 |
| 3051433 | Spermatozoa Motile/Spermatozoa in Semen --pre washing | LOINC | TRUE | % | 0.854 | 6,670 |
| 3040544 | Streptococcus agalactiae [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 3020990 | Alkaline phosphatase.intestinal/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.852 | 103,530 |
| 4014487 | Cell count, cerebrospinal fluid | SNOMED | TRUE |  | 0.852 | 57,690 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.852 | 0 |
| 3013103 | Diphtheria identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.851 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.851 | 60,350 |
| 3042721 | Spermatozoa Motile [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.850 | 0 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.847 | 29,610 |
| 3001546 | Streptococcus agalactiae [Presence] in Genital lochia by Organism specific culture | LOINC | TRUE |  | 0.847 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 1092286 | Streptococcus pyogenes exotoxin B speB gene [Presence] in Specimen | LOINC | TRUE |  | 0.845 | 0 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.844 | 652,380 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.842 | 0 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.842 | 41,320 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.841 | 7,670 |
| 4286658 | Cell count and differential, cerebrospinal fluid | SNOMED | TRUE |  | 0.841 | 135,040 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.838 | 0 |
| 3039488 | Alkaline phosphatase.intestinal 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.837 | 0 |
| 3024850 | Microscopic observation [Identifier] in Urine by Acid fast stain | LOINC | TRUE |  | 0.835 | 6,820 |
| 3042975 | Streptococcus sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.835 | 3,100 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 3039730 | Alkaline phosphatase.intestinal 3/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.834 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.834 | 0 |
| 3047120 | Alkaline phosphatase.liver+bone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.834 | 0 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.834 | 545,280 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.834 | 485,620 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.833 | 2,680 |
| 3004261 | Microscopic observation [Identifier] in Urine by Dark field examination | LOINC | TRUE |  | 0.833 | 0 |
| 3012475 | Bacteria identified in Throat by Culture | LOINC | TRUE |  | 0.833 | 765,930 |
| 3035799 | Herpes simplex virus identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.833 | 0 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 3011562 | Phosphoethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 6,980 |
| 4301868 | Pulse rate | SNOMED | TRUE |  | 0.830 | 402,059,520 |
| 40761178 | Urinalysis complete W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.829 | 1,649,240 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.828 | 4,300 |
| 3053312 | Staphylococcus aureus Panton-Valentine leukocidin gene [Presence] in Isolate or Specimen by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.827 | 139,050 |
| 3045292 | Spermatozoa Progressive [Presence] in Semen --pre washing | LOINC | TRUE |  | 0.827 | 0 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.826 | 211,150 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3049659 | Spermatozoa Motile [Presence] in Semen --pre washing | LOINC | TRUE |  | 0.826 | 0 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.824 | 17,590 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.824 | 267,200 |
| 4193927 | Cell count and differential, body fluid | SNOMED | TRUE |  | 0.823 | 0 |
| 42870590 | Cell count panel - Pericardial fluid | LOINC | TRUE |  | 0.822 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.821 | 58,160 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 0.821 | 10,420 |
| 3004206 | Cells Counted Total [#] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.820 | 215,500 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.820 | 0 |
| 3025472 | Microscopic observation [Identifier] in Body fluid by Wet preparation | LOINC | TRUE |  | 0.817 | 0 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 3025762 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.816 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 4212065 | Erythrocyte sedimentation rate measurement | SNOMED | TRUE |  | 0.816 | 9,435,020 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.812 | 1,129,550 |
| 3009769 | Streptococcus pyogenes rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.812 | 265,980 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 40771489 | Streptococcus pyogenes rRNA [Presence] in Throat by Probe | LOINC | TRUE |  | 0.811 | 6,310 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 4236249 | Stress echocardiography test interpretation | SNOMED | TRUE |  | 0.810 | 0 |
| 434481 | Erythrocyte sedimentation rate - finding | SNOMED | TRUE |  | 0.808 | 0 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.808 | 0 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.806 | 1,050 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.806 | 0 |
| 3015183 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells | LOINC | TRUE | mm/h | 0.804 | 20,843,310 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.803 | 131,020 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.803 | 18,259,490 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.802 | 69,690 |
| 3034578 | Cells Counted Total [#] in Body fluid | LOINC | TRUE | 1 | 0.802 | 111,490 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.801 | 989,750 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 37399247 | CSF (cerebrospinal fluid) cell count | SNOMED | TRUE |  | 0.797 | 0 |
| 3027241 | Phosphoethanolamine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.795 | 0 |
| 40481601 | Resting heart rate | SNOMED | TRUE |  | 0.792 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 4083070 | Acoustic reflectometry | SNOMED | TRUE |  | 0.783 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.781 | 1,540 |
| 40757457 | Phosphoethanolamine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.781 | 0 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.777 | 1,660 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.777 | 0 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.775 | 17,430 |
| 3001574 | Phosphoethanolamine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.774 | 0 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.772 | 6,330 |
| 3014424 | Cardiac echo study Procedure stress method | LOINC | TRUE |  | 0.772 | 0 |
| 4016246 | Erythrocyte sedimentation rate, automated | SNOMED | TRUE |  | 0.771 | 24,936,950 |
| 3044584 | Phosphoethanolamine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.770 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 4178181 | Heart rate response | SNOMED | TRUE |  | 0.769 | 0 |
| 4047151 | Beta-hemolytic Streptococcus culture | SNOMED | TRUE |  | 0.767 | 25,440 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 3013901 | Heart rate 1 hour | LOINC | TRUE |  | 0.755 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.755 | 0 |
| 3040891 | Heart rate --resting | LOINC | TRUE |  | 0.754 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.752 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 4015181 | Erythrocyte sedimentation rate, non-automated | SNOMED | TRUE |  | 0.751 | 15,837,600 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.751 | 0 |
| 3013707 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | LOINC | TRUE | mm/h | 0.746 | 9,827,300 |
| 3000996 | Heart rate method | LOINC | TRUE |  | 0.746 | 0 |
| 4013851 | Erythrocyte sedimentation rate within reference range | SNOMED | TRUE |  | 0.744 | 0 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.744 | 0 |
| 3010322 | Cardiac catheterization study | LOINC | TRUE |  | 0.736 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.734 | 2,673,820 |
| 4211232 | Semen analysis, motility and count | SNOMED | TRUE |  | 0.734 | 113,630 |
| 3040541 | Urinalysis other formed elements panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.733 | 0 |
| 3015006 | Heart rate 10 hour | LOINC | TRUE |  | 0.732 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 40757584 | Semen analysis test method | LOINC | TRUE |  | 0.726 | 0 |
| 3966397 | Mean heart rate | LOINC | TRUE |  | 0.726 | 0 |
| 4013526 | Erythrocyte sedimentation rate above reference range | SNOMED | TRUE |  | 0.722 | 2,573,400 |
| 3019251 | Erythrocyte sedimentation rate [Relative Velocity] in Red Blood Cells by Zetafuge | LOINC | TRUE |  | 0.717 | 1,150 |
| 21494998 | Respiratory assessment [Interpretation] | LOINC | TRUE |  | 0.717 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 42528675 | Summed stress score Myocardium SPECT | LOINC | TRUE |  | 0.674 | 0 |
| 4158471 | Respiratory function interpretation | SNOMED | TRUE |  | 0.674 | 0 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.672 | 0 |
| 1091995 | Prostate cancer risk [Likelihood] | LOINC | TRUE | 1 | 0.670 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 3037237 | Staphylococcus aureus toxic shock syndrome toxin 1 [Presence] in Specimen | LOINC | TRUE |  | 0.669 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.665 | 19,566,170 |
| 4319260 | Pulmonary stress testing | SNOMED | TRUE |  | 0.665 | 2,180 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 4181448 | Pharmacologic and exercise stress test | SNOMED | TRUE |  | 0.663 | 0 |
| 4213739 | Cardiovascular stress test using treadmill | SNOMED | TRUE |  | 0.659 | 270,820 |
| 36303716 | Staphylococcus lugdunensis sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.649 | 6,970 |
| 42528786 | Vital capacity [Volume] Respiratory system by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.649 | 0 |
| 3002054 | Staphylococcus aureus enterotoxin B [Presence] in Specimen | LOINC | TRUE |  | 0.648 | 0 |
| 42528785 | Vital capacity [Volume] Respiratory system by Spirometry --pre bronchodilation | LOINC | TRUE |  | 0.642 | 0 |
| 3048228 | Prostate cancer risk [Likelihood] by Estimated | LOINC | TRUE |  | 0.638 | 19,080 |
| 36660443 | Aggressive prostate cancer risk [Score] by Calculated by ExoDx | LOINC | TRUE | 1 | 0.638 | 0 |
| 36659989 | Staphylococcus aureus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.635 | 0 |
| 1176331 | Aggressive prostate cancer risk [Likelihood] in Serum or Plasma by Calculated.4Kscore | LOINC | TRUE | % | 0.634 | 1,480 |
| 37020305 | Staphylococcus lugdunensis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.632 | 1,010 |
| 36032325 | Staphylococcus lugdunensis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.630 | 5,810 |
| 3019657 | Heart rate 12 hour | LOINC | TRUE |  | 0.629 | 0 |
| 1091649 | Staphylococcus aureus DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.628 | 0 |
| 3036587 | Legionella pneumophila Ag [Presence] in Sputum | LOINC | TRUE |  | 0.628 | 0 |
| 3004625 | Vital capacity [Volume] Respiratory system by Spirometry | LOINC | TRUE |  | 0.627 | 0 |
| 44783056 | Spirometric lung age | SNOMED | TRUE |  | 0.626 | 0 |
| 3002777 | Forced vital capacity [Volume] Respiratory system by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.626 | 0 |
| 44809744 | QCancer prostate cancer risk | SNOMED | TRUE |  | 0.623 | 0 |
| 1617281 | Inspiratory capacity by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.618 | 0 |
| 40762226 | Heart.XXX Tissue velocity by US | LOINC | TRUE |  | 0.618 | 0 |
| 4167674 | Acoustic reflex testing | SNOMED | TRUE |  | 0.614 | 841,510 |
| 40762187 | Endocardial area by US | LOINC | TRUE |  | 0.609 | 0 |
| 21490845 | Respiratory rate by Acoustic measurement | LOINC | TRUE |  | 0.607 | 0 |
| 3011020 | Heart rate 8 hour | LOINC | TRUE |  | 0.601 | 0 |
| 3002473 | Heart rate measure duration | LOINC | TRUE |  | 0.599 | 0 |
| 4051958 | Heart sound | SNOMED | TRUE |  | 0.597 | 0 |
| 4283536 | Acoustic stimulation test | SNOMED | TRUE |  | 0.589 | 0 |
| 40769110 | Heart rate 10 minutes mean [palpation] | LOINC | TRUE |  | 0.589 | 0 |
| 4091884 | Sonotubometry | SNOMED | TRUE |  | 0.584 | 0 |
| 4091876 | Rudmose audiometry | SNOMED | TRUE |  | 0.583 | 0 |
| 724990 | Oncology (prostate) gene expression profile by real-time RT-PCR of 3 genes (ERG, PCA3, and SPDEF), urine, algorithm reported as risk score | CPT4 | TRUE |  | 0.582 | 27,770 |
| 3021659 | Heart rate 24 hour | LOINC | TRUE |  | 0.580 | 0 |
| 36769336 | Heart | Cancer Modifier | TRUE |  | 0.572 | 0 |
| 1635693 | Gleason Score 3+4 | Cancer Modifier | TRUE |  | 0.569 | 0 |
| 40297702 | Prostatic hypertrophy risk score | SNOMED | TRUE |  | 0.561 | 0 |
| 4091135 | Audioscan audiometry | SNOMED | TRUE |  | 0.560 | 0 |
| 4099247 | Electric response audiometry | SNOMED | TRUE |  | 0.554 | 44,510 |
| 1633601 | Pathological Gleason Score 3+4 | Cancer Modifier | TRUE |  | 0.553 | 0 |
| 709864 | Oncology (prostate), measurement of PCA3 and TMPRSS2-ERG in urine and PSA in serum following prostatic massage, by RNA amplification and fluorescence-based detection, algorithm reported as risk score | CPT4 | TRUE |  | 0.548 | 0 |
| 4237233 | Tympanometry testing | SNOMED | TRUE |  | 0.546 | 8,901,950 |
| 40769875 | Acoustic immittance [Pressure] Ear - right [PhenX] | LOINC | TRUE |  | 0.543 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1517 | -selvtyö |  |  | 362 | 337 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  |  |
| 1518 | -staupvl |  |  | 159 | 88 | 100% | name | 100 |  |  | N[43];A[6] |  |  |  |  |  | Staphylococcus aureus Panton-Valentine leukocidin [Presence] |
| 1519 | -straag-vt |  |  | 111 | 88 | 100% | name | 100 |  |  |  | POS 32%, NEG 68% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Specimen by Rapid immunoassay |
| 1520 | akustrhino |  |  | 256 | 254 | 100% | name | 100 |  |  |  |  |  |  |  |  | Acoustic rhinometry |
| 1521 | b-hspeth |  |  | 392 | 387 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 1522 | b-solusäi |  |  | 157 | 72 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 1523 | f-stafvi |  |  | 107 | 105 | 100% | name | 100 |  |  | A[6] |  |  |  | Feces |  | Staphylococcus aureus [Presence] in Stool by Organism specific culture |
| 1524 | fl-str-bvi |  |  | 130 | 117 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 1525 | fl-strb-vi |  |  | 112 | 96 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Vaginal discharge | Culture | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 1526 | l-segm | % | % | 135 | 83 | 39% | name+unit+values | 0 | [8, 17, 28, 36, 43, 48, 57, 65, 74] | AF[40,75] AM[40,75] | N[14];A[71] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 1527 | l-segm |  |  | 207 | 122 | 61% | name+values | 46.86 | [11, 20, 31, 40, 47, 53, 58, 65, 75] | AF[40,75] AM[40,75] | N[149] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 1528 | li-solut,1.putki |  |  | 405 | 339 | 100% | name | 100 |  |  | N[81] |  |  |  | Cerebrospinal fluid |  | Cell count panel - Cerebral spinal fluid |
| 1529 | li-solut,3.putki |  |  | 370 | 314 | 100% | name | 100 |  |  | N[72] |  |  |  | Cerebrospinal fluid |  | Cell count panel - Cerebral spinal fluid |
| 1530 | li-säilyt |  |  | 238 | 202 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 1531 | p-sldl | mmol/l | mmol/l | 2970 | 947 | 91% | name+unit+values | 0 | [1.5, 1.8, 2.1, 2.3, 2.6, 2.9, 3.2, 3.5, 4.1] | AF[0,3] AM[0,3] | N[1877];A[68];H[968] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 1532 | p-sldl |  |  | 282 | 234 | 9% | name | 86.52 |  | AF[0,3] AM[0,3] | H[37] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 1533 | ps-str1vrk |  |  | 166 | 131 | 100% | name | 100 |  |  |  | NEG 41% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 1534 | ps-stra-o |  |  | 204 | 141 | 100% | name | 100 |  |  |  | POS 15%, NEG 78% |  |  | Pharyngeal secretion | Qualitative test (also semi-quantitative) | Streptococcus pyogenes [Presence] in Throat |
| 1535 | ps-straagp |  |  | 150 | 133 | 100% | name | 100 |  |  | N[28] | NEG 80% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 1536 | ps-stravt |  |  | 182 | 152 | 100% | name | 100 |  |  |  | NEG 57% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 1537 | ps-strtunn |  |  | 170 | 138 | 100% | name | 100 |  |  | A[38] | NEG 41% |  |  | Pharyngeal secretion |  | Streptococcus identified in Throat by Organism specific culture |
| 1538 | pt-sperma |  |  | 160 | 130 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Semen analysis panel |
| 1539 | pt-spirlau |  |  | 493 | 447 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry [Interpretation] |
| 1540 | pt-sppesu |  |  | 141 | 68 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spermatozoa in Semen --post wash |
| 1541 | pt-spr/thl |  |  | 164 | 119 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 1542 | pt-sthlm3 |  |  | 102 | 95 | 100% | name | 100 |  |  |  | POS 8%, NEG 11% |  |  | Patient |  | Stockholm3 prostate cancer risk [Interpretation] |
| 1543 | pt-sydperg |  |  | 117 | 117 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cardiac stress study |
| 1544 | pt-sydrasq |  |  | 197 | 197 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cardiac stress study |
| 1545 | pt-sydrtuä |  |  | 139 | 132 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Stress echocardiography study |
| 1546 | pt-syke | times/min | times/min | 159 | 146 | 100% | name+unit+values | 0 | [55, 60, 63, 67, 71, 74, 78, 83, 89] |  |  |  |  |  | Patient |  | Heart rate |
| 1547 | pt-säil |  |  | 194 | 186 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1548 | s-seerp |  |  | 167 | 61 | 100% | name | 100 |  |  | N[55] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 1549 | s-sldl | mmol/l | mmol/l | 2207 | 806 | 93% | name+unit+values | 0 | [1.7, 2.1, 2.4, 2.7, 3, 3.2, 3.5, 3.8, 4.2] | AF[1.7,4.7] | N[1958];L[156];H[93] |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 1550 | s-sldl |  |  | 177 | 158 | 7% | name | 100 |  |  |  |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 1551 | s-suoli | u/l | u/l | 116 | 105 | 92% | name+unit+values | 0 | [0, 0, 0, 0, 2.7, 5.3, 7.5, 12, 20.1] |  | H[21] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 1552 | s-suolist | u/l | u/l | 102 | 95 | 56% | name+unit+values | 0 | [2, 4, 5, 9, 10, 13, 15, 18, 28] |  | A[45] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 1553 | s-sydämenikä |  |  | 267 | 245 | 100% | name+values | 0 | [37, 42.7, 46.4, 49.9, 54.3, 57, 60.4, 64.3, 69.5] |  | H[9] |  |  |  | Serum |  | Heart age [Time] |
| 1554 | s-sänka |  |  | 102 | 76 | 100% | name+values | 0 | [2, 2, 4, 5, 7, 8, 12, 15, 36] | AF[0,30] AM[0,25] | N[91];A[11] |  |  |  | Serum |  | Erythrocyte sedimentation rate |
| 1555 | se-solut |  |  | 234 | 47 | 100% | name | 100 |  |  | N[23] |  |  | Solut | Secretion |  | Cell count panel - Body fluid |
| 1556 | solut,virtsa |  |  | 329 | 251 | 100% | name | 100 |  |  | N[53] |  |  |  |  |  | Urinalysis microscopic panel - Urine |
| 1557 | sp-suld |  |  | 332 | 118 | 100% | name | 100 |  |  | N[170] |  |  |  | Sperm / semen |  | Semen analysis panel |
| 1558 | spr-nla |  |  | 225 | 138 | 100% | name | 100 |  |  |  |  |  |  |  |  | Spirometry [Interpretation] |
| 1559 | sprv-helau |  |  | 398 | 333 | 100% | name | 100 |  |  | N[9] |  |  |  |  |  | Spirometry [Interpretation] |
| 1560 | sprvlaus |  |  | 226 | 156 | 100% | name | 100 |  |  |  |  |  |  |  |  | Spirometry [Interpretation] |
| 1561 | straag-vt |  |  | 212 | 184 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Specimen by Rapid immunoassay |
| 1562 | strepa |  |  | 406 | 291 | 100% | name | 100 |  |  | N[167] | POS 8%, NEG 49% |  |  |  |  | Streptococcus pyogenes [Presence] in Specimen |
| 1563 | strvi2.vrk |  |  | 490 | 307 | 100% | name | 100 |  |  |  | POS 4%, NEG 64% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture |
| 1564 | suolis-is | u/l | u/l | 630 | 570 | 56% | name+unit+values | 0 | [2, 3, 4, 6, 8, 10, 13, 19, 29] | AF[,12] AM[,12] | A[217] |  |  |  |  | Isoenzymes | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 1565 | suolis-is |  |  | 491 | 440 | 44% | name | 95.11 |  |  | A[15] | NEG 90% |  |  |  | Isoenzymes | Alkaline phosphatase.intestinal [Presence] in Serum or Plasma |
| 1566 | sydämenuä |  |  | 359 | 346 | 100% | name | 100 |  |  |  |  |  |  |  |  | Heart Ultrasound |
| 1567 | u-solut | e6/l | e6/l | 233 | 138 | 0% | name+unit+values | 0 | [0.2, 1, 1.2, 1.5, 1.8, 2.2, 2.8, 4.2, 7.8] | AF[,10] AM[,10] | N[180];H[23] |  | U -Solut |  | Urine |  | Cells [#/volume] in Urine |
| 1568 | u-solut |  |  | 603516 | 167215 | 100% | name | 99.98 |  | AM[0,15.1] | N[119353];A[355] | POS <1%, NEG <1%, BELOW <1% | U -Solut |  | Urine |  | Urinalysis microscopic panel - Urine |
| 1569 | u-solut,muut |  |  | 136 | 118 | 100% | name | 88.24 |  |  | N[95] |  |  |  | Urine |  | Microscopic observation [Identifier] in Urine sediment |
| 1570 | u-solut. |  |  | 355 | 295 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis microscopic panel - Urine |
| 1571 | u-solutsiskem.seul |  |  | 362 | 184 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis complete panel - Urine |
| 1572 | u-soluttykslab |  |  | 176 | 138 | 100% | name | 100 |  |  | N[176] |  |  |  | Urine |  | Urinalysis microscopic panel - Urine |
| 1573 | u-stix-vt |  |  | 170 | 107 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |

