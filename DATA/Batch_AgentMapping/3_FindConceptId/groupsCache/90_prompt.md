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
Here is group 90.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3005772 | Bilirubin.conjugated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 14,420 |
| 3006140 | Bilirubin.total [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,943,730 |
| 1616780 | Bilirubin.total [Moles/volume] in Capillary blood | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3012310 | Bilirubin.total [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 17,170,840 |
| 3016115 | Histidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,640 |
| 3045781 | Inhibin B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 14,490 |
| 3016244 | Insulin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 993,040 |
| 3009413 | Insulin [Units/volume] in Serum or Plasma --fasting | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 196,340 |
| 3037826 | lamoTRIgine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 46235782 | Bilirubin.total [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.970 | 0 |
| 3023261 | lamoTRIgine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.957 | 96,420 |
| 3009325 | Inhibin B [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.947 | 4,230 |
| 40760059 | Inhibin B [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 1,380 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.943 | 0 |
| 40757494 | Bilirubin.total [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.941 | 494,300 |
| 3033882 | Carnitine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.939 | 35,900 |
| 3022466 | Insulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 44,990 |
| 3023623 | Histidine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 0 |
| 3018595 | Inhibin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | pg/L | 0.934 | 219,340 |
| 1002121 | Insulin [Units/volume] mean in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.930 | 0 |
| 3010370 | Gastrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.929 | 0 |
| 3011258 | Bilirubin.total [Presence] in Urine | LOINC | TRUE |  | 0.927 | 12,079,710 |
| 3012620 | Inhibin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.926 | 2,850 |
| 3011873 | Insulin [Units/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | 10*-3.[iU]/L | 0.925 | 1,500 |
| 3028193 | Bilirubin.total [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.923 | 2,205,050 |
| 40762271 | Insulin [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | pmol/L | 0.922 | 0 |
| 3000722 | Carnitine free (C0) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 15,800 |
| 648081 | lamoTRIgine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3011961 | Ferritin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.915 | 188,280 |
| 40763367 | lamoTRIgine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.914 | 0 |
| 3019676 | Bilirubin.conjugated [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.909 | 2,341,830 |
| 3036768 | Bilirubin.total [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.909 | 381,120 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.909 | 6,010 |
| 3043995 | Bilirubin.conjugated+indirect [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.909 | 0 |
| 647122 | Inhibin B [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.908 | 0 |
| 3019715 | Histidine [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 3015242 | Ferritin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 1,296,910 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 239,247,560 |
| 44816835 | lamoTRIgine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.903 | 132,980 |
| 649467 | Insulin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.901 | 0 |
| 3010771 | Insulin Free [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.898 | 28,100 |
| 3016523 | Insulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.897 | 5,170 |
| 40759603 | Insulin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.897 | 8,570 |
| 1175191 | Bilirubin.total [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.896 | 0 |
| 3000149 | Gastrin [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | pmol/L | 0.895 | 0 |
| 3028751 | Histidine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.894 | 0 |
| 1175183 | Bilirubin.total [Moles/volume] in Arterial blood | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3017215 | Carnitine esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 7,080 |
| 3038245 | Bilirubin.conjugated [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.892 | 0 |
| 4077510 | Bilirubin in urine - finding | SNOMED | TRUE |  | 0.892 | 0 |
| 645964 | Ferritin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.890 | 0 |
| 42870325 | Hepcidin 25 amino acid peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.890 | 0 |
| 3025484 | Inhibin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 0 |
| 36305726 | Ferritin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 3004195 | Bilirubin.direct [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3011670 | Insulin [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | ug/L | 0.889 | 5,460 |
| 649352 | Bilirubin.total [Measurement] in Body fluid | LOINC | FALSE |  | 0.888 | 0 |
| 3045510 | Insulin.bound [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.888 | 0 |
| 40762979 | lamoTRIgine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.887 | 0 |
| 3044244 | Bilirubin.indirect [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 0 |
| 37169618 | Inhibin B mass concentration in serum | SNOMED | TRUE |  | 0.885 | 0 |
| 3029138 | lamoTRIgine [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.884 | 0 |
| 3036285 | 1-Methylhistidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.881 | 11,350 |
| 37173038 | Inhibin B mass concentration in plasma | SNOMED | TRUE |  | 0.879 | 0 |
| 3041404 | Ferritin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.879 | 1,065,490 |
| 3050108 | Insulin [Units/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | 10*-3.[iU]/L | 0.878 | 0 |
| 3038854 | Inhibin B [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3020167 | Histidine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3020768 | Bilirubin.delta [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3052927 | Bilirubin.total [Moles/volume] in Cord blood | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 649466 | Bilirubin.total [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3052622 | Pro-hepcidin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 0 |
| 3052941 | Insulin [Units/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | 10*-3.[iU]/L | 0.870 | 0 |
| 42868673 | Bilirubin.total [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.869 | 110,680 |
| 37208752 | Ferritin mass concentration in plasma | SNOMED | TRUE |  | 0.869 | 0 |
| 3028638 | Bilirubin.direct [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 334,670 |
| 3039052 | lamoTRIgine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 1,580 |
| 37208753 | Ferritin mass concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 40761551 | Bilirubin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.865 | 381,440 |
| 3009927 | Gastrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 54,120 |
| 646492 | Carnitine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 37168983 | Carnitine, total molar concentration in plasma | SNOMED | TRUE |  | 0.862 | 0 |
| 3007382 | Histidine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.862 | 0 |
| 3045256 | Bilirubin.total [Presence] in Body fluid | LOINC | TRUE |  | 0.861 | 0 |
| 40762892 | Gastrin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.860 | 0 |
| 3028833 | Bilirubin.total [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.858 | 5,693,580 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.857 | 0 |
| 3048519 | Insulin [Units/volume] in Serum or Plasma --post meal | LOINC | TRUE | 10*-3.[iU]/L | 0.857 | 0 |
| 3029720 | Insulin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.856 | 3,840 |
| 3026864 | Gastrin [Moles/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | pmol/L | 0.854 | 0 |
| 3038974 | Carnitine esters/Carnitine.free (C0) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.853 | 14,960 |
| 3013020 | Histidine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.849 | 0 |
| 21492571 | Gastrin [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | pmol/L | 0.848 | 0 |
| 3052588 | Histidine/Amino acids.total in Serum or Plasma | LOINC | TRUE | % | 0.848 | 0 |
| 40762980 | lamoTRIgine [Moles/volume] in Gastric fluid | LOINC | TRUE | umol/L | 0.846 | 0 |
| 37170220 | Histidine molar concentration in serum | SNOMED | TRUE |  | 0.846 | 0 |
| 3021905 | Carnitine free (C0)/Carnitine.total in Serum or Plasma | LOINC | TRUE | % | 0.845 | 0 |
| 3029395 | Gastrin [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.844 | 0 |
| 3018834 | Bilirubin.total [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.844 | 59,610,140 |
| 3007242 | Bilirubin.indirect [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.844 | 200,610 |
| 3002602 | Gastrin [Moles/volume] in Serum or Plasma --pre 0.2 U/kg secretin | LOINC | TRUE | pmol/L | 0.843 | 0 |
| 46236366 | Gastrin [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | pmol/L | 0.843 | 0 |
| 3038191 | Carnitine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.842 | 0 |
| 3005050 | Acylcarnitine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.841 | 65,010 |
| 37162431 | Carnitine, free molar concentration in plasma | SNOMED | TRUE |  | 0.841 | 0 |
| 3003388 | Carnitine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 6,120 |
| 40758329 | Carnitine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.835 | 0 |
| 4230546 | Bilirubin measurement, urine | SNOMED | TRUE |  | 0.830 | 440,620 |
| 3001690 | Carnitine free (C0) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3030477 | Bilirubin.total [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.827 | 3,677,780 |
| 3043744 | Bilirubin.conjugated+indirect [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.824 | 802,490 |
| 3046897 | Bilirubin.total [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 7,550 |
| 3044963 | Bilirubin.total [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.818 | 7,100 |
| 646312 | Bilirubin.total [Measurement] in Urine | LOINC | FALSE |  | 0.810 | 0 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.810 | 7,868,940 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 324,020 |
| 37173264 | Bilirubin molar concentration in urine | SNOMED | TRUE |  | 0.805 | 0 |
| 3010873 | Bilirubin.total [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.800 | 3,692,030 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.788 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.776 | 35,660 |
| 1617205 | lamoTRIgine [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.771 | 0 |
| 46235396 | Heptacarboxylporphyrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.756 | 0 |
| 42868683 | Haptoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.753 | 8,270 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4084 | -bil | umol/l | umol/l | 453 | 284 | 82% | name+unit+values | 0 | [8, 11, 18, 25, 36, 52, 90, 156, 425] |  | N[149] |  | -Bilirubiini |  |  |  | Bilirubin.total [Moles/volume] |
| 4085 | bilirubiini | umol/l | umol/l | 3763 | 2568 | 95% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 24] | AF[5,25] | N[3126];A[15];L[302];H[320] |  |  |  |  |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4086 | bilirubiini |  |  | 213 | 150 | 5% | name | 100 |  | AF[5,25] | N[28];L[12] | BELOW 6% |  |  |  |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4087 | cb-bil | umol/l | umol/l | 331 | 151 | 7% | name+unit+values | 0 | [11, 20, 22, 26, 33, 45, 104, 156, 214] |  |  |  | cB-Bilirubiini |  | Capillary blood |  | Bilirubin.total [Moles/volume] in Capillary blood |
| 4088 | cb-bil |  |  | 4257 | 1921 | 93% | name | 100 |  |  | N[6] | BELOW 20% | cB-Bilirubiini |  | Capillary blood |  | Bilirubin.total [Moles/volume] in Capillary blood |
| 4089 | ferritiini | ug/l | ug/l | 434 | 364 | 82% | name+unit+values | 0 | [20, 31, 42, 53, 65, 81, 99, 145, 235] | AF[13,150] AM[30,400] | N[349];A[85] |  |  |  |  |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4090 | fp-bil | umol/l | umol/l | 111 | 83 | 100% | name+unit+values | 0 | [5, 6.4, 7.1, 8.7, 9.4, 10.2, 12, 14.8, 27.4] |  | A[25] |  |  | Bilirubiini; -Bilirubiini | Fasting plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma --fasting |
| 4091 | fp-insu | mu/l | mu/l | 1965 | 1261 | 93% | name+unit+values | 0.46 | [4, 5, 7, 9, 12, 14.4, 19, 24, 36] | AF[2.6,25] AM[3,25] | N[247];A[362];H[11] |  | fP-Insuliini |  | Fasting plasma |  | Insulin [Units/volume] in Serum or Plasma --fasting |
| 4092 | fp-insu |  |  | 157 | 118 | 7% | name+values | 37.58 | [7, 8, 12, 14, 17, 20, 23, 27, 34] | AF[2.6,25] AM[2.6,25] | A[35] | BELOW 15% | fP-Insuliini |  | Fasting plasma |  | Insulin [Units/volume] in Serum or Plasma --fasting |
| 4093 | fs-gastr | pmol/l | pmol/l | 1226 | 667 | 84% | name+unit+values | 0.08 | [7, 9, 11, 13, 17, 25, 39, 70.5, 144.4] | AF[6.2,54.8] | N[199];A[270];H[40] |  | fS-Gastriini |  | Fasting serum |  | Gastrin [Moles/volume] in Serum or Plasma --fasting |
| 4094 | fs-gastr |  |  | 235 | 169 | 16% | name | 86.38 |  |  | N[30];A[100];H[9] | ABOVE 19%, BELOW 50% | fS-Gastriini |  | Fasting serum |  | Gastrin [Moles/volume] in Serum or Plasma --fasting |
| 4095 | fs-insu | mu/l | mu/l | 611 | 338 | 93% | name+unit+values | 0 | [4.8, 6.2, 7.7, 9.3, 10.9, 12.9, 15.5, 18.1, 22.9] | AF[2,20] AM[2,20] | N[56];A[147] |  | fS-Insuliini |  | Fasting serum |  | Insulin [Units/volume] in Serum or Plasma --fasting |
| 4096 | p-bil | umol/l | umol/l | 1529325 | 232829 | 97% | name+unit+values | 0.08 | [5, 6, 7, 8, 9, 11, 13, 17, 25] | AF[4,21] AM[4,21] MF[0,20] MM[0,20] | N[365773];A[158974];L[7781];H[69073];HH[556] |  | P -Bilirubiini |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4097 | p-bil |  |  | 52876 | 22435 | 3% | name | 100 |  | AF[5,21] AM[5,21] MF[4,20] MM[0,20] | N[10122];A[4713];L[328] | BELOW 69% | P -Bilirubiini |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4098 | p-bil-kj | umol/l | umol/l | 137438 | 48001 | 91% | name+unit+values | 0.13 | [3, 3, 4, 4, 5, 6, 8, 11, 25] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[25541];A[38675];H[25057] |  | P -Bilirubiinikonjugaatit |  | Plasma | Conjugated | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4099 | p-bil-kj |  |  | 13749 | 7950 | 9% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[4772];A[468];H[65] | ABOVE <1%, BELOW 86% | P -Bilirubiinikonjugaatit |  | Plasma | Conjugated | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4100 | p-bilirubiini | umol/l | umol/l | 25741 | 7795 | 99% | name+unit+values | 0 | [5, 7, 8, 9, 10, 12, 14, 17, 26] | AF[0,20] AM[0,20] MF[,20] MM[,20] | N[344];A[3708];H[32] |  |  |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4101 | p-bilirubiini |  |  | 317 | 236 | 1% | name | 100 |  | AF[0,21] AM[0,21] |  | BELOW 58% |  |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4102 | p-bilirubiinikonjugaatit | umol/l | umol/l | 2738 | 1360 | 90% | name+unit+values | 0 | [3, 3, 4, 4, 5, 6, 8, 11, 28] | AF[0,5] AM[0,5] | N[45];A[1304];H[13] |  |  |  | Plasma |  | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4103 | p-bilirubiinikonjugaatit |  |  | 308 | 228 | 10% | name | 100 |  | AF[0,5] AM[0,5] | N[8] | BELOW 90% |  |  | Plasma |  | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4104 | p-ferrit | ug/l | ug/l | 540652 | 166097 | 99% | name+unit+values | 0.01 | [14, 23, 33, 47, 65, 92, 134, 210, 389] | AF[13,150] AM[30,400] MF[6,70] MM[6,320] | N[150042];A[101851];L[29528];H[46406] |  | P -Ferritiini |  | Plasma |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4105 | p-ferrit |  |  | 6599 | 5533 | 1% | name | 100 |  | AF[15,125] AM[30,400] MF[6,70] MM[6,320] | N[158];A[470];L[857];H[54] | ABOVE <1%, BELOW 19% | P -Ferritiini |  | Plasma |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4106 | p-ferritiini | ug/l | ug/l | 18667 | 10201 | 100% | name+unit+values | 0 | [15, 23, 33, 45, 61, 84, 122, 185, 327] | AF[13,150] AM[30,400] | N[4857];A[4482];L[590];H[818] |  |  |  | Plasma |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4107 | p-insu | mu/l | mu/l | 574 | 175 | 88% | name+unit+values | 1.39 | [4, 6, 8.7, 12, 17, 26, 41, 73, 153] |  | N[68];A[18] |  | P -Insuliini |  | Plasma |  | Insulin [Units/volume] in Serum or Plasma |
| 4108 | s-bil | umol/l | umol/l | 17836 | 13504 | 99% | name+unit+values | 0 | [5.6, 7, 8, 9, 10, 11.5, 13.1, 16, 22.3] | AF[5,25] AM[5,25] MF[5,25] | N[6198];A[354];L[822];H[1077] |  | S -Bilirubiini |  | Serum |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4109 | s-bil |  |  | 195 | 179 | 1% | name | 83.59 |  | AF[5,25] AM[5,25] | A[12];L[89] | BELOW 64% | S -Bilirubiini |  | Serum |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 4110 | s-bil-kj | umol/l | umol/l | 4825 | 3815 | 93% | name+unit+values | 0 | [2.2, 3, 3, 3.7, 4, 4.8, 5.4, 6.8, 9] | AF[,5] AM[,5] MF[,5] | N[1074];A[139];H[1390] |  | S -Bilirubiinikonjugaatit |  | Serum | Conjugated | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4111 | s-bil-kj |  |  | 340 | 325 | 7% | name | 100 |  | AF[,5] AM[,5] | N[46] | BELOW 95% | S -Bilirubiinikonjugaatit |  | Serum | Conjugated | Bilirubin.conjugated [Moles/volume] in Serum or Plasma |
| 4112 | s-ferrit | ug/l | ug/l | 256560 | 105831 | 98% | name+unit+values | 0 | [14, 22, 30.9, 40, 51, 65, 85.3, 120, 194] | AF[13,150] AM[28,370] MF[10,150] MM[22,322] | N[81784];A[18883];AA[8];L[10953];H[14089] |  | S -Ferritiini |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4113 | s-ferrit |  |  | 4646 | 3564 | 2% | name+values | 83.21 | [6, 8, 10, 15, 27.7, 70.7, 145, 224, 371] | AF[15,125] AM[20,195] | N[87];A[954];L[1764] | ABOVE <1%, BELOW 55% | S -Ferritiini |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4114 | s-ferritiini | ug/l | ug/l | 751 | 465 | 98% | name+unit+values | 0.8 | [9, 14, 20, 30, 40, 55, 71, 100, 167] | AF[10,291] | N[603];A[134] |  |  |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4115 | s-ferritiini(pi) | ug/l | ug/l | 267 | 147 | 100% | name+unit+values | 0 | [20, 32, 39, 47, 63, 79, 108, 144, 207] | AF[13,150] AM[30,400] | N[215];A[52] |  |  |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 4116 | s-hepsid | nmol/l | nmol/l | 946 | 562 | 83% | name+unit+values | 0.42 | [1, 2, 3.1, 4.2, 5.3, 6.8, 8.4, 11.2, 15.9] | AF[0.4,9.2] AM[1.1,15.6] | N[278];A[89];L[17];H[117] |  | S -Hepsidiini |  | Serum |  | Hepcidin [Moles/volume] in Serum or Plasma |
| 4117 | s-hepsid |  |  | 172 | 154 | 15% | name | 73.26 |  | AF[0.4,9.2] | A[68];L[46] | BELOW 63% | S -Hepsidiini |  | Serum |  | Hepcidin [Moles/volume] in Serum or Plasma |
| 4118 | s-histidiini | mmol/l | mmol/l | 265 | 243 | 100% | name+unit+values | 0 | [0.074, 0.077, 0.079, 0.081, 0.083, 0.085, 0.087, 0.089, 0.093] | AF[0.06,0.11] AM[0.06,0.11] | N[265] |  |  |  | Serum |  | Histidine [Moles/volume] in Serum or Plasma |
| 4119 | s-inhibb | ng/l | ng/l | 1710 | 716 | 53% | name+unit+values | 4.74 | [18, 26.5, 39, 54, 72, 94, 123, 168, 237] |  | N[377];A[67];L[44];H[102] |  | S -Inhibiini B |  | Serum |  | Inhibin B [Mass/volume] in Serum or Plasma |
| 4120 | s-inhibb |  |  | 1528 | 592 | 47% | name | 100 |  |  | N[441];A[31] | ABOVE 1%, BELOW 93% | S -Inhibiini B |  | Serum |  | Inhibin B [Mass/volume] in Serum or Plasma |
| 4121 | s-insu | mu/l | mu/l | 8592 | 2370 | 97% | name+unit+values | 0 | [4, 7, 10.1, 14.2, 20.6, 31, 52, 79, 131] | AF[2,20] AM[2,20] MF[2,20] MM[2,20] | N[977];A[1418];L[112];H[471] |  | S -Insuliini |  | Serum |  | Insulin [Units/volume] in Serum or Plasma |
| 4122 | s-insu |  |  | 240 | 176 | 3% | name+values | 53.75 | [3.6, 4.9, 7.1, 10.7, 14.5, 17.7, 26, 33.9, 44.8] | AF[2,20] AM[2,20] MF[2,20] MM[2,20] | A[45];L[20];H[21] | BELOW 15% | S -Insuliini |  | Serum |  | Insulin [Units/volume] in Serum or Plasma |
| 4123 | s-karni | umol/l | umol/l | 350 | 114 | 96% | name+unit+values | 0 | [18, 26, 30, 34, 37, 40, 45, 50, 56] |  | N[127];A[50];L[7] |  | S -Karnitiini |  | Serum |  | Carnitine.total [Moles/volume] in Serum or Plasma |
| 4124 | s-karni-v | umol/l | umol/l | 364 | 119 | 98% | name+unit+values | 0 | [12, 17, 20, 22.33, 25, 28, 31, 35, 43] |  | N[107];A[66];L[22];H[12] |  | S -Karnitiini, vapaa |  | Serum | Free or unconjugated | Carnitine.free [Moles/volume] in Serum or Plasma |
| 4125 | s-lamotri | umol/l | umol/l | 2753 | 1293 | 87% | name+unit+values | 0.07 | [5.1, 7.8, 10, 12.8, 15.2, 18, 22, 26.8, 34] | AF[12,59] AM[12,59] | N[560];A[323];L[22] |  | S -Lamotrigiini |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 4126 | s-lamotri |  |  | 425 | 267 | 13% | name+values | 32.71 | [5.1, 7.8, 9.4, 12, 15, 17.6, 21.5, 25, 30.9] | AF[10,60] AM[10,60] | N[19];A[89] | BELOW 16% | S -Lamotrigiini |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 4127 | s-lamotrigiini | umol/l | umol/l | 161 | 88 | 87% | name+unit+values | 0 | [5, 8, 10, 12, 14.8, 17, 23, 25, 31] |  | A[26] |  |  |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 4128 | se-bil | umol/l | umol/l | 526 | 266 | 84% | name+unit+values | 1.33 | [9, 13, 16, 20, 26, 36, 57, 118, 329] |  |  |  |  | Bilirubiini; -Bilirubiini | Secretion |  | Bilirubin.total [Moles/volume] in Body fluid |
| 4129 | se-bil |  |  | 102 | 68 | 16% | name | 100 |  |  |  | BELOW 53% |  | Bilirubiini; -Bilirubiini | Secretion |  | Bilirubin.total [Moles/volume] in Body fluid |
| 4130 | u-bil |  |  | 441 | 198 | 100% | name | 100 |  |  |  |  |  | Bilirubiini; -Bilirubiini | Urine |  | Bilirubin in Urine |
| 4131 | u-bil-o | estimate | estimate | 230 | 30 | 21% | name+unit | 3.04 |  |  |  |  | U -Bilirubiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Bilirubin [Presence] in Urine |
| 4132 | u-bil-o |  |  | 842 | 262 | 79% | name | 100 |  |  | N[126] | POS 2%, NEG 93% | U -Bilirubiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Bilirubin [Presence] in Urine |

