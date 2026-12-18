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
Here is group 67.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004840 | Cytomegalovirus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 15,020 |
| 3020679 | Measles virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 4,980 |
| 3009550 | Parvovirus B19 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3008321 | Parvovirus B19 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,800 |
| 3006120 | Parvovirus B19 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 9,390 |
| 3022575 | Varicella zoster virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 47,230 |
| 3012561 | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3016065 | Varicella zoster virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,460 |
| 3010130 | Cytomegalovirus IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 43,880 |
| 3007080 | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.971 | 78,420 |
| 3012321 | Varicella zoster virus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 2,340 |
| 3035300 | Varicella zoster virus IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.969 | 0 |
| 3013339 | Measles virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.969 | 278,700 |
| 3012732 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 0 |
| 3013332 | Cytomegalovirus IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.968 | 30,930 |
| 3026711 | Varicella zoster virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 0 |
| 3023895 | Varicella zoster virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 650,280 |
| 40761849 | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.967 | 2,360 |
| 3008105 | Epstein Barr virus capsid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 867,410 |
| 3024338 | Parvovirus B19 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 1,200 |
| 3015681 | Epstein Barr virus capsid IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 116,540 |
| 3017749 | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 42868421 | Varicella zoster virus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.964 | 0 |
| 1001779 | Varicella zoster virus Ab.IgM+total [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.964 | 0 |
| 3022386 | Varicella zoster virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.963 | 528,850 |
| 3005245 | Varicella zoster virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 6,500 |
| 3020457 | Parvovirus B19 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 107,600 |
| 3017889 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 3003122 | Herpes virus 6 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 2,010 |
| 3022222 | Epstein Barr virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 8,020 |
| 3012220 | Varicella zoster virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.955 | 20,630 |
| 3041187 | Herpes virus 6 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.954 | 0 |
| 3019014 | Varicella zoster virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 69,560 |
| 3015064 | Parvovirus B19 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.953 | 0 |
| 3018696 | Sindbis virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.953 | 0 |
| 3014150 | Varicella zoster virus Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.953 | 0 |
| 3032041 | Measles virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.952 | 0 |
| 40769153 | Epstein Barr virus nuclear 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.951 | 2,210 |
| 3006410 | Parvovirus B19 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 2,410 |
| 3006627 | Epstein Barr virus early IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 178,240 |
| 3023365 | Varicella zoster virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.950 | 0 |
| 3013969 | Varicella zoster virus IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 0 |
| 3046150 | Varicella zoster virus IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.949 | 0 |
| 3048929 | Epstein Barr virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 72,210 |
| 3043961 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.946 | 4,510 |
| 3042683 | Measles virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 24,270 |
| 3004318 | Varicella zoster virus IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.945 | 0 |
| 3007221 | Parvovirus B19 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 0 |
| 3026515 | Parvovirus B19 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.943 | 9,490 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.943 | 131,930 |
| 3006033 | Epstein Barr virus nuclear IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 1,250 |
| 3008360 | Epstein Barr virus capsid IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 112,770 |
| 3015635 | Cytomegalovirus IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 367,900 |
| 3001820 | Epstein Barr virus nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 645,790 |
| 3003538 | Epstein Barr virus nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 250,540 |
| 3009273 | Parvovirus B19 IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.940 | 0 |
| 3037241 | Varicella zoster virus IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.939 | 0 |
| 3021849 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.939 | 31,380 |
| 3038866 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3009594 | Cytomegalovirus Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 3002861 | Epstein Barr virus early IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 47,160 |
| 1259730 | Varicella zoster virus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.936 | 0 |
| 646147 | Varicella zoster virus IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.936 | 0 |
| 3003220 | Varicella zoster virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 12,650 |
| 3005356 | Cytomegalovirus IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 231,800 |
| 3041301 | Herpes virus 6 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 14,980 |
| 36031160 | Varicella zoster virus IgG Ab [Units/volume] in Specimen by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.934 | 0 |
| 36031875 | Tick-borne encephalitis virus IgM Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 3004721 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 3018239 | Cytomegalovirus [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 0.933 | 0 |
| 3032029 | Measles virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.933 | 320,810 |
| 3000212 | Varicella zoster virus IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 15,560 |
| 3006585 | Epstein Barr virus capsid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 823,320 |
| 3002026 | Herpes virus 6 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3017691 | Cytomegalovirus [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.932 | 0 |
| 3027352 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.931 | 0 |
| 648538 | Varicella zoster virus IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.931 | 0 |
| 645398 | Epstein Barr virus nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.931 | 0 |
| 3022706 | Epstein Barr virus capsid IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3018143 | Epstein Barr virus capsid IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 332,130 |
| 3010655 | Herpes virus 6 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3014148 | Varicella zoster virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.929 | 82,680 |
| 3009678 | Varicella zoster virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.928 | 160,990 |
| 3005739 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3034676 | Varicella zoster virus IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.927 | 0 |
| 1259720 | Varicella zoster virus IgA Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.927 | 0 |
| 3051272 | Parvovirus B19 IgG Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 0 |
| 3024489 | Varicella zoster virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 101,380 |
| 3019209 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.924 | 29,500 |
| 42868414 | European tick borne encephalitis virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 645375 | Varicella zoster virus Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.924 | 0 |
| 42868415 | European tick borne encephalitis virus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 3049675 | Varicella zoster virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 1,480 |
| 3007471 | Hantavirus puumala IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 3016816 | Cytomegalovirus IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.922 | 495,280 |
| 3041575 | Herpes virus 6 IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.920 | 0 |
| 3014661 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.920 | 0 |
| 649110 | Measles virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.920 | 0 |
| 3009871 | Measles virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 3013137 | Measles virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.919 | 17,310 |
| 3001145 | Cytomegalovirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.919 | 65,240 |
| 3032981 | Cytomegalovirus IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.919 | 28,920 |
| 3040400 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.919 | 2,200 |
| 36031432 | Sindbis virus IgM Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.918 | 0 |
| 649057 | Parvovirus B19 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3046440 | Herpes virus 6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3028479 | European tick borne encephalitis virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3018771 | Cytomegalovirus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.917 | 1,000 |
| 3053307 | Epstein Barr virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 13,700 |
| 3000723 | Epstein Barr virus nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 19,340 |
| 3041379 | Herpes virus 6 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3003185 | Cytomegalovirus IgG Ab [Units/volume] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 70,840 |
| 36031171 | Tick-borne encephalitis virus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 646708 | Epstein Barr virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 648467 | Measles virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3034073 | Sindbis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 0 |
| 3016472 | Cytomegalovirus Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.912 | 19,510 |
| 3020147 | Parvovirus B19 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 102,120 |
| 3037456 | Varicella zoster virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 8,190 |
| 3040735 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 3003526 | Cytomegalovirus IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.911 | 167,190 |
| 3022758 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 4,520 |
| 3016284 | Epstein Barr virus nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.910 | 3,180 |
| 3042715 | Varicella zoster virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 32,350 |
| 3017047 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3030062 | Cytomegalovirus [Presence] in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.908 | 1,190 |
| 3010630 | Parvovirus B19 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 36305885 | Varicella zoster virus Ag [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 3013927 | Measles virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 33,290 |
| 3029795 | Epstein Barr virus capsid Ab [Presence] in Serum | LOINC | TRUE |  | 0.907 | 0 |
| 648141 | Herpes virus 6 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3007533 | Epstein Barr virus nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.906 | 1,040 |
| 647613 | Varicella zoster virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3039226 | Herpes virus 6 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 3037084 | Varicella zoster virus Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.905 | 1,380 |
| 3006454 | Hantavirus puumala IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3045030 | Measles virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.904 | 22,580 |
| 3009308 | Rubella virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.903 | 6,520 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 0 |
| 3025587 | Parvovirus B19 IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.903 | 0 |
| 3017588 | European tick borne encephalitis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.903 | 0 |
| 646049 | Varicella zoster virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 648966 | Measles virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 646779 | Sindbis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 42868418 | European tick borne encephalitis virus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 1617098 | Herpes virus 6 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 0 |
| 36031964 | Sindbis virus IgG Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 37209012 | Varicella zoster virus antibody presence in serum | SNOMED | TRUE |  | 0.899 | 0 |
| 3039653 | Herpes virus 6 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 0 |
| 42868417 | European tick borne encephalitis virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.897 | 0 |
| 1617240 | Herpes virus 6 IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.897 | 0 |
| 36304490 | Epstein Barr virus Ab panel - Serum | LOINC | TRUE |  | 0.896 | 0 |
| 645110 | European tick borne encephalitis virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 3038125 | Measles virus Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 0 |
| 645754 | Herpes virus 6 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3020319 | Cytomegalovirus Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 0 |
| 645249 | Epstein Barr virus nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 1469824 | Tick borne encephalitis virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.892 | 0 |
| 645395 | Cytomegalovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.891 | 0 |
| 3007850 | Varicella zoster virus Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.890 | 0 |
| 1259614 | European tick borne encephalitis virus IgM Ab [Titer] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.890 | 0 |
| 37208983 | Epstein-Barr virus antibody presence in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 3050440 | Epstein Barr virus Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 3019331 | Cytomegalovirus Ab [Units/volume] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 3022158 | Cytomegalovirus Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.888 | 16,750 |
| 36032218 | Sindbis virus IgA Ab [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.888 | 0 |
| 3014994 | Measles virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.886 | 4,840 |
| 3017612 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 33,440 |
| 3019941 | Measles virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 124,160 |
| 37020040 | Cytomegalovirus [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.886 | 0 |
| 40483774 | Epstein-Barr virus antibody detected in serum | SNOMED | TRUE |  | 0.886 | 0 |
| 3046464 | Herpes virus 6 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 645400 | Herpes virus 6 IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 44806280 | Sindbis virus IgG antibody measurement | SNOMED | TRUE |  | 0.885 | 0 |
| 37208998 | Cytomegalovirus antibody presence in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3012887 | Cytomegalovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.882 | 145,060 |
| 3017918 | Cytomegalovirus IgG Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.882 | 5,060 |
| 646711 | Parvovirus B19 IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 42868419 | European tick borne encephalitis virus IgG Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 649025 | Cytomegalovirus IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3045181 | Cytomegalovirus [Presence] in Amniotic fluid by Organism specific culture | LOINC | TRUE |  | 0.877 | 0 |
| 3032878 | Herpes virus 6 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 36303346 | Cytomegalovirus [Presence] in Bone marrow by Organism specific culture | LOINC | TRUE |  | 0.876 | 0 |
| 36306169 | Cytomegalovirus [Presence] in Ocular fluid by Organism specific culture | LOINC | TRUE |  | 0.875 | 0 |
| 3031416 | Herpes virus 8 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 649055 | European tick borne encephalitis virus IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 44816737 | Sindbis virus Ab [Presence] in Serum by Hemagglutination inhibition | LOINC | TRUE |  | 0.873 | 0 |
| 40483773 | Cytomegalovirus antibody detected in serum | SNOMED | TRUE |  | 0.872 | 0 |
| 649588 | European tick borne encephalitis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.871 | 0 |
| 3036961 | Cytomegalovirus Ag [Presence] in Blood | LOINC | TRUE |  | 0.871 | 23,180 |
| 3027731 | Herpes virus 6 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.870 | 0 |
| 36305286 | Cytomegalovirus [Presence] in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.869 | 0 |
| 648909 | Varicella zoster virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.868 | 0 |
| 3005643 | Cytomegalovirus Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.866 | 0 |
| 645504 | Cytomegalovirus Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.864 | 0 |
| 3005596 | Cytomegalovirus Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.864 | 0 |
| 3034000 | Eastern equine encephalitis virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.862 | 0 |
| 42868544 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.857 | 0 |
| 42868416 | European tick borne encephalitis virus IgM Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.856 | 0 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.856 | 0 |
| 1617157 | Varicella zoster virus IgG Ab index [Units/volume] in Serum and CSF | LOINC | TRUE | 1 | 0.855 | 0 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.852 | 0 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 42868647 | JC virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.851 | 39,110 |
| 3012773 | Powassan virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.850 | 0 |
| 3025331 | Eastern equine encephalitis virus IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.846 | 0 |
| 3007330 | European tick borne encephalitis virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.845 | 0 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.844 | 0 |
| 3042582 | Sindbis virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.843 | 0 |
| 3022358 | Varicella zoster virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.842 | 1,190 |
| 3014504 | Hantavirus hantaan IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 0 |
| 3011050 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.838 | 0 |
| 3012447 | Hantavirus puumala IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.836 | 0 |
| 3034984 | Colorado tick fever virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.835 | 0 |
| 3016484 | Bebaru virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.833 | 0 |
| 1259655 | European tick borne encephalitis virus IgA Ab index in Serum and CSF | LOINC | TRUE | 1 | 0.829 | 0 |
| 3030867 | Eastern equine encephalitis virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.824 | 0 |
| 3030123 | Japanese encephalitis virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.822 | 0 |
| 3964760 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.820 | 0 |
| 3034557 | Hantavirus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.819 | 0 |
| 3006164 | Hantavirus hantaan Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.818 | 0 |
| 3966530 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 3016012 | Hantavirus puumala IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.809 | 0 |
| 3005402 | Barmah forest virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 0 |
| 3027721 | Dengue virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 0 |
| 3035640 | Getah virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.783 | 0 |
| 3016669 | Influenza virus A Ab [Presence] in Serum | LOINC | TRUE |  | 0.779 | 0 |
| 3035923 | BK virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.776 | 0 |
| 3028989 | Influenza virus Ab [Titer] in Serum | LOINC | FALSE |  | 0.775 | 0 |
| 3043632 | Herpes virus 8 Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 0 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.767 | 0 |
| 3016650 | Hepatitis A virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.765 | 637,090 |
| 3043538 | Influenza virus A+B Ab [Presence] in Serum | LOINC | TRUE |  | 0.764 | 0 |
| 3038427 | Herpes virus 8 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3966363 | PML Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3044430 | Adenovirus Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3004270 | JC virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.755 | 4,750 |
| 648040 | JC virus DNA [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.751 | 0 |
| 36031541 | Sindbis virus neutralizing antibody [Titer] in Specimen by Neutralization test | LOINC | TRUE | 1 | 0.751 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3117 | -cmvvi |  |  | 652 | 333 | 100% | name | 100 |  |  | N[9] |  | -Cytomegalovirus, viljely |  |  |  | Cytomegalovirus [Presence] in Specimen by Organism specific culture |
| 3118 | li-tbeab |  |  | 1090 | 1034 | 100% | name | 100 |  |  | N[182] |  | Li-Puutiaisaivokuumevirus, vasta-aineet |  | Cerebrospinal fluid |  | Tick-borne encephalitis virus Ab in Cerebral spinal fluid |
| 3119 | li-tbeabg |  |  | 654 | 613 | 100% | name | 100 |  |  | N[52] | POS 8%, NEG 29%, BELOW 61% | Li-Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Tick-borne encephalitis virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3120 | li-tbeabm |  |  | 1361 | 1259 | 100% | name | 100 |  |  | N[162];A[53] | POS 5%, NEG 92% | Li-Puutiaisaivokuumevirus, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Tick-borne encephalitis virus IgM Ab [Presence] in Cerebral spinal fluid |
| 3121 | li-vzvab |  |  | 646 | 570 | 100% | name | 100 |  |  | N[7] |  | Li-Vesirokkovirus, vasta-aineet |  | Cerebrospinal fluid |  | Varicella zoster virus Ab in Cerebral spinal fluid |
| 3122 | li-vzvabg |  |  | 1117 | 1017 | 92% | name | 100 |  |  | N[7] | NEG 22%, ABOVE <1%, BELOW 69% | Li-Vesirokkovirus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Varicella zoster virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3123 | li-vzvabm |  |  | 1208 | 1094 | 100% | name | 100 |  |  | N[11] | NEG 95%, BELOW <1% | Li-Vesirokkovirus, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Varicella zoster virus IgM Ab [Presence] in Cerebral spinal fluid |
| 3124 | s-cmvab |  |  | 16285 | 10934 | 100% | name | 100 |  |  | N[3020];A[32] |  | S -Cytomegalovirus, vasta-aineet |  | Serum |  | Cytomegalovirus Ab in Serum |
| 3125 | s-cmvabg | au/ml | au/ml | 3539 | 2763 | 21% | name+unit+values | 0 | [50, 84, 110, 130, 150, 170, 190, 210, 230] |  | N[1222] |  | S -Cytomegalovirus, IgG-vasta-aineet |  | Serum |  | Cytomegalovirus IgG Ab [Units/volume] in Serum |
| 3126 | s-cmvabg | eiu | eiu | 1666 | 1118 | 10% | name+unit+values | 0 | [21, 29, 35, 41, 48, 54, 63, 74, 103] |  | N[45] |  | S -Cytomegalovirus, IgG-vasta-aineet |  | Serum |  | Cytomegalovirus IgG Ab [Units/volume] in Serum |
| 3127 | s-cmvabg | u/ml | u/ml | 2900 | 2236 | 17% | name+unit+values | 0 | [58, 80, 93, 102, 112, 122, 132, 144, 160] | AF[0,12] AM[0,12] | N[26];A[896];H[203] |  | S -Cytomegalovirus, IgG-vasta-aineet |  | Serum |  | Cytomegalovirus IgG Ab [Units/volume] in Serum |
| 3128 | s-cmvabg |  |  | 8606 | 5765 | 51% | name+values | 96.6 | [25.9, 45.6, 65.7, 76.6, 85.4, 94, 100, 130, 180] | AF[0,12] AM[0,12] | N[1898];A[391];H[35] | POS 4%, NEG 6%, ABOVE 33%, BELOW 48% | S -Cytomegalovirus, IgG-vasta-aineet |  | Serum |  | Cytomegalovirus IgG Ab [Units/volume] in Serum |
| 3129 | s-cmvabm |  |  | 15679 | 10703 | 99% | name+values | 99.04 | [5.28, 6.22, 7.2, 8.45, 9.58, 11.6, 14.4, 20.1, 29.5] | AF[,18] | N[2826];A[532] | POS 7%, NEG 81%, BELOW 5% | S -Cytomegalovirus, IgM-vasta-aineet |  | Serum |  | Cytomegalovirus IgM Ab [Presence] in Serum |
| 3130 | s-ebnaab |  |  | 641 | 565 | 82% | name | 97.66 |  |  | A[95] | POS 14%, NEG 6%, ABOVE 7%, BELOW 3% | S -Epstein-Barrin virus, tuma-antigeeni, vasta-aineet |  | Serum |  | Epstein Barr virus nuclear Ab in Serum |
| 3131 | s-ebvab |  |  | 14833 | 11324 | 100% | name | 100 |  |  | N[2912] |  | S -Epstein-Barrin virus, vasta-aineet |  | Serum |  | Epstein Barr virus Ab in Serum |
| 3132 | s-ebvabg | eiu | eiu | 861 | 712 | 6% | name+unit+values | 0 | [20, 30, 45, 55, 60, 70, 80, 85, 95] |  | N[42] |  | S -Epstein-Barrin virus, IgG-vasta-aineet |  | Serum |  | Epstein Barr virus IgG Ab [Units/volume] in Serum |
| 3133 | s-ebvabg | u/ml | u/ml | 7912 | 6548 | 54% | name+unit+values | 0 | [66, 100, 130, 152, 180, 210, 280, 387, 565] | AF[0,20] AM[0,20] | N[1696];A[582];H[295] |  | S -Epstein-Barrin virus, IgG-vasta-aineet |  | Serum |  | Epstein Barr virus IgG Ab [Units/volume] in Serum |
| 3134 | s-ebvabg |  |  | 5864 | 4503 | 40% | name+values | 92.85 | [45, 65, 84, 100, 140, 171, 249, 330, 460] | AF[0,20] AM[0,20] | N[1194];A[480];H[91] | POS 7%, NEG 3%, ABOVE 51%, BELOW 26% | S -Epstein-Barrin virus, IgG-vasta-aineet |  | Serum |  | Epstein Barr virus IgG Ab [Units/volume] in Serum |
| 3135 | s-ebvabm |  |  | 14577 | 11232 | 99% | name | 99.65 |  | AF[,20] | N[3007];A[177] | POS 4%, NEG 83%, ABOVE <1%, BELOW 6% | S -Epstein-Barrin virus, IgM-vasta-aineet |  | Serum |  | Epstein Barr virus IgM Ab [Presence] in Serum |
| 3136 | s-hhv6ab |  |  | 692 | 547 | 100% | name | 100 |  |  | N[84] |  | S -Human herpes -virus 6, vasta-aineet |  | Serum |  | Human herpesvirus 6 Ab in Serum |
| 3137 | s-hhv6abg | eiu | eiu | 777 | 682 | 73% | name+unit+values | 0 | [26, 40, 52, 65, 79, 91, 103, 123, 149] |  | N[51] |  | S -Human herpesvirus-6, IgG-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgG Ab [Units/volume] in Serum |
| 3138 | s-hhv6abm |  |  | 1067 | 900 | 100% | name | 100 |  |  | N[90] | POS 6%, NEG 89% | S -Human herpesvirus-6, IgM-vasta-aineet |  | Serum |  | Human herpesvirus 6 IgM Ab [Presence] in Serum |
| 3139 | s-jcvab |  |  | 1753 | 649 | 100% | name | 100 |  |  | N[545];A[109] | POS 29%, NEG 62% | S -JC-virus, vasta-aineet |  | Serum |  | JC polyomavirus Ab [Presence] in Serum |
| 3140 | s-morbab |  |  | 1165 | 1099 | 100% | name | 100 |  |  | N[357] |  | S -Tuhkarokkovirus, vasta-aineet |  | Serum |  | Measles virus Ab in Serum |
| 3141 | s-morbabg |  |  | 1695 | 1602 | 81% | name | 98.53 |  |  | N[662];A[63] | POS 63%, NEG 6%, ABOVE 19%, BELOW 2% | S -Tuhkarokkovirus, IgG-vasta-aineet |  | Serum |  | Measles virus IgG Ab in Serum |
| 3142 | s-morbabm |  |  | 1059 | 1022 | 100% | name | 100 |  |  | N[338] | NEG 92% | S -Tuhkarokkovirus, IgM-vasta-aineet |  | Serum |  | Measles virus IgM Ab [Presence] in Serum |
| 3143 | s-parvab |  |  | 3284 | 2545 | 100% | name | 100 |  |  | N[452];A[26] |  | S -Parvovirus, vasta-aineet |  | Serum |  | Parvovirus B19 Ab in Serum |
| 3144 | s-parvabg | titre | titre | 561 | 470 | 18% | name+unit+values | 0 | [200, 400, 800, 800, 800, 1600, 1600, 1600, 1600] |  | N[59];A[19] |  | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Titer] in Serum |
| 3145 | s-parvabg |  |  | 2218 | 1740 | 70% | name+values | 92.11 | [4.6, 10, 27, 46.7, 200, 400, 800, 1600, 1600] | AF[0,0.9] | N[391];A[130];H[44] | POS 13%, NEG 16%, ABOVE 11%, BELOW 48% | S -Parvovirus, IgG-vasta-aineet |  | Serum |  | Parvovirus B19 IgG Ab [Units/volume] in Serum |
| 3146 | s-parvabm |  |  | 3154 | 2543 | 100% | name | 99.49 |  |  | N[435];A[20] | POS 2%, NEG 92%, BELOW <1% | S -Parvovirus, IgM-vasta-aineet |  | Serum |  | Parvovirus B19 IgM Ab [Presence] in Serum |
| 3147 | s-puumab |  |  | 6059 | 5277 | 100% | name | 100 |  |  | N[891];A[12] | POS <1%, NEG <1% | S -Puumala-virus, vasta-aineet |  | Serum |  | Puumala virus Ab in Serum |
| 3148 | s-puumabg |  |  | 5672 | 5147 | 98% | name+values | 93.48 | [0.11, 0.16, 0.19, 0.24, 0.3, 0.37, 0.53, 1.15, 3.05] |  | N[875];A[203];H[61] | POS 12%, NEG 62%, ABOVE <1%, BELOW 15% | S -Puumala-virus, IgG-vasta-aineet |  | Serum |  | Puumala virus IgG Ab [Units/volume] in Serum |
| 3149 | s-puumabm |  |  | 6048 | 5450 | 100% | name+values | 94.26 | [0.22, 0.28, 0.32, 0.37, 0.4, 0.5, 0.64, 1.08, 3.65] |  | N[822];A[236];AA[9];H[74] | POS 8%, NEG 81% | S -Puumala-virus, IgM-vasta-aineet |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum |
| 3150 | s-puumabo |  |  | 3123 | 2713 | 100% | name | 100 |  |  | N[230];A[142] | POS 9%, NEG 64% | S -Puumala-virus, IgM-vasta-aineet (kval) |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum |
| 3151 | s-sindab |  |  | 1126 | 913 | 100% | name | 100 |  |  | N[135] | POS 2% | S -Sindbis-virus, vasta-aineet |  | Serum |  | Sindbis virus Ab in Serum |
| 3152 | s-sindabg |  |  | 998 | 860 | 96% | name | 99.2 |  |  | N[127];A[95] | POS 19%, NEG 54%, BELOW 19% | S -Sindbis-virus, IgG-vasta-aineet |  | Serum |  | Sindbis virus IgG Ab in Serum |
| 3153 | s-sindabm |  |  | 1043 | 892 | 100% | name | 100 |  |  | N[139];A[53] | POS 14%, NEG 75% | S -Sindbis-virus, IgM-vasta-aineet |  | Serum |  | Sindbis virus IgM Ab [Presence] in Serum |
| 3154 | s-tbeab |  |  | 2586 | 2277 | 100% | name | 100 |  |  | N[461];A[9] |  | S -Puutiaisaivokuumevirus, vasta-aineet |  | Serum |  | Tick-borne encephalitis virus Ab in Serum |
| 3155 | s-tbeabg |  |  | 1722 | 1550 | 89% | name | 99.3 |  | AF[,16] AM[,16] | N[483];A[50] | POS 7%, NEG 20%, ABOVE 3%, BELOW 43% | S -Puutiaisaivokuumevirus, IgG-vasta-aineet |  | Serum |  | Tick-borne encephalitis virus IgG Ab [Units/volume] in Serum |
| 3156 | s-tbeabm |  |  | 2649 | 2353 | 99% | name | 98.23 |  |  | N[414];A[114] | POS 7%, NEG 89% | S -Puutiaisaivokuumevirus, IgM-vasta-aineet |  | Serum |  | Tick-borne encephalitis virus IgM Ab [Presence] in Serum |
| 3157 | s-virab |  |  | 1327 | 1069 | 100% | name | 100 |  |  | N[51] |  | S -Virus, vasta-aineet |  | Serum |  | Virus Ab in Serum |
| 3158 | s-vzvab |  |  | 8817 | 7533 | 100% | name | 100 |  |  | N[1956] |  | S -Vesirokkovirus, vasta-aineet |  | Serum |  | Varicella zoster virus Ab in Serum |
| 3159 | s-vzvabg | eiu | eiu | 3821 | 3520 | 39% | name+unit+values | 0 | [26, 39, 50, 58, 66, 72, 78, 85, 95] |  | N[767] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 3160 | s-vzvabg | index | index | 536 | 508 | 5% | name+unit+values | 0 | [22, 26, 28, 30, 31, 33, 34, 36, 37] |  | N[496] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Ratio] in Serum |
| 3161 | s-vzvabg | iu/l | iu/l | 1514 | 1360 | 15% | name+unit+values | 0 | [334, 485, 787, 1089, 1454, 1885, 2354, 3025, 3811] |  | N[521] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 3162 | s-vzvabg | miu/ml | miu/ml | 1567 | 1494 | 16% | name+unit+values | 0 | [366.5, 589, 803.2, 1006, 1290, 1500, 1756, 2018, 2480] | AF[0,150] AM[0,150] | N[123];A[71];H[144] |  | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 3163 | s-vzvabg |  |  | 2389 | 2249 | 24% | name+values | 79.2 | [16, 31, 48, 63, 78, 122.8, 469, 1231, 2003] | AF[100,150] | N[446];A[16];H[69] | POS 44%, NEG 4%, ABOVE 11%, BELOW 14% | S -Vesirokkovirus, IgG-vasta-aineet |  | Serum |  | Varicella zoster virus IgG Ab [Units/volume] in Serum |
| 3164 | s-vzvabm |  |  | 8800 | 7855 | 100% | name+values | 98.69 | [0.1, 0.2, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.5] | AF[0,0.89] | N[1851];A[54] | POS 2%, NEG 93%, BELOW <1% | S -Vesirokkovirus, IgM-vasta-aineet |  | Serum |  | Varicella zoster virus IgM Ab [Presence] in Serum |

