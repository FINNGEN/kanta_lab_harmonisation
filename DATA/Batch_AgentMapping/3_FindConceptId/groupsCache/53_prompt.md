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
Here is group 53.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3007368 | IgG [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 25,880 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 1469793 | Spermatozoa [#] in Semen | LOINC | TRUE | 10*6 | 1.000 | 0 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 1.000 | 52,490 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.954 | 2,400 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.934 | 82,760 |
| 46234774 | IgG [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.930 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.923 | 3,119,440 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 36305389 | Ustekinumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.918 | 2,010 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.912 | 78,070,970 |
| 3006706 | IgM [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.908 | 1,390 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.906 | 0 |
| 3029083 | Spermatozoa Motile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.898 | 44,440 |
| 3965878 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay --trough | LOINC | TRUE | mg/L | 0.896 | 0 |
| 1259904 | Immunoglobulins and heavy-light chain panel - Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 21490769 | Venous blood temperature | LOINC | TRUE |  | 0.895 | 0 |
| 3008278 | IgA [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.894 | 2,310 |
| 37169927 | IgG mass concentration in CSF | SNOMED | TRUE |  | 0.894 | 0 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.889 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.886 | 0 |
| 43055144 | Spermatozoa [#] in Semen --post ejaculate | LOINC | TRUE | 10*6 | 0.885 | 14,940 |
| 3027572 | Xanthochromia [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.884 | 36,780 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.879 | 0 |
| 3040432 | Spermatozoa [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.879 | 0 |
| 3007798 | IgG/Albumin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.878 | 28,440 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.875 | 0 |
| 645540 | Spermatozoa Motile [#] in Semen | LOINC | FALSE |  | 0.874 | 0 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 3046029 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.868 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.868 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.866 | 359,320 |
| 645787 | Guselkumab [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.865 | 0 |
| 3018930 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.864 | 0 |
| 3034046 | IgD [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.864 | 0 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.863 | 11,540 |
| 36304449 | IgA, IgA1 and IgA2 panel - Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.862 | 103,253,800 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3005758 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.860 | 0 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.859 | 11,540 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3030381 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.858 | 0 |
| 3030379 | Thyrotropin [Units/volume] in Serum or Plasma --1.5 hours post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.858 | 0 |
| 3008919 | Primary Spermatocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.856 | 0 |
| 3022852 | IgG/Protein.total in Cerebral spinal fluid | LOINC | TRUE | % | 0.855 | 0 |
| 3036684 | Cells other than spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.855 | 0 |
| 3022981 | Spermatogonia [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.854 | 0 |
| 44816671 | Immunoglobulin light chains and heavy chains panel - Serum or Plasma | LOINC | TRUE |  | 0.854 | 0 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.854 | 0 |
| 3022932 | Gamma globulin [Mass/volume] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | mg/L | 0.853 | 1,460 |
| 3048015 | Spermatozoa [#/volume] in Semen --pre washing | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 40761995 | Spermatozoa Progressive [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 10,020 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.841 | 0 |
| 3025217 | Xanthochromia [Presence] of Body fluid Qualitative | LOINC | TRUE |  | 0.841 | 99,010 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.838 | 24,290 |
| 1092041 | Xanthochromia [Presence] of Specimen Qualitative | LOINC | TRUE |  | 0.836 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1091483 | SP100 and GP210 Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.830 | 0 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.829 | 0 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.827 | 2,790 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.827 | 0 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.825 | 0 |
| 1175452 | Monoclonal gammopathy panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3033658 | Prothrombin time (PT) actual/Normal | LOINC | TRUE | % | 0.824 | 8,572,880 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.823 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.823 | 16,880 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.822 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.821 | 0 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.821 | 520,380 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 14,130 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 37399695 | Presence of xanthochromia | SNOMED | TRUE |  | 0.816 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.815 | 142,730 |
| 648592 | Complement C3+C4+ C1q Ab.IgG panel - Serum or Plasma | LOINC | FALSE |  | 0.815 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.814 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.812 | 7,810 |
| 3002681 | Prothrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.812 | 0 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.809 | 160,580 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.807 | 76,920 |
| 3003771 | Antithrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.807 | 114,000 |
| 42870326 | Spermatozoa Motile [#] in Semen --post ejaculate | LOINC | TRUE | 10*6 | 0.805 | 3,630 |
| 21495040 | Spermatozoa Motile [#] in Semen by Automated count | LOINC | TRUE | 10*6 | 0.802 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.801 | 113,720 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.800 | 14,530 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.799 | 0 |
| 3041411 | Thromboelastography without activation panel - Blood | LOINC | TRUE |  | 0.797 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.793 | 8,740 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.793 | 358,790 |
| 4268295 | Plasma antithrombin III activity | SNOMED | TRUE |  | 0.792 | 1,162,770 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.792 | 0 |
| 3039594 | Extrinsic coagulation system with fibrinolysis inhibition thromboelastography panel - Blood | LOINC | TRUE |  | 0.792 | 1,090 |
| 43055496 | Extrinsic coagulation factor activity 4 panel - Platelet poor plasma | LOINC | TRUE |  | 0.791 | 0 |
| 43055495 | Intrinsic coagulation factor activity 4 panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.790 | 0 |
| 648878 | Global Hemostasis panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.789 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.788 | 6,310 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.788 | 2,580 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.785 | 145,370 |
| 1176129 | Coagulation factor VII activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.779 | 0 |
| 647894 | Global Hemostasis with Lysis panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.778 | 0 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.776 | 0 |
| 36032236 | Coagulation factor II activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.776 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.775 | 0 |
| 4014032 | Coagulation factor assay | SNOMED | TRUE |  | 0.775 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3036551 | Spermatozoa [Morphology] in Semen | LOINC | TRUE |  | 0.774 | 79,420 |
| 4065802 | CSF appearance: xanthochromia | SNOMED | TRUE |  | 0.774 | 0 |
| 36032232 | Coagulation factor X activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.773 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.773 | 1,136,100 |
| 36031832 | Coagulation factor V activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.772 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 4268621 | Lupus anticoagulant assay | SNOMED | TRUE |  | 0.771 | 62,750 |
| 3031160 | Spermatozoa Immotile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.771 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.768 | 0 |
| 42870551 | Thromboelastography after addtion of heparinase panel - Blood | LOINC | TRUE |  | 0.767 | 23,590 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.767 | 58,100 |
| 3966464 | Crystals panel - Urine | LOINC | TRUE |  | 0.767 | 0 |
| 43533387 | Sample icteric [Presence] of Cerebral spinal fluid Qualitative by Spectrophotometry | LOINC | TRUE |  | 0.767 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.765 | 282,360 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.765 | 0 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.763 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 3041650 | Intrinsic coagulation system with heparin inhibition thromboelastography panel - Blood | LOINC | TRUE |  | 0.761 | 0 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.758 | 2,440 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.758 | 28,000 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 40761536 | Microorganisms panel - Urine sediment | LOINC | TRUE |  | 0.756 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.750 | 225,450 |
| 3015370 | Fetal Nuchal fold Study observation US | LOINC | TRUE |  | 0.749 | 0 |
| 3020891 | Body temperature | LOINC | TRUE |  | 0.748 | 1,936,061,220 |
| 37164002 | Core body temperature measured in blood | SNOMED | TRUE |  | 0.744 | 0 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.741 | 0 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.740 | 69,690 |
| 3046082 | Antithrombin Ag [Presence] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.739 | 1,190 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 4265708 | Temperature of skin | SNOMED | TRUE |  | 0.735 | 1,922,310 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.731 | 5,430 |
| 37394218 | Plasma antithrombin III level | SNOMED | TRUE |  | 0.730 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.730 | 702,620 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.728 | 15,100 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.728 | 2,069,150 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.726 | 0 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.725 | 160,500 |
| 3031800 | Alpha 1 antitrypsin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.725 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.725 | 41,598,930 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.719 | 0 |
| 36031308 | Delta aPTT W excess hexagonal phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.719 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.719 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.718 | 3,062,840 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.716 | 48,490 |
| 3008803 | Fetal Nuchal fold Narrative Study observation US | LOINC | TRUE |  | 0.716 | 0 |
| 3046005 | Fetal Spine Length from T6 to L3 US | LOINC | TRUE |  | 0.716 | 0 |
| 3013176 | aPTT normal/actual in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.714 | 1,148,610 |
| 1091208 | aPTT.factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE |  | 0.711 | 0 |
| 42870500 | Reptilase time actual/Normal | LOINC | TRUE | % | 0.706 | 0 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.706 | 0 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.703 | 0 |
| 3040332 | Fetal Nasal bone diaphysis [Length] US | LOINC | TRUE |  | 0.702 | 5,940 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.699 | 1,080,290 |
| 1616701 | Thrombin generation test panel - Platelet poor plasma | LOINC | TRUE |  | 0.698 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.693 | 3,100,570 |
| 42870499 | Thrombin time actual/Normal | LOINC | TRUE | % | 0.692 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.691 | 28,990,570 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.686 | 1,537,530 |
| 21494667 | Xanthopterin [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | nmol/L | 0.681 | 0 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.680 | 0 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.679 | 52,179,580 |
| 40769420 | Coagulation index in Blood by Thromboelastography | LOINC | TRUE | 10*3.[arb'U]/L | 0.675 | 70,930 |
| 3038934 | Bilirubin.total [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.670 | 0 |
| 43533395 | Sample hemolyzed [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.670 | 0 |
| 1092350 | aPTT.factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.670 | 0 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.669 | 3,062,860 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.667 | 30,240,600 |
| 3049243 | Free Hemoglobin [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.667 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.666 | 3,880,820 |
| 4306269 | Prothrombin time normal | SNOMED | TRUE |  | 0.663 | 0 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.659 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.659 | 404,160 |
| 4265702 | Temperature of foot | SNOMED | TRUE |  | 0.655 | 0 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.651 | 84,960 |
| 21490688 | Body surface temperature | LOINC | TRUE |  | 0.649 | 0 |
| 3007416 | Body temperature - Intravascular | LOINC | TRUE |  | 0.648 | 15,080 |
| 3004529 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.647 | 194,680 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.641 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.637 | 415,320 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.628 | 0 |
| 4307180 | Partial thromboplastin time ratio | SNOMED | TRUE |  | 0.619 | 155,810 |
| 46285118 | Prothrombin time ratio | SNOMED | TRUE |  | 0.605 | 818,670 |
| 43533840 | Percent heparin inhibition [Ratio] in Serum | LOINC | TRUE | % | 0.595 | 2,760 |
| 4307179 | Activated partial thromboplastin time ratio | SNOMED | TRUE |  | 0.586 | 6,090 |
| 607832 | Serum phenytoin within therapeutic range | SNOMED | TRUE |  | 0.579 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.573 | 0 |
| 37175139 | Serum aminophylline within therapeutic range | SNOMED | TRUE |  | 0.571 | 0 |
| 4105327 | Therapeutic compound measurement | SNOMED | TRUE |  | 0.562 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2432 | -diagn. |  |  | 1487 | 1124 | 100% | name | 100 |  |  | N[709] |  |  |  |  |  |  |
| 2433 | -s.yht. | e6 | e6 | 1580 | 1182 | 94% | name+unit+values | 0 | [1.75, 9.8, 23.2, 45, 69, 95, 132, 173.8, 260] | AM[39,] MM[39,] | N[529];A[217];L[368] |  |  |  |  |  | Spermatozoa [#] in Semen |
| 2434 | -siitt. | e6/ml | e6/ml | 3162 | 1458 | 95% | name+unit+values | 0 | [1.8, 6.2, 15, 23, 31, 40, 51, 68, 96] | AM[15,] MM[15,] | N[1331];A[330];L[610] |  |  |  |  |  | Spermatozoa [#/volume] in Semen |
| 2435 | 30431 |  |  | 1294 | 470 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  |  |
| 2436 | ab-temp | °c | °c | 3691 | 1666 | 90% | name+unit+values | 0 | [36.5, 36.9, 37, 37, 37, 37, 37, 37.2, 37.7] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 2437 | ab-vkteho |  |  | 57639 | 8569 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 2438 | ab-vktemp |  |  | 2410 | 533 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 2439 | b-extem |  |  | 859 | 575 | 100% | name | 100 |  |  | N[129] |  |  |  | Blood |  | Thromboelastometry EXTEM panel - Blood |
| 2440 | b-fibtem |  |  | 858 | 574 | 100% | name | 100 |  |  | N[129] |  |  |  | Blood |  | Thromboelastometry FIBTEM panel - Blood |
| 2441 | b-hb,tk |  |  | 1021 | 734 | 100% | name+values | 0.59 | [99, 108, 115, 120, 126, 131, 136, 140, 150] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 2442 | b-intem |  |  | 671 | 463 | 100% | name | 100 |  |  | N[131] |  |  |  | Blood |  | Thromboelastometry INTEM panel - Blood |
| 2443 | b-talt.kn |  |  | 1142 | 792 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2444 | b-talt.kt |  |  | 1083 | 763 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2445 | b-tem |  |  | 1212 | 705 | 100% | name | 100 |  |  | N[507] |  |  |  | Blood |  | Thromboelastometry panel - Blood |
| 2446 | b-temp | °c | °c | 5254 | 1663 | 95% | name+unit+values | 3.1 | [36.7, 37, 37, 37, 37, 37, 37, 37.2, 37.7] |  |  |  |  |  | Blood |  | Temperature of Blood |
| 2447 | b-tnt- |  |  | 791 | 412 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 2448 | b-tntp |  |  | 1273 | 1133 | 96% | name | 100 |  | AF[,50] AM[,50] |  | NEG 4%, BELOW 96% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 2449 | botnia |  |  | 873 | 802 | 100% | name | 100 |  |  | N[873] |  |  |  |  |  |  |
| 2450 | fs-tth |  |  | 1117 | 878 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Thyrotropin [Units/volume] in Serum or Plasma --fasting |
| 2451 | li-igg. | mg/l | mg/l | 603 | 566 | 95% | name+unit+values | 0 | [13, 17, 22, 26, 31, 37, 46, 59, 86] |  | N[237];A[47];L[51];H[211] |  |  |  | Cerebrospinal fluid |  | IgG [Mass/volume] in Cerebral spinal fluid |
| 2452 | li-spektri |  |  | 1114 | 1078 | 97% | name | 100 |  |  | N[135] |  | Li-Spektri (320-640 nm) |  | Cerebrospinal fluid |  | Xanthochromia [Presence] in Cerebral spinal fluid by Spectrophotometry |
| 2453 | nt- |  |  | 3324 | 2553 | 100% | name+values | 4.36 | [0.8, 1, 1.01, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  |  |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 2454 | p-aptt-l |  |  | 1906 | 1521 | 100% | name | 100 |  |  | N[34] | POS 3%, NEG 88% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Plasma by aPTT |
| 2455 | p-aptt. | s | s | 829 | 761 | 96% | name+unit+values | 0 | [25, 26, 28, 29, 30, 31, 32, 34, 39] | AF[28,37] | N[204];A[171];L[74];H[42] |  |  |  | Plasma |  | aPTT [Time] in Plasma |
| 2456 | p-apttm/m |  |  | 1907 | 1520 | 100% | name+values | 95.6 | [0.9, 0.93, 0.95, 0.96, 0.97, 1, 1.04, 1.06, 1.11] |  | N[33] |  |  |  | Plasma |  | aPTT/aPTT.mean normal [Relative time] in Plasma |
| 2457 | p-at3. | % | % | 4852 | 4357 | 95% | name+unit+values | 0 | [83, 91, 96, 100, 104, 108, 112, 117, 124] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[1515];A[658];L[246];H[221] |  |  |  | Plasma |  | Antithrombin actual/normal [Relative activity] in Plasma |
| 2458 | p-hstni | ng/l | ng/l | 3259 | 1193 | 100% | name+unit+values | 0 | [1, 2, 3, 4, 6, 9, 14, 26, 62] | AF[0,16] AM[0,34] | A[709] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 2459 | p-hyyttek |  |  | 12999 | 4592 | 100% | name | 100 |  |  | N[66];A[6] |  |  |  | Plasma |  | Coagulation factor panel - Plasma |
| 2460 | p-ig |  |  | 2169 | 1429 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Immunoglobulins panel - Serum or Plasma |
| 2461 | p-sit3.1 |  |  | 774 | 694 | 100% | name | 100 |  |  | N[23] |  |  |  | Plasma |  |  |
| 2462 | p-sitr3.8 |  |  | 1063 | 790 | 100% | name | 100 |  |  | N[104] |  |  |  | Plasma |  |  |
| 2463 | p-talt.kn |  |  | 2008 | 1175 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 2464 | p-talt.kt |  |  | 1025 | 488 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 2465 | p-tnt-hy |  |  | 699 | 517 | 93% | name | 93.85 |  | AF[0,40] AM[0,40] |  | BELOW 91% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 2466 | p-tnt-lb |  |  | 991 | 635 | 86% | name | 100 |  | AF[,50] AM[,50] | A[69] | BELOW 93% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 2467 | p-tt- | % | % | 1432 | 250 | 98% | name+unit+values | 0 | [60.1, 72, 78, 83, 89, 95, 102, 112, 122] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | A[320] |  |  |  | Plasma |  | Prothrombin time actual/normal [Relative activity] in Plasma by Coagulation assay |
| 2468 | p-tt. | % | % | 5633 | 4961 | 94% | name+unit+values | 0 | [64, 79, 87, 93, 100, 106, 112, 120, 131] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[1700];A[700];L[315];H[287] |  |  |  | Plasma |  | Prothrombin time actual/normal [Relative activity] in Plasma by Coagulation assay |
| 2469 | p-ttr | % | % | 1114 | 419 | 93% | name+unit+values | 0 | [51, 61, 68, 74, 79, 83, 89, 95, 100] |  |  |  |  |  | Plasma |  | Time in therapeutic range [Ratio] |
| 2470 | pt-vartig |  |  | 2815 | 2783 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2471 | s-talt.kn |  |  | 1751 | 1038 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2472 | s-talt.kt |  |  | 1152 | 509 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2473 | s-talteen |  |  | 627 | 568 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2474 | s-usteki | mg/l | mg/l | 820 | 349 | 90% | name+unit+values | 0.12 | [1, 1.6, 2.1, 2.7, 3.3, 4.1, 4.7, 6, 8.5] |  | N[236] |  |  |  | Serum |  | Ustekinumab [Mass/volume] in Serum or Plasma |
| 2475 | sitrver3.8 |  |  | 650 | 637 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2476 | u-partik |  |  | 14758 | 4858 | 100% | name | 100 |  |  | N[21] |  |  |  | Urine |  | Urinalysis sediment panel - Urine |
| 2477 | u-partikk |  |  | 5462 | 2206 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis sediment panel - Urine |
| 2478 | u-sg | kg/l | kg/l | 3821 | 2147 | 98% | name+unit+values | 0 | [1.005, 1.01, 1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.025] |  | N[130] |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2479 | u-suht-hy |  |  | 2336 | 1280 | 100% | name+values | 10.7 | [1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025, 1.025] | AF[1,1.03] AM[1,1.03] |  | ABOVE 1%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2480 | u-suhti. |  |  | 25914 | 11547 | 100% | name+values | 3.89 | [1.009, 1.01, 1.012, 1.014, 1.015, 1.017, 1.02, 1.021, 1.025] |  | N[7118] | ABOVE 2%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 2481 | u-suhtih | kg/l | kg/l | 46612 | 13722 | 83% | name+unit+values | 0.01 | [1.01, 1.01, 1.013, 1.015, 1.015, 1.018, 1.02, 1.022, 1.025] | AF[1.01,1.03] AM[1,1.03] MF[1,1.03] MM[1,1.03] | N[5743];A[6711] |  |  |  | Urine |  | Specific gravity of Urine |
| 2482 | u-suhtih |  |  | 9855 | 3921 | 17% | name | 100 |  | AF[1.01,1.02] AM[1.01,1.03] MF[1.01,] | N[570];A[553] | ABOVE 3%, BELOW 1% |  |  | Urine |  | Specific gravity of Urine |
| 2483 | u-suhtiv |  |  | 766 | 525 | 100% | name+values | 0.13 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2484 | vb-temp | °c | °c | 18944 | 6043 | 96% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  | N[10] |  |  |  | Venous blood |  | Temperature of Venous blood |
| 2485 | vb-temp |  |  | 696 | 559 | 4% | name | 98.13 |  |  |  |  |  |  | Venous blood |  | Temperature of Venous blood |

