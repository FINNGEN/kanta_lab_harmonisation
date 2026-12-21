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
Here is group 139.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3014455 | Brucella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3018268 | Fasciola hepatica Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3038177 | Helicobacter pylori Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 349,210 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,000 |
| 3966363 | PML Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 280,910 |
| 3044866 | Ovary Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3034702 | Rabies virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 559,850 |
| 3007566 | Smooth muscle Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 100,280 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.980 | 85,270 |
| 3045792 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.977 | 192,760 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.970 | 4,390 |
| 3030628 | Neuronal nuclear type 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.970 | 5,380 |
| 3037040 | Brucella sp IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3000502 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3035128 | Brucella sp Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.957 | 1,110 |
| 3005413 | Rabies virus Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 0 |
| 40761127 | Rabies virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3043060 | Rabies virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 9,620 |
| 3013058 | Helicobacter pylori IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 135,490 |
| 3033976 | Brucella sp IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.949 | 0 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.947 | 3,200 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 0 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.945 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 117,310 |
| 3033682 | Smooth muscle Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.944 | 117,990 |
| 3965906 | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.942 | 0 |
| 3018803 | Fasciola sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 2,920 |
| 3032813 | Neuronal nuclear type 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 6,720 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.934 | 0 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 0 |
| 36204148 | Brucella sp Ab [Titer] in Serum by Plate agglutination | LOINC | TRUE | 1 | 0.932 | 0 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 7,356,980 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.931 | 1,116,270 |
| 3038497 | Brucella sp Ab [Titer] in Serum by Tube agglutination | LOINC | TRUE | 1 | 0.931 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.931 | 0 |
| 40766136 | Smith extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3017697 | Brucella sp Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.930 | 0 |
| 3045604 | Chlamydia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.929 | 0 |
| 3045054 | Neuronal nuclear type 2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.928 | 9,460 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.928 | 1,058,290 |
| 3020543 | Brucella melitensis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 0 |
| 3029756 | Neuronal nuclear type 2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.928 | 2,450 |
| 3017071 | Smith extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 7,790 |
| 3022474 | Helicobacter pylori IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 9,400 |
| 3965644 | Contactin-associated protein 2 Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.927 | 0 |
| 3003802 | Brucella abortus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.926 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.926 | 0 |
| 3016759 | Leptospira sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.924 | 5,170 |
| 3031698 | Neuronal nuclear type 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.923 | 0 |
| 646192 | Fasciola hepatica Ab [Measurement] in Serum | LOINC | FALSE |  | 0.922 | 0 |
| 3036352 | Purkinje cells Ab [Presence] in Serum | LOINC | TRUE |  | 0.922 | 4,390 |
| 3003332 | Smith extractable nuclear Ab+Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 73,490 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.921 | 0 |
| 3006823 | Fasciola sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3037948 | Fasciola hepatica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 645392 | Leucine-rich glioma-inactivated protein 1 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.919 | 0 |
| 3015171 | Extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 12,570 |
| 3966527 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab in Serum by Immunoassay | LOINC | TRUE | % | 0.919 | 0 |
| 3026325 | Ovary Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.918 | 0 |
| 3011945 | Helicobacter pylori IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 4,720 |
| 1175310 | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.917 | 0 |
| 3023388 | Rabies virus Ab [Units/volume] in Tissue | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3022930 | Smith extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.916 | 1,090 |
| 648182 | Rabies virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 0 |
| 37019604 | Brucella sp Ab [Titer] in Serum by Immunocapture agglutination | LOINC | TRUE | 1 | 0.914 | 0 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.913 | 2,420 |
| 3053270 | Smooth muscle IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 3,120 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.912 | 0 |
| 3026652 | Mitochondria Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.911 | 93,950 |
| 3001263 | Smith extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 71,910 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 1091099 | Spermatozoa IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.909 | 0 |
| 3007440 | Rickettsia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 0 |
| 3001770 | Rabies virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 42529116 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 3030077 | Nuclear Ab [Titer] in Serum by Hep2 substrate | LOINC | TRUE | 1 | 0.907 | 211,240 |
| 3010131 | Rabies virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 3005011 | Chlamydia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 3032188 | Neuronal nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 8,290 |
| 42868443 | Neuronal nuclear type 2 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.902 | 0 |
| 3043988 | Spermatozoa IgG Ab [Presence] in Semen | LOINC | TRUE |  | 0.902 | 0 |
| 1175157 | Contactin-associated protein 2 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.900 | 0 |
| 646508 | Rickettsia sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3012626 | Fasciola hepatica Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.900 | 0 |
| 3026193 | Helicobacter pylori Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 4,800 |
| 42529117 | Contactin-associated protein 2 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 40766272 | Smith extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.899 | 0 |
| 3003927 | Nuclear Ab [Titer] in Synovial fluid | LOINC | TRUE | 1 | 0.898 | 0 |
| 3017421 | Leptospira sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 648570 | Contactin-associated protein 2 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.896 | 0 |
| 3965665 | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.895 | 0 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.895 | 3,270 |
| 3007165 | Listeria monocytogenes Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.895 | 0 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3012379 | Pseudorabies virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 242,680 |
| 3017304 | Leptospira sp Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.893 | 0 |
| 3004694 | Fasciola sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 11,440 |
| 3050945 | Nuclear pore protein gp210 Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 42869324 | Rabies virus Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.890 | 0 |
| 3003721 | Smooth muscle Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 18,430 |
| 649557 | sp100 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.890 | 0 |
| 3036743 | Cow milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.890 | 2,760 |
| 3008616 | Leptospira sp Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.889 | 0 |
| 3036648 | Ovary Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 36660239 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.887 | 0 |
| 3007919 | Fasciola sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.886 | 0 |
| 648413 | Listeria monocytogenes Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 40766088 | Smooth muscle Ab [Titer] in Body fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.886 | 0 |
| 40759355 | Cow milk IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.885 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 190,210 |
| 646367 | Leptospira sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.884 | 0 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.884 | 1,077,500 |
| 3018904 | Nuclear Ab [Titer] in Pleural fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 3037889 | Nuclear Ab.histone reactive [Presence] in Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3018359 | Ovary Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 0 |
| 40760043 | Fasciola hepatica Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.882 | 0 |
| 3047007 | Chlamydophila sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 190,160 |
| 646401 | Chlamydia sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 648544 | Smooth muscle Ab [Measurement] in Serum | LOINC | FALSE |  | 0.878 | 0 |
| 36660386 | Contactin-associated protein 2 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.878 | 0 |
| 3017095 | Rickettsia spotted fever group Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 0 |
| 40760042 | Fasciola hepatica Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 42529109 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.877 | 2,890 |
| 3051620 | Helicobacter pylori IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.877 | 12,350 |
| 3011561 | Rickettsia sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 3026914 | Purkinje cells Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.876 | 3,570 |
| 3021760 | Rickettsia rickettsii Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3009996 | Purkinje cells Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.875 | 2,090 |
| 645126 | Helicobacter pylori Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 3014277 | Listeria monocytogenes Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.874 | 0 |
| 3011436 | Histone Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 68,630 |
| 40762159 | sp100 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3018870 | Pancreatic islet cell Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 35,930 |
| 3006605 | Rickettsia typhus group Ab [Presence] in Serum | LOINC | TRUE |  | 0.871 | 0 |
| 3034927 | Smooth muscle Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.871 | 0 |
| 648332 | Nuclear pore protein gp210 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.870 | 0 |
| 3017816 | Listeria sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 42529526 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.869 | 0 |
| 40763578 | Helicobacter pylori IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.869 | 0 |
| 3027696 | Helicobacter pylori Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.868 | 0 |
| 3023871 | Helicobacter pylori IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.867 | 105,650 |
| 3039425 | Mitochondria M2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.867 | 0 |
| 3024423 | Cow milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 1989665 | Leptospira sp Ab panel - Serum by Agglutination | LOINC | TRUE |  | 0.865 | 0 |
| 3025390 | Chlamydia trachomatis Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 1,300 |
| 645154 | Ovary Ab [Measurement] in Serum | LOINC | FALSE |  | 0.864 | 0 |
| 3019530 | Chlamydia sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3017627 | Rickettsia spotted fever group Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.863 | 0 |
| 3029612 | Listeria sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 0 |
| 3017833 | Leptospira sp Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.861 | 1,380 |
| 40766017 | Mitochondria M5 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.861 | 0 |
| 3009519 | Leptospira interrogans Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 0 |
| 3037623 | Mitochondria Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.859 | 0 |
| 3018388 | Rickettsia spotted fever group Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.858 | 0 |
| 645566 | Listeria sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.858 | 0 |
| 3040418 | Listeria monocytogenes H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.858 | 0 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.857 | 0 |
| 3016273 | Islet cell 512 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.857 | 14,660 |
| 3025569 | Chlamydia sp IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.857 | 0 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.857 | 0 |
| 3014575 | Rickettsia honei Ab [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3004596 | Chlamydia sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3017234 | Chlamydia sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.856 | 0 |
| 3023296 | Striated muscle Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.856 | 17,270 |
| 3043348 | Spermatozoa IgG Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.855 | 0 |
| 40759751 | Mitochondria M2 IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.855 | 0 |
| 3022357 | Leptospira sp Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.855 | 0 |
| 1176350 | Leucine-rich glioma-inactivated protein 1 Ab [Titer] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.854 | 0 |
| 3016664 | Ovary IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.854 | 0 |
| 3964668 | Contactin-associated protein 2 Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.853 | 0 |
| 3020171 | HIV 1+2 Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.852 | 66,000 |
| 3021808 | Rickettsia (Proteus OX2) Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 0 |
| 36031674 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.851 | 0 |
| 40765865 | Goat milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.851 | 0 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.851 | 6,461,530 |
| 42868647 | JC virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.851 | 39,110 |
| 36660141 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.850 | 6,130 |
| 3005257 | Leptospira sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 0 |
| 40759390 | Goat milk IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.849 | 0 |
| 46235544 | Chlamydia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.847 | 0 |
| 3036703 | Ma+Ta Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 1,260 |
| 42529110 | Contactin-associated protein 2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.846 | 1,720 |
| 3039255 | Listeria monocytogenes H1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.845 | 0 |
| 42529057 | PML IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.843 | 0 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.842 | 76,260 |
| 1175495 | Contactin-associated protein 2 Ab [Titer] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.841 | 0 |
| 1091179 | Spermatozoa IgA+IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.841 | 0 |
| 40762151 | Cow whey IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.841 | 0 |
| 40759540 | Cow whey IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.840 | 0 |
| 40766090 | Smooth muscle Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.840 | 0 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 471,230 |
| 3046283 | Spermatozoa IgM Ab [Presence] in Semen | LOINC | TRUE |  | 0.839 | 0 |
| 3011766 | Ovary Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 3015266 | Ovary IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 0 |
| 3038680 | Listeria monocytogenes O1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.838 | 0 |
| 40759837 | Islet cell 512 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 11,800 |
| 42529062 | Nuclear pore protein gp210 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.838 | 0 |
| 3004664 | Listeria sp Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.838 | 0 |
| 42529525 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 0 |
| 3045101 | Pancreatic islet cell IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 1,270 |
| 649058 | Ovary IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 3042824 | Spermatozoa IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.834 | 0 |
| 42868725 | Islet cell 512 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.834 | 0 |
| 3016484 | Bebaru virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.833 | 0 |
| 646134 | Purkinje cells Ab [Measurement] in Serum | LOINC | FALSE |  | 0.832 | 0 |
| 3025641 | Purkinje cells Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.832 | 4,060 |
| 3014995 | M Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.831 | 2,860 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.831 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.829 | 10,660 |
| 3043733 | Spermatozoa IgA Ab [Presence] in Semen | LOINC | TRUE |  | 0.828 | 0 |
| 3043295 | Pancreatic islet cell Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.828 | 0 |
| 3966229 | Ma2 Antibody [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.827 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 1,610 |
| 36031259 | Leucine-rich glioma-inactivated protein 1 Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.827 | 0 |
| 3013637 | Mi-2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 15,100 |
| 42528687 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.824 | 0 |
| 1002162 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.824 | 2,130 |
| 36660199 | Contactin-associated protein 2 IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.823 | 1,390 |
| 1091215 | Spermatozoa IgA Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.823 | 0 |
| 3003294 | Goat milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.820 | 0 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.819 | 2,060 |
| 3031080 | HIV 1+2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 0 |
| 40766044 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.819 | 0 |
| 40759653 | Insulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 0 |
| 1988614 | Sheep milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.818 | 0 |
| 36031343 | sp100 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 0 |
| 40759855 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.816 | 0 |
| 3010021 | HIV 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.815 | 0 |
| 3038357 | Casein IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.814 | 12,210 |
| 3049147 | HIV 1+O+2 Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 1,421,390 |
| 3035745 | Spermatozoa IgG Ab [Units/volume] in Semen | LOINC | TRUE | 10*3.[arb'U]/L | 0.813 | 0 |
| 3021418 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.812 | 0 |
| 36031587 | Nuclear pore protein gp210 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.811 | 0 |
| 3013223 | Purkinje cells Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.811 | 0 |
| 21492993 | HIV 1+2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.809 | 22,120 |
| 36032198 | Contactin-associated protein 2 Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.809 | 0 |
| 649289 | Pancreatic islet cell Ab [Measurement] in Serum | LOINC | FALSE |  | 0.809 | 0 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.809 | 676,320 |
| 3052549 | Spermatozoa IgG Ab/Spermatozoa in Serum by Immunobead | LOINC | TRUE | % | 0.808 | 4,240 |
| 37474138 | Contactin-associated protein-like 2 IgG antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.808 | 0 |
| 649306 | HIV 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.808 | 0 |
| 37474139 | Contactin-associated protein-like 2 IgG antibody in cerebrospinal fluid semi-quantitative result | SNOMED | FALSE |  | 0.808 | 0 |
| 21494711 | Islet cell 512 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.806 | 2,420 |
| 648416 | Islet cell 512 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.805 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.804 | 0 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.802 | 3,540 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.802 | 1,444,800 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 1470023 | Contactin-associated protein 1 Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.800 | 0 |
| 3017242 | Casein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.800 | 0 |
| 3038491 | Purkinje cells Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.799 | 2,690 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.799 | 0 |
| 3031705 | Inflammatory bowel disease Ab panel - Serum | LOINC | TRUE |  | 0.798 | 1,120 |
| 3006486 | P Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.798 | 0 |
| 3026986 | P1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 2,420 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.796 | 280,480 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 3021330 | Testes IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.794 | 0 |
| 37172806 | sp100 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.794 | 0 |
| 3964991 | Contactin-associated protein 1 IgG Ab [Presence] in Serum or Plasma by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.793 | 0 |
| 3009143 | Ax Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.789 | 98,550 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.789 | 0 |
| 3022539 | Spermatozoa Ab [Presence] in Serum | LOINC | TRUE |  | 0.788 | 0 |
| 42529063 | sp100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.788 | 0 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 0.785 | 14,560 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.785 | 35,540 |
| 649111 | JC virus DNA [Measurement] in Blood | LOINC | FALSE |  | 0.784 | 0 |
| 3035640 | Getah virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.783 | 0 |
| 40760081 | Ovary IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.782 | 0 |
| 40764093 | Cow milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.779 | 0 |
| 3016669 | Influenza virus A Ab [Presence] in Serum | LOINC | TRUE |  | 0.779 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.778 | 0 |
| 3035923 | BK virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.776 | 0 |
| 3028989 | Influenza virus Ab [Titer] in Serum | LOINC | FALSE |  | 0.775 | 0 |
| 37172714 | HMGCR (3-hydroxy-3-methylglutaryl-coenzyme A reductase) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.773 | 0 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 7,470 |
| 3043632 | Herpes virus 8 Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 0 |
| 3006117 | Myelin associated glycoprotein Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.767 | 0 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.767 | 0 |
| 36204263 | JC virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.766 | 0 |
| 3016650 | Hepatitis A virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.765 | 637,090 |
| 3043538 | Influenza virus A+B Ab [Presence] in Serum | LOINC | TRUE |  | 0.764 | 0 |
| 3018696 | Sindbis virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.763 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.762 | 83,730 |
| 3046440 | Herpes virus 6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.761 | 0 |
| 3038427 | Herpes virus 8 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3044430 | Adenovirus Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3041069 | Gliadin Ab [Presence] in Serum | LOINC | TRUE |  | 0.757 | 0 |
| 3004270 | JC virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.755 | 4,750 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.752 | 9,020 |
| 648040 | JC virus DNA [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.751 | 0 |
| 3041301 | Herpes virus 6 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.749 | 14,980 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.741 | 12,760 |
| 3039163 | Nuclear membrane pores nuclear Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.738 | 7,140 |
| 3041395 | Nucleosome Ab [Presence] in Serum | LOINC | TRUE |  | 0.738 | 0 |
| 44807322 | Testis specific IgG antibody measurement | SNOMED | TRUE |  | 0.736 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 13,030 |
| 3036055 | Teichoate Ab [Presence] in Serum | LOINC | TRUE |  | 0.732 | 0 |
| 3039495 | Lysozyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.732 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.731 | 12,370 |
| 40766205 | BK virus DNA [Presence] in Blood | LOINC | TRUE |  | 0.730 | 7,370 |
| 3045594 | Spermatozoa IgM Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.729 | 0 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.729 | 0 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.729 | 7,730 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.728 | 0 |
| 3020811 | Streptococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.727 | 2,240 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.727 | 1,130 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.727 | 72,570 |
| 3043877 | Spermatozoa IgA Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.726 | 0 |
| 4045328 | Measurement of testis antibody | SNOMED | TRUE |  | 0.726 | 0 |
| 645974 | Neutrophil Ab [Measurement] in Serum | LOINC | FALSE |  | 0.724 | 0 |
| 3050919 | Nuclear membrane pores nuclear Ab pattern [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.724 | 15,020 |
| 645273 | Saccharopolyspora rectivirgula Ab [Measurement] in Serum | LOINC | FALSE |  | 0.722 | 0 |
| 3014613 | Neutrophil associated Ab [Identifier] in Serum | LOINC | TRUE |  | 0.722 | 0 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.721 | 9,140 |
| 3007670 | Neutrophil Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.720 | 0 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.716 | 0 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.716 | 20,350 |
| 3046725 | Actinomyces sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.708 | 0 |
| 3007370 | Saccharopolyspora rectivirgula Ab [Presence] in Serum | LOINC | TRUE |  | 0.707 | 8,120 |
| 649103 | Teichoate Ab [Measurement] in Serum | LOINC | FALSE |  | 0.703 | 0 |
| 3026480 | Teichoate Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.702 | 0 |
| 3008752 | Teichoate Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.700 | 0 |
| 40769532 | Skin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.699 | 0 |
| 3010312 | Streptococcus sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.696 | 2,692,210 |
| 40769531 | Skin Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.682 | 0 |
| 3017005 | Myelin associated glycoprotein Ab [Presence] in Serum | LOINC | TRUE |  | 0.679 | 1,330 |
| 35958419 | HMGCR (3-hydroxy-3-methylglutaryl-CoA reductase) gene variant measurement | OMOP Genomic | FALSE |  | 0.666 | 0 |
| 3009336 | Hydroxymethylglutaryl CoA lyase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.664 | 0 |
| 3017460 | Acyl CoA dehydrogenase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.662 | 0 |
| 646477 | Myelin associated glycoprotein Ab [Measurement] in Serum | LOINC | FALSE |  | 0.660 | 0 |
| 3037408 | Myelin associated glycoprotein Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.656 | 1,260 |
| 3007098 | Appearance of Serum | LOINC | TRUE |  | 0.654 | 1,236,550 |
| 3019208 | Myelin associated glycoprotein Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.651 | 1,710 |
| 3049325 | Muscle specific receptor tyrosine kinase Ab [Presence] in Serum | LOINC | TRUE |  | 0.650 | 71,380 |
| 37171348 | Skin antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.649 | 0 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.646 | 6,120 |
| 3041038 | Zinc finger protein of the cerebellum 4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.644 | 0 |
| 3017536 | Myelin associated glycoprotein IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.644 | 0 |
| 3029768 | Myelin associated glycoprotein Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.642 | 0 |
| 647614 | Myelin basic protein Ab [Measurement] in Serum | LOINC | FALSE |  | 0.639 | 0 |
| 3033740 | Microorganism or agent identified in Specimen | LOINC | TRUE |  | 0.607 | 132,650 |
| 1091719 | Skin IgG Ab [Presence] in Serum by Human split skin substrate | LOINC | TRUE |  | 0.605 | 0 |
| 3012013 | Amoeba identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.597 | 0 |
| 37020422 | Microorganism gene detected [Presence] by Molecular method | LOINC | TRUE |  | 0.596 | 0 |
| 3006568 | Epidermis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.596 | 0 |
| 648000 | Epidermis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.596 | 0 |
| 36770176 | Skin | Cancer Modifier | TRUE |  | 0.592 | 0 |
| 4195504 | Serum appearance | SNOMED | TRUE |  | 0.590 | 0 |
| 3034384 | Amoeba identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.581 | 0 |
| 37020700 | Microorganism resistance mutation detected [Presence] by Molecular method | LOINC | TRUE |  | 0.575 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6303 | !pak.maitoigavasta-aineet | % | % | 131 | 130 | 89% | name+unit+values | 0 | [0.6, 0.8, 1.2, 1.9, 2.8, 3.9, 5.2, 9.1, 16.6] |  | N[94];A[37] |  |  |  |  |  | Cow milk IgA Ab [Ratio] in Serum |
| 6304 | !pak.maitoiggvasta-aineet | % | % | 145 | 144 | 100% | name+unit+values | 0 | [1, 1.6, 2.4, 3.2, 4.3, 5.9, 8.4, 13.2, 27.7] |  | N[130];A[15] |  |  |  |  |  | Cow milk IgG Ab [Ratio] in Serum |
| 6305 | -ana |  |  | 169 | 162 | 89% | name | 100 |  |  |  | BELOW 43% | -Tuma, vasta-aineet |  |  |  | Nuclear Ab in Serum |
| 6306 | -mikrobi-x,vasta-aineet |  |  | 331 | 189 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism Ab |
| 6307 | b-jcvab |  |  | 187 | 97 | 100% | name | 100 |  |  | A[9] | POS 18%, NEG 52% |  | JC-virus, vasta-aineet | Blood |  | JC polyomavirus Ab [Presence] in Blood |
| 6308 | keliakiavasta-aineet |  |  | 299 | 283 | 100% | name | 100 |  |  |  |  |  |  |  |  | Celiac disease Ab panel - Serum |
| 6309 | li-casp2ab |  |  | 114 | 112 | 100% | name | 100 |  |  |  | NEG 93% | Li-CASPR2, vasta-aineet |  | Cerebrospinal fluid |  | Contactin-associated protein-like 2 Ab [Presence] in Cerebral spinal fluid |
| 6310 | li-lgi1ab |  |  | 120 | 116 | 100% | name | 100 |  |  |  | NEG 91% | Li-LGI1, vasta-aineet |  | Cerebrospinal fluid |  | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Cerebral spinal fluid |
| 6311 | s-ana | titre | titre | 23310 | 17027 | 26% | name+unit+values | 1.56 | [80, 160, 160, 320, 320, 320, 400, 1280, 1280] | AF[0,320] AM[0,320] MF[,320] MM[,320] | N[4373];A[4463];H[2121] |  | S -Tuma, vasta-aineet |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 6312 | s-ana |  |  | 67305 | 52544 | 74% | name | 100 |  | AF[0,320] AM[0,320] MF[,320] MM[,320] | N[19249];A[704];H[139] | POS 2%, NEG 22%, ABOVE <1%, BELOW 67% | S -Tuma, vasta-aineet |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 6313 | s-brucab |  |  | 259 | 221 | 92% | name | 100 |  |  | N[111] | NEG 2%, BELOW 85% | S -Brucella, vasta-aineet |  | Serum |  | Brucella sp Ab [Titer] in Serum |
| 6314 | s-casp2ab |  |  | 139 | 135 | 100% | name | 100 |  |  |  | NEG 71%, BELOW 21% | S -CASPR2, vasta-aineet |  | Serum |  | Contactin-associated protein-like 2 Ab in Serum |
| 6315 | s-chlaab |  |  | 981 | 627 | 100% | name | 100 |  |  | N[50] |  | S -Chlamydia, vasta-aineet |  | Serum |  | Chlamydia sp Ab in Serum |
| 6316 | s-crmp5ab |  |  | 179 | 166 | 86% | name | 100 |  |  |  |  | S -CRMP-5/CV2, vasta-aineet |  | Serum |  | Collapsin response mediator protein 5 Ab in Serum |
| 6317 | s-fascab | od | od | 215 | 198 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.3] | N[86] |  | S -Fasciola, vasta-aineet |  | Serum |  | Fasciola hepatica Ab [Units/volume] in Serum |
| 6318 | s-gp210ab |  |  | 160 | 156 | 100% | name | 100 |  |  | N[25] |  | S -gp210, vasta-aineet |  | Serum |  | Nuclear pore glycoprotein 210 Ab in Serum |
| 6319 | s-helicobakt.vasta-ainee |  |  | 349 | 345 | 100% | name | 100 |  |  |  | NEG 80% |  |  | Serum |  | Helicobacter pylori Ab [Presence] in Serum |
| 6320 | s-histab |  |  | 1023 | 943 | 96% | name | 100 |  |  | N[43];A[18] | POS 6%, NEG 83%, BELOW 4% | S -Histoni, vasta-aineet |  | Serum |  | Histone Ab [Presence] in Serum |
| 6321 | s-hivab |  |  | 231 | 220 | 100% | name+values | 28.57 | [0.067, 0.072, 0.075, 0.078, 0.081, 0.082, 0.084, 0.088, 0.091] |  | N[9] | NEG 13% | S -HI-virus, vasta-aineet |  | Serum |  | HIV 1+2 Ab [Ratio] in Serum |
| 6322 | s-hmgcrab |  |  | 192 | 137 | 92% | name | 100 |  |  | N[74] | NEG 16%, BELOW 47% | S -HMGCoAR-vasta-aineet |  | Serum |  | 3-hydroxy-3-methylglutaryl-coenzyme A reductase Ab in Serum |
| 6323 | s-huab |  |  | 207 | 194 | 100% | name | 100 |  |  |  | NEG 83% | S -Hu-D, vasta-aineet |  | Serum |  | Neuronal nuclear Ab type 1 [Presence] in Serum |
| 6324 | s-ia2ab |  |  | 440 | 419 | 85% | name | 96.36 |  | AM[,15] | N[143];A[28];H[10] | ABOVE 9%, BELOW 75% | S -IA2-vasta-aineet |  | Serum |  | Islet antigen 2 Ab [Units/volume] in Serum |
| 6325 | s-iho,vasta-aineet |  |  | 171 | 148 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Skin Ab in Serum |
| 6326 | s-jcvab |  |  | 1753 | 649 | 100% | name | 100 |  |  | N[545];A[109] | POS 29%, NEG 62% | S -JC-virus, vasta-aineet |  | Serum |  | JC polyomavirus Ab [Presence] in Serum |
| 6327 | s-kudos,vasta-aineet |  |  | 564 | 538 | 100% | name | 100 |  |  | N[111] |  |  |  | Serum |  | Tissue Ab in Serum |
| 6328 | s-kudosvasta-aineet |  |  | 343 | 320 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Tissue Ab in Serum |
| 6329 | s-leptab |  |  | 115 | 97 | 100% | name | 100 |  |  | N[7] | NEG 9% | S -Leptospira, vasta-aineet |  | Serum |  | Leptospira sp Ab in Serum |
| 6330 | s-lgi1ab |  |  | 156 | 146 | 100% | name | 100 |  |  |  | NEG 70%, BELOW 21% | S -LGI1, vasta-aineet |  | Serum |  | Leucine-rich glioma-inactivated protein 1 Ab in Serum |
| 6331 | s-listab |  |  | 128 | 94 | 100% | name | 100 |  |  |  | NEG 59% | S -Listeria, vasta-aineet |  | Serum |  | Listeria monocytogenes Ab in Serum |
| 6332 | s-ma2ab |  |  | 189 | 177 | 100% | name | 100 |  |  |  | NEG 92%, BELOW 8% | S -Ma2 (Ta), vasta-aineet |  | Serum |  | Ma2 Ab [Presence] in Serum |
| 6333 | s-mitoab | titre | titre | 619 | 431 | 4% | name+unit+values | 4.36 | [50, 160, 200, 200, 320, 640, 1280, 1280, 2560] | AF[0,40] AM[0,40] | N[26];A[380];H[141] |  | S -Mitokondria, vasta-aineet |  | Serum |  | Mitochondrial Ab [Titer] in Serum |
| 6334 | s-mitoab |  |  | 16569 | 13337 | 96% | name+values | 99.51 | [160, 160, 320, 640, 1280, 1280, 1280, 2560, 2560] | AF[0,50] AM[,50] MF[,50] MM[,50] | N[4487];A[93];H[24] | POS <1%, NEG 27%, ABOVE <1%, BELOW 67% | S -Mitokondria, vasta-aineet |  | Serum |  | Mitochondrial Ab [Titer] in Serum |
| 6335 | s-mitokondria,vasta-aineet |  |  | 308 | 295 | 98% | name | 100 |  | AF[,40] | N[29] | NEG 22%, BELOW 9% |  |  | Serum |  | Mitochondrial Ab [Titer] in Serum |
| 6336 | s-ovarab |  |  | 266 | 228 | 92% | name | 100 |  |  | N[110] | BELOW 97% | S -Munasarja, vasta-aineet |  | Serum |  | Ovary Ab [Titer] in Serum |
| 6337 | s-pmlab |  |  | 160 | 156 | 100% | name | 100 |  |  | N[25] | NEG 100% | S -PML, vasta-aineet |  | Serum |  | PML Ab [Presence] in Serum |
| 6338 | s-rabiab |  |  | 105 | 74 | 58% | name | 92.38 |  |  | N[24];L[16];H[11] | ABOVE 40%, BELOW 20% | S -Rabiesvirus, vasta-aineet |  | Serum |  | Rabies virus Ab [Units/volume] in Serum |
| 6339 | s-riab |  |  | 199 | 187 | 100% | name | 100 |  |  |  | NEG 87%, BELOW 13% | S -Ri/Nova-1, vasta-aineet |  | Serum |  | Neuronal nuclear Ab type 2 [Presence] in Serum |
| 6340 | s-rickab |  |  | 120 | 104 | 100% | name | 100 |  |  | N[9] |  | S -Rickettsia, vasta-aineet |  | Serum |  | Rickettsia sp Ab in Serum |
| 6341 | s-sileälihas,vasta-aineet |  |  | 270 | 262 | 89% | name | 100 |  | AF[,80] | N[20] | NEG 24%, BELOW 6% |  |  | Serum |  | Smooth muscle Ab [Titer] in Serum |
| 6342 | s-siliab | titre | titre | 1781 | 1506 | 10% | name+unit+values | 0.39 | [40, 40, 40, 50, 80, 80, 80, 160, 250] | AF[0,80] AM[0,80] MF[,50] MM[,50] | N[175];A[599];H[162] |  | S -Sileälihas, vasta-aineet |  | Serum |  | Smooth muscle Ab [Titer] in Serum |
| 6343 | s-siliab |  |  | 16323 | 13119 | 90% | name+values | 99.19 | [40, 40, 40, 50, 80, 80, 160, 160, 320] | AF[0,50] AM[,50] MF[,50] MM[,50] | N[4386];A[120];H[14] | POS <1%, NEG 28%, BELOW 67% | S -Sileälihas, vasta-aineet |  | Serum |  | Smooth muscle Ab [Titer] in Serum |
| 6344 | s-sm(smith),vasta-aineet |  |  | 926 | 796 | 94% | name | 100 |  |  | N[111] | BELOW 30% |  |  | Serum |  | Smith extractable nuclear Ab in Serum |
| 6345 | s-smab | u/ml | u/ml | 1694 | 1218 | 9% | name+unit+values | 0.12 | [1, 1, 1, 1.5, 2, 2, 2.2, 3, 11] | AF[,7] AM[0,7] | N[178];A[176];H[37] |  | S -Sm (Smith), vasta-aineet |  | Serum |  | Smith extractable nuclear Ab [Units/volume] in Serum |
| 6346 | s-smab |  |  | 16315 | 13174 | 91% | name+values | 96.45 | [1, 1, 1.2, 1.4, 1.7, 2, 2, 2.8, 4] | AF[,7] AM[,7] MF[,7] MM[,7] | N[4079];A[43] | NEG <1%, ABOVE <1%, BELOW 42% | S -Sm (Smith), vasta-aineet |  | Serum |  | Smith extractable nuclear Ab [Units/volume] in Serum |
| 6347 | s-sp100ab |  |  | 160 | 156 | 100% | name | 100 |  |  | N[25] |  | S -Sp100, vasta-aineet |  | Serum |  | Sp100 Ab in Serum |
| 6348 | s-teikab |  |  | 418 | 390 | 97% | name | 100 |  | AF[,2] AM[,2] | N[85] | NEG 66%, BELOW 29% | S -Teikkohappo, vasta-aineet |  | Serum |  | Teichoic acid Ab in Serum |
| 6349 | s-testab |  |  | 256 | 219 | 94% | name | 100 |  |  | N[109] |  | S -Kives, vasta-aineet |  | Serum |  | Testis Ab in Serum |
| 6350 | s-tuma,vasta-aineet | titre | titre | 437 | 388 | 18% | name+unit+values | 1.37 | [80, 160, 200, 320, 320, 320, 320, 640, 1280] | AF[0,320] AM[0,320] | N[111];A[133];H[24] |  |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 6351 | s-tuma,vasta-aineet |  |  | 2000 | 1848 | 82% | name | 100 |  | AF[0,320] AM[0,320] | N[610];A[36] | POS 1%, NEG 8%, BELOW 25% |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 6352 | s-virab |  |  | 1327 | 1069 | 100% | name | 100 |  |  | N[51] |  | S -Virus, vasta-aineet |  | Serum |  | Virus Ab in Serum |
| 6353 | s-yoab |  |  | 192 | 180 | 100% | name | 100 |  |  |  | NEG 90% | S -Yo (PCA1,CDR62), vasta-aineet |  | Serum |  | Purkinje cell cytoplasmic Ab type 1 [Presence] in Serum |
| 6354 | sp-sperabg |  |  | 114 | 114 | 100% | name | 100 |  |  |  |  | Sp-Siittiö, IgG-vasta-aineet |  | Sperm / semen |  | Sperm IgG Ab in Semen |
| 6355 | valkosolu,vasta-aineet, |  |  | 182 | 108 | 83% | name | 100 |  |  | N[111] | BELOW 100% |  |  |  |  | Leukocyte Ab in Serum |

