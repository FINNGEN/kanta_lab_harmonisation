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
Here is group 148.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3015665 | Acarus siro IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 55,050 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 414,710 |
| 3016031 | Almond IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 199,410 |
| 3033893 | Apple IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 68,200 |
| 3014829 | Banana IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 36,780 |
| 3007700 | Barley IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 63,750 |
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 73,550 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 12,220 |
| 3035457 | Cefaclor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 4,550 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 373,340 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 280,480 |
| 3003633 | Ovomucoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 23,010 |
| 3009234 | Ganglioside GM1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3035680 | Ganglioside GM1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 31,460 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 500,840 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 174,410 |
| 3018001 | Oat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 64,180 |
| 3003843 | Paprika IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 5,430 |
| 3025365 | Pea IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 27,550 |
| 3012494 | Peanut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 541,180 |
| 3007542 | Rye IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 142,600 |
| 3036312 | Salmon IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 127,730 |
| 3021226 | Shrimp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 367,710 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 493,640 |
| 3017958 | Strawberry IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 52,050 |
| 3015181 | Sulfatide IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3007518 | Tomato IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 78,570 |
| 3008722 | Yersinia sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3007604 | Yersinia sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3019775 | Ganglioside GM1b IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.992 | 0 |
| 3019710 | Ganglioside GM1 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.991 | 4,890 |
| 3004547 | Ganglioside GM1b IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.987 | 0 |
| 3036565 | Ganglioside GM1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.980 | 0 |
| 3020299 | Ganglioside GM1 IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.976 | 0 |
| 3006586 | Sulfatide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 0 |
| 3007057 | Yersinia sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 40760120 | Yersinia sp IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 0 |
| 3000936 | Kiwifruit IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 29,570 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3039077 | Ganglioside GM1 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 2,960 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.965 | 72,770 |
| 3008272 | Almond Tree IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3041734 | Yersinia sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 78,960 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 229,430 |
| 647241 | Brazil Nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.963 | 0 |
| 3040200 | Ganglioside GM1 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 2,890 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.960 | 8,710 |
| 3015137 | Wheat dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 646662 | Acarus siro IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.960 | 0 |
| 3003492 | Sulfatide IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3000655 | Barley IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3036637 | Gluten IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 1,270 |
| 3028786 | Paprika IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 647346 | Codfish IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.955 | 0 |
| 3007674 | Sulfatide Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 18,760 |
| 3026097 | Wheat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 2,330 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.953 | 0 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 646222 | Tomato IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.951 | 0 |
| 3033475 | Ganglioside GD1b IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3007065 | Rye IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3005585 | Ganglioside GD1a IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 645361 | Hazelnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.950 | 0 |
| 3018235 | Yersinia enterocolitica IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 0 |
| 647118 | Paprika IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 3001679 | Cow milk boiled IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 2,370 |
| 3013227 | Oat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3019969 | Yersinia enterocolitica IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 3035118 | Cow hair+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 8,100 |
| 649194 | Rye IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 3044763 | Cow epithelium+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3016358 | Codfish IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3027716 | Peanut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 645503 | Strawberry IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.947 | 0 |
| 3038120 | Barley Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.947 | 0 |
| 3034097 | Oat+Barley IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.946 | 0 |
| 645873 | Shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.946 | 0 |
| 645507 | Oat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.946 | 0 |
| 3042951 | Complement C1q Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 8,030 |
| 3026236 | Yersinia sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3042033 | Yersinia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 0 |
| 648163 | Barley IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.946 | 0 |
| 646640 | Almond IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 648099 | Peanut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 648440 | Wheat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 3006118 | Egg white IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 2,500 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.944 | 0 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.944 | 10,160 |
| 3003432 | Oat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.944 | 0 |
| 649225 | Apple IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.943 | 0 |
| 3006714 | Salmon roe IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 0 |
| 3052284 | Barley smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 0 |
| 645188 | Salmon IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.942 | 0 |
| 3001852 | Strawberry IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3040376 | Yersinia sp IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3002329 | Wheat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,060 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 112,440 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 250,340 |
| 3004597 | Sulfatide IgM Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3011580 | Brazil Nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3015480 | Almond IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 645438 | Pea IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.937 | 0 |
| 3003178 | Pea IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 214,350 |
| 3002726 | Banana IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 40759574 | Cow dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.936 | 0 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.935 | 138,440 |
| 3023813 | Salmon IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 3011863 | Tomato IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 1,340 |
| 3044297 | Cefaclor IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 3016377 | Wheat Bran IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 6,220 |
| 3036308 | Sulfatide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3015468 | Gliadin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.931 | 143,310 |
| 3042321 | Cow dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 1,000 |
| 3042333 | Brazil Nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.930 | 0 |
| 3010835 | Shrimp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3015123 | Egg yolk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 46,600 |
| 3024423 | Cow milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3027827 | Cultivated Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 57,540 |
| 3020886 | Egg white IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 647802 | Chicken egg white IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.923 | 0 |
| 3004394 | Goat milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.923 | 4,660 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 42,560 |
| 3010737 | Cow whey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 9,680 |
| 42528600 | Ganglioside Ab panel - Serum | LOINC | TRUE |  | 0.920 | 0 |
| 1616397 | Ovomucoid IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 647177 | Yersinia sp IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.919 | 0 |
| 646040 | Brown shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.918 | 0 |
| 3013102 | Wild Oats IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3021255 | Sulfatide IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 3035302 | Yersinia sp Ab panel - Serum | LOINC | TRUE |  | 0.917 | 0 |
| 647966 | Yersinia sp IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.917 | 0 |
| 647710 | Kiwi (Actinidia deliciosa) IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 40764000 | Paprika IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.916 | 0 |
| 647057 | Hazelnut Pollen IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 40767663 | Brazil Nut recombinant (rBer e) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 5,860 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 8,190 |
| 646901 | Paprika IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.914 | 0 |
| 40765846 | Paprika IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 0 |
| 647974 | Whiteleg shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.913 | 0 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 2,350 |
| 3041451 | Hazelnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 645137 | Codfish IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.912 | 0 |
| 3000998 | Ovalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 21,300 |
| 40759319 | Brazil Nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 0 |
| 3021199 | Sulfatide IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.911 | 3,500 |
| 3000656 | Milk powder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 0 |
| 649234 | Barley IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.910 | 0 |
| 40765812 | Hazelnut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3021262 | Cultivated Rye IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 5,410 |
| 40759466 | Paprika IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 646349 | Brazil Nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.909 | 0 |
| 40765813 | Brazil Nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.909 | 0 |
| 3039124 | Barley IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.908 | 1,440 |
| 647451 | Wheat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 648846 | Oat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 0 |
| 3002580 | Cow epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 2,630 |
| 648007 | Sulfatide IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3039291 | Wheat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 3043915 | Codfish IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 40764073 | Rye IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.906 | 0 |
| 3040606 | Yersinia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 0 |
| 40764034 | Barley IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.906 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 0 |
| 3011897 | Casein IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 41,530 |
| 648629 | Hazelnut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 645122 | Rye IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 646491 | Yersinia sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3007838 | Sheep milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3041042 | Almond IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.904 | 0 |
| 40764027 | Strawberry IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.904 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3023949 | Allscale IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 645345 | Shrimp (Penaeus monodon) IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.904 | 0 |
| 645685 | Peanut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.904 | 0 |
| 40764093 | Cow milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.904 | 0 |
| 3040762 | Tomato IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.903 | 0 |
| 3002538 | Oyster IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 36,660 |
| 40764048 | Banana IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.902 | 0 |
| 3014124 | Kiwifruit IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.902 | 0 |
| 40759308 | Barley IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.902 | 0 |
| 40766203 | Codfish recombinant (rGad c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 42,290 |
| 3049220 | Codfish IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.901 | 4,730 |
| 3014803 | Sulfate-3-Glucuronyl paragloboside IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 2,520 |
| 3020378 | Complement C1q Ag [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 646185 | Egg white IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.900 | 0 |
| 645745 | Strawberry IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.900 | 0 |
| 3015440 | Wheat Stem Rust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 3042125 | Rye IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.900 | 1,560 |
| 647425 | Almond IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.899 | 0 |
| 40763987 | Oat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 40764032 | Soybean IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3039263 | Salmon IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.898 | 0 |
| 40765823 | Gluten IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.898 | 8,920 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 13,850 |
| 3027020 | Pear IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 15,300 |
| 3025646 | Apple Tree IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 40759349 | Codfish IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.897 | 0 |
| 40759404 | Hazelnut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3016500 | Fruit IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.896 | 0 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 40759814 | Cephalexin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 37170895 | Cow dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 3030402 | Cephalosporin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 1,180 |
| 37174184 | Paprika IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 40768458 | Peanut native (nAra h) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 7,710 |
| 40764029 | Codfish IgG Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 40763980 | Peanut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 3039559 | Strawberry IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.893 | 1,710 |
| 40764031 | Gluten IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 647705 | Banana IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.892 | 0 |
| 40764061 | Pea IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.892 | 0 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 40759564 | Rye IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.892 | 0 |
| 646063 | Pea IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.892 | 0 |
| 3021889 | Green Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 14,090 |
| 40768459 | Peanut native (nAra h) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 0 |
| 40759514 | Strawberry IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3025966 | Peach IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 144,700 |
| 40759389 | Gluten IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 7,250 |
| 3010301 | Wild rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 648138 | Tomato IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.889 | 0 |
| 36031250 | Straw dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 40763407 | Banana IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 2,760 |
| 3035741 | Cefuroxime IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3035513 | Peanut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.888 | 7,240 |
| 40759472 | Peanut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.887 | 1,090 |
| 3005322 | IgE [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.887 | 6,386,470 |
| 3037405 | Ganglioside GM1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 646629 | Shrimp IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.887 | 0 |
| 37171033 | Kiwi fruit specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.887 | 0 |
| 3018411 | Mung Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3046124 | Kiwifruit IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.886 | 0 |
| 3013708 | Smelt IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 487,440 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 38,510 |
| 646100 | Domestic cow IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 3002074 | Black-eye pea IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 0 |
| 3035654 | Conalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 647468 | Salmon IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.881 | 0 |
| 40768474 | Shrimp native (nPen m) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 189,160 |
| 40763444 | Pea IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.881 | 1,480 |
| 3000279 | Paper IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3043254 | Apple IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.881 | 0 |
| 3027908 | Berry IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 37170483 | Brazil nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.880 | 0 |
| 40763403 | Almond IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.880 | 2,340 |
| 40759307 | Banana IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 0 |
| 40763455 | Salmon IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 1,220 |
| 1091901 | Aluminum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 646558 | Almond milk IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.878 | 0 |
| 40759419 | Kiwifruit IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 3041202 | Yersinia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.877 | 0 |
| 3023739 | Starfruit IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 0 |
| 3009442 | Apple IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 0 |
| 3034909 | Tomato IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.875 | 5,850 |
| 3026610 | Fish IgE Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.875 | 6,420 |
| 40768482 | Shrimp native (nPen m) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 0 |
| 3011986 | Ganglioside GD1b Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 3042696 | Ganglioside GD1a Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 40763458 | Shrimp IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.874 | 2,720 |
| 40759526 | Tomato IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3023235 | Rice IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 64,040 |
| 1617385 | Cephalothin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 40759290 | Almond IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.872 | 234,300 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 483,290 |
| 3031056 | Ganglioside GM1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.869 | 0 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 6,330 |
| 3042919 | Ganglioside GM1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 40759504 | Salmon IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.868 | 0 |
| 3042341 | Yersinia pseudotuberculosis Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3034960 | Yersinia sp IgA Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.867 | 1,320 |
| 37170747 | Salmon specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.867 | 0 |
| 40765825 | Kiwifruit IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 42528769 | Chum salmon roe IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.866 | 0 |
| 645877 | Kiwi (Actinidia deliciosa) IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.866 | 0 |
| 37171180 | Banana specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 40759829 | Clarithromycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 42528599 | Ganglioside Ab panel - Serum by Immunoblot | LOINC | TRUE |  | 0.864 | 0 |
| 3038509 | Ganglioside IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.864 | 0 |
| 37170547 | Paprika, sweet pepper specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.863 | 0 |
| 3044375 | Ganglioside GM1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.863 | 0 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 90,660 |
| 3966696 | Acarus siro IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.861 | 0 |
| 3052065 | Yersinia sp IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.860 | 0 |
| 3002140 | Complement C1q [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.860 | 31,520 |
| 3044983 | Ganglioside GM1 IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.859 | 0 |
| 40768484 | Kiwi native (nAct d) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 0 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 0 |
| 40759815 | Cloxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 3032127 | Clindamycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 37170979 | Cefaclor specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 3037381 | Mango IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.856 | 29,240 |
| 37170866 | Tomato specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 3037515 | Green Pepper IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 7,700 |
| 3017617 | Epidermal Allergen Mix 1 (Cat dander+Cow dander+Dog dander+Horse dander) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 0 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 0 |
| 3015142 | Tuna IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 155,620 |
| 3020999 | Complement C1q Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.848 | 13,080 |
| 36304336 | Complement C1q.functional [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.847 | 0 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.847 | 8,200 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3004977 | Onion IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 20,470 |
| 3041700 | Complement C1q Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 10,940 |
| 3022870 | Complement C1q Ag [Units/volume] in Serum or Plasma by Raji cell assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.831 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.828 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 3025552 | Complement C1 esterase inhibitor free IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.822 | 3,540 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.820 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.818 | 0 |
| 3032256 | Immune complex.IgG [Units/volume] in Serum or Plasma by C1q binding assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.817 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.815 | 0 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.813 | 0 |
| 3006448 | Complement C1 esterase inhibitor bound IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.801 | 10,660 |
| 3017414 | Tyrophagus putrescentiae IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.799 | 0 |
| 3026824 | Chortoglyphus arcuatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.798 | 0 |
| 3000510 | Lepidoglyphus destructor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.797 | 67,640 |
| 3009176 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.795 | 0 |
| 3013236 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.794 | 2,140 |
| 3019966 | Sericin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.791 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.789 | 0 |
| 3024119 | Wild Silk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.785 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 40760154 | Cow milk Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.778 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |
| 3036743 | Cow milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.715 | 2,760 |
| 40759355 | Cow milk IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.696 | 0 |
| 40764096 | Goat milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.690 | 0 |
| 3018327 | Chicken serum Ab [Presence] in Serum | LOINC | TRUE |  | 0.682 | 0 |
| 40761056 | Cow whey IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.676 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6686 | allergeeni,igevasta-aineet |  |  | 253 | 48 | 100% | name | 100 |  |  |  |  |  |  |  |  | Allergen IgE Ab [Units/volume] in Serum |
| 6687 | keliakia,totaaliiga,iga-vasta-aineetosatutk |  |  | 142 | 130 | 100% | name | 100 |  |  |  |  |  |  |  |  | Celiac disease panel - Serum |
| 6688 | p-c1qabg |  |  | 207 | 194 | 68% | name | 95.65 |  |  | N[40] | BELOW 88% | P-Komplementti C1q, IgG-vasta-aineet |  | Plasma |  | Complement C1q IgG Ab [Units/volume] in Serum or Plasma |
| 6689 | s-allige | u/ml | u/ml | 1771 | 666 | 38% | name+unit+values | 0 | [0.12, 0.18, 0.31, 0.5, 0.83, 1.38, 2.4, 4.5, 12] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[33];A[12];H[1055] |  | S -Allergeeni, IgE-vasta-aineet |  | Serum |  | Allergen IgE Ab [Units/volume] in Serum |
| 6690 | s-allige |  |  | 2885 | 2256 | 62% | name | 100 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[152] | NEG 2%, ABOVE <1%, BELOW 66% | S -Allergeeni, IgE-vasta-aineet |  | Serum |  | Allergen IgE Ab [Units/volume] in Serum |
| 6691 | s-asiroe | u/ml | u/ml | 105 | 104 | 55% | name+unit+values | 9.52 | [0, 0, 0, 0.01, 0.01, 0.03, 0.12, 0.2, 0.75] |  | N[10];A[15] |  | S -Acarus siro (d70), IgE-vasta-aineet |  | Serum |  | Acarus siro IgE Ab [Units/volume] in Serum |
| 6692 | s-banaane | u/ml | u/ml | 144 | 140 | 81% | name+unit+values | 4.17 | [0.02, 0.04, 0.05, 0.07, 0.1, 0.13, 0.28, 0.83, 1.94] | AF[,0.35] | N[52];A[24];H[15] |  | S -Banaani (f92), IgE-vasta-aineet |  | Serum |  | Banana IgE Ab [Units/volume] in Serum |
| 6693 | s-eläi1er | u/ml | u/ml | 136 | 132 | 78% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.02, 0.04, 0.07, 0.15, 0.41, 1.66] | AF[,0.35] | N[63];A[16];H[12] |  | S -Eläinerittely (ex1), IgE-vasta-aineet |  | Serum |  | Cat + Cow + Dog + Horse dander IgE Ab [Units/volume] in Serum |
| 6694 | s-gangab |  |  | 574 | 528 | 100% | name | 100 |  |  | N[89] |  | S -Gangliosidi, vasta-aineet |  | Serum |  | Ganglioside Ab in Serum |
| 6695 | s-gangabg |  |  | 449 | 425 | 83% | name | 95.1 |  |  | N[107] | POS 1%, NEG 7%, BELOW 72% | S -Gangliosidi(Gm1), IgG-vasta-aineet |  | Serum |  | Ganglioside GM1 IgG Ab [Units/volume] in Serum |
| 6696 | s-gangabm |  |  | 485 | 455 | 88% | name | 95.46 |  |  | N[108] | NEG 8%, BELOW 71% | S -Gangliosidi(Gm1), IgM-vasta-aineet |  | Serum |  | Ganglioside GM1 IgM Ab [Units/volume] in Serum |
| 6697 | s-gliadiini,f98,vehnä,ige-vasta-aineet |  |  | 103 | 103 | 100% | name | 100 |  |  | N[103] | BELOW 78% |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 6698 | s-gluteee | u/ml | u/ml | 150 | 147 | 79% | name+unit+values | 0.67 | [0.01, 0.01, 0.02, 0.02, 0.03, 0.04, 0.06, 0.13, 0.37] |  | N[71];A[12] |  | S -Gluteeni (f79), IgE-vasta-aineet |  | Serum |  | Gluten IgE Ab [Units/volume] in Serum |
| 6699 | s-haspähe | u/ml | u/ml | 789 | 751 | 82% | name+unit+values | 0.13 | [0, 0.01, 0.01, 0.06, 0.3, 1.21, 2.95, 7.16, 18] | AF[,0.35] | N[360];A[95];H[290] |  | S -Hasselpähkinä (f17), IgE-vasta-aineet |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 6700 | s-haspähe |  |  | 179 | 175 | 18% | name | 74.3 |  | AF[,0.35] | N[32];A[38];H[16] | ABOVE 9%, BELOW 58% | S -Hasselpähkinä (f17), IgE-vasta-aineet |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 6701 | s-hernee | u/ml | u/ml | 115 | 105 | 80% | name+unit+values | 2.61 | [0, 0.01, 0.01, 0.03, 0.07, 0.14, 0.37, 1.24, 5.03] |  | N[40];A[16];H[18] |  | S -Herne (f12), IgE-vasta-aineet |  | Serum |  | Pea IgE Ab [Units/volume] in Serum |
| 6702 | s-katkare | u/ml | u/ml | 188 | 182 | 72% | name+unit+values | 2.13 | [0.01, 0.02, 0.03, 0.06, 0.11, 0.18, 0.39, 0.93, 3.55] | AF[,0.35] | N[54];A[39];H[15] |  | S -Katkarapu (f24), IgE-vasta-aineet |  | Serum |  | Shrimp IgE Ab [Units/volume] in Serum |
| 6703 | s-kaurae | u/ml | u/ml | 166 | 166 | 50% | name+unit+values | 7.83 | [0.01, 0.02, 0.03, 0.03, 0.06, 0.11, 0.18, 0.3, 0.7] |  | N[40];A[12];H[12] |  | S -Kaurajauho (f7), IgE-vasta-aineet |  | Serum |  | Oat IgE Ab [Units/volume] in Serum |
| 6704 | s-kaurae |  |  | 169 | 160 | 50% | name | 94.67 |  |  | N[37] | BELOW 90% | S -Kaurajauho (f7), IgE-vasta-aineet |  | Serum |  | Oat IgE Ab [Units/volume] in Serum |
| 6705 | s-kefakle | u/ml | u/ml | 261 | 253 | 86% | name+unit+values | 0.38 | [0.01, 0.01, 0.01, 0.01, 0.02, 0.02, 0.03, 0.04, 0.07] |  | N[112];A[6] |  | S -Kefaklori (c7), IgE-vasta-aineet |  | Serum |  | Cefaclor IgE Ab [Units/volume] in Serum |
| 6706 | s-kiivie | u/ml | u/ml | 107 | 106 | 74% | name+unit+values | 1.87 | [0, 0, 0.01, 0.02, 0.04, 0.08, 0.18, 0.45, 1] |  | N[39];A[13];H[12] |  | S -Kiivi (f84), IgE-vasta-aineet |  | Serum |  | Kiwi fruit IgE Ab [Units/volume] in Serum |
| 6707 | s-lehmhie | u/ml | u/ml | 102 | 94 | 57% | name+unit+values | 0 | [0, 0.01, 0.02, 0.03, 0.05, 0.13, 0.33, 0.49, 1.5] | AF[,0.35] | N[21];A[19];H[7] |  | S -Lehmän hilse (e4), IgE-vasta-aineet |  | Serum |  | Cow dander IgE Ab [Units/volume] in Serum |
| 6708 | s-lohie | u/ml | u/ml | 289 | 267 | 72% | name+unit+values | 3.11 | [0, 0, 0, 0, 0, 0.01, 0.05, 0.54, 3.99] | AF[,0.35] | N[82];A[36];H[23] |  | S -Lohi (f41), IgE-vasta-aineet |  | Serum |  | Salmon IgE Ab [Units/volume] in Serum |
| 6709 | s-lohie |  |  | 112 | 100 | 28% | name | 84.82 |  |  | N[16] | BELOW 78% | S -Lohi (f41), IgE-vasta-aineet |  | Serum |  | Salmon IgE Ab [Units/volume] in Serum |
| 6710 | s-maapähe | u/ml | u/ml | 2112 | 1781 | 44% | name+unit+values | 0.76 | [0.01, 0.02, 0.04, 0.09, 0.17, 0.33, 0.62, 1.45, 4.6] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[682];A[349];H[435] |  | S -Maapähkinä (f13), IgE-vasta-aineet |  | Serum |  | Peanut IgE Ab [Units/volume] in Serum |
| 6711 | s-maapähe |  |  | 2673 | 2584 | 56% | name+values | 94.01 | [0.03, 0.09, 0.13, 0.22, 0.3, 0.48, 0.8, 1.59, 3.53] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[548];A[49];H[45] | NEG 10%, ABOVE <1%, BELOW 72% | S -Maapähkinä (f13), IgE-vasta-aineet |  | Serum |  | Peanut IgE Ab [Units/volume] in Serum |
| 6712 | s-maitab |  |  | 241 | 238 | 100% | name | 100 |  |  |  |  | S -Lehmänmaito, vasta-aineet |  | Serum |  | Cow milk Ab in Serum |
| 6713 | s-maitoe | u/ml | u/ml | 1378 | 1163 | 35% | name+unit+values | 0.73 | [0.02, 0.08, 0.14, 0.24, 0.35, 0.49, 0.77, 1.37, 5.65] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[232];A[316];H[338] |  | S -Maito (f2), IgE-vasta-aineet |  | Serum |  | Cow milk IgE Ab [Units/volume] in Serum |
| 6714 | s-maitoe |  |  | 2515 | 2455 | 65% | name+values | 95.11 | [0.02, 0.06, 0.12, 0.21, 0.35, 0.49, 0.6, 0.93, 1.63] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[545];A[29];H[38] | NEG 11%, ABOVE <1%, BELOW 73% | S -Maito (f2), IgE-vasta-aineet |  | Serum |  | Cow milk IgE Ab [Units/volume] in Serum |
| 6715 | s-mansike | u/ml | u/ml | 105 | 105 | 60% | name+unit+values | 1.9 | [0, 0, 0, 0, 0.01, 0.02, 0.02, 0.04, 0.15] | AF[,0.35] | N[40] |  | S -Mansikka (f44), IgE-vasta-aineet |  | Serum |  | Strawberry IgE Ab [Units/volume] in Serum |
| 6716 | s-mantele | u/ml | u/ml | 298 | 286 | 59% | name+unit+values | 1.68 | [0, 0.01, 0.03, 0.07, 0.11, 0.2, 0.33, 0.66, 1.85] | AF[,0.35] | N[104];A[54];H[25] |  | S -Manteli (f20), IgE-vasta-aineet |  | Serum |  | Almond IgE Ab [Units/volume] in Serum |
| 6717 | s-mantele |  |  | 206 | 196 | 41% | name | 75.24 |  | AF[,0.35] | N[42];A[17] | BELOW 70% | S -Manteli (f20), IgE-vasta-aineet |  | Serum |  | Almond IgE Ab [Units/volume] in Serum |
| 6718 | s-munavae | u/ml | u/ml | 1217 | 985 | 32% | name+unit+values | 0.49 | [0.04, 0.12, 0.19, 0.29, 0.39, 0.57, 0.95, 2.19, 12.5] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[206];A[281];H[328] |  | S -Munanvalkuainen (f1), IgE-vasta-aineet |  | Serum |  | Egg white IgE Ab [Units/volume] in Serum |
| 6719 | s-munavae |  |  | 2620 | 2551 | 68% | name+values | 96.34 | [0.09, 0.15, 0.25, 0.35, 0.42, 0.51, 0.7, 1.55, 3.14] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[510];A[28];H[26] | NEG 10%, BELOW 76% | S -Munanvalkuainen (f1), IgE-vasta-aineet |  | Serum |  | Egg white IgE Ab [Units/volume] in Serum |
| 6720 | s-ohrae | u/ml | u/ml | 153 | 153 | 52% | name+unit+values | 7.19 | [0.01, 0.02, 0.02, 0.03, 0.05, 0.09, 0.14, 0.27, 0.72] |  | N[41];A[14];H[7] |  | S -Ohrajauho (f6), IgE-vasta-aineet |  | Serum |  | Barley IgE Ab [Units/volume] in Serum |
| 6721 | s-ohrae |  |  | 143 | 137 | 48% | name | 91.61 |  |  | N[34] | BELOW 87% | S -Ohrajauho (f6), IgE-vasta-aineet |  | Serum |  | Barley IgE Ab [Units/volume] in Serum |
| 6722 | s-omenae | u/ml | u/ml | 138 | 136 | 63% | name+unit+values | 2.17 | [0.01, 0.01, 0.02, 0.03, 0.09, 0.21, 0.51, 0.97, 1.92] | AF[,0.35] | N[33];A[25];H[16] |  | S -Omena (f49), IgE-vasta-aineet |  | Serum |  | Apple IgE Ab [Units/volume] in Serum |
| 6723 | s-ovomukoidi,ige-vasta-aineet |  |  | 102 | 102 | 100% | name | 100 |  |  |  | BELOW 76% |  |  | Serum |  | Ovomucoid IgE Ab [Units/volume] in Serum |
| 6724 | s-paprike | u/ml | u/ml | 115 | 112 | 76% | name+unit+values | 1.74 | [0, 0, 0, 0.01, 0.01, 0.01, 0.01, 0.04, 0.15] |  | N[40] |  | S -Paprika (f218), IgE-vasta-aineet |  | Serum |  | Paprika IgE Ab [Units/volume] in Serum |
| 6725 | s-parpäh |  |  | 205 | 203 | 71% | name | 94.15 |  | AF[,0.35] | N[43] | BELOW 90% | S -Parapähkinä (f18), IgE-vasta-aineet |  | Serum |  | Brazil nut IgE Ab [Units/volume] in Serum |
| 6726 | s-pölyer | u/ml | u/ml | 18126 | 16174 | 76% | name+unit+values | 1.56 | [0.03, 0.04, 0.06, 0.12, 0.29, 0.79, 2.21, 5.9, 15.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[4535];A[2581];H[4286] |  | S- Pölyerittely, IgE-vasta-aineet |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6727 | s-pölyer |  |  | 5792 | 5432 | 24% | name | 100 |  | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[770];A[45];H[28] | NEG 8%, ABOVE 1%, BELOW 80% | S- Pölyerittely, IgE-vasta-aineet |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6728 | s-pölyerittely,ige-vasta-aineet | u/ml | u/ml | 205 | 201 | 91% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.07, 0.11, 0.22, 1.06, 3.2, 8.5] |  | N[61];A[72] |  |  |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6729 | s-pölyerittely,igevasta-aineet | u/ml | u/ml | 789 | 773 | 76% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.07, 0.13, 0.3, 0.88, 2.66, 8.84] | AF[,0.35] | N[62];A[164] |  |  |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6730 | s-pölyerittely,igevasta-aineet |  |  | 253 | 240 | 24% | name | 100 |  |  | N[22] | BELOW 84% |  |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6731 | s-pölyry | u/ml | u/ml | 298 | 293 | 58% | name+unit+values | 0 | [0.04, 0.14, 0.24, 0.52, 1.1, 2.3, 4.54, 9.35, 17] | AF[0,0.34] AM[0,0.34] | N[40];A[78];H[115] |  | S- Pölyryhmä, IgE-vasta-aineet |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6732 | s-pölyry |  |  | 219 | 212 | 42% | name | 100 |  | AF[0,0.34] | N[66] | BELOW 92% | S- Pölyryhmä, IgE-vasta-aineet |  | Serum |  | Inhalant Allergen Mix IgE Ab [Units/volume] in Serum |
| 6733 | s-ruise | u/ml | u/ml | 166 | 164 | 48% | name+unit+values | 6.63 | [0.01, 0.01, 0.02, 0.03, 0.04, 0.1, 0.23, 0.34, 0.98] |  | N[44];A[16];H[11] |  | S -Ruisjauho (f5), IgE-vasta-aineet |  | Serum |  | Rye IgE Ab [Units/volume] in Serum |
| 6734 | s-ruise |  |  | 183 | 171 | 52% | name | 93.99 |  |  | N[41] | BELOW 88% | S -Ruisjauho (f5), IgE-vasta-aineet |  | Serum |  | Rye IgE Ab [Units/volume] in Serum |
| 6735 | s-ruok5er | u/ml | u/ml | 1894 | 1826 | 41% | name+unit+values | 1.85 | [0.03, 0.06, 0.1, 0.12, 0.15, 0.19, 0.27, 0.39, 0.77] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[534];A[73];H[240] |  | S- Ruoka-aine-erittely (fx5), IgE-vasta-aineet |  | Serum |  | Codfish + Cow milk + Egg white + Peanut + Soybean + Wheat IgE Ab [Units/volume] in Serum |
| 6736 | s-ruok5er |  |  | 2703 | 2624 | 59% | name+values | 94.89 | [0.07, 0.11, 0.12, 0.16, 0.21, 0.32, 0.37, 0.5, 0.79] | AF[,0.35] AM[,0.35] MM[,0.35] | N[540];A[7];H[10] | NEG 1%, BELOW 70% | S- Ruoka-aine-erittely (fx5), IgE-vasta-aineet |  | Serum |  | Codfish + Cow milk + Egg white + Peanut + Soybean + Wheat IgE Ab [Units/volume] in Serum |
| 6737 | s-ruok5ry | u/ml | u/ml | 131 | 130 | 43% | name+unit+values | 0 | [0.04, 0.1, 0.11, 0.13, 0.16, 0.21, 0.31, 0.39, 0.71] | AF[0,0.34] AM[,0.35] | N[40];A[14];H[15] |  | S -Ruoka-aineryhmä (fx5), IgE-vasta-aineet |  | Serum |  | Codfish + Cow milk + Egg white + Peanut + Soybean + Wheat IgE Ab [Units/volume] in Serum |
| 6738 | s-ruok5ry |  |  | 175 | 170 | 57% | name | 100 |  | AF[0,0.34] AM[0,0.34] | N[60] | BELOW 80% | S -Ruoka-aineryhmä (fx5), IgE-vasta-aineet |  | Serum |  | Codfish + Cow milk + Egg white + Peanut + Soybean + Wheat IgE Ab [Units/volume] in Serum |
| 6739 | s-soijape | u/ml | u/ml | 596 | 555 | 20% | name+unit+values | 2.52 | [0.01, 0.04, 0.08, 0.12, 0.17, 0.26, 0.37, 0.65, 1.39] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[209];A[42];H[126] |  | S -Soijapapu (f14), IgE-vasta-aineet |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 6740 | s-soijape |  |  | 2459 | 2386 | 80% | name | 98.33 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[491] | NEG 11%, BELOW 83% | S -Soijapapu (f14), IgE-vasta-aineet |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 6741 | s-tomaate | u/ml | u/ml | 177 | 175 | 63% | name+unit+values | 3.95 | [0, 0.01, 0.01, 0.02, 0.03, 0.04, 0.08, 0.15, 0.37] | AF[,0.35] AM[,0.35] | N[56];A[10];H[9] |  | S -Tomaatti (f25), IgE-vasta-aineet |  | Serum |  | Tomato IgE Ab [Units/volume] in Serum |
| 6742 | s-tomaate |  |  | 105 | 101 | 37% | name | 94.29 |  |  | N[16] | BELOW 87% | S -Tomaatti (f25), IgE-vasta-aineet |  | Serum |  | Tomato IgE Ab [Units/volume] in Serum |
| 6743 | s-turskae | u/ml | u/ml | 773 | 693 | 23% | name+unit+values | 1.55 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.18, 1.43] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[256];A[64];H[60] |  | S -Turska (f3), IgE-vasta-aineet |  | Serum |  | Codfish IgE Ab [Units/volume] in Serum |
| 6744 | s-turskae |  |  | 2632 | 2552 | 77% | name | 97.83 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[661];A[10];H[8] | NEG 11%, BELOW 75% | S -Turska (f3), IgE-vasta-aineet |  | Serum |  | Codfish IgE Ab [Units/volume] in Serum |
| 6745 | s-vehnäe | u/ml | u/ml | 889 | 836 | 28% | name+unit+values | 2.47 | [0.02, 0.06, 0.11, 0.15, 0.21, 0.3, 0.48, 0.83, 1.8] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[249];A[97];H[191] |  | S -Vehnäjauho (f4), IgE-vasta-aineet |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 6746 | s-vehnäe |  |  | 2324 | 2251 | 72% | name+values | 97.2 | [0.04, 0.11, 0.14, 0.18, 0.21, 0.32, 0.47, 0.73, 2.25] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[507];A[12];H[9] | NEG 12%, BELOW 81% | S -Vehnäjauho (f4), IgE-vasta-aineet |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 6747 | s-yersab |  |  | 1892 | 1769 | 100% | name | 100 |  |  | N[376];A[9] | NEG <1% | S -Yersinia, vasta-aineet |  | Serum |  | Yersinia sp Ab in Serum |
| 6748 | s-yersaba |  |  | 619 | 588 | 90% | name | 96.12 |  | AF[0,0.9] AM[0,0.9] | N[66];A[14] | POS 2%, NEG 21%, BELOW 67% | S -Yersinia, IgA-vasta-aineet |  | Serum |  | Yersinia sp IgA Ab [Units/volume] in Serum |
| 6749 | s-yersabg |  |  | 554 | 529 | 80% | name | 93.68 |  | AF[0,9] AM[0,9] | N[56];A[21];H[8] | POS 5%, NEG 21%, BELOW 61% | S -Yersinia, IgG-vasta-aineet |  | Serum |  | Yersinia sp IgG Ab [Units/volume] in Serum |
| 6750 | sulfatidi,igmvasta-aineet | e6/l | e6/l | 247 | 209 | 43% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 4] |  |  |  |  |  |  |  | Sulfatide IgM Ab [Units/volume] in Serum |
| 6751 | sulfatidi,igmvasta-aineet |  |  | 331 | 285 | 57% | name+values | 2.42 | [0, 0, 0, 0, 0, 0, 1, 2, 4] | AF[,10] AM[,10] | N[315];H[8] |  |  |  |  |  | Sulfatide IgM Ab [Units/volume] in Serum |

