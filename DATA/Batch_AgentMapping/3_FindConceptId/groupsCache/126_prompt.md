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
Here is group 126.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3020891 | Body temperature | LOINC | TRUE |  | 1.000 | 1,936,061,220 |
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 12,220 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 1.000 | 1,655,540 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 1.000 | 207,270 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 1.000 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 1.000 | 554,540 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 213,920,280 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 280,827,340 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3052891 | Venlafaxine+O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 40765581 | Venlafaxine+O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.961 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3035118 | Cow hair+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 8,100 |
| 3044763 | Cow epithelium+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.947 | 1,887,370 |
| 36032213 | Human papilloma virus 51 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.941 | 0 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36032296 | Human papilloma virus 52 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 1,887,060 |
| 40759574 | Cow dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.936 | 0 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3045519 | Venlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 170,440 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3042321 | Cow dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3048480 | O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.928 | 0 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3006696 | Leukocytes [#/volume] in Specimen by Automated count | LOINC | TRUE | 10*9/L | 0.924 | 11,291,410 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3045887 | Human papilloma virus DNA [Presence] in Cervix by Probe | LOINC | TRUE |  | 0.924 | 24,390 |
| 36031448 | Human papilloma virus 33+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.921 | 33,740 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3030232 | Leukocytes other [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.916 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.911 | 16,728,500 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.910 | 164,852,120 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3002580 | Cow epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 2,630 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.907 | 158,057,640 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.907 | 5,093,210 |
| 40760954 | Leukocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 57,400 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.905 | 4,177,890 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.904 | 667,050 |
| 43055512 | Venlafaxine+O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.904 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.901 | 142,440,150 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3009666 | O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 37170895 | Cow dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.892 | 2,363,030 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.892 | 340,150 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.891 | 3,770 |
| 3020071 | Venlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.891 | 1,100 |
| 3046900 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.891 | 6,687,880 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.890 | 1,809,660 |
| 3010737 | Cow whey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 9,680 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 42528761 | Leukocytes [#/volume] in Bone marrow by Automated count | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 38,510 |
| 646100 | Domestic cow IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.882 | 0 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.877 | 184,384,600 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.874 | 11,540 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.873 | 208,750 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.871 | 5,701,050 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.871 | 107,300,520 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.871 | 17,330 |
| 1091356 | Transitional cells [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.871 | 0 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.867 | 0 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.866 | 1,900 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 40763392 | Venlafaxine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.863 | 0 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 40763037 | Venlafaxine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 3,020 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.858 | 0 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.858 | 0 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.856 | 186,910 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.853 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.852 | 20,710 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.851 | 0 |
| 3035851 | Transitional cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.850 | 2,001,330 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 108,200 |
| 3015233 | Abnormal lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.848 | 5,924,150 |
| 4165602 | Voice evaluation form | SNOMED | TRUE |  | 0.846 | 0 |
| 649462 | Venlafaxine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.846 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.845 | 404,120 |
| 3046266 | Transitional cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.845 | 20,680 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.845 | 0 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.843 | 4,094,730 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.842 | 29,200 |
| 40759893 | Lymphocytes/Leukocytes in Tissue | LOINC | TRUE | % | 0.841 | 0 |
| 3026462 | Lymphocytes clefted/Leukocytes in Blood | LOINC | TRUE | % | 0.840 | 0 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.839 | 0 |
| 4216481 | Activated protein C ratio (factor V Leiden deficient plasma) | SNOMED | TRUE |  | 0.837 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.832 | 124,890 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.830 | 3,530 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.829 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3043681 | Transitional cells [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.824 | 880,120 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.821 | 0 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.818 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.818 | 242,730 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.816 | 48,240 |
| 1988285 | Superficial transitional cells [#/area] in Urine sediment by Computer assisted method | LOINC | TRUE | /[HPF] | 0.816 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.813 | 0 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.811 | 2,410 |
| 3028475 | Transitional cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.808 | 4,222,080 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.807 | 3,919,530 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.804 | 0 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.804 | 3,211,370 |
| 3040976 | Activated protein C resistance [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.795 | 3,070 |
| 42869631 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.794 | 0 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.792 | 0 |
| 37021342 | Insulin resistance score in Serum by Calculated.CardioIQ | LOINC | TRUE | 1 | 0.790 | 33,110 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.787 | 212,050 |
| 37173171 | APCR (activated protein C resistance) presence in plasma | SNOMED | TRUE |  | 0.786 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.784 | 765,260 |
| 4306426 | Plasma activated protein C resistance | SNOMED | TRUE |  | 0.781 | 0 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.779 | 0 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.779 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3048887 | Activated protein C resistance [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.773 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.772 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.771 | 0 |
| 4222561 | Activated protein C resistance assay | SNOMED | TRUE |  | 0.770 | 350,370 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 42869627 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.767 | 0 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.767 | 0 |
| 3011090 | Gas panel - Body fluid | LOINC | TRUE |  | 0.766 | 0 |
| 21490688 | Body surface temperature | LOINC | TRUE |  | 0.747 | 0 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.744 | 34,860 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.738 | 0 |
| 4174894 | Core body temperature | SNOMED | TRUE |  | 0.738 | 1,367,330 |
| 645232 | Inflammatory illness severity [Score] in Blood by Calculated.mRNA expression | LOINC | FALSE |  | 0.737 | 0 |
| 3004750 | Body temperature 10 hour | LOINC | TRUE |  | 0.735 | 0 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.731 | 0 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.730 | 140,080 |
| 3029242 | Protein C/Coagulation factor X [Mass Ratio] in Platelet poor plasma | LOINC | TRUE |  | 0.729 | 0 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.727 | 0 |
| 4158880 | Voice skills assessment | SNOMED | TRUE |  | 0.724 | 0 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.724 | 0 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.722 | 0 |
| 1176420 | Epithelial cells.renal [Presence] in Urine sediment | LOINC | TRUE |  | 0.722 | 54,990 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.720 | 0 |
| 44809207 | Target body temperature | SNOMED | TRUE |  | 0.720 | 0 |
| 3007211 | Activated protein C resistance [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.720 | 9,720 |
| 4166727 | Cervical cytology test | SNOMED | TRUE |  | 0.719 | 407,190 |
| 40765016 | Lipoprotein insulin resistance score in Serum or Plasma | LOINC | TRUE | 1 | 0.717 | 446,620 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.716 | 716,020 |
| 3000264 | Human papilloma virus Ag [Presence] in Cervix | LOINC | TRUE |  | 0.714 | 10,910 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.713 | 0 |
| 3008325 | Epithelial cells.squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.710 | 3,252,920 |
| 42870371 | Human papilloma virus 16 and 18 and 31+33+35+39+45+51+52+56+58+59+66+68 DNA - Cervix | LOINC | TRUE |  | 0.709 | 59,200 |
| 646357 | Human papilloma virus 16 panel - Plasma cell-free DNA | LOINC | FALSE |  | 0.709 | 0 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.703 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.702 | 2,660 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.702 | 0 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.692 | 0 |
| 3039150 | Biopsy [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.691 | 76,070 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.678 | 17,650 |
| 36659935 | BTD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.672 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.672 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.670 | 0 |
| 1002455 | Nonalcoholic steatohepatitis score in Serum or Plasma | LOINC | TRUE | 1 | 0.669 | 3,920 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.666 | 10,175,810 |
| 46234908 | INS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.665 | 0 |
| 36031976 | ABCD1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.663 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.661 | 0 |
| 36304306 | HBA1 and HBA2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.659 | 0 |
| 43527958 | Endocrinology (type 2 diabetes), biochemical assays of seven analytes (glucose, HbA1c, insulin, hs-CRP, adiponectin, ferritin, interleukin 2-receptor alpha), utilizing serum or plasma, algorithm reporting a risk score | CPT4 | TRUE |  | 0.659 | 0 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.659 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.658 | 0 |
| 36203728 | Whole exome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.658 | 0 |
| 46235727 | IDS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.658 | 0 |
| 36659680 | SBF2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.657 | 0 |
| 4205377 | Education score - diabetes | SNOMED | TRUE |  | 0.654 | 0 |
| 3005282 | Insulin receptor Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.651 | 0 |
| 3032885 | Biopsy [Interpretation] in Muscle Narrative | LOINC | TRUE |  | 0.651 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.650 | 0 |
| 36306202 | Necroinflammatory activity interpretation in Serum Qualitative | LOINC | TRUE |  | 0.648 | 29,670 |
| 4165601 | Voice assessment sheet - Martin | SNOMED | TRUE |  | 0.645 | 0 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.645 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.644 | 0 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.641 | 0 |
| 40481009 | Finnish diabetes risk score | SNOMED | TRUE |  | 0.637 | 0 |
| 21491254 | Liver fibrosis score panel - Serum or Plasma Calculated by HepaScore | LOINC | TRUE |  | 0.636 | 0 |
| 647994 | Insulin receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.636 | 0 |
| 1091828 | Rheumatoid arthritis disease activity [Score] in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.634 | 0 |
| 1001575 | Insulin sensitivity index in Serum or Plasma by calculation | LOINC | TRUE | 1 | 0.633 | 0 |
| 1091285 | Rheumatoid arthritis disease activity risk category [Score] in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.632 | 0 |
| 2721979 | Speech screening | HCPCS | TRUE |  | 0.624 | 275,210 |
| 37397444 | Consensus Auditory-Perceptual Evaluation of Voice | SNOMED | TRUE |  | 0.618 | 0 |
| 37397247 | Vocal Profile Analysis Scheme | SNOMED | TRUE |  | 0.617 | 0 |
| 3048275 | Hemoglobin [Mass/volume] in Blood --pre therapeutic phlebotomy | LOINC | TRUE | mg/L | 0.617 | 0 |
| 37396696 | Voice Impact Profile | SNOMED | TRUE |  | 0.609 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.595 | 239,540 |
| 42872764 | Voice handicap index | SNOMED | TRUE |  | 0.594 | 0 |
| 4157252 | Clinical evaluation of language function revised | SNOMED | TRUE |  | 0.557 | 0 |
| 3013342 | Transfuse plateletpheresis [Volume] | LOINC | TRUE | mL | 0.552 | 0 |
| 3030709 | Transfuse antithrombin [Volume] | LOINC | TRUE | mL | 0.506 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5731 | -genläh |  |  | 812 | 750 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5732 | -genpyy |  |  | 835 | 761 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5733 | -hpvpapa |  |  | 1052 | 1008 | 100% | name | 100 |  |  |  | POS 2%, NEG 10% |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 5734 | -lähete |  |  | 216 | 162 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5735 | ab-happikyllästeisyys | % | % | 528 | 142 | 98% | name+unit+values | 0 | [94, 96, 98, 98, 99, 99, 99, 100, 100] |  | A[361] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 5736 | ab-he-tase |  |  | 7782 | 3973 | 100% | name | 100 |  |  | N[1079] |  | aB-Happoemästase |  | Arterial blood |  | Gas panel - Arterial blood |
| 5737 | ab-lämpötila(he-tase) | °c | °c | 660 | 404 | 100% | name+unit+values | 0 | [36.3, 36.8, 37, 37, 37, 37, 37, 37.5, 38.1] |  |  |  |  |  | Arterial blood |  | Body temperature |
| 5738 | b-geneseq |  |  | 410 | 390 | 100% | name | 100 |  |  | N[228] |  |  |  | Blood |  | DNA sequencing in Blood |
| 5739 | b-pvk+t,leuk |  |  | 201 | 201 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5740 | b-pvk+tkd,leuk | e9/l | e9/l | 4441 | 574 | 99% | name+unit+values | 0 | [4.6, 5.2, 5.8, 6.4, 7, 7.6, 8.3, 9.2, 10.7] | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] | N[3025];L[58];H[1358] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood by Automated count |
| 5741 | b-ven.sec |  |  | 101 | 19 | 100% | name | 100 |  |  | N[101] |  |  |  | Blood |  | Therapeutic phlebotomy |
| 5742 | b-vt-leuk |  |  | 120 | 101 | 100% | name+values | 0.83 | [5.2, 6.5, 7.1, 7.9, 8.9, 9.8, 10.6, 11.7, 14.8] |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 5743 | cb-happoemästase |  |  | 149 | 90 | 100% | name | 100 |  |  | N[100] |  |  |  | Capillary blood |  | Gas panel - Capillary blood |
| 5744 | cb-he-tase |  |  | 73688 | 19818 | 100% | name | 99.92 |  |  | N[3438];A[11] |  | cB-Happoemästase |  | Capillary blood |  | Gas panel - Capillary blood |
| 5745 | hba1cvieritestipoliklinikoille | mmol/mol | mmol/mol | 205 | 129 | 100% | name+unit+values | 0 | [44, 48, 54, 56, 61, 65, 70, 74, 85] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 5746 | hpv+nestepapayhdistelmä |  |  | 362 | 336 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 5747 | hpvjaehdollinennestepapa |  |  | 313 | 310 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 5748 | hpvjanestepapa-yhdistelmä |  |  | 141 | 131 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 5749 | hpvnho,nestepapa |  |  | 429 | 404 | 100% | name | 100 |  |  | N[205] |  |  |  |  |  | Human papillomavirus DNA [Presence] in Cervix by NAA with probe detection |
| 5750 | hpvnhojarefnestepapa |  |  | 1307 | 1279 | 100% | name | 100 |  |  | N[642] |  |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 5751 | hpvpapa |  |  | 1355 | 1251 | 100% | name | 100 |  |  |  | POS 2%, NEG 9% |  |  |  |  | Human papillomavirus and Cervical cytology panel - Cervix |
| 5752 | hpvrefpapa |  |  | 392 | 392 | 100% | name | 100 |  |  |  | NEG 90% |  |  |  |  | Human papillomavirus DNA [Presence] in Cervix by NAA with probe detection |
| 5753 | lähetefysikaaliseenhoitoon |  |  | 468 | 249 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5754 | lähetetyöpsykologille |  |  | 302 | 84 | 100% | name | 98.01 |  |  |  |  |  |  |  |  |  |
| 5755 | läheteyleislääkärille |  |  | 277 | 143 | 100% | name | 93.86 |  |  |  |  |  |  |  |  |  |
| 5756 | lähetys |  |  | 149 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5757 | mb-he-tase |  |  | 384 | 46 | 100% | name | 100 |  |  |  |  |  | Happoemästase; Happoemästase ja pO2 |  |  | Gas panel - Mixed venous blood |
| 5758 | p-apcres |  |  | 265 | 228 | 95% | name+values | 15.85 | [1.8, 2, 2.5, 2.7, 2.8, 3, 3, 3.2, 3.5] | AF[2.2,] AM[2.2,] | N[37];A[30];L[15];H[10] |  | P -APC-resistenssi |  | Plasma |  | Activated protein C resistance [Ratio] in Plasma |
| 5759 | p-psaleik | ug/l | ug/l | 164 | 147 | 8% | name+unit+values | 0 | [0.05, 0.05, 0.05, 0.06, 0.06, 0.07, 0.08, 0.1, 0.16] |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 5760 | p-psaleik |  |  | 2017 | 400 | 92% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 5761 | pika-crptyöterveysasemalla |  |  | 251 | 116 | 100% | name+values | 41.43 | [8, 8, 8, 11, 15, 19, 24, 33, 57] |  |  | BELOW 41% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 5762 | pt-lähetys |  |  | 431 | 313 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5763 | pt-venesek |  |  | 170 | 13 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Therapeutic phlebotomy |
| 5764 | pt-äänesk |  |  | 435 | 378 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Voice evaluation |
| 5765 | s-cenp |  |  | 332 | 293 | 95% | name | 100 |  | AF[,7] AM[,7] | A[22] | ABOVE 5%, BELOW 36% |  |  | Serum |  | Centromere Ab [Units/volume] in Serum |
| 5766 | s-diabetesresistenssi |  |  | 267 | 245 | 100% | name+values | 0 | [60, 68, 73, 77, 82, 86, 88, 90, 93] |  |  |  |  |  | Serum |  | Diabetes resistance score in Serum |
| 5767 | s-lehmäe |  |  | 104 | 104 | 65% | name | 93.27 |  | AF[0,0.35] AM[,0.35] | N[29] | BELOW 48% |  |  | Serum |  | Cow dander IgE Ab [Units/volume] in Serum |
| 5768 | s-tulehdus |  |  | 267 | 245 | 100% | name+values | 0 | [58, 65, 68, 70, 73, 75, 77, 80, 85] |  |  |  |  |  | Serum |  | Inflammation score in Serum |
| 5769 | s-vendves | nmol/l | nmol/l | 225 | 133 | 94% | name+unit+values | 0 | [650, 857, 1034, 1200, 1362, 1478, 1684, 2024, 2425] |  | N[107];A[16];H[73] |  |  |  | Serum |  | Venlafaxine+O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma |
| 5770 | tntvieritesti,terveyskeskuksille |  |  | 155 | 142 | 88% | name | 100 |  |  |  | BELOW 95% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 5771 | ts-jääleik |  |  | 101 | 99 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology frozen section [Interpretation] in Tissue |
| 5772 | u-pien.ep | e6/l | e6/l | 1002 | 851 | 95% | name+unit+values | 0 | [0, 0.1, 0.2, 0.4, 0.5, 0.8, 1.1, 1.7, 3.1] |  | H[7] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5773 | u-pienep | e6/l | e6/l | 218798 | 69568 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[,10] AM[,10] MF[,10] MM[,10] | N[149885];A[5046];H[4060] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5774 | u-pienep |  |  | 10036 | 7523 | 4% | name | 100 |  | AF[,10] AM[,1] | N[2804];A[6];H[38] | ABOVE <1%, BELOW <1% |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 5775 | u-överg.ep | u/field | u/field | 125 | 94 | 6% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[125] |  |  |  | Urine |  | Epithelial cells.transitional [#/area] in Urine by Light microscopy |
| 5776 | u-överg.ep |  |  | 2027 | 587 | 94% | name | 100 |  |  | N[2027] |  |  |  | Urine |  | Epithelial cells.transitional in Urine |
| 5777 | vb-happoemästase |  |  | 286 | 111 | 100% | name | 100 |  |  | N[15] |  |  |  | Venous blood |  | Gas panel - Venous blood |
| 5778 | vb-he-tase |  |  | 54963 | 11042 | 100% | name | 100 |  |  | N[18251] |  | vB-Happoemästase |  | Venous blood |  | Gas panel - Venous blood |
| 5779 | xxbaso | % | % | 199 | 161 | 100% | name+unit+values | 0 | [0, 1, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] | N[179];A[20] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 5780 | xxeos | % | % | 199 | 161 | 100% | name+unit+values | 0 | [1, 2, 2, 2, 3, 3, 3, 4, 6] | AF[1,5] AM[1,5] | N[170];A[29] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 5781 | xxlymf | % | % | 199 | 161 | 100% | name+unit+values | 0 | [19, 24, 27, 29, 31, 33, 35, 39, 42] | AF[20,45] AM[20,45] | N[167];A[32] |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood |
| 5782 | xxneut | % | % | 199 | 161 | 100% | name+unit+values | 0 | [45, 49, 52, 55, 57, 59, 63, 65, 70] | AF[41,81] AM[41,81] | N[185];A[14] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |

