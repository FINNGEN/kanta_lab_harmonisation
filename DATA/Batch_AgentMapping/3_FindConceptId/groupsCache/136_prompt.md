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
Here is group 136.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 76,040 |
| 3015171 | Extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,570 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,588,590 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 3,411,940 |
| 46234899 | Hepatitis B virus core Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 0 |
| 3013945 | Hepatitis B virus e Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 184,960 |
| 3023421 | Hepatitis B virus surface Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 1.000 | 2,037,210 |
| 3033818 | Extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 3,440 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.971 | 146,190 |
| 46234930 | Hepatitis B virus surface Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.966 | 15,810 |
| 3027974 | Hepatitis B virus e Ag [Presence] in Serum | LOINC | TRUE |  | 0.966 | 238,660 |
| 3020458 | Soluble liver Ab [Presence] in Serum | LOINC | TRUE |  | 0.961 | 0 |
| 3013731 | Hepatitis B virus surface Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.961 | 1,163,960 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.959 | 47,090 |
| 40761553 | Hepatitis B virus surface Ag [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 0.956 | 5,706,750 |
| 3042118 | Hepatitis B virus core IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 86,640 |
| 3004595 | Liver cytosol Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 0 |
| 3036282 | Hepatitis B virus core Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.949 | 2,115,360 |
| 21492993 | HIV 1+2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.948 | 22,120 |
| 43055007 | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.948 | 13,340 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.947 | 2,521,900 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.947 | 0 |
| 3017121 | Hepatitis B virus core Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 6,600 |
| 46234931 | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.942 | 0 |
| 36306041 | Hepatitis C virus IgG Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.941 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 3022560 | Hepatitis B virus core IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.939 | 1,650,260 |
| 3040941 | Hepatitis B virus e IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.939 | 0 |
| 3036806 | Hepatitis B virus e Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.939 | 201,370 |
| 3043974 | Hepatitis B virus core IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.932 | 0 |
| 3038398 | Hepatitis B virus e Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.930 | 0 |
| 43533927 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Rapid immunoassay | LOINC | TRUE |  | 0.930 | 0 |
| 40766283 | Hepatitis B virus surface Ag [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.928 | 138,100 |
| 3022844 | Hepatitis B virus surface Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 1 | 0.928 | 261,400 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 40771495 | HIV 1 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.926 | 31,490 |
| 46234928 | Hepatitis B virus e Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.926 | 0 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.926 | 6,461,530 |
| 3023378 | Hepatitis B virus e Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.926 | 249,570 |
| 3018223 | Hepatitis B virus core IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3038575 | Hepatitis B virus e Ag [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 11,740 |
| 40766119 | Extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3007921 | HIV 1 Ag [Presence] in Serum | LOINC | TRUE |  | 0.920 | 0 |
| 3038787 | Hepatitis B virus core IgM Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.919 | 9,990 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 11,539,260 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 559,850 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 40760858 | Liver cytosol Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 117,310 |
| 3033214 | Hepatitis B virus e IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.915 | 2,440 |
| 3018647 | Hepatitis B virus surface Ab [Units/volume] in Serum from Donor | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 20,200 |
| 21493867 | HIV 2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 31,440 |
| 3026172 | Hepatitis B virus surface Ab [Units/volume] in Serum from Donor by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 0 |
| 645945 | Hepatitis B virus e Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 0.910 | 13,563,770 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3016557 | Hepatitis B virus core Ab [Units/volume] in Serum by Immunoassay | LOINC | FALSE |  | 0.909 | 60,150 |
| 1091546 | Hepatitis B virus core IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 254,950 |
| 42529217 | Hepatitis B virus core IgG+IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.908 | 15,540 |
| 1469566 | Hepatitis B virus core Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 0 |
| 3033479 | HIV 1 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.906 | 43,800 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.906 | 1,970,780 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.906 | 1,447,250 |
| 3013327 | Hepatitis A virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.905 | 847,290 |
| 43533928 | HIV 1+2 IgG Ab [Presence] in Blood by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 0 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.904 | 1,444,800 |
| 40766121 | Extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.902 | 0 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.901 | 6,811,540 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.901 | 0 |
| 46235448 | HIV 1+2 Ab and HIV1 p24 Ag [Identifier] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.898 | 7,750 |
| 40759838 | Liver cytosol Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.897 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 1,116,270 |
| 21494795 | HIV 1 and 2 Ab [Identifier] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.894 | 44,770 |
| 3032249 | Soluble liver Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 3045792 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 192,760 |
| 1469717 | HIV1+2 Ab and Treponema pallidum Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.891 | 0 |
| 40759841 | Soluble liver Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.890 | 0 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 676,320 |
| 3003974 | HIV 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 133,950 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.885 | 5,576,950 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.881 | 69,100 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.880 | 648,660 |
| 3000502 | Smith extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.878 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.877 | 332,110 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 3044442 | Hepatitis C virus c100p+5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 645820 | Liver cytosol Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 21492332 | Hepatitis C virus core Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 7,800 |
| 37172611 | BP230 (bullous pemphigoid 230 kiloDalton) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.861 | 0 |
| 37170117 | BP180 (bullous pemphigoid 180 kiloDalton) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.859 | 0 |
| 3031757 | Liver cytosol Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 0 |
| 3017071 | Smith extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.842 | 7,790 |
| 647472 | Soluble liver Ab [Measurement] in Serum | LOINC | FALSE |  | 0.842 | 0 |
| 42527100 | Soluble liver IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.840 | 0 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.836 | 0 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.831 | 190,160 |
| 40762165 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.828 | 0 |
| 46284868 | Serum BP230 (bullous pemphigoid 230 kiloDalton) antibody measurement | SNOMED | TRUE |  | 0.824 | 0 |
| 42529056 | Liver cytosol IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.822 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.815 | 0 |
| 46284869 | Serum BP180 (bullous pemphigoid 180 kiloDalton) antibody measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 3050930 | Basement membrane zone BP180 IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 0.807 | 1,190 |
| 3028327 | Soluble liver Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.807 | 0 |
| 3041038 | Zinc finger protein of the cerebellum 4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.806 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 36304939 | SOX-2 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 0 |
| 3045090 | Basement membrane zone BP180 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.785 | 0 |
| 648992 | SAE-1 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.783 | 0 |
| 40762159 | sp100 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.783 | 0 |
| 37172574 | SOX1 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.783 | 0 |
| 37172885 | Zic4 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.775 | 0 |
| 37155263 | Pemphigoid antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.775 | 0 |
| 3038625 | Basement membrane zone BP230 IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 0.774 | 1,220 |
| 40760848 | Basement membrane zone BP180 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.771 | 2,930 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.770 | 0 |
| 3965901 | Zinc finger protein of the cerebellum 4 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.765 | 0 |
| 40768031 | Sc1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.761 | 0 |
| 3039173 | Azurocidin Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3051255 | Basement membrane zone BP230 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.756 | 2,660 |
| 3003968 | Sulfatide Ab [Presence] in Serum | LOINC | TRUE |  | 0.751 | 0 |
| 3966749 | Ge4 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.751 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.750 | 1,610 |
| 3046964 | Asialoganglioside GM1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.749 | 0 |
| 44786987 | MICA*004 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.748 | 0 |
| 648913 | CUZD1 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.747 | 0 |
| 646228 | CUZD1 IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.742 | 0 |
| 44786967 | MICA*041 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.738 | 0 |
| 44807675 | Pemphigoid IgG antibody measurement | SNOMED | TRUE |  | 0.732 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6215 | -hivagab |  |  | 385 | 374 | 100% | name | 100 |  |  | N[25] | NEG 45% | -HI-virus, antigeeni ja vasta-aineet, yhdistelmätutkimus |  |  |  | HIV 1 and 2 Ag+Ab [Presence] in Serum or Plasma |
| 6216 | hepatiittib-virus,c-antigeeni,vasta-aineet |  |  | 849 | 548 | 100% | name | 100 |  |  | N[27] | NEG 4% |  |  |  |  | Hepatitis B virus core Ab [Presence] in Serum or Plasma |
| 6217 | hepatiittic-virus,antigeeniavasta-aineet,yhdistelmätut |  |  | 609 | 444 | 100% | name | 100 |  |  |  | POS 1%, NEG 72% |  |  |  |  | Hepatitis C virus Ag+Ab [Presence] in Serum or Plasma |
| 6218 | hepatiittic-virus,antigeenijavasta-aineet,yhdistelmätut |  |  | 2550 | 2038 | 100% | name | 100 |  |  | N[148] | POS <1%, NEG 27% |  |  |  |  | Hepatitis C virus Ag+Ab [Presence] in Serum or Plasma |
| 6219 | hepatiitticvirus,antigeenijavasta-aineet,yhdistelmätutkimus |  |  | 887 | 607 | 100% | name | 100 |  |  |  | NEG 3% |  |  |  |  | Hepatitis C virus Ag+Ab [Presence] in Serum or Plasma |
| 6220 | hi-virus,antigeenijavasta-aineet,seerumista |  |  | 888 | 654 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6221 | hi-virus,antigeenijavasta-aineet,seerumista(akkred.) |  |  | 352 | 300 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6222 | hi-virus,antigeenijavasta-aineet,yhdistelmätutkimus |  |  | 1756 | 1211 | 100% | name | 100 |  |  | N[43] | NEG 96% |  |  |  |  | HIV 1 and 2 Ag+Ab [Presence] in Serum or Plasma |
| 6223 | hiv,antigeenijavasta-aineet,yhdistelmätutkimus,seerumista |  |  | 247 | 178 | 100% | name | 100 |  |  |  |  |  |  |  |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6224 | s-bp230ab |  |  | 143 | 131 | 82% | name | 100 |  |  | N[88] | BELOW 80% | S -BP230-antigeeni, vasta-aineet |  | Serum |  | Bullous pemphigoid 230kD Ab [Units/volume] in Serum |
| 6225 | s-enaab | ratio | ratio | 288 | 224 | 1% | name+unit+values | 0 | [0.22, 0.7, 0.9, 1.3, 1.9, 2.9, 4.1, 6.4, 14] | AF[,0.7] AM[,0.7] | N[58];A[119];H[100] |  | S -Tuma, liukoiset antigeenit, vasta-aineet |  | Serum |  | Extractable nuclear Ab [Ratio] in Serum |
| 6226 | s-enaab | u/ml | u/ml | 3667 | 3151 | 15% | name+unit+values | 0 | [0.1, 0.1, 0.17, 0.2, 0.2, 0.2, 0.3, 0.4, 0.9] | AF[,0.7] AM[,0.7] | N[39];A[247];H[167] |  | S -Tuma, liukoiset antigeenit, vasta-aineet |  | Serum |  | Extractable nuclear Ab [Units/volume] in Serum |
| 6227 | s-enaab |  |  | 20345 | 16357 | 84% | name | 100 |  | AF[,0.7] AM[,0.7] | N[1879];A[410];H[11] | POS 10%, NEG 56%, ABOVE <1%, BELOW 6% | S -Tuma, liukoiset antigeenit, vasta-aineet |  | Serum |  | Extractable nuclear Ab in Serum |
| 6228 | s-hbcab |  |  | 64114 | 42338 | 100% | name | 100 |  |  | N[17429];A[201] | POS 3%, NEG 93% | S -Hepatiitti B -virus, c-antigeeni, vasta-aineet |  | Serum |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6229 | s-hbcab-o |  |  | 455 | 397 | 100% | name | 100 |  |  |  |  |  |  | Serum | Qualitative test (also semi-quantitative) | Hepatitis B virus core Ab [Presence] in Serum |
| 6230 | s-hbcabm |  |  | 19199 | 14571 | 100% | name | 100 |  |  | N[10604];A[11] | POS <1%, NEG 13% | S -Hepatiitti B -virus, c-antigeeni, IgM-vasta-aineet |  | Serum |  | Hepatitis B virus core IgM Ab [Presence] in Serum |
| 6231 | s-hbeab |  |  | 493 | 311 | 100% | name | 100 |  |  | N[88];A[26] | POS 44%, NEG 51% | S -Hepatiitti B -virus, e-antigeeni, vasta-aineet |  | Serum |  | Hepatitis B virus e Ab [Presence] in Serum |
| 6232 | s-hbsab | iu/l | iu/l | 1741 | 1624 | 7% | name+unit+values | 0 | [19, 32, 55, 86, 125, 178, 260, 397, 594] | AF[10,1000] | N[1327];A[15] |  | S -Hepatiitti B -virus, s-antigeeni, vasta-aineet |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6233 | s-hbsab | miu/ml | miu/ml | 7817 | 6146 | 32% | name+unit+values | 0 | [19, 32, 49, 77, 120, 183, 278, 413, 633] | AF[,10] AM[0,10] | N[3752];A[591];H[1138] |  | S -Hepatiitti B -virus, s-antigeeni, vasta-aineet |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6234 | s-hbsab | u/l | u/l | 1364 | 1251 | 6% | name+unit+values | 6.09 | [10, 21, 40, 73, 117, 183, 283, 448, 652] |  | N[969] |  | S -Hepatiitti B -virus, s-antigeeni, vasta-aineet |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6235 | s-hbsab |  |  | 13434 | 10677 | 55% | name+values | 95.41 | [12.78, 23, 41, 68, 98, 158, 232, 344, 595] | AF[0,10] AM[0,10] | N[5804];A[472];H[107] | POS <1%, NEG <1%, ABOVE 28%, BELOW 46% | S -Hepatiitti B -virus, s-antigeeni, vasta-aineet |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6236 | s-hepatiittib-virus,c-antigeeni,igm-vasta-aineet |  |  | 319 | 295 | 100% | name | 100 |  |  | N[36] | NEG 14% |  |  | Serum |  | Hepatitis B virus core IgM Ab [Presence] in Serum |
| 6237 | s-hepatiittib-virus,c-antigeeni,vasta-aineet |  |  | 1194 | 762 | 100% | name | 100 |  |  | N[634] | POS <1%, NEG 97% |  |  | Serum |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6238 | s-hepatiittib-virus,s-antigeeni,vasta-aineet | miu/ml | miu/ml | 359 | 164 | 54% | name+unit+values | 0 | [25, 45, 79, 113, 156, 207, 288, 490, 649] | AF[0,10] AM[0,10] | A[348] |  |  |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6239 | s-hepatiittib-virus,s-antigeeni,vasta-aineet |  |  | 308 | 162 | 46% | name | 95.78 |  | AF[0,10] AM[0,10] | N[129];A[139] | ABOVE 16%, BELOW 8% |  |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6240 | s-hepatiittibvirus,c-antigeeni,vasta-aineet |  |  | 344 | 300 | 100% | name | 100 |  |  | N[136] | POS 2%, NEG 98% |  |  | Serum |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6241 | s-hepatiittibvirus,s-antigeeni,vasta-aineet |  |  | 115 | 90 | 61% | name | 100 |  |  | N[52];A[6] | ABOVE 31%, BELOW 30% |  |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6242 | s-hepatiittic-virus,antigeenijavasta-aineet,yhdistelmätutkimus |  |  | 1572 | 1307 | 100% | name | 100 |  |  | N[13];A[35] | NEG 98% |  |  | Serum |  | Hepatitis C virus Ag+Ab [Presence] in Serum |
| 6243 | s-hepatitisbvirus,c-antigeeni,vasta-aineet |  |  | 639 | 580 | 100% | name | 100 |  |  | N[47] | NEG 30% |  |  | Serum |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6244 | s-hepatitisbvirus,s-antigeeni,vasta-aineet |  |  | 270 | 219 | 64% | name | 100 |  |  | N[116];A[35] | ABOVE 5%, BELOW 20% |  |  | Serum |  | Hepatitis B virus surface Ab [Units/volume] in Serum |
| 6245 | s-hi-viruksenantigeenijavasta-aineet |  |  | 2192 | 1630 | 100% | name | 100 |  |  |  | NEG 73% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6246 | s-hi-virus,antigeenijavasta-aine,yhdistekmätutkimus |  |  | 991 | 782 | 100% | name | 100 |  |  |  | NEG 83% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6247 | s-hi-virus,antigeenijavasta-aineet |  |  | 1238 | 935 | 100% | name | 100 |  |  | N[131] | NEG 98% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6248 | s-hi-virus,antigeenijavasta-aineet,yhdistelmät |  |  | 375 | 363 | 100% | name | 100 |  |  | N[102] |  |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6249 | s-hi-virus,antigeenijavasta-aineet,yhdistelmätutkimus |  |  | 2028 | 1404 | 100% | name | 100 |  |  | N[761] | NEG 98% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6250 | s-hi-virus,antigeenijavasta-aineetyhdistelmät |  |  | 351 | 293 | 100% | name | 100 |  |  |  | NEG 78% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6251 | s-hivagab |  |  | 225882 | 105688 | 100% | name | 100 |  |  | N[44084];A[202] | POS <1%, NEG 96% | S -HI-virus, antigeeni ja vasta-aineet, yhdistelmätutkimus |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6252 | s-hivirus,antigeenijavasta-aine |  |  | 687 | 628 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6253 | s-hivirus,antigeenijavasta-aine,yhdistelmätutkimus |  |  | 1937 | 1252 | 100% | name | 100 |  |  | N[9] | NEG 27% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6254 | s-hivirus,antigeenijavasta-aineet,yhdistelmä |  |  | 1059 | 919 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6255 | s-hivirus,antigeenijavasta-aineet,yhdistelmätutk |  |  | 102 | 82 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6256 | s-hivirus,antigeenijavasta-aineet,yhdistelmätutk. |  |  | 205 | 194 | 100% | name | 100 |  |  | N[35] | NEG 100% |  |  | Serum |  | HIV 1 and 2 Ag+Ab [Presence] in Serum |
| 6257 | s-lc1ab-o |  |  | 3148 | 2271 | 100% | name | 100 |  |  | N[1094] | POS <1%, NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | Liver cytosol 1 Ab [Presence] in Serum |
| 6258 | s-pemfiab | u/ml | u/ml | 1342 | 590 | 25% | name+unit+values | 0 | [9, 11, 14, 17, 21, 28, 37, 50, 77] | AF[,9] AM[,9] | N[14];A[892];H[296] |  | S -Pemfigoidi, BP180-antigeeni, vasta-aineet |  | Serum |  | Bullous pemphigoid 180kD Ab [Units/volume] in Serum |
| 6259 | s-pemfiab |  |  | 3781 | 2988 | 71% | name | 98.94 |  | AF[,9] AM[,9] | N[1095];A[83];H[28] | ABOVE 1%, BELOW 81% | S -Pemfigoidi, BP180-antigeeni, vasta-aineet |  | Serum |  | Bullous pemphigoid 180kD Ab [Units/volume] in Serum |
| 6260 | s-pemfigoidi,bp180-antigeeni,vasta-aineet |  |  | 162 | 159 | 80% | name | 100 |  | AF[,20] AM[,20] | N[31];A[9] | BELOW 57% |  |  | Serum |  | Bullous pemphigoid 180kD Ab [Units/volume] in Serum |
| 6261 | s-slaab-o |  |  | 3147 | 2270 | 100% | name | 100 |  |  | N[1093] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | Soluble liver Ag Ab [Presence] in Serum |
| 6262 | s-sox1ab |  |  | 175 | 163 | 100% | name | 100 |  |  |  |  | S -SOX1-antigeeni, vasta-aineet |  | Serum |  | SOX1 Ab [Presence] in Serum |
| 6263 | s-tuma,liukoisetantig,vasta-aineet |  |  | 466 | 302 | 100% | name | 100 |  |  |  | POS 13%, NEG 65% |  |  | Serum |  | Extractable nuclear Ab in Serum |
| 6264 | s-tuma,liukoisetantigeenit,seulonta,vasta-aineet |  |  | 209 | 200 | 100% | name | 100 |  |  | N[7] | NEG 90% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 6265 | s-tuma,liukoisetantigeenit,vasta-aineet |  |  | 1131 | 937 | 94% | name | 100 |  | AF[,0.7] AM[,0.7] | N[211];A[20] | POS 10%, NEG 49%, BELOW 5% |  |  | Serum |  | Extractable nuclear Ab in Serum |
| 6266 | s-tuma,liukoisetantigeenit,vasta-aineet,laaja |  |  | 263 | 247 | 100% | name | 100 |  |  | N[10] | POS 11%, NEG 83% |  |  | Serum |  | Extractable nuclear Ab [Presence] in Serum |
| 6267 | s-zic4ab |  |  | 174 | 162 | 100% | name | 100 |  |  |  |  | S -Zic4-antigeeni, vasta-aineet |  | Serum |  | Zic4 Ab [Presence] in Serum |
| 6268 | tuma,liukoisetantigeenit,vasta-aineet |  |  | 252 | 206 | 100% | name | 100 |  |  | N[44] | POS 18%, NEG 76% |  |  |  |  | Extractable nuclear Ab [Presence] in Serum |
| 6269 | vt-hbcab |  |  | 193 | 186 | 100% | name | 100 |  |  | N[55] | NEG 97% |  | Hepatiitti B -virus, c-antigeeni, vasta-aineet | Point-of-care test |  | Hepatitis B virus core Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay |
| 6270 | vt-hbsab | iu/l | iu/l | 136 | 115 | 60% | name+unit+values | 0 | [18, 31, 48, 82, 123, 160, 266, 375, 610] |  | N[78] |  |  | Hepatiitti B -virus, s-antigeeni, vasta-aineet | Point-of-care test |  | Hepatitis B virus surface Ab [Units/volume] in Serum or Plasma |
| 6271 | vt-hepatiittic-virus,antigeenijavasta-aineet,yhdistelmätutkimus |  |  | 135 | 133 | 100% | name | 100 |  |  |  |  |  |  | Point-of-care test |  | Hepatitis C virus Ag+Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay |
| 6272 | vt-hivagab |  |  | 802 | 716 | 100% | name | 100 |  |  | N[142] |  |  | -HI-virus, antigeeni ja vasta-aineet, yhdistelmätutkimus; HI-virus, antigeeni ja vasta-aineet, yhdistelmätutkimus | Point-of-care test |  | HIV 1 and 2 Ag+Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay |

