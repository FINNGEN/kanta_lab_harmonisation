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
Here is group 43.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 13,420 |
| 3003898 | Round cells [#/volume] in Semen | LOINC | TRUE | 10*9/L | 1.000 | 5,980 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 103,140 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 6,820 |
| 44786763 | Proteinase 3 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 23,720 |
| 3014584 | Bordetella pertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.948 | 0 |
| 3051669 | Proteinase 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 243,660 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 0 |
| 3019249 | Bordetella pertussis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 2,360 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 1091469 | Bordetella pertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 0 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 36031188 | Dermatophagoides pteronyssinus recombinant (rDer p) 23 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 21492677 | Synovial fluid analysis panel - Synovial fluid | LOINC | TRUE |  | 0.919 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 21494265 | Dermatophagoides pteronyssinus native (nDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 40766265 | Proteinase 3 Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 0 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 529,850 |
| 3036030 | Mite dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 0 |
| 3008509 | Bordetella parapertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.887 | 0 |
| 1091810 | Bordetella parapertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.884 | 0 |
| 3011175 | Bordetella pertussis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 143,900 |
| 1617651 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 9,080 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 554,860 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.864 | 5,250 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 3,894,180 |
| 3018094 | Bordetella bronchiseptica Ag [Presence] in Specimen | LOINC | TRUE |  | 0.863 | 0 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 37171525 | Round cell number concentration in semen | SNOMED | TRUE |  | 0.862 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3045628 | Bordetella pertussis Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.857 | 0 |
| 3028021 | Bordetella pertussis Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.855 | 1,120 |
| 3023593 | Bordetella pertussis Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.850 | 0 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.842 | 29,200 |
| 3038899 | Granulocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 44805228 | Proteinase 3 IgG antibody measurement | SNOMED | TRUE |  | 0.838 | 0 |
| 4216481 | Activated protein C ratio (factor V Leiden deficient plasma) | SNOMED | TRUE |  | 0.837 | 0 |
| 37208685 | Proteinase 3 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.833 | 0 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.833 | 52,490 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3036684 | Cells other than spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.830 | 0 |
| 3015679 | Neutrophils [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.824 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3004879 | Leukocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.824 | 12,120 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3008919 | Primary Spermatocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.822 | 0 |
| 36304129 | Round cells [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.821 | 0 |
| 43054980 | Round cells [#/volume] in Prostatic fluid by Manual count | LOINC | TRUE | 10*6/L | 0.819 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 21491352 | Peritoneal equilibration test panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.816 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 4310943 | Synovial fluid analysis | SNOMED | TRUE |  | 0.808 | 1,750 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.808 | 0 |
| 3021788 | Differential panel - Synovial fluid | LOINC | TRUE |  | 0.806 | 7,630 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.805 | 0 |
| 3012441 | Differential panel - Pleural fluid | LOINC | TRUE |  | 0.804 | 0 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 0.800 | 10,420 |
| 3040976 | Activated protein C resistance [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.795 | 3,070 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 3044320 | Cell count and Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.794 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.793 | 2,680 |
| 3044282 | Cell count and Differential panel - Pleural fluid | LOINC | TRUE |  | 0.791 | 0 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.791 | 6,430 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 37173171 | APCR (activated protein C resistance) presence in plasma | SNOMED | TRUE |  | 0.786 | 0 |
| 1989216 | Peritoneal dialysis panel | LOINC | TRUE |  | 0.783 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.783 | 1,280 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.781 | 0 |
| 4306426 | Plasma activated protein C resistance | SNOMED | TRUE |  | 0.781 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.780 | 1,509,540 |
| 3033799 | Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.778 | 0 |
| 40758523 | Protein and Glucose panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.778 | 15,900 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3000162 | Prolactin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.774 | 14,250 |
| 40480857 | Evaluation of peritoneal fluid | SNOMED | TRUE |  | 0.773 | 0 |
| 3048887 | Activated protein C resistance [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.773 | 0 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.773 | 30,610 |
| 44809987 | Serum prolactin polyethylene glycol recovery measurement | SNOMED | TRUE |  | 0.772 | 0 |
| 3028788 | Bacterial Ag panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.771 | 0 |
| 3024925 | Prolactin [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ug/L | 0.770 | 0 |
| 4222561 | Activated protein C resistance assay | SNOMED | TRUE |  | 0.770 | 350,370 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 3032627 | TORCH panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.767 | 0 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.766 | 15,300 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.765 | 79,800 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 3010488 | Prolactin [Mass/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | ug/L | 0.762 | 1,100 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 3040847 | Prolactin [Mass/volume] in Serum or Plasma --1 hour post dose triple bolus | LOINC | TRUE | ug/L | 0.762 | 0 |
| 21495030 | Cell count and Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.762 | 0 |
| 40757361 | Cell count and Diff panel with Gluc and Prot - Cerebral spinal fluid | LOINC | TRUE |  | 0.761 | 0 |
| 45763566 | Peritoneal dialysate analysis compliance | SNOMED | TRUE |  | 0.760 | 0 |
| 3050146 | Prolactin [Mass/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.760 | 6,270 |
| 3023592 | Prolactin [Mass/volume] in Serum or Plasma --2nd specimen post XXX challenge | LOINC | TRUE | ug/L | 0.757 | 1,090 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 37171541 | Monomeric prolactin/total prolactin ratio in serum | SNOMED | TRUE |  | 0.757 | 0 |
| 3032093 | Cytomegalovirus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.753 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.747 | 0 |
| 46235372 | Electrolytes 3 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.746 | 0 |
| 40768793 | Breast Pathology biopsy report | LOINC | TRUE |  | 0.745 | 0 |
| 4056996 | Pleural fluid examination | SNOMED | TRUE |  | 0.742 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.742 | 3,960 |
| 40762348 | Cell count and Differential panel - Pericardial fluid | LOINC | TRUE |  | 0.741 | 0 |
| 4133843 | Body fluid analysis | SNOMED | TRUE |  | 0.741 | 167,230 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.740 | 652,380 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.740 | 1,660 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.739 | 130,020 |
| 36305551 | Protein electrophoresis panel - Body fluid | LOINC | TRUE |  | 0.738 | 0 |
| 4057620 | Ascitic fluid chemistry test | SNOMED | TRUE |  | 0.734 | 0 |
| 3044696 | Spermatozoa Progressive [Presence] in Semen --post washing | LOINC | TRUE |  | 0.733 | 0 |
| 40492414 | Measurement of blood gases in mixed venous blood specimen | SNOMED | TRUE |  | 0.732 | 225,280 |
| 4057464 | Synovial fluid examination | SNOMED | TRUE |  | 0.729 | 0 |
| 3029242 | Protein C/Coagulation factor X [Mass Ratio] in Platelet poor plasma | LOINC | TRUE |  | 0.729 | 0 |
| 42870590 | Cell count panel - Pericardial fluid | LOINC | TRUE |  | 0.729 | 0 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.728 | 0 |
| 3049318 | Spermatozoa Motile/Spermatozoa in Semen --post washing | LOINC | TRUE | % | 0.728 | 0 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.727 | 4,140 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.724 | 0 |
| 3007211 | Activated protein C resistance [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.720 | 9,720 |
| 36304424 | Microbiology CNAMTS panel - Synovial fluid | LOINC | TRUE |  | 0.719 | 0 |
| 40483626 | Measurement of albumin in peritoneal fluid specimen | SNOMED | TRUE |  | 0.717 | 0 |
| 4260778 | Dialysis fluid examination | SNOMED | TRUE |  | 0.716 | 0 |
| 4018047 | Protein electrophoresis, synovial fluid | SNOMED | TRUE |  | 0.715 | 0 |
| 3048658 | Spermatozoa Motile [Presence] in Semen --post washing | LOINC | TRUE |  | 0.713 | 0 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.712 | 7,670 |
| 3045292 | Spermatozoa Progressive [Presence] in Semen --pre washing | LOINC | TRUE |  | 0.706 | 0 |
| 36203795 | Cancer pathology panel - Breast cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.666 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.659 | 17,650 |
| 3045035 | Histologic type in Breast tumor | LOINC | TRUE |  | 0.654 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.640 | 57,870 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.634 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.624 | 0 |
| 4156558 | Cytologic examination of breast | SNOMED | TRUE |  | 0.620 | 0 |
| 36203165 | Surgical margin DCIS involvement [Presence] in Breast cancer specimen by Light microscopy | LOINC | TRUE |  | 0.616 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.614 | 247,690 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1976 | -pyör.s. | e6/ml | e6/ml | 1651 | 1201 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.3, 0.5, 0.7, 1, 1.3, 1.9, 3.3] |  | N[764] |  |  |  |  |  | Round cells [#/volume] in Semen |
| 1977 | ab-vkperus |  |  | 2759 | 1392 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 1978 | as-perust |  |  | 265 | 108 | 100% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Body fluid analysis panel - Peritoneal fluid |
| 1979 | b.pertus |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Bordetella pertussis [Presence] in Specimen |
| 1980 | cb-vkperus |  |  | 1032 | 412 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 1981 | d.pteronys | u/ml | u/ml | 111 | 108 | 15% | name+unit+values | 0 | [0.39, 0.47, 0.56, 0.66, 0.91, 1.2, 1.7, 2.64, 5.69] |  | A[101] |  |  |  |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 1982 | d.pteronys |  |  | 603 | 574 | 82% | name+values | 80.43 | [0.35, 0.48, 0.54, 0.82, 1.2, 1.79, 2.77, 4.21, 11.1] | AF[,0.35] AM[,0.35] | N[10];A[104] | BELOW 80% |  |  |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 1983 | li-perust |  |  | 2389 | 1710 | 100% | name | 100 |  |  | N[7] |  |  |  | Cerebrospinal fluid |  | Cerebral spinal fluid analysis panel |
| 1984 | li-perust1 |  |  | 245 | 215 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Cerebral spinal fluid analysis panel |
| 1985 | li-perust2 |  |  | 244 | 214 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Cerebral spinal fluid analysis panel |
| 1986 | li-perust3 |  |  | 245 | 215 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Cerebral spinal fluid analysis panel |
| 1987 | p-apcres. | form | form | 3154 | 2854 | 99% | name+unit+values | 0 | [2.5, 2.7, 2.8, 2.9, 2.9, 3, 3, 3.1, 3.2] | AF[2.2,] AM[2.2,] MF[2.2,] MM[2.2,] | N[322];A[163];L[31];H[35] |  |  |  | Plasma |  | Activated protein C resistance [Ratio] in Plasma |
| 1988 | p-posturea | mmol/l | mmol/l | 1584 | 157 | 92% | name+unit+values | 0.06 | [2.6, 3.2, 3.7, 4.3, 4.8, 5.4, 6.1, 6.8, 8.1] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1989 | p-posturea |  |  | 146 | 68 | 8% | name+values | 2.05 | [3, 3, 3, 4, 4, 5, 6, 6, 8] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1990 | p-pre-urea | mmol/l | mmol/l | 338 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1991 | p-preurea | mmol/l | mmol/l | 2928 | 178 | 90% | name+unit+values | 0 | [11.6, 13.4, 14.9, 16.4, 17.7, 19, 20.4, 22.2, 24.9] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1992 | p-preurea |  |  | 327 | 105 | 10% | name+values | 0 | [10, 13, 14, 16, 17, 19, 20, 22, 25] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1993 | pd-perust |  |  | 238 | 27 | 100% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Body fluid analysis panel - Peritoneal dialysis fluid |
| 1994 | perus-s |  |  | 1124 | 514 | 100% | name | 100 |  |  |  |  |  |  |  | Stimulation, stimulated |  |
| 1995 | pf-perust |  |  | 334 | 260 | 100% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Body fluid analysis panel - Pleural fluid |
| 1996 | post-urea | mmol/l | mmol/l | 279 | 31 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1997 | pt-sppesu |  |  | 141 | 68 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Semen analysis post wash panel - Semen |
| 1998 | s-pr3abg |  |  | 788 | 744 | 94% | name | 98.6 |  | AF[,2] AM[,2] | N[6];H[9] | BELOW 98% |  |  | Serum |  | Proteinase 3 IgG Ab [Units/volume] in Serum |
| 1999 | s-prlrec | % | % | 2667 | 1878 | 96% | name+unit+values | 0.04 | [63, 69, 71, 74, 76, 77, 79, 82, 86] | AF[60,] | N[613] |  |  |  | Serum |  | Prolactin recovery [Ratio] in Serum or Plasma |
| 2000 | s-prlrec |  |  | 123 | 116 | 4% | name+values | 29.27 | [59, 63, 66, 69, 72, 74, 76, 79, 81] |  | N[10] |  |  |  | Serum |  | Prolactin recovery [Ratio] in Serum or Plasma |
| 2001 | s-prlrec,saanto | % | % | 112 | 80 | 100% | name+unit+values | 0 | [71.6, 75, 77, 78, 79, 80, 82, 83, 86] |  |  |  |  |  | Serum |  | Prolactin recovery [Ratio] in Serum or Plasma |
| 2002 | sp-pesu |  |  | 1185 | 622 | 100% | name | 100 |  |  |  |  |  |  | Sperm / semen |  | Semen analysis post wash panel - Semen |
| 2003 | sp-pesud |  |  | 150 | 31 | 100% | name | 100 |  |  | N[76] |  |  |  | Sperm / semen |  | Semen analysis post wash panel - Semen |
| 2004 | sy-perust |  |  | 1367 | 1076 | 100% | name | 100 |  |  | N[25] |  |  |  | Synovial fluid |  | Body fluid analysis panel - Synovial fluid |
| 2005 | ts-breast |  |  | 1475 | 1384 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Breast tissue |
| 2006 | u-preg-o |  |  | 103 | 89 | 100% | name | 100 |  |  |  | POS 15%, NEG 85% |  |  | Urine | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Urine |
| 2007 | u-pregact |  |  | 495 | 99 | 100% | name | 100 |  |  |  | POS 6%, NEG 42% |  |  | Urine |  | Choriogonadotropin [Presence] in Urine |
| 2008 | vb-vkperus |  |  | 5512 | 1334 | 100% | name | 100 |  |  | A[3497] |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 2009 | zb-vkperus |  |  | 3759 | 607 | 100% | name | 100 |  |  |  |  |  |  | Central blood |  | Blood gas panel - Central venous blood |

