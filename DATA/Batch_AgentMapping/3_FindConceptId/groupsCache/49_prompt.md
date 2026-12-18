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
Here is group 49.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 3,980,010 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 246,110 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 22,087,550 |
| 3003785 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,311,620 |
| 3016481 | Chlamydia sp Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 5,203,540 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 293,940 |
| 40762735 | fentaNYL [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 405,930 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 5,701,050 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 50,660 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 6,580,830 |
| 3028432 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,860 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 1,870,090 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 3,753,820 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 223,770 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.972 | 8,191,070 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 6,540 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.958 | 7,670 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.957 | 12,060 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.955 | 235,110 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.954 | 31,440 |
| 40761480 | fentaNYL+Norfentanyl [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.953 | 82,920 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 102,470 |
| 46234777 | Amphetamine+Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.950 | 0 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 5,340 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 40761531 | oxyCODONE+oxyMORphone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.948 | 354,240 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.946 | 157,500 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 42529202 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.945 | 516,400 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.945 | 12,600 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.944 | 7,920 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.942 | 8,390 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3039869 | Mycoplasma pneumoniae Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 0 |
| 3007786 | Chlamydia trachomatis Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.939 | 0 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 88,370 |
| 21491449 | Amphetamine [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.938 | 0 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.938 | 21,860 |
| 43533958 | fentaNYL [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.937 | 22,720 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3028841 | Benzodiazepine metabolites [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.933 | 317,090 |
| 3040003 | cycloSPORINE [Mass/volume] in Blood --post dose | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3019462 | cycloSPORINE [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.931 | 113,720 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.930 | 728,920 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 0.930 | 23,580 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.928 | 0 |
| 21492418 | Benzodiazepines [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.928 | 0 |
| 46235544 | Chlamydia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.928 | 0 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 43055033 | oxyCODONE [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.924 | 1,710 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.924 | 11,050 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 57,870 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.923 | 18,700 |
| 3042448 | fentaNYL [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.923 | 716,980 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 4,630 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 1175868 | Methamphetamine+Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.922 | 0 |
| 3004176 | fentaNYL [Presence] in Urine | LOINC | TRUE |  | 0.922 | 357,830 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 43055031 | Methadone [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.920 | 31,380 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3013735 | Carcinoembryonic Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.918 | 88,120 |
| 3000068 | oxyCODONE [Presence] in Urine | LOINC | TRUE |  | 0.918 | 4,962,540 |
| 40758279 | BCR-ABL1 e1a2 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.917 | 1,210 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.917 | 0 |
| 46237011 | cycloSPORINE [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3013319 | Chlamydia sp Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 0 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.915 | 0 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.915 | 2,330 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.915 | 44,600 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 1,100 |
| 43533390 | Methadone [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.913 | 45,780 |
| 3031317 | BCR-ABL1 b2a2 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.913 | 0 |
| 3051596 | Benzodiazepines [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.912 | 80,740 |
| 3035048 | Amphetamines [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.911 | 0 |
| 3013437 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3032498 | BCR-ABL1 b3a2 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.910 | 1,760 |
| 3039691 | Amphetamines [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.910 | 24,500 |
| 44787068 | Myelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.910 | 0 |
| 3033006 | BCR-ABL1 e1a1 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.909 | 0 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.909 | 159,220 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.909 | 2,192,280 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 888,630 |
| 3013444 | Carcinoembryonic Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 37,600 |
| 3032259 | Cocaine+Benzoylecgonine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.906 | 317,120 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 18,210 |
| 3046317 | Variant lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.905 | 3,660 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.905 | 0 |
| 36304487 | fentaNYL [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.905 | 48,770 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.905 | 813,770 |
| 3028956 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.904 | 74,400 |
| 3016304 | Abnormal lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.904 | 0 |
| 3009486 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.904 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.904 | 0 |
| 42868622 | Benzodiazepines [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.904 | 53,360 |
| 3005011 | Chlamydia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.904 | 252,300 |
| 40762766 | Methadone [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.903 | 19,450 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 817,620 |
| 3020175 | Myelocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.903 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 36306016 | Hyaline casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.903 | 78,630 |
| 3036480 | Mycoplasma pneumoniae Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.902 | 0 |
| 21492212 | Methcathinone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.902 | 2,060 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.901 | 85,900 |
| 3017310 | Chlamydia sp Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.901 | 0 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.901 | 645,360 |
| 3004603 | Methylenedioxyamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.900 | 13,250 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 42868623 | Benzodiazepines [Presence] in Urine by Screen method >200 ng/mL | LOINC | TRUE |  | 0.899 | 170,000 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.898 | 155,360 |
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 0.898 | 3,467,410 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 647668 | Carcinoembryonic Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3005730 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.897 | 0 |
| 3026225 | Cocaine [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.896 | 21,210 |
| 3002824 | MethylePHEDrine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.895 | 0 |
| 42868624 | Benzodiazepines [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.895 | 223,320 |
| 3033644 | Dextroamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.895 | 0 |
| 3027019 | Chlamydia sp Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.893 | 0 |
| 3021753 | Lymphocytes clefted/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.893 | 0 |
| 3009804 | Carcinoembryonic Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.893 | 33,930 |
| 3013321 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.892 | 59,550 |
| 42868627 | Methadone [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.892 | 214,870 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.892 | 8,706,620 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 1175705 | oxyCODONE+oxyMORphone [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.891 | 0 |
| 3011095 | HYDROcodone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.891 | 24,260 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.891 | 770,660 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.889 | 14,571,980 |
| 3000518 | Abnormal lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.888 | 49,270 |
| 43533391 | Methadone [Presence] in Urine by Screen method >150 ng/mL | LOINC | TRUE |  | 0.888 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.887 | 9,729,720 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.887 | 2,480 |
| 3021876 | Lymphocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 45,070 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.886 | 1,750 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.886 | 25,430,930 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.885 | 617,240 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 40763806 | fentaNYL [Presence] in Specimen | LOINC | TRUE |  | 0.884 | 27,440 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3027379 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.882 | 0 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.882 | 7,261,480 |
| 648227 | cycloSPORINE [Moles/volume] in Blood by LC/MS/MS | LOINC | FALSE |  | 0.882 | 0 |
| 3010648 | Cocaethylene [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.882 | 0 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.882 | 1,178,870 |
| 1616377 | Carcinoembryonic Ag [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.881 | 0 |
| 3053152 | oxyCODONE Free [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.881 | 0 |
| 46236474 | oxyCODONE+oxyMORphone [Presence] in Serum, Plasma or Blood by Screen method | LOINC | TRUE |  | 0.881 | 50,420 |
| 44816909 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.881 | 1,170 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3003129 | Base excess in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.880 | 420,320 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3042676 | Chlamydia trachomatis Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.879 | 0 |
| 40763587 | Mycoplasma pneumoniae Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.878 | 0 |
| 3042038 | Carcinoembryonic Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.878 | 6,280 |
| 44816906 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.877 | 0 |
| 44816740 | Lymphocytes/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.877 | 0 |
| 3021778 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.876 | 1,950 |
| 3033239 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.876 | 19,440 |
| 3016640 | Chlamydophila psittaci Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.876 | 0 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.875 | 80,160 |
| 40768812 | fentaNYL+Norfentanyl [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.875 | 44,810 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 0 |
| 3034974 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.874 | 44,060 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3016751 | Abnormal lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.871 | 0 |
| 3000531 | Carcinoembryonic Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.871 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3020512 | Cocaine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.869 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.869 | 24,690 |
| 3008477 | fentaNYL [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.868 | 11,300 |
| 1616432 | traMADol [Presence] in Cord tissue by Screen method | LOINC | TRUE |  | 0.867 | 2,130 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.866 | 25,185,360 |
| 43055554 | Base excess.100% oxygenated [Moles/volume] standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,660 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 2,040 |
| 3014798 | Benzoylecgonine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.865 | 5,713,170 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 3042303 | Cocaine [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.864 | 62,700 |
| 3003606 | Chlamydia sp IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.862 | 0 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 1761806 | Plasma cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.861 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.860 | 0 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.860 | 1,470 |
| 3026613 | Base excess standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.859 | 34,070 |
| 1989047 | Myeloproliferative neoplasm multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 0 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.855 | 5,924,150 |
| 1988296 | Hyaline-granular casts [#/volume] in Urine sediment by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 0 |
| 3032091 | Cocaine [Presence] in Hair by Screen method | LOINC | TRUE |  | 0.854 | 0 |
| 645697 | fentaNYL [Measurement] in Urine | LOINC | FALSE |  | 0.853 | 0 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.853 | 232,970 |
| 3007357 | Lymphoma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.851 | 142,410 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3043722 | Hyaline casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.845 | 6,848,910 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 37208598 | Cyclosporin mass concentration in whole blood | SNOMED | TRUE |  | 0.843 | 0 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 3,530 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 2,360 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.835 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 0 |
| 3048544 | cycloSPORINE [Mass/volume] in Blood by Immunoassay --trough | LOINC | TRUE | ug/L | 0.834 | 0 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 1091481 | Hyaline casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.834 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.832 | 14,130 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 3019199 | Base deficit in Capillary blood | LOINC | TRUE | mmol/L | 0.830 | 216,190 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.830 | 8,090 |
| 1091097 | Acute myeloid Leukemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 0 |
| 3046561 | Hyaline casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.825 | 1,335,990 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.825 | 0 |
| 3023548 | Base deficit in Arterial blood | LOINC | TRUE | mmol/L | 0.825 | 3,191,980 |
| 1091227 | Hyaline casts [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.823 | 0 |
| 647683 | Hyaline casts [Measurement] in Urine sediment | LOINC | FALSE |  | 0.822 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3031745 | Lymphocytes Plasmacytoid/Leukocytes in Blood | LOINC | TRUE | % | 0.820 | 20,370 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.820 | 109,190 |
| 3013498 | Variant lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.818 | 7,261,480 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.815 | 1,840 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 275,340 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.811 | 114,250 |
| 3049135 | FLT3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.809 | 1,200 |
| 3030537 | Base excess in Capillary blood from Fetus by calculation | LOINC | TRUE | mmol/L | 0.806 | 0 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.806 | 2,510,070 |
| 1260009 | Histiocytic neoplasm multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.803 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.801 | 0 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.798 | 0 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.796 | 0 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.796 | 0 |
| 21494286 | MPI gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.796 | 0 |
| 3004959 | Base excess in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.794 | 378,200 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 36660194 | Myeloid neoplasm chromosome analysis in Blood or Marrow by Mate pair sequencing | LOINC | TRUE |  | 0.787 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.787 | 27,120 |
| 3044197 | NEB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.786 | 3,990 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.786 | 0 |
| 1091715 | MYH9 gene full mutation analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 3011795 | Coliform bacteria [Presence] in Water | LOINC | TRUE |  | 0.784 | 0 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 4264419 | Parity | SNOMED | TRUE |  | 0.782 | 0 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.776 | 0 |
| 3047320 | Escherichia coli O157 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.776 | 0 |
| 3038330 | Escherichia coli enteroinvasive [Presence] in Isolate | LOINC | TRUE |  | 0.774 | 6,570 |
| 3007577 | Escherichia coli [Presence] in Specimen by Culture FDA method | LOINC | TRUE |  | 0.772 | 0 |
| 44816924 | MPL gene mutations tested for in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.771 | 0 |
| 3012394 | Escherichia coli verotoxin [Presence] in Specimen | LOINC | TRUE |  | 0.770 | 0 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.768 | 0 |
| 3965476 | Ustekinumab and Ustekinumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.761 | 18,000 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.757 | 18,220 |
| 3006574 | Escherichia coli verotoxin 1 [Presence] in Stool | LOINC | TRUE |  | 0.753 | 0 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 42529409 | Escherichia coli O157 [Presence] in Stool by Culture | LOINC | TRUE |  | 0.747 | 0 |
| 3025564 | Escherichia coli verotoxin 2 [Presence] in Stool | LOINC | TRUE |  | 0.745 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.742 | 3,590 |
| 3045855 | Escherichia coli O157:H7 [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.740 | 0 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.734 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 15,520 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 14,770 |
| 1469676 | Birth plurality Pregnancy | LOINC | TRUE |  | 0.665 | 0 |
| 4078008 | Number of previous pregnancies | SNOMED | TRUE |  | 0.660 | 0 |
| 4091279 | Number of lost pregnancies | SNOMED | TRUE |  | 0.644 | 0 |
| 40760833 | Birth plurality of Pregnancy | LOINC | TRUE |  | 0.638 | 0 |
| 4077859 | Number of fetuses | SNOMED | TRUE |  | 0.601 | 0 |
| 4095945 | Number of miscarriages | SNOMED | TRUE |  | 0.592 | 0 |
| 21492335 | Maternal pregnancy information Narrative | LOINC | TRUE |  | 0.592 | 0 |
| 4086147 | Number of fetuses started with | SNOMED | TRUE |  | 0.589 | 0 |
| 36203529 | Number of children under the age of 18 living in mother's household during the pregnancy | LOINC | TRUE |  | 0.558 | 0 |
| 4090055 | Number of miscarriages or induced terminations of pregnancy | SNOMED | TRUE |  | 0.554 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2228 | -lymph | % | % | 1159 | 333 | 100% | name+unit+values | 0 | [0.167, 0.216, 0.245, 0.272, 0.298, 0.322, 0.352, 0.383, 0.424] |  | A[251] |  |  |  |  |  | Lymphocytes/Leukocytes in Blood |
| 2229 | -myhecp |  |  | 528 | 347 | 100% | name | 100 |  |  | N[100] |  |  |  |  |  |  |
| 2230 | ab-be | mmol/l | mmol/l | 412646 | 49343 | 98% | name+unit+values | 0 | [-5.1, -2.9, -1.6, -0.6, 0.4, 1.3, 2.4, 3.7, 5.8] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[135778];A[76456];L[52005];LL[8];H[78847];HH[137] |  | aBE-emäsylimäärä |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 2231 | ab-be |  |  | 6985 | 2241 | 2% | name | 100 |  | AF[-2.5,2.5] AM[-2.5,2.5] | N[49];A[3389] |  | aBE-emäsylimäärä |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 2232 | ab-emäsylimäärä | mmol/l | mmol/l | 19174 | 6270 | 100% | name+unit+values | 0 | [-5.9, -3.3, -1.9, -0.8, 0.3, 1.3, 2.4, 4, 6.6] | AF[-2.5,2.5] AM[-2.5,2.5] | N[3429];A[7360];L[1462];H[1701] |  |  |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 2233 | amp300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Amphetamine [Presence] in Urine by Screen method |
| 2234 | b-cmlpcr |  |  | 568 | 73 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | BCR-ABL1 fusion transcript in Blood by Molecular genetics method |
| 2235 | b-cya-mit | ug/l | ug/l | 765 | 163 | 99% | name+unit+values | 0 | [88, 119, 146, 170, 202, 228, 259, 291, 337] |  |  |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 2236 | b-cya-ms | ug/l | ug/l | 34823 | 1175 | 97% | name+unit+values | 0.01 | [59, 73, 84, 96, 112, 137, 170, 212, 270] |  | N[10400] |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood by Tandem mass spectrometry |
| 2237 | b-cya-ms |  |  | 992 | 545 | 3% | name | 94.66 |  |  | N[336] | BELOW 85% |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood by Tandem mass spectrometry |
| 2238 | b-lym | % | % | 2560 | 1108 | 51% | name+unit+values | 0 | [16, 20, 23, 26, 29, 32, 36, 40, 46] | AF[20,45] AM[20,45] MF[20,45] | A[807] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 2239 | b-lym | e9/l | e9/l | 2469 | 1034 | 49% | name+unit+values | 0 | [0.98, 1.21, 1.42, 1.61, 1.82, 2.05, 2.32, 2.66, 3.24] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | A[767] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 2240 | b-lymf | % | % | 4435 | 971 | 1% | name+unit+values | 0 | [15.6, 20.1, 23.6, 26.6, 29.1, 32, 35, 38.4, 43] | AF[20,45] AM[20,45] | A[596] |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood |
| 2241 | b-lymf | e9/l | e9/l | 293224 | 54598 | 98% | name+unit+values | 0.1 | [0.87, 1.14, 1.36, 1.56, 1.75, 1.95, 2.2, 2.5, 3] | AF[1.2,3.5] AM[1.2,3.5] MF[1,4.5] MM[1,4.5] | N[15363];A[56351];L[15855];H[4091] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 2242 | b-lymf |  |  | 2934 | 1772 | 1% | name | 100 |  | AF[1.2,3.5] AM[1.2,3.5] MF[1,4.5] MM[1,4.5] | N[29];A[58];L[11] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 2243 | b-lymfos | e9/l | e9/l | 25991 | 10225 | 99% | name+unit+values | 0 | [0.92, 1.15, 1.34, 1.51, 1.68, 1.87, 2.09, 2.38, 2.88] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] | A[8139] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 2244 | b-lymfosy | e9/l | e9/l | 7752 | 6035 | 100% | name+unit+values | 0 | [1.2, 1.4, 1.6, 1.77, 1.9, 2.1, 2.3, 2.5, 2.9] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | L[965];H[221] |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 2245 | b-myelmut |  |  | 510 | 424 | 100% | name | 100 |  |  | N[269] |  |  |  | Blood |  | Myeloid neoplasm mutation analysis in Blood by Molecular genetics method |
| 2246 | bm-myelmut |  |  | 603 | 517 | 100% | name | 100 |  |  | N[332] |  |  |  | Bone marrow |  | Myeloid neoplasm mutation analysis in Bone marrow by Molecular genetics method |
| 2247 | bzd300 |  |  | 506 | 22 | 100% | name | 100 |  |  |  | POS 10%, NEG 90% |  |  |  |  | Benzodiazepines [Presence] in Urine by Screen method |
| 2248 | cb-be | mmol/l | mmol/l | 101016 | 25864 | 99% | name+unit+values | 0 | [-4.8, -2.7, -1.3, -0.3, 0.6, 1.5, 2.6, 4, 6.5] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[3342];A[45865];L[1783];H[2997] |  | cBE-emäsylimäärä |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 2249 | cb-be |  |  | 1262 | 1032 | 1% | name | 100 |  | AF[-3,3] AM[-3,3] MF[-2.5,2.5] MM[-2.5,2.5] | N[12];A[74] |  | cBE-emäsylimäärä |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 2250 | cb-emäsylimäärä | mmol/l | mmol/l | 15666 | 6549 | 95% | name+unit+values | 0 | [-5, -2.4, -1, 0, 0.8, 1.6, 2.7, 4.2, 6.8] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] | N[7482];A[7760];H[152] |  |  |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 2251 | cb-emäsylimäärä |  |  | 749 | 436 | 5% | name+values | 12.82 | [-7.3, -5.4, -3.8, -3, -2.3, -1.7, -1.2, -0.7, -0.2] | AF[-2.5,2.5] AM[-2.5,2.5] | N[91];A[325] |  |  |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 2252 | coc300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cocaine [Presence] in Urine by Screen method |
| 2253 | e-coli. |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  | Erythrocyte |  | Escherichia coli [Presence] |
| 2254 | emäsylimäärä,kapillaariveri | mmol/l | mmol/l | 7701 | 2922 | 97% | name+unit+values | 0 | [-6.4, -4, -2.2, -0.9, 0.2, 1.5, 2.9, 4.8, 7.8] | AF[3,3] AM[3,3] MF[-3,3] MM[-3,3] | N[2076];A[1660];L[1106];H[1684] |  |  |  |  |  | Base excess [Moles/volume] in Capillary blood |
| 2255 | emäsylimäärä,laskimoveri | mmol/l | mmol/l | 5321 | 3216 | 63% | name+unit+values | 0 | [0.5, 1.2, 1.7, 2.3, 2.9, 3.5, 4.2, 5.3, 6.9] | AF[-3,3] AM[-3,3] MM[3,3] | N[121];A[2600];L[21];H[45] |  |  |  |  |  | Base excess [Moles/volume] in Venous blood |
| 2256 | emäsylimäärä,laskimoveri |  |  | 3118 | 1613 | 37% | name+values | 13.44 | [-8, -5.5, -4.1, -3.2, -2.5, -1.8, -1.2, -0.8, -0.4] | AF[-3,3] AM[-3,3] MF[-3,3] MM[-3,3] | A[1130] |  |  |  |  |  | Base excess [Moles/volume] in Venous blood |
| 2257 | emäsylimäärä,valtimoveri | mmol/l | mmol/l | 1740 | 766 | 74% | name+unit+values | 0 | [-1.9, 0, 0.9, 1.7, 2.4, 3.4, 4.4, 6, 8.2] | AF[3,3] AM[3,3] | N[232];A[854];L[38];H[308] |  |  |  |  |  | Base excess [Moles/volume] in Arterial blood |
| 2258 | emäsylimäärä,valtimoveri |  |  | 606 | 408 | 26% | name+values | 29.54 | [-10.5, -6.5, -4.6, -3.6, -2.8, -2.2, -1.7, -1.1, -0.6] | AF[-3,3] AM[-3,3] | A[194] |  |  |  |  |  | Base excess [Moles/volume] in Arterial blood |
| 2259 | fl-clue |  |  | 556 | 301 | 100% | name | 100 |  |  | A[26] | POS 25%, NEG 40% |  |  | Vaginal discharge |  | Clue cells [Presence] in Vaginal fluid |
| 2260 | fyl10 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fentanyl [Presence] in Urine by Screen method |
| 2261 | l-lymf | % | % | 312096 | 57895 | 99% | name+unit+values | 0.09 | [12, 18, 21, 25, 28, 31, 34, 38, 44] | AF[23,53] AM[23,53] MF[25,45] MM[25,45] | N[18595];A[83799];L[21243];H[2247] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 2262 | l-lymf | e9/l | e9/l | 2327 | 847 | 1% | name+unit+values | 0 | [1.05, 1.39, 1.62, 1.82, 2.03, 2.23, 2.46, 2.77, 3.31] | AF[1.2,3.5] AM[1.2,3.5] MF[1.2,3.5] | N[94];A[513] |  |  |  | Leukocyte |  | Lymphocytes [#/volume] in Blood |
| 2263 | l-lymf |  |  | 2024 | 1462 | 1% | name | 100 |  | AF[23,53] AM[23,53] MF[25,45] | N[72];A[57];L[6] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 2264 | l-lymf(a) | % | % | 681212 | 85653 | 99% | name+unit+values | 0 | [12, 17, 21, 24, 27, 30, 34, 38, 44] | AF[20,45] AM[20,45] MF[13,48] MM[13,48] | N[206402];A[96570];L[107655];H[31236] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 2265 | l-lymf(a) |  |  | 3488 | 1313 | 1% | name | 100 |  | AF[20,45] AM[20,45] MM[13,48] | N[1062];A[44];L[11] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 2266 | l-lymf-m | % | % | 6722 | 2040 | 90% | name+unit+values | 0 | [8, 13, 20, 27, 34, 40, 47, 56, 69] | AF[18,52] AM[18,52] | N[15];A[3337] |  |  |  | Leukocyte | Supine (lying down) | Lymphocytes/100 leukocytes in Blood by Manual count |
| 2267 | l-lymf-m |  |  | 767 | 353 | 10% | name+values | 47.98 | [12, 21, 31, 42, 51, 61.5, 70, 75, 84] | AF[18,52] AM[18,52] | N[46];A[481] |  |  |  | Leukocyte | Supine (lying down) | Lymphocytes/100 leukocytes in Blood by Manual count |
| 2268 | l-lymfos | % | % | 105186 | 22513 | 100% | name+unit+values | 0 | [13, 18, 21, 24, 27, 30, 33, 36, 42] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | A[32488] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood |
| 2269 | l-myel | % | % | 15503 | 4964 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 4] | AF[0,0] AM[0,0] MF[0,0] MM[,0] | N[288];A[6710];H[702] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 2270 | l-myel |  |  | 516 | 292 | 3% | name | 100 |  |  | N[460] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 2271 | l-myel-m | % | % | 2822 | 1038 | 80% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 2, 3, 5] | AF[,0] AM[,0] MF[,0] | N[20];A[1689] |  |  |  | Leukocyte | Supine (lying down) | Myelocytes/100 leukocytes in Blood by Manual count |
| 2272 | l-myel-m |  |  | 720 | 328 | 20% | name+values | 49.03 | [0, 0, 0, 0, 0, 0, 0, 0, 2] | AF[,0] AM[,0] MF[,0] | N[75];A[200] |  |  |  | Leukocyte | Supine (lying down) | Myelocytes/100 leukocytes in Blood by Manual count |
| 2273 | l-myelos | % | % | 23040 | 6213 | 13% | name+unit+values | 1.3 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[164];A[8829];H[1655] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 2274 | l-myelos |  |  | 149001 | 33828 | 87% | name+values | 99.64 | [0, 0, 0, 0, 0, 0, 1, 1, 2] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[2274];A[82];H[128] |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 2275 | lym | % | % | 687 | 115 | 50% | name+unit+values | 0 | [18.9, 22.4, 27.2, 29.8, 32.6, 36.2, 39.7, 43.8, 48.2] |  | A[93] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 2276 | lym | e9/l | e9/l | 690 | 113 | 50% | name+unit+values | 0 | [1.2, 1.4, 1.6, 1.8, 2, 2.4, 2.9, 3.2, 3.7] |  |  |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 2277 | lymf | % | % | 60722 | 17633 | 74% | name+unit+values | 0 | [13, 18, 22, 25, 28, 31, 34, 38, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | N[7642];A[17179];L[1907];H[642] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 2278 | lymf | e9/l | e9/l | 20585 | 8761 | 25% | name+unit+values | 0 | [0.99, 1.22, 1.42, 1.6, 1.79, 1.98, 2.21, 2.5, 3] | AF[1.3,3.6] AM[1.3,3.6] MF[1.3,3.6] MM[1.3,3.6] | N[173];A[5839];L[13] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 2279 | lymfo | % | % | 7686 | 5975 | 100% | name+unit+values | 0 | [17, 21, 25, 27, 30, 33, 35, 38, 43] | AF[20,45] AM[20,45] MF[20,45] MM[20,45] | L[1178];H[456] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 2280 | lymfos | % | % | 18429 | 13252 | 99% | name+unit+values | 0 | [21, 24.8, 27.6, 29.9, 32.1, 34.3, 36.6, 39.5, 43.6] | AF[20,45] AM[20,45] MF[20,45] | L[1475];H[1414] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 2281 | lymph | % | % | 7960 | 1526 | 64% | name+unit+values | 0 | [16.5, 21.7, 25, 28, 30.7, 33, 36, 39.5, 44.4] | AF[20,45] AM[20,45] MF[20,45] | A[2008] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 2282 | lymph | e9/l | e9/l | 4350 | 591 | 35% | name+unit+values | 0 | [1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.4, 2.7, 3.1] | AF[1.2,3.5] AM[1.2,3.5] | A[758] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 2283 | met300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methamphetamine [Presence] in Urine by Screen method |
| 2284 | mtd300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methadone [Presence] in Urine by Screen method |
| 2285 | myel | % | % | 5977 | 2105 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 3] | AF[,0] AM[,0] MF[,0] | N[39];A[2101] |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 2286 | oxy100 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Oxycodone [Presence] in Urine by Screen method |
| 2287 | p-cl: | mmol/l | mmol/l | 616 | 280 | 100% | name+unit+values | 0 | [99, 102, 104, 105, 106, 107, 108, 109, 111] |  | A[100] |  |  |  | Plasma |  | Chloride [Moles/volume] in Serum or Plasma |
| 2288 | p-nkäs10 |  |  | 804 | 490 | 100% | name | 100 |  |  | N[205] |  |  |  | Plasma |  |  |
| 2289 | raskauksienmäärä,g |  |  | 8015 | 4395 | 100% | name+values | 0.05 | [1, 1, 1, 2, 2, 2, 3, 3, 4] |  |  |  |  |  |  |  | [#] Pregnancies |
| 2290 | s-adalimu | mg/l | mg/l | 2062 | 983 | 88% | name+unit+values | 0 | [3.5, 5.36, 6.88, 8.1, 9.3, 10.64, 12.08, 14, 16.96] |  | N[474];A[316] |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 2291 | s-adalipa |  |  | 1304 | 760 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Adalimumab and Adalimumab Ab panel - Serum |
| 2292 | s-ceaver | ug/l | ug/l | 790 | 743 | 98% | name+unit+values | 0 | [1.3, 1.5, 1.8, 2.2, 2.5, 3.1, 4.1, 6.2, 17.9] | AF[,5] AM[,5] | N[21];A[182];H[8] |  |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 2293 | s-chlacf |  |  | 1093 | 943 | 98% | name | 100 |  |  | N[30] | BELOW 74% |  |  | Serum |  | Chlamydia sp Ab [Titer] in Serum by Complement fixation |
| 2294 | s-cladhee | u/ml | u/ml | 2272 | 2170 | 54% | name+unit+values | 6.03 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.03, 0.07, 0.35] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[335];A[153];H[44] |  |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 2295 | s-cladhee |  |  | 1943 | 1822 | 46% | name+values | 91.04 | [0, 0.01, 0.01, 0.01, 0.02, 0.03, 0.06, 0.14, 0.55] | AF[0,0.35] AM[0,0.35] MF[0,0.35] | N[206];A[9];H[12] | BELOW 64% |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 2296 | s-kid10 |  |  | 729 | 413 | 100% | name | 100 |  |  | N[8] |  |  |  | Serum |  |  |
| 2297 | s-liv2x10 |  |  | 1269 | 580 | 100% | name | 100 |  |  | N[20] |  |  |  | Serum |  |  |
| 2298 | s-mypabm-o |  |  | 1355 | 1272 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  | Serum | Qualitative test (also semi-quantitative) | Mycoplasma pneumoniae IgM Ab [Presence] in Serum |
| 2299 | s-myplcf |  |  | 978 | 845 | 90% | name | 100 |  |  | N[36] | BELOW 98% |  |  | Serum |  | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation |
| 2300 | s-pm100-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | NEG 97% |  |  | Serum | Qualitative test (also semi-quantitative) | PM-Scl 100kD Ab [Presence] in Serum |
| 2301 | sy-lymf | % | % | 525 | 353 | 50% | name+unit+values | 2.48 | [4, 6, 8, 10, 16, 22, 30, 53, 81] |  |  |  |  |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 2302 | sy-lymf |  |  | 521 | 439 | 50% | name+values | 77.35 | [4, 7, 10, 13, 17, 24, 34, 60, 76] |  |  |  |  |  | Synovial fluid |  | Lymphocytes/100 leukocytes in Synovial fluid |
| 2303 | synnytystenmäärä,p |  |  | 6910 | 4104 | 100% | name+values | 0.06 | [0, 0, 0, 0, 1, 1, 1, 1, 2] |  |  |  |  |  |  |  | [#] Parity |
| 2304 | tml100 |  |  | 507 | 22 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  | Tramadol [Presence] in Urine by Screen method |
| 2305 | u-hyalie | e6/l | e6/l | 15275 | 4893 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,1] AM[,1] MF[,1] | N[828];A[1403] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2306 | u-hyalier | e6/l | e6/l | 11470 | 4233 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.1, 0.3, 0.6] | AF[,1] AM[,1] | N[1124];A[1014] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2307 | u-hyalier |  |  | 816 | 595 | 7% | name+values | 30.88 | [0, 0, 0, 0, 0, 0, 0, 0, 0.3] | AF[,1] AM[,1] | N[487];A[65] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2308 | vb-be | mmol/l | mmol/l | 181353 | 41795 | 99% | name+unit+values | 0 | [-5.1, -2.9, -1.5, -0.4, 0.5, 1.4, 2.3, 3.4, 5.2] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[33676];A[48058];L[16113];LL[58];H[24022];HH[153] |  | vBE-emäsylimäärä |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 2309 | vb-be |  |  | 1969 | 1417 | 1% | name | 100 |  | AF[-3,3] AM[-3,3] MM[-3,3] | N[123];A[292] |  | vBE-emäsylimäärä |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 2310 | vb-emäsylimäärä | mmol/l | mmol/l | 23825 | 8817 | 99% | name+unit+values | 0 | [-4.8, -2.3, -0.8, 0.3, 1.2, 2.1, 3, 4.1, 6] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] MM[-2.5,2.5] | N[5911];A[8611];L[1169];H[2404] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |

