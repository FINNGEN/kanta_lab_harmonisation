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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 188.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 252,300 |
| 3002020 | Barbiturates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,373,540 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 14,571,980 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 1.000 | 817,190 |
| 3036265 | Hemosiderin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,390 |
| 3041184 | Isoniazid [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 6,580,830 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 1.000 | 8,603,460 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3013184 | Phencyclidine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 3,066,730 |
| 3009956 | Propoxyphene [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 1,136,600 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3048069 | C3 nephritic factor [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.969 | 1,940 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.966 | 157,010 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.963 | 9,018,420 |
| 3036541 | Propoxyphene + Norpropoxyphene [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.962 | 4,390 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.958 | 7,670 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.957 | 12,060 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 3004282 | Tumor necrosis factor.alpha [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.952 | 10,430 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 3016281 | Phencyclidine [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.943 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 1175961 | Phencyclidine [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.942 | 0 |
| 3024966 | Hemoglobin.gastrointestinal [Mass/mass] in Stool | LOINC | TRUE | /10*9 | 0.939 | 192,270 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.938 | 0 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.937 | 35,110 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.935 | 0 |
| 3014929 | Phencyclidine [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.935 | 38,830 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.934 | 1,614,860 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 253,490 |
| 3041837 | Phencyclidine [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.930 | 37,550 |
| 3008236 | Barbiturates [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 29,850 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 59,780 |
| 43055032 | Propoxyphene [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.928 | 30,100 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.928 | 51,190 |
| 3012341 | Norpropoxyphene [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.926 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.925 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 26,740 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 43055031 | Methadone [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.920 | 31,380 |
| 40762795 | Propoxyphene [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.919 | 16,710 |
| 3012592 | Phencyclidine [Presence] in Urine by Screen method >25 ng/mL | LOINC | TRUE |  | 0.918 | 989,990 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.918 | 0 |
| 3011802 | Propoxyphene [Presence] in Urine | LOINC | TRUE |  | 0.917 | 919,620 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.917 | 634,720 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.915 | 0 |
| 43533390 | Methadone [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.913 | 45,780 |
| 3015819 | Phencyclidine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.911 | 0 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.911 | 102,610 |
| 1176213 | Phencyclidine [Presence] in Tissue by Screen method | LOINC | TRUE |  | 0.910 | 0 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 124,044,480 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 0.909 | 197,340 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.909 | 0 |
| 43055685 | Phencyclidine [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.907 | 91,740 |
| 3018748 | Phencyclidine [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.906 | 3,690 |
| 3019377 | Propoxyphene [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.906 | 340,750 |
| 1469857 | Drugs identified in Urine by Screen method Narrative | LOINC | TRUE |  | 0.905 | 0 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.905 | 0 |
| 3007260 | Hemosiderin [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.904 | 3,970 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 3,980,010 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 246,110 |
| 40762766 | Methadone [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.903 | 19,450 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 155,360 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.903 | 772,800 |
| 3005058 | Barbiturates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.903 | 17,278,110 |
| 43533590 | Propoxyphene [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.902 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.901 | 85,900 |
| 1001493 | C4 nephritic factor [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.900 | 0 |
| 43055451 | Propoxyphene [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.898 | 18,910 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 159,220 |
| 3016856 | Barbiturates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 565,450 |
| 3003132 | Barbiturates [Presence] in Serum, Plasma or Blood | LOINC | TRUE |  | 0.895 | 67,080 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3041440 | Amphetamine+Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 13,700 |
| 3002388 | Ova and parasites identified in Stool by Parasite sedimentation | LOINC | TRUE |  | 0.894 | 1,320 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.894 | 25,560 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.894 | 338,020 |
| 3012534 | Drugs identified in Specimen by Screen method | LOINC | TRUE |  | 0.894 | 80,280 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 42868627 | Methadone [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.892 | 214,870 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.889 | 5,203,540 |
| 43533391 | Methadone [Presence] in Urine by Screen method >150 ng/mL | LOINC | TRUE |  | 0.888 | 0 |
| 648306 | Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3040711 | Drugs identified in Urine | LOINC | TRUE |  | 0.888 | 700,180 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.886 | 49,500 |
| 3011341 | Barbiturates [Presence] in Stool | LOINC | TRUE |  | 0.886 | 0 |
| 3010385 | Legionella sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.885 | 6,800 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 113,380 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 617,240 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.884 | 3,676,940 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 5,360 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 3025767 | Methamphetamine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.882 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 3046787 | Ova and parasites identified in Stool by Trichrome stain | LOINC | TRUE |  | 0.881 | 197,440 |
| 3034157 | Drugs identified in Blood by Screen method Nominal | LOINC | TRUE |  | 0.881 | 306,530 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.880 | 0 |
| 3037377 | Propoxyphene + Norpropoxyphene [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.880 | 0 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.879 | 113,560 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 3005448 | Ova and parasites identified in Stool by Iron hematoxylin stain | LOINC | TRUE |  | 0.879 | 0 |
| 3005518 | Ova and parasites identified in Stool by Immune stain | LOINC | TRUE |  | 0.877 | 0 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 7,380 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 114,070 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.874 | 0 |
| 3030860 | Tumor necrosis factor.alpha [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.873 | 0 |
| 647778 | C3 nephritic factor [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3001298 | Ova and parasites identified in Stool by McMaster concentration | LOINC | TRUE |  | 0.871 | 0 |
| 3020389 | Ova and parasites identified in Stool by Concentration | LOINC | TRUE |  | 0.871 | 1,962,380 |
| 1988875 | Tumor necrosis factor.alpha [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 3029752 | Hemosiderin [Presence] in Specimen | LOINC | TRUE |  | 0.868 | 26,560 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.867 | 0 |
| 647898 | Barbiturates [Measurement] in Urine | LOINC | FALSE |  | 0.866 | 0 |
| 46235360 | Tumor necrosis factor receptor superfamily member 1A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.865 | 17,690 |
| 3019917 | Drugs identified in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.865 | 27,290 |
| 3044250 | Barbiturates [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 1,970 |
| 648307 | Cocaine [Measurement] in Urine | LOINC | FALSE |  | 0.865 | 0 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 3035336 | Opiates [Presence] in Unknown substance | LOINC | TRUE |  | 0.864 | 0 |
| 3026879 | Butabarbital [Presence] in Urine | LOINC | TRUE |  | 0.864 | 5,140 |
| 3041499 | Barbiturates [Presence] in Hair | LOINC | TRUE |  | 0.864 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.863 | 0 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.863 | 2,313,390 |
| 3019383 | Ova and parasites identified in Stool by Baermann concentration | LOINC | TRUE |  | 0.859 | 0 |
| 1469947 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --1st specimen | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 1091210 | Legionella pneumophila 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.856 | 0 |
| 3965684 | Tumor necrosis factor ligand superfamily member 10 [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ng/L | 0.856 | 0 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 0.856 | 125,130 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.855 | 340,180 |
| 3036778 | Hemosiderin [Mass/volume] in Urine | LOINC | TRUE |  | 0.854 | 0 |
| 3010687 | Cocaine [Presence] in Unknown substance | LOINC | TRUE |  | 0.854 | 0 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 25,400 |
| 3013990 | Amphetamines [Presence] in Unknown substance | LOINC | TRUE |  | 0.853 | 0 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.852 | 21,010 |
| 3050794 | Legionella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 1,220 |
| 646927 | Hemoglobin [Measurement] in Stool from gastrointestinal | LOINC | FALSE |  | 0.850 | 0 |
| 3039364 | Plasmodium sp lactate dehydrogenase [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3035709 | Drugs identified in Stool by Screen method | LOINC | TRUE |  | 0.848 | 0 |
| 3052979 | Cocaine [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.848 | 0 |
| 3009813 | C3 nephritic factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.845 | 1,020 |
| 3047319 | Plasmodium sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 4197608 | Measurement of 3,4-methylenedioxymethamphetamine in urine | SNOMED | TRUE |  | 0.840 | 0 |
| 3036165 | Opiates [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.840 | 0 |
| 647897 | Tumor necrosis factor.alpha [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.840 | 0 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.839 | 44,050 |
| 3009377 | Opiates [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.839 | 0 |
| 1470053 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --2nd specimen | LOINC | TRUE | ug/L | 0.839 | 0 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.838 | 5,550 |
| 3014076 | Cocaine [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.838 | 0 |
| 3012579 | Amphetamines [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.837 | 0 |
| 3021993 | C3 nephritic factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.837 | 0 |
| 3040568 | Hemosiderin [Presence] in Sputum | LOINC | TRUE |  | 0.837 | 0 |
| 1469504 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --3rd specimen | LOINC | TRUE | ug/L | 0.836 | 0 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.834 | 0 |
| 3011286 | Legionella sp Ab [Presence] in Serum --1st specimen | LOINC | TRUE |  | 0.833 | 0 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 0.833 | 44,050 |
| 40757296 | Tumor necrosis factor binding protein [Units/volume] in Serum | LOINC | TRUE |  | 0.833 | 0 |
| 3039153 | Plasmodium sp Ag [Identifier] in Blood | LOINC | TRUE |  | 0.833 | 1,200 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 40761554 | Hemoglobin.gastrointestinal.lower [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.830 | 389,550 |
| 3018019 | Cocaine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.830 | 798,810 |
| 3019614 | Amyloid.prealbumin Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.830 | 0 |
| 3036072 | Legionella pneumophila 1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.828 | 22,580 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.827 | 7,480 |
| 43533856 | Legionella sp Ab [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.825 | 0 |
| 3038992 | Legionella sp Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.824 | 0 |
| 3053018 | Methadone [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.824 | 10,190 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.820 | 0 |
| 3020512 | Cocaine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.818 | 0 |
| 1469614 | Amyloid Beta Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.814 | 0 |
| 3007534 | oxyCODONE [Presence] in Specimen | LOINC | TRUE |  | 0.813 | 34,800 |
| 3965650 | Amyloid protein in Tissue Document | LOINC | TRUE |  | 0.812 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.811 | 10,082,680 |
| 37168987 | Isoniazid mass concentration in urine | SNOMED | TRUE |  | 0.810 | 0 |
| 3019631 | Plasmodium sp identified in Blood by Thick film | LOINC | TRUE |  | 0.806 | 3,400 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.804 | 15,320 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.804 | 11,360,700 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.803 | 6,760,160 |
| 4097903 | Urinary hemosiderin detection | SNOMED | TRUE |  | 0.803 | 0 |
| 3050655 | Plasmodium sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.803 | 0 |
| 1469805 | Hemoglobin-haptoglobin complex [Mass/volume] in Stool | LOINC | TRUE | ug/L | 0.802 | 0 |
| 46236038 | Methadone [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.799 | 0 |
| 3027166 | Cocaine [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.798 | 63,880 |
| 3004446 | Plasmodium sp identified in Blood by Light microscopy | LOINC | TRUE |  | 0.798 | 6,780 |
| 4133764 | Urine isoniazid measurement | SNOMED | TRUE |  | 0.798 | 0 |
| 3005280 | Beta-2-Microglobulin amyloid Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.797 | 0 |
| 1988486 | Tumor necrosis factor.alpha [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.796 | 0 |
| 4198267 | Nitrite not detected in urine | SNOMED | TRUE |  | 0.796 | 0 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.795 | 11,072,790 |
| 3966798 | Plasmodium sp DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 3002978 | Plasmodium sp identified in Blood by Thin film | LOINC | TRUE |  | 0.790 | 0 |
| 4277286 | Hemosiderin measurement, urine | SNOMED | TRUE |  | 0.788 | 0 |
| 37208623 | Complement C3 nephritic factor mass concentration in serum | SNOMED | TRUE |  | 0.785 | 0 |
| 3011035 | Amyloid A component Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.784 | 0 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 648207 | Isoniazid [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.779 | 0 |
| 40760087 | Plasmodium sp Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.778 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.774 | 45,060 |
| 3001804 | Interleukin 1 beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.774 | 11,060 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.773 | 0 |
| 3014667 | Amyloid P component Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.771 | 0 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.771 | 0 |
| 44789180 | Isoniazid measurement | SNOMED | TRUE |  | 0.770 | 0 |
| 42869039 | Plasmodium sp Ag [Identifier] in Blood by Rapid immunoassay | LOINC | TRUE |  | 0.768 | 2,270 |
| 3009576 | C4 nephritic factor [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.762 | 0 |
| 3043144 | Interleukin 18 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.761 | 0 |
| 37393925 | Urine haemosiderin level | SNOMED | TRUE |  | 0.761 | 0 |
| 3964997 | Hemosiderin [Presence] in Blood or Marrow by Prussian blue stain | LOINC | TRUE |  | 0.760 | 0 |
| 37208622 | Complement C3 nephritic factor mass concentration in plasma | SNOMED | TRUE |  | 0.760 | 0 |
| 21492877 | Cryoglobulin.complement C3 [Presence] in Serum | LOINC | TRUE |  | 0.753 | 0 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.753 | 8,500,280 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 21494148 | Amyloid A [Mass/mass] in Tissue | LOINC | TRUE | /10*6 | 0.744 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.742 | 3,590 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.741 | 1,355,120 |
| 3049668 | Complement C3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.741 | 10,100 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.740 | 38,093,470 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.734 | 0 |
| 3011941 | Isoniazid [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.731 | 0 |
| 3030411 | Alzheimer precursor protein Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.728 | 0 |
| 3035662 | Isoniazid [Susceptibility] | LOINC | TRUE |  | 0.727 | 0 |
| 3020283 | Immunoglobulin light chains.lambda amyloid Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.727 | 0 |
| 3007354 | Amyloid.microscopic observation [Identifier] in Tissue by Highman stain | LOINC | TRUE |  | 0.725 | 0 |
| 3020406 | Isoniazid [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.725 | 0 |
| 3023738 | Nicotinamide [Presence] in Urine | LOINC | TRUE |  | 0.709 | 0 |
| 3004530 | Isocitrate [Presence] in Urine | LOINC | TRUE |  | 0.699 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 15,520 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 14,770 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8193 | -legi-o |  |  | 363 | 335 | 100% | name | 100 |  |  |  | NEG 66% | -Legionella (kval) |  |  | Qualitative test (also semi-quantitative) | Legionella sp [Presence] in Unspecified specimen |
| 8194 | amfetamiini(kval) |  |  | 965 | 442 | 100% | name | 100 |  |  |  | POS 7%, NEG 87% |  |  |  |  | Amphetamine [Presence] in Unspecified specimen |
| 8195 | amfetamiini,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 7%, NEG 90% |  |  |  |  | Amphetamine [Presence] in Unspecified specimen |
| 8196 | b-plas-o |  |  | 1417 | 588 | 95% | name | 100 |  |  | N[132] | NEG 6% | B -Plasmodium (kval) |  | Blood | Qualitative test (also semi-quantitative) | Plasmodium sp [Presence] in Blood |
| 8197 | b-troponiinit(kval) |  |  | 130 | 115 | 91% | name | 85.38 |  |  | N[102];A[9] | BELOW 82% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 8198 | e-plas-o |  |  | 815 | 413 | 100% | name | 100 |  |  | N[37] | NEG 78% | E -Plasmodium (kval) |  | Erythrocyte | Qualitative test (also semi-quantitative) | Plasmodium sp [Presence] in Red Blood Cells |
| 8199 | f-para-o |  |  | 17041 | 9382 | 100% | name | 100 |  |  | N[2300];A[415] | POS <1%, NEG 5% | F -Parasiitit (kval) |  | Feces | Qualitative test (also semi-quantitative) | Ova and parasites identified in Stool |
| 8200 | f-parasiitit(kval) |  |  | 216 | 162 | 100% | name | 100 |  |  | N[19];A[12] | NEG 6% |  |  | Feces |  | Ova and parasites identified in Stool |
| 8201 | fl-clue-o |  |  | 816 | 640 | 100% | name | 100 |  |  | N[202];A[114] | POS 22%, NEG 74% | Fl-Clue-solut (kval) |  | Vaginal discharge | Qualitative test (also semi-quantitative) | Clue cells [Presence] in Vaginal fluid |
| 8202 | kokaiini(kval) |  |  | 993 | 478 | 100% | name | 100 |  |  | N[45] | POS <1%, NEG 94% |  |  |  |  | Cocaine [Presence] in Unspecified specimen |
| 8203 | kokaiini,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Cocaine [Presence] in Unspecified specimen |
| 8204 | metadoni(kval) |  |  | 998 | 480 | 100% | name | 100 |  |  | N[47] | POS 4%, NEG 91% |  |  |  |  | Methadone [Presence] in Unspecified specimen |
| 8205 | metadoni,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 10%, NEG 86% |  |  |  |  | Methadone [Presence] in Unspecified specimen |
| 8206 | nitriitti(kval) | estimate | estimate | 2489 | 1697 | 78% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1325] |  |  |  |  |  | Nitrite [Presence] in Urine |
| 8207 | nitriitti(kval) |  |  | 692 | 444 | 22% | name | 96.1 |  |  | N[262] | POS 58%, NEG 27% |  |  |  |  | Nitrite [Presence] in Urine |
| 8208 | opiaatit |  |  | 135 | 73 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  |  |  | Opiates [Presence] in Unspecified specimen |
| 8209 | opiaatit(kval) |  |  | 1373 | 544 | 100% | name | 100 |  |  | N[35] | POS 3%, NEG 92% |  |  |  |  | Opiates [Presence] in Unspecified specimen |
| 8210 | p-tni-o |  |  | 266 | 235 | 89% | name | 100 |  |  | N[173] | NEG 25%, BELOW 71% | P -Troponiini I (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 8211 | p-tnt-o | ng/l | ng/l | 1418 | 862 | 7% | name+unit+values | 0 | [42, 45, 48, 52, 57, 65, 76, 106, 198] | AF[0,40] AM[0,40] | N[62];A[271];H[1017] |  | P -Troponiini T (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 8212 | p-tnt-o |  |  | 18148 | 10892 | 93% | name+values | 98.68 | [43, 47, 52, 61, 70, 70, 83, 132, 221] | AF[0,40] AM[0,40] | N[2453];A[11];H[206] | NEG 2%, ABOVE <1%, BELOW 92% | P -Troponiini T (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 8213 | s-c3nef |  |  | 172 | 113 | 100% | name | 100 |  |  | N[61] | POS 6%, NEG 63% | S -C3-Nefriittitekijä |  | Serum |  | C3 nephritic factor [Presence] in Serum |
| 8214 | s-tnf | ng/l | ng/l | 105 | 74 | 67% | name+unit+values | 0 | [4.7, 5.4, 6.4, 7, 7.7, 8.7, 11, 13, 24] |  | N[21];A[21];H[27] |  | S -Tuumorinekroositekijä, alfa |  | Serum |  | Tumor necrosis factor [Mass/volume] in Serum or Plasma |
| 8215 | ts-aa-o |  |  | 245 | 217 | 100% | name | 100 |  |  | N[35] |  | Ts-Amyloidi (kval) |  | Tissue | Qualitative test (also semi-quantitative) | Amyloid [Presence] in Tissue |
| 8216 | u-amfet-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Amfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Amphetamine [Presence] in Urine |
| 8217 | u-amfet-o |  |  | 52734 | 25828 | 100% | name | 100 |  |  | N[7901];A[616] | POS 4%, NEG 93% | U -Amfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Amphetamine [Presence] in Urine |
| 8218 | u-amfetamiini(kval) |  |  | 2193 | 1730 | 100% | name | 100 |  |  | N[1359];A[11] | POS 2%, NEG 92% |  |  | Urine |  | Amphetamine [Presence] in Urine |
| 8219 | u-barb-o |  |  | 1817 | 1012 | 100% | name | 100 |  |  | N[78] | NEG 91% | U -Barbituraatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Barbiturates [Presence] in Urine |
| 8220 | u-barbituraatit(kval) |  |  | 276 | 156 | 100% | name | 100 |  |  |  | NEG 92% |  |  | Urine |  | Barbiturates [Presence] in Urine |
| 8221 | u-dxpro-o |  |  | 128 | 107 | 100% | name | 100 |  |  |  |  | U -Dekstropropoksifeeni, seulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Propoxyphene [Presence] in Urine by Screen method |
| 8222 | u-fensy-o |  |  | 1152 | 638 | 100% | name | 100 |  |  | N[26] | NEG 89% | U -Fensyklidiini, seulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Phencyclidine [Presence] in Urine by Screen method |
| 8223 | u-hemsi-o |  |  | 244 | 230 | 97% | name | 100 |  |  | N[30];A[8] | POS 5%, NEG 59% | U -Hemosideriini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Hemosiderin [Presence] in Urine |
| 8224 | u-huuml-o |  |  | 1814 | 614 | 100% | name | 100 |  |  | N[270] | POS <1%, NEG 15% | U -Huume- ja lääkeaineseulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Drugs identified in Urine by Screen method |
| 8225 | u-inh-o |  |  | 124 | 49 | 100% | name | 100 |  |  | A[33] | POS 79% | U -Isoniatsidi (kval) |  | Urine | Qualitative test (also semi-quantitative) | Isoniazid [Presence] in Urine |
| 8226 | u-koka-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Kokaiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cocaine [Presence] in Urine |
| 8227 | u-koka-o |  |  | 52986 | 24404 | 100% | name | 100 |  |  | N[7867];A[21] | POS <1%, NEG 97% | U -Kokaiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cocaine [Presence] in Urine |
| 8228 | u-kokaiini(kval) |  |  | 2232 | 1771 | 100% | name | 100 |  |  | N[1360] | NEG 94% |  |  | Urine |  | Cocaine [Presence] in Urine |
| 8229 | u-mdma-o |  |  | 8103 | 3696 | 100% | name | 100 |  |  | N[4347];A[44] | POS 3%, NEG 94% | U -Metyleenidioksimetamfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | 3,4-Methylenedioxymethamphetamine [Presence] in Urine |
| 8230 | u-metad-o | estimate | estimate | 156 | 104 | 0% | name+unit | 100 |  |  |  |  | U -Metadoni, seulonta (kval); U -Metadoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methadone [Presence] in Urine |
| 8231 | u-metad-o |  |  | 32513 | 10853 | 100% | name | 100 |  |  | N[5386];A[532] | POS 6%, NEG 91% | U -Metadoni, seulonta (kval); U -Metadoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methadone [Presence] in Urine |
| 8232 | u-metadoni(kval) |  |  | 746 | 560 | 100% | name | 100 |  |  | N[45] | POS 1%, NEG 94% |  |  | Urine |  | Methadone [Presence] in Urine |
| 8233 | u-metadoni,seulonta |  |  | 148 | 79 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Urine |  | Methadone [Presence] in Urine by Screen method |
| 8234 | u-metam-o |  |  | 6558 | 2640 | 100% | name | 100 |  |  | N[1682];A[46] | POS 2%, NEG 94% | U -Metamfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methamphetamine [Presence] in Urine |
| 8235 | u-metamfetamiini(kval) |  |  | 123 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Methamphetamine [Presence] in Urine |
| 8236 | u-metyleenidioksimetamfetamiini(kval) |  |  | 319 | 251 | 100% | name | 100 |  |  |  | POS 3%, NEG 92% |  |  | Urine |  | 3,4-Methylenedioxymethamphetamine [Presence] in Urine |
| 8237 | u-nitr-o | estimate | estimate | 187610 | 53396 | 21% | name+unit+values | 0.99 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[14855];A[588] | POS 3% | U -Nitriitti (kval) |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine |
| 8238 | u-nitr-o | form | form | 835 | 576 | 0% | name+unit+values | 0.12 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AM[0,0] | N[790] |  | U -Nitriitti (kval) |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine |
| 8239 | u-nitr-o |  |  | 711532 | 200465 | 79% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[162606];A[40642] | POS 12%, NEG 86% | U -Nitriitti (kval) |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine |
| 8240 | u-nitriitti(kval) | estimate | estimate | 24624 | 12556 | 27% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[229] |  |  |  | Urine |  | Nitrite [Presence] in Urine |
| 8241 | u-nitriitti(kval) |  |  | 66827 | 28646 | 73% | name+values | 99.72 | [0, 0, 1, 1, 1, 1, 1, 1, 1] |  | N[11305];A[2783] | POS 16%, NEG 83% |  |  | Urine |  | Nitrite [Presence] in Urine |
| 8242 | u-nitriitti,kval |  |  | 1478 | 771 | 100% | name | 100 |  |  | A[208] | POS 14%, NEG 85% |  |  | Urine |  | Nitrite [Presence] in Urine |
| 8243 | u-opiaa-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Opiaatit, seulonta (kval); U -Opiaatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Opiates [Presence] in Urine |
| 8244 | u-opiaa-o |  |  | 55113 | 26154 | 100% | name | 100 |  |  | N[7550];A[319] | POS 2%, NEG 95% | U -Opiaatit, seulonta (kval); U -Opiaatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Opiates [Presence] in Urine |
| 8245 | u-opiaatit(kval) |  |  | 2225 | 1756 | 100% | name | 100 |  |  | N[1354];A[13] | POS <1%, NEG 93% |  |  | Urine |  | Opiates [Presence] in Urine |
| 8246 | u-veri(kval) | estimate | estimate | 6926 | 3741 | 63% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Blood [Presence] in Urine |
| 8247 | u-veri(kval) |  |  | 4051 | 2153 | 37% | name+values | 7.28 | [1, 1, 1, 1, 2, 2, 3, 3, 3] |  | N[119];A[58] | POS 94%, NEG 3% |  |  | Urine |  | Blood [Presence] in Urine |
| 8248 | u-veri-o | form | estimate | 4609 | 1397 | 11% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] |  | N[3856];A[495] | POS 45% | U -Veri (kval) |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine |
| 8249 | u-veri-o |  |  | 36612 | 10993 | 89% | name | 100 |  |  | N[8429];A[7586] | POS 23%, NEG 67% | U -Veri (kval) |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine |
| 8250 | ulosteenveri(kvant) |  |  | 198 | 93 | 87% | name | 100 |  |  | A[8] | ABOVE 4%, BELOW 59% |  |  |  |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool |

