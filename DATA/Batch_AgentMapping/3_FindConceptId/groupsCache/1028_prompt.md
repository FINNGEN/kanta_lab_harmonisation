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
Here is group 1028.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3020148 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 187,330 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,588,590 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 11,539,260 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3010645 | SCL-70 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 372,910 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3001199 | Ribosomal P Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 117,980 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 1,651,460 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.980 | 85,270 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.971 | 146,190 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 175,860 |
| 40759660 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 62,960 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.961 | 0 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.959 | 254,950 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.957 | 0 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 69,650 |
| 3052539 | Ribosomal P Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 20,720 |
| 40761552 | Glutamate decarboxylase 65 Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.953 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 109,190 |
| 3027238 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.952 | 2,028,510 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.951 | 0 |
| 3026156 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.950 | 8,160 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.949 | 0 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 3,411,940 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 27,120 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.947 | 2,521,900 |
| 649563 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.947 | 0 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.945 | 29,030 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 98,550 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 72,970 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.938 | 0 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 121,560 |
| 36303263 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 1,950 |
| 3000016 | Trichinella spiralis Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 0 |
| 645430 | Glutamate decarboxylase 65 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.935 | 0 |
| 3022109 | Rabies virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 0 |
| 3042118 | Hepatitis B virus core IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 86,640 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3043974 | Hepatitis B virus core IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 36660332 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 8,090 |
| 3017897 | Schistosoma sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 0 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.930 | 0 |
| 3036282 | Hepatitis B virus core Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 2,115,360 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.929 | 0 |
| 40766068 | SCL-70 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.924 | 0 |
| 3001770 | Rabies virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.924 | 0 |
| 3004885 | Ribosomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 0 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3039185 | Ribosomal P IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 1,470 |
| 647632 | Ribosomal P Ab [Measurement] in Serum | LOINC | FALSE |  | 0.919 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.918 | 5,576,950 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 3002814 | Trichinella spiralis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 3004593 | Baker's yeast IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 43,300 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.915 | 1,190 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 0 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.913 | 0 |
| 3008092 | Baker's yeast IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 47,520 |
| 3026652 | Mitochondria Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.911 | 93,950 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 17,990 |
| 40759598 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 99,600 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 0.910 | 13,563,770 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.910 | 0 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.906 | 1,970,780 |
| 40766131 | SCL-70 extractable nuclear Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 59,620 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.903 | 0 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 28,420 |
| 648858 | Trichinella spiralis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 3017423 | Schistosoma sp Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3037941 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 3011685 | Trichinella spiralis Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 114,160 |
| 3032642 | Schistosoma sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 0 |
| 3034744 | Schistosoma sp Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.900 | 0 |
| 36660219 | Glutamate decarboxylase 65 IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.900 | 3,010 |
| 3002302 | Hepatitis C virus Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.900 | 261,620 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 21,080 |
| 3000307 | PM-SCL extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 8,210 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3009677 | Dengue virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 2,130 |
| 1761576 | Dengue virus Ab.IgG Panel - Serum, Plasma or Blood | LOINC | TRUE |  | 0.897 | 0 |
| 3003980 | Hepatitis C virus 5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.897 | 0 |
| 648182 | Rabies virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 3043270 | Ribosomal P IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 1,990 |
| 3015352 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 97,480 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3018923 | Trichinella spiralis Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.893 | 0 |
| 3025527 | Filaria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.893 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3032307 | Rabies virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.892 | 332,110 |
| 3044442 | Hepatitis C virus c100p+5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 3009903 | Trichinella spiralis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 11,440 |
| 3008623 | Trichinella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 645270 | Filaria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.889 | 0 |
| 3041139 | Rabies virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 0 |
| 40766268 | SCL-70 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.888 | 0 |
| 40766067 | SCL-70 extractable nuclear Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3052881 | Baker's yeast IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 22,490 |
| 3015350 | Toxocara sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 0 |
| 36303483 | Ribosomal Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.884 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 645609 | Neutrophil cytoplasmic Ab [Measurement] in Serum | LOINC | FALSE |  | 0.884 | 0 |
| 3049738 | Baker's yeast IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.884 | 33,730 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 186,780 |
| 3044835 | Schistosoma sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 5,980 |
| 3023649 | Toxocara canis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 2,960 |
| 649184 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 1092048 | Dengue virus Ab.IgG and IgM and NS1 Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.882 | 0 |
| 3034702 | Rabies virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 190,160 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 190,160 |
| 3015458 | Brewer's yeast IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 42529566 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 2,990 |
| 3051935 | DNA double strand Ab [Units/volume] in Serum by Farr method | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 20,430 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.880 | 20,170 |
| 3008421 | Schistosoma sp Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.879 | 0 |
| 3025760 | Thyroperoxidase IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 3040829 | Ribosomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.879 | 0 |
| 645889 | Dengue virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.879 | 0 |
| 3031961 | Filaria Ag [Presence] in Serum | LOINC | TRUE |  | 0.878 | 0 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.878 | 15,340 |
| 3013631 | Dengue virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.877 | 0 |
| 3005035 | Ribosomal P Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 3021204 | Schistosoma mansoni Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 123,400 |
| 3039878 | Trichinella spiralis IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 645481 | Schistosoma sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 3005666 | Schistosoma sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3015291 | Toxocara canis IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3028299 | Trichinella spiralis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3000336 | Ribosomal Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3017728 | Trichinella spiralis IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3005878 | Neutrophil cytoplasmic IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3011330 | Toxocara canis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 0 |
| 3043429 | Thyroperoxidase Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.871 | 73,150 |
| 647743 | Baker's yeast IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.871 | 0 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3029206 | Dengue virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.870 | 0 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 33,100 |
| 1988935 | Schistosoma sp 95kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.869 | 0 |
| 3037058 | DNA double strand Ab [Mass/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3002484 | Dengue virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3037644 | Dengue virus IgG and IgM panel - Serum by Immunoassay | LOINC | TRUE |  | 0.868 | 0 |
| 40761127 | Rabies virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 3032541 | Toxocara canis Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.868 | 0 |
| 3017362 | Filaria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 40766093 | Thyroperoxidase Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 95,280 |
| 40766267 | Ribosomal P Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.867 | 0 |
| 648215 | Thyroperoxidase Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3039425 | Mitochondria M2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3017186 | Dengue virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.866 | 0 |
| 40766058 | Ribosomal P Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.866 | 0 |
| 3038705 | Toxocara canis IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.866 | 4,980 |
| 40759272 | Candida albicans IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 3028312 | Toxocara canis IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 40766017 | Mitochondria M5 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.861 | 0 |
| 3036761 | Dengue virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.859 | 0 |
| 3037035 | Baker's yeast IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.859 | 4,680 |
| 3037623 | Mitochondria Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.859 | 0 |
| 3011407 | Baker's yeast IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 63,790 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 36305540 | Dengue virus IgG and IgM panel - Serum Qualitative | LOINC | TRUE |  | 0.858 | 0 |
| 3040010 | Toxocara canis IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 1617492 | Rabies virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.857 | 0 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.857 | 0 |
| 1761425 | Dengue virus IgG Ab [Interpretation] in Serum, Plasma or Blood | LOINC | TRUE |  | 0.856 | 0 |
| 3005413 | Rabies virus Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 0 |
| 40759751 | Mitochondria M2 IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.855 | 0 |
| 37173372 | Rabies virus antibody in serum qualitative result | SNOMED | TRUE |  | 0.854 | 0 |
| 3040929 | Toxocara canis IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.854 | 0 |
| 40759570 | Baker's yeast IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.852 | 0 |
| 648807 | Ribosomal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.852 | 0 |
| 646463 | Baker's yeast IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.849 | 0 |
| 3024623 | Toxocara canis IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.849 | 0 |
| 40759904 | Baker's yeast Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.848 | 0 |
| 37172344 | Saccharomyces cerevisiae IgA antibody in serum qualitative result | SNOMED | TRUE |  | 0.848 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3006212 | Brewer's yeast IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.844 | 3,920 |
| 1988821 | Filaria IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.844 | 0 |
| 40766056 | Ribosomal IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 3023158 | Filaria IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 0 |
| 3006693 | Filaria Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.835 | 0 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3030731 | Filaria IgG1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.832 | 0 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3029699 | Filaria IgG2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.828 | 0 |
| 3035243 | Filaria Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 0 |
| 3001742 | Ribosomal Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.823 | 0 |
| 3018343 | Dengue virus 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.817 | 0 |
| 3023392 | Dengue virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.815 | 0 |
| 40759267 | Fungal Ab panel - Serum | LOINC | TRUE |  | 0.814 | 0 |
| 42868647 | JC virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.810 | 39,110 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.797 | 1,370 |
| 1259690 | Tick-borne Ab panel - Serum | LOINC | TRUE |  | 0.794 | 0 |
| 1988597 | Helicobacter pylori Ab panel - Serum | LOINC | TRUE |  | 0.786 | 0 |
| 649111 | JC virus DNA [Measurement] in Blood | LOINC | FALSE |  | 0.784 | 0 |
| 1988374 | Campylobacter sp Ab panel - Serum | LOINC | TRUE |  | 0.772 | 0 |
| 36204263 | JC virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.766 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.766 | 18,220 |
| 4213164 | Parasite serologic study | SNOMED | TRUE |  | 0.764 | 283,030 |
| 3031850 | Echovirus Ab panel - Serum | LOINC | TRUE |  | 0.762 | 0 |
| 1988737 | Toxoplasma gondii Ab bands panel - Serum by Immunoblot | LOINC | TRUE |  | 0.761 | 0 |
| 1988186 | Chlamydophila psittaci Ab panel - Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3035923 | BK virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.752 | 0 |
| 3043632 | Herpes virus 8 Ab [Presence] in Serum | LOINC | TRUE |  | 0.750 | 0 |
| 3038427 | Herpes virus 8 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.738 | 0 |
| 3046440 | Herpes virus 6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.732 | 0 |
| 40766205 | BK virus DNA [Presence] in Blood | LOINC | TRUE |  | 0.730 | 7,370 |
| 648040 | JC virus DNA [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.728 | 0 |
| 3004270 | JC virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.728 | 4,750 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1216 | -scl-70-ab(ib) |  |  | 149 | 146 | 100% | name | 100 |  |  | N[30] | NEG 100% |  |  |  |  | Scl-70 extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 1217 | 3990ts-fnab |  |  | 202 | 125 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 1218 | b-jcv-ab |  |  | 434 | 185 | 100% | name | 100 |  |  |  | POS 27%, NEG 65% |  |  | Blood | Antibodies | JC polyomavirus Ab [Presence] in Blood |
| 1219 | p-dnegab |  |  | 165 | 118 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Dengue virus Ab in Serum or Plasma |
| 1220 | p-urarasb | umol/l | umol/l | 373 | 125 | 44% | name+unit+values | 0 | [31, 40, 54, 68, 91, 113, 148, 205, 293] |  | N[47];A[130];L[133] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 1221 | p-urarasb |  |  | 474 | 125 | 56% | name | 100 |  |  | A[261];L[187] | BELOW 98% |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 1222 | ribos-p-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Ribosomal P Ab [Presence] in Serum by Immunoblot |
| 1223 | s-ancabk |  |  | 422 | 394 | 100% | name | 100 |  |  | N[172] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab in Serum |
| 1224 | s-ancak |  |  | 258 | 246 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Neutrophil cytoplasmic Ab in Serum |
| 1225 | s-ascaba |  |  | 285 | 260 | 78% | name | 96.49 |  |  | N[79];A[10] | BELOW 94% |  |  | Serum |  | Saccharomyces cerevisiae IgA Ab [Units/volume] in Serum |
| 1226 | s-ascabg |  |  | 302 | 281 | 83% | name | 97.68 |  |  | N[90];A[8] | BELOW 96% |  |  | Serum |  | Saccharomyces cerevisiae IgG Ab [Units/volume] in Serum |
| 1227 | s-denagab |  |  | 131 | 118 | 100% | name | 100 |  |  | N[16] |  |  |  | Serum |  | Dengue virus Ag and Ab panel - Serum |
| 1228 | s-dnan-ab | iu/ml | iu/ml | 120 | 96 | 15% | name+unit+values | 0 | [1, 2, 2, 3, 4, 6, 8, 10, 20] |  | A[23] |  |  |  | Serum | Antibodies | DNA double stranded Ab [Units/volume] in Serum |
| 1229 | s-dnan-ab |  |  | 612 | 489 | 78% | name | 100 |  |  | A[9] | BELOW 49% |  |  | Serum | Antibodies | DNA double stranded Ab [Units/volume] in Serum |
| 1230 | s-dnanab. | kiu/l | kiu/l | 3598 | 2057 | 89% | name+unit+values | 0 | [0.6, 0.8, 1, 1.3, 1.8, 2.6, 4.5, 11, 32] | AF[0,10] AM[0,10] | A[754] |  |  |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 1231 | s-dnanab. |  |  | 450 | 369 | 11% | name | 100 |  | AF[0,10] AM[0,10] |  | BELOW 70% |  |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 1232 | s-filaab. | od | od | 150 | 138 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.36] |  | N[44] |  |  |  | Serum |  | Filaria sp Ab in Serum |
| 1233 | s-gad65ab |  |  | 142 | 133 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Glutamate decarboxylase 65 Ab [Units/volume] in Serum |
| 1234 | s-hbc-ab |  |  | 149 | 134 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Serum | Antibodies | Hepatitis B virus core Ab [Presence] in Serum |
| 1235 | s-hcv-ab |  |  | 438 | 333 | 100% | name | 100 |  |  | A[6] | POS 2%, NEG 83% |  |  | Serum | Antibodies | Hepatitis C virus Ab [Presence] in Serum |
| 1236 | s-jgadab |  |  | 162 | 159 | 95% | name | 100 |  |  |  | BELOW 96% |  |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 1237 | s-matoab |  |  | 308 | 273 | 100% | name | 100 |  |  | N[53] |  |  |  | Serum |  | Parasite Ab panel - Serum |
| 1238 | s-mito-ab |  |  | 385 | 355 | 98% | name | 100 |  | AF[,40] AM[,40] | A[12] | NEG 69%, BELOW 28% |  |  | Serum | Antibodies | Mitochondrial Ab [Titer] in Serum |
| 1239 | s-raab |  |  | 142 | 119 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Rabies virus Ab in Serum |
| 1240 | s-rib-pab |  |  | 175 | 171 | 64% | name | 100 |  | AF[,7] |  | BELOW 94% |  |  | Serum |  | Ribosomal P Ab [Units/volume] in Serum |
| 1241 | s-schiaab | od | od | 215 | 200 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[76] |  |  |  | Serum |  | Schistosoma sp Ab in Serum |
| 1242 | s-schimab | od | od | 216 | 201 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[75];A[10] |  |  |  | Serum |  | Schistosoma sp Ab in Serum |
| 1243 | s-scl70-ab | u/ml | u/ml | 122 | 90 | 68% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1, 1.1, 1.2, 1.4, 1.8] |  |  |  |  |  | Serum | Antibodies | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 1244 | s-tocaab. | od | od | 150 | 138 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[45] |  |  |  | Serum |  | Toxocara canis Ab in Serum |
| 1245 | s-tpo-ab |  |  | 213 | 201 | 71% | name | 82.63 |  | AF[,25] AM[,25] | A[41] | ABOVE 5%, BELOW 72% |  |  | Serum | Antibodies | Thyroid peroxidase Ab [Units/volume] in Serum |
| 1246 | s-trspab. | od | od | 150 | 138 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[46] |  |  |  | Serum |  | Trichinella spiralis Ab in Serum |
| 1247 | s-tsh-abr | mu/l | mu/l | 2402 | 947 | 88% | name+unit+values | 0 | [0.52, 0.75, 0.97, 1.22, 1.5, 1.83, 2.29, 3.13, 4.95] |  | N[115] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1248 | s-tsh-abr |  |  | 316 | 224 | 12% | name | 91.46 |  |  | N[39] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |

