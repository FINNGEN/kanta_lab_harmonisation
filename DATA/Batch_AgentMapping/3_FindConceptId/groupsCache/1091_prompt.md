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
Here is group 1091.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 3011927 | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,260 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 57,840 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617228 | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988720 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764127 | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,140 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 80,210 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,630 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3016894 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,000 |
| 3024270 | Haemophilus influenzae A DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 1,110 |
| 648164 | Haemophilus influenzae E DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.982 | 0 |
| 649183 | Haemophilus influenzae F DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645732 | Haemophilus influenzae D DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.978 | 0 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 69,620 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 14,420 |
| 21493354 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 8,850 |
| 21493348 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 8,850 |
| 21493349 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 14,420 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.973 | 14,420 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 3024794 | Haemophilus influenzae B DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 13,600 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.970 | 14,420 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.970 | 88,320 |
| 21493466 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.969 | 69,620 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.968 | 69,620 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 21493355 | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.965 | 8,860 |
| 1469884 | Haemophilus influenzae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 648705 | Haemophilus influenzae C DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.956 | 0 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1091344 | Haemophilus parainfluenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 40763598 | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 87,490 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 36660466 | Haemophilus influenzae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 1092255 | Campylobacter sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 87,540 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1616645 | Escherichia coli enteroaggregative DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 40763599 | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 87,490 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 231,800 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 1092359 | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 21493564 | Giardia lamblia 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 28,780 |
| 37020039 | Entamoeba histolytica DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 36304546 | Varicella zoster virus DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 3029123 | Cryptosporidium parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 1,890 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 87,540 |
| 3966743 | Escherichia coli enteroinvasive DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 1616730 | Entamoeba moshkovskii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 21493563 | Entamoeba histolytica 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.929 | 28,780 |
| 21493558 | Escherichia coli enterotoxigenic eltA+estB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.925 | 22,580 |
| 21493467 | Salmonella enterica+bongori DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 75,190 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 54,340 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 21492661 | Salmonella sp rpoD gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,320 |
| 649062 | Plesiomonas shigelloides and aeromonas sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.920 | 0 |
| 3000384 | Varicella zoster virus DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.919 | 1,190 |
| 3005197 | Varicella zoster virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.918 | 2,340 |
| 36204312 | Varicella zoster virus DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 1761458 | Varicella zoster virus DNA [Log #/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 0 |
| 3038874 | Streptococcus pneumoniae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.914 | 17,690 |
| 36305298 | Varicella zoster virus DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3052840 | Varicella zoster virus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 4,880 |
| 21493362 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.913 | 69,640 |
| 36305591 | Cryptosporidium sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 21493472 | Escherichia coli O157 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.912 | 39,620 |
| 21493559 | Salmonella sp invA+fliC genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3012202 | Varicella zoster virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 16,430 |
| 3033136 | Entamoeba dispar DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493883 | Salmonella sp spaO gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 53,660 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 1,550 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.904 | 0 |
| 1091086 | Streptococcus pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 36303825 | Escherichia coli eaeA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 21492842 | Escherichia coli enteropathogenic eae gene [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.903 | 72,300 |
| 3032699 | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 3,640 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 48,390 |
| 3034322 | Cryptosporidium hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3043907 | Cytomegalovirus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.900 | 5,380 |
| 42868764 | Entamoeba histolytica+Entamoeba dispar+Entamoeba ecuadoriensis+Entamoeba nuttalli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 1091209 | Haemophilus influenzae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3040868 | Escherichia coli O157:H7 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 87,480 |
| 1617553 | Streptococcus pneumoniae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3039777 | Haemophilus influenzae B DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 1092029 | Giardia lamblia DNA [Presence] in Stool | LOINC | TRUE |  | 0.897 | 0 |
| 3048882 | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 313,510 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 40764130 | Listeria monocytogenes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 17,860 |
| 37020998 | Streptococcus pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 648359 | Cytomegalovirus DNA [Log #/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | FALSE |  | 0.894 | 0 |
| 647508 | Cytomegalovirus DNA [log units/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | FALSE |  | 0.894 | 0 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 69,620 |
| 1616586 | Haemophilus influenzae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 3965246 | Cytomegalovirus DNA [Units/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 0 |
| 37019786 | Giardia sp DNA [Presence] in Duodenal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 21492845 | Escherichia coli enterotoxigenic ltA+st1a+st1b genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 69,620 |
| 3031469 | Cytomegalovirus DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.890 | 8,210 |
| 37021509 | Streptococcus agalactiae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.890 | 2,410 |
| 1092180 | Entamoeba histolytica DNA [Presence] in Stool | LOINC | TRUE |  | 0.889 | 0 |
| 1175573 | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1091287 | Listeria sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.886 | 12,870 |
| 40766154 | Escherichia coli eaeA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 1469787 | Haemophilus influenzae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.886 | 1,200 |
| 1091501 | Haemophilus influenzae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 1616616 | Entamoeba bangladeshi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3966631 | Escherichia coli enteropathogenic DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.872 | 0 |
| 37020933 | Listeria monocytogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.871 | 2,190 |
| 40764123 | Enterococcus faecalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 1091693 | Enterobacter cloacae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 42869475 | Enterococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 9,630 |
| 3044398 | Haemophilus influenzae B Ag [Presence] in Serum | LOINC | TRUE |  | 0.863 | 4,010 |
| 36203575 | Enterobacter cloacae complex DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.856 | 23,670 |
| 21493351 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 14,420 |
| 3025226 | Haemophilus influenzae A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.853 | 29,760 |
| 1001582 | Enterobacter cloacae complex DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.852 | 2,480 |
| 3024576 | Haemophilus influenzae B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.849 | 2,150 |
| 3039249 | Haemophilus influenzae Ag [Presence] in Urine | LOINC | TRUE |  | 0.848 | 0 |
| 3025178 | Haemophilus influenzae E Ag [Presence] in Specimen | LOINC | TRUE |  | 0.846 | 0 |
| 3031088 | Haemophilus influenzae B Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.843 | 0 |
| 3002727 | Haemophilus influenzae B Ag [Presence] in Urine | LOINC | TRUE |  | 0.841 | 0 |
| 3009848 | Haemophilus influenzae A Ag [Presence] in Urine | LOINC | TRUE |  | 0.840 | 0 |
| 1616541 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.838 | 5,810 |
| 3026840 | Haemophilus influenzae F Ag [Presence] in Specimen | LOINC | TRUE |  | 0.837 | 0 |
| 3006574 | Escherichia coli verotoxin 1 [Presence] in Stool | LOINC | TRUE |  | 0.836 | 0 |
| 3025564 | Escherichia coli verotoxin 2 [Presence] in Stool | LOINC | TRUE |  | 0.828 | 0 |
| 36031982 | Enterobacterales DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.828 | 6,080 |
| 3037523 | Haemophilus influenzae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.827 | 5,280 |
| 42529409 | Escherichia coli O157 [Presence] in Stool by Culture | LOINC | TRUE |  | 0.815 | 0 |
| 3041798 | Escherichia coli shiga-like toxin 1 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.806 | 18,200 |
| 36031423 | Enterococcus faecium DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.805 | 5,810 |
| 1091794 | Escherichia coli Stx1 and Stx2 toxin stx1+stx2 genes [Presence] in Stool | LOINC | TRUE |  | 0.804 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.802 | 29,610 |
| 36203574 | Enterobacteriaceae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.802 | 16,070 |
| 3040222 | Escherichia coli shiga-like toxin 2 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.801 | 18,200 |
| 36031282 | Enterococcus faecalis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.800 | 9,370 |
| 3038330 | Escherichia coli enteroinvasive [Presence] in Isolate | LOINC | TRUE |  | 0.799 | 6,570 |
| 3020489 | Escherichia coli shiga-like toxin [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.799 | 567,380 |
| 37021132 | Enterococcus faecium DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.799 | 1,690 |
| 37019777 | Enterococcus faecalis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.792 | 1,690 |
| 1091821 | Enterobacter cloacae complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.780 | 0 |
| 1469753 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.779 | 0 |
| 645809 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.779 | 0 |
| 1091686 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.778 | 0 |
| 36303704 | Enterococcus faecium hsp60 gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.778 | 0 |
| 1469918 | Enterobacter cloacae complex DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.775 | 0 |
| 36203573 | Acinetobacter baumannii DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.774 | 6,800 |
| 36305155 | Enterococcus faecalis hsp60 gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.771 | 0 |
| 1001537 | Acinetobacter baumannii DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.770 | 1,950 |
| 36660203 | Enterobacter cloacae complex DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.767 | 0 |
| 1989408 | Enterobacter cloacae complex DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.766 | 0 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.765 | 0 |
| 36303327 | Enterobacter sp gyrB+metB genes [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.764 | 0 |
| 36203578 | Enterococcus sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.763 | 7,860 |
| 1616771 | Enterobacter cloacae complex DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 37019902 | Enterococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.757 | 0 |
| 1091247 | Enterobacterales DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.751 | 0 |
| 1470004 | Enterobacterales DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.751 | 0 |
| 1001635 | Enterobacter aerogenes+Enterobacter amnigenus+Enterobacter gergoviae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.747 | 0 |
| 1092174 | Acinetobacter calcoaceticus-baumannii complex DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.747 | 0 |
| 1469475 | Enterococcus faecium DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.738 | 0 |
| 1469977 | Enterococcus faecalis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.726 | 0 |
| 36304460 | Acinetobacter sp rpsA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.721 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4055 | b-acinetobactercalcoaceticus-baumannii |  |  | 375 | 314 | 100% | name | 100 |  |  | N[9] |  |  |  | Blood |  | Acinetobacter calcoaceticus-baumannii complex [Presence] in Blood |
| 4056 | b-enterobacterales |  |  | 377 | 313 | 100% | name | 100 |  |  | N[8];A[10] | POS 3%, NEG 55% |  |  | Blood |  | Enterobacterales [Presence] in Blood |
| 4057 | b-enterobactercloacaecomplex |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] | NEG 98% |  |  | Blood |  | Enterobacter cloacae complex [Presence] in Blood |
| 4058 | b-enterococcusfaecalis |  |  | 371 | 310 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  | Blood |  | Enterococcus faecalis [Presence] in Blood |
| 4059 | b-enterococcusfaecium |  |  | 373 | 312 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Enterococcus faecium [Presence] in Blood |
| 4060 | b-haemophilusinfluenzae |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Haemophilus influenzae [Presence] in Blood |
| 4061 | campylobacternukl.haponos.,osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection |
| 4062 | cryptosporidiumspp.nukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 4063 | eaec(enteroaggregatiivinene.coli)nukl.haponos.(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Escherichia coli enteroaggregative DNA [Presence] in Specimen by NAA with probe detection |
| 4064 | ehec(enterohemorraaginene.coli)nukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Escherichia coli enterohemorrhagic DNA [Presence] in Stool by NAA with probe detection |
| 4065 | entamoebahistolytica,nukleiinihappo-osoitus |  |  | 149 | 132 | 100% | name | 100 |  |  | N[14] |  |  |  |  |  | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection |
| 4066 | entamoebahistolyticanukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 4067 | entamoebahistolyticanukleiinihappo(kval) |  |  | 129 | 114 | 100% | name | 100 |  |  | N[19] | NEG 82% |  |  |  |  | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection |
| 4068 | enteroaggregatiivinene.colinho |  |  | 229 | 223 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  | Escherichia coli enteroaggregative DNA [Presence] in Specimen by NAA with probe detection |
| 4069 | enteropatogeeninene.colinho |  |  | 229 | 223 | 100% | name | 100 |  |  |  | NEG 86% |  |  |  |  | Escherichia coli enteropathogenic DNA [Presence] in Specimen by NAA with probe detection |
| 4070 | epec(enteropatogeeninene.coli)nukl.haponos.(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  | NEG 83% |  |  |  |  | Escherichia coli enteropathogenic DNA [Presence] in Specimen by NAA with probe detection |
| 4071 | etec(enterotoksigeeninene.coli)nukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection |
| 4072 | f-ehec |  |  | 134 | 126 | 100% | name | 100 |  | AF[0,0] | N[16] | NEG 43% | F -Escherichia coli, enterohemorrhaginen |  | Feces |  | Escherichia coli enterohemorrhagic [Presence] in Stool |
| 4073 | f-entamoebahistolytica,nukleiinihappo |  |  | 490 | 445 | 100% | name | 100 |  |  | N[36] | NEG 99% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 4074 | f-entamoebahistolytica,nukleiinihappo-osoitus |  |  | 337 | 281 | 100% | name | 100 |  |  | N[62] |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 4075 | f-entamoebahistolyticanukl.haponos. |  |  | 139 | 116 | 100% | name | 100 |  |  | N[50] |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 4076 | f-entamoebahistolyticanukl.haponosoitus |  |  | 361 | 312 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 4077 | f-entamoebahistolyticanukleiinihappo(kval) |  |  | 192 | 167 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 4078 | f-escherichiacoli,enterohemorrhaginen,nukleiinihappo(kval) |  |  | 150 | 114 | 100% | name | 100 |  |  | N[7] | NEG 91% |  |  | Feces |  | Escherichia coli enterohemorrhagic DNA [Presence] in Stool by NAA with probe detection |
| 4079 | f-escherichiacoli,enterotoksigeeninen,nukleiinihappo(kval) |  |  | 148 | 114 | 100% | name | 100 |  |  | N[7] |  |  |  | Feces |  | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection |
| 4080 | giardialamblianukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 4081 | haemophilusinfluenzaenukleiinihappo(kval) |  |  | 363 | 327 | 100% | name | 100 |  |  | N[44];A[17] | POS 9%, NEG 74% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 4082 | haemophilusinfluezae,nukleiinihappo(kval),likvori |  |  | 102 | 95 | 100% | name | 100 |  |  |  | NEG 23% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4083 | li-cytomegalovirusnukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4084 | li-escherichiacolik1nukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4085 | li-haemophilusinfluenzaenukl.haponos. |  |  | 162 | 137 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4086 | li-l.monocytogenesnukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4087 | li-streptococcusagalactiaenukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4088 | li-streptococcuspneumoniaenukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4089 | li-varicella-zosternukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4090 | plesiomonasshigelloidesnukl.haponos.,osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 4091 | salmonellaspp.nukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 4092 | shigellanukl.haponos.,osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Shigella sp DNA [Presence] in Stool by NAA with probe detection |
| 4093 | yersiniaenterocoliticanukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection |

