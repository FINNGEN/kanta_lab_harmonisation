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
Here is group 84.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006257 | Acetylcholine receptor Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 1.000 | 23,290 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 647,870 |
| 43533388 | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 1.000 | 371,900 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 926,070 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 40771478 | Acetylcholine receptor Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.961 | 0 |
| 42868626 | Cannabinoids [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.961 | 35,110 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 2,507,330 |
| 3010454 | Acetylcholine receptor binding Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.954 | 70,260 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 3001102 | Acetylcholine receptor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 3,310 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 1,001,130 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.926 | 0 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 3043403 | Acetylcholine receptor blocking Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.919 | 1,270 |
| 3027171 | Acetylcholine receptor binding Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 4,490 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.918 | 20,704,000 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 66,300 |
| 3035283 | Acetylcholine receptor ganglionic neuronal Ab [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.915 | 16,610 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.912 | 0 |
| 3018646 | Tetrahydrocannabinol [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.911 | 625,400 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.910 | 0 |
| 645669 | Acetylcholine receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3043428 | Acetylcholine receptor modulation Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 1001790 | Cortisol post CRH stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.904 | 0 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.902 | 11,465,700 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 686,690 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 1616941 | Acetylcholine receptor binding IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.898 | 1,540 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3966709 | Cortisol and 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.897 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.896 | 3,020 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.894 | 0 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 576,000 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3965511 | Cortisol post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.889 | 0 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 1,258,310 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 646979 | Cannabinoids [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 21494125 | Th-To Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 1,460 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.882 | 1,599,510 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3019260 | Tetrahydrocannabinol [Presence] in Urine by Screen method >100 ng/mL | LOINC | TRUE |  | 0.881 | 8,720 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 935,450 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.876 | 754,360 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 3022817 | Tetrahydrocannabinol [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.874 | 63,540 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3964981 | Cortisol post dose insulin IV panel - Serum or Plasma | LOINC | TRUE |  | 0.871 | 0 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.870 | 359,320 |
| 3027772 | Cannabinoids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 55,780 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 3046029 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.868 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.868 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.867 | 795,060 |
| 36659744 | Cortisol.free post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3018930 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.864 | 0 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 36305994 | Cortisol AM and PM panel - Serum or Plasma | LOINC | TRUE |  | 0.861 | 0 |
| 3030381 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3005758 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3030379 | Thyrotropin [Units/volume] in Serum or Plasma --1.5 hours post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.858 | 0 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3009559 | Thyrotropin [Units/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.849 | 0 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 43055279 | Th-To IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.845 | 0 |
| 40768056 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.845 | 0 |
| 1761659 | Cortisol free and total panel - Serum or Plasma | LOINC | TRUE |  | 0.843 | 0 |
| 42868625 | Cannabinoids [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.836 | 319,410 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.834 | 0 |
| 3000201 | Tetrahydrocannabinol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.833 | 2,313,680 |
| 3966551 | Cortisol, glucose and somatotropin post glucagon stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 46237003 | Prothrombin activity [Units/volume] in Platelet poor plasma by Coagulation assay --immediately after addition of factor II depleted plasma | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 0 |
| 3005951 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.830 | 0 |
| 1616470 | Cortisol, glucose, and somatotropin post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.828 | 0 |
| 3966140 | 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.827 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.824 | 0 |
| 40763951 | Prothrombin time (PT) in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | s | 0.820 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.818 | 11,420 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.816 | 11,390 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.814 | 0 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.811 | 30,113,660 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.811 | 7,810 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.809 | 45,150 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.800 | 4,870 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.799 | 0 |
| 3032069 | Thyrotropin Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 7,340 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.792 | 8,540 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.789 | 8,540 |
| 42528824 | Thyrotropin receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 0 |
| 3036055 | Teichoate Ab [Presence] in Serum | LOINC | TRUE |  | 0.781 | 0 |
| 21494124 | Th-To Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.780 | 3,100 |
| 42529573 | Ha Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.780 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.780 | 0 |
| 40766171 | PCA-Tr Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.776 | 1,320 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.775 | 0 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.773 | 4,480 |
| 37174353 | Percentage of time in target glucose range to total glucose monitoring time using minimally-invasive continuous glucose monitoring device | SNOMED | TRUE |  | 0.771 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.770 | 0 |
| 3051822 | Thyroxine (T4) Ab [Presence] in Serum | LOINC | TRUE |  | 0.770 | 1,520 |
| 40768034 | Tm Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3966430 | Hro Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 36305936 | Inhibin A and B panel - Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.759 | 0 |
| 40758283 | Biotinidase panel - Serum or Plasma | LOINC | TRUE |  | 0.759 | 0 |
| 40770911 | Transcortin and Cortisol.free panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3003431 | Cortisol [Interpretation] in Serum or Plasma--1 hour post dose corticotropin | LOINC | TRUE |  | 0.749 | 0 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.741 | 0 |
| 3002307 | Progesterone receptor [Mass/mass] in Tissue | LOINC | TRUE |  | 0.725 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.725 | 7,340 |
| 37019871 | Corticotropin post CRH stimulation panel - Plasma | LOINC | TRUE |  | 0.715 | 0 |
| 37174373 | Percentage of readings in target range to total point-of-care capillary blood glucose readings using blood glucose meter | SNOMED | TRUE |  | 0.712 | 0 |
| 3015210 | Progesterone receptor [Moles/mass] in Tissue | LOINC | TRUE | nmol/kg | 0.709 | 0 |
| 4173097 | Estrogen-progesterone receptor assay measurement | SNOMED | TRUE |  | 0.708 | 0 |
| 1617169 | Average glucose [Mass/volume] in Interstitial fluid during Reporting Period | LOINC | TRUE | mg/L | 0.698 | 0 |
| 37174359 | Percentage of readings in target range to total self-monitored capillary blood glucose readings using blood glucose meter | SNOMED | TRUE |  | 0.690 | 0 |
| 3028165 | Thyrotropin [Interpretation] in Specimen--post dose TRH | LOINC | TRUE |  | 0.688 | 0 |
| 3045515 | ACTH stimulation test using IV corticosteroids in Serum or Plasma | LOINC | TRUE |  | 0.683 | 4,760 |
| 1469495 | Continuous glucose monitoring time in ranges panel | LOINC | TRUE |  | 0.681 | 0 |
| 37174355 | Percentage of time above level 2 hyperglycaemic threshold to total continuous glucose monitoring time using minimally-invasive continuous glucose monitoring device | SNOMED | TRUE |  | 0.678 | 0 |
| 37174356 | Percentage of time above level 1 hyperglycaemic threshold to total continuous glucose monitoring time using minimally-invasive continuous glucose monitoring device | SNOMED | TRUE |  | 0.677 | 0 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.675 | 0 |
| 3032421 | Corticotropin [Mass/volume] in Plasma --1 hour post 100 ug CRH IV | LOINC | TRUE | ng/L | 0.675 | 0 |
| 3051913 | Corticotropin [Mass/volume] in Plasma --2 hours post 1 ug/kg CRH IV | LOINC | TRUE | ng/L | 0.675 | 0 |
| 3015671 | Corticotropin [Mass/volume] in Plasma by Radioimmunoassay (RIA) --1 hour post XXX challenge | LOINC | TRUE | ng/L | 0.674 | 0 |
| 3025895 | Corticotropin [Mass/volume] in Plasma --1 hour post 1 ug/kg CRH IV | LOINC | TRUE | ng/L | 0.672 | 0 |
| 3022751 | Corticotropin [Mass/volume] in Plasma by Radioimmunoassay (RIA) --2 hours post XXX challenge | LOINC | TRUE | ng/L | 0.671 | 0 |
| 3008413 | Corticotropin [Mass/volume] in Plasma by Radioimmunoassay (RIA) --1 minute post XXX challenge | LOINC | TRUE | ng/L | 0.670 | 0 |
| 648169 | Glucose [Measurement] in Interstitial fluid | LOINC | FALSE |  | 0.666 | 0 |
| 1091739 | Glucose standard deviation/Glucose mean in Reporting Period Interstitial fluid by calculation | LOINC | TRUE | % | 0.664 | 0 |
| 1617716 | Glucose measurements in range out of Total glucose measurements during reporting period | LOINC | TRUE | % | 0.663 | 0 |
| 40769417 | Clot lysis estimate [Percentile] by Thromboelastography | LOINC | TRUE | % | 0.578 | 75,600 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.561 | 0 |
| 43533840 | Percent heparin inhibition [Ratio] in Serum | LOINC | TRUE | % | 0.560 | 2,760 |
| 37174358 | Percentage of time below level 1 hypoglycaemic threshold to total continuous glucose monitoring time using minimally-invasive continuous glucose monitoring device | SNOMED | TRUE |  | 0.553 | 0 |
| 4105327 | Therapeutic compound measurement | SNOMED | TRUE |  | 0.552 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3741 | -th/to(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 94% |  |  |  |  | Th/To Ab [Presence] in Serum by Immunoblot |
| 3742 | 2575ts-resepto |  |  | 155 | 144 | 100% | name | 100 |  |  | A[149] |  |  |  |  |  | Estrogen + Progesterone receptor [Presence] in Tissue |
| 3743 | ab-chb | g/l | g/l | 1200 | 536 | 98% | name+unit+values | 0 | [109, 118, 121, 127, 130, 136, 140, 146, 152] |  |  |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 3744 | ab-thb | g/l | g/l | 48639 | 10234 | 100% | name+unit+values | 0 | [87, 95, 101, 108, 114, 121, 127, 136, 147] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | A[25922];L[6534];H[343] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 3745 | ab-thb |  |  | 236 | 213 | 0% | name | 92.8 |  | AM[134,167] | A[13];L[6] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 3746 | ab-thb- | g/l | g/l | 164 | 35 | 100% | name+unit | 0 |  |  | A[100] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 3747 | b-tb1 |  |  | 5401 | 4790 | 100% | name | 100 |  |  | N[2356] | BELOW 5% |  |  | Blood |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 3748 | b-tb2 |  |  | 5402 | 4791 | 100% | name | 100 |  |  | N[2356] | BELOW 5% |  |  | Blood |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 3749 | b-thb | g/l | g/l | 11963 | 5390 | 98% | name+unit+values | 2.4 | [93, 104, 112, 120, 127, 133, 140, 146, 156] | AF[117,155] AM[134,167] | A[5797] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 3750 | b-thb |  |  | 192 | 157 | 2% | name | 93.23 |  | AM[134,167] | A[9] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 3751 | botnia |  |  | 873 | 802 | 100% | name | 100 |  |  | N[873] |  |  |  |  |  |  |
| 3752 | cb-chb | g/l | g/l | 262 | 108 | 94% | name+unit+values | 0 | [109, 115, 124, 127, 133, 140, 143, 152, 161] |  |  |  |  |  | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 3753 | fp-tth |  |  | 164 | 124 | 100% | name | 100 |  |  |  |  |  |  | Fasting plasma |  | Thyrotropin [Units/volume] in Serum or Plasma --fasting |
| 3754 | fs-tth |  |  | 1117 | 878 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Thyrotropin [Units/volume] in Serum or Plasma --fasting |
| 3755 | p-tni. | ug/l | ug/l | 155 | 125 | 82% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.01, 0.02, 0.06] |  | A[12] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 3756 | p-tnih | ng/l | ng/l | 1972 | 1012 | 82% | name+unit+values | 0 | [4, 6, 8, 11, 16, 28, 54, 162, 1644] | AM[,57] | A[621] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3757 | p-tnih |  |  | 440 | 344 | 18% | name | 100 |  | AM[,57] |  | BELOW 98% |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3758 | p-tnl | ng/l | ng/l | 124 | 100 | 37% | name+unit+values | 0 | [3, 4, 5, 7, 10, 13, 29, 80, 247] |  | A[34] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 3759 | p-tnl | ug/l | ug/l | 179 | 105 | 53% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.05] | AF[,0.04] AM[,0.04] | N[158];H[21] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 3760 | p-tsh-ong | mu/l | mu/l | 267 | 215 | 91% | name+unit+values | 0 | [0.54, 1.55, 2.63, 3.44, 4.77, 6.3, 8.4, 11.2, 18.7] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 3761 | p-tsh1:10 |  |  | 125 | 122 | 100% | name+values | 4.8 | [1.1, 1.54, 2.17, 3.23, 3.9, 5.2, 7.16, 10.1, 19.4] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 3762 | p-tsh1:2 |  |  | 125 | 122 | 100% | name+values | 1.6 | [0.8, 1.53, 2.02, 3.3, 3.94, 5.12, 6.78, 10.34, 20.6] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 3763 | p-tsh1:5 |  |  | 125 | 122 | 100% | name+values | 1.6 | [0.75, 1.45, 1.99, 3.06, 3.68, 5, 6.95, 9.7, 19.25] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 3764 | p-tt. | % | % | 5633 | 4961 | 94% | name+unit+values | 0 | [64, 79, 87, 93, 100, 106, 112, 120, 131] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[1700];A[700];L[315];H[287] |  |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 3765 | p-tt. |  |  | 332 | 317 | 6% | name+values | 31.93 | [52, 80, 90, 99, 106, 114, 121, 130, 140] | AF[70,130] AM[70,130] | N[22];A[56];L[27];H[38] | ABOVE 11% |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 3766 | p-ttr | % | % | 1114 | 419 | 93% | name+unit+values | 0 | [51, 61, 68, 74, 79, 83, 89, 95, 100] |  |  |  |  |  | Plasma |  | Time in therapeutic range [Percent] |
| 3767 | pt-acth-ro |  |  | 107 | 94 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Corticotropin stimulation test [Interpretation] |
| 3768 | pt-acthrma |  |  | 217 | 120 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cortisol panel - Serum or Plasma --post cosyntropin |
| 3769 | pt-acthrmk |  |  | 332 | 167 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cortisol panel - Serum or Plasma --post cosyntropin |
| 3770 | pt-ttr |  |  | 114 | 49 | 100% | name | 14.04 |  |  |  |  |  |  | Patient |  | Time in therapeutic range [Percent] |
| 3771 | s-achrab |  |  | 163 | 156 | 78% | name | 92.64 |  | AF[,0.25] AM[,0.25] |  | BELOW 91% |  |  | Serum |  | Acetylcholine receptor Ab [Moles/volume] in Serum |
| 3772 | s-tsh,s-t4v |  |  | 1243 | 1008 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Free T4 and TSH panel - Serum or Plasma |
| 3773 | s-tsh-peg | mu/l | mu/l | 565 | 315 | 50% | name+unit+values | 0 | [0.88, 1.65, 2.24, 2.8, 3.28, 3.72, 4.48, 5.38, 7.58] |  |  |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma --post PEG precipitation |
| 3774 | s-tsh-peg |  |  | 568 | 216 | 50% | name+values | 68.13 | [1.21, 1.69, 2.12, 2.56, 3.14, 3.52, 4.16, 5.4, 8.7] |  |  |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma --post PEG precipitation |
| 3775 | s-tshrefl | mu/l | mu/l | 1735 | 921 | 19% | name+unit+values | 0 | [0.47, 0.81, 1.1, 1.3, 1.5, 1.7, 2, 2.6, 3.5] | AF[0.5,3.6] AM[0.5,3.6] | N[288];A[297] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 3776 | s-tshrefl |  |  | 7194 | 5470 | 81% | name | 100 |  | AF[0.5,3.6] | N[5340];A[18] | BELOW <1% |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 3777 | s-tshreflpt |  |  | 1404 | 1278 | 100% | name | 100 |  |  | N[1404] |  |  |  | Serum |  | Free T4 and TSH panel - Serum or Plasma |
| 3778 | tb1 | iu/ml | iu/ml | 124 | 109 | 2% | name+unit+values | 0 | [0.42, 0.5, 0.59, 0.7, 0.89, 1.31, 2.15, 3.21, 5.09] | AF[,0.35] AM[,0.35] | A[124] |  |  |  |  |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 3779 | tb1 |  |  | 5855 | 5165 | 98% | name+values | 98.26 | [0.43, 0.61, 0.77, 0.84, 1.37, 1.93, 2.81, 3.85, 6.35] | AF[,0.35] AM[,0.35] | A[104] | BELOW 80% |  |  |  |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 3780 | tb2 | iu/ml | iu/ml | 136 | 118 | 2% | name+unit+values | 2.21 | [0.43, 0.49, 0.58, 0.68, 0.83, 1.16, 2.01, 3.36, 5.4] | AF[,0.35] AM[,0.35] |  |  |  |  |  |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 3781 | tb2 |  |  | 5800 | 5126 | 98% | name+values | 98.09 | [0.4, 0.47, 0.59, 0.84, 1.11, 1.74, 2.68, 3.62, 5.12] | AF[,0.35] AM[,0.35] | A[113] | BELOW 81% |  |  |  |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 3782 | th/to |  |  | 466 | 436 | 100% | name | 100 |  |  |  | POS 3%, NEG 93% |  |  |  |  | Th/To Ab [Presence] in Serum |
| 3783 | thc |  |  | 287 | 68 | 100% | name | 100 |  |  |  | POS 11%, NEG 89% |  |  |  |  | Cannabinoids [Presence] in Urine |
| 3784 | thc50 |  |  | 507 | 22 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  |  |  | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL |
| 3785 | tir |  |  | 168 | 50 | 100% | name | 0.6 |  |  |  |  |  |  |  |  | Time in target glucose range [Percent] in Interstitial fluid |
| 3786 | tml |  |  | 325 | 71 | 100% | name | 100 |  |  |  | POS 22%, NEG 78% |  |  |  |  | Tramadol [Presence] in Urine |
| 3787 | u-thc |  |  | 157 | 21 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Cannabinoids [Presence] in Urine |
| 3788 | u-tml |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Tramadol [Presence] in Urine |
| 3789 | vb-thb | g/l | g/l | 31094 | 11283 | 99% | name+unit+values | 0 | [96, 106, 114, 121, 128, 134, 141, 147, 156] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | A[7234];L[3267];H[369] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 3790 | vb-thb |  |  | 303 | 277 | 1% | name | 79.87 |  | AF[117,155] AM[134,167] | A[21];L[12] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |

