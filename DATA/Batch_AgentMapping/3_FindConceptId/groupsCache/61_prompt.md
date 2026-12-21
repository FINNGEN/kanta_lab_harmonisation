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
Here is group 61.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3015916 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 103,590 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 189,160 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 174,410 |
| 3005629 | Inhaled oxygen flow rate | LOINC | TRUE |  | 1.000 | 172,450,490 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3006451 | Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 384,870 |
| 3011841 | English Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 2,380 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 3013004 | Penicillium sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3013101 | Penicillium notatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 463,240 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3024774 | Black Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 5,070 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 3000978 | Cashew nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 18,760 |
| 647643 | Cashew nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 42529189 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 645361 | Hazelnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.950 | 0 |
| 3023289 | California Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 11,490 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3026868 | Penicillium brevicompactum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 0 |
| 3020833 | Penicillium frequentans IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 0 |
| 3012647 | Walnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3038911 | Alpha-1-fetoprotein.tumor marker [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.939 | 61,060 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3027505 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3009306 | Alpha-1-Fetoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.928 | 2,558,300 |
| 1175777 | Alpha-1-Fetoprotein Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3025612 | Black Western Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.926 | 2,330 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3052099 | Cashew nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.923 | 0 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 3045958 | Alpha-1-Fetoprotein [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 40765841 | Cashew nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.918 | 1,260 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 647626 | Cashew nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.917 | 0 |
| 3041778 | Walnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.916 | 0 |
| 3021607 | Alpha-1-Fetoprotein [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.916 | 0 |
| 647057 | Hazelnut Pollen IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 646486 | English Walnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.915 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.915 | 0 |
| 3026744 | English Walnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 0 |
| 3015666 | Penicillium notatum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 1,920 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 28,290 |
| 3041451 | Hazelnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 40759329 | Cashew nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.912 | 0 |
| 3026187 | Black Walnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 2,460 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 40765812 | Hazelnut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 645233 | Penicillium mold IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.910 | 0 |
| 3041293 | ARIPiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.908 | 0 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 648629 | Hazelnut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 1617524 | Alpha-1-Fetoprotein [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 42529191 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 0 |
| 1617143 | Penicillium expansum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 36304010 | Dehydroaripiprazole [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.900 | 0 |
| 1617442 | Penicillium digitatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 3021891 | Penicillium roqueforti IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 0 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 13,850 |
| 40759404 | Hazelnut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3025145 | Paecilomyces sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.896 | 0 |
| 37170763 | Cashew nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.893 | 6,530 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 40767662 | Cashew nut recombinant (rAna o) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 42528717 | Cashew nut recombinant (rAna o) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.884 | 9,050 |
| 3000571 | Amphetamine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.882 | 1,120,370 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.870 | 9,018,420 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.866 | 51,190 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.864 | 634,720 |
| 648527 | Amphetamines [Measurement] in Urine | LOINC | FALSE |  | 0.859 | 0 |
| 42869590 | Oxygen/Gas total [Pure volume fraction] Inhaled gas | LOINC | TRUE |  | 0.854 | 12,950,830 |
| 44788837 | Urine amphetamine positive | SNOMED | TRUE |  | 0.853 | 0 |
| 648476 | Amphetamine+Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 40759128 | Platelet aggregation arachidonate induced in Blood --500 umol/L | LOINC | TRUE |  | 0.850 | 0 |
| 4141684 | Delivered oxygen flow rate | SNOMED | TRUE |  | 0.845 | 20,019,860 |
| 3013990 | Amphetamines [Presence] in Unknown substance | LOINC | TRUE |  | 0.843 | 0 |
| 4273557 | Amphetamine measurement | SNOMED | TRUE |  | 0.842 | 2,574,380 |
| 3050758 | Platelet aggregation arachidonate induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.841 | 32,370 |
| 44816822 | ARIPiprazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.837 | 0 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.836 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 3042111 | Morphology [Interpretation] in Bone marrow Narrative | LOINC | TRUE |  | 0.829 | 1,820 |
| 1761539 | Cariprazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3048603 | Platelet aggregation ADP induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.827 | 33,770 |
| 21491453 | ARIPiprazole [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.824 | 0 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.824 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.820 | 44,050 |
| 3041440 | Amphetamine+Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.819 | 13,700 |
| 40759134 | Platelet aggregation arachidonate induced ATP secretion in Blood --500 umol/L | LOINC | TRUE |  | 0.818 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3023194 | 9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.814 | 3,560 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.813 | 0 |
| 1092039 | Platelet aggregation arachidonate induced in Plasma --1 umol/L | LOINC | TRUE | % | 0.812 | 0 |
| 1761365 | Brexpiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.812 | 0 |
| 21492422 | ARIPiprazole [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.810 | 0 |
| 3020716 | Inhaled oxygen concentration | LOINC | TRUE |  | 0.808 | 527,455,540 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.807 | 2,770 |
| 646343 | ARIPiprazole [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.806 | 0 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.803 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.802 | 0 |
| 3038163 | Amphetamines [Presence] in Meconium | LOINC | TRUE |  | 0.799 | 7,180 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 4015594 | Platelet aggregation with arachidonate test | SNOMED | TRUE |  | 0.792 | 0 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.791 | 3,830 |
| 21491008 | Platelet aggregation arachidonate induced in Platelet rich plasma --1.6 mmol/L | LOINC | TRUE | % | 0.791 | 0 |
| 3042190 | Amphetamines [Presence] in Hair | LOINC | TRUE |  | 0.790 | 0 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 3024882 | Oxygen/Total gas setting [Volume Fraction] Ventilator | LOINC | TRUE |  | 0.780 | 80,358,120 |
| 4353936 | Inspired oxygen concentration | SNOMED | TRUE |  | 0.777 | 8,620,020 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 21491344 | Platelet aggregation ristocetin induced [Units/volume] in Blood --Low dose | LOINC | TRUE | 10*3.[arb'U]/L | 0.772 | 0 |
| 44782836 | Delivered oxygen flow rate to non ventilated lung | SNOMED | TRUE |  | 0.771 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 3008199 | Leukocytes [Morphology] in Bone marrow | LOINC | TRUE |  | 0.764 | 0 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 40484930 | Inspired oxygen tension | SNOMED | TRUE |  | 0.762 | 0 |
| 4064992 | Respiratory flow rate | SNOMED | TRUE |  | 0.758 | 0 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 3020213 | Oxygen gas flow setting Oxymiser | LOINC | TRUE |  | 0.756 | 10,080 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 44786887 | Cellularity assessment in Bone marrow Narrative | LOINC | TRUE |  | 0.740 | 1,390 |
| 3014080 | Oxygen gas flow Oxygen delivery system | LOINC | TRUE |  | 0.739 | 16,422,080 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 3044243 | Oxygen gas flow Oxygen delivery system --resting | LOINC | TRUE |  | 0.725 | 0 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.717 | 0 |
| 3003246 | Oxygen [Partial pressure] in Exhaled gas | LOINC | TRUE | mm[Hg] | 0.717 | 0 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.713 | 0 |
| 44786879 | Disease category [Interpretation] in Bone marrow | LOINC | TRUE |  | 0.713 | 1,290 |
| 3964706 | Oxygen/Gas total [Partial pressure] in Arterial blood and Inhaled gas | LOINC | TRUE | mm[Hg] | 0.712 | 0 |
| 3001553 | Platelets [Morphology] in Bone marrow | LOINC | TRUE |  | 0.710 | 30,240 |
| 3006818 | Oxygen/Gas total Inhaled gas by Helium single breath | LOINC | TRUE |  | 0.709 | 0 |
| 3025524 | Oxygen/Gas total Inhaled gas by Gas dilution.rebreath | LOINC | TRUE |  | 0.708 | 594,420 |
| 3023668 | Erythrocytes [Morphology] in Bone marrow | LOINC | TRUE |  | 0.706 | 8,360 |
| 4089495 | Extracorporeal gas exchange flow rate | SNOMED | TRUE |  | 0.705 | 0 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.702 | 0 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.701 | 46,710 |
| 3966462 | Oxygen/Gas total Gas delivery system --during inspiration | LOINC | TRUE |  | 0.700 | 0 |
| 4353613 | Respired oxygen concentration | SNOMED | TRUE |  | 0.698 | 0 |
| 3000022 | Inhaled oxygen mechanism Dose | LOINC | TRUE |  | 0.690 | 36,200 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2845 | ab-laaj-he |  |  | 951 | 548 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood | Antibiotic sensitivity | Blood gas panel - Arterial blood |
| 2846 | amp |  |  | 238 | 81 | 100% | name | 100 |  |  |  | POS 11%, NEG 79% |  |  |  |  | Amphetamine [Presence] |
| 2847 | b-adp | auc | auc | 392 | 103 | 100% | name+unit+values | 0 | [9, 14, 18, 24, 30, 36, 47, 61, 83] |  | N[111];A[6];L[243] |  |  |  | Blood |  | Platelet aggregation.adenosine diphosphate induced [Units] in Blood |
| 2848 | b-aspi | auc | auc | 392 | 103 | 100% | name+unit+values | 0 | [7, 11, 17, 24, 35, 50, 62, 80, 105] |  | N[62];A[9];L[284];H[18] |  |  |  | Blood |  | Platelet aggregation.arachidonic acid induced [Units] in Blood |
| 2849 | bm-aspir |  |  | 2021 | 1112 | 100% | name | 98.66 |  |  |  |  |  |  | Bone marrow |  | Cell morphology [Interpretation] in Bone marrow |
| 2850 | cladosp.he |  |  | 680 | 650 | 89% | name | 93.82 |  | AF[,0.35] AM[,0.35] | N[12];A[14] | BELOW 94% |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 2851 | happi | % | % | 838 | 168 | 48% | name+unit+values | 0.24 | [26, 30, 35, 40, 45, 50, 55, 65, 85] |  |  |  |  |  |  |  | Oxygen/Total gas [Volume Fraction] in Inspired gas |
| 2852 | happi | l | l | 132 | 107 | 8% | name+unit+values | 0 | [1, 1.5, 2, 2, 2, 3, 3, 4, 6] |  |  |  |  |  |  |  | Inhaled oxygen flow rate |
| 2853 | happi |  |  | 774 | 418 | 44% | name | 93.54 |  |  |  |  |  |  |  |  | Oxygen in Inspired gas |
| 2854 | p-psasäde | ug/l | ug/l | 1491 | 327 | 63% | name+unit+values | 0 | [0.08, 0.11, 0.16, 0.23, 0.31, 0.4, 0.57, 0.88, 1.73] |  | A[27] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2855 | p-psasäde |  |  | 876 | 207 | 37% | name | 100 |  |  |  | BELOW 99% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2856 | s-afospit | u/l | u/l | 179 | 157 | 96% | name+unit+values | 0 | [96, 105, 113, 118, 128, 140, 153, 190, 324] | AF[35,105] AM[40,130] | N[7];A[79];H[48] |  |  |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 2857 | s-afp/d | u/ml | u/ml | 236 | 232 | 83% | name+unit+values | 0 | [15.1, 17.2, 19.4, 21.7, 23.7, 26.2, 29.3, 33.2, 39.4] |  | N[76] |  |  |  | Serum |  | Alpha-1-fetoprotein [Units/volume] in Serum or Plasma |
| 2858 | s-caspähe | u/ml | u/ml | 972 | 892 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.04, 0.12, 1.29] |  | N[590];A[60];H[85] |  |  |  | Serum |  | Cashew nut IgE Ab [Units/volume] in Serum |
| 2859 | s-caspähe |  |  | 113 | 110 | 10% | name | 79.65 |  |  | N[13];A[11];H[6] | ABOVE 5%, BELOW 65% |  |  | Serum |  | Cashew nut IgE Ab [Units/volume] in Serum |
| 2860 | s-dharipi | ug/l | ug/l | 107 | 89 | 68% | name+unit+values | 0 | [38, 59, 76, 83, 100, 114, 123, 147, 175] |  | N[50] |  |  |  | Serum |  | Dehydroaripiprazole [Mass/volume] in Serum or Plasma |
| 2861 | s-hasspäe | u/ml | u/ml | 476 | 453 | 87% | name+unit+values | 1.05 | [0, 0.01, 0.03, 0.3, 1.09, 3.33, 6.57, 13.3, 30.5] | AF[,0.35] | N[61];A[202];H[50] |  |  |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 2862 | s-pensppe | u/ml | u/ml | 160 | 150 | 80% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.02, 0.02, 0.03, 0.03, 0.04, 0.07] |  | N[13] |  |  |  | Serum |  | Penicillium sp IgE Ab [Units/volume] in Serum |
| 2863 | s-sakspäe | u/ml | u/ml | 961 | 889 | 91% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.19, 1.39] |  | N[574];A[56];H[93] |  |  |  | Serum |  | Walnut IgE Ab [Units/volume] in Serum |
| 2864 | u-amp |  |  | 158 | 21 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Amphetamine in Urine |

