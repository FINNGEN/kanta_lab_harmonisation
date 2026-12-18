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
Here is group 34.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3046519 | Ej Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 39,120 |
| 3046209 | OJ Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,910 |
| 21492993 | HIV 1+2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 22,120 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 14,560 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 13,420 |
| 3040944 | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3040926 | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3024614 | Yersinia enterocolitica O:3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.973 | 0 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 103,140 |
| 43533927 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Rapid immunoassay | LOINC | TRUE |  | 0.968 | 0 |
| 40771495 | HIV 1 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.967 | 31,490 |
| 3028504 | Yersinia enterocolitica O:9 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.966 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 3011736 | Yersinia pseudotuberculosis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3023849 | Yersinia enterocolitica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.959 | 0 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 5,430 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.952 | 5,430 |
| 3040617 | Yersinia pseudotuberculosis 2 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.952 | 0 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.951 | 2,500 |
| 44786763 | Proteinase 3 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 23,720 |
| 3038981 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.945 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3051669 | Proteinase 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 243,660 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.942 | 1,444,800 |
| 3052636 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.940 | 0 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.938 | 0 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.938 | 362,220 |
| 43533928 | HIV 1+2 IgG Ab [Presence] in Blood by Rapid immunoassay | LOINC | TRUE |  | 0.936 | 0 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 2,510 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 8,540 |
| 3035630 | Yersinia enterocolitica O:3 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.930 | 75,470 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 0 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3038714 | Yersinia pseudotuberculosis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.925 | 0 |
| 21493867 | HIV 2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.925 | 31,440 |
| 3032965 | HIV 1+2 Ab [Presence] in Specimen by Rapid immunoassay | LOINC | TRUE |  | 0.925 | 44,780 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 2,360 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3012866 | Yersinia enterocolitica O:9 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.922 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.922 | 250,920 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3005709 | Yersinia enterocolitica O:5 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 1469717 | HIV1+2 Ab and Treponema pallidum Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 1761598 | Borrelia burgdorferi.VlsE1+pepC10 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 1,500 |
| 3041998 | Yersinia enterocolitica Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.916 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 6,430 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 42870556 | OJ Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 8,530 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.912 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.910 | 6,811,540 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 42529529 | Ej Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.908 | 0 |
| 3024474 | Albumin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.908 | 109,580 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 0.907 | 14,500 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3040606 | Yersinia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 0 |
| 3027124 | Yersinia enterocolitica O:8 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.905 | 0 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3010493 | Viscosity of Serum | LOINC | TRUE | cP | 0.898 | 27,540 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3041488 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.896 | 0 |
| 40766265 | Proteinase 3 Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 0 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 37161076 | Golimumab mass concentration in serum | SNOMED | TRUE |  | 0.889 | 0 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 645442 | OJ Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3000911 | Albumin/Globulin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 3043499 | Albumin/Creatinine [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 42529058 | PL-7 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.877 | 0 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 647596 | PL-7 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 9,080 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3007798 | IgG/Albumin [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.868 | 28,440 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 649313 | Ej Ab [Measurement] in Serum | LOINC | FALSE |  | 0.860 | 0 |
| 648938 | Albumin [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.859 | 0 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.859 | 8,540 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 1175673 | Myeloperoxidase Ab.IgG and Proteinase 3 Ab.IgG Panel - Serum | LOINC | TRUE |  | 0.857 | 0 |
| 3048888 | OJ Ab [Presence] in Serum by Radioimmunoprecipitation assay (RIPA) | LOINC | TRUE |  | 0.856 | 1,690 |
| 1091206 | PL-7 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.855 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 2,040 |
| 645787 | Guselkumab [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.853 | 0 |
| 1091390 | OJ Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 3001981 | E Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 6,100 |
| 3010279 | Albumin [Mass/volume] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | mg/L | 0.849 | 17,700 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.847 | 14,130 |
| 46234765 | Albumin [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 4,188,400 |
| 37169128 | Albumin mass concentration in CSF | SNOMED | TRUE |  | 0.843 | 0 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.842 | 0 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.839 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 44805228 | Proteinase 3 IgG antibody measurement | SNOMED | TRUE |  | 0.838 | 0 |
| 40768021 | He Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3052971 | Ej Ab [Presence] in Serum by Radioimmunoprecipitation assay (RIPA) | LOINC | TRUE |  | 0.837 | 2,160 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 2,360 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.835 | 0 |
| 3013247 | Albumin in CSF/Albumin in Serum or Plasma | LOINC | TRUE | 1 | 0.834 | 13,310 |
| 37208685 | Proteinase 3 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.833 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3025123 | LW Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.830 | 0 |
| 40760887 | Myeloperoxidase Ab and Proteinase 3 panel - Serum | LOINC | TRUE |  | 0.830 | 8,110 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 0 |
| 40771471 | Albumin/Globulin [Mass Ratio] in Cerebral spinal fluid by Electrophoresis | LOINC | TRUE | % | 0.828 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 8,090 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.826 | 0 |
| 36303722 | Certolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.825 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.823 | 109,190 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.823 | 0 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.822 | 0 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 1091391 | Ej Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 3041907 | Viscosity of Serum Qualitative | LOINC | TRUE |  | 0.817 | 0 |
| 3024316 | Viscosity of Plasma | LOINC | TRUE | cP | 0.816 | 12,140 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 44816761 | IgA.kappa/IgA.lambda [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.815 | 2,270 |
| 3021492 | IgG/Albumin [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.813 | 7,700 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3966040 | Es^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.809 | 0 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.809 | 0 |
| 21494115 | PM-SCL-75 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.806 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 42529588 | OJ Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.805 | 1,560 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.800 | 27,120 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.800 | 0 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.798 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.797 | 0 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 40770974 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.784 | 0 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.780 | 2,270 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.779 | 11,560 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.778 | 0 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.778 | 0 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.778 | 2,829,810 |
| 40761890 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.774 | 0 |
| 40761889 | Glomerular basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.774 | 0 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 2,950 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.771 | 2,270 |
| 4137445 | Glomerular basement membrane antibody-IgG measurement | SNOMED | TRUE |  | 0.770 | 0 |
| 3966679 | Jo sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.762 | 0 |
| 42529265 | OJ IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.758 | 0 |
| 3020509 | Albumin/Globulin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.758 | 91,473,850 |
| 4058480 | Blood/plasma viscosimetry | SNOMED | TRUE |  | 0.757 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.752 | 1,655,540 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.747 | 2,300,850 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.741 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.737 | 207,270 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.735 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.733 | 0 |
| 3010190 | Viscosity of Body fluid | LOINC | TRUE | cP | 0.719 | 8,520 |
| 3005991 | Glycerol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.711 | 0 |
| 4153143 | Plasma viscosity measurement | SNOMED | TRUE |  | 0.710 | 0 |
| 4267527 | Plasma viscosity - finding | SNOMED | TRUE |  | 0.707 | 0 |
| 3028652 | Viscosity of Blood | LOINC | TRUE | cP | 0.704 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 40769532 | Skin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.699 | 0 |
| 3009931 | Hyaluronate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.688 | 4,670 |
| 40769531 | Skin Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.682 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.666 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.657 | 0 |
| 3007098 | Appearance of Serum | LOINC | TRUE |  | 0.654 | 1,236,550 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 37171348 | Skin antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.649 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.648 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |
| 1091719 | Skin IgG Ab [Presence] in Serum by Human split skin substrate | LOINC | TRUE |  | 0.605 | 0 |
| 3006568 | Epidermis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.596 | 0 |
| 648000 | Epidermis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.596 | 0 |
| 36770176 | Skin | Cancer Modifier | TRUE |  | 0.592 | 0 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.591 | 0 |
| 4195504 | Serum appearance | SNOMED | TRUE |  | 0.590 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1557 | -ej-ab |  |  | 819 | 714 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  | Antibodies | EJ Ab [Presence] in Serum |
| 1558 | -oj-ab |  |  | 819 | 714 | 100% | name | 100 |  |  |  |  |  |  |  | Antibodies | OJ Ab in Serum |
| 1559 | -pocabrc |  |  | 35243 | 19842 | 100% | name | 100 |  |  | N[23517] |  |  |  |  |  | Blood gas panel - Capillary blood |
| 1560 | -viskos. |  |  | 1736 | 1256 | 100% | name | 100 |  |  | N[792] |  |  |  |  |  | Viscosity in Serum or Plasma |
| 1561 | b-ba/abs | e9/l | e9/l | 2103 | 642 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.03, 0.04, 0.05, 0.05, 0.07] |  |  |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 1562 | b-eosabs | e9/l | e9/l | 1670 | 403 | 95% | name+unit+values | 0 | [0, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4] | AF[0,0.5] | A[71] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 1563 | b-ly/abs | e9/l | e9/l | 2103 | 642 | 100% | name+unit+values | 0 | [1.01, 1.24, 1.47, 1.65, 1.83, 2.01, 2.2, 2.5, 2.99] |  |  |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 1564 | b-mo/abs | e9/l | e9/l | 2103 | 642 | 100% | name+unit+values | 0 | [0.37, 0.43, 0.49, 0.53, 0.58, 0.64, 0.69, 0.77, 0.91] |  |  |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 1565 | b-neu/abs | e9/l | e9/l | 2097 | 641 | 100% | name+unit+values | 0 | [1.9, 2.3, 2.7, 3, 3.3, 3.8, 4.3, 5, 6.2] |  |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 1566 | b-neutabs | e9/l | e9/l | 5579 | 1190 | 100% | name+unit+values | 0 | [1.9, 2.5, 2.9, 3.3, 3.7, 4.1, 4.6, 5.35, 6.7] | AF[1.7,7] AM[1.7,7] | N[78];A[561] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 1567 | ej-ab |  |  | 1434 | 1287 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  | Antibodies | EJ Ab [Presence] in Serum |
| 1568 | iga/prealb |  |  | 2064 | 1776 | 100% | name+values | 0.78 | [5, 6, 8, 9, 11, 13, 16, 22, 39] | AF[,50] AM[,50] MF[,50] MM[,50] | N[1174];A[59];H[89] |  |  |  |  |  | IgA/Prealbumin [Mass Ratio] in Serum or Plasma |
| 1569 | li-/s-alb | mg/g | mg/g | 1163 | 1082 | 95% | name+unit+values | 0 | [2.91, 3.56, 4.04, 4.49, 4.99, 5.66, 6.58, 8.29, 11.29] |  | N[435];A[136];H[76] |  |  |  | Cerebrospinal fluid |  | Albumin/Albumin.serum [Mass Ratio] in Cerebral spinal fluid |
| 1570 | oj-ab |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  | Antibodies | OJ Ab [Presence] in Serum |
| 1571 | pt-polambs |  |  | 698 | 695 | 100% | name | 100 |  |  | N[43] |  |  |  | Patient |  | Polysomnography panel |
| 1572 | s-adali | mg/l | mg/l | 1299 | 800 | 68% | name+unit+values | 0.31 | [4.32, 6.32, 8, 9.28, 10.6, 12, 13.4, 15, 17.9] |  | N[40];A[108];H[10] |  | S -Adalimumabi |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 1573 | s-adali |  |  | 615 | 360 | 32% | name+values | 18.54 | [3.3, 5.12, 6.9, 8.24, 9.36, 11.04, 13.2, 15.04, 17.84] |  |  | ABOVE 7%, BELOW 7% | S -Adalimumabi |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 1574 | s-ejab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | EJ Ab [Presence] in Serum |
| 1575 | s-golim | mg/l | mg/l | 821 | 466 | 84% | name+unit+values | 0.12 | [0.5, 0.9, 1.1, 1.4, 1.7, 2, 2.4, 3, 4.2] |  | N[121];A[54] |  | S -Golimumabi |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 1576 | s-ihoab |  |  | 2634 | 2087 | 100% | name | 100 |  |  | N[461] |  |  |  | Serum |  | Skin Ab in Serum |
| 1577 | s-ojab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | OJ Ab [Presence] in Serum |
| 1578 | s-pl7ab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 3%, NEG 96% |  |  | Serum | Qualitative test (also semi-quantitative) | PL-7 Ab [Presence] in Serum |
| 1579 | s-pm75abo |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 2%, NEG 97% |  |  | Serum |  | PM-Scl 75 Ab [Presence] in Serum |
| 1580 | s-pr3abg |  |  | 788 | 744 | 94% | name | 98.6 |  | AF[,2] AM[,2] | N[6];H[9] | BELOW 98% |  |  | Serum |  | Proteinase 3 IgG Ab [Units/volume] in Serum |
| 1581 | s-vaskuab |  |  | 1068 | 993 | 100% | name | 100 |  |  | N[515] |  |  |  | Serum |  | Glomerular basement membrane and Myeloperoxidase and Proteinase 3 IgG Ab panel - Serum |
| 1582 | s-vedol | mg/l | mg/l | 1630 | 571 | 88% | name+unit+values | 0 | [11, 14, 18, 21, 24, 28, 32, 37, 44] |  | N[552] |  | S -Vedolitsumabi |  | Serum |  | Vedolizumab [Mass/volume] in Serum or Plasma |
| 1583 | s-viseabg |  |  | 817 | 646 | 95% | name+values | 73.19 | [13, 18, 25, 35, 43, 57, 83, 124, 175] | AF[,10] AM[,10] | N[80];A[147];H[92] | ABOVE 4%, BELOW 24% |  |  | Serum |  | Borrelia burgdorferi VlsE IgG Ab [Units/volume] in Serum |
| 1584 | s-viseabm |  |  | 765 | 601 | 86% | name+values | 63.66 | [8, 13, 17, 22, 25, 30, 34, 45, 73] | AF[,18] AM[,18] | N[88];A[154];H[76] | ABOVE 5%, BELOW 10% |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1585 | s-vlseabg | au/ml | au/ml | 1332 | 980 | 23% | name+unit+values | 0 | [8, 12, 17, 25, 36, 55, 80, 117, 173] | AF[,10] AM[,10] MF[,10] MM[,10] | N[66];A[549];H[559] |  |  |  | Serum |  | Borrelia burgdorferi VlsE IgG Ab [Units/volume] in Serum |
| 1586 | s-vlseabg |  |  | 4486 | 3833 | 77% | name+values | 95.32 | [8, 12, 16, 22, 34, 47, 64, 79, 156] | AF[,10] AM[,10] MF[,10] MM[,10] | N[2410];A[141];H[260] | ABOVE 5%, BELOW 36% |  |  | Serum |  | Borrelia burgdorferi VlsE IgG Ab [Units/volume] in Serum |
| 1587 | s-vlseabm | au/ml | au/ml | 2311 | 1766 | 40% | name+unit+values | 0 | [7, 9, 12, 15, 18, 22, 29, 41, 66] | AF[,18] AM[,18] MF[,18] MM[,18] | N[410];A[634];H[502] |  |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1588 | s-vlseabm |  |  | 3502 | 3068 | 60% | name+values | 89.41 | [7, 9, 12, 16, 19, 24, 32, 38, 76] | AF[,18] AM[,18] MF[,18] MM[,18] | N[2116];A[103];H[259] | ABOVE 5%, BELOW 15% |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1589 | s-yer3ab |  |  | 1224 | 1173 | 76% | name | 98.45 |  | AF[,320] AM[,320] | N[355] | BELOW 98% |  |  | Serum |  | Yersinia enterocolitica 3 Ab [Titer] in Serum |
| 1590 | s-yer9ab |  |  | 1451 | 1381 | 90% | name | 98.97 |  | AF[,160] AM[,160] | N[435] | BELOW 99% |  |  | Serum |  | Yersinia enterocolitica 9 Ab [Titer] in Serum |
| 1591 | s-yerp1ab |  |  | 1435 | 1359 | 89% | name | 99.23 |  | AF[,160] AM[,160] | N[454] | BELOW 99% |  |  | Serum |  | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum |
| 1592 | s-yerp3ab |  |  | 1524 | 1440 | 95% | name | 99.54 |  | AF[,160] AM[,160] | N[441] | BELOW 99% |  |  | Serum |  | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum |
| 1593 | u-ds5b |  |  | 1156 | 1103 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 1594 | u-ds6a |  |  | 1325 | 1235 | 100% | name | 100 |  |  |  | NEG 3% |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 1595 | vt-phivab |  |  | 516 | 499 | 100% | name | 100 |  |  |  |  |  |  | Point-of-care test |  | HIV 1+2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay |

