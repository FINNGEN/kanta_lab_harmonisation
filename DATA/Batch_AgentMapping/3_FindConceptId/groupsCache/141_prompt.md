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
Here is group 141.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 340,150 |
| 3020215 | Chikungunya virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 1,850 |
| 3045439 | Clostridium tetani toxoid Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 22,900 |
| 3032026 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,160 |
| 3019768 | Coxiella burnetii Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3011229 | Endomysium Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 5,300 |
| 3032773 | Endomysium IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 1,640 |
| 3020961 | Endomysium IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 14,650 |
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3014178 | Parietal cell Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 48,880 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 103,140 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 13,420 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 3051669 | Proteinase 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 243,660 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 3053011 | Corynebacterium diphtheriae toxin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 3018870 | Pancreatic islet cell Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 35,930 |
| 3039041 | Endomysium IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.956 | 0 |
| 3021260 | Coxiella burnetii Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.956 | 0 |
| 3034959 | Clostridium tetani toxoid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 4,640 |
| 3014373 | Corynebacterium diphtheriae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3019583 | Endomysium IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.952 | 25,270 |
| 3026884 | Strongyloides sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 4,540 |
| 40759268 | Parietal cell Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.950 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 2,360 |
| 3042621 | Parietal cell IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.947 | 1,060 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 3017915 | Endomysium Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.944 | 12,760 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 5,780 |
| 3018786 | Clostridium tetani toxoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 9,740 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3013417 | Coxiella burnetii IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.940 | 0 |
| 3001021 | Coxiella burnetii Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.938 | 0 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 9,620 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 1001924 | Chikungunya virus IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.937 | 0 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.936 | 0 |
| 3012767 | Neuronal Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 42529528 | Centromere protein B Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U] | 0.935 | 0 |
| 3026240 | Neuronal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 3027637 | Coxiella burnetii IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 0 |
| 40761116 | Natalizumab Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 0 |
| 3030313 | Adrenal Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 0 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 3011219 | Adrenal cortex Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.927 | 0 |
| 648291 | Parietal cell Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3048583 | Corynebacterium diphtheriae toxin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.926 | 0 |
| 3036352 | Purkinje cells Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 4,390 |
| 648944 | Centromere protein B Ab [Measurement] in Serum | LOINC | FALSE |  | 0.925 | 0 |
| 40766265 | Proteinase 3 Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3016273 | Islet cell 512 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 14,660 |
| 44786763 | Proteinase 3 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 23,720 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3008834 | Endomysium IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 16,090 |
| 3002655 | Coxiella burnetii Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.920 | 0 |
| 40761040 | Chikungunya virus IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 1,600 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 645401 | Endomysium IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.919 | 0 |
| 3011979 | Strongyloides sp Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 1,540 |
| 3021097 | Corynebacterium diphtheriae Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 41,190 |
| 3008717 | Parietal cell Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 28,580 |
| 1988317 | Clostridium tetani toxoid IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.916 | 0 |
| 44816713 | Chikungunya virus Ab [Presence] in Serum by Hemagglutination inhibition | LOINC | TRUE |  | 0.916 | 0 |
| 646932 | Endomysium IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.914 | 7,420 |
| 649388 | Endomysium Ab [Measurement] in Serum | LOINC | FALSE |  | 0.914 | 0 |
| 646079 | Neuronal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 646969 | Neuronal Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.913 | 0 |
| 3045101 | Pancreatic islet cell IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 1,270 |
| 648257 | Chikungunya virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3042689 | Endomysium IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 1,660 |
| 3010791 | Endomysium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 9,650 |
| 3031880 | Chikungunya virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 0 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 3013924 | Clostridium tetani IgG Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3015944 | Coxiella burnetii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 0 |
| 3028284 | Coxiella burnetii phase 2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 2,640 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 2,490 |
| 40759904 | Baker's yeast Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 3043151 | Coxiella burnetii phase 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 2,650 |
| 3039183 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 39,120 |
| 36305389 | Ustekinumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.906 | 2,010 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.906 | 434,680 |
| 3028339 | Corynebacterium diphtheriae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 3,610 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 0 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 0 |
| 3025275 | Neuronal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3046854 | Neuronal IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 0 |
| 36303388 | Chikungunya virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.904 | 0 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.903 | 2,510 |
| 646518 | Clostridium tetani toxoid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 647494 | Adrenal cortex Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 40759837 | Islet cell 512 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 11,800 |
| 3043245 | Coxiella burnetii Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.901 | 0 |
| 645499 | Natalizumab Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 645582 | Endomysium IgM Ab [Units/volume] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3002044 | Basement membrane Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 2,230 |
| 42868725 | Islet cell 512 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 0 |
| 3019784 | Adrenal cortex Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 0 |
| 3039744 | RNA polymerase III Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 8,890 |
| 40759250 | Chikungunya virus IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.896 | 0 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.895 | 2,420 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 3,020 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3037412 | Strongyloides sp Ab [Units/volume] in Serum by Hemagglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 3041323 | Strongyloides sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 1,060 |
| 3032518 | Natalizumab Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 3043295 | Pancreatic islet cell Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.892 | 0 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 6,120 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.891 | 9,080 |
| 3043763 | Adrenal cortex Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 0 |
| 40761149 | Strongyloides stercoralis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 0 |
| 40761864 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 3030628 | Neuronal nuclear type 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 5,380 |
| 3026305 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 3007902 | Neuronal Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 3964621 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.888 | 0 |
| 3032813 | Neuronal nuclear type 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.887 | 6,720 |
| 40769532 | Skin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.884 | 0 |
| 3026914 | Purkinje cells Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.883 | 3,570 |
| 3009996 | Purkinje cells Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.883 | 2,090 |
| 36304973 | Chikungunya virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.882 | 0 |
| 3048440 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 3030880 | Pancreatic islet cell Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.880 | 76,900 |
| 3018885 | Parietal cell Ab [Presence] in Serum | LOINC | TRUE |  | 0.880 | 28,180 |
| 40761881 | Corynebacterium diphtheriae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 36032111 | Chikungunya virus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 1,540 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 648480 | Parietal cell IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.876 | 0 |
| 3013435 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.876 | 0 |
| 648720 | Corynebacterium diphtheriae toxin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 649289 | Pancreatic islet cell Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 42870506 | Voltage-gated potassium channel Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.875 | 0 |
| 3014071 | Adrenal Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.874 | 5,120 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.873 | 8,210 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3048517 | Parietal cell IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.872 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.872 | 10,020 |
| 21494110 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3025641 | Purkinje cells Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.871 | 4,060 |
| 37474106 | Centromere protein B antibody arbitrary concentration in serum | SNOMED | FALSE |  | 0.870 | 0 |
| 3052540 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum by Immunoassay --1st specimen | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3049645 | Basement membrane zone Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.870 | 0 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 648416 | Islet cell 512 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.870 | 0 |
| 3044877 | Strongyloides sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 19,210 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 40766061 | RNA polymerase III Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 4,040 |
| 21494711 | Islet cell 512 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.869 | 2,420 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.869 | 0 |
| 40771477 | Baker's yeast Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 2,950 |
| 40759789 | Adrenal cortex IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3046839 | Endomysium IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.866 | 8,420 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 3037580 | Adrenal cortex Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.865 | 0 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.865 | 2,500 |
| 3012855 | Ascaris lumbricoides Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 0 |
| 1469924 | Natalizumab Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.863 | 0 |
| 649254 | Strongyloides sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 1091389 | Endomysium IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.861 | 0 |
| 40771459 | Voltage-gated potassium channel Ab [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | pmol/L | 0.861 | 0 |
| 3002621 | Streptococcal DNAse B [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 20,970 |
| 3031103 | Voltage-gated potassium channel Ab [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.858 | 18,340 |
| 3020507 | Adrenal cortex Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 0 |
| 3017722 | Streptococcus pyogenes enzyme Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 0 |
| 3008092 | Baker's yeast IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 47,520 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.853 | 0 |
| 1091905 | Intercellular substance and basement membrane Ab.IgG panel - Serum | LOINC | TRUE |  | 0.853 | 0 |
| 3035407 | Clostridium tetani toxoid Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 29,340 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.852 | 2,400 |
| 40760847 | Basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.851 | 0 |
| 3015522 | RNA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 12,720 |
| 3020955 | Proteinase 3 [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.850 | 10,500 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.849 | 0 |
| 645451 | Clostridium tetani Ab [Measurement] in Serum | LOINC | FALSE |  | 0.848 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.847 | 14,130 |
| 37172580 | Skin basement membrane antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 37161076 | Golimumab mass concentration in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 37474105 | Centromere protein B antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.844 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.844 | 0 |
| 648010 | Basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.842 | 0 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.842 | 0 |
| 36304547 | Proteinase 3 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.841 | 0 |
| 646134 | Purkinje cells Ab [Measurement] in Serum | LOINC | FALSE |  | 0.841 | 0 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.840 | 0 |
| 36305035 | RNA polymerase III Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 0 |
| 40766043 | Proteinase 3 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 4,680 |
| 3010090 | Parietal cell Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.837 | 8,620 |
| 3000399 | Parietal cell IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.836 | 0 |
| 3013223 | Purkinje cells Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 3001863 | Ascaris lumbricoides Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 44805228 | Proteinase 3 IgG antibody measurement | SNOMED | TRUE |  | 0.835 | 0 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.834 | 0 |
| 648952 | Baker's yeast Ab [Measurement] in Serum | LOINC | FALSE |  | 0.834 | 0 |
| 1091682 | Intercellular substance and basement membrane Ab.IgA panel - Serum | LOINC | TRUE |  | 0.834 | 0 |
| 37208685 | Proteinase 3 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.832 | 0 |
| 36305957 | RNA polymerase III RP11 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.831 | 2,600 |
| 36304876 | RNA polymerase III RP155 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.830 | 2,600 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.829 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.828 | 0 |
| 36660518 | Voltage-gated potassium channel Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | pmol/L | 0.828 | 0 |
| 3038491 | Purkinje cells Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.828 | 2,690 |
| 3006652 | Ascaris sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.828 | 0 |
| 3049738 | Baker's yeast IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.825 | 33,730 |
| 4197865 | Skin basement membrane antibody measurement | SNOMED | TRUE |  | 0.825 | 0 |
| 3013968 | Basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.824 | 0 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.824 | 0 |
| 3004593 | Baker's yeast IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 43,300 |
| 648875 | Adrenal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.823 | 0 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 647718 | RNA polymerase III Ab [Measurement] in Serum | LOINC | FALSE |  | 0.820 | 0 |
| 3019418 | Deoxyribonuclease Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.820 | 5,020 |
| 4215239 | Voltage gated potassium channel antibody level | SNOMED | TRUE |  | 0.818 | 0 |
| 3049189 | Streptococcus sp exoenzyme Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.818 | 0 |
| 3965878 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay --trough | LOINC | TRUE | mg/L | 0.817 | 0 |
| 1091452 | Basement membrane IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.815 | 0 |
| 3037035 | Baker's yeast IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.815 | 4,680 |
| 3001475 | Streptococcal DNAse B [Titer] in Serum | LOINC | TRUE | 1 | 0.813 | 6,240 |
| 3011407 | Baker's yeast IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.813 | 63,790 |
| 3012432 | Epidermis Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.813 | 1,350 |
| 40766041 | Proteinase 3 Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.812 | 0 |
| 3025563 | Saccharopolyspora rectivirgula Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.812 | 0 |
| 37172808 | Infliximab antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3021195 | Candida albicans Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.812 | 1,370 |
| 3043608 | Purkinje cells Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.812 | 0 |
| 4304816 | Measurement of proteinase 3 antibody | SNOMED | TRUE |  | 0.811 | 13,050 |
| 1469964 | Natalizumab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE |  | 0.811 | 0 |
| 36304315 | Certolizumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.810 | 0 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.807 | 1,130 |
| 21492326 | RNA polymerase III IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.807 | 6,120 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.806 | 0 |
| 37170113 | Streptococcal deoxyribonuclease B organism antibody titre in serum | SNOMED | TRUE |  | 0.806 | 0 |
| 40762491 | RNA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.803 | 0 |
| 40766044 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.802 | 0 |
| 3027814 | Streptococcus pyogenes enzyme Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.802 | 1,260 |
| 40759855 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.801 | 0 |
| 3021115 | Voltage-gated calcium channel Ab [Presence] in Serum | LOINC | TRUE |  | 0.800 | 1,770 |
| 645564 | Streptococcus pyogenes enzyme Ab [Measurement] in Serum | LOINC | FALSE |  | 0.797 | 0 |
| 3004885 | Ribosomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.791 | 0 |
| 1617124 | Voltage-gated potassium channel IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.785 | 0 |
| 3039086 | Intercellular substance Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.784 | 0 |
| 3029452 | Phosphatidate Ab [Presence] in Serum | LOINC | TRUE |  | 0.780 | 0 |
| 4040227 | Measurement of streptococcal deoxyribonuclease B antibody | SNOMED | TRUE |  | 0.778 | 0 |
| 42868723 | Pyruvate dehydrogenase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.777 | 0 |
| 3015478 | Pyruvate kinase [Presence] in Blood | LOINC | TRUE |  | 0.774 | 0 |
| 3021236 | Streptolysin O Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.769 | 227,730 |
| 3027063 | Neuronal Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.767 | 0 |
| 3006486 | P Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 3033819 | Glucose-6-Phosphate dehydrogenase [Presence] in Serum | LOINC | TRUE |  | 0.761 | 11,630 |
| 3008388 | Pyruvate dehydrogenase.cytochrome [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.759 | 0 |
| 1091744 | Intercellular substance IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.756 | 0 |
| 44806086 | Voltage-gated potassium channel IgG antibody measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.756 | 1,610 |
| 3966363 | PML Ab [Presence] in Serum | LOINC | TRUE |  | 0.753 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.753 | 190,160 |
| 647054 | Skin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.752 | 0 |
| 1092433 | Intercellular substance IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.752 | 0 |
| 37172647 | PDH (pyruvate dehydrogenase) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.750 | 0 |
| 37019599 | Basement membrane zone BP180 and BP230 IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.749 | 0 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.748 | 0 |
| 1091719 | Skin IgG Ab [Presence] in Serum by Human split skin substrate | LOINC | TRUE |  | 0.742 | 0 |
| 3023232 | Voltage-gated calcium channel Ab [Moles/volume] in Serum | LOINC | TRUE | fmol/L | 0.738 | 8,500 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.727 | 0 |
| 3001270 | Basement membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.727 | 0 |
| 4133679 | Serum voltage-gated potassium channel antibody measurement | SNOMED | TRUE |  | 0.726 | 0 |
| 3049741 | Aquaporin 4 water channel IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.724 | 4,900 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.722 | 1,370 |
| 1988259 | Voltage-gated calcium channel Ab [Moles/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | pmol/L | 0.717 | 0 |
| 3006117 | Myelin associated glycoprotein Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.715 | 0 |
| 37395370 | Serum infliximab antibody concentration | SNOMED | TRUE |  | 0.691 | 0 |
| 40763605 | Interferon.beta 1a Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.691 | 0 |
| 37398886 | Serum adalimumab antibody concentration | SNOMED | TRUE |  | 0.690 | 0 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.629 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6408 | -cnab |  |  | 103 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | Neuronal Ab |
| 6409 | infliksimabi,vasta-aineet |  |  | 112 | 67 | 100% | name | 100 |  |  |  | BELOW 8% |  |  |  |  | Infliximab Ab |
| 6410 | li-cnab |  |  | 277 | 269 | 100% | name | 100 |  |  |  | NEG 7% | Li-Neuronaaliset vasta-aineet |  | Cerebrospinal fluid |  | Neuronal Ab [Presence] in Cerebral spinal fluid |
| 6411 | li-kkab |  |  | 128 | 124 | 100% | name | 100 |  |  |  | NEG 60%, BELOW 30% | Li-Kaliumkanava (VGKC), vasta-aineet |  | Cerebrospinal fluid |  | Voltage-gated potassium channel Ab [Presence] in Cerebral spinal fluid |
| 6412 | proteinaasi3,vasta-aineet |  |  | 146 | 108 | 100% | name | 100 |  |  | N[15] |  |  |  |  |  | Proteinase 3 Ab |
| 6413 | s-adaliab | au/ml | au/ml | 268 | 210 | 11% | name+unit+values | 1.12 | [4.7, 14, 21, 36.4, 44, 61.8, 110, 180, 366.8] |  | A[86];H[57] |  | S -Adalimumabi, vasta-aineet |  | Serum |  | Adalimumab Ab [Units/volume] in Serum |
| 6414 | s-adaliab |  |  | 2255 | 1311 | 89% | name | 99.42 |  | AM[,12] | N[283];A[46];H[21] | ABOVE 3%, BELOW 42% | S -Adalimumabi, vasta-aineet |  | Serum |  | Adalimumab Ab [Units/volume] in Serum |
| 6415 | s-adrab |  |  | 538 | 480 | 87% | name | 100 |  |  | N[137] | NEG 17%, BELOW 78% | S -Lisämunuainen, vasta-aineet |  | Serum |  | Adrenal cortex Ab [Titer] in Serum |
| 6416 | s-asca |  |  | 331 | 307 | 79% | name | 100 |  |  | N[89] |  | S -Saccharomyces cerevisiae, vasta-aineet |  | Serum |  | Saccharomyces cerevisiae Ab [Units/volume] in Serum |
| 6417 | s-chikvab |  |  | 114 | 101 | 100% | name | 100 |  |  | N[7] |  | S -Chikungunya-virus, vasta-aineet |  | Serum |  | Chikungunya virus Ab [Presence] in Serum |
| 6418 | s-clteab | iu/ml | iu/ml | 520 | 443 | 69% | name+unit+values | 0 | [0.28, 0.6, 0.8, 0.98, 1.3, 1.6, 2, 2.7, 3.7] | AF[0.1,] | N[205];A[12];L[11] |  | S -Clostridium tetani, vasta-aineet |  | Serum |  | Clostridium tetani toxoid Ab [Units/volume] in Serum |
| 6419 | s-clteab |  |  | 146 | 130 | 19% | name | 60.96 |  |  | N[28];A[15] | ABOVE 38%, BELOW 6% | S -Clostridium tetani, vasta-aineet |  | Serum |  | Clostridium tetani toxoid Ab [Units/volume] in Serum |
| 6420 | s-cnab |  |  | 872 | 800 | 100% | name | 100 |  |  | N[20] | NEG 4% | S -Neuronaaliset vasta-aineet |  | Serum |  | Neuronal Ab [Presence] in Serum |
| 6421 | s-cobuab |  |  | 356 | 311 | 100% | name | 100 |  |  | N[80] | NEG 6% | S -Coxiella burnetii, vasta-aineet |  | Serum |  | Coxiella burnetii Ab [Presence] in Serum |
| 6422 | s-codiab | iu/ml | iu/ml | 427 | 348 | 67% | name+unit+values | 0 | [0.02, 0.06, 0.09, 0.14, 0.24, 0.35, 0.48, 0.7, 0.95] |  | N[106];A[59];L[67];H[12] |  | S -Corynebacterium diphtheriae, vasta-aineet |  | Serum |  | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum |
| 6423 | s-codiab |  |  | 132 | 114 | 21% | name | 71.97 |  |  | N[43];A[19];L[12] | ABOVE 43%, BELOW 20% | S -Corynebacterium diphtheriae, vasta-aineet |  | Serum |  | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum |
| 6424 | s-ema |  |  | 2307 | 1990 | 100% | name | 100 |  |  | N[341];A[100] | NEG <1%, BELOW <1% | S -Endomysium, vasta-aineet |  | Serum |  | Endomysium Ab [Titer] in Serum |
| 6425 | s-emaba | titre | titre | 1044 | 832 | 4% | name+unit+values | 8.62 | [10, 10, 20, 40, 50, 80, 160, 200, 640] | AF[0,10] AM[0,5] MF[,5] | N[35];A[422];H[234] |  | S -Endomysium, IgA-vasta-aineet |  | Serum |  | Endomysium IgA Ab [Titer] in Serum |
| 6426 | s-emaba |  |  | 26851 | 23953 | 96% | name+values | 99.42 | [10, 10, 40, 40, 50, 160, 160, 250, 640] | AF[0,5] AM[0,5] MF[0,5] MM[,5] | N[4322];A[108];H[24] | POS <1%, NEG 33%, ABOVE <1%, BELOW 62% | S -Endomysium, IgA-vasta-aineet |  | Serum |  | Endomysium IgA Ab [Titer] in Serum |
| 6427 | s-emabg |  |  | 4771 | 4313 | 100% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[1286];A[8] | POS <1%, NEG 35%, BELOW 23% | S -Endomysium, IgG-vasta-aineet |  | Serum |  | Endomysium IgG Ab [Titer] in Serum |
| 6428 | s-endomysium,igavasta-aineet |  |  | 1285 | 1263 | 97% | name | 100 |  | AF[0,9.9] AM[0,10] | N[606] | NEG 48%, BELOW 33% |  |  | Serum |  | Endomysium IgA Ab [Titer] in Serum |
| 6429 | s-endomysium,iggvasta-aineet |  |  | 271 | 265 | 100% | name | 100 |  |  | N[26] | NEG 61% |  |  | Serum |  | Endomysium IgG Ab [Titer] in Serum |
| 6430 | s-endomysium,vasta-aineet |  |  | 130 | 124 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Endomysium Ab in Serum |
| 6431 | s-gbmab | u/ml | u/ml | 167 | 44 | 3% | name+unit | 19.16 |  | AM[,7] | A[109];H[20] |  | S -Glomerulustyvikalvo, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 6432 | s-gbmab |  |  | 5647 | 4534 | 97% | name | 100 |  | AF[,7] AM[,7] | N[1634] | NEG <1%, BELOW 93% | S -Glomerulustyvikalvo, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 6433 | s-glomerulustyvikalvo,vasta-aineet |  |  | 266 | 238 | 100% | name | 100 |  |  | N[8] | BELOW 48% |  |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 6434 | s-golimab |  |  | 723 | 439 | 95% | name | 100 |  |  | N[98];A[14] | POS <1%, NEG 11%, BELOW 77% | S -Golimumabi, vasta-aineet |  | Serum |  | Golimumab Ab [Units/volume] in Serum |
| 6435 | s-goodpab |  |  | 448 | 340 | 85% | name | 94.64 |  | AM[,7] | N[93] | BELOW 94% | S -Goodpasturen syndrooma, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 6436 | s-ihonepiteelinvasta-aineet(tyvik.+välia.) |  |  | 144 | 139 | 100% | name | 100 |  |  | N[28] |  |  |  | Serum |  | Skin basement membrane and intercellular Ab panel - Serum |
| 6437 | s-ihotab | titre | titre | 423 | 252 | 11% | name+unit+values | 0.24 | [10, 40, 50, 80, 200, 200, 200, 1280, 1280] | AF[,10] AM[,10] | N[8];A[237];H[132] |  | S -Ihon epiteelin tyvikalvon vasta-aineet |  | Serum |  | Skin basement membrane Ab [Titer] in Serum |
| 6438 | s-ihotab |  |  | 3383 | 2776 | 89% | name | 99.02 |  | AF[,10] AM[,10] | N[989];A[36];H[26] | NEG 38%, ABOVE <1%, BELOW 58% | S -Ihon epiteelin tyvikalvon vasta-aineet |  | Serum |  | Skin basement membrane Ab [Titer] in Serum |
| 6439 | s-ihovab | titre | titre | 326 | 249 | 9% | name+unit+values | 0 | [10, 10, 40, 40, 50, 50, 80, 200, 200] | AF[,10] AM[,10] | N[10];A[174];H[69] |  | S -Ihon epiteelin väliaineen vasta-aineet |  | Serum |  | Skin intercellular Ab [Titer] in Serum |
| 6440 | s-ihovab |  |  | 3380 | 2701 | 91% | name | 99.32 |  | AF[,10] AM[,10] | N[1053];A[15] | NEG 37%, BELOW 61% | S -Ihon epiteelin väliaineen vasta-aineet |  | Serum |  | Skin intercellular Ab [Titer] in Serum |
| 6441 | s-infliab | au/ml | au/ml | 450 | 294 | 9% | name+unit+values | 0.67 | [7.4, 15, 23, 35, 55, 77, 123.1, 192.5, 366] | AF[,12] AM[,12] | A[225];H[87] |  | S -Infliksimabi, vasta-aineet |  | Serum |  | Infliximab Ab [Units/volume] in Serum |
| 6442 | s-infliab |  |  | 4601 | 1664 | 91% | name | 100 |  | AF[,12] AM[,12] MF[,12] MM[,12] | N[792];A[58];H[11] | ABOVE <1%, BELOW 28% | S -Infliksimabi, vasta-aineet |  | Serum |  | Infliximab Ab [Units/volume] in Serum |
| 6443 | s-infliksimabi,vasta-aineet |  |  | 113 | 86 | 84% | name | 100 |  |  |  | BELOW 24% |  |  | Serum |  | Infliximab Ab [Units/volume] in Serum |
| 6444 | s-kkab |  |  | 274 | 255 | 79% | name | 100 |  |  | N[18] | NEG 47%, BELOW 36% | S -Kaliumkanava (VGKC), vasta-aineet |  | Serum |  | Voltage-gated potassium channel Ab in Serum |
| 6445 | s-langab |  |  | 661 | 539 | 89% | name | 100 |  |  | N[237] | ABOVE <1%, BELOW 98% | S -Langerhansin saareke, vasta-aineet |  | Serum |  | Islet cell Ab [Units/volume] in Serum |
| 6446 | s-natsuab |  |  | 331 | 131 | 100% | name | 100 |  |  | N[58] | NEG 79%, BELOW 18% | S -Natalitsumabi, vasta-aineet |  | Serum |  | Natalizumab Ab in Serum |
| 6447 | s-pdhab-o |  |  | 3148 | 2271 | 100% | name | 100 |  |  | N[1094];A[17] | POS 5%, NEG 94% |  |  | Serum | Qualitative test (also semi-quantitative) | Pyruvate dehydrogenase Ab [Presence] in Serum |
| 6448 | s-pr3ab | iu/ml | iu/ml | 3550 | 490 | 11% | name+unit+values | 0 | [2.5, 3.9, 5.8, 8.1, 12, 18, 27, 41, 71] | AF[,2] AM[,2] MF[,2] MM[,2] | N[36];A[2261];H[1119] |  | S -Proteinaasi 3, vasta-aineet |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 6449 | s-pr3ab | u/ml | u/ml | 809 | 147 | 3% | name+unit+values | 11.37 | [2.5, 3.9, 6, 8, 11, 17, 23, 33, 57] | AF[0,2] AM[0,2] | A[670];H[19] |  | S -Proteinaasi 3, vasta-aineet |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 6450 | s-pr3ab |  |  | 27909 | 20180 | 86% | name+values | 96.66 | [2.6, 3.6, 5.2, 7.1, 10, 16, 27, 44, 67] | AF[,2] AM[,2] MF[,2] MM[,2] | N[7964];A[1033];H[61] | ABOVE <1%, BELOW 93% | S -Proteinaasi 3, vasta-aineet |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 6451 | s-proteinaasi3,vasta-aineet |  |  | 1019 | 852 | 88% | name | 100 |  | AF[,2] AM[,2] | N[51] | BELOW 40% |  |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 6452 | s-psolab |  |  | 496 | 432 | 83% | name | 96.98 |  | AF[,7] | N[113];A[20];H[11] | POS 5%, NEG 18%, ABOVE 3%, BELOW 68% | S -Parietaalisolu, vasta-aineet |  | Serum |  | Parietal cell Ab [Units/volume] in Serum |
| 6453 | s-rnapoab |  |  | 156 | 148 | 96% | name | 100 |  |  | N[111] | BELOW 91% | S -RNA-polymeraasi, vasta-aineet |  | Serum |  | RNA polymerase Ab [Units/volume] in Serum |
| 6454 | s-sentab | u/ml | u/ml | 449 | 289 | 14% | name+unit+values | 0 | [0.5, 0.6, 1, 1.6, 17, 46, 90, 130, 181] | AF[,7] | A[226];H[26] |  | S -Sentromeeri, vasta-aineet |  | Serum |  | Centromere Ab [Units/volume] in Serum |
| 6455 | s-sentab |  |  | 2691 | 1899 | 86% | name+values | 91.97 | [0.4, 0.5, 0.6, 0.8, 1, 1.2, 1.6, 3.9, 33] | AF[0,7] AM[0,7] | N[196];A[158];H[18] | NEG <1%, ABOVE 7%, BELOW 59% | S -Sentromeeri, vasta-aineet |  | Serum |  | Centromere Ab [Units/volume] in Serum |
| 6456 | s-sentbab | u/ml | u/ml | 106 | 81 | 2% | name+unit+values | 0 | [10, 17, 23, 33, 49, 66, 94, 120, 160] | AF[,7] AM[,7] | H[69] |  | S -Sentromeeri (CENP-B), vasta-aineet |  | Serum |  | Centromere protein B Ab [Units/volume] in Serum |
| 6457 | s-sentbab |  |  | 5643 | 4988 | 98% | name | 100 |  | AF[0,7] AM[,7] | N[2686];A[50];H[55] | ABOVE 2%, BELOW 34% | S -Sentromeeri (CENP-B), vasta-aineet |  | Serum |  | Centromere protein B Ab [Units/volume] in Serum |
| 6458 | s-sentromeeri(cenp-b),vasta-aineet |  |  | 460 | 398 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Centromere protein B Ab [Units/volume] in Serum |
| 6459 | s-sentromeeri,vasta-aineet |  |  | 395 | 303 | 85% | name | 100 |  | AF[,7] | N[30];A[26] | ABOVE 4%, BELOW 32% |  |  | Serum |  | Centromere Ab [Units/volume] in Serum |
| 6460 | s-sentromeerip,vasta-aineet |  |  | 1478 | 1351 | 96% | name | 100 |  |  | N[620];A[15] | ABOVE 1%, BELOW 20% |  |  | Serum |  | Centromere protein Ab [Units/volume] in Serum |
| 6461 | s-strdnab | u/ml | u/ml | 131 | 116 | 23% | name+unit+values | 0.76 | [105, 115, 130, 163, 180, 233, 312, 467, 717] |  | N[19];A[44];H[16] |  | S -Streptococcus DNAasi, vasta-aineet |  | Serum |  | Streptococcus pyogenes deoxyribonuclease B Ab [Units/volume] in Serum |
| 6462 | s-strdnab |  |  | 438 | 416 | 77% | name | 98.63 |  | AF[,200] AM[,200] | N[123] | BELOW 96% | S -Streptococcus DNAasi, vasta-aineet |  | Serum |  | Streptococcus pyogenes deoxyribonuclease B Ab [Units/volume] in Serum |
| 6463 | s-stroab | od | od | 214 | 197 | 86% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.39] | AF[,0.5] | N[85];A[10] |  | S -Strongyloides stercoralis, vasta-aineet |  | Serum |  | Strongyloides stercoralis Ab [Units/volume] in Serum |
| 6464 | s-trab |  |  | 185 | 173 | 100% | name | 100 |  |  |  | NEG 94% | S -Tr (Purkinjensolu, Trotter), vasta-aineet |  | Serum |  | Purkinje cell Tr Ab [Presence] in Serum |
| 6465 | s-ustekab |  |  | 310 | 162 | 100% | name | 100 |  |  | N[50];A[15] | BELOW 93% | S -Ustekinumabi, vasta-aineet |  | Serum |  | Ustekinumab Ab [Units/volume] in Serum |
| 6466 | s-vedolab |  |  | 1807 | 578 | 100% | name | 100 |  | AF[,4] AM[,4] MF[,4] MM[,4] | N[740];A[6] | BELOW 4% | S -Vedolitsumabi, vasta-aineet |  | Serum |  | Vedolizumab Ab [Units/volume] in Serum |
| 6467 | vedolitsumabi,vasta-aineet |  |  | 114 | 87 | 100% | name | 100 |  |  | N[45] |  |  |  |  |  | Vedolizumab Ab |

