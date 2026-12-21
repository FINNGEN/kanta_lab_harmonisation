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
Here is group 242.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 143,900 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 1092155 | Tau protein.phosphorylated 217 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.954 | 0 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 554,860 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 529,850 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.929 | 1,870,090 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 3028593 | House dust Hausstaub IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.912 | 903,970 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 0 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 3033333 | House dust AP IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 4,990 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 5,030 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 8,190 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.903 | 235,110 |
| 3023560 | House dust Greer IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 22,230 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 0 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 229,430 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 414,710 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.886 | 12,600 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.885 | 2,350 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.882 | 7,261,480 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 42,290 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 42,560 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 112,440 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.860 | 0 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.854 | 25,430 |
| 3011901 | Tau protein [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.853 | 0 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 648199 | Tau protein.phosphorylated 217/Amyloid beta 42 peptide [Ratio] in Serum or Plasma | LOINC | FALSE |  | 0.847 | 0 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.844 | 77,850 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 4094501 | Cardiovascular stress test using bicycle ergometer | SNOMED | TRUE |  | 0.831 | 14,440 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 35,050 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 40492338 | Cardiopulmonary exercise test | SNOMED | TRUE |  | 0.821 | 156,240 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.807 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 76,920 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 1470010 | Tau protein.phosphorylated 217/Tau protein.unphosphorylated 217 [Mass Ratio] in Plasma by LC/MS/MS | LOINC | TRUE | % | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.794 | 82,760 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 4195642 | Thrombophilia screening test | SNOMED | TRUE |  | 0.787 | 0 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.782 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 21494674 | Spasm stress test panel | LOINC | TRUE |  | 0.777 | 0 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.776 | 0 |
| 1091592 | Copper panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 1617141 | Phosphatidylserine-prothrombin complex IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.771 | 0 |
| 43534082 | Drug induced platelet Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.771 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 37312777 | Cardiopulmonary exercise test using bicycle ergometer | SNOMED | TRUE |  | 0.763 | 28,060 |
| 4213739 | Cardiovascular stress test using treadmill | SNOMED | TRUE |  | 0.763 | 270,820 |
| 3000242 | Tau protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.763 | 0 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 926,070 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 1175452 | Monoclonal gammopathy panel - Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.750 | 0 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.750 | 520,380 |
| 3965947 | Tau protein [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ng/L | 0.749 | 0 |
| 3045755 | Tau protein [Presence] in Body fluid | LOINC | TRUE |  | 0.745 | 0 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.743 | 11,540 |
| 36305936 | Inhibin A and B panel - Serum or Plasma | LOINC | TRUE |  | 0.742 | 0 |
| 646837 | Histopathological diagnosis Colon Endoscopy | LOINC | FALSE |  | 0.741 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.739 | 2,660 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.739 | 11,540 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.737 | 0 |
| 1259491 | Phosphorylated tau 181 [Mass/volume] in Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.736 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 44807681 | Tau protein measurement | SNOMED | TRUE |  | 0.730 | 0 |
| 3964616 | Tau protein/Tau protein.phosphorilated 181 [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | % | 0.729 | 0 |
| 4098347 | Progressive exercise test on bicycle | SNOMED | TRUE |  | 0.727 | 0 |
| 37398157 | Thrombophilia deoxyribonucleic marker screening test | SNOMED | TRUE |  | 0.723 | 0 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.720 | 0 |
| 37312752 | Preoperative cardiopulmonary exercise test using bicycle ergometer | SNOMED | TRUE |  | 0.720 | 0 |
| 40480557 | Thrombophilia deoxyribonucleic acid marker screening test | SNOMED | TRUE |  | 0.717 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.714 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.709 | 0 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.707 | 220,900 |
| 37312776 | Cardiopulmonary exercise test using arm ergometer | SNOMED | TRUE |  | 0.706 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.704 | 0 |
| 4098518 | Progressive exercise test on treadmill | SNOMED | TRUE |  | 0.704 | 4,450 |
| 37020043 | Duke Treadmill Score panel | LOINC | TRUE |  | 0.698 | 0 |
| 600692 | Electrocardiogram with exercise test using Bruce protocol | SNOMED | TRUE |  | 0.697 | 0 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.693 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.686 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.683 | 0 |
| 44810379 | Cardiovascular stress test using Bruce protocol | SNOMED | TRUE |  | 0.678 | 0 |
| 4065416 | Exercise tolerance test | SNOMED | TRUE |  | 0.678 | 15,870 |
| 3022145 | Colonoscopy Study observation | LOINC | TRUE |  | 0.677 | 0 |
| 4150682 | Electrocardiogram with sub-maximal exercise test | SNOMED | TRUE |  | 0.674 | 0 |
| 3028257 | Colonoscopy study | LOINC | TRUE |  | 0.671 | 219,480 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.670 | 17,430 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.670 | 0 |
| 4091303 | Exercise stress test - endocrine | SNOMED | TRUE |  | 0.666 | 0 |
| 4053165 | Electrocardiogram with maximal exercise test | SNOMED | TRUE |  | 0.664 | 0 |
| 36203796 | Cancer pathology panel - Colorectal cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.663 | 0 |
| 3026279 | Fetal Colon Study observation US | LOINC | TRUE |  | 0.663 | 0 |
| 1616452 | Colonoscopy+US Study | LOINC | TRUE |  | 0.662 | 0 |
| 3018856 | Colonoscopy.thru stoma Study observation | LOINC | TRUE |  | 0.662 | 0 |
| 647384 | Histopathological diagnosis Small bowel Endoscopy | LOINC | FALSE |  | 0.638 | 0 |
| 3012808 | Fetal Colon Narrative Study observation US | LOINC | TRUE |  | 0.636 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10400 | b-cd3-positiivisett-lymfosyytit | e6/l | e6/l | 947 | 431 | 100% | name+unit+values | 0 | [295, 429, 593, 828, 1054, 1259, 1542, 1897, 2512] |  | N[485];A[462] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 10401 | b-cd4-positiivisett-lymfosyytit | e6/l | e6/l | 947 | 431 | 100% | name+unit+values | 0 | [116, 184, 238, 294, 367, 512, 703, 927, 1290] |  | N[352];A[595] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 10402 | b-cd8-positiivisett-lymfosyytit | e6/l | e6/l | 947 | 431 | 100% | name+unit+values | 0 | [105, 172, 265, 373, 490, 588, 730, 930, 1399] |  | N[621];A[326] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 10403 | b-tromboositaipumuksenselvittely |  |  | 109 | 92 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Thrombophilia panel - Blood |
| 10404 | b-trombot |  |  | 1568 | 1458 | 100% | name | 100 |  |  | N[19] |  | B -Tromboositaipumuksen selvittely |  | Blood |  | Thrombophilia panel - Blood |
| 10405 | blastit,osuusleukosyyteistä | % | % | 115 | 26 | 93% | name+unit | 0 |  |  | H[92];HH[23] |  |  |  |  |  | Blasts/100 leukocytes in Blood |
| 10406 | crp(vo:nyhteydessäotettu),tth | mg/l | mg/l | 1597 | 676 | 94% | name+unit+values | 0 | [5, 5, 5, 7, 8, 9, 13, 21, 42] |  | N[1407];A[120];H[55];HH[6] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 10407 | crp(vo:nyhteydessäotettu),tth |  |  | 106 | 82 | 6% | name | 100 |  |  | N[106] | BELOW 82% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 10408 | erikoiskäsittely |  |  | 170 | 32 | 100% | name | 100 |  |  | N[23] |  |  |  |  |  |  |
| 10409 | gynekologisennäytteenotto |  |  | 116 | 112 | 100% | name | 100 |  |  | N[23] |  |  |  |  |  |  |
| 10410 | hemoglobiini(vo:nyhteydessäotettu),tth |  |  | 123 | 98 | 84% | name+values | 0.81 | [118, 125, 129, 133, 137, 143, 148, 152, 156] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 10411 | klr-spie |  |  | 2210 | 1738 | 100% | name | 100 |  |  | N[8] |  | Kliininen rasituskoe, spiroergometria |  |  |  | Cardiopulmonary exercise test panel |
| 10412 | klr-tje |  |  | 10809 | 9688 | 100% | name | 99.92 |  |  | N[112] |  | Kliininen rasituskoe, työjohteinen, pyöräergometri |  |  |  | Exercise stress test panel by Bicycle ergometer |
| 10413 | klr-tjj |  |  | 116 | 105 | 100% | name | 100 |  |  |  |  | Kliininen rasituskoe, työjohteinen, juoksumatto |  |  |  | Exercise stress test panel by Treadmill |
| 10414 | klr-vap |  |  | 362 | 268 | 100% | name | 100 |  |  |  |  | Kliininen rasituskoe, vapaa rasitus |  |  |  | Exercise stress test panel |
| 10415 | kolonoskopianäyte,suolistosyöpäseulonta |  |  | 130 | 93 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Surgical pathology study in Colon |
| 10416 | käsittely |  |  | 188 | 166 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10417 | metamyelosyytit,osuusleukosyyteistä | % | % | 213 | 82 | 96% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 2, 3, 4] |  | H[213] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 10418 | myelosyytit,osuusleukosyysteistä | % | % | 291 | 102 | 97% | name+unit+values | 0 | [1, 1, 1, 2, 2, 3, 3, 4, 6] |  |  |  |  |  |  |  | Myelocytes/100 leukocytes in Blood |
| 10419 | neuvolanäytteenotto |  |  | 220 | 188 | 100% | name | 100 |  |  | N[60] |  |  |  |  |  |  |
| 10420 | näytteenottojakäsittel |  |  | 101 | 81 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10421 | p-tau-217 | ng/l | ng/l | 582 | 568 | 41% | name+unit+values | 0 | [0.096, 0.127, 0.167, 0.216, 0.282, 0.347, 0.424, 0.57, 0.811] |  | N[185];H[354] |  | P -Tau-proteiini, 217-fosforyloitu |  | Plasma |  | Tau protein.phosphorylated 217 [Mass/volume] in Plasma |
| 10422 | p-tau-217 |  |  | 837 | 817 | 59% | name+values | 5.85 | [0.117, 0.155, 0.196, 0.252, 0.297, 0.345, 0.429, 0.515, 0.748] | AF[,0.19] AM[,0.19] | N[113];A[533];H[39] |  | P -Tau-proteiini, 217-fosforyloitu |  | Plasma |  | Tau protein.phosphorylated 217 [Mass/volume] in Plasma |
| 10423 | p-tau-proteiini,217-fosforyloitu | ng/l | ng/l | 427 | 420 | 78% | name+unit+values | 0 | [0.094, 0.129, 0.172, 0.226, 0.271, 0.359, 0.439, 0.582, 0.821] |  | N[24];A[120];H[10] |  |  |  | Plasma |  | Tau protein.phosphorylated 217 [Mass/volume] in Plasma |
| 10424 | p-tau-proteiini,217-fosforyloitu |  |  | 121 | 116 | 22% | name | 100 |  |  |  |  |  |  | Plasma |  | Tau protein.phosphorylated 217 [Mass/volume] in Plasma |
| 10425 | p-tromboositaipumuksenselvittely |  |  | 106 | 100 | 100% | name | 100 |  |  | N[11] |  |  |  | Plasma |  | Thrombophilia panel - Serum or Plasma |
| 10426 | p-trombot |  |  | 8368 | 7029 | 100% | name | 100 |  |  | N[1820];A[12] |  | P -Tromboositaipumuksen selvittely |  | Plasma |  | Thrombophilia panel - Serum or Plasma |
| 10427 | p-vuotot |  |  | 2132 | 1716 | 100% | name | 100 |  |  | N[329] |  | P -Vuototaipumuksen selvittely |  | Plasma |  | Coagulation panel - Serum or Plasma |
| 10428 | patologiannäytteenkäsittely |  |  | 137 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10429 | plasmaproteiinia,raskauteenliittyvä | mu/l | mu/l | 352 | 316 | 100% | name+unit+values | 0 | [224, 344.8, 460, 605.9, 722, 893, 1113, 1465, 1931] |  | N[61] |  |  |  |  |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 10430 | polikliininennäytteenotto |  |  | 418 | 204 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10431 | pt-eristysnäytteenotto |  |  | 175 | 139 | 100% | name | 100 |  |  | N[51] |  |  |  | Patient |  |  |
| 10432 | pt-kliininenrasituskoe,spiroergometria |  |  | 317 | 265 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cardiopulmonary exercise test panel |
| 10433 | pt-kliininenrasituskoe,työjohteinen,pyöräergometria |  |  | 226 | 190 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Exercise stress test panel by Bicycle ergometer |
| 10434 | pt-meeting |  |  | 13276 | 10531 | 100% | name | 100 |  |  | N[1017];A[36];AA[2761] |  | Pt-Potilastapauksen kliinispatologinen käsittely |  | Patient |  |  |
| 10435 | pt-nenänielunäytteenotto |  |  | 391 | 380 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 10436 | pt-näytteensaapuminenjakäsittely |  |  | 1323 | 731 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 10437 | pt-potilastap.kliinispatologinenkäsittelyeilisälaus |  |  | 159 | 82 | 100% | name | 100 |  |  | A[92] |  |  |  | Patient |  |  |
| 10438 | pt-potilastapkliinispat.käsitt.kokous,eilisälau |  |  | 192 | 144 | 100% | name | 100 |  |  | A[127] |  |  |  | Patient |  |  |
| 10439 | s-pappa | form | form | 136 | 95 | 0% | name+unit+values | 0 | [311, 447, 563, 657, 728, 893, 1239, 1650, 2116] |  | N[136] |  | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 10440 | s-pappa | mu/l | mu/l | 42828 | 27473 | 99% | name+unit+values | 0 | [269.5, 420, 555.7, 698.4, 853, 1035, 1270, 1608, 2215] |  | N[4984] |  | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 10441 | s-pappa |  |  | 367 | 353 | 1% | name | 100 |  |  | N[26] | BELOW 20% | S -Plasmaproteiini A, raskauteen liittyvä |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 10442 | s-plasmaproteiinia,raskauteenliittyvä | mu/l | mu/l | 2705 | 2515 | 98% | name+unit+values | 0 | [235.1, 384, 518, 657.1, 809.6, 981.5, 1212, 1530, 2088] |  | N[85] |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 10443 | s-plasmaproteiinia,raskauteenliittyvä(sikiöseula) | mu/l | mu/l | 269 | 236 | 100% | name+unit+values | 0 | [316, 409, 501, 649, 775, 976, 1262, 1595, 2193] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 10444 | s-pölyerittely | u/ml | u/ml | 289 | 278 | 27% | name+unit+values | 0 | [0.57, 0.87, 1.33, 1.84, 2.86, 4.28, 6.48, 10.4, 20.4] | AF[0,0.35] AM[0,0.35] | A[217] |  |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 10445 | s-pölyerittely |  |  | 778 | 724 | 73% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[586] | BELOW 98% |  |  | Serum |  | House dust IgE Ab [Units/volume] in Serum |
| 10446 | s-ruokaerittely |  |  | 123 | 116 | 88% | name | 100 |  | AF[0,0.35] AM[0,0.35] |  |  |  |  | Serum |  | Food allergen IgE Ab [Units/volume] in Serum |
| 10447 | seerumisilmätippojennäytteenottoja-käsittely |  |  | 316 | 15 | 100% | name | 100 |  |  | N[44] |  |  |  |  |  |  |
| 10448 | talteen(plasma,kts.näytteenotto-ohje) |  |  | 142 | 96 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10449 | talteen(seerumi,kts.näytteenotto-ohje) |  |  | 135 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10450 | tau-proteiini,217-fosforyloitu | ng/l | ng/l | 263 | 259 | 69% | name+unit+values | 0 | [0.106, 0.148, 0.207, 0.258, 0.316, 0.369, 0.478, 0.624, 0.752] | AF[,0.19] AM[,0.19] | N[16];A[137];H[53] |  |  |  |  |  | Tau protein.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 10451 | tau-proteiini,217-fosforyloitu |  |  | 118 | 115 | 31% | name | 100 |  |  |  |  |  |  |  |  | Tau protein.phosphorylated 217 [Mass/volume] in Serum or Plasma |
| 10452 | tau-proteiini,217-fosforyloitu,plasmasta | ng/l | ng/l | 127 | 124 | 66% | name+unit+values | 0 | [0.108, 0.147, 0.168, 0.208, 0.258, 0.317, 0.385, 0.493, 0.735] |  | H[9] |  |  |  |  |  | Tau protein.phosphorylated 217 [Mass/volume] in Plasma |
| 10453 | tromboositaipumuksenselvittely,veri |  |  | 204 | 162 | 100% | name | 100 |  |  |  |  |  |  |  |  | Thrombophilia panel - Blood |
| 10454 | ts-colseul |  |  | 1635 | 1620 | 100% | name | 100 |  |  | N[533];A[14];AA[237] |  | Ts-Kolonoskopianäyte, suolistosyöpäseulonta |  | Tissue |  | Surgical pathology study in Colon |
| 10455 | ts-kolonoskopianäyte,suolisto-syöpäseulonta |  |  | 699 | 656 | 100% | name | 100 |  |  | N[80];A[8] |  |  |  | Tissue |  | Surgical pathology study in Colon |
| 10456 | ts-kolonoskopianäyte,suolistosyöpäseulonta |  |  | 258 | 223 | 100% | name | 100 |  |  | A[23] |  |  |  | Tissue |  | Surgical pathology study in Colon |
| 10457 | valvottuvirtsanäytteenotto |  |  | 354 | 80 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10458 | virtsatutkimus(vo:nyhteydessäotettu),tth |  |  | 111 | 89 | 100% | name | 100 |  |  | N[95] |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |

