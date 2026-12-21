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
Here is group 38.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 14,130 |
| 3002224 | Coxsackievirus B IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3021070 | Enterovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 8,580 |
| 40759843 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.978 | 8,210 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.975 | 6,461,530 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.975 | 0 |
| 3001120 | Coxsackievirus B IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.974 | 0 |
| 43533928 | HIV 1+2 IgG Ab [Presence] in Blood by Rapid immunoassay | LOINC | TRUE |  | 0.972 | 0 |
| 3016294 | Coxsackievirus A IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 0 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.969 | 0 |
| 3039965 | Coxsackievirus B IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 0 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.965 | 1,444,800 |
| 3005666 | Schistosoma sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.963 | 117,310 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.962 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.962 | 1,116,270 |
| 3026215 | Coxsackievirus B Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 21492993 | HIV 1+2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.959 | 22,120 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 3008914 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 138,580 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.953 | 0 |
| 3019633 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.952 | 1,523,910 |
| 3027537 | Coxsackievirus B IgG Ab [Units/volume] in Serum by Neutralization test | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 3000925 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.952 | 4,490 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.951 | 2,500 |
| 42868497 | Enterovirus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.950 | 0 |
| 3015154 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 166,710 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 0 |
| 3019371 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.949 | 2,570 |
| 1469607 | Coxsackievirus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.U/L | 0.949 | 0 |
| 3005307 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 1,454,760 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.948 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.946 | 1,447,250 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 20,000 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 100,380 |
| 3025919 | Coxsackievirus B1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3040263 | Coxsackievirus B IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.943 | 2,920 |
| 3032965 | HIV 1+2 Ab [Presence] in Specimen by Rapid immunoassay | LOINC | TRUE |  | 0.941 | 44,780 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 3008238 | Coxsackievirus A IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 40771495 | HIV 1 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.939 | 31,490 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.938 | 0 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 676,320 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.937 | 3,270 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.936 | 14,630 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 2,510 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.933 | 9,600 |
| 3005228 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.933 | 16,270 |
| 36303722 | Certolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.933 | 0 |
| 3006278 | Deoxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.932 | 81,480 |
| 3017675 | HIV 1 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.932 | 274,610 |
| 3002398 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 16,210 |
| 43533927 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Rapid immunoassay | LOINC | TRUE |  | 0.931 | 0 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 20,970 |
| 3022594 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 20,770 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.931 | 0 |
| 3007998 | Deoxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.930 | 0 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.929 | 0 |
| 42868498 | Enterovirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 0 |
| 3004839 | Deoxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.928 | 555,650 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.926 | 6,811,540 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.925 | 69,100 |
| 646337 | Coxsackievirus B IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.925 | 0 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3008062 | Schistosoma sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.924 | 0 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.922 | 1,540 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.918 | 0 |
| 42868499 | Enterovirus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 42868350 | 3-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.917 | 0 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.914 | 1,220 |
| 3030101 | HIV 1 Ab [Presence] in Specimen by Rapid immunoassay | LOINC | TRUE |  | 0.914 | 8,700 |
| 3027392 | Schistosoma mansoni Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 0 |
| 3003985 | Beta hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.913 | 208,010 |
| 3051553 | Smith extractable nuclear B Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.912 | 0 |
| 3051565 | Smith extractable nuclear D Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3003055 | Smith extractable nuclear Ab [Presence] in Serum by Counterimmunoelectrophoresis (CIE) | LOINC | TRUE |  | 0.909 | 0 |
| 3016122 | Echovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.908 | 0 |
| 40761874 | Coxsackievirus B IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 3037935 | HIV 1+2 Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 36303881 | Smith extractable nuclear D Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.905 | 0 |
| 40761884 | Coxsackievirus B IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.904 | 0 |
| 21493867 | HIV 2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 31,440 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3031659 | Enterovirus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.903 | 0 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3965349 | Certolizumab Ab [Mass/volume] in Serum or Plasma by SPR | LOINC | TRUE | ug/L | 0.902 | 0 |
| 3014906 | Schistosoma sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 3011553 | Schistosoma sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.899 | 0 |
| 3036274 | Echovirus 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.897 | 0 |
| 42868500 | Enterovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.896 | 0 |
| 648625 | Coxsackievirus B IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3001460 | Echovirus 30 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.891 | 0 |
| 42868501 | Coxsackievirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.891 | 0 |
| 3035588 | Schistosoma sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 0 |
| 3020638 | Echovirus 3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.890 | 0 |
| 37161076 | Golimumab mass concentration in serum | SNOMED | TRUE |  | 0.889 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 21491052 | 3,4-Dihydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3015946 | Coxsackievirus B3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 3009912 | Coxsackievirus B1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 0 |
| 3010449 | Coxsackievirus B2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 0 |
| 645481 | Schistosoma sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.884 | 0 |
| 3045232 | Coxsackievirus B Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.883 | 0 |
| 3036911 | Echovirus 4 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.883 | 0 |
| 3009475 | Histone H2a+H2b Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 1,180 |
| 42869591 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE |  | 0.882 | 12,030 |
| 42869593 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.882 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.881 | 27,120 |
| 3015037 | Echovirus 9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.881 | 0 |
| 36304315 | Certolizumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 0 |
| 42869594 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.880 | 5,200 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3032642 | Schistosoma sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.880 | 0 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.879 | 0 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.872 | 4,530 |
| 3032654 | Enterovirus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 0 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 2,490 |
| 42868348 | 3-Hydroxyglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.870 | 0 |
| 40766262 | Jo-1 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.870 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3005808 | Schistosoma japonicum Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 3007647 | Enterovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 42868340 | Alpha hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 1617410 | Deoxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.865 | 0 |
| 3022023 | Deoxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.864 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3965153 | 2-Ketobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.861 | 0 |
| 42868344 | 2-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42870624 | 2-methyl-3-hydroxybutyrate (C5-OH) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.856 | 0 |
| 3036242 | Adenovirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 0 |
| 3017897 | Schistosoma sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 0 |
| 645787 | Guselkumab [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.853 | 0 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 3042324 | Beta hydroxybutyrate + Gamma aminobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.852 | 0 |
| 3018747 | Beta hydroxybutyrate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.852 | 132,520 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 40765995 | Histone Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.850 | 0 |
| 37172360 | Enterovirus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.849 | 0 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.848 | 328,480 |
| 3042175 | Mumps virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.847 | 0 |
| 3002222 | Hepatitis E virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 5,580 |
| 37172310 | Enterovirus IgM antibody in CSF qualitative result | SNOMED | TRUE |  | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3000173 | Oxyhemoglobin/Hemoglobin.total (8 hour minimum) in Arterial blood | LOINC | TRUE |  | 0.844 | 0 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.842 | 4,826,990 |
| 3030887 | Echovirus 7 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.841 | 0 |
| 42869592 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.840 | 0 |
| 3030878 | Echovirus 4 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.840 | 0 |
| 3014510 | Echovirus+Coxsackievirus IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 0 |
| 3017219 | Rubella virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.839 | 0 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.839 | 0 |
| 3041426 | Ketones [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.838 | 15,450 |
| 3025543 | Methemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.837 | 4,740 |
| 3033996 | Cytomegalovirus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.837 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 2,360 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.835 | 0 |
| 648461 | Schistosoma sp IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.834 | 0 |
| 3038170 | Oxyhemoglobin/Hemoglobin.total (8 hour maximum) in Arterial blood | LOINC | TRUE |  | 0.832 | 110,050 |
| 44817196 | Complement lectin pathway actual/normal in Serum by Immunoassay | LOINC | TRUE | % | 0.829 | 0 |
| 3011689 | Deoxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.829 | 336,840 |
| 3028166 | Beta hydroxybutyrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.828 | 6,080 |
| 3021349 | Rotavirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 0 |
| 42869609 | Deoxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.827 | 0 |
| 3006217 | Methemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.826 | 4,375,210 |
| 648132 | Enterovirus RNA [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.825 | 0 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.823 | 0 |
| 3024889 | Methemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.821 | 331,590 |
| 44787074 | Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.819 | 0 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.815 | 58,060 |
| 42869595 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.814 | 149,840 |
| 3014083 | Enterovirus RNA [Presence] in Cerebral spinal fluid by Probe | LOINC | TRUE |  | 0.813 | 0 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.809 | 0 |
| 3026788 | Beta hydroxybutyrate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.807 | 0 |
| 4020554 | Oxyhemoglobin, total measurement | SNOMED | TRUE |  | 0.806 | 1,080 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.805 | 2,400 |
| 3017157 | Echovirus 4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 0 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.794 | 0 |
| 44817193 | Complement activity panel - Serum or Plasma | LOINC | TRUE |  | 0.751 | 0 |
| 37174451 | Alternative (AP100) complement pathway haemolytic activity percent in serum | SNOMED | TRUE |  | 0.742 | 0 |
| 3013761 | Complement Activity Cell Surface Induced [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.729 | 0 |
| 3030970 | Complement C1s actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.720 | 0 |
| 37173177 | CH100 (100% haemolytic complement) alternative pathway in serum | SNOMED | TRUE |  | 0.708 | 0 |
| 40761563 | Complement functional activity [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.705 | 0 |
| 37165215 | CH100 (100% haemolytic complement) classical pathway in serum | SNOMED | TRUE |  | 0.703 | 0 |
| 645411 | Complement C2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.698 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1753 | ab-o2hb | % | % | 1876 | 624 | 96% | name+unit+values | 3.36 | [88.5, 90.9, 92.3, 93.3, 94, 94.7, 95.5, 96.1, 96.8] | AM[95,100] | A[1151] |  |  |  | Arterial blood |  | Oxyhemoglobin/Hemoglobin.total in Arterial blood |
| 1754 | adalimumabi | mg/l | mg/l | 247 | 172 | 86% | name+unit+values | 0 | [4.06, 5.95, 7.34, 8.72, 10.3, 11.6, 12.7, 14.2, 16.1] |  |  |  |  |  |  |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 1755 | b-ohbutm | mmol/l | mmol/l | 431 | 183 | 81% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.5, 0.9, 1.7, 2.9, 4.5] |  | N[24];A[218];H[53] |  |  |  | Blood |  | 3-hydroxybutyrate [Moles/volume] in Blood |
| 1756 | c-solubl |  |  | 1121 | 867 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1757 | cb-o2hb | % | % | 8903 | 4951 | 99% | name+unit+values | 2.22 | [82.6, 86.5, 88.6, 90.1, 91.1, 92.1, 93.1, 94, 95.1] |  |  |  |  |  | Capillary blood |  | Oxyhemoglobin/Hemoglobin.total in Capillary blood |
| 1758 | cp-ohbutlb | mmol/l | mmol/l | 245 | 144 | 100% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.6, 1, 1.9, 3.2] |  | A[124] |  |  |  |  |  | 3-hydroxybutyrate [Moles/volume] in Serum or Plasma |
| 1759 | hoihb |  |  | 410 | 341 | 99% | name+values | 0 | [91, 104, 113, 119, 124, 130, 136, 143, 150] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1760 | infliksimabi | mg/l | mg/l | 235 | 151 | 68% | name+unit+values | 0 | [3.12, 5.33, 6.93, 8.52, 10.1, 11.3, 13.2, 14.2, 17.3] |  |  |  |  |  |  |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1761 | infliksimabi |  |  | 112 | 94 | 32% | name | 100 |  |  |  |  |  |  |  |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1762 | li-evirab |  |  | 140 | 130 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Enterovirus Ab in Cerebral spinal fluid |
| 1763 | li-evirabm |  |  | 313 | 283 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Cerebrospinal fluid |  | Enterovirus IgM Ab [Presence] in Cerebral spinal fluid |
| 1764 | päivhivab |  |  | 126 | 122 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | HIV 1+2 Ab [Presence] in Serum or Plasma |
| 1765 | s-adali | mg/l | mg/l | 1299 | 800 | 68% | name+unit+values | 0.31 | [4.32, 6.32, 8, 9.28, 10.6, 12, 13.4, 15, 17.9] |  | N[40];A[108];H[10] |  | S -Adalimumabi |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 1766 | s-adali |  |  | 615 | 360 | 32% | name+values | 18.54 | [3.3, 5.12, 6.9, 8.24, 9.36, 11.04, 13.2, 15.04, 17.84] |  |  | ABOVE 7%, BELOW 7% | S -Adalimumabi |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 1767 | s-ch100mbl | % | % | 143 | 135 | 95% | name+unit+values | 0 | [1, 5, 28, 50, 83, 103, 117, 125, 145] |  |  |  |  |  | Serum |  | Complement lectin pathway [Relative activity] in Serum |
| 1768 | s-cobuabg |  |  | 159 | 153 | 100% | name | 93.71 |  |  | N[92] | BELOW 93% |  |  | Serum |  | Coxsackievirus B IgG Ab [Units/volume] in Serum |
| 1769 | s-cobuabm |  |  | 163 | 153 | 100% | name | 100 |  |  | N[95] |  |  |  | Serum |  | Coxsackievirus B IgM Ab in Serum |
| 1770 | s-evirab |  |  | 156 | 150 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Enterovirus Ab in Serum |
| 1771 | s-evirabm |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 88% |  |  | Serum |  | Enterovirus IgM Ab [Presence] in Serum |
| 1772 | s-evircf | titre | titre | 416 | 360 | 39% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 16, 32] |  | N[7] |  |  |  | Serum |  | Enterovirus Ab [Titer] in Serum by Complement fixation |
| 1773 | s-evircf |  |  | 644 | 562 | 61% | name | 95.81 |  |  | N[31] | BELOW 91% |  |  | Serum |  | Enterovirus Ab [Titer] in Serum by Complement fixation |
| 1774 | s-golim | mg/l | mg/l | 821 | 466 | 84% | name+unit+values | 0.12 | [0.5, 0.9, 1.1, 1.4, 1.7, 2, 2.4, 3, 4.2] |  | N[121];A[54] |  | S -Golimumabi |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 1775 | s-golim |  |  | 156 | 119 | 16% | name+values | 27.56 | [0.5, 0.8, 0.9, 1.1, 1.4, 1.6, 2.3, 2.8, 3.8] |  | A[22] | BELOW 19% | S -Golimumabi |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 1776 | s-golimumabi | mg/l | mg/l | 133 | 94 | 86% | name+unit+values | 0 | [0.4, 0.7, 1.1, 1.5, 1.8, 2.3, 2.8, 3.4, 4.9] |  | N[21];A[19] |  |  |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 1777 | s-hisabbl |  |  | 4581 | 3899 | 100% | name | 100 |  |  | N[1999] | POS 5%, NEG 94% |  |  | Serum |  | Histone Ab [Presence] in Serum by Immunoblot |
| 1778 | s-infli | mg/l | mg/l | 4753 | 1454 | 74% | name+unit+values | 0.08 | [2.4, 4.3, 5.88, 7.39, 9, 10.92, 12.84, 15.48, 20.6] |  | N[1365] |  | S -Infliksimabi |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1779 | s-infli |  |  | 1532 | 694 | 24% | name+values | 34.79 | [2, 3.6, 5.04, 6.2, 7.68, 8.88, 10.92, 13.92, 18] |  | N[113] | ABOVE 17%, BELOW 11% | S -Infliksimabi |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1780 | s-jo1abbl |  |  | 4637 | 3953 | 100% | name | 100 |  |  | N[2001] | POS <1%, NEG 99% |  |  | Serum |  | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1781 | s-schiaab | od | od | 215 | 200 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[76] |  |  |  | Serum |  | Schistosoma sp adult Ab [Units/volume] in Serum |
| 1782 | s-schimab | od | od | 216 | 201 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[75];A[10] |  |  |  | Serum |  | Schistosoma sp soluble egg Ab [Units/volume] in Serum |
| 1783 | s-serto | mg/l | mg/l | 115 | 97 | 91% | name+unit+values | 0 | [9.5, 18, 23, 26, 28, 30, 35, 38, 53] |  | N[24] |  | S -Sertolitsumabipegoli |  | Serum |  | Certolizumab pegol [Mass/volume] in Serum or Plasma |
| 1784 | s-smabbl |  |  | 4587 | 3905 | 100% | name | 100 |  |  | N[2001];A[7] | POS 2%, NEG 97% |  |  | Serum |  | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1785 | s-ssaabbl |  |  | 4637 | 3953 | 100% | name | 100 |  |  | N[2001];A[14] | POS 9%, NEG 91% |  |  | Serum |  | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1786 | s-ssbabbl |  |  | 4644 | 3959 | 100% | name | 99.85 |  |  | N[2001];A[12] | POS 3%, NEG 96% |  |  | Serum |  | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1787 | s-vedol | mg/l | mg/l | 1630 | 571 | 88% | name+unit+values | 0 | [11, 14, 18, 21, 24, 28, 32, 37, 44] |  | N[552] |  | S -Vedolitsumabi |  | Serum |  | Vedolizumab [Mass/volume] in Serum or Plasma |
| 1788 | s-vedol |  |  | 223 | 122 | 12% | name+values | 13 | [5.8, 9.1, 13, 17, 21, 26, 29, 33, 39] |  | N[172] | BELOW 4% | S -Vedolitsumabi |  | Serum |  | Vedolizumab [Mass/volume] in Serum or Plasma |
| 1789 | vb-o2hb | % | % | 802 | 114 | 97% | name+unit+values | 2.99 | [54.6, 58.8, 61.4, 64.4, 67.3, 69.6, 71.5, 74.9, 79.4] |  | A[395] |  |  |  | Venous blood |  | Oxyhemoglobin/Hemoglobin.total in Venous blood |
| 1790 | vt-phivab |  |  | 516 | 499 | 100% | name | 100 |  |  |  |  |  |  | Point-of-care test |  | HIV 1+2 Ab [Presence] in Blood by Rapid immunoassay |

