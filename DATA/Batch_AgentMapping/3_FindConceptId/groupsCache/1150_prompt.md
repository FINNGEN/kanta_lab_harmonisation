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
Here is group 1150.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 2,568,390 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 2,042,340 |
| 3007847 | Interleukin 2 Receptor Soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 4,530 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.981 | 0 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.970 | 25,920 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 42529215 | Follitropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.953 | 58,900 |
| 3005791 | Eosinophil cationic protein (ECP) [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.948 | 44,250 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.946 | 9,460 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3043509 | Interleukin 2 receptor alpha chain soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 1,040 |
| 3044301 | Interleukin 2 Receptor Soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.939 | 0 |
| 3025119 | Lutropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | [iU]/L | 0.935 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.934 | 0 |
| 3004675 | Lutropin [Units/volume] in Serum or Plasma by 1st IRP | LOINC | TRUE | [iU]/L | 0.931 | 0 |
| 3044138 | Interleukin 2 receptor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.927 | 150,640 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.926 | 0 |
| 3001796 | Lutropin [Units/volume] in Urine | LOINC | TRUE | 10*3.[iU]/L | 0.925 | 0 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 9,380 |
| 1989265 | Glucose [Mass/volume] in Interstitial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 649439 | Interleukin 2 Receptor Soluble [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.920 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 3004198 | Follitropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | [iU]/L | 0.917 | 33,880 |
| 3029681 | Lutropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | [iU]/L | 0.916 | 0 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.915 | 79,800 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 647169 | Follitropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.911 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3030754 | Lutropin [Units/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | [iU]/L | 0.911 | 0 |
| 3006361 | Follitropin [Units/volume] in Serum or Plasma by 2nd IRP | LOINC | TRUE | [iU]/L | 0.909 | 106,020 |
| 3029641 | Lutropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | [iU]/L | 0.908 | 0 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 40759999 | TCRB gene+TCRD gene+TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 3008423 | TCRB gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.903 | 3,550 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 3037124 | Interleukin 2 [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.897 | 0 |
| 3031028 | Follitropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | [iU]/L | 0.896 | 0 |
| 21491980 | Prolactin monomeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.893 | 0 |
| 3017425 | TCRD gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.892 | 0 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.892 | 1,700 |
| 3029896 | Follitropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | [iU]/L | 0.892 | 0 |
| 3031767 | Vascular endothelial growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.890 | 16,400 |
| 3017962 | TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.888 | 7,120 |
| 3036188 | Follitropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 104,110 |
| 3030705 | Follitropin [Units/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | [iU]/L | 0.884 | 0 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 46235359 | Vascular endothelial growth factor A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.879 | 17,700 |
| 3053118 | Interleukin 2 receptor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 1,040 |
| 3031309 | Prolactin monomeric/Prolactin.total in Serum or Plasma | LOINC | TRUE | % | 0.873 | 3,590 |
| 40763637 | TCRB gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.871 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.871 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.867 | 9,850 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.865 | 2,390 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.864 | 1,509,540 |
| 36714577 | Fibrosis-4 index | SNOMED | TRUE |  | 0.863 | 0 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 3966516 | TCRB gene and TCRG gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.862 | 0 |
| 40762031 | LCT gene mutations found [Type] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.862 | 0 |
| 42529047 | Vascular endothelial growth factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.862 | 0 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 648169 | Glucose [Measurement] in Interstitial fluid | LOINC | FALSE |  | 0.857 | 0 |
| 3007059 | Interleukin 2 receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.855 | 2,530 |
| 1616748 | Vascular endothelial growth factor C [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.855 | 0 |
| 37169326 | Monomeric prolactin arbitrary concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.846 | 2,600 |
| 3966328 | TCRB gene and TCRG gene rearrangements in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 40762018 | LCT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.844 | 0 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.843 | 7,310 |
| 3004674 | Lambda LC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 0 |
| 3021133 | Inter alpha trypsin inhibitor [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 22,960 |
| 3017829 | Kappa LC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.837 | 8,130 |
| 1091681 | Glucose [Moles/volume] in Reporting Period mean Interstitial fluid by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3050645 | TCRB and HC gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.832 | 0 |
| 40763635 | TCRB gene rearrangements [Presence] in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 40760208 | Eosinophil cationic protein (ECP) [Mass/volume] in Nasal fluid | LOINC | TRUE | ug/L | 0.829 | 0 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.829 | 10,600 |
| 42870303 | Y chromosome AZFc region deletion [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.826 | 0 |
| 3965517 | TCRB gene and TCRG gene rearrangements in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.826 | 0 |
| 3045699 | Interleukin 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.824 | 4,550 |
| 42870302 | Y chromosome AZFb region deletion [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.819 | 0 |
| 3020044 | Glucose [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.815 | 7,120 |
| 42870301 | Y chromosome AZFa region deletion [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.815 | 0 |
| 3046258 | 19q chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.815 | 0 |
| 3040806 | Glucose [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.815 | 0 |
| 3028276 | BCL2 gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.814 | 1,400 |
| 3015389 | CCND1 gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 4,570 |
| 40763632 | TCRG gene rearrangements [Presence] in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.810 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.810 | 0 |
| 46236486 | CLRN1 gene c.144T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.809 | 3,990 |
| 3043308 | 1p chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.809 | 0 |
| 37020870 | LPA gene.c.3947+467T>C [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.808 | 0 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.804 | 3,902,940 |
| 3023044 | Glucose [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.800 | 5,250 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.800 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.798 | 4,080 |
| 40763636 | TCRB gene rearrangements [Presence] in Cerebral spinal fluid by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.794 | 82,760 |
| 46235518 | HTR2C gene c.-759C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.794 | 0 |
| 3034599 | Y chromosome deletion [Identifier] in Blood or Tissue Nominal | LOINC | TRUE |  | 0.792 | 3,140 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.791 | 3,520 |
| 1002160 | HTR2C gene c.-759C>T [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.789 | 0 |
| 21491255 | Liver fibrosis score panel - Serum or Plasma Calculated by FibroMeter | LOINC | TRUE |  | 0.789 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.788 | 0 |
| 4195642 | Thrombophilia screening test | SNOMED | TRUE |  | 0.787 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.787 | 17,050 |
| 1616827 | Angiopoietin receptor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.785 | 0 |
| 1259562 | CYP3A4 gene c.6C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 3047496 | CFTR gene c.3849+10kbC>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.783 | 0 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.782 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.780 | 0 |
| 46235495 | CYP1A2 gene c.-729C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.778 | 0 |
| 3002197 | MTHFR gene c.677C>T [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.777 | 8,660 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.773 | 0 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.771 | 0 |
| 21491254 | Liver fibrosis score panel - Serum or Plasma Calculated by HepaScore | LOINC | TRUE |  | 0.771 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.769 | 1,440 |
| 3021925 | Trypsin+Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.769 | 0 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.767 | 0 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.764 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.761 | 2,770 |
| 44786758 | Tissue inhibitor of metalloproteinases 1 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.760 | 3,910 |
| 1616701 | Thrombin generation test panel - Platelet poor plasma | LOINC | TRUE |  | 0.758 | 0 |
| 44816653 | Placental growth factor [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.758 | 0 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.758 | 0 |
| 46235358 | Vascular adhesion protein 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.757 | 17,690 |
| 3035480 | NSD1 gene deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.753 | 0 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.753 | 5,030 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.750 | 520,380 |
| 3045173 | TOR1A gene deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 3002728 | Epidermal growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.746 | 57,770 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.746 | 2,510 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.746 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.744 | 3,700 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.743 | 11,540 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 20,870 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.742 | 0 |
| 3033961 | HEXA gene 7.6kb deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.742 | 0 |
| 3965552 | Eosinophil derived neurotoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.740 | 0 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.740 | 0 |
| 3048268 | PT and aPTT and Fibrinogen panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.740 | 0 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.739 | 11,540 |
| 3024028 | Trypsin [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.738 | 0 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.736 | 0 |
| 1259672 | Eosinophil derived neurotoxin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.734 | 0 |
| 3048264 | Fibrosis score | LOINC | TRUE | 1 | 0.734 | 181,520 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.734 | 267,340 |
| 3042818 | Melanoma inhibitory activity protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.732 | 0 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.730 | 8,070 |
| 1617361 | Intravascular coagulation and fibrinolysis panel | LOINC | TRUE |  | 0.729 | 0 |
| 3016604 | IgE [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.729 | 334,980 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.727 | 0 |
| 37398157 | Thrombophilia deoxyribonucleic marker screening test | SNOMED | TRUE |  | 0.723 | 0 |
| 3049242 | von Willebrand panel - Platelet poor plasma | LOINC | TRUE |  | 0.721 | 2,800 |
| 3027652 | Tissue polypeptide Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.718 | 0 |
| 40480557 | Thrombophilia deoxyribonucleic acid marker screening test | SNOMED | TRUE |  | 0.717 | 0 |
| 3030860 | Tumor necrosis factor.alpha [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.714 | 0 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.714 | 0 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.711 | 255,264,390 |
| 46234766 | Alpha 1 antitrypsin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.711 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.709 | 0 |
| 3002815 | Trypsinogen [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.707 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.691 | 1,335,220 |
| 3000374 | Elastase.pancreatic [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.690 | 7,030 |
| 3004185 | IgE.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.690 | 0 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.683 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.681 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.671 | 0 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.671 | 280,910 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.665 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.659 | 0 |
| 21492525 | Creatine, guanidinoacetate and creatinine panel - Urine | LOINC | TRUE |  | 0.653 | 0 |
| 36659643 | Aldosterone and sodium panel - 24 hour Urine | LOINC | TRUE |  | 0.652 | 0 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.652 | 0 |
| 4094367 | Evoked stimulus response testing | SNOMED | TRUE |  | 0.594 | 0 |
| 1989394 | Sensory nerve action potential amplitude Left sural nerve | LOINC | TRUE |  | 0.583 | 0 |
| 46270732 | Intraoperative brainstem auditory evoked potential test | SNOMED | TRUE |  | 0.575 | 0 |
| 1989489 | Sensory nerve action potential amplitude Right sural nerve | LOINC | TRUE |  | 0.574 | 0 |
| 4142216 | Electrocorticogram with photic stimulation | SNOMED | TRUE |  | 0.571 | 0 |
| 4175460 | Evoked response audiometry with EEG | SNOMED | TRUE |  | 0.570 | 0 |
| 1988302 | Sensory nerve action potential area [Area under the curve] Left sural nerve | LOINC | TRUE |  | 0.560 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.558 | 19,566,170 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6631 | b-laktoosimalabsorptioonliityvägeenimuutos,dna |  |  | 279 | 224 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | LCT gene c.-13910C>T [Genotype] in Blood or Tissue by Molecular genetics method |
| 6632 | b-tcr-d |  |  | 187 | 158 | 100% | name | 100 |  |  | N[26] |  | B -T-solureseptorigeenit |  | Blood | DNA test | T-cell receptor gene rearrangement [Presence] in Blood or Tissue by Molecular genetics method |
| 6633 | b-tcrg-d |  |  | 158 | 120 | 100% | name | 100 |  |  | N[66] |  | B -T-solureseptorin gammaketjun geenin uudelleenjärjestymä |  | Blood | DNA test | T-cell receptor gamma gene rearrangement [Presence] in Blood or Tissue by Molecular genetics method |
| 6634 | b-tromboositaipumuksenselvittely |  |  | 109 | 92 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Thrombophilia panel - Blood |
| 6635 | b-ykrom-d |  |  | 148 | 146 | 95% | name | 100 |  |  | N[34] |  | B -Y-kromosomin poikkeavuuksia |  | Blood | DNA test | Y chromosome microdeletion [Presence] in Blood or Tissue by Molecular genetics method |
| 6636 | biopankkinäyte,veri,helsinginbiopankki |  |  | 312 | 308 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6637 | bm-kromhem |  |  | 388 | 356 | 100% | name | 100 |  |  |  |  |  | Kromosomitutkimus, hematologinen | Bone marrow |  | Chromosome analysis [Interpretation] in Bone marrow |
| 6638 | bm-tcrg-d |  |  | 289 | 274 | 100% | name | 100 |  |  | N[251] |  | Bm -T-solureseptorin gammaketjun geenin uudelleenjärjestymä |  | Bone marrow | DNA test | T-cell receptor gamma gene rearrangement [Presence] in Bone marrow by Molecular genetics method |
| 6639 | fibrosis-4indeksi,klooni |  |  | 258 | 258 | 100% | name+values | 0 | [0.73, 0.87, 1.01, 1.16, 1.32, 1.52, 1.77, 1.97, 2.47] | AF[,2.67] AM[,2.67] | N[237];A[21] |  |  |  |  |  | Fibrosis-4 index [Score] in Serum or Plasma |
| 6640 | follikkeliastimuloivahormoni | u/l | u/l | 167 | 155 | 100% | name+unit+values | 0 | [3, 4.7, 6.3, 8.2, 10.1, 17.2, 33.2, 54.5, 71.9] |  | N[41] |  |  |  |  |  | Follitropin [Units/volume] in Serum or Plasma |
| 6641 | natrium,kalium,glukoosijakreatiniini,pikatesti |  |  | 320 | 180 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sodium and Potassium and Glucose and Creatinine panel - Blood |
| 6642 | p-fsh | u/l | u/l | 10687 | 7906 | 98% | name+unit+values | 0 | [3.4, 4.8, 5.9, 7.1, 9.1, 14.3, 28.7, 50, 73] | AF[26,135] AM[1.5,12.4] | N[912];A[878] |  | P -Follikkelia stimuloiva hormoni |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 6643 | p-fsh |  |  | 194 | 179 | 2% | name | 100 |  |  | N[6];A[37] | BELOW 29% | P -Follikkelia stimuloiva hormoni |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 6644 | p-luteinisoivahormoni | u/l | u/l | 285 | 244 | 95% | name+unit+values | 0 | [2.8, 3.8, 4.8, 5.4, 6.4, 8.2, 10.5, 14.5, 27.6] |  | N[66];A[22];H[12] |  |  |  | Plasma |  | Lutropin [Units/volume] in Serum or Plasma |
| 6645 | p-tromboositaipumuksenselvittely |  |  | 106 | 100 | 100% | name | 100 |  |  | N[11] |  |  |  | Plasma |  | Thrombophilia panel - Plasma |
| 6646 | potilasmittaringlukoosi,sensori | mmol/l | mmol/l | 277 | 143 | 30% | name+unit+values | 0 | [5.6, 6.6, 7.3, 7.8, 8.7, 9.5, 10.4, 11.9, 13.7] |  | N[75] |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 6647 | potilasmittaringlukoosi,sensori |  |  | 654 | 528 | 70% | name | 100 |  |  | N[276] |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 6648 | pt-sep |  |  | 187 | 134 | 94% | name | 63.64 |  |  | H[32] | BELOW 39% | Pt-Somatosensorinen herätevastetutkimus (SEP), yksi hermo molemmin puolin |  | Patient |  | Somatosensory evoked potential study |
| 6649 | s-afos(isoentsyymeihinliittyvä) | u/l | u/l | 128 | 123 | 100% | name+unit+values | 0.78 | [93, 111, 124, 134, 142, 154, 177, 267, 421] |  | N[12];A[74];H[34] |  |  |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 6650 | s-ecp | ug/l | ug/l | 5078 | 1992 | 96% | name+unit+values | 0.02 | [6.8, 9.5, 12, 14.8, 17.5, 20.6, 24.7, 31, 43.2] | AF[,16] AM[,16] MF[,16] MM[,16] | N[931];A[1108];H[1743] |  | S -Eosinofiilisten granulosyyttien kationinen proteiini |  | Serum |  | Eosinophil cationic protein [Mass/volume] in Serum |
| 6651 | s-ecp |  |  | 208 | 163 | 4% | name+values | 66.35 | [6.2, 9.2, 11.5, 13.9, 15.4, 19.8, 26, 29.3, 44.7] | AF[,16] AM[,16] | N[47];A[19];H[22] | BELOW 22% | S -Eosinofiilisten granulosyyttien kationinen proteiini |  | Serum |  | Eosinophil cationic protein [Mass/volume] in Serum |
| 6652 | s-follikkeliastimuloivahormoni | iu/l | iu/l | 659 | 573 | 81% | name+unit+values | 0 | [3.3, 4.7, 5.9, 7.5, 10.7, 18.7, 33.4, 54.3, 76] |  | N[8];A[23] |  |  |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 6653 | s-follikkeliastimuloivahormoni | u/l | u/l | 138 | 125 | 17% | name+unit+values | 0 | [3.3, 4.8, 5.6, 6.6, 7.8, 11, 30.3, 50.4, 76] |  | N[30] |  |  |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 6654 | s-il2r | u/ml | u/ml | 495 | 402 | 97% | name+unit+values | 0 | [47, 195, 296, 361, 445, 533, 642, 926, 1681] | AF[19.1,68.5] AM[19.1,68.5] | N[88];A[152];H[21] |  | S -Interleukin 2-reseptori |  | Serum |  | Interleukin 2 receptor soluble [Units/volume] in Serum or Plasma |
| 6655 | s-luteinisoivahormoni | iu/l | iu/l | 280 | 235 | 76% | name+unit+values | 0 | [1.8, 2.5, 3.2, 3.7, 4.7, 6.3, 8.7, 13.1, 26.9] |  | A[21] |  |  |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 6656 | s-prlbio,biologisestiaktiivinenprolaktiini | mu/l | mu/l | 111 | 79 | 100% | name+unit+values | 0 | [116, 162, 202, 230, 260, 308, 396, 602, 1004] |  |  |  |  |  | Serum |  | Prolactin.monomeric [Units/volume] in Serum or Plasma |
| 6657 | s-sfit1 | ng/l | ng/l | 164 | 123 | 100% | name+unit+values | 0 | [1847, 2430, 3047, 3717, 4194, 5110, 6310, 8838, 11190] |  | N[27] |  | S -Endoteelikasvutekijän liukoinen reseptori |  | Serum |  | Vascular endothelial growth factor receptor 1.soluble [Mass/volume] in Serum or Plasma |
| 6658 | s-tati | nmol/l | nmol/l | 551 | 482 | 51% | name+unit+values | 0 | [1.3, 1.5, 1.6, 1.8, 2.1, 2.4, 2.7, 3.4, 6.1] | AF[,2.9] | N[68];A[133];H[36] |  | S -Tuumoriin liittyvä trypsiini-inhibiittori |  | Serum |  | Tumor associated trypsin inhibitor [Moles/volume] in Serum or Plasma |
| 6659 | s-tati | ug/l | ug/l | 446 | 394 | 41% | name+unit+values | 0 | [6.7, 8.1, 9, 10, 11, 12, 14, 17, 32] | AF[,16] | A[88];H[6] |  | S -Tuumoriin liittyvä trypsiini-inhibiittori |  | Serum |  | Tumor associated trypsin inhibitor [Mass/volume] in Serum or Plasma |
| 6660 | tromboositaipumuksenselvittely,veri |  |  | 204 | 162 | 100% | name | 100 |  |  |  |  |  |  |  |  | Thrombophilia panel - Blood |
| 6661 | ts-tcr-d |  |  | 276 | 223 | 95% | name | 100 |  |  | N[25] |  | Ts-T-solureseptorigeenit |  | Tissue | DNA test | T-cell receptor gene rearrangement [Presence] in Tissue by Molecular genetics method |
| 6662 | ts-tcrg-d |  |  | 175 | 144 | 100% | name | 100 |  |  | N[67] |  | T s -T-solureseptorin gammaketjun geenin uudelleenjärjestymä |  | Tissue | DNA test | T-cell receptor gamma gene rearrangement [Presence] in Tissue by Molecular genetics method |
| 6663 | virtsanmikroalbumiini:u-albumiininja-kreatiniininsuhde |  |  | 118 | 77 | 100% | name | 37.29 |  | AF[,3] AM[,3] | N[92];A[26] | BELOW 14% |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |

