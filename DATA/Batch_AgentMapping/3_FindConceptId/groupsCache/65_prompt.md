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
Here is group 65.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 722,170 |
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 3033060 | Aspergillus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 11,700 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,360 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,530 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3050332 | BK virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 31,780 |
| 3003752 | BK virus DNA [Units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,270 |
| 648686 | Borrelia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 3002433 | Enterovirus RNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,000 |
| 3016881 | Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 28,480 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3032390 | JC virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 1.000 | 0 |
| 3037636 | JC virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,570 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 139,720 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,540 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3006695 | Toxoplasma gondii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,890 |
| 3016894 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,000 |
| 3012202 | Varicella zoster virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 16,430 |
| 36204305 | Parechovirus A RNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.993 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.984 | 59,790 |
| 3965836 | BK virus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.979 | 0 |
| 21493354 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 8,850 |
| 648284 | BK virus DNA [log units/volume] (viral load) in Urine by NAA with probe detection | LOINC | FALSE |  | 0.976 | 0 |
| 3000504 | BK virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.975 | 19,980 |
| 21493360 | Enterovirus RNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 8,850 |
| 1091162 | Fungus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 40765206 | HIV 1 RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.975 | 16,710 |
| 3033278 | JC virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.974 | 0 |
| 3009161 | Rotavirus dsRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.973 | 75,520 |
| 3028372 | Borrelia burgdorferi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 12,120 |
| 1091135 | Borreliella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 36659945 | Varicella zoster virus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.972 | 10,630 |
| 3032185 | JC virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.971 | 0 |
| 3966123 | Rotavirus B RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 1002451 | Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 3034629 | BK virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*6/L | 0.967 | 23,960 |
| 40765215 | Aspergillus fumigatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 21493359 | Parechovirus A RNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.964 | 8,850 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 59,780 |
| 3965728 | Rotavirus C RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 37019747 | Rhinovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 48,390 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 1761690 | JC virus DNA [Log #/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.961 | 0 |
| 36203958 | Adenovirus E(4) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 21493480 | Rotavirus A RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.959 | 159,770 |
| 3965572 | JC virus DNA [Units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.959 | 0 |
| 3966373 | JC virus DNA [Units/volume] (viral load) in Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.958 | 0 |
| 1091614 | Aspergillus clavatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36031829 | Adenovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37021247 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 10,430 |
| 37020003 | Rhinovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 87,490 |
| 646149 | BK virus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | FALSE |  | 0.951 | 0 |
| 36303484 | Enterovirus G RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 1091557 | Rhinovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 87,490 |
| 3965327 | JC virus DNA [log units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.950 | 0 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 1175766 | BK virus DNA [Log #/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.948 | 3,410 |
| 3032264 | BK virus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 50,300 |
| 37020093 | Adenovirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1091683 | Adenovirus DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3000384 | Varicella zoster virus DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 1,190 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 87,540 |
| 647867 | BK virus DNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.946 | 0 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 87,540 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3031287 | JC virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.944 | 0 |
| 40765591 | Rotavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 88,320 |
| 3032193 | JC virus DNA [#/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.943 | 0 |
| 1091630 | Varicella zoster virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 3010747 | HIV 1 RNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.942 | 1,103,050 |
| 3033445 | BK virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*6/L | 0.942 | 104,940 |
| 1761741 | JC virus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.941 | 0 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36032114 | Adenovirus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,270 |
| 36031318 | Borrelia sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,410 |
| 1761619 | Aspergillus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 46236735 | Rhinovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.940 | 6,100 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 69,620 |
| 40765593 | Enterovirus 71 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 40758035 | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 10,430 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 4,160 |
| 3032492 | JC virus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.939 | 2,990 |
| 1176020 | Aspergillus sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 36203953 | Adenovirus B(21) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 721,700 |
| 1092357 | Rhinovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3029226 | BK virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.938 | 39,480 |
| 1091413 | Aspergillus flavus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1092440 | Enterovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 42869457 | Rotavirus RNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,530 |
| 37021047 | Adenovirus B+E DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 40758036 | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 10,430 |
| 1176455 | Aspergillus sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 36203959 | Adenovirus B(3) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 36204263 | JC virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3004590 | BK virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.936 | 9,540 |
| 3029541 | JC virus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 36304546 | Varicella zoster virus DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 3044602 | JC virus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36204206 | Varicella zoster virus strain DNA [Type] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 37020966 | Varicella zoster virus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3005197 | Varicella zoster virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.934 | 2,340 |
| 3965054 | Varicella zoster virus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3965014 | JC virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 0 |
| 3036104 | Varicella zoster virus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.933 | 12,900 |
| 36305298 | Varicella zoster virus DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 36305280 | Toxoplasma gondii DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 37019702 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 3017385 | HIV 1 RNA [Units/volume] (viral load) in Plasma by Probe with signal amplification | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 88,040 |
| 3014083 | Enterovirus RNA [Presence] in Cerebral spinal fluid by Probe | LOINC | TRUE |  | 0.931 | 0 |
| 40765216 | Aspergillus terreus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 5,850 |
| 1176173 | BK virus + JC virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 646396 | Aspergillus sp DNA [#/volume] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.930 | 0 |
| 21493477 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.930 | 69,620 |
| 3964934 | Sapovirus genogroups I+II+IV RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3030429 | Borrelia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 1,670 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 36204411 | Rotavirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 10,360 |
| 3036431 | JC virus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 3029173 | BK virus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,300 |
| 3004270 | JC virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.927 | 4,750 |
| 46235751 | Enterovirus D68 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3026532 | HIV 1 RNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.927 | 695,580 |
| 3009162 | Toxoplasma gondii DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1175203 | Rhinovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 37020086 | Enterovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 40763328 | Rotavirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.925 | 1,370 |
| 3042659 | BK virus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.925 | 25,120 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.924 | 80,210 |
| 21493467 | Salmonella enterica+bongori DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 75,190 |
| 3013180 | HIV 1 RNA [Units/volume] (viral load) in Serum or Plasma by Probe with amplification | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 23,320 |
| 3040406 | Rhinovirus RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 43,060 |
| 37020957 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 1176001 | Norovirus RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 40771875 | HIV 2 RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 0 |
| 1176234 | Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 21492661 | Salmonella sp rpoD gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,320 |
| 3031302 | Enterovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 1761426 | BK virus DNA [Log #/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.920 | 0 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 40763482 | Norovirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 21493479 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.919 | 69,620 |
| 1091349 | Aspergillus niger DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.919 | 0 |
| 3966736 | BK virus DNA [Units/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 36204312 | Varicella zoster virus DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3965569 | Toxoplasma gondii DNA [Presence] in Plasma by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 1761458 | Varicella zoster virus DNA [Log #/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 0 |
| 3044820 | Borrelia burgdorferi DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.914 | 9,770 |
| 3052840 | Varicella zoster virus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 4,880 |
| 40765200 | Enterovirus RNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.913 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 36204238 | HIV 2 RNA [#/volume] (viral load) in Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.912 | 0 |
| 21493559 | Salmonella sp invA+fliC genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 648905 | Toxoplasma gondii DNA [Presence] in Urine by NAA with probe detection | LOINC | FALSE |  | 0.911 | 0 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3007217 | Salmonella pullorum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 1091792 | BK virus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.910 | 0 |
| 21493555 | Adenovirus 40+41 fiber protein gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493481 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 69,620 |
| 36203756 | Adenovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1001596 | Salmonella sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.908 | 0 |
| 21493883 | Salmonella sp spaO gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 53,660 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 3032744 | Toxoplasma gondii DNA [#/volume] in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.906 | 7,990 |
| 46234881 | Bacterial 16S rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 10,260 |
| 40760553 | Toxoplasma gondii DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.906 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 54,340 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3038207 | HIV 1 RNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.904 | 69,930 |
| 3015220 | Salmonella gallinarum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 36305547 | Enterovirus RNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 43055044 | BK virus subtype in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 1176317 | Borrelia sp DNA [Presence] in Tick by NAA with probe detection | LOINC | TRUE |  | 0.901 | 0 |
| 40762510 | HIV 1 RNA [#/volume] (viral load) in Plasma by Probe with signal amplification | LOINC | TRUE | 10*3/L | 0.901 | 3,040 |
| 46235749 | Adenovirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 33,360 |
| 3029438 | Yersinia pestis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 21493478 | Astrovirus subtypes 1-8 RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 36203754 | Adenovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 231,800 |
| 3043717 | JC virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.899 | 1,800 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 28,060 |
| 21493466 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.897 | 69,620 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3032756 | HIV 1 RNA [Log #/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.896 | 8,890 |
| 1259546 | Borrelia recurrentis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 1092159 | Adenovirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3041890 | Norovirus RNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.894 | 0 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 36660358 | Enterovirus RNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3050099 | BK virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.894 | 42,540 |
| 40763579 | Parechovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 36032369 | Salmonella sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.892 | 5,950 |
| 21492666 | Norovirus genogroup I+II orf1-orf2 junction region [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.892 | 7,540 |
| 36204304 | Parechovirus A RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1469493 | Salmonella sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1259661 | Salmonella paratyphi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3041258 | Parechovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 36304443 | Parechovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 36305234 | Toxoplasma gondii DNA [Presence] in Placenta by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.888 | 0 |
| 1260098 | Salmonella typhi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3035492 | Borrelia burgdorferi DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3035468 | Enterovirus RNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 3037610 | Borrelia burgdorferi DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.885 | 3,090 |
| 3035833 | XXX microorganism DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 765,270 |
| 46235753 | Enterovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3046422 | BK virus DNA [Log #/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.881 | 23,210 |
| 3028815 | Burkholderia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 1091141 | Micrococcus luteus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 40764162 | Pseudomonas aeruginosa DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 17,060 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 36304665 | Parechovirus RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1175348 | Hepatitis A virus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 1175636 | Fungal 18s rRNA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 3,220 |
| 1092086 | Parechovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 36305992 | Strongyloides stercoralis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3966637 | Listeria monocytogenes DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 36304262 | Toxoplasma gondii DNA [Presence] in Bone marrow by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 3024209 | Toxoplasma gondii DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 1176217 | Fungal ITS region [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.864 | 69,620 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3033218 | Yersinia pestis DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 3965179 | Scopulariopsis brevicaulis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 1092166 | Saccharomyces sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 3965777 | Cryptococcus neoformans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 42868594 | Number of chromosome 21 present [#] in Amniotic fluid by NAA with probe detection | LOINC | TRUE | 1 | 0.798 | 0 |
| 42868592 | Number of chromosome 13 present [#] in Amniotic fluid by NAA with probe detection | LOINC | TRUE | 1 | 0.777 | 0 |
| 42868593 | Number of chromosome 18 present [#] in Amniotic fluid by NAA with probe detection | LOINC | TRUE | 1 | 0.767 | 0 |
| 42527802 | Chromosome 21 aneuploidy [Presence] in Amniotic fluid or Chorionic villus sample by FISH | LOINC | TRUE |  | 0.752 | 0 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.730 | 0 |
| 42527801 | Chromosome X aneuploidy [Presence] in Amniotic fluid or Chorionic villus sample by FISH | LOINC | TRUE |  | 0.709 | 0 |
| 46235716 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.708 | 102,000 |
| 42527800 | Chromosome Y aneuploidy [Presence] in Amniotic fluid or Chorionic villus sample by FISH | LOINC | TRUE |  | 0.699 | 0 |
| 46236727 | Fetal Chromosome 13 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.699 | 0 |
| 46236726 | Fetal Chromosome 18 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.698 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3000 | -adennho |  |  | 20754 | 12765 | 100% | name | 100 |  |  | N[1272];A[118] | POS <1%, NEG 91% | -Adenovirus, nukleiinihappo (kval) |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3001 | -aspenho |  |  | 699 | 594 | 100% | name | 100 |  |  | N[18];A[9] | POS 4%, NEG 71% | -Aspergillus, nukleiinihappo (kval) |  |  |  | Aspergillus sp DNA [Presence] in Specimen by NAA with probe detection |
| 3002 | -baktnho |  |  | 16157 | 9729 | 100% | name | 100 |  |  | N[3939];A[2355];AA[24] | POS 8%, NEG 18% | -Bakteeri, nukleiinihappo (kval) |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 3003 | -bkvnh |  |  | 868 | 211 | 100% | name | 100 |  |  | N[58];A[134] | POS 20%, NEG 75% | -BK-virus, nukleiinihappo (kvant) |  |  |  | BK virus DNA [Presence] in Specimen by NAA with probe detection |
| 3004 | -bokanho |  |  | 13458 | 8002 | 100% | name | 100 |  |  | N[796];A[36] | POS <1%, NEG 88% | -Bokavirus, nukleiinihappo (kval) |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 3005 | -borrnho |  |  | 1871 | 1732 | 100% | name | 100 |  |  | N[207];A[39];AA[7] | POS 3%, NEG 64% | -Borrelia, nukleiinihappo (kval) |  |  |  | Borrelia sp DNA [Presence] in Specimen by NAA with probe detection |
| 3006 | -dermnho |  |  | 4346 | 3363 | 100% | name | 100 |  |  | N[664];A[306] | POS 8%, NEG 11% | -Dermatofyytit, nukleiinihappo, kval |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 3007 | -evirnho |  |  | 8177 | 4846 | 100% | name | 100 |  |  | N[824];A[29] | POS <1%, NEG 97% | -Enterovirus, nukleiinihappo (kval) |  |  |  | Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3008 | -piconho |  |  | 5740 | 3838 | 100% | name | 100 |  |  | N[24];A[26] | POS 6%, NEG 68% | -Pikornavirus, nukleiinihappo (kval) |  |  |  | Picornavirus RNA [Presence] in Specimen by NAA with probe detection |
| 3009 | -rinonho |  |  | 7670 | 4441 | 100% | name | 100 |  |  | N[792];A[573] | POS 9%, NEG 90% | -Rinovirus, nukleiinihappo (kval) |  |  |  | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3010 | -rs-virus,nukeliinihapon(kval) |  |  | 827 | 587 | 100% | name | 100 |  |  |  | NEG 2% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3011 | -rs-virus,nukleiinihappo(kav) |  |  | 505 | 306 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3012 | -rs-virus,nukleiinihappo(kva) |  |  | 633 | 414 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3013 | -rs-virus,nukleiinihappo(kval) |  |  | 4953 | 3071 | 100% | name | 100 |  |  | N[20];A[89] | POS 2%, NEG 98% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3014 | -rsvnho |  |  | 108524 | 58232 | 100% | name | 100 |  |  | N[30459];A[1737] | POS 2%, NEG 94% | -RS-virus, nukleiinihappo (kval) |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3015 | -siennho |  |  | 2465 | 1725 | 100% | name | 100 |  |  | N[535];A[115] | NEG <1% | -Sieni, nukleiinihappo (kval) |  |  |  | Fungi DNA [Presence] in Specimen by NAA with probe detection |
| 3016 | -toxonho |  |  | 1275 | 659 | 100% | name | 100 |  |  | N[136] | NEG 94% | -Toxoplasma, nukleiinihappo (kval) |  |  |  | Toxoplasma gondii DNA [Presence] in Specimen by NAA with probe detection |
| 3017 | -vzvnho |  |  | 3293 | 2768 | 100% | name | 100 |  |  | N[656];A[260] | POS 12%, NEG 74% | -Vesirokkovirus, nukleiinihappo (kval) |  |  |  | Varicella zoster virus DNA [Presence] in Specimen by NAA with probe detection |
| 3018 | adennho |  |  | 772 | 643 | 100% | name | 100 |  |  |  | NEG 98% |  | -Adenovirus, nukleiinihappo (kval); Adenovirus, nukleiinihappo (kval) |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3019 | adenovirus,nukleiinihappo(kv |  |  | 632 | 509 | 100% | name | 100 |  |  |  | POS 1%, NEG 93% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3020 | adenovirus,nukleiinihappo(kval) |  |  | 644 | 546 | 100% | name | 100 |  |  | N[7] | POS 1%, NEG 84% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 3021 | am-trinho |  |  | 535 | 494 | 95% | name | 100 |  |  | N[139] |  | Am-Trisomia, nukleiinihappo (kval) |  | Amniotic fluid |  | Trisomy [Presence] in Amniotic fluid by NAA |
| 3022 | bakteerit,nukleiinihappo(kva |  |  | 687 | 506 | 100% | name | 100 |  |  |  | POS 3%, NEG 77% |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 3023 | bakteerit,nukleiinihappo(kval),uloste |  |  | 2539 | 1869 | 100% | name | 100 |  |  | N[18] | POS 2%, NEG 61% |  |  |  |  | Bacteria DNA [Presence] in Stool by NAA with probe detection |
| 3024 | bkvnh |  |  | 725 | 170 | 100% | name | 100 |  |  | A[117] | POS 31%, NEG 68% |  | BK-virus, nukleiinihappo (kvant); -BK-virus, nukleiinihappo (kvant) |  |  | BK virus DNA [Presence] in Specimen by NAA with probe detection |
| 3025 | f-adennho |  |  | 2795 | 2106 | 100% | name | 100 |  |  | N[30];A[6] | POS <1%, NEG 97% | F -Adenovirus, nukleiinihappo (kval) |  | Feces |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 3026 | f-adenovirus,nukleiinihappo(kval) |  |  | 1258 | 958 | 100% | name | 100 |  |  | N[20] | NEG 98% |  |  | Feces |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 3027 | f-astrnho |  |  | 5450 | 3624 | 100% | name | 100 |  |  | N[98];A[19] | POS <1%, NEG 98% | F -Astrovirus, nukleiinihappo (kval) |  | Feces |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 3028 | f-baktnho |  |  | 19535 | 15006 | 100% | name | 100 |  |  | N[1161];A[367] | POS <1%, NEG 15% |  | -Bakteeri, nukleiinihappo (kval); Bakteeri, nukleiinihappo (kval) | Feces |  | Bacteria DNA [Presence] in Stool by NAA with probe detection |
| 3029 | f-mikrobit,nukleiinihaponosoitus(kval)ulosteesta |  |  | 1197 | 815 | 100% | name | 100 |  |  | N[15];A[20] |  |  |  | Feces |  | Microorganism DNA [Presence] in Stool by NAA with probe detection |
| 3030 | f-noronho |  |  | 18665 | 14272 | 100% | name | 100 |  |  | N[2265];A[1350] | POS 12%, NEG 75% | F -Norovirus, nukleiinihappo (kval) |  | Feces |  | Norovirus RNA [Presence] in Stool by NAA with probe detection |
| 3031 | f-norovirus,nukleiinihappo(kval) |  |  | 3050 | 2298 | 100% | name | 100 |  |  | N[72];A[351] | POS 8%, NEG 75% |  |  | Feces |  | Norovirus RNA [Presence] in Stool by NAA with probe detection |
| 3032 | f-paranho |  |  | 15618 | 11872 | 100% | name | 100 |  |  | N[3482];A[668] | POS <1%, NEG 10% | F -Parasiitit, nukleiinihappo (kval) |  | Feces |  | Parasite DNA [Presence] in Stool by NAA with probe detection |
| 3033 | f-rotanho |  |  | 5610 | 4069 | 100% | name | 100 |  |  | N[68];A[48] | POS 1%, NEG 97% | F -Rotavirus, nukleiinihappo (kval) |  | Feces |  | Rotavirus RNA [Presence] in Stool by NAA with probe detection |
| 3034 | f-rotavirus,nukleiinihappo(kval) |  |  | 1258 | 955 | 100% | name | 100 |  |  | N[15];A[11] | POS <1%, NEG 97% |  |  | Feces |  | Rotavirus RNA [Presence] in Stool by NAA with probe detection |
| 3035 | f-salmnho |  |  | 4247 | 3320 | 100% | name | 100 |  |  | N[231];A[8] | POS <1%, NEG 96% | F -Salmonella, nukleiinihappo (kval) |  | Feces |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 3036 | f-saponho |  |  | 5558 | 4026 | 100% | name | 100 |  |  | N[67];A[43] | POS <1%, NEG 97% | F -Sapovirus, nukleiinihappo (kval) |  | Feces |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |
| 3037 | f-sapovirus,nukleiinihappo(kval) |  |  | 1256 | 955 | 100% | name | 100 |  |  | N[16] | NEG 98% |  |  | Feces |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |
| 3038 | f-shignho |  |  | 3191 | 2380 | 100% | name | 100 |  |  | N[177];A[6] | NEG 98% | F -Shigella, nukleiinihappo (kval) |  | Feces |  | Shigella sp DNA [Presence] in Stool by NAA with probe detection |
| 3039 | f-yersnho |  |  | 3959 | 3106 | 100% | name | 100 |  |  | N[128];A[37] | POS <1%, NEG 97% | F -Yersinia, nukleiinihappo (kval) |  | Feces |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |
| 3040 | jcvnh |  |  | 725 | 170 | 100% | name | 100 |  |  |  | NEG 98% |  | JC-virus, nukleiinihappo (kvant); -JC-virus, nukleiinihappo (kvant) |  |  | JC virus DNA [Presence] in Specimen by NAA with probe detection |
| 3041 | li-evirnho |  |  | 1369 | 1211 | 100% | name | 100 |  |  | N[59] | POS <1%, NEG 98% | Li-Enterovirus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Enterovirus RNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3042 | li-parenho |  |  | 1191 | 1038 | 100% | name | 100 |  |  | N[6] | NEG 99% | Li-Parechovirus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Parechovirus RNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3043 | li-vzvnho |  |  | 3055 | 2700 | 100% | name | 100 |  |  | N[536];A[33] | POS 2%, NEG 97% | Li-Vesirokkovirus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3044 | p-bkvnh | iu/ml | iu/ml | 1022 | 137 | 17% | name+unit+values | 0 | [35, 62, 130, 280, 530, 1200, 3100, 11000, 49000] |  | A[804] |  | P -BK-virus, nukleiinihappo (kvant) |  | Plasma |  | BK virus DNA [Units/volume] (viral load) in Plasma by NAA with probe detection |
| 3045 | p-bkvnh |  |  | 4953 | 884 | 81% | name | 100 |  |  | N[1470] | BELOW 97% | P -BK-virus, nukleiinihappo (kvant) |  | Plasma |  | BK virus DNA [Units/volume] (viral load) in Plasma by NAA with probe detection |
| 3046 | p-hiv1nh | u/ml | u/ml | 2619 | 517 | 16% | name+unit+values | 4.28 | [22, 26, 31, 36, 45, 57, 80, 133, 690] |  | N[7];A[1023] |  | P -HI-virus 1, nukleiinihappo (kvant) |  | Plasma |  | HIV 1 RNA [Units/volume] (viral load) in Plasma by NAA with probe detection |
| 3047 | p-hiv1nh |  |  | 13330 | 2349 | 84% | name | 100 |  |  | N[3486] | NEG <1%, BELOW 99% | P -HI-virus 1, nukleiinihappo (kvant) |  | Plasma |  | HIV 1 RNA [Units/volume] (viral load) in Plasma by NAA with probe detection |
| 3048 | p-jcvnh |  |  | 943 | 140 | 96% | name | 100 |  |  | N[317] | BELOW 97% | P -JC-virus, nukleiinihappo (kvant) |  | Plasma |  | JC virus DNA [#/volume] (viral load) in Plasma by NAA with probe detection |
| 3049 | pikornavirus,nukleiinihappo(kval) |  |  | 502 | 422 | 100% | name | 100 |  |  | A[26] | POS 6%, NEG 75% |  |  |  |  | Picornavirus RNA [Presence] in Specimen by NAA with probe detection |
| 3050 | rs-virus,nukleiinihappo(kval) |  |  | 3611 | 2436 | 100% | name | 100 |  |  | N[91];A[33] | POS 1%, NEG 55% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3051 | rsvnho |  |  | 30325 | 16002 | 100% | name | 100 |  |  | A[367] | POS 2%, NEG 98% |  | -RS-virus, nukleiinihappo (kval) |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3052 | rsvnukleiinihappo(kval) |  |  | 542 | 424 | 100% | name | 100 |  |  | A[12] | NEG 97% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3053 | salmnho |  |  | 8334 | 5876 | 100% | name | 100 |  |  | N[245];A[27] | POS <1%, NEG 99% |  | Salmonella, nukleiinihappo (kval) |  |  | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection |
| 3054 | u-bkvnh |  |  | 797 | 207 | 80% | name | 100 |  |  | N[256];A[15] | BELOW 89% | U -BK-virus, nukleiinihappo (kvant) |  | Urine |  | BK virus DNA [Units/volume] (viral load) in Urine by NAA with probe detection |
| 3055 | u-jcvnh |  |  | 898 | 213 | 90% | name | 100 |  |  | N[292] | BELOW 94% | U -JC-virus, nukleiinihappo (kvant) |  | Urine |  | JC virus DNA [#/volume] (viral load) in Urine by NAA with probe detection |
| 3056 | yersnho |  |  | 7803 | 5508 | 100% | name | 100 |  |  | N[248];A[38] | POS <1%, NEG 99% |  | Yersinia, nukleiinihappo (kval) |  |  | Yersinia sp DNA [Presence] in Specimen by NAA with probe detection |

