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
Here is group 39.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3006899 | Norfloxacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 76,070 |
| 3052592 | Norovirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 7,250 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.984 | 1,334,960 |
| 3012749 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.977 | 1,980 |
| 3042973 | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone | LOINC | TRUE | nmol/L | 0.976 | 0 |
| 3015707 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.965 | 1,720 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 3032511 | Borrelia burgdorferi 37kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.963 | 0 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 3024900 | Borrelia burgdorferi 28kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.959 | 0 |
| 3016924 | Borrelia burgdorferi 29kD Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.959 | 0 |
| 3032709 | Borrelia burgdorferi 31kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.958 | 0 |
| 3027883 | Borrelia burgdorferi 30kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.958 | 0 |
| 3028721 | Borrelia burgdorferi 93kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.957 | 3,870 |
| 3016388 | Borrelia burgdorferi 25kD Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.957 | 0 |
| 3031883 | Borrelia burgdorferi 35kD IgG Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.956 | 0 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 714,800 |
| 40761025 | Borrelia burgdorferi C6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 21,440 |
| 3043338 | Cortisol [Moles/volume] in Serum or Plasma --pre dose dexamethasone | LOINC | TRUE | nmol/L | 0.947 | 0 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.946 | 13,850 |
| 21494261 | Hazelnut recombinant (rCor a) 14 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 13,680 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 343,340 |
| 40757342 | Cortisol [Moles/volume] in Serum or Plasma --24 hours post dose dexamethasone | LOINC | TRUE | nmol/L | 0.940 | 0 |
| 40761847 | Hazelnut recombinant (rCor a) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.937 | 13,890 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 21,030 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 714,730 |
| 1617625 | Cortisol [Moles/volume] in Serum or Plasma --post dose dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.936 | 0 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 2,720 |
| 42529122 | Norovirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.931 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 42870531 | Hazelnut recombinant (rCor a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 13,920 |
| 1259627 | Norovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 0 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 3019417 | Norclozapine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 1,420 |
| 3048821 | Cortisol [Moles/volume] in Serum or Plasma --post 1 mg dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.928 | 0 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 308,090 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.927 | 0 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 2,720 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.926 | 0 |
| 3049167 | Cortisol [Mass/volume] in Serum or Plasma --post dose dexamethasone | LOINC | TRUE | ug/L | 0.925 | 0 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 3,073,020 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 720,310 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 316,240 |
| 40767664 | Hazelnut recombinant (rCor a) 1.0401 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 0 |
| 40767668 | Hazelnut recombinant (rCor a) 1.0101 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 0 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.923 | 75,064,970 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 720,260 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 35,440 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.919 | 0 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.919 | 174,410 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.918 | 3,100 |
| 40757343 | Cortisol [Moles/volume] in Serum or Plasma --3 days post dose dexamethasone | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 40757345 | Cortisol [Moles/volume] in Serum or Plasma --5 days post dose dexamethasone | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 2,720 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3027865 | Cortisol [Moles/volume] in Serum or Plasma --24 hours post 1 mg dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.915 | 0 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.915 | 0 |
| 3006092 | Cortisol [Moles/volume] in Serum or Plasma --10 hours post 1 mg dexamethasone PO overnight | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.912 | 0 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.906 | 0 |
| 3030802 | Norclozapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 37019802 | Human coronavirus HKU1+OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 3042198 | Norovirus genogroup I Ag [Presence] in Stool | LOINC | TRUE |  | 0.901 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3045001 | Cholesterol in LDL/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.899 | 71,410 |
| 43055134 | VKORC1 gene c.1173C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.899 | 0 |
| 37020262 | Human coronavirus 229E+HKU1+NL63+OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 163,120 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.895 | 0 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.893 | 110,260 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.891 | 388,100 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 2,297,670 |
| 1259564 | Norovirus genogroup II Ag [Presence] in Stool | LOINC | TRUE |  | 0.890 | 0 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.889 | 0 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 18,760 |
| 1091840 | Human coronavirus NL63 RNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 315,360 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 3027391 | Platelet function (closure time) collagen+ADP induced [Time] in Blood | LOINC | TRUE | s | 0.882 | 34,980 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.882 | 66,940 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 3005807 | Platelet function (closure time) collagen+EPINEPHrine induced [Time] in Blood | LOINC | TRUE | s | 0.880 | 59,850 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.880 | 110,260 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 1,540 |
| 3964652 | VKORC1 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.878 | 0 |
| 1616436 | Hazelnut recombinant (rCor a) 14 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.876 | 0 |
| 1617117 | Hazelnut recombinant (rCor a) 9 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.875 | 0 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 9,530 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 0 |
| 3041451 | Hazelnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.872 | 0 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 3015406 | Norfloxacin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.871 | 162,790 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 68,920 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 2,950 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 0 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 9,710 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.862 | 1,740,340 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.861 | 5,105,590 |
| 44786740 | Norolanzapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 3036919 | Norfloxacin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.860 | 0 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 3,139,390 |
| 40758736 | Triglyceride/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.858 | 13,170 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 3016480 | Norfloxacin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.856 | 0 |
| 37168991 | Norclozapine mass concentration in plasma | SNOMED | TRUE |  | 0.855 | 0 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 142,360 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 43055139 | VKORC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.853 | 138,650 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.851 | 9,400 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.851 | 87,530 |
| 3016443 | Nalidixate [Susceptibility] | LOINC | TRUE |  | 0.849 | 58,180 |
| 3000535 | Borrelia burgdorferi IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.847 | 547,830 |
| 3001624 | Enoxacin [Susceptibility] | LOINC | TRUE |  | 0.847 | 0 |
| 40768324 | cloZAPine and Norclozapine panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 4005840 | Norclozapine measurement | SNOMED | TRUE |  | 0.845 | 0 |
| 3005635 | Borrelia burgdorferi IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.844 | 6,810 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.844 | 0 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 120,196,300 |
| 40759253 | Cholesterol in HDL 2a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.843 | 1,620 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.840 | 0 |
| 3002109 | Cholesterol in LDL/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 11,690,630 |
| 44812093 | Serum norclozapine measurement | SNOMED | TRUE |  | 0.836 | 0 |
| 40759254 | Cholesterol in HDL 2b [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.834 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.833 | 28,650 |
| 3015162 | Norovirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.832 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.827 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.827 | 17,080 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.824 | 483,670 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.823 | 3,110,520 |
| 3008284 | Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.823 | 42,410 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.819 | 3,649,880 |
| 1001906 | CYP4F2 gene c.1297G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.816 | 0 |
| 46235492 | CYP1A2 gene c.-163C>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 40758035 | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.812 | 10,430 |
| 21493479 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.811 | 69,620 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.809 | 15,420 |
| 3030676 | VKORC1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.809 | 2,280 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.809 | 2,410 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.799 | 52,460 |
| 3034661 | Human coronavirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.798 | 0 |
| 46235489 | CYP1A2 gene c.-3860G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 0 |
| 3024185 | MTHFR gene c.1298A>C [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.792 | 6,100 |
| 36660258 | ANKK1 gene c.2137G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.788 | 0 |
| 40769400 | CYP2C19 gene c.636G>A(*3) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.786 | 0 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.784 | 15,930 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 43055222 | Platelet function.collagen + Adenosine diphosphate induced and EPINEPHrine induced panel - Blood | LOINC | TRUE |  | 0.778 | 2,340 |
| 3046625 | Platelet aggregation collagen induced lag [Time] in Platelet rich plasma --High dose | LOINC | TRUE | s | 0.728 | 0 |
| 3046290 | Platelet aggregation collagen induced lag [Time] in Control Platelet rich plasma --High dose | LOINC | TRUE | s | 0.720 | 0 |
| 4190575 | Collagen/epinephrine platelet function test | SNOMED | TRUE |  | 0.713 | 10,610 |
| 40759135 | Platelet aggregation collagen induced ATP secretion in Blood --5 ug/mL | LOINC | TRUE |  | 0.703 | 0 |
| 40759136 | Platelet aggregation collagen induced ATP secretion in Blood --1 ug/mL | LOINC | TRUE |  | 0.698 | 0 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.697 | 0 |
| 40759130 | Platelet aggregation collagen induced in Blood --5 ug/mL | LOINC | TRUE |  | 0.691 | 0 |
| 40759129 | Platelet aggregation collagen induced in Blood --1 ug/mL | LOINC | TRUE |  | 0.681 | 0 |
| 3024203 | Courtesy consultation Document | LOINC | TRUE |  | 0.566 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1793 | -kor229e |  |  | 2946 | 2008 | 100% | name | 100 |  |  | N[11];A[8] | POS <1%, NEG 99% |  |  |  |  | Coronavirus 229E RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1794 | -korhku1 |  |  | 790 | 586 | 100% | name | 100 |  |  | N[10] | NEG 99% |  |  |  |  | Coronavirus HKU1 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1795 | -kornl63 |  |  | 2910 | 1981 | 100% | name | 100 |  |  | N[13];A[12] | POS <1%, NEG 99% |  |  |  |  | Coronavirus NL63 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1796 | -koroag |  |  | 538 | 478 | 100% | name | 100 |  |  | N[52] | NEG 96% |  |  |  |  | Coronavirus Ag [Presence] in Respiratory specimen |
| 1797 | -koroc43 |  |  | 2944 | 2006 | 100% | name | 100 |  |  | N[11];A[13] | POS <1%, NEG 99% |  |  |  |  | Coronavirus OC43 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1798 | -vkorc1 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | VKORC1 gene c.-1639G>A [Genotype] in Blood or Tissue by Molecular genetics method |
| 1799 | b-ko/adp1 | s | s | 602 | 458 | 88% | name+unit+values | 0 | [73, 80, 87, 93, 100, 107, 116, 130, 151] | AF[62,100] | N[132];A[183];H[114] |  |  |  | Blood |  | Platelet function.collagen+ADP induced [Time] in Blood |
| 1800 | b-ko/adp2 | s | s | 598 | 461 | 88% | name+unit+values | 0 | [75, 82, 88, 92, 100, 108, 118, 133, 154] | AF[62,100] | N[133];A[190];H[107] |  |  |  | Blood |  | Platelet function.collagen+ADP induced [Time] in Blood |
| 1801 | b-ko/epi1 | s | s | 555 | 430 | 81% | name+unit+values | 0 | [90, 101, 110, 120, 129, 141, 157, 173, 201] | AF[82,150] | N[158];A[142];L[10];H[66] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 1802 | b-ko/epi2 | s | s | 556 | 431 | 82% | name+unit+values | 0 | [89, 102, 112, 122, 132, 143, 154, 172, 208] | AF[82,150] | N[152];A[129];L[16];H[71] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 1803 | corona229e |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus 229E RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1804 | coronahku1 |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Coronavirus HKU1 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1805 | coronanl63 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus NL63 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1806 | coronaoc43 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus OC43 RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1807 | f-noroag |  |  | 1048 | 800 | 100% | name | 100 |  |  |  | POS 6%, NEG 84% |  |  | Feces |  | Norovirus Ag [Presence] in Stool |
| 1808 | fp-kolhdl | mmol/l | mmol/l | 1223 | 406 | 100% | name+unit+values | 0 | [0.97, 1.1, 1.22, 1.33, 1.44, 1.55, 1.7, 1.88, 2.12] | AF[1,] AM[1,] | A[148] |  |  |  | Fasting plasma |  | Cholesterol.in HDL [Moles/volume] in Serum or Plasma --fasting |
| 1809 | kol/hdl-su |  | ratio | 980 | 739 | 100% | name+unit+values | 0.1 | [2.5, 2.7, 2.9, 3.1, 3.4, 3.6, 3.8, 4.3, 4.9] |  | H[249] |  |  |  |  |  | Cholesterol.total/Cholesterol.in HDL [Molar ratio] in Serum or Plasma |
| 1810 | kol/hdlsuh |  | ratio | 67038 | 40389 | 100% | name+unit+values | 0.06 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 4, 4.5, 5.3] |  | N[12];A[10] |  |  |  |  |  | Cholesterol.total/Cholesterol.in HDL [Molar ratio] in Serum or Plasma |
| 1811 | li-borrabl |  |  | 560 | 519 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Borrelia burgdorferi Ab [Presence] in Cerebral spinal fluid by Immunoblot |
| 1812 | mor/opi300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Opiates [Presence] in Urine |
| 1813 | norfloksas |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Norfloxacin [Susceptibility] |
| 1814 | norfloxaci |  |  | 511 | 213 | 100% | name | 100 |  |  | N[511] |  |  |  |  |  | Norfloxacin [Susceptibility] |
| 1815 | pt-konsul |  |  | 578 | 547 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Consult note |
| 1816 | s-borc6ab |  |  | 1957 | 1778 | 100% | name | 100 |  |  | N[238];A[239] | POS 13%, NEG 7% |  |  | Serum |  | Borrelia burgdorferi C6 peptide Ab [Presence] in Serum |
| 1817 | s-cora14e | u/ml | u/ml | 832 | 746 | 85% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.01, 0.02, 0.06, 0.62] |  | N[265];A[47];H[50] |  |  |  | Serum |  | Hazelnut rCor a 14 IgE Ab [Units/volume] in Serum |
| 1818 | s-cora9e | u/ml | u/ml | 503 | 477 | 80% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.16, 1.19] |  | N[32];A[67];H[19] |  |  |  | Serum |  | Hazelnut rCor a 9 IgE Ab [Units/volume] in Serum |
| 1819 | s-goodpk |  |  | 570 | 493 | 77% | name | 94.91 |  | AF[,7] | N[114] | BELOW 92% |  |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 1820 | s-kol/hdl |  |  | 744 | 435 | 100% | name+values | 37.5 | [2.1, 2.3, 2.6, 2.7, 2.9, 3.1, 3.4, 3.8, 4.4] |  |  |  |  |  | Serum |  | Cholesterol.total/Cholesterol.in HDL [Molar ratio] in Serum or Plasma |
| 1821 | s-kors/r | nmol/l | nmol/l | 1204 | 1030 | 81% | name+unit+values | 0 | [25, 31, 36, 42, 49, 60, 76, 106, 208] |  | N[7] |  |  |  | Serum |  | Cortisol [Moles/volume] in Serum or Plasma --post dexamethasone |
| 1822 | s-norklot | nmol/l | nmol/l | 27127 | 1140 | 98% | name+unit+values | 0 | [345, 488, 609, 731, 858, 997, 1160, 1380, 1709] |  | N[8927] |  |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1823 | s-norklot |  |  | 665 | 276 | 2% | name | 100 |  |  | N[180] | BELOW 78% |  |  | Serum |  | Norclozapine in Serum or Plasma |

