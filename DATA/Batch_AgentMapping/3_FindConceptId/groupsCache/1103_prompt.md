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
Here is group 1103.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3005772 | Bilirubin.conjugated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 14,420 |
| 3006140 | Bilirubin.total [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,943,730 |
| 3012310 | Bilirubin.total [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 1616780 | Bilirubin.total [Moles/volume] in Capillary blood | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 745,350 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3004982 | Buprenorphine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 243,670 |
| 42870560 | Thyrotropin [Units/volume] in Cord blood | LOINC | TRUE | 10*-6.[iU]/L | 1.000 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 46234844 | Buprenorphine [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ug/L | 0.976 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 46235782 | Bilirubin.total [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.970 | 0 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 21491928 | Buprenorphine [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.942 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3011258 | Bilirubin.total [Presence] in Urine | LOINC | TRUE |  | 0.927 | 12,079,710 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3028193 | Bilirubin.total [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.923 | 2,205,050 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 40766096 | Thyrotropin receptor Ab [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.915 | 0 |
| 40757494 | Bilirubin.total [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.915 | 494,300 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 3019676 | Bilirubin.conjugated [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.909 | 2,341,830 |
| 647589 | Buprenorphine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.909 | 0 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.909 | 6,010 |
| 3043995 | Bilirubin.conjugated+indirect [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.909 | 0 |
| 46235087 | Buprenorphine [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.907 | 10,370 |
| 3032729 | Buprenorphine [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.907 | 247,260 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 239,247,560 |
| 3036768 | Bilirubin.total [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.902 | 381,120 |
| 3050904 | Buprenorphine [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.901 | 0 |
| 40761463 | Norbuprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.899 | 121,850 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 1175183 | Bilirubin.total [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3038245 | Bilirubin.conjugated [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.892 | 0 |
| 4077510 | Bilirubin in urine - finding | SNOMED | TRUE |  | 0.892 | 0 |
| 3006302 | Buprenorphine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.891 | 2,360,400 |
| 1175191 | Bilirubin.total [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.890 | 0 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.890 | 19,000 |
| 3004195 | Bilirubin.direct [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.889 | 0 |
| 649352 | Bilirubin.total [Measurement] in Body fluid | LOINC | FALSE |  | 0.888 | 0 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 37155636 | Buprenorphine mass concentration in serum | SNOMED | TRUE |  | 0.885 | 0 |
| 46235084 | Buprenorphine+Norbuprenorphine [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.885 | 0 |
| 3044244 | Bilirubin.indirect [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3039741 | Norbuprenorphine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.883 | 45,780 |
| 3020768 | Bilirubin.delta [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3052927 | Bilirubin.total [Moles/volume] in Cord blood | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 649466 | Bilirubin.total [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 37173010 | Buprenorphine mass concentration in plasma | SNOMED | TRUE |  | 0.869 | 0 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3028638 | Bilirubin.direct [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 334,670 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 40761551 | Bilirubin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.865 | 381,440 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 3045256 | Bilirubin.total [Presence] in Body fluid | LOINC | TRUE |  | 0.861 | 0 |
| 36305319 | Buprenorphine-3-glucuronide [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.857 | 0 |
| 46234846 | Norbuprenorphine [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ug/L | 0.853 | 0 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 3036489 | Thrombin time | LOINC | TRUE | s | 0.845 | 528,230 |
| 3018834 | Bilirubin.total [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.844 | 59,610,140 |
| 3007242 | Bilirubin.indirect [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.844 | 200,610 |
| 43533580 | Thyroxine (T4) free [Mass/volume] in Cord blood | LOINC | TRUE | ng/L | 0.835 | 0 |
| 4230546 | Bilirubin measurement, urine | SNOMED | TRUE |  | 0.830 | 440,620 |
| 3028833 | Bilirubin.total [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.829 | 5,693,580 |
| 40758991 | Choriogonadotropin [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.829 | 0 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.829 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.828 | 1,570 |
| 3030477 | Bilirubin.total [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.827 | 3,677,780 |
| 3043744 | Bilirubin.conjugated+indirect [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.824 | 802,490 |
| 4212897 | Thrombin time reference | SNOMED | TRUE |  | 0.823 | 0 |
| 3046897 | Bilirubin.total [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 7,550 |
| 40766095 | Thyrotropin receptor Ab [Units/volume] in Blood from Fetus | LOINC | TRUE | [iU]/L | 0.819 | 0 |
| 3044963 | Bilirubin.total [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.818 | 7,100 |
| 1616488 | Thyroxine (T4) free [Moles/volume] in Cord blood | LOINC | TRUE | pmol/L | 0.815 | 0 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.815 | 142,730 |
| 646312 | Bilirubin.total [Measurement] in Urine | LOINC | FALSE |  | 0.810 | 0 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.810 | 7,868,940 |
| 3003771 | Antithrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.807 | 114,000 |
| 37173264 | Bilirubin molar concentration in urine | SNOMED | TRUE |  | 0.805 | 0 |
| 3037142 | Thyrotropin [Units/volume] in DBS | LOINC | TRUE | 10*-3.[iU]/L | 0.804 | 45,520 |
| 3010873 | Bilirubin.total [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.800 | 3,692,030 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.797 | 0 |
| 42870499 | Thrombin time actual/Normal | LOINC | TRUE | % | 0.793 | 0 |
| 4268295 | Plasma antithrombin III activity | SNOMED | TRUE |  | 0.792 | 1,162,770 |
| 3014391 | Thrombin time [Interpretation] in Blood | LOINC | TRUE |  | 0.784 | 2,290 |
| 3043980 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE | s | 0.780 | 4,260 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.779 | 0 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.778 | 1,250 |
| 40757350 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:4 addition of normal plasma | LOINC | TRUE | s | 0.776 | 0 |
| 42868673 | Bilirubin.total [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.769 | 110,680 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.748 | 359,320 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.731 | 5,430 |
| 37394218 | Plasma antithrombin III level | SNOMED | TRUE |  | 0.730 | 0 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.728 | 15,100 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.726 | 0 |
| 3031800 | Alpha 1 antitrypsin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.725 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4590 | -bil | umol/l | umol/l | 453 | 284 | 82% | name+unit+values | 0 | [8, 11, 18, 25, 36, 52, 90, 156, 425] |  | N[149] |  | -Bilirubiini |  |  |  | Bilirubin.total [Moles/volume] in Body fluid |
| 4591 | antitrombiiniiii,hus | % | % | 107 | 102 | 100% | name+unit+values | 0 | [97, 103, 107, 110, 115, 118, 122, 127, 131] | AF[85,125] AM[85,125] | N[13];A[22];H[6] |  |  |  |  |  | Antithrombin actual/normal [Relative activity] in Plasma |
| 4592 | b-troponiinit(kval) |  |  | 130 | 115 | 91% | name | 85.38 |  |  | N[102];A[9] | BELOW 82% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 4593 | bilirubiini | umol/l | umol/l | 3763 | 2568 | 95% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 24] | AF[5,25] | N[3126];A[15];L[302];H[320] |  |  |  |  |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4594 | bilirubiini |  |  | 213 | 150 | 5% | name | 100 |  | AF[5,25] | N[28];L[12] | BELOW 6% |  |  |  |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4595 | buprenorfiini |  |  | 211 | 136 | 100% | name | 100 |  |  | N[106] | NEG 77% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 4596 | buprenorfiini,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 29%, NEG 68% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 4597 | buprenorfiini,varmistus |  |  | 234 | 31 | 100% | name | 100 |  |  |  | POS 94% |  |  |  |  | Buprenorphine [Presence] in Urine by Confirmatory method |
| 4598 | cb-bil | umol/l | umol/l | 331 | 151 | 7% | name+unit+values | 0 | [11, 20, 22, 26, 33, 45, 104, 156, 214] |  |  |  | cB-Bilirubiini |  | Capillary blood |  | Bilirubin.total [Moles/volume] in Capillary blood |
| 4599 | cb-bil |  |  | 4257 | 1921 | 93% | name | 100 |  |  | N[6] | BELOW 20% | cB-Bilirubiini |  | Capillary blood |  | Bilirubin.total [Moles/volume] in Capillary blood |
| 4600 | fp-bil | umol/l | umol/l | 111 | 83 | 100% | name+unit+values | 0 | [5, 6.4, 7.1, 8.7, 9.4, 10.2, 12, 14.8, 27.4] |  | A[25] |  |  | Bilirubiini; -Bilirubiini | Fasting plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma --fasting |
| 4601 | p-antitrombiiniiii | % | % | 315 | 251 | 95% | name+unit+values | 0 | [74, 88, 97, 103, 106, 110, 115, 120, 127] |  | N[71];A[79] |  |  |  | Plasma |  | Antithrombin actual/normal [Relative activity] in Plasma |
| 4602 | p-bilirubiini | umol/l | umol/l | 25741 | 7795 | 99% | name+unit+values | 0 | [5, 7, 8, 9, 10, 12, 14, 17, 26] | AF[0,20] AM[0,20] MF[,20] MM[,20] | N[344];A[3708];H[32] |  |  |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4603 | p-bilirubiini |  |  | 317 | 236 | 1% | name | 100 |  | AF[0,21] AM[0,21] |  | BELOW 58% |  |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4604 | p-bilirubiinikonjugaatit | umol/l | umol/l | 2738 | 1360 | 90% | name+unit+values | 0 | [3, 3, 4, 4, 5, 6, 8, 11, 28] | AF[0,5] AM[0,5] | N[45];A[1304];H[13] |  |  |  | Plasma |  | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4605 | p-bilirubiinikonjugaatit |  |  | 308 | 228 | 10% | name | 100 |  | AF[0,5] AM[0,5] | N[8] | BELOW 90% |  |  | Plasma |  | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4606 | p-tni-o |  |  | 266 | 235 | 89% | name | 100 |  |  | N[173] | NEG 25%, BELOW 71% | P -Troponiini I (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4607 | p-trombiiniaika | s | s | 166 | 136 | 90% | name+unit+values | 0 | [16, 17, 17, 17, 18, 18, 18, 19, 22] | AF[16,19] AM[16,19] | N[20];A[33] |  |  |  | Plasma |  | Thrombin time in Plasma |
| 4608 | p-troponiinii,herkkä | ng/l | ng/l | 455 | 304 | 100% | name+unit+values | 0 | [1, 2, 3, 4, 6, 8, 12, 22, 48] |  | A[88] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 4609 | p-tyreotropiini | miu/l | miu/l | 328 | 189 | 1% | name+unit+values | 0 | [0.62, 0.99, 1.21, 1.46, 1.72, 1.94, 2.33, 2.81, 3.58] | AF[0.3,4.2] AM[0.3,4.2] | N[298];A[30] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4610 | p-tyreotropiini | mu/l | mu/l | 52250 | 28486 | 98% | name+unit+values | 0 | [0.61, 0.98, 1.27, 1.53, 1.82, 2.16, 2.58, 3.16, 4.3] | AF[0.5,4.4] AM[0.5,4.5] MF[0.5,4] MM[0.5,4] | N[16278];A[5445];L[818];H[1397] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4611 | p-tyreotropiini |  |  | 940 | 520 | 2% | name+values | 62.98 | [0.069, 0.19, 0.37, 4.4, 4.9, 5.3, 5.9, 6.8, 9.6] | AF[0.4,4.2] AM[0.5,4.2] | A[674];L[99] | BELOW 45% |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4612 | p-tyreotropiini(ko) | mu/l | mu/l | 236 | 172 | 100% | name+unit+values | 0 | [0.48, 0.92, 1.16, 1.41, 1.59, 1.9, 2.21, 2.67, 3.42] | AF[0.3,4.5] AM[0.3,4.5] | N[208];A[28] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4613 | p-tyreotropiini(pi) | mu/l | mu/l | 170 | 132 | 100% | name+unit+values | 0 | [0.64, 0.98, 1.21, 1.44, 1.73, 1.96, 2.44, 2.89, 3.64] | AF[0.4,4] AM[0.4,4] | N[143];A[27] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4614 | s-bil | umol/l | umol/l | 17836 | 13504 | 99% | name+unit+values | 0 | [5.6, 7, 8, 9, 10, 11.5, 13.1, 16, 22.3] | AF[5,25] AM[5,25] MF[5,25] | N[6198];A[354];L[822];H[1077] |  | S -Bilirubiini |  | Serum |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4615 | s-bil |  |  | 195 | 179 | 1% | name | 83.59 |  | AF[5,25] AM[5,25] | A[12];L[89] | BELOW 64% | S -Bilirubiini |  | Serum |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4616 | s-bil-kj | umol/l | umol/l | 4825 | 3815 | 93% | name+unit+values | 0 | [2.2, 3, 3, 3.7, 4, 4.8, 5.4, 6.8, 9] | AF[,5] AM[,5] MF[,5] | N[1074];A[139];H[1390] |  | S -Bilirubiinikonjugaatit |  | Serum | Conjugated | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4617 | s-bil-kj |  |  | 340 | 325 | 7% | name | 100 |  | AF[,5] AM[,5] | N[46] | BELOW 95% | S -Bilirubiinikonjugaatit |  | Serum | Conjugated | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4618 | s-bupre | ug/l | ug/l | 103 | 46 | 39% | name+unit | 0 |  |  |  |  | S -Buprenorfiini |  | Serum |  | Buprenorphine [Mass/volume] in Serum or Plasma |
| 4619 | s-bupre |  |  | 113 | 46 | 43% | name | 84.96 |  |  |  |  | S -Buprenorfiini |  | Serum |  | Buprenorphine [Mass/volume] in Serum or Plasma |
| 4620 | s-tni |  |  | 171 | 164 | 70% | name | 100 |  |  | N[35] | NEG 15%, BELOW 82% | S -Troponiini I |  | Serum |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4621 | s-tnt | ng/l | ng/l | 164 | 150 | 2% | name+unit+values | 0 | [40, 42, 46, 52, 67, 91, 131, 206, 383] | AF[0,40] AM[0,40] | N[6];H[148] |  | S -Troponiini T |  | Serum |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4622 | s-tnt |  |  | 8477 | 6963 | 98% | name | 99.46 |  | AF[0,40] AM[0,40] MF[,40] | N[630];H[18] | NEG <1%, BELOW 98% | S -Troponiini T |  | Serum |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4623 | s-tsh | miu/l | miu/l | 95437 | 51397 | 23% | name+unit+values | 0 | [0.57, 0.91, 1.16, 1.38, 1.62, 1.89, 2.23, 2.71, 3.6] | AF[0.4,4] AM[0.4,4] | N[4431];A[1328];L[6343];H[6670] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4624 | s-tsh | mu/l | mu/l | 305661 | 151981 | 75% | name+unit+values | 0 | [0.61, 0.91, 1.13, 1.39, 1.6, 1.852, 2.2, 2.66, 3.5] | AF[0.4,4] AM[0.5,4] MF[0.4,4.5] MM[0.4,4.5] | N[114633];A[13834];L[15016];LL[36];H[12739];HH[22] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4625 | s-tsh | mlu/l | mu/l | 113 | 87 | 0% | name+unit+values | 0 | [0.33, 0.69, 1, 1.2, 1.4, 1.6, 2, 2.3, 2.9] | AF[0.4,4] AM[0.4,4] | N[51];A[14] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4626 | s-tsh | u/l | u/l | 142 | 86 | 0% | name+unit+values | 0 | [0.46, 0.88, 1.18, 1.48, 1.7, 2, 2.2, 2.58, 3.74] |  | N[57] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4627 | s-tsh |  |  | 5350 | 3571 | 1% | name | 100 |  | AF[0.4,4] AM[0.4,4] | N[122];A[842];L[2164];LL[85] | ABOVE <1%, BELOW 57% | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4628 | s-tyreotropiini | miu/l | miu/l | 403 | 302 | 38% | name+unit+values | 0 | [0.62, 0.97, 1.18, 1.32, 1.59, 1.82, 2.09, 2.5, 3.51] | AF[0.4,4] | N[346] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4629 | s-tyreotropiini | mu/l | mu/l | 643 | 471 | 61% | name+unit+values | 0.31 | [0.7, 0.97, 1.21, 1.46, 1.7, 2, 2.31, 2.98, 4] | AF[0.4,4] AM[0.4,4] | N[552];A[91] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4630 | se-bil | umol/l | umol/l | 526 | 266 | 84% | name+unit+values | 1.33 | [9, 13, 16, 20, 26, 36, 57, 118, 329] |  |  |  |  | Bilirubiini; -Bilirubiini | Secretion |  | Bilirubin.total [Moles/volume] in Body fluid |
| 4631 | se-bil |  |  | 102 | 68 | 16% | name | 100 |  |  |  | BELOW 53% |  | Bilirubiini; -Bilirubiini | Secretion |  | Bilirubin.total [Moles/volume] in Body fluid |
| 4632 | trombiiniaika,hus | s | s | 149 | 141 | 100% | name+unit+values | 0 | [16, 17, 17, 17, 17, 18, 18, 18, 19] | AF[16,19] AM[16,19] | N[33];A[14] |  |  |  |  |  | Thrombin time in Plasma |
| 4633 | troponiini | ng/l | ng/l | 2933 | 1961 | 91% | name+unit+values | 0 | [7, 8, 10, 12, 14, 17, 22, 31, 46] | AF[0,15] AM[0,15] | N[1615];H[1318] |  |  |  |  |  | Troponin.cardiac [Mass/volume] in Serum or Plasma |
| 4634 | troponiini |  |  | 273 | 228 | 9% | name | 100 |  | AF[0,15] AM[0,15] | N[266] |  |  |  |  |  | Troponin.cardiac [Mass/volume] in Serum or Plasma |
| 4635 | u-bil |  |  | 441 | 198 | 100% | name | 100 |  |  |  |  |  | Bilirubiini; -Bilirubiini | Urine |  | Bilirubin in Urine |
| 4636 | u-bil-o | estimate | estimate | 230 | 30 | 21% | name+unit | 3.04 |  |  |  |  | U -Bilirubiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Bilirubin [Presence] in Urine |
| 4637 | u-bil-o |  |  | 842 | 262 | 79% | name | 100 |  |  | N[126] | POS 2%, NEG 93% | U -Bilirubiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Bilirubin [Presence] in Urine |
| 4638 | u-bupre-o | estimate | estimate | 207 | 141 | 0% | name+unit | 100 |  |  |  |  | U -Buprenorfiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Buprenorphine [Presence] in Urine |
| 4639 | u-bupre-o |  |  | 46676 | 20725 | 100% | name | 100 |  |  | N[6922];A[2949] | POS 16%, NEG 80% | U -Buprenorfiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Buprenorphine [Presence] in Urine |
| 4640 | us-tsh | mu/l | mu/l | 417 | 417 | 84% | name+unit+values | 0.72 | [3.6, 4.7, 5.5, 6.3, 7.09, 7.9, 9.5, 12, 17] |  | N[66] |  | uS-Tyreotropiini |  | Umbilical (blood) serum |  | Thyrotropin [Units/volume] in Cord blood |

