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
Here is group 1009.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3027018 | Heart rate | LOINC | TRUE |  | 1.000 | 821,913,490 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 184,260 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 40761542 | Other elements in Urine sediment | LOINC | TRUE |  | 1.000 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 46234826 | Other cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.938 | 88,370 |
| 46234832 | Other cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.938 | 0 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.937 | 2,190 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 46234850 | Other cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.934 | 0 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.930 | 3,135,670 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 233,686,740 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3003542 | Nonhematic cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 0 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.908 | 0 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.907 | 4,090 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.900 | 282,360 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.900 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.898 | 4,215,980 |
| 40761510 | Other cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.898 | 4,060 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.898 | 20,300 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.895 | 23,920 |
| 3031314 | Other cells/Leukocytes [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 2,200 |
| 1450287 | Buprenorphine in urine qualitative result | SNOMED | TRUE |  | 0.894 | 0 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.893 | 0 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 3008855 | Leukocytes other/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.891 | 68,100 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.891 | 64,100 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.889 | 132,200 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 16,160 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.886 | 4,275,810 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.885 | 1,498,510 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.885 | 58,800 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.884 | 61,580 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 44793057 | Urine buprenorphine positive | SNOMED | TRUE |  | 0.882 | 0 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 11,270 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.880 | 85,270 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.879 | 0 |
| 3032882 | Unidentified cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.879 | 0 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.878 | 0 |
| 3022840 | Leukocytes other/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.877 | 93,390 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032908 | Unidentified cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.875 | 13,430 |
| 37169919 | Buprenorphine mass concentration in urine | SNOMED | TRUE |  | 0.875 | 0 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.875 | 0 |
| 3028029 | Mesothelial cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.875 | 18,630 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.875 | 88,370 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 21492827 | Other elements in Urine | LOINC | TRUE |  | 0.872 | 35,190 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.872 | 2,371,690 |
| 3015094 | Leukocytes other/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.871 | 44,820 |
| 3036822 | Unidentified cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.871 | 1,690 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 3011492 | Wormwood IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 26,820 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 40761543 | Other elements [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.870 | 24,162,130 |
| 3008662 | Pear Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 27,380 |
| 3006302 | Buprenorphine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.869 | 2,360,400 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.868 | 772,800 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 3032894 | Unidentified cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.868 | 0 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.867 | 68,730 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.866 | 3,211,370 |
| 3024271 | Mesothelial cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.865 | 21,010 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.864 | 11,570 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 10,160 |
| 3015305 | Plum Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.860 | 0 |
| 4233062 | Urine buprenorphine level | SNOMED | TRUE |  | 0.860 | 0 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.860 | 8,420 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.859 | 3,590 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.859 | 36,910 |
| 3021437 | Nonhematic cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.859 | 0 |
| 3046003 | Blasts/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 1989586 | Cerebroventricular lining cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.857 | 48,290 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.857 | 30,570 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 3053157 | Plasma cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.854 | 0 |
| 3021944 | Rape Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3014480 | Olive Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 91,530 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3005562 | Chestnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.851 | 0 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.851 | 745,350 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.849 | 407,940 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.849 | 379,610 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.848 | 80,160 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3036385 | t(12;16)(q13;p11.2)(DDIT3,FUS) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.847 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.847 | 8,120 |
| 3038692 | Leukocytes other/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.846 | 22,950 |
| 43054999 | t(11;14)(q13;q32)(CCND1,IGH) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.845 | 0 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.845 | 50,660 |
| 46234828 | Other cells/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 3028296 | Leukocytes other/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.844 | 6,970 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.844 | 28,280 |
| 3003524 | Yew IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 3020628 | Cytotoxic percent reactive Ab [Presence] in Serum | LOINC | TRUE |  | 0.842 | 102,760 |
| 3022434 | Sunflower Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.842 | 0 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.841 | 50,240 |
| 46234829 | Other cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.841 | 15,480 |
| 44816904 | t(8;21)(q22;q22.3)(RUNX1T1,RUNX1) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 44816905 | t(9;12)(q34.1;p13)(ABL1,ETV6) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.839 | 71,435,870 |
| 42529040 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 3005193 | Mango Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 19,670 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.838 | 6,270 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.837 | 94,940 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 44816901 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.832 | 0 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 0.831 | 75,710 |
| 3041780 | Neutrophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.831 | 6,270 |
| 44787094 | Other cells/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.830 | 0 |
| 4301868 | Pulse rate | SNOMED | TRUE |  | 0.830 | 402,059,520 |
| 40758562 | Immature cells/Leukocytes in Blood | LOINC | TRUE | % | 0.829 | 7,261,480 |
| 44816902 | t(15;17)(q24.1;q21.1)(PML,RARA) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.829 | 0 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 3053306 | t(12;21)(p13;q22.3)(ETV6,RUNX1) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 44816907 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 42868760 | t(17;19)(q22;p13.3)(HLF,TCF3) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 3012425 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.826 | 0 |
| 44816908 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.822 | 0 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.822 | 12,760 |
| 3018260 | t(X;18)(q11.2;p11.23)(SS18,SSX1) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 42868747 | t(X;11)(q13.1;q23)(FOXO4,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 3042649 | Unidentified cells/Leukocytes in Blood | LOINC | TRUE | % | 0.822 | 10,500 |
| 42868752 | t(6;11)(q27;q23)(MLLT4,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.821 | 1,136,100 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3035851 | Transitional cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.820 | 2,001,330 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3018795 | t(X;18)(q11.2;p11.22)(SS18,SSX2) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.819 | 0 |
| 3051343 | DXA Bone [Mass/Area] Bone density | LOINC | TRUE |  | 0.819 | 9,132,640 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 40764964 | t(10;11)(p12;q23)(MLLT10,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.816 | 0 |
| 42868749 | t(3;5)(q25.1;q35.1)(MLF1,NPM1) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.816 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3002451 | Nonhematic cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.814 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.814 | 12,370 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.813 | 267,200 |
| 3051205 | Crystals [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.812 | 14,254,640 |
| 42868759 | t(16;21)(p11.2;q22.3)(FUS,ERG) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.812 | 0 |
| 3034065 | Myeloid cells/cells in Blood | LOINC | TRUE | % | 0.809 | 0 |
| 42529473 | Bone density quantitative measurement by DXA panel | LOINC | TRUE |  | 0.807 | 799,930 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.804 | 0 |
| 3001455 | Platelet IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 1,450 |
| 3039404 | Other cells/cells in Bone marrow | LOINC | TRUE | % | 0.802 | 4,590 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.797 | 0 |
| 3039071 | Ependymal cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.796 | 0 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.796 | 463,900 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.795 | 11,910,750 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.795 | 14,030 |
| 40481601 | Resting heart rate | SNOMED | TRUE |  | 0.792 | 0 |
| 3009292 | Casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.792 | 1,335,990 |
| 3001982 | Cardiolipin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 8,320 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.792 | 3,119,440 |
| 40758497 | Crystals.amorphous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.791 | 167,800 |
| 3033365 | Platelet IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.790 | 5,390 |
| 3033533 | Heterophile Ab [Presence] in Serum | LOINC | TRUE |  | 0.789 | 1,320,340 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3001606 | Unidentified crystals [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.789 | 982,160 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.788 | 0 |
| 4195803 | Bone density scan | SNOMED | TRUE |  | 0.788 | 182,390 |
| 1176420 | Epithelial cells.renal [Presence] in Urine sediment | LOINC | TRUE |  | 0.788 | 54,990 |
| 3002548 | Platelet IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 1,150 |
| 4318967 | CT bone density | SNOMED | TRUE |  | 0.787 | 5,000 |
| 37174523 | DXA (dual energy x-ray photon absorptiometry) scan Z score | SNOMED | TRUE |  | 0.787 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.786 | 7,470 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.785 | 13,740 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.784 | 4,094,730 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.782 | 989,750 |
| 3035124 | Erythrocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.781 | 72,649,860 |
| 3021722 | DXA Femur [Mass/Area] Bone density | LOINC | TRUE |  | 0.773 | 743,480 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 1091363 | DXA Spine [T-score] Bone density | LOINC | TRUE |  | 0.771 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 4178181 | Heart rate response | SNOMED | TRUE |  | 0.769 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.769 | 225,450 |
| 3002650 | Tubular cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.769 | 4,560 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.769 | 0 |
| 3007666 | Histiocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.767 | 2,800 |
| 3008026 | Epithelial cells.renal [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.765 | 3,913,050 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 3050489 | Study report Skeletal system DXA | LOINC | TRUE |  | 0.761 | 0 |
| 3016396 | Synovial cells [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.761 | 1,010 |
| 21494100 | DXA Femur [Z-score] Bone density | LOINC | TRUE |  | 0.760 | 0 |
| 3049581 | DXA Calcaneus [T-score] Bone density | LOINC | TRUE |  | 0.760 | 0 |
| 4041869 | Urine dipstick test | SNOMED | TRUE |  | 0.758 | 613,190 |
| 3013901 | Heart rate 1 hour | LOINC | TRUE |  | 0.755 | 0 |
| 3040891 | Heart rate --resting | LOINC | TRUE |  | 0.754 | 0 |
| 3011271 | Mesothelial cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.754 | 68,730 |
| 3029692 | CD61 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.753 | 0 |
| 3034689 | CD3 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.752 | 0 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3030283 | CD81 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.749 | 0 |
| 3029053 | CD9 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3030186 | CD42 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3000996 | Heart rate method | LOINC | TRUE |  | 0.746 | 0 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.739 | 0 |
| 3043694 | Mesothelial cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.739 | 11,650 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.734 | 2,673,820 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.734 | 71,820 |
| 3015006 | Heart rate 10 hour | LOINC | TRUE |  | 0.732 | 0 |
| 3023869 | Synovial lining cells [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 10,200 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.730 | 0 |
| 3011422 | Epithelial cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.726 | 3,506,920 |
| 3966397 | Mean heart rate | LOINC | TRUE |  | 0.726 | 0 |
| 3045971 | Malignant cells/cells in Synovial fluid | LOINC | TRUE | % | 0.722 | 0 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.722 | 0 |
| 3040843 | Epithelial cells.renal [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.722 | 11,030 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.710 | 24,290 |
| 3030856 | Unidentified cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.709 | 0 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.708 | 34,860 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.696 | 0 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.688 | 0 |
| 1092215 | Amorphous sediment [Presence] in Urine sediment | LOINC | TRUE |  | 0.686 | 0 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.683 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 287 | as-muutsol | % | % | 258 | 160 | 41% | name+unit+values | 17.83 | [0, 2, 3, 6, 8, 12, 16, 25, 42] |  |  |  |  |  | Ascitic fluid |  | Other cells/100 leukocytes in Peritoneal fluid |
| 288 | as-muutsol |  |  | 366 | 159 | 59% | name | 97.54 |  |  |  |  |  |  | Ascitic fluid |  | Other cells/100 leukocytes in Peritoneal fluid |
| 289 | b-fuus-mr |  |  | 188 | 177 | 88% | name | 100 |  |  | N[24] |  |  |  | Blood |  | Fusion gene transcript [Presence] in Blood by Molecular genetics method |
| 290 | b-muubat | % | % | 134 | 73 | 67% | name+unit+values | 0 | [1.4, 1.7, 1.9, 2.1, 2.3, 2.5, 2.9, 3.7, 4.6] |  | N[60] |  |  |  | Blood |  | Other cells/100 leukocytes in Blood |
| 291 | bm-fuus-mr |  |  | 274 | 255 | 95% | name | 100 |  |  | N[53] |  |  |  | Bone marrow |  | Fusion gene transcript [Presence] in Bone marrow by Molecular genetics method |
| 292 | l-muuta |  |  | 106 | 64 | 100% | name | 92.45 |  |  |  |  |  |  | Leukocyte |  |  |
| 293 | li-muut |  |  | 172 | 159 | 80% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Other cells in Cerebral spinal fluid |
| 294 | li-muutsol | % | % | 405 | 344 | 30% | name+unit | 98.52 |  | AF[0,1] AM[0,1] |  |  |  |  | Cerebrospinal fluid |  | Other cells/100 leukocytes in Cerebral spinal fluid |
| 295 | li-muutsol |  |  | 944 | 819 | 70% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Cerebrospinal fluid |  | Other cells/100 leukocytes in Cerebral spinal fluid |
| 296 | li-muutsolut |  |  | 393 | 342 | 95% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Other cells/100 leukocytes in Cerebral spinal fluid |
| 297 | muut | % | % | 8056 | 6246 | 99% | name+unit+values | 0 | [4, 4, 5, 5, 5, 6, 7, 8, 12] | AF[2,17] AM[2,17] MF[2,17] MM[2,17] | L[8];H[121] |  |  |  |  |  | Other cells/100 leukocytes |
| 298 | muut |  |  | 111 | 91 | 1% | name | 90.09 |  | AF[2,17] |  |  |  |  |  |  | Other cells/100 leukocytes |
| 299 | muuthav. |  |  | 410 | 121 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 300 | muuttutk |  |  | 467 | 404 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  |  |
| 301 | p-kp | mmol/l | mmol/l | 346 | 110 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.6] | AF[3.5,4.8] AM[3.5,4.8] | N[299];L[37];H[10] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 302 | pd-muutsol |  |  | 258 | 56 | 74% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Other cells/100 leukocytes in Peritoneal dialysis fluid |
| 303 | pf-muutsol | % | % | 380 | 307 | 48% | name+unit+values | 12.63 | [0, 1, 2, 3, 5, 8, 15, 23, 40] |  |  |  |  |  | Pleural fluid |  | Other cells/100 leukocytes in Pleural fluid |
| 304 | pf-muutsol |  |  | 405 | 309 | 52% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Other cells/100 leukocytes in Pleural fluid |
| 305 | pf-muutsolut |  |  | 107 | 85 | 55% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Other cells/100 leukocytes in Pleural fluid |
| 306 | pt-luuspeg |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Bone SPECT |
| 307 | pt-luutih3 |  |  | 167 | 160 | 100% | name | 100 |  |  | N[51] |  |  |  | Patient |  | DXA Bone density |
| 308 | pt-luutil3 |  |  | 301 | 274 | 100% | name | 100 |  |  | N[40] |  |  |  | Patient |  | DXA Bone density |
| 309 | pt-pulssi | times/min | times/min | 114 | 104 | 80% | name+unit+values | 0 | [56, 62, 65, 69, 70, 73, 75, 78, 88] |  |  |  |  |  | Patient |  | Heart rate |
| 310 | pt-punktio |  |  | 213 | 139 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 311 | pt-tutkn-3 |  |  | 103 | 21 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 312 | pujo | u/ml | u/ml | 120 | 117 | 15% | name+unit+values | 0 | [0.05, 0.35, 0.45, 0.56, 0.82, 1.2, 1.7, 4.6, 7.4] |  | A[96] |  |  |  |  |  | Mugwort IgE Ab [Units/volume] in Serum |
| 313 | pujo |  |  | 649 | 625 | 80% | name+values | 81.51 | [0, 0.4, 0.49, 0.63, 0.81, 1, 1.4, 2.3, 4] | AF[,0.35] AM[,0.35] | N[14];A[104] | BELOW 82% |  |  |  |  | Mugwort IgE Ab [Units/volume] in Serum |
| 314 | pulssi | form | form | 1324 | 1181 | 86% | name+unit+values | 0 | [56, 60, 63, 66, 69, 73, 76, 81, 88] |  |  |  |  |  |  |  | Heart rate |
| 315 | pulssi |  |  | 212 | 210 | 14% | name | 73.58 |  |  |  |  |  |  |  |  | Heart rate |
| 316 | s-leusyto |  |  | 276 | 37 | 100% | name | 100 |  |  | A[12] |  |  |  | Serum |  | Lymphocytotoxic Ab [Presence] in Serum |
| 317 | s-luust | u/l | u/l | 101 | 92 | 100% | name+unit+values | 0 | [20, 24, 26.8, 32.9, 38.4, 41.8, 48.2, 52.9, 63.7] |  | H[8] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 318 | s-luusto |  |  | 181 | 169 | 100% | name+values | 4.97 | [26, 32, 37, 41, 48, 55, 66, 81, 94] |  | A[46] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 319 | s-pujospe | u/ml | u/ml | 646 | 624 | 67% | name+unit+values | 12.85 | [0.01, 0.02, 0.04, 0.1, 0.16, 0.29, 0.52, 1.06, 2.28] |  | A[136] |  |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 320 | s-pujospe |  |  | 313 | 300 | 33% | name | 83.39 |  |  | N[12];A[7] | BELOW 78% |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 321 | s-puuer | u/ml | u/ml | 125 | 124 | 74% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.06, 0.34, 2.95] | AF[,0.35] AM[,0.35] MF[,0.35] | N[17];A[17];H[8] |  |  |  | Serum |  | Tree pollen IgE Ab [Units/volume] in Serum |
| 322 | sukup.tau1 |  |  | 211 | 187 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 323 | sukup1 |  |  | 184 | 152 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 324 | sukup2 |  |  | 101 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 325 | sy-muut |  |  | 126 | 107 | 88% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Other cells in Synovial fluid |
| 326 | sy-muutsolut | % | % | 275 | 235 | 56% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[11] |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 327 | sy-muutsolut |  |  | 215 | 190 | 44% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 328 | tutk: |  |  | 104 | 60 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 329 | u-bup |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Buprenorphine in Urine |
| 330 | u-muuta | u/field | u/field | 120 | 89 | 46% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Other elements [#/area] in Urine sediment by Microscopy high power field |
| 331 | u-muuta |  |  | 140 | 119 | 54% | name | 100 |  |  |  |  |  |  | Urine |  | Other elements in Urine sediment |
| 332 | u-suhtih-o |  |  | 141 | 93 | 100% | name+values | 5.67 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Specific gravity of Urine by Test strip |
| 333 | u-suhtihu |  |  | 206 | 137 | 100% | name | 91.75 |  |  | N[15] |  |  |  | Urine |  | Specific gravity of Urine |
| 334 | u-tub.ep | u/field | u/field | 128 | 96 | 6% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[128] |  |  |  | Urine |  | Renal tubular epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 335 | u-tub.ep |  |  | 2024 | 585 | 94% | name | 100 |  |  | N[2024] |  |  |  | Urine |  | Renal tubular epithelial cells in Urine sediment |
| 336 | u-tubulep | u/field | u/field | 123 | 112 | 68% | name+unit+values | 7.32 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Renal tubular epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 337 | u-tutk-1,eryt-0 |  |  | 256 | 57 | 100% | name | 100 |  |  |  | POS 47% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 338 | u-tutk-1,gluk-0 |  |  | 256 | 57 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 339 | u-tutk-1,keto-0 |  |  | 256 | 57 | 100% | name | 100 |  |  |  | POS 5% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 340 | u-tutk-1,leuk-0 |  |  | 253 | 57 | 100% | name | 100 |  |  |  | POS 40% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |
| 341 | u-tutk-1,nitr-0 |  |  | 253 | 57 | 100% | name | 100 |  |  |  | POS 13% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 342 | u-tutk-1,prot-0 |  |  | 254 | 57 | 100% | name | 100 |  |  |  | POS 14% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 343 | u-tutk-1,u-gluk |  |  | 194 | 75 | 100% | name | 90.21 |  |  |  | NEG 89% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 344 | u-tutk-1,u-keto |  |  | 194 | 75 | 100% | name | 94.85 |  |  |  | NEG 94% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 345 | u-tutk-1,u-leuk |  |  | 193 | 75 | 100% | name | 74.09 |  |  |  | NEG 73% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |
| 346 | u-tutk-1,u-nitr |  |  | 194 | 75 | 100% | name | 100 |  |  |  | NEG 87% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 347 | u-tutk-1,u-omp |  |  | 194 | 75 | 100% | name+values | 11.34 | [1.015, 1.015, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] | AF[1.01,1.04] AM[1.01,1.04] |  | ABOVE 9% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 348 | u-tutk-1,u-ph |  |  | 194 | 75 | 100% | name+values | 1.03 | [5.5, 6, 6.5, 7, 7, 7, 7, 7.5, 7.5] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 349 | u-tutk-1,u-prot |  |  | 194 | 75 | 100% | name | 76.8 |  |  |  | NEG 76% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 350 | u-tutk-1,u-veri |  |  | 194 | 75 | 100% | name | 64.43 |  |  |  | NEG 63% |  |  | Urine |  | Blood [Presence] in Urine by Test strip |
| 351 | u-tutk-1-oma |  |  | 119 | 104 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis dipstick panel - Urine |
| 352 | u-tutk-ped |  |  | 182 | 61 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis dipstick panel - Urine |

