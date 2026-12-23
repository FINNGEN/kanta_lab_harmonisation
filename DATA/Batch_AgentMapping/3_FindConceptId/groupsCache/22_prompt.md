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
Here is group 22.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 2,055,570 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3006588 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 422,700 |
| 3022914 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,531,330 |
| 3003785 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,311,620 |
| 3035457 | Cefaclor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 4,550 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3032068 | Clostridioides difficile toxin A+B [Presence] in Stool | LOINC | TRUE |  | 1.000 | 4,120,010 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 12,060 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 1.000 | 17,080 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 2,410 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.977 | 63,620 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 16,821,960 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 13,560 |
| 42529200 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.964 | 67,130 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3023270 | Clostridioides difficile toxin B [Presence] in Stool | LOINC | TRUE |  | 0.958 | 264,680 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 4,132,310 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.957 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 586515 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.955 | 132,670 |
| 3026402 | Cephalexin [Susceptibility] | LOINC | TRUE |  | 0.955 | 0 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 42529201 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.953 | 415,740 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.948 | 85,900 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 42529202 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.945 | 516,400 |
| 36033652 | SARS-CoV-2 (COVID-19) lineage [Identifier] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.943 | 45,850 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 3,649,880 |
| 645908 | Cancer Ag 15-3 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 127,870 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3027089 | Cancer Ag 15-3 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 38,870 |
| 3044936 | Clostridioides difficile toxin A+B [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.938 | 449,910 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.937 | 5,502,240 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 25,107,120 |
| 3009004 | Clostridioides difficile toxin A [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.935 | 54,420 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 3044297 | Cefaclor IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 40762532 | Calcium.ionized [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.932 | 1,625,070 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.932 | 288,870 |
| 1989163 | SARS-CoV-2 (COVID-19) lineage [Type] in Specimen by Sequencing | LOINC | TRUE |  | 0.931 | 0 |
| 3041706 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood | LOINC | TRUE | mmol/L | 0.931 | 0 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 3020472 | Cancer Ag 19-9 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 39,160 |
| 647002 | Cancer Ag 19-9 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.922 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.921 | 0 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.919 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.919 | 52,460 |
| 3013735 | Carcinoembryonic Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.918 | 88,120 |
| 3025307 | Clostridioides difficile toxin A+B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.918 | 17,460 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.915 | 0 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.914 | 756,270 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.911 | 544,330 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.910 | 134,970 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.909 | 349,580 |
| 1092214 | Calcium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 0 |
| 723474 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.909 | 820,670 |
| 46284058 | ELF (Enhanced Liver Fibrosis) score | SNOMED | TRUE |  | 0.909 | 0 |
| 3039152 | Microscopic observation [Identifier] in Blood by Giemsa stain | LOINC | TRUE |  | 0.907 | 0 |
| 3013444 | Carcinoembryonic Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 37,600 |
| 3034610 | Cladosporium cladosporioides IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.907 | 0 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.906 | 0 |
| 1091171 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool | LOINC | TRUE |  | 0.906 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 3000337 | Cancer Ag 15-3 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.903 | 0 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 220,570 |
| 706161 | SARS-CoV-2 (COVID-19) N gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 11,070 |
| 3032057 | Clostridioides difficile [Presence] in Stool | LOINC | TRUE |  | 0.902 | 64,100 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.901 | 109,410 |
| 723479 | SARS-CoV-2 (COVID-19) IgG+IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.900 | 44,210 |
| 1988202 | SARS-CoV-2 (COVID-19) S protein IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 647668 | Carcinoembryonic Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 3013754 | Clostridioides difficile [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.897 | 27,050 |
| 1616400 | Cancer Ag 15-3 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 0 |
| 3031327 | Cancer Ag 15-3 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.897 | 0 |
| 757677 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.896 | 6,690 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 40,630 |
| 40759814 | Cephalexin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3046198 | Clostridioides difficile toxin B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.894 | 34,040 |
| 3030402 | Cephalosporin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 1,180 |
| 3009804 | Carcinoembryonic Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.893 | 33,930 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.890 | 0 |
| 3047163 | Microscopic observation [Identifier] in Buffy Coat by Light microscopy | LOINC | TRUE |  | 0.889 | 4,000 |
| 723475 | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.889 | 137,630 |
| 3035741 | Cefuroxime IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 3004191 | Cefonicid [Susceptibility] | LOINC | TRUE |  | 0.887 | 0 |
| 723473 | SARS-CoV-2 (COVID-19) IgA Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.885 | 28,850 |
| 36305723 | Liver fibrosis score in Serum or Plasma by Calculated by ELF | LOINC | TRUE | 1 | 0.884 | 3,910 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 647267 | Clostridioides difficile toxin A+B [Measurement] in Stool | LOINC | FALSE |  | 0.884 | 0 |
| 3011269 | Cephradine [Susceptibility] | LOINC | TRUE |  | 0.883 | 0 |
| 3032226 | Cancer Ag 19-9 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.883 | 0 |
| 723480 | SARS-CoV-2 (COVID-19) Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.882 | 165,250 |
| 1616377 | Carcinoembryonic Ag [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.881 | 0 |
| 3048816 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Blood | LOINC | TRUE | mmol/L | 0.881 | 10,440 |
| 1091424 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.881 | 0 |
| 3006742 | Cancer Ag 15-3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 9,160 |
| 3024552 | Cancer Ag 19-9 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 90,820 |
| 3015486 | Cefaclor [Susceptibility] | LOINC | TRUE |  | 0.878 | 0 |
| 3042038 | Carcinoembryonic Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.878 | 6,280 |
| 42529204 | Clostridioides difficile glutamate dehydrogenase [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.877 | 15,440 |
| 3031930 | Cancer Ag 15-3 [Units/volume] in Pericardial fluid | LOINC | TRUE | [arb'U]/L | 0.877 | 0 |
| 3042086 | Cefuroxime [Susceptibility] | LOINC | TRUE |  | 0.876 | 81,560 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 0.875 | 0 |
| 3025483 | Cancer Ag 19-9 [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 1617385 | Cephalothin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 21492321 | Clostridioides difficile glutamate dehydrogenase and toxins A+B [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.873 | 25,890 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.871 | 15,257,480 |
| 40758038 | Cefminox [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 3024141 | Cephalothin [Susceptibility] | LOINC | TRUE |  | 0.871 | 51,760 |
| 3000531 | Carcinoembryonic Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.871 | 0 |
| 1617235 | Cancer Ag 19-9 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 1988397 | SARS-CoV-2 (COVID-19) N protein IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.867 | 0 |
| 3027141 | Cefotaxime [Susceptibility] | LOINC | TRUE |  | 0.866 | 269,690 |
| 40758754 | Cefacetrile [Susceptibility] | LOINC | TRUE |  | 0.866 | 0 |
| 40759829 | Clarithromycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3015792 | Cefadroxil [Susceptibility] | LOINC | TRUE |  | 0.866 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.859 | 0 |
| 36305203 | Microscopic observation [Identifier] in Blood by Gram stain | LOINC | TRUE |  | 0.859 | 416,560 |
| 40759815 | Cloxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 3045707 | Microscopic observation [Identifier] in Blood by Malaria smear | LOINC | TRUE |  | 0.858 | 7,750 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.858 | 8,158,990 |
| 3032127 | Clindamycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 37170979 | Cefaclor specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.851 | 42,220 |
| 3016913 | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.851 | 10,080 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.847 | 0 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.846 | 0 |
| 36031453 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.846 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 3966351 | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3047195 | Microscopic observation [Identifier] in Blood by Malaria thin smear | LOINC | TRUE |  | 0.843 | 1,090 |
| 36305564 | Microscopic observation [Identifier] in Body fluid by Giemsa stain | LOINC | TRUE |  | 0.843 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.842 | 60,350 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 3020527 | Microscopic observation [Identifier] in Blood by Brilliant cresyl blue | LOINC | TRUE |  | 0.840 | 0 |
| 3042836 | Microscopic observation [Identifier] in Blood by Acid fast stain | LOINC | TRUE |  | 0.840 | 0 |
| 36033667 | SARS-CoV-2 (COVID-19) variant [Type] in Specimen by Sequencing | LOINC | TRUE |  | 0.839 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.837 | 268,020 |
| 3023980 | Creatine kinase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.836 | 85,240 |
| 42529209 | Creatine kinase.MB [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.835 | 957,450 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 37208555 | Creatine kinase enzyme activity in serum | SNOMED | TRUE |  | 0.834 | 0 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 36033645 | SARS-CoV-2 (COVID-19) M gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 645450 | SARS-CoV-2 (COVID-19) lineage [Type] in Nasopharynx by Sequencing | LOINC | FALSE |  | 0.826 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.824 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.818 | 0 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.804 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.804 | 3,590 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 36033664 | SARS-CoV-2 (COVID-19) S gene mutation detected [Identifier] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.795 | 12,530 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.795 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.791 | 49,040 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.790 | 0 |
| 1988376 | SARS-CoV-2 (COVID-19) RdRp gene mutation detected [Identifier] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.790 | 0 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.789 | 14,770 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.783 | 2,280,550 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.778 | 17,230 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.777 | 17,550 |
| 646672 | Respiratory syncytial virus lineage [Identifier] in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.777 | 0 |
| 586517 | SARS-CoV-2 (COVID-19) whole genome [Nucleotide sequence] in Isolate or Specimen by Sequencing | LOINC | TRUE |  | 0.770 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.769 | 15,520 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.767 | 61,170 |
| 36033653 | SARS-CoV-2 (COVID-19) clade [Type] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.767 | 38,760 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.764 | 7,890 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.762 | 0 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.755 | 5,250 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.750 | 0 |
| 1989033 | SARS-CoV-2 (COVID-19) variant [Type] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.748 | 0 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.742 | 0 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.733 | 0 |
| 21491255 | Liver fibrosis score panel - Serum or Plasma Calculated by FibroMeter | LOINC | TRUE |  | 0.731 | 0 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.730 | 10,600 |
| 21491254 | Liver fibrosis score panel - Serum or Plasma Calculated by HepaScore | LOINC | TRUE |  | 0.716 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1039 | -c19agvt |  |  | 298 | 214 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 1040 | -cv19agj |  |  | 1370 | 1294 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 1041 | -cv19agl |  |  | 391 | 364 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay |
| 1042 | -cv19pika |  |  | 8361 | 5431 | 100% | name | 100 |  |  | A[816] | POS 8%, NEG 52% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 1043 | -cv19vt |  |  | 3458 | 2723 | 100% | name | 100 |  |  | A[166] | POS 5%, NEG 94% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 1044 | ab-ca++ | mmol/l | mmol/l | 1087 | 613 | 97% | name+unit+values | 0 | [1.08, 1.11, 1.13, 1.14, 1.16, 1.17, 1.19, 1.21, 1.24] |  |  |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] in Arterial blood |
| 1045 | b-sively |  |  | 356 | 292 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Microscopic observation [Identifier] in Blood by Light microscopy |
| 1046 | ca++ | mmol/l | mmol/l | 16710 | 4218 | 99% | name+unit+values | 0 | [1.13, 1.16, 1.19, 1.2, 1.22, 1.23, 1.25, 1.27, 1.3] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[756];A[3796] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 1047 | ca++ |  |  | 154 | 111 | 1% | name | 95.45 |  | AF[1.15,1.3] AM[1.15,1.3] | N[8];A[7] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 1048 | cefalexin |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  | Cefalexin [Susceptibility] |
| 1049 | cladhee | u/ml | u/ml | 177 | 166 | 57% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.1, 0.33] | AF[,0.35] | N[6];A[14] |  |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 1050 | cladhee |  |  | 136 | 128 | 43% | name | 89.71 |  |  |  | BELOW 90% |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 1051 | clue-celle |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] | POS 13%, NEG 85% |  |  |  |  | Clue cells [Presence] in Vaginal fluid |
| 1052 | cv19nhopth |  |  | 159 | 148 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1053 | cv19sekv |  |  | 120 | 120 | 100% | name | 100 |  |  | A[65] | POS 94% |  |  |  |  | SARS-CoV-2 (COVID-19) lineage [Identifier] in Specimen by Sequencing |
| 1054 | f-cldiseul |  |  | 1079 | 831 | 100% | name | 100 |  |  |  | POS 10%, NEG 85% |  |  | Feces |  | Clostridioides difficile [Presence] in Stool by Immunoassay |
| 1055 | f-cldivtx |  |  | 377 | 285 | 100% | name | 100 |  |  | N[31] |  |  |  | Feces |  | Clostridioides difficile toxin A+B [Presence] in Stool |
| 1056 | fl-clue |  |  | 556 | 301 | 100% | name | 100 |  |  | A[26] | POS 25%, NEG 40% |  |  | Vaginal discharge |  | Clue cells [Presence] in Vaginal fluid |
| 1057 | fl-clue-na |  |  | 104 | 88 | 100% | name | 100 |  |  |  | POS 35%, NEG 65% |  |  | Vaginal discharge | Native preparation | Clue cells [Presence] in Vaginal fluid by Wet preparation |
| 1058 | p-ca++hoi |  |  | 157 | 122 | 93% | name+values | 1.27 | [1.1, 1.13, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.26] |  | A[50] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 1059 | p-cl: | mmol/l | mmol/l | 616 | 280 | 100% | name+unit+values | 0 | [99, 102, 104, 105, 106, 107, 108, 109, 111] |  | A[100] |  |  |  | Plasma |  | Chloride [Moles/volume] in Serum or Plasma |
| 1060 | pipelle |  |  | 428 | 397 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Endometrium |
| 1061 | s-ca(akt) | mmol/l | mmol/l | 98737 | 23109 | 99% | name+unit+values | 0.52 | [1.11, 1.16, 1.18, 1.2, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.35] AM[1.2,1.35] MF[1.2,1.35] MM[1.2,1.35] | N[621];A[37144] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 1062 | s-ca(akt) |  |  | 1035 | 762 | 1% | name | 100 |  | AF[1.2,1.35] AM[1.2,1.35] | A[22] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 1063 | s-ca-akt | mmol/l | mmol/l | 5289 | 2755 | 100% | name+unit+values | 0 | [1.17, 1.2, 1.21, 1.23, 1.24, 1.25, 1.26, 1.28, 1.32] | AF[1,1.5] AM[1,1.5] | A[54] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 1064 | s-ca153ver | u/ml | u/ml | 231 | 222 | 97% | name+unit+values | 0 | [8, 11, 13, 15, 18, 23, 29, 55, 146] |  | A[66] |  |  |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 1065 | s-ca199ver | u/ml | u/ml | 427 | 408 | 88% | name+unit+values | 0 | [3, 4, 5, 6, 9, 14, 21, 42, 194] | AF[,37] | N[15];A[86] |  |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 1066 | s-ceakym | ug/l | ug/l | 141 | 118 | 93% | name+unit+values | 0 | [1.4, 1.8, 2.2, 2.6, 3, 3.9, 4.8, 6.7, 12.8] |  | A[39] |  |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 1067 | s-ceaver | ug/l | ug/l | 790 | 743 | 98% | name+unit+values | 0 | [1.3, 1.5, 1.8, 2.2, 2.5, 3.1, 4.1, 6.2, 17.9] | AF[,5] AM[,5] | N[21];A[182];H[8] |  |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 1068 | s-cefacie | u/ml | u/ml | 177 | 174 | 94% | name+unit+values | 0 | [0.01, 0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.04, 0.06] |  |  |  |  |  | Serum |  | Cefaclor IgE Ab [Units/volume] in Serum |
| 1069 | s-ckmakr |  |  | 219 | 106 | 100% | name | 100 |  |  | N[73] | BELOW 94% |  |  | Serum |  | Creatine kinase.macro [Enzymatic activity/volume] in Serum or Plasma |
| 1070 | s-cladcle | u/ml | u/ml | 109 | 108 | 73% | name+unit+values | 0 | [0, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.02, 0.02] |  | N[7] |  |  |  | Serum |  | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum |
| 1071 | s-cladhee | u/ml | u/ml | 2272 | 2170 | 54% | name+unit+values | 6.03 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.03, 0.07, 0.35] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[335];A[153];H[44] |  |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 1072 | s-cladhee |  |  | 1943 | 1822 | 46% | name+values | 91.04 | [0, 0.01, 0.01, 0.01, 0.02, 0.03, 0.06, 0.14, 0.55] | AF[0,0.35] AM[0,0.35] MF[0,0.35] | N[206];A[9];H[12] | BELOW 64% |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 1073 | s-cv19abp |  |  | 153 | 147 | 100% | name | 100 |  |  | N[34] |  |  |  | Serum |  | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum or Plasma |
| 1074 | s-elf |  |  | 120 | 112 | 100% | name+values | 5 | [8.93, 9.32, 9.57, 9.79, 10.1, 10.4, 10.7, 11.1, 11.5] |  | H[69] |  |  |  | Serum |  | Enhanced liver fibrosis (ELF) score in Serum |

