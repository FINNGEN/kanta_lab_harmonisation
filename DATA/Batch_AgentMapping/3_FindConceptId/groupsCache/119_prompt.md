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
Here is group 119.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3012234 | Amdinocillin [Susceptibility] | LOINC | TRUE |  | 1.000 | 0 |
| 3004176 | fentaNYL [Presence] in Urine | LOINC | TRUE |  | 1.000 | 357,830 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3017115 | Methotrexate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 34,460 |
| 3016426 | Methylmalonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 615,220 |
| 3011069 | Methylphenidate [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,700 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3009410 | PHENobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,650 |
| 3022813 | Phenylalanine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 584,740 |
| 3019779 | Phenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,720 |
| 3018851 | Theophylline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3009264 | Phenytoin Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.969 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.965 | 72,770 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 78,960 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.960 | 8,710 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.953 | 0 |
| 3009799 | Methylmalonate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.950 | 63,320 |
| 40763814 | Methylphenidate [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 1,790 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 250,340 |
| 40763806 | fentaNYL [Presence] in Specimen | LOINC | TRUE |  | 0.938 | 27,440 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 214,350 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.935 | 138,440 |
| 3004187 | Methotrexate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.931 | 4,050 |
| 3015468 | Gliadin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.931 | 143,310 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.930 | 15,780 |
| 3022616 | Phenytoin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.930 | 1,442,670 |
| 3007321 | Phenylalanine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.928 | 0 |
| 3025411 | PHENobarbital [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 338,000 |
| 40762735 | fentaNYL [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.922 | 405,930 |
| 3016072 | Theophylline [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 396,380 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 35,440 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 31,460 |
| 3010473 | Theophylline [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.921 | 0 |
| 3005050 | Acylcarnitine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.921 | 65,010 |
| 43055067 | Phenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.919 | 0 |
| 3000064 | Acylcarnitine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.916 | 0 |
| 3008477 | fentaNYL [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.916 | 11,300 |
| 3038737 | Methotrexate [Moles/volume] in Serum or Plasma --12 hours post dose | LOINC | TRUE | mmol/L | 0.913 | 0 |
| 3042373 | Methotrexate [Moles/volume] in Serum or Plasma --24 hours post dose | LOINC | TRUE | mmol/L | 0.913 | 0 |
| 3042448 | fentaNYL [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 716,980 |
| 3005893 | Phenytoin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 224,660 |
| 3024604 | Methylphenidate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3035727 | Normephenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 1616674 | Phenytoin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3021073 | Phenylalanine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.907 | 31,240 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.907 | 0 |
| 1988128 | Methotrexate [Moles/volume] in Serum or Plasma --5 minutes post dose | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3033843 | Methylphenidate [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.907 | 0 |
| 1989560 | Methotrexate [Moles/volume] in Serum or Plasma --18 hour post dose | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3009928 | Theophylline [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.906 | 0 |
| 42868589 | Methotrexate [Moles/volume] in Serum or Plasma --9th specimen | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3030802 | Norclozapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3039945 | Methotrexate [Moles/volume] in Serum or Plasma --48 hours post dose | LOINC | TRUE | mmol/L | 0.905 | 0 |
| 42868581 | Methotrexate [Moles/volume] in Serum or Plasma --10th specimen | LOINC | TRUE | umol/L | 0.905 | 0 |
| 42868326 | Methylsuccinate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3002342 | Phenylalanine [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.905 | 0 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3040260 | Methotrexate [Moles/volume] in Serum or Plasma --4 hours post dose | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3034147 | Methylphenidate [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.900 | 388,170 |
| 40768057 | Phenytoin [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | umol/L | 0.900 | 110,400 |
| 645697 | fentaNYL [Measurement] in Urine | LOINC | FALSE |  | 0.896 | 0 |
| 1616571 | Phenytoin [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.890 | 0 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.889 | 0 |
| 648586 | Methylphenidate [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.886 | 0 |
| 3026559 | Phenylalanine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3040395 | PHENobarbital [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.882 | 1,178,870 |
| 3007785 | fentaNYL [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.881 | 1,089,430 |
| 3007629 | Mephobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 0 |
| 3011946 | Mephenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 0 |
| 649330 | PHENobarbital [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 646618 | Phenylalanine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.876 | 0 |
| 44816953 | Phenylacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 3022989 | PENTobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 648056 | Phenytoin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.875 | 0 |
| 3009733 | Amdinocillin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.874 | 0 |
| 3043759 | Theophylline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 0 |
| 3001011 | Methylmalonate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.872 | 2,720 |
| 3045233 | Primidone+PHENobarbital [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.871 | 0 |
| 3048144 | Acylcarnitine short chain [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.870 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.870 | 114,250 |
| 3045508 | Acylcarnitine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.870 | 0 |
| 3029214 | Acylcarnitine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.869 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.869 | 24,690 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.868 | 0 |
| 3006901 | Phenylalanine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3024886 | PHENobarbital [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 43055070 | 3-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.867 | 0 |
| 42868324 | 2-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.867 | 0 |
| 44816874 | Phenytoin Free [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.867 | 0 |
| 40761480 | fentaNYL+Norfentanyl [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.866 | 82,920 |
| 21490946 | Ethylmalonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 43533958 | fentaNYL [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.864 | 22,720 |
| 44816817 | PHENobarbital [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.864 | 0 |
| 21494222 | Theophylline free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3043115 | 3-Methylglutaconate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 0 |
| 3006476 | PHENobarbital Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.862 | 1,330 |
| 3002701 | Amdinocillin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.862 | 0 |
| 3041457 | Methylmalonylcarnitine (C4-DC) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.861 | 2,180 |
| 44786740 | Norolanzapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 3002551 | Phenytoin Free/Phenytoin.total in Serum or Plasma | LOINC | TRUE | % | 0.861 | 8,800 |
| 40768812 | fentaNYL+Norfentanyl [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.859 | 44,810 |
| 3018965 | Methylphenidate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.859 | 37,690 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.856 | 0 |
| 3032998 | Acylcarnitine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.856 | 0 |
| 37170738 | Phenytoin, free molar concentration in plasma | SNOMED | TRUE |  | 0.856 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 1616418 | Base excess standard in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.853 | 232,970 |
| 3022032 | Phenylalanine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.853 | 0 |
| 37161643 | Methylmalonate molar concentration in serum | SNOMED | TRUE |  | 0.852 | 0 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.851 | 9,400 |
| 40763846 | Methylphenidate [Presence] in Gastric fluid | LOINC | TRUE |  | 0.850 | 0 |
| 3051833 | Acylcarnitine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.848 | 0 |
| 648453 | Theophylline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.848 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3018759 | Base deficit in Venous cord blood | LOINC | TRUE | mmol/L | 0.847 | 3,880 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 43055507 | Theophylline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.845 | 0 |
| 3000294 | Amdinocillin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.844 | 1,030 |
| 3039555 | Phenytoin.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.841 | 0 |
| 3004959 | Base excess in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.841 | 378,200 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 2,510,070 |
| 3023586 | Amdinocillin [Susceptibility] by Disk diffusion (KB) | LOINC | TRUE |  | 0.839 | 0 |
| 3009072 | Theophylline [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.833 | 23,770 |
| 1091727 | Methylphenidate [Mass/volume] in Urine by LC/MS/MS | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3009403 | Ampicillin [Susceptibility] | LOINC | TRUE |  | 0.832 | 1,371,460 |
| 3012313 | Amdinocillin [Susceptibility] by Minimum lethal concentration (MLC) | LOINC | TRUE |  | 0.831 | 0 |
| 3011562 | Phosphoethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 6,980 |
| 3025195 | Pivampicillin [Susceptibility] | LOINC | TRUE |  | 0.830 | 0 |
| 1616880 | Base excess standard in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3023886 | Methylphenidate [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.829 | 0 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.828 | 0 |
| 3033954 | Theophylline [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.828 | 0 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.825 | 0 |
| 3020320 | Base excess in Cord blood by calculation | LOINC | TRUE | mmol/L | 0.824 | 86,050 |
| 43055554 | Base excess.100% oxygenated [Moles/volume] standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.824 | 0 |
| 3034838 | Amoxicillin [Susceptibility] | LOINC | TRUE |  | 0.823 | 58,660 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.822 | 3,540 |
| 3047112 | Acrylylcarnitine (C3:1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.819 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.818 | 0 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.817 | 584,490 |
| 3016091 | Mezlocillin [Susceptibility] | LOINC | TRUE |  | 0.816 | 9,350 |
| 3045500 | Acylcarnitine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.815 | 0 |
| 37170733 | Acylcarnitine molar concentration in plasma | SNOMED | TRUE |  | 0.815 | 0 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 275,340 |
| 3033811 | Base deficit in Arterial cord blood | LOINC | TRUE | mmol/L | 0.811 | 100,260 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.810 | 105,290 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.808 | 0 |
| 37474014 | 6-methylmercaptopurine molar concentration in red blood cell | SNOMED | FALSE |  | 0.808 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.807 | 0 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.806 | 1,050 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.806 | 0 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.801 | 25,185,360 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.801 | 10,660 |
| 37172591 | 6-Methylmercaptopurine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 3027241 | Phosphoethanolamine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.795 | 0 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.795 | 142,410 |
| 3044992 | 6-Methylmercaptopurine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.790 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.783 | 519,720 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.781 | 1,540 |
| 40757457 | Phosphoethanolamine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.781 | 0 |
| 37172766 | 6-Mercaptopurine molar concentration in red blood cells | SNOMED | TRUE |  | 0.780 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 3001574 | Phosphoethanolamine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.774 | 0 |
| 3042717 | Mercaptopurine [Presence] in Blood | LOINC | TRUE |  | 0.771 | 0 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.770 | 0 |
| 3044584 | Phosphoethanolamine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.770 | 0 |
| 3007796 | Mercaptopurine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.769 | 1,780 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.749 | 0 |
| 44812021 | Red blood cell 6-methylmercaptopurine measurement | SNOMED | TRUE |  | 0.748 | 0 |
| 3029161 | 6-Methylmercaptopurine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.748 | 14,820 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.745 | 591,100 |
| 44809313 | 6-methylmercaptopurine nucleotide measurement | SNOMED | TRUE |  | 0.743 | 0 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.740 | 0 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |
| 36660484 | Platelet and HLA glycoprotein antibody panel - Blood | LOINC | TRUE |  | 0.726 | 0 |
| 3044640 | Blood type and Crossmatch panel - Blood | LOINC | TRUE |  | 0.724 | 318,400 |
| 1002362 | Rh antigens and K Ag during infancy panel - Blood | LOINC | TRUE |  | 0.716 | 0 |
| 1469623 | Rh antigens C little c E little e panel - Red Blood Cells | LOINC | TRUE |  | 0.713 | 0 |
| 1002146 | Rh antigens and K Ag panel - Cord blood | LOINC | TRUE |  | 0.712 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5408 | -mesillinaami |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Amdinocillin [Susceptibility] |
| 5409 | b-6-metyyli-merkaptopuriini | pmol/02ml | pmol/02ml | 202 | 131 | 72% | name+unit+values | 0 | [85, 173, 268, 482, 941, 1240, 2010, 3750, 6140] |  |  |  |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 5410 | b-asyykar |  |  | 103 | 69 | 100% | name | 100 |  |  | N[16] |  | B -Asyylikarnitiini |  | Blood |  | Acylcarnitine [Moles/volume] in Blood |
| 5411 | b-be | mmol/l | mmol/l | 36182 | 9297 | 98% | name+unit+values | 1.76 | [-5.1, -3, -1.5, -0.4, 0.6, 1.6, 2.8, 4.4, 7.1] | AF[-3,3] AM[-3,3] MF[-3,3] MM[-3,3] | A[16908] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Blood |  | Base excess [Moles/volume] in Blood |
| 5412 | b-be |  |  | 657 | 509 | 2% | name | 100 |  | AF[-3,3] AM[-3,3] MM[-3,3] |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Blood |  | Base excess [Moles/volume] in Blood |
| 5413 | b-elinkim |  |  | 152 | 126 | 100% | name | 100 |  |  | N[107] |  |  |  | Blood |  |  |
| 5414 | b-fosfatidyylietanoli | umol/l | umol/l | 7580 | 4210 | 48% | name+unit+values | 0.07 | [0.06, 0.1, 0.15, 0.21, 0.29, 0.41, 0.6, 0.89, 1.48] | AF[0,0.3] AM[0,0.3] | N[2460];A[1749];H[1910] |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5415 | b-fosfatidyylietanoli |  |  | 8332 | 6260 | 52% | name+values | 90.59 | [0.08, 0.12, 0.19, 0.28, 0.39, 0.57, 0.79, 1.13, 1.86] | AF[0,0.3] AM[0,0.3] | N[4361];A[510];H[24] | ABOVE <1%, BELOW 84% |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5416 | b-fosfatidyylietanoli,verestä | umol/l | umol/l | 2216 | 1304 | 43% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.2, 0.28, 0.41, 0.57, 0.86, 1.42] | AF[,0.3] AM[0,0.3] | N[527];A[988];H[81] |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5417 | b-fosfatidyylietanoli,verestä |  |  | 2918 | 1979 | 57% | name | 98.25 |  | AF[0,0.3] AM[0,0.3] | N[801];A[55] | ABOVE <1%, BELOW 48% |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5418 | b-fosfatidyylietanolivita |  |  | 145 | 127 | 61% | name | 100 |  | AF[0,0.3] AM[0,0.3] |  |  |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5419 | desmetyyliklotsapiini | nmol/l | nmol/l | 1484 | 101 | 97% | name+unit+values | 0 | [350, 513, 643, 756, 879, 1030, 1168, 1368, 1692] |  | N[20] |  |  |  |  |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 5420 | e-fenoty |  |  | 5197 | 1528 | 100% | name | 100 |  |  | N[744] |  | E -Fenotyypitys |  | Erythrocyte |  | Red blood cell antigen panel - Blood |
| 5421 | e-fenotyypitys |  |  | 554 | 232 | 100% | name | 100 |  |  | N[28] |  |  |  | Erythrocyte |  | Red blood cell antigen panel - Blood |
| 5422 | fentanyyli |  |  | 710 | 88 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Fentanyl [Presence] in Urine |
| 5423 | fosfatidyylietanoli | umol/l | umol/l | 2589 | 1587 | 47% | name+unit+values | 0 | [0.05, 0.08, 0.13, 0.19, 0.26, 0.39, 0.56, 0.89, 1.53] | AF[0,0.3] AM[0,0.3] | N[1001];A[707];H[476] |  |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5424 | fosfatidyylietanoli |  |  | 2973 | 2191 | 53% | name+values | 95.9 | [0.07, 0.18, 0.3, 0.41, 0.59, 0.87, 1.13, 1.38, 1.76] | AF[0,0.3] AM[0,0.3] | N[1396];A[93];H[7] | ABOVE <1%, BELOW 85% |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5425 | fosfatidyylietanoli,verestä | umol/l | umol/l | 4935 | 3369 | 48% | name+unit+values | 0 | [0.06, 0.08, 0.11, 0.15, 0.21, 0.29, 0.42, 0.64, 1.13] | AF[,0.3] AM[,0.3] | N[2442];A[641];H[1240] |  |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5426 | fosfatidyylietanoli,verestä |  |  | 5412 | 4636 | 52% | name | 99.21 |  | AF[0,0.3] AM[,0.3] | N[2545];A[30] | ABOVE <1%, BELOW 23% |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5427 | fosfatidyylietanoli,veri | umol/l | umol/l | 480 | 251 | 51% | name+unit+values | 0 | [0.06, 0.1, 0.15, 0.2, 0.29, 0.41, 0.6, 0.91, 1.44] |  | A[220];H[12] |  |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5428 | fosfatidyylietanoli,veri |  |  | 453 | 302 | 49% | name | 94.04 |  |  | A[21] | BELOW 90% |  |  |  |  | Phosphatidylethanol [Moles/volume] in Blood |
| 5429 | mecillinam |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  | Amdinocillin [Susceptibility] |
| 5430 | mesillin |  |  | 709 | 356 | 100% | name | 100 |  |  |  |  |  |  |  |  | Amdinocillin [Susceptibility] |
| 5431 | metyylifenidaatti |  |  | 109 | 57 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  | Methylphenidate [Presence] in Urine |
| 5432 | s-desmetyyliklotsapiini | nmol/l | nmol/l | 2873 | 507 | 96% | name+unit+values | 0 | [262, 462, 582, 705, 837, 964, 1123, 1306, 1594] |  | N[12] |  |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 5433 | s-dmklots | nmol/l | nmol/l | 15797 | 1572 | 59% | name+unit+values | 0.18 | [356, 495, 612, 727, 850, 986, 1141, 1337, 1634] |  | N[661] |  | S -Desmetyyliklotsapiini |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 5434 | s-dmklots | umol/l | umol/l | 9715 | 1092 | 36% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.2, 1.5] |  | N[704] |  | S -Desmetyyliklotsapiini |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 5435 | s-dmklots |  |  | 1173 | 543 | 4% | name | 100 |  |  | N[27] | BELOW 33% | S -Desmetyyliklotsapiini |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 5436 | s-fenob | umol/l | umol/l | 232 | 27 | 90% | name+unit | 0 |  |  | A[29] |  | S -Fenobarbitaali |  | Serum |  | Phenobarbital [Moles/volume] in Serum or Plasma |
| 5437 | s-fenyt | umol/l | umol/l | 1456 | 452 | 82% | name+unit+values | 0.07 | [16, 26, 34, 39, 45, 50, 57, 65, 78] | AF[40,80] AM[40,80] | N[104];A[589];L[108];H[26] |  | S -Fenytoiini |  | Serum |  | Phenytoin [Moles/volume] in Serum or Plasma |
| 5438 | s-fenyt |  |  | 325 | 129 | 18% | name | 70.77 |  | AF[40,80] | A[161];L[23] | BELOW 27% | S -Fenytoiini |  | Serum |  | Phenytoin [Moles/volume] in Serum or Plasma |
| 5439 | s-fenytv | umol/l | umol/l | 245 | 109 | 63% | name+unit+values | 0 | [3.1, 3.6, 4.2, 4.7, 5.2, 5.9, 6.9, 8.1, 9.4] |  | N[40];A[33] |  | S -Fenytoiini, vapaa |  | Serum |  | Phenytoin.free [Moles/volume] in Serum or Plasma |
| 5440 | s-fenytv |  |  | 141 | 61 | 37% | name | 79.43 |  |  | N[38];A[33] | BELOW 78% | S -Fenytoiini, vapaa |  | Serum |  | Phenytoin.free [Moles/volume] in Serum or Plasma |
| 5441 | s-fenyylialaniini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.054, 0.059, 0.062, 0.065, 0.068, 0.07, 0.074, 0.078, 0.088] | AF[0.04,0.09] AM[0.04,0.09] | N[237];H[30] |  |  |  | Serum |  | Phenylalanine [Moles/volume] in Serum or Plasma |
| 5442 | s-gliadie | u/ml | u/ml | 579 | 538 | 83% | name+unit+values | 0.35 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.07, 0.26] |  | N[287];A[18];H[29] |  |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 5443 | s-gliadie |  |  | 118 | 117 | 17% | name+values | 6.78 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 5444 | s-keliakia |  |  | 224 | 218 | 100% | name | 100 |  |  | N[149] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 5445 | s-metmal | nmol/l | nmol/l | 212 | 191 | 72% | name+unit+values | 0 | [129, 152, 174, 196, 212, 246, 280, 356, 608] | AF[50,300] AM[50,300] | N[46];A[36];H[23] |  | S -Metyylimalonaatti |  | Serum |  | Methylmalonate [Moles/volume] in Serum or Plasma |
| 5446 | s-mtx | umol/l | umol/l | 4974 | 528 | 88% | name+unit+values | 0.72 | [0.09, 0.12, 0.16, 0.24, 0.4, 0.72, 1.13, 2, 6.8] |  | N[846];A[26] |  | S -Metotreksaatti |  | Serum |  | Methotrexate [Moles/volume] in Serum or Plasma |
| 5447 | s-mtx |  |  | 684 | 241 | 12% | name | 82.46 |  |  | N[12] | BELOW 53% | S -Metotreksaatti |  | Serum |  | Methotrexate [Moles/volume] in Serum or Plasma |
| 5448 | s-teofy | umol/l | umol/l | 621 | 346 | 77% | name+unit+values | 0 | [20, 28, 34, 40, 45, 52, 58, 69, 84] | AF[25,100] AM[25,100] | N[96];A[200];L[30];H[6] |  | S -Teofylliini |  | Serum |  | Theophylline [Moles/volume] in Serum or Plasma |
| 5449 | s-teofy |  |  | 179 | 136 | 22% | name+values | 26.82 | [12, 22, 32, 39, 43, 48, 52, 67, 87] | AF[50,100] AM[55,110] | A[96];L[28] | BELOW 21% | S -Teofylliini |  | Serum |  | Theophylline [Moles/volume] in Serum or Plasma |
| 5450 | ua-be |  | mmol/l | 329 | 319 | 73% | name+unit+values | 2.74 | [-8.1, -6.7, -5.7, -4.6, -3.7, -2.8, -2.2, -1.6, -0.9] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Umbilical artery blood |  | Base excess [Moles/volume] in Cord arterial blood |
| 5451 | ua-be | mmol/l | mmol/l | 120 | 119 | 27% | name+unit+values | 0 | [-8.5, -5.7, -4.3, -3, -1.6, -0.5, 0.2, 0.5, 1.5] |  | N[62] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Umbilical artery blood |  | Base excess [Moles/volume] in Cord arterial blood |
| 5452 | uv-be |  |  | 125 | 118 | 76% | name+values | 4 | [-7.8, -6.4, -4.8, -3.9, -3.4, -3, -2.3, -1.5, -1] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Umbilical venous blood |  | Base excess [Moles/volume] in Cord venous blood |
| 5453 | zb-be | mmol/l | mmol/l | 4875 | 687 | 88% | name+unit+values | 0 | [-4.1, -2.6, -1.6, -0.8, -0.1, 0.8, 1.7, 2.9, 4.9] | AF[-2.5,2.5] AM[-2.5,2.5] | A[1795] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Central blood |  | Base excess [Moles/volume] in Venous blood |
| 5454 | zb-be |  |  | 695 | 120 | 12% | name | 100 |  |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Central blood |  | Base excess [Moles/volume] in Venous blood |

