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
Here is group 25.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 42870555 | Ku Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 8,540 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 8,540 |
| 3039744 | RNA polymerase III Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 8,890 |
| 40766061 | RNA polymerase III Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 4,040 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.966 | 0 |
| 21494120 | RNA polymerase III RP155 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.961 | 0 |
| 21494119 | RNA polymerase III RP11 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.960 | 0 |
| 3001199 | Ribosomal P Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 117,980 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.946 | 0 |
| 36305035 | RNA polymerase III Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 6,120 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.932 | 0 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 14,560 |
| 647718 | RNA polymerase III Ab [Measurement] in Serum | LOINC | FALSE |  | 0.931 | 0 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.928 | 0 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 14,500 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.925 | 0 |
| 21492326 | RNA polymerase III IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.923 | 6,120 |
| 42529048 | Centromere protein B IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.923 | 2,660 |
| 36303286 | RNA polymerase III Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.920 | 0 |
| 3010645 | SCL-70 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 372,910 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 3052539 | Ribosomal P Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 20,720 |
| 3039185 | Ribosomal P IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 1,470 |
| 40760849 | Centromere Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.914 | 0 |
| 40766060 | RNA polymerase III Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.914 | 0 |
| 43055281 | RNA polymerase III RP155 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.912 | 0 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 43055282 | RNA polymerase III RP11 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 69,650 |
| 36305957 | RNA polymerase III RP11 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.905 | 2,600 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.905 | 0 |
| 647632 | Ribosomal P Ab [Measurement] in Serum | LOINC | FALSE |  | 0.904 | 0 |
| 36304876 | RNA polymerase III RP155 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.901 | 2,600 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.901 | 0 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 98,550 |
| 40762119 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 2,880 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 175,860 |
| 42529064 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.895 | 0 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 9,190 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 3022761 | Ku Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 30,750 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.892 | 340,150 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 1,380 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 8,090 |
| 3038347 | Centromere protein F Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 42529058 | PL-7 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 40759843 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.887 | 0 |
| 43055283 | Centromere protein A IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 3004885 | Ribosomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 27,120 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.882 | 9,600 |
| 3043270 | Ribosomal P IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 1,990 |
| 40768023 | Ku Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 2,160 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.880 | 109,190 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.880 | 29,030 |
| 40766074 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 40766048 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 0 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.867 | 1,190 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 42529528 | Centromere protein B Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U] | 0.863 | 0 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 3,020 |
| 1988885 | PL-12 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.861 | 1,560 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.861 | 20,970 |
| 3013534 | RNA polymerase I+II+III Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 1,040 |
| 3022594 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 20,770 |
| 3003379 | Centromere Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.860 | 30,750 |
| 42528595 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.859 | 0 |
| 3040829 | Ribosomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.858 | 0 |
| 36303483 | Ribosomal Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.855 | 0 |
| 21494143 | U1 small nuclear ribonucleoprotein 70kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 2,640 |
| 40766258 | Centromere protein B Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.852 | 0 |
| 36303263 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.851 | 1,950 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 190,160 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 0 |
| 648944 | Centromere protein B Ab [Measurement] in Serum | LOINC | FALSE |  | 0.850 | 0 |
| 3002398 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.850 | 16,210 |
| 3000925 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.848 | 4,490 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.847 | 0 |
| 3008914 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 138,580 |
| 3000336 | Ribosomal Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.845 | 0 |
| 40766068 | SCL-70 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.845 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.844 | 0 |
| 37170032 | Scl-70 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.843 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.843 | 0 |
| 1988758 | PL-7 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.842 | 1,560 |
| 42528596 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.840 | 0 |
| 3043997 | Sjogrens syndrome-B extractable nuclear IgG Ab [Units/volume] in Serum by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.839 | 0 |
| 3013159 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.838 | 0 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.838 | 0 |
| 649272 | U1 small nuclear ribonucleoprotein 70kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.837 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.837 | 0 |
| 648807 | Ribosomal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.837 | 0 |
| 3005035 | Ribosomal P Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 0 |
| 3019942 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.836 | 996,760 |
| 40766058 | Ribosomal P Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 3003351 | S Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.835 | 2,280 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.835 | 0 |
| 42528597 | U1 small nuclear ribonucleoprotein C Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.834 | 0 |
| 3006999 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.830 | 548,880 |
| 3008025 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 103,210 |
| 40766001 | Ku Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.828 | 0 |
| 40766131 | SCL-70 extractable nuclear Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.827 | 0 |
| 42529573 | Ha Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.826 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.825 | 0 |
| 3018510 | Ribonucleoprotein extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.825 | 27,420 |
| 3051588 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 0 |
| 3043986 | U1 small nuclear ribonucleoprotein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 22,910 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.819 | 0 |
| 40766171 | PCA-Tr Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.818 | 1,320 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.814 | 0 |
| 3013928 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.813 | 2,390 |
| 647991 | PL-12 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.813 | 0 |
| 3038792 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.810 | 12,900 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.808 | 0 |
| 42529054 | Ku IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.807 | 0 |
| 40759668 | U1 small nuclear ribonucleoprotein IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.806 | 3,200 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.806 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.805 | 0 |
| 42870556 | OJ Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.803 | 8,530 |
| 42529580 | Ks Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.802 | 0 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 42529529 | Ej Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.794 | 0 |
| 3015522 | RNA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.762 | 12,720 |
| 40762491 | RNA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.694 | 0 |
| 3013769 | Border disease virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.634 | 0 |
| 4039201 | Measurement of ribonucleic acid antibody | SNOMED | TRUE |  | 0.626 | 0 |
| 645294 | Usutu virus RNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.620 | 0 |
| 3023950 | Parvovirus B19 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.619 | 0 |
| 646598 | Rubella virus RNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.613 | 0 |
| 40771518 | Human RNase P RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.612 | 0 |
| 36203192 | HIV 1+2 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.611 | 6,200 |
| 44807139 | Ribonucleic acid IgG antibody measurement | SNOMED | TRUE |  | 0.611 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1157 | -cenp-a-ab(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 100% |  |  |  |  | Centromere protein A Ab [Presence] in Serum by Immunoblot |
| 1158 | -cenp-b-ab(ib) |  |  | 149 | 146 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Centromere protein B Ab [Presence] in Serum by Immunoblot |
| 1159 | -rp11(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | RNA polymerase III RP11 Ab [Presence] in Serum by Immunoblot |
| 1160 | -rp155(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | RNA polymerase III RP155 Ab [Presence] in Serum by Immunoblot |
| 1161 | -scl-70-ab(ib) |  |  | 149 | 146 | 100% | name | 100 |  |  | N[30] | NEG 100% |  |  |  |  | Scl-70 Ab [Presence] in Serum by Immunoblot |
| 1162 | b-rna.kt |  |  | 165 | 136 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | RNA in Blood |
| 1163 | cenp-a-ib |  |  | 466 | 436 | 100% | name | 100 |  |  | A[8] | NEG 92% |  |  |  |  | Centromere protein A Ab [Presence] in Serum by Immunoblot |
| 1164 | cenp-b-ib |  |  | 575 | 529 | 100% | name | 100 |  |  |  | NEG 93% |  |  |  |  | Centromere protein B Ab [Presence] in Serum by Immunoblot |
| 1165 | ku-ab(ib) |  |  | 419 | 384 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  | Ku Ab [Presence] in Serum by Immunoblot |
| 1166 | pl-12-ab(ib) |  |  | 270 | 258 | 100% | name | 100 |  |  | N[26] |  |  |  | Placenta |  | PL-12 Ab [Presence] in Serum by Immunoblot |
| 1167 | pl-7-ab(ib) |  |  | 270 | 258 | 100% | name | 100 |  |  | N[26] | NEG 95% |  |  | Placenta |  | PL-7 Ab [Presence] in Serum by Immunoblot |
| 1168 | ribos-p-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Ribosomal P protein Ab [Presence] in Serum by Immunoblot |
| 1169 | rnp-70k-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | RNP 70kD Ab [Presence] in Serum by Immunoblot |
| 1170 | rnp-a-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | RNP A Ab [Presence] in Serum by Immunoblot |
| 1171 | rnp-c-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | RNP C Ab [Presence] in Serum by Immunoblot |
| 1172 | rp11 |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | RNA polymerase III RP11 Ab [Presence] in Serum by Immunoblot |
| 1173 | rp155 |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | RNA polymerase III RP155 Ab [Presence] in Serum by Immunoblot |
| 1174 | s-cenp-ab | u/ml | u/ml | 185 | 143 | 5% | name+unit+values | 0 | [1, 1, 1.2, 2, 6, 28, 51, 95, 152] |  | A[86] |  |  |  | Serum | Antibodies | Centromere Ab [Units/volume] in Serum |
| 1175 | s-cenp-ab |  |  | 3703 | 3075 | 95% | name | 100 |  | AF[,7] | A[78] | ABOVE 2%, BELOW 28% |  |  | Serum | Antibodies | Centromere Ab [Units/volume] in Serum |
| 1176 | s-rib-pab |  |  | 175 | 171 | 64% | name | 100 |  | AF[,7] |  | BELOW 94% |  |  | Serum |  | Ribosomal P protein Ab [Units/volume] in Serum |
| 1177 | s-rnapol3 |  |  | 261 | 248 | 91% | name | 100 |  | AF[,7] |  |  |  |  | Serum |  | RNA polymerase III Ab [Units/volume] in Serum |
| 1178 | s-rnp70 |  |  | 334 | 288 | 97% | name | 100 |  | AF[,7] AM[,7] |  | BELOW 43% |  |  | Serum |  | RNP 70kD Ab [Units/volume] in Serum |
| 1179 | s-rnp70-ab | u/ml | u/ml | 262 | 225 | 7% | name+unit+values | 0 | [1, 1, 2, 2, 2, 3, 3, 4, 29] |  | A[41] |  |  |  | Serum | Antibodies | RNP 70kD Ab [Units/volume] in Serum |
| 1180 | s-rnp70-ab |  |  | 3626 | 3029 | 93% | name | 100 |  | AF[,7] |  | BELOW 28% |  |  | Serum | Antibodies | RNP 70kD Ab [Units/volume] in Serum |
| 1181 | s-rnpabbl |  |  | 4640 | 3956 | 100% | name | 100 |  |  | N[2001];A[6] | POS 2%, NEG 97% |  |  | Serum |  | RNP Ab [Presence] in Serum by Immunoblot |
| 1182 | s-rrnpabb |  |  | 4600 | 3917 | 100% | name | 100 |  |  | N[1999] | POS <1%, NEG 100% |  |  | Serum |  | Ribosomal P protein Ab [Presence] in Serum by Immunoblot |
| 1183 | s-scl70-ab | u/ml | u/ml | 122 | 90 | 68% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1, 1.1, 1.2, 1.4, 1.8] |  |  |  |  |  | Serum | Antibodies | Scl-70 Ab [Units/volume] in Serum |
| 1184 | s-scl70bl |  |  | 4586 | 3903 | 100% | name | 100 |  |  | N[2000];A[8] | POS <1%, NEG 99% |  |  | Serum |  | Scl-70 Ab [Presence] in Serum by Immunoblot |
| 1185 | scl-70-ib |  |  | 538 | 498 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Scl-70 Ab [Presence] in Serum by Immunoblot |
| 1186 | sm-b-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sm B Ab [Presence] in Serum by Immunoblot |
| 1187 | sm-d-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sm D Ab [Presence] in Serum by Immunoblot |
| 1188 | ss-a-52-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 8%, NEG 92% |  |  |  |  | Sjogrens syndrome-A 52kD Ab [Presence] in Serum by Immunoblot |
| 1189 | ss-a-60-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  |  |  | Sjogrens syndrome-A 60kD Ab [Presence] in Serum by Immunoblot |
| 1190 | ss-b-ib |  |  | 105 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sjogrens syndrome-B Ab [Presence] in Serum by Immunoblot |

