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
Here is group 143.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40766207 | Peanut recombinant (rAra h) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.994 | 43,150 |
| 40767666 | Wheat recombinant (rTri a) 14 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.994 | 0 |
| 40761847 | Hazelnut recombinant (rCor a) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.994 | 13,890 |
| 40761873 | Peanut recombinant (rAra h) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.990 | 43,260 |
| 40767665 | Peanut recombinant (rAra h) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.989 | 43,100 |
| 40762482 | Peach recombinant (rPru p) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.988 | 0 |
| 40761872 | Peanut recombinant (rAra h) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.988 | 43,280 |
| 40761871 | Peanut recombinant (rAra h) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.987 | 43,100 |
| 40766203 | Codfish recombinant (rGad c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.987 | 0 |
| 40759716 | Latex recombinant (rHev b) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.987 | 0 |
| 42870531 | Hazelnut recombinant (rCor a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.987 | 13,920 |
| 3030016 | Latex recombinant (rHev b) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.987 | 0 |
| 40761870 | Peach recombinant (rPru p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.985 | 0 |
| 42528773 | Latex recombinant (rHev b) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.983 | 0 |
| 21494261 | Hazelnut recombinant (rCor a) 14 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.983 | 13,680 |
| 21494264 | Apple recombinant (rMal d) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.982 | 0 |
| 1175134 | Peanut recombinant (rAra h) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.982 | 29,220 |
| 40761846 | Wheat recombinant (rTri a) 19 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 2,960 |
| 40766206 | Soybean recombinant (rGly m) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 0 |
| 40761869 | Peach recombinant (rPru p) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 0 |
| 40762079 | Shrimp tropomyosin recombinant (rPen a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 0 |
| 42528717 | Cashew nut recombinant (rAna o) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.981 | 9,050 |
| 3029938 | Latex recombinant (rHev b) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.980 | 0 |
| 40767664 | Hazelnut recombinant (rCor a) 1.0401 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.979 | 0 |
| 40767662 | Cashew nut recombinant (rAna o) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.979 | 0 |
| 40767661 | Apple recombinant (rMal d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.979 | 0 |
| 40759715 | Latex recombinant (rHev b) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.978 | 0 |
| 40762486 | Latex recombinant (rHev b) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.978 | 0 |
| 40767663 | Brazil Nut recombinant (rBer e) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.977 | 5,860 |
| 40769116 | Latex recombinant (rHev b) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.977 | 0 |
| 42528771 | Latex recombinant (rHev b) 10 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.976 | 0 |
| 40759717 | Latex recombinant (rHev b) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.976 | 0 |
| 40767668 | Hazelnut recombinant (rCor a) 1.0101 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.975 | 0 |
| 21492315 | Apple recombinant (rMal d) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 0 |
| 21494262 | English walnut recombinant (rJug r) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.969 | 10,950 |
| 3029910 | Latex recombinant (rHev b) 6.01 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 0 |
| 21494263 | English walnut recombinant (rJug r) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 10,960 |
| 40763476 | Honey bee phospholipase A2 recombinant (rApi m) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.958 | 0 |
| 21492311 | Honey bee recombinant (rApi m) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 42528783 | Honey bee recombinant (rApi m) 10 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.930 | 0 |
| 1617381 | Peanut recombinant (rAra h) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.921 | 0 |
| 1617349 | Peanut recombinant (rAra h) 8 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.921 | 0 |
| 40769113 | Cyprinus carpio recombinant (rCyp c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.920 | 2,870 |
| 1617117 | Hazelnut recombinant (rCor a) 9 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.918 | 0 |
| 36660119 | Honey bee acid phosphatase recombinant (rApi m) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 0 |
| 1616926 | Peanut recombinant (rAra h) 9 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 0 |
| 1616383 | Peanut recombinant (rAra h) 2 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 0 |
| 36660224 | Honey bee dipeptidyl peptidase recombinant (rApi m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 0 |
| 1616935 | Peanut recombinant (rAra h) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.912 | 0 |
| 1988765 | English walnut recombinant (rJug r) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 0 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 13,850 |
| 1988729 | Peach recombinant (rPru p) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.909 | 373,340 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 189,160 |
| 21492310 | Peach natural (nPru p) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 0 |
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 73,550 |
| 1988898 | Peanut recombinant (rAra h) 6 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.905 | 0 |
| 40762076 | Honey bee phospholipase A2 native (nApi m) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 1988191 | Cashew nut recombinant (rAna o) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.904 | 0 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 174,410 |
| 1616436 | Hazelnut recombinant (rCor a) 14 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3025966 | Peach IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 144,700 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 493,640 |
| 1988926 | English walnut recombinant (rJug r) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 1617527 | Honey bee phospholipase A2 recombinant (rApi m) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.898 | 0 |
| 3965040 | Brazil Nut recombinant (rBer e) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.897 | 0 |
| 3965713 | Cashew nut recombinant (rAna o) 3 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.895 | 0 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 1616425 | Codfish recombinant (rGad c) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.894 | 0 |
| 3964733 | Apple recombinant (rMal d) 3 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.891 | 0 |
| 3025103 | Yellow Jacket IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 38,270 |
| 3008386 | Carp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 1617646 | Apple recombinant (rMal d) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 0 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 500,840 |
| 3964698 | Apple recombinant (rMal d) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.887 | 0 |
| 3006451 | Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.885 | 384,870 |
| 3965440 | Hazelnut recombinant (rCor a) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.885 | 0 |
| 1616376 | Apple recombinant (rMal d) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.884 | 0 |
| 3965459 | Wheat recombinant (rTri a) 14 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.881 | 0 |
| 3021226 | Shrimp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 367,710 |
| 37172925 | rJug r 1 Walnut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.879 | 0 |
| 40768462 | Wheat native (nTri a) aA/TI IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 3966203 | Peach recombinant (rPru p) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.877 | 0 |
| 3965763 | Peach recombinant (rPru p) 3 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.876 | 0 |
| 3029646 | Wheat native (nTri a) 19 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 0 |
| 21492313 | Cherry recombinant (rPru av) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 0 |
| 3011841 | English Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 2,380 |
| 3966186 | Wheat recombinant (rTri a) 19 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.874 | 0 |
| 21492312 | Cherry recombinant (rPru av) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 645345 | Shrimp (Penaeus monodon) IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.874 | 0 |
| 40769120 | Wheat native (nTri a) 18 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 647643 | Cashew nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.873 | 0 |
| 647241 | Brazil Nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.870 | 0 |
| 647346 | Codfish IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.870 | 0 |
| 3016358 | Codfish IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 3966468 | Soybean recombinant (rGly m) 4 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.867 | 0 |
| 3964877 | Shrimp tropomyosin recombinant (rPen a) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.867 | 0 |
| 3964761 | Codfish recombinant (rGad c) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.865 | 0 |
| 3015137 | Wheat dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 0 |
| 3024774 | Black Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.864 | 5,070 |
| 3033893 | Apple IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.864 | 68,200 |
| 3966303 | English walnut recombinant (rJug r) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.862 | 0 |
| 40768454 | English Walnut native (nJug r) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 0 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.862 | 0 |
| 3000978 | Cashew nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 0 |
| 40768474 | Shrimp native (nPen m) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 0 |
| 648334 | Honey Bee venom IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.861 | 0 |
| 649585 | Carp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.861 | 0 |
| 42528757 | Wheat native (nTri a) 19+20+21 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.861 | 0 |
| 40768482 | Shrimp native (nPen m) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 40763295 | Common wasp recombinant (rVes v) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 0 |
| 3966268 | English walnut recombinant (rJug r) 3 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.859 | 0 |
| 40768456 | English Walnut native (nJug r) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 0 |
| 37170483 | Brazil nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.858 | 0 |
| 40769114 | Carrot recombinant (rDau c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 3965346 | Honey bee phospholipase A2 recombinant (rApi m) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.857 | 0 |
| 37173157 | rCyp c 1 Carp specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 1617340 | Honey bee recombinant (rApi m) 10 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.855 | 0 |
| 3042351 | Yellow Jacket IgE Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.855 | 0 |
| 40769374 | Common wasp recombinant (rVes v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 0 |
| 3011580 | Brazil Nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 0 |
| 40768475 | Shrimp native (nPen m) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.846 | 0 |
| 40769119 | Shrimp native (nPen i) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.846 | 0 |
| 40764029 | Codfish IgG Ab/IgE total in Serum | LOINC | TRUE | % | 0.846 | 0 |
| 37173203 | rBer e 1 Brazil nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 645873 | Shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.845 | 0 |
| 40760119 | Yellow Jacket IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.844 | 0 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 1,000 |
| 3043915 | Codfish IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.842 | 0 |
| 37172568 | rGly m 4 PR-10, Soy specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3010065 | Yellow Jacket IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 0 |
| 37172617 | rPen a 1 Tropomyosin, Shrimp specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 645137 | Codfish IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.838 | 0 |
| 3042333 | Brazil Nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.838 | 0 |
| 3008543 | Brazilian Rubber Tree IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 1,020 |
| 649225 | Apple IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.836 | 0 |
| 3013598 | Hornet venom IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.835 | 0 |
| 40759319 | Brazil Nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.830 | 0 |
| 3049220 | Codfish IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.825 | 4,730 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.824 | 0 |
| 645915 | Vespula vulgaris venom IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.823 | 0 |
| 1988084 | Cyprinus carpio recombinant (rCyp c) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.823 | 0 |
| 40767674 | Horse recombinant (rEqu c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 0 |
| 3004274 | Wasp venom IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 0 |
| 1616821 | Asian Hornet IgE Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.821 | 0 |
| 3025646 | Apple Tree IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.820 | 0 |
| 40767685 | Anisakis recombinant (rAni s) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.813 | 0 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.813 | 0 |
| 40766187 | European house dust mite recombinant (rDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.812 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6517 | s-om5glie | u/ml | u/ml | 929 | 874 | 61% | name+unit+values | 6.03 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.11] |  | N[392];A[32];H[22] |  | S -Vehnä, rekombinantti (rTri a 19, Omega-5 Gliadin, f416), IgE vasta-aineet |  | Serum |  | Wheat recombinant (rTri a 19) omega-5 gliadin IgE Ab [Units/volume] in Serum |
| 6518 | s-om5glie |  |  | 599 | 562 | 39% | name+values | 64.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[150] | BELOW 52% | S -Vehnä, rekombinantti (rTri a 19, Omega-5 Gliadin, f416), IgE vasta-aineet |  | Serum |  | Wheat recombinant (rTri a 19) omega-5 gliadin IgE Ab [Units/volume] in Serum |
| 6519 | s-ranao3e | u/ml | u/ml | 549 | 495 | 81% | name+unit+values | 2.19 | [0, 0, 0, 0.01, 0.02, 0.05, 0.21, 1.21, 9.48] |  | N[91];A[74];H[72] |  | S -Cashewpähkinä, rekombinantti (rAna o 3, f443), IgE vasta-aineet |  | Serum |  | Cashew nut recombinant (rAna o 3) IgE Ab [Units/volume] in Serum |
| 6520 | s-ranao3e |  |  | 125 | 117 | 19% | name+values | 48 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] |  |  | BELOW 36% | S -Cashewpähkinä, rekombinantti (rAna o 3, f443), IgE vasta-aineet |  | Serum |  | Cashew nut recombinant (rAna o 3) IgE Ab [Units/volume] in Serum |
| 6521 | s-rapim1e | u/ml | u/ml | 250 | 231 | 77% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.18] |  | N[69];A[15];H[6] |  | S -Mehiläinen, rekombinantti (rApi m 1 Phospholipase A2, i208), IgE vasta-aineet |  | Serum |  | Honey bee venom recombinant (rApi m 1) phospholipase A2 IgE Ab [Units/volume] in Serum |
| 6522 | s-rarah1e | u/ml | u/ml | 340 | 326 | 48% | name+unit+values | 6.18 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.5] |  | N[12];A[34] |  | S -Maapähkinä, rekombinantti (rAra h 1, f422), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 1) IgE Ab [Units/volume] in Serum |
| 6523 | s-rarah1e |  |  | 367 | 349 | 52% | name+values | 67.57 | [0, 0, 0, 0, 0, 0, 0, 0, 0.04] |  | N[153];A[8] | BELOW 56% | S -Maapähkinä, rekombinantti (rAra h 1, f422), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 1) IgE Ab [Units/volume] in Serum |
| 6524 | s-rarah2e | u/ml | u/ml | 928 | 767 | 69% | name+unit+values | 2.37 | [0, 0, 0, 0.01, 0.02, 0.03, 0.16, 1.34, 16.9] |  | N[198];A[115];H[119] |  | S -Maapähkinä, rekombinantti (rAra h 2, f423), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 2) IgE Ab [Units/volume] in Serum |
| 6525 | s-rarah2e |  |  | 408 | 383 | 31% | name+values | 64.95 | [0, 0, 0, 0, 0, 0, 0.01, 0.1, 1.05] |  | N[142];A[23] | BELOW 52% | S -Maapähkinä, rekombinantti (rAra h 2, f423), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 2) IgE Ab [Units/volume] in Serum |
| 6526 | s-rarah3e | u/ml | u/ml | 332 | 319 | 47% | name+unit+values | 6.33 | [0, 0, 0, 0.01, 0.01, 0.02, 0.02, 0.06, 0.25] |  | N[13];A[27] |  | S -Maapähkinä, rekombinantti (rAra h 3, f424), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 3) IgE Ab [Units/volume] in Serum |
| 6527 | s-rarah3e |  |  | 368 | 347 | 53% | name+values | 70.65 | [0, 0, 0, 0, 0, 0, 0, 0.01, 0.04] |  | N[153];A[7] | BELOW 59% | S -Maapähkinä, rekombinantti (rAra h 3, f424), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 3) IgE Ab [Units/volume] in Serum |
| 6528 | s-rarah6e | u/ml | u/ml | 480 | 385 | 76% | name+unit+values | 0.21 | [0, 0, 0.01, 0.01, 0.02, 0.04, 0.15, 1.96, 16.9] |  | N[207];A[30];H[94] |  | S -Maapähkinä, rekombinantti (rAra h 6, f447), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 6) IgE Ab [Units/volume] in Serum |
| 6529 | s-rarah6e |  |  | 153 | 147 | 24% | name+values | 37.25 | [0, 0, 0, 0, 0, 0, 0, 0.02, 0.37] |  | N[44];A[10] | BELOW 24% | S -Maapähkinä, rekombinantti (rAra h 6, f447), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 6) IgE Ab [Units/volume] in Serum |
| 6530 | s-rarah8e | u/ml | u/ml | 265 | 247 | 56% | name+unit+values | 4.91 | [0, 0.04, 0.27, 0.9, 2.21, 3.71, 6.99, 12, 21.1] |  | N[9];A[137];H[18] |  | S -Maapähkinä, rekombinantti (rAra h 8 PR-10, f352), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 8) IgE Ab [Units/volume] in Serum |
| 6531 | s-rarah8e |  |  | 209 | 207 | 44% | name | 88.04 |  |  | N[107];A[19] | BELOW 70% | S -Maapähkinä, rekombinantti (rAra h 8 PR-10, f352), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 8) IgE Ab [Units/volume] in Serum |
| 6532 | s-rarah9e | u/ml | u/ml | 311 | 297 | 47% | name+unit+values | 4.82 | [0, 0, 0, 0.01, 0.01, 0.02, 0.05, 0.2, 0.86] |  | N[12];A[33];H[12] |  | S -Maapähkinä, rekombinantti (rAra h 9 LTP, f427), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 9) IgE Ab [Units/volume] in Serum |
| 6533 | s-rarah9e |  |  | 344 | 331 | 53% | name+values | 69.48 | [0, 0, 0, 0, 0, 0, 0, 0.01, 0.14] |  | N[149] | BELOW 57% | S -Maapähkinä, rekombinantti (rAra h 9 LTP, f427), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 9) IgE Ab [Units/volume] in Serum |
| 6534 | s-rbere1e | u/ml | u/ml | 455 | 421 | 86% | name+unit+values | 0 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.02, 0.05, 0.21] |  | N[99];A[14];H[21] |  | S -Parapähkinä, rekombinantti (rBer e 1, f354), IgE vasta-aineet |  | Serum |  | Brazil nut recombinant (rBer e 1) IgE Ab [Units/volume] in Serum |
| 6535 | s-rcora1e | u/ml | u/ml | 267 | 261 | 80% | name+unit+values | 2.62 | [0, 0.45, 1.33, 2.77, 4.99, 8.9, 15.8, 24.8, 38.5] |  | N[8];A[181];H[12] |  | S -Hasselpähkinä, rekombinantti (rCor a 1 PR-10, f428), IgE vasta-aineet |  | Serum |  | Hazelnut recombinant (rCor a 1) IgE Ab [Units/volume] in Serum |
| 6536 | s-rcora8e | u/ml | u/ml | 401 | 394 | 66% | name+unit+values | 4.49 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.07, 0.28] |  | N[63];A[30] |  | S -Hasselpähkinä, rekombinantti (rCor a 8 LTP, f425), IgE vasta-aineet |  | Serum |  | Hazelnut recombinant (rCor a 8) IgE Ab [Units/volume] in Serum |
| 6537 | s-rcora8e |  |  | 209 | 193 | 34% | name+values | 59.33 | [0, 0, 0, 0, 0, 0, 0, 0, 0.13] |  | N[14] | BELOW 54% | S -Hasselpähkinä, rekombinantti (rCor a 8 LTP, f425), IgE vasta-aineet |  | Serum |  | Hazelnut recombinant (rCor a 8) IgE Ab [Units/volume] in Serum |
| 6538 | s-rcora9e | u/ml | u/ml | 459 | 436 | 76% | name+unit+values | 4.58 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.2, 1.71] |  | N[274];A[13];H[55] |  | S -Hasselpähkinä, rekombinantti (rCor a 9, f440), IgE vasta-aineet |  | Serum |  | Hazelnut recombinant (rCor a 9) IgE Ab [Units/volume] in Serum |
| 6539 | s-rcora9e |  |  | 145 | 131 | 24% | name | 91.03 |  |  | N[16] | BELOW 81% | S -Hasselpähkinä, rekombinantti (rCor a 9, f440), IgE vasta-aineet |  | Serum |  | Hazelnut recombinant (rCor a 9) IgE Ab [Units/volume] in Serum |
| 6540 | s-rcypc1e | u/ml | u/ml | 163 | 157 | 79% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.02, 0.05, 0.42, 3.52] |  | N[37];A[28];H[7] |  | S -Karppi, rekombinantti (rCyp c 1, f355), IgE vasta-aineet |  | Serum |  | Carp recombinant (rCyp c 1) IgE Ab [Units/volume] in Serum |
| 6541 | s-rgadc1e | u/ml | u/ml | 173 | 168 | 74% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.01, 0.03, 0.31, 2.51] |  | N[41];A[22];H[9] |  | S -Turska, rekombinantti (rGad c 1, f426), IgE vasta-aineet |  | Serum |  | Codfish recombinant (rGad c 1) IgE Ab [Units/volume] in Serum |
| 6542 | s-rglym4e | u/ml | u/ml | 286 | 263 | 74% | name+unit+values | 0.7 | [0, 0.01, 0.08, 0.53, 1.41, 2.38, 5.42, 12.1, 29.6] |  | N[61];A[104];H[73] |  | S -Soijapapu, rekombinantti (rGly m 4 PR-10, f353), IgE vasta-aineet |  | Serum |  | Soybean recombinant (rGly m 4) IgE Ab [Units/volume] in Serum |
| 6543 | s-rglym4e |  |  | 103 | 103 | 26% | name | 77.67 |  |  | N[32];A[16] | BELOW 70% | S -Soijapapu, rekombinantti (rGly m 4 PR-10, f353), IgE vasta-aineet |  | Serum |  | Soybean recombinant (rGly m 4) IgE Ab [Units/volume] in Serum |
| 6544 | s-rhevb1e | u/ml | u/ml | 105 | 105 | 81% | name+unit+values | 1.9 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.04] |  | N[48] |  | S -Latex, MBP-fuusioproteiini, rekombinantti (rHev b 1, k215), IgE vasta-aineet |  | Serum |  | Latex recombinant (rHev b 1) IgE Ab [Units/volume] in Serum |
| 6545 | s-rhevb5e | u/ml | u/ml | 102 | 101 | 82% | name+unit+values | 2.94 | [0, 0, 0, 0, 0, 0, 0, 0.01, 0.05] |  | N[46] |  | S -Latex, MBP-fuusioproteiini, rekombinantti (rHev b 5, k218), IgE vasta-aineet |  | Serum |  | Latex recombinant (rHev b 5) IgE Ab [Units/volume] in Serum |
| 6546 | s-rjugr1e | u/ml | u/ml | 555 | 503 | 83% | name+unit+values | 2.7 | [0, 0, 0, 0.01, 0.01, 0.02, 0.08, 0.56, 8.26] |  | N[116];A[55];H[57] |  | S -Saksanpähkinä, rekombinantti (rJug r 1, f441), IgE vasta-aineet |  | Serum |  | Walnut recombinant (rJug r 1) IgE Ab [Units/volume] in Serum |
| 6547 | s-rjugr1e |  |  | 116 | 112 | 17% | name+values | 37.07 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] |  | N[8] | BELOW 25% | S -Saksanpähkinä, rekombinantti (rJug r 1, f441), IgE vasta-aineet |  | Serum |  | Walnut recombinant (rJug r 1) IgE Ab [Units/volume] in Serum |
| 6548 | s-rjugr3e | u/ml | u/ml | 324 | 318 | 83% | name+unit+values | 3.4 | [0, 0, 0.01, 0.01, 0.02, 0.04, 0.1, 0.36, 1.6] |  | N[78];A[44];H[19] |  | S -Saksanpähkinä, rekombinantti (rJug r 3, f442), IgE vasta-aineet |  | Serum |  | Walnut recombinant (rJug r 3) IgE Ab [Units/volume] in Serum |
| 6549 | s-rmald3e | u/ml | u/ml | 305 | 298 | 90% | name+unit+values | 1.31 | [0, 0, 0, 0.01, 0.01, 0.02, 0.03, 0.08, 0.69] |  | N[115];A[35];H[8] |  | S -Omena, rekombinantti (rMal d 3, f435), IgE vasta-aineet |  | Serum |  | Apple recombinant (rMal d 3) IgE Ab [Units/volume] in Serum |
| 6550 | s-rpena1e | u/ml | u/ml | 190 | 186 | 82% | name+unit+values | 1.58 | [0, 0, 0, 0, 0, 0.01, 0.02, 0.04, 0.14] |  | N[59];A[13] |  | S -Katkarapu, rekombinantti (rPen a 1,tropomyosin, f351), IgE vasta-aineet |  | Serum |  | Shrimp recombinant (rPen a 1) tropomyosin IgE Ab [Units/volume] in Serum |
| 6551 | s-rprup3e | u/ml | u/ml | 414 | 401 | 94% | name+unit+values | 0.97 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.04, 0.1, 0.6] |  | N[202];A[37];H[14] |  | S -Persikka, rekombinantti (rPru p 3 LTP, f420), IgE vasta-aineet |  | Serum |  | Peach recombinant (rPru p 3) IgE Ab [Units/volume] in Serum |
| 6552 | s-rtri14e | u/ml | u/ml | 161 | 158 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.01, 0.01, 0.04] |  | N[100] |  | S -Vehnä, rekombinantti (rTri a 14, f433), IgE vasta-aineet |  | Serum |  | Wheat recombinant (rTri a 14) IgE Ab [Units/volume] in Serum |
| 6553 | s-rvesv1e | u/ml | u/ml | 370 | 327 | 87% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.04, 0.08, 0.48] |  | N[85];A[34];H[10] |  | S -Ampiaisen myrkky, rekombinantti (rVes v 1 Phospholipase A1, i211), IgE vasta-aineet |  | Serum |  | Yellow jacket venom recombinant (rVes v 1) phospholipase A1 IgE Ab [Units/volume] in Serum |
| 6554 | s-rvesv5e | u/ml | u/ml | 372 | 327 | 85% | name+unit+values | 0.27 | [0, 0.01, 0.03, 0.08, 0.23, 0.57, 1.38, 2.95, 6.9] |  | N[61];A[127];H[41] |  | S -Ampiainen, rekombinantti (rVes v 5, i209), IgE vasta-aineet |  | Serum |  | Yellow jacket venom recombinant (rVes v 5) IgE Ab [Units/volume] in Serum |

