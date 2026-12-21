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
Here is group 147.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3038205 | Alternaria alternata IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 576,050 |
| 3003531 | Amoxicillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 2,900 |
| 3018688 | Ampicillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 6,920 |
| 3026029 | Penicillin V IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 74,360 |
| 3037297 | Penicillin G IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 99,370 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 510,120 |
| 3011897 | Casein IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 41,530 |
| 3004141 | Fusarium moniliforme IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 271,060 |
| 3020655 | Honey bee IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,330 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 42,290 |
| 3025103 | Yellow Jacket IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,270 |
| 3019805 | Aspergillus fumigatus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,010 |
| 3006062 | Alternaria sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.965 | 19,250 |
| 3004455 | Honey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 2,550 |
| 3022917 | Fusarium moniliforme IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.961 | 0 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 3027850 | Alternaria alternata IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 5,220 |
| 3003145 | Aspergillus sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.958 | 2,990 |
| 3010065 | Yellow Jacket IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 0 |
| 3031544 | Aspergillus fumigatus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 3042351 | Yellow Jacket IgE Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.954 | 0 |
| 646619 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.953 | 0 |
| 3015554 | Penicillium notatum IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.953 | 4,620 |
| 646846 | Alternaria alternata IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.953 | 0 |
| 40760119 | Yellow Jacket IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 3009841 | Latex IgE Ab [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.951 | 0 |
| 646626 | Honey bee IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.950 | 0 |
| 3013004 | Penicillium sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 0 |
| 3005272 | Casein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3044896 | Ampicillin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3000885 | Alternaria alternata IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3017242 | Casein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 493,640 |
| 1989117 | Penicillium frequentans IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.943 | 0 |
| 3028187 | Honey bee IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 0 |
| 3002425 | Aspergillus fumigatus IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3004312 | Aspergillus nidulans IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,340 |
| 3027790 | Aspergillus fumigatus+Aspergillus niger IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 0 |
| 3036271 | Casein IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3019622 | Aspergillus fumigatus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 1,490 |
| 1617600 | Aspergillus repens IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 0 |
| 40765896 | Penicillium brevicompactum IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.936 | 1,250 |
| 44816697 | Penicillium sp IgG Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.935 | 0 |
| 40759476 | Penicillium notatum IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.935 | 0 |
| 3019411 | Honey bee IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 3024082 | Ampicillin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 40760548 | Muscle specific receptor tyrosine kinase Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 3,880 |
| 3040699 | Yellow Jacket IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 3026472 | Alternaria sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 0 |
| 648334 | Honey Bee venom IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.917 | 0 |
| 3023169 | Fusarium oxysporum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 2,040 |
| 3034266 | Fusarium moniliforme IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.917 | 0 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 229,430 |
| 3039715 | Penicillium sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 3035997 | Alternaria alternata IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 5,200 |
| 40761868 | Alternaria alternata recombinant (rAlt a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 3000495 | Fusarium solani IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 3041324 | Fusarium moniliforme IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 3011228 | Bumble Bee IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 2,740 |
| 3015575 | Latex IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 0 |
| 3039530 | Alternaria alternata IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.910 | 0 |
| 40759555 | Yellow Jacket IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.907 | 0 |
| 645377 | Casein IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.906 | 0 |
| 3040405 | Yellow Jacket IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.905 | 0 |
| 3017226 | Fusarium culmorum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 40767677 | Alternaria alternata recombinant (rAlt a) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3015666 | Penicillium notatum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 1,920 |
| 40766206 | Soybean recombinant (rGly m) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3005554 | Honey IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 280,480 |
| 3023626 | Latex Bencard IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 0 |
| 3001056 | Sweat Bee IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.902 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 0 |
| 40764002 | Casein IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3041276 | Muscle specific receptor tyrosine kinase Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.896 | 3,130 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 1,000 |
| 3039829 | Penicillin V IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.895 | 0 |
| 1616603 | Bacampicillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3043963 | Honey bee IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.893 | 0 |
| 649322 | Yellow Jacket IgG4 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 1988465 | Penicillin V IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.892 | 0 |
| 3030131 | Penicillin G IgG Ab [Mass/volume] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 1617577 | Oxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 0 |
| 3023822 | Latex glove extract IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 0 |
| 3038357 | Casein IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 12,210 |
| 3031955 | Amoxicillin IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.889 | 0 |
| 645498 | Muscle specific receptor tyrosine kinase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.888 | 0 |
| 3013101 | Penicillium notatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 463,240 |
| 40766106 | Fusarium roseum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 40759328 | Casein IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.886 | 1,140 |
| 1989144 | Penicillin V IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.882 | 0 |
| 3031836 | Ampicillin IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.882 | 0 |
| 3000279 | Paper IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 0 |
| 1988575 | Penicillin G IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.879 | 0 |
| 40759866 | Azithromycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 3050765 | Latex IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.878 | 0 |
| 40759815 | Cloxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 0 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 6,330 |
| 40765895 | Paecilomyces sp IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.872 | 0 |
| 3021899 | Fusarium culmorum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 0 |
| 3003679 | Fusarium solani IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 1617393 | Azlocillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 0 |
| 1988231 | Amoxicillin IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3039955 | Muscle specific receptor tyrosine kinase Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.865 | 2,850 |
| 40764032 | Soybean IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.862 | 0 |
| 1988570 | Amoxicillin IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.862 | 0 |
| 3026868 | Penicillium brevicompactum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 3018411 | Mung Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 40759511 | Soybean IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.856 | 0 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 0 |
| 40758043 | Gentamicin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 0 |
| 3014033 | Yellow Hornet IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 10,920 |
| 3014559 | European Hornet IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 40766263 | Muscle specific receptor tyrosine kinase IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.827 | 0 |
| 36660504 | Muscle specific receptor tyrosine kinase IgG Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.815 | 0 |
| 3049325 | Muscle specific receptor tyrosine kinase Ab [Presence] in Serum | LOINC | TRUE |  | 0.814 | 71,380 |
| 3005987 | Muscle sarcolemma Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.779 | 6,400 |
| 3018274 | Striated muscle Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.766 | 0 |
| 646015 | Muscle sarcolemma Ab [Measurement] in Serum | LOINC | FALSE |  | 0.735 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6662 | s-altalte |  |  | 115 | 113 | 76% | name | 100 |  | AF[0,0.35] AM[,0.35] | N[62] | BELOW 54% | S -Alternaria alternata (m6), IgE-vasta-aineet |  | Serum |  | Alternaria alternata IgE Ab [Units/volume] in Serum |
| 6663 | s-amokse | u/ml | u/ml | 220 | 217 | 71% | name+unit+values | 2.73 | [0.01, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.08, 0.15] |  | N[103] |  | S -Amoksisilliini (c6), IgE-vasta-aineet |  | Serum |  | Amoxicillin IgE Ab [Units/volume] in Serum |
| 6664 | s-ampise | u/ml | u/ml | 133 | 131 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.09] |  | N[77] |  | S -Ampisilliini (c5), IgE-vasta-aineet |  | Serum |  | Ampicillin IgE Ab [Units/volume] in Serum |
| 6665 | s-ampmyre | u/ml | u/ml | 389 | 350 | 79% | name+unit+values | 2.06 | [0.01, 0.01, 0.03, 0.08, 0.28, 0.64, 1.4, 3.18, 9.11] | AF[,0.35] AM[,0.35] | N[84];A[109];H[65] |  | S -Ampiaisen myrkky (i3), IgE-vasta-aineet |  | Serum |  | Yellow jacket IgE Ab [Units/volume] in Serum |
| 6666 | s-ampmyre |  |  | 101 | 98 | 21% | name | 59.41 |  | AF[,0.35] | N[13];A[15];H[12] | ABOVE 7%, BELOW 39% | S -Ampiaisen myrkky (i3), IgE-vasta-aineet |  | Serum |  | Yellow jacket IgE Ab [Units/volume] in Serum |
| 6667 | s-aspfume | u/ml | u/ml | 2990 | 2107 | 66% | name+unit+values | 13.11 | [0, 0.01, 0.02, 0.03, 0.05, 0.16, 0.53, 1.69, 7.03] | AF[,0.35] AM[,0.35] | N[552];A[630];H[204] |  | S -Aspergillus fumigatus (m3), IgE-vasta-aineet |  | Serum |  | Aspergillus fumigatus IgE Ab [Units/volume] in Serum |
| 6668 | s-aspfume |  |  | 1514 | 1380 | 34% | name+values | 89.83 | [0, 0, 0, 0.02, 0.04, 0.18, 0.54, 1.46, 13.9] | AF[,0.35] AM[,0.35] | N[258];A[56];H[17] | BELOW 80% | S -Aspergillus fumigatus (m3), IgE-vasta-aineet |  | Serum |  | Aspergillus fumigatus IgE Ab [Units/volume] in Serum |
| 6669 | s-fusmone | u/ml | u/ml | 104 | 104 | 54% | name+unit+values | 0 | [0, 0, 0.01, 0.01, 0.01, 0.01, 0.01, 0.02, 0.04] |  | N[9] |  | S -Fusarium moniliforme (F. proliferatum, m9), IgE-vasta-aineet |  | Serum |  | Fusarium moniliforme IgE Ab [Units/volume] in Serum |
| 6670 | s-gpene | u/ml | u/ml | 206 | 202 | 68% | name+unit+values | 4.85 | [0, 0, 0, 0, 0, 0, 0.01, 0.02, 0.05] |  | N[94];A[6] |  | S -G Penisilliini (c1), IgE-vasta-aineet |  | Serum |  | Penicillin G IgE Ab [Units/volume] in Serum |
| 6671 | s-gpenige |  |  | 149 | 142 | 71% | name | 100 |  |  | N[28] |  | S -Penisilliini G, IgE-vasta-aineet |  | Serum |  | Penicillin G IgE Ab [Units/volume] in Serum |
| 6672 | s-latekse | u/ml | u/ml | 254 | 250 | 57% | name+unit+values | 4.33 | [0, 0, 0, 0.01, 0.01, 0.02, 0.03, 0.04, 0.14] |  | N[95];A[7] |  | S -Lateksi (luonnonkumi, k82), IgE-vasta-aineet |  | Serum |  | Latex IgE Ab [Units/volume] in Serum |
| 6673 | s-latekse |  |  | 183 | 162 | 41% | name | 96.17 |  |  | N[22] | BELOW 93% | S -Lateksi (luonnonkumi, k82), IgE-vasta-aineet |  | Serum |  | Latex IgE Ab [Units/volume] in Serum |
| 6674 | s-mehmyre | u/ml | u/ml | 317 | 300 | 77% | name+unit+values | 3.15 | [0, 0.01, 0.01, 0.02, 0.02, 0.03, 0.06, 0.19, 1.1] | AF[,0.35] | N[92];A[31];H[18] |  | S -Mehiläisen myrkky (i1), IgE-vasta-aineet |  | Serum |  | Honey bee IgE Ab [Units/volume] in Serum |
| 6675 | s-muskab |  |  | 874 | 840 | 92% | name | 96.45 |  |  | N[316] | BELOW 96% | S -Lihasspesifinen tyrosiinikinaasi, vasta-aineet |  | Serum |  | Muscle specific tyrosine kinase Ab [Units/volume] in Serum |
| 6676 | s-nglym5e | u/ml | u/ml | 344 | 306 | 68% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.02, 0.04, 0.1, 0.36, 1.77] |  | N[113];A[29];H[40] |  | S -Soijapapu, natiivi (nGly m 5, f431), IgE vasta-aineet |  | Serum |  | Soybean nGly m 5 IgE Ab [Units/volume] in Serum |
| 6677 | s-nglym5e |  |  | 159 | 158 | 32% | name | 72.33 |  |  | N[35] | BELOW 65% | S -Soijapapu, natiivi (nGly m 5, f431), IgE vasta-aineet |  | Serum |  | Soybean nGly m 5 IgE Ab [Units/volume] in Serum |
| 6678 | s-nglym6e | u/ml | u/ml | 352 | 315 | 70% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.02, 0.05, 0.13, 0.34, 1.9] |  | N[109];A[27];H[41] |  | S -Soijapapu, natiivi (nGly m 6, f432), IgE vasta-aineet |  | Serum |  | Soybean nGly m 6 IgE Ab [Units/volume] in Serum |
| 6679 | s-nglym6e |  |  | 151 | 150 | 30% | name | 73.51 |  |  | N[35] | BELOW 66% | S -Soijapapu, natiivi (nGly m 6, f432), IgE vasta-aineet |  | Serum |  | Soybean nGly m 6 IgE Ab [Units/volume] in Serum |
| 6680 | s-nkaseie | u/ml | u/ml | 206 | 157 | 64% | name+unit+values | 0.49 | [0.01, 0.02, 0.05, 0.15, 0.23, 0.49, 0.78, 3.92, 21] |  | N[103];A[8];H[80] |  | S -Kaseiini, natiivi (f78, nBos d 8), IgE vasta-aineet |  | Serum |  | Casein IgE Ab [Units/volume] in Serum |
| 6681 | s-nkaseie |  |  | 115 | 114 | 36% | name | 100 |  |  | N[108] | BELOW 73% | S -Kaseiini, natiivi (f78, nBos d 8), IgE vasta-aineet |  | Serum |  | Casein IgE Ab [Units/volume] in Serum |
| 6682 | s-pensppg | mg/l | mg/l | 121 | 118 | 64% | name+unit+values | 2.48 | [3.4, 6.3, 8.3, 10.4, 15.1, 17.7, 23.3, 37.4, 67.4] |  | N[9] |  | S -Penicillium spp. (Gm27), IgG-vasta-aineet |  | Serum |  | Penicillium sp IgG Ab [Mass/volume] in Serum |
| 6683 | s-vpene | u/ml | u/ml | 219 | 216 | 68% | name+unit+values | 2.74 | [0, 0.01, 0.01, 0.02, 0.02, 0.03, 0.05, 0.08, 0.18] |  | N[96];A[11] |  | S -V Penisilliini (c2), IgE-vasta-aineet |  | Serum |  | Penicillin V IgE Ab [Units/volume] in Serum |
| 6684 | s-vpene |  |  | 102 | 86 | 32% | name | 100 |  |  |  | BELOW 83% | S -V Penisilliini (c2), IgE-vasta-aineet |  | Serum |  | Penicillin V IgE Ab [Units/volume] in Serum |
| 6685 | s-vpenige |  |  | 152 | 146 | 66% | name | 100 |  |  | N[28] |  | S -Penisilliini V, IgE-vasta-aineet |  | Serum |  | Penicillin V IgE Ab [Units/volume] in Serum |

