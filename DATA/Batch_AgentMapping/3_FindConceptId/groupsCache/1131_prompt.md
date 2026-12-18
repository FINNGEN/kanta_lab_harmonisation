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
Here is group 1131.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3012133 | Amylase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 1.000 | 141,670 |
| 3017315 | Amylase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 1.000 | 26,340 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 7,957,750 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 49,570 |
| 3008691 | Amylase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 1.000 | 110,530 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 1.000 | 0 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 267,340 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 434,680 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.970 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.967 | 0 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.965 | 25,350 |
| 42868730 | Amylase.pancreatic [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.956 | 0 |
| 3046839 | Endomysium IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.955 | 8,420 |
| 42868742 | Amylase.pancreatic [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.954 | 0 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 6,430 |
| 40763593 | Tryptase.beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.945 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.942 | 33,315,770 |
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.939 | 13,270 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 0 |
| 3019396 | Amylase.pancreatic [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.935 | 0 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 0 |
| 3048601 | Amylase.pancreatic [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.932 | 6,020 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 5,780 |
| 1091389 | Endomysium IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.925 | 0 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.924 | 0 |
| 3027502 | Tryptase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.922 | 0 |
| 3001415 | Amylase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.921 | 0 |
| 3044928 | Microscopic observation [Identifier] in Specimen by Electron microscopy | LOINC | TRUE |  | 0.920 | 0 |
| 3004905 | Lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.919 | 23,907,220 |
| 3000570 | Elastase.pancreatic [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.919 | 119,170 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.916 | 157,010 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.916 | 0 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.912 | 25,560 |
| 3037597 | Macroamylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.910 | 1,180 |
| 40762132 | Amylase [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.908 | 0 |
| 3020961 | Endomysium IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 14,650 |
| 3040995 | Amylase [Enzymatic activity/volume] in 12 hour Urine | LOINC | TRUE | U/L | 0.904 | 0 |
| 3036705 | Amylase [Enzymatic activity/volume] in 2 hour Urine | LOINC | TRUE | U/L | 0.904 | 0 |
| 646932 | Endomysium IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 3042655 | Tryptase [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.900 | 0 |
| 3043739 | Amylase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.895 | 0 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 7,380 |
| 3021476 | Amylase [Enzymatic activity/volume] in Duodenal fluid | LOINC | TRUE | U/L | 0.887 | 0 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 3030968 | Amylase [Enzymatic activity/volume] in Urine collected for unspecified duration | LOINC | TRUE | U/L | 0.884 | 0 |
| 646602 | Tryptase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3021162 | Amylase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.882 | 11,860 |
| 3008834 | Endomysium IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 16,090 |
| 3031086 | Tryptase.mature [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.878 | 0 |
| 46235169 | Amylase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.876 | 59,400 |
| 1450376 | Amylase enzyme activity in urine | SNOMED | TRUE |  | 0.876 | 0 |
| 3032773 | Endomysium IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 1,640 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.873 | 12,080 |
| 3045996 | Lipase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.871 | 105,730 |
| 37170103 | Amylase arbitrary concentration in pleural fluid | SNOMED | TRUE |  | 0.870 | 0 |
| 4184276 | Amylase measurement, peritoneal fluid | SNOMED | TRUE |  | 0.869 | 0 |
| 3043944 | Alkaline phosphatase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.869 | 0 |
| 3040652 | Amylase [Units/volume] in 24 hour Urine | LOINC | TRUE | [dye'U] | 0.869 | 0 |
| 36303626 | Amylase.pancreatic [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.867 | 0 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.866 | 0 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.865 | 5,550 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.864 | 362,010,460 |
| 3022780 | Almecillin [Susceptibility] | LOINC | TRUE |  | 0.863 | 0 |
| 3043024 | Amylase [Presence] in Body fluid | LOINC | TRUE |  | 0.862 | 0 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.862 | 0 |
| 4166837 | Amylase measurement, pleural fluid | SNOMED | TRUE |  | 0.861 | 0 |
| 44816883 | Amylase [Enzymatic activity/volume] in Saliva (oral fluid) | LOINC | TRUE | U/L | 0.860 | 0 |
| 3004142 | Amylase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.860 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.860 | 20,005,040 |
| 3048752 | Lipase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.859 | 1,500 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.858 | 0 |
| 3016801 | Amylase [Enzymatic activity/volume] in Gastric fluid | LOINC | TRUE | U/L | 0.858 | 0 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.857 | 43,730 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.856 | 338,020 |
| 3016091 | Mezlocillin [Susceptibility] | LOINC | TRUE |  | 0.856 | 9,350 |
| 40763811 | Methylenedioxyethylamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.852 | 7,300 |
| 3017341 | Amylase [Enzymatic activity/volume] in Amniotic fluid | LOINC | TRUE | U/L | 0.849 | 0 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.848 | 9,040,580 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.847 | 0 |
| 46235379 | Methylenedioxymethamphetamine+Methylenedioxyamphetamine [Presence] in Blood | LOINC | TRUE |  | 0.845 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.842 | 0 |
| 3012234 | Amdinocillin [Susceptibility] | LOINC | TRUE |  | 0.841 | 0 |
| 40763810 | Methylenedioxyamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.841 | 2,340 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.840 | 49,040 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.839 | 0 |
| 3023221 | Lipoprotein lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.839 | 274,120 |
| 3033834 | Cefmenoxime [Susceptibility] | LOINC | TRUE |  | 0.838 | 0 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.838 | 49,500 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.838 | 0 |
| 40763845 | Methylenedioxymethamphetamine [Presence] in Gastric fluid | LOINC | TRUE |  | 0.837 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.836 | 0 |
| 3007222 | Microscopic observation [Identifier] in Tissue by Silver nitrate stain | LOINC | TRUE |  | 0.836 | 0 |
| 3009403 | Ampicillin [Susceptibility] | LOINC | TRUE |  | 0.835 | 1,371,460 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.835 | 0 |
| 3025195 | Pivampicillin [Susceptibility] | LOINC | TRUE |  | 0.834 | 0 |
| 3034838 | Amoxicillin [Susceptibility] | LOINC | TRUE |  | 0.833 | 58,660 |
| 3012622 | Cloxacillin [Susceptibility] | LOINC | TRUE |  | 0.831 | 0 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.828 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.828 | 114,250 |
| 3038144 | Cefotiam [Susceptibility] | LOINC | TRUE |  | 0.827 | 0 |
| 40758862 | Cefotiam hexetil [Susceptibility] | LOINC | TRUE |  | 0.827 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.827 | 0 |
| 37208812 | Lipase enzyme activity in serum | SNOMED | TRUE |  | 0.825 | 0 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.825 | 9,465,980 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.821 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.821 | 3,520 |
| 3004959 | Base excess in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.819 | 378,200 |
| 1616418 | Base excess standard in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 0 |
| 3026286 | Lipase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.814 | 30,930 |
| 3006469 | Lipase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.814 | 4,020 |
| 1616880 | Base excess standard in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.810 | 0 |
| 3020320 | Base excess in Cord blood by calculation | LOINC | TRUE | mmol/L | 0.809 | 86,050 |
| 3034965 | Elastase.pancreatic [Presence] in Stool | LOINC | TRUE |  | 0.808 | 202,760 |
| 3023411 | Lipase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.805 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.800 | 0 |
| 37172644 | Tryptase enzyme activity in serum | SNOMED | TRUE |  | 0.799 | 0 |
| 3000374 | Elastase.pancreatic [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.799 | 7,030 |
| 37162425 | Elastase mass content in faeces | SNOMED | TRUE |  | 0.797 | 0 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.796 | 0 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.795 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.793 | 24,690 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.792 | 0 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.792 | 1,178,870 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.791 | 2,326,960 |
| 1617144 | Base excess standard in Cord blood by calculation | LOINC | TRUE | mmol/L | 0.786 | 0 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.786 | 2,380,050 |
| 3030537 | Base excess in Capillary blood from Fetus by calculation | LOINC | TRUE | mmol/L | 0.785 | 0 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.781 | 71,043,200 |
| 3018759 | Base deficit in Venous cord blood | LOINC | TRUE | mmol/L | 0.781 | 3,880 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.781 | 16,986,780 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.778 | 142,410 |
| 3035372 | Lipase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.778 | 0 |
| 3035536 | Lipase [Enzymatic activity/volume] in Body fluid --1st specimen post Sincalide | LOINC | TRUE | U/L | 0.778 | 0 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.775 | 0 |
| 3003101 | Alpha 1 antitrypsin [Mass/mass] in Stool | LOINC | TRUE | /10*3 | 0.775 | 1,950 |
| 3001667 | Chymotrypsin [Mass/mass] in Stool | LOINC | TRUE | /10*9 | 0.775 | 0 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.773 | 0 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.771 | 0 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.767 | 2,100 |
| 3003815 | Chymotrypsin [Enzymatic activity/mass] in Stool | LOINC | TRUE | 10*3.U/kg | 0.764 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.761 | 0 |
| 3014717 | Alpha 1 antitrypsin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.749 | 1,080 |
| 3020535 | Elastase.pancreatic [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.739 | 14,260 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.737 | 327,940 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5928 | -amyl | u/l | u/l | 4453 | 805 | 92% | name+unit+values | 0.02 | [41, 91, 165, 271, 442, 758, 1320, 2643, 7634] |  | N[1649] |  |  |  |  |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 5929 | -amyl |  |  | 376 | 249 | 8% | name | 100 |  |  | N[189] | BELOW 65% |  |  |  |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 5930 | -em-bl |  |  | 104 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5931 | -mesillinaami |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mecillinam [Susceptibility] |
| 5932 | as-amyl | u/l | u/l | 293 | 237 | 85% | name+unit+values | 0 | [8, 11, 16, 18, 23, 33, 49, 203, 2228] |  |  |  | As-Amylaasi |  | Ascitic fluid |  | Amylase [Enzymatic activity/volume] in Peritoneal fluid |
| 5933 | e-erybla | e9/l | e9/l | 380 | 143 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Erythrocyte |  | Erythrocytes.nucleated [#/volume] in Blood |
| 5934 | ekstaasi |  |  | 112 | 57 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methylenedioxymethamphetamine [Presence] |
| 5935 | f-elastaasi-1 | ug/g | ug/g | 150 | 123 | 48% | name+unit+values | 0 | [29, 64, 125, 171, 249, 318, 391, 452, 598] | AF[200,] AM[200,] | N[19];A[40];L[25] |  |  |  | Feces |  | Pancreatic elastase 1 [Mass/mass] in Stool |
| 5936 | f-elastaasi-1 |  |  | 161 | 136 | 52% | name | 60.25 |  | AF[200,] | N[13];L[46] | ABOVE 47% |  |  | Feces |  | Pancreatic elastase 1 [Mass/mass] in Stool |
| 5937 | f-elastaasi1 | ug/g | ug/g | 336 | 259 | 68% | name+unit+values | 1.19 | [60, 103, 124, 154, 182, 216, 259, 309, 402] | AF[200,] | N[33];A[178];L[8] |  |  |  | Feces |  | Pancreatic elastase 1 [Mass/mass] in Stool |
| 5938 | f-elastaasi1 |  |  | 157 | 141 | 32% | name | 100 |  | AF[200,] | N[28];A[14] | ABOVE 49% |  |  | Feces |  | Pancreatic elastase 1 [Mass/mass] in Stool |
| 5939 | fp-amyl | u/l | u/l | 166 | 120 | 100% | name+unit+values | 0 | [39, 47, 54, 60, 65, 71, 77, 86, 101] |  | A[9] |  |  | Amylaasi | Fasting plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5940 | fp-lipaasi | u/l | u/l | 110 | 51 | 100% | name+unit | 0 |  |  | N[19];A[38];H[17] |  |  |  | Fasting plasma |  | Lipase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5941 | l-erblast | u/100leuk | u/100leuk | 1314 | 418 | 85% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 3, 5, 9] |  |  |  |  |  | Leukocyte |  | Erythrocytes.nucleated/100 leukocytes in Blood |
| 5942 | l-erblast |  |  | 133 | 82 | 9% | name+values | 11.28 | [1, 1, 1, 1, 2, 3, 4, 5, 9] |  |  |  |  |  | Leukocyte |  | Erythrocytes.nucleated/100 leukocytes in Blood |
| 5943 | pa-amyl | u/l | u/l | 189 | 89 | 94% | name+unit+values | 0 | [6, 9, 13, 24, 37, 72, 393, 2039, 15620] |  |  |  | Pa-Amylaasi |  | Pancreatic juice |  | Amylase [Enzymatic activity/volume] in Pancreatic fluid |
| 5944 | pf-amyl | u/l | u/l | 557 | 446 | 69% | name+unit+values | 0 | [12, 16, 20, 24, 28, 33, 39, 48, 64] |  |  |  | Pf-Amylaasi |  | Pleural fluid |  | Amylase [Enzymatic activity/volume] in Pleural fluid |
| 5945 | pf-amyl |  |  | 254 | 222 | 31% | name | 100 |  |  |  | BELOW 6% | Pf-Amylaasi |  | Pleural fluid |  | Amylase [Enzymatic activity/volume] in Pleural fluid |
| 5946 | pt-terveystarkastus |  |  | 122 | 117 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5947 | s-amyl | u/l | u/l | 11796 | 10044 | 99% | name+unit+values | 0.03 | [33, 40, 45, 50, 54, 60, 66, 75, 91] | AF[25,120] AM[25,120] MF[25,120] | N[4376];A[160];L[252];H[313] |  | S -Amylaasi |  | Serum |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 5948 | s-amyl |  |  | 136 | 124 | 1% | name+values | 22.79 | [34, 40, 46, 53, 62, 67, 85, 124, 159] | AF[25,120] | N[49];A[18];L[8] |  | S -Amylaasi |  | Serum |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 5949 | s-ema-aba |  |  | 207 | 195 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Serum | IgA antibodies | Endomysium IgA Ab [Presence] in Serum |
| 5950 | s-emaaba |  |  | 153 | 151 | 95% | name | 100 |  |  |  | NEG 88% |  |  | Serum |  | Endomysium IgA Ab [Presence] in Serum |
| 5951 | se-amyl | u/l | u/l | 1785 | 667 | 87% | name+unit+values | 0.78 | [8, 15, 24, 42, 80, 197, 551, 1620, 8901] |  | N[23] |  | Se-Amylaasi |  | Secretion |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 5952 | se-amyl |  |  | 277 | 176 | 13% | name | 100 |  |  | N[16] | ABOVE 20%, BELOW 18% | Se-Amylaasi |  | Secretion |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 5953 | tark4(paasto) |  |  | 192 | 160 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5954 | terveystarkeipaastoa |  |  | 139 | 133 | 100% | name | 100 |  |  | N[139] |  |  |  |  |  |  |
| 5955 | tryptaasi | ug/l | ug/l | 187 | 132 | 100% | name+unit+values | 0 | [2.9, 3.5, 4.4, 5.4, 6.2, 7.6, 14.7, 26.9, 95.1] | AF[0,13.5] AM[0,13.5] | N[69];A[49];H[11] |  |  |  |  |  | Tryptase [Mass/volume] in Serum or Plasma |
| 5956 | ts-em-valu |  |  | 373 | 363 | 100% | name | 100 |  |  | N[6] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Electron microscopy |
| 5957 | ttpaasto |  |  | 104 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5958 | u-amyl | u/l | u/l | 2813 | 2261 | 94% | name+unit+values | 0.04 | [40, 61, 85, 111, 143, 184, 245, 330, 543] | AF[17,580] AM[17,580] | N[121];A[105];L[40];H[128];HH[34] |  | U -Amylaasi |  | Urine |  | Amylase [Enzymatic activity/volume] in Urine |
| 5959 | u-amyl |  |  | 195 | 182 | 6% | name+values | 50.26 | [46, 104, 137, 162, 206, 272, 358, 598, 1056] | AF[17,580] AM[17,580] | N[11];A[20];H[9] |  | U -Amylaasi |  | Urine |  | Amylase [Enzymatic activity/volume] in Urine |
| 5960 | ua-be |  | mmol/l | 329 | 319 | 73% | name+unit+values | 2.74 | [-8.1, -6.7, -5.7, -4.6, -3.7, -2.8, -2.2, -1.6, -0.9] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Umbilical artery blood |  | Base excess [Moles/volume] in Umbilical artery blood |
| 5961 | ua-be | mmol/l | mmol/l | 120 | 119 | 27% | name+unit+values | 0 | [-8.5, -5.7, -4.3, -3, -1.6, -0.5, 0.2, 0.5, 1.5] |  | N[62] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Umbilical artery blood |  | Base excess [Moles/volume] in Umbilical artery blood |
| 5962 | uv-be |  |  | 125 | 118 | 76% | name+values | 4 | [-7.8, -6.4, -4.8, -3.9, -3.4, -3, -2.3, -1.5, -1] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Umbilical venous blood |  | Base excess [Moles/volume] in Umbilical vein blood |

