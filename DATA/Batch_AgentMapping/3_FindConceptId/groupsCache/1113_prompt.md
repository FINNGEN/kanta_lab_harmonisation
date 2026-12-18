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
Here is group 1113.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 163,120 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 315,360 |
| 3026179 | Normetanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 14,960 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,356,980 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,829,810 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 3036535 | Thyroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 473,520 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3019050 | Tissue transglutaminase IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 1.000 | 942,420 |
| 3046870 | Tissue transglutaminase IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.976 | 388,190 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 68,920 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.965 | 2,297,670 |
| 3046538 | Tissue transglutaminase IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.963 | 125,340 |
| 3042027 | Normetanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.953 | 21,900 |
| 3000458 | DNA double strand Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.951 | 71,410 |
| 40759657 | Tissue transglutaminase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.947 | 31,580 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 10,370 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 117,310 |
| 3036688 | Tissue transglutaminase IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 20,170 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.939 | 242,680 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 190,160 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.936 | 555,580 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 79,990 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.934 | 0 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 72,570 |
| 647325 | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.931 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.931 | 1,116,270 |
| 3000535 | Borrelia burgdorferi IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 547,830 |
| 3011327 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 44,690 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 1,077,500 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.929 | 11,300 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 109,190 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 4,940 |
| 3016851 | Normetanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.927 | 71,820 |
| 3007446 | Thyroglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.927 | 0 |
| 3012602 | Metanephrines [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.926 | 13,150 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3045191 | Normetanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.922 | 0 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.921 | 0 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.920 | 0 |
| 21491428 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.920 | 0 |
| 3017925 | Prealbumin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.918 | 57,440 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.917 | 0 |
| 3044974 | Prealbumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | mg/L | 0.916 | 6,780 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.913 | 32,580 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.913 | 9,080 |
| 3017071 | Smith extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 7,790 |
| 3033171 | Tissue transglutaminase IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.912 | 51,640 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 46237024 | Prealbumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 85,270 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.909 | 0 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3002035 | Myeloperoxidase Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.907 | 14,060 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 559,850 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.906 | 20,350 |
| 1761631 | Thyroglobulin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.905 | 0 |
| 647093 | Tissue transglutaminase IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.904 | 0 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 9,020 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.903 | 0 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 103,140 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 40765968 | DNA double strand IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 27,120 |
| 37208987 | Myeloperoxidase antibody presence in serum | SNOMED | TRUE |  | 0.900 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.900 | 8,090 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.899 | 280,910 |
| 40766272 | Smith extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.899 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.899 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 647466 | Prealbumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.896 | 0 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.895 | 3,270 |
| 3022930 | Smith extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.895 | 1,090 |
| 36304547 | Proteinase 3 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.894 | 0 |
| 3005277 | Mitochondria Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.894 | 94,480 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3017683 | Nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.894 | 2,700 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 138,650 |
| 3024784 | Borrelia burgdorferi Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.893 | 16,930 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.893 | 0 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.893 | 29,030 |
| 646428 | Myeloperoxidase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.892 | 0 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.892 | 0 |
| 36305515 | Myeloperoxidase Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.890 | 0 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.889 | 0 |
| 40766043 | Proteinase 3 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.888 | 4,680 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.887 | 76,260 |
| 37169162 | Thyroglobulin mass concentration in plasma | SNOMED | TRUE |  | 0.884 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.883 | 10,660 |
| 3011745 | Borrelia burgdorferi Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.883 | 0 |
| 37168109 | Thyroglobulin mass concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 29,680 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 11,440 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 646194 | Tissue transglutaminase IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 2,360 |
| 40760574 | Normetanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.881 | 34,470 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.881 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.880 | 8,740 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3002426 | DNA double strand Ab [Presence] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE |  | 0.878 | 75,070 |
| 3032155 | Metanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.878 | 4,520 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.877 | 0 |
| 3027961 | Borrelia burgdorferi IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.877 | 0 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.877 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 76,040 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.877 | 0 |
| 40766268 | SCL-70 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.876 | 0 |
| 3009588 | Normetanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.876 | 0 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 13,420 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 8,190 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.872 | 0 |
| 3023150 | Myeloperoxidase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 97,590 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.867 | 78,960 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 645421 | cloZAPine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 7,730 |
| 3051669 | Proteinase 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 243,660 |
| 3015737 | Metanephrines [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.862 | 40,600 |
| 21494260 | Myeloperoxidase IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.860 | 0 |
| 3039522 | Prealbumin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.860 | 0 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 0 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 1,417,220 |
| 36031650 | Thyroglobulin [Mass/volume] in Serum or Plasma by Immunoassay --post thyroglobulin antibody neutralization | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3044036 | Mitochondria M4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3026652 | Mitochondria Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.857 | 93,950 |
| 3013960 | Nuclear Ab [Presence] in Synovial fluid | LOINC | TRUE |  | 0.857 | 0 |
| 3020955 | Proteinase 3 [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.856 | 10,500 |
| 44805228 | Proteinase 3 IgG antibody measurement | SNOMED | TRUE |  | 0.856 | 0 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3020208 | cloZAPine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 1,790 |
| 3016156 | Mitochondria M2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 190,200 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3012718 | DNA double strand Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 106,310 |
| 40766151 | Gliadin peptide+tissue transglutaminase IgA+IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.854 | 19,090 |
| 3016991 | Thyroxine (T4) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.853 | 7,550,590 |
| 3038887 | Thyroglobulin [Mass/volume] in Tissue fine needle aspirate | LOINC | TRUE | ug/L | 0.851 | 1,720 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.851 | 0 |
| 21493993 | DNA double strand Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.851 | 0 |
| 21494146 | Myeloperoxidase IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.850 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.848 | 246,772,240 |
| 43055142 | Myeloperoxidase IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.848 | 4,510 |
| 40768324 | cloZAPine and Norclozapine panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 0 |
| 3039399 | Myeloperoxidase Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.847 | 8,460 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.847 | 3,283,860 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.844 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 42,560 |
| 3040547 | Food Allergen Mix 3 (Oat+Buckwheat+Sesame seed+Wheat+Corn) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3012466 | DNA double strand Ab [Presence] in Serum by Farr method | LOINC | TRUE |  | 0.842 | 2,910 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.841 | 0 |
| 37208595 | Clozapine mass concentration in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 471,230 |
| 40765953 | DNA double strand Ab [Presence] in Pleural fluid by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 3029791 | Prealbumin [Mass/volume] in Cord blood | LOINC | TRUE | mg/L | 0.838 | 0 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.837 | 0 |
| 3044946 | DNA double strand Ab [Titer] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE | 1 | 0.837 | 18,580 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.835 | 3,200 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.835 | 9,400 |
| 3005687 | Testosterone.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.835 | 0 |
| 3019417 | Norclozapine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.833 | 1,420 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.832 | 0 |
| 40761566 | DNA double strand IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.832 | 8,510 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.831 | 1,058,290 |
| 42529564 | Testosterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.831 | 16,310 |
| 3013751 | cloZAPine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.831 | 44,920 |
| 37208594 | Clozapine mass concentration in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 36203341 | clozapine N-oxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.824 | 2,140 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.822 | 0 |
| 3027401 | Testosterone Free/Testosterone.total in Serum or Plasma | LOINC | TRUE | % | 0.820 | 373,910 |
| 37170413 | Prealbumin molar concentration in serum | SNOMED | TRUE |  | 0.810 | 0 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.785 | 35,540 |
| 40758310 | Human epididymis protein 4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.780 | 52,560 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 7,470 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.741 | 12,760 |
| 3045759 | Histamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.737 | 0 |
| 21491058 | 4-Hydroxyvalerate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.736 | 0 |
| 36031680 | Human epididymis protein 4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.734 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 13,030 |
| 3039495 | Lysozyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.732 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.731 | 12,370 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.729 | 0 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.729 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.729 | 190,210 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.728 | 0 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.727 | 1,130 |
| 3043105 | HER2 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.726 | 1,050 |
| 645974 | Neutrophil Ab [Measurement] in Serum | LOINC | FALSE |  | 0.724 | 0 |
| 3014613 | Neutrophil associated Ab [Identifier] in Serum | LOINC | TRUE |  | 0.722 | 0 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.721 | 9,140 |
| 3007670 | Neutrophil Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.720 | 0 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.716 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.713 | 1,050,440 |
| 3007437 | Mercury [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.711 | 0 |
| 3005082 | Progesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.710 | 47,990 |
| 21491408 | 5-Hydroxymethyluracil [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.710 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5148 | borrelia,iggvasta-aineet,seerumista |  |  | 337 | 292 | 100% | name | 100 |  |  | A[34] | NEG 86% |  |  |  |  | Borrelia burgdorferi IgG Ab [Presence] in Serum |
| 5149 | borrelia,igmvasta-aineet,seerumista |  |  | 337 | 292 | 100% | name | 100 |  |  | A[23] | NEG 83% |  |  |  |  | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 5150 | borrelia,vasta-aineet,seerumista |  |  | 345 | 303 | 100% | name | 100 |  |  |  |  |  |  |  |  | Borrelia burgdorferi Ab in Serum |
| 5151 | dna,vasta-aineet(natiivi),if-menetelmä,seerumista |  |  | 136 | 124 | 93% | name | 100 |  |  |  | BELOW 35% |  |  |  |  | DNA double stranded Ab in Serum by Immunofluorescence |
| 5152 | he4proteiini,seerumista | pmol/l | pmol/l | 103 | 76 | 90% | name+unit+values | 0 | [43, 49, 52, 58, 61, 64, 72, 91, 165] |  |  |  |  |  |  |  | HE4 [Moles/volume] in Serum or Plasma |
| 5153 | keliakia,vasta-ainetutkimus,seerumista |  |  | 289 | 264 | 100% | name | 100 |  | AF[,7] | N[23] | BELOW 3% |  |  |  |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum |
| 5154 | klotsapiini,seerumista |  |  | 374 | 68 | 76% | name | 100 |  |  |  |  |  |  |  |  | Clozapine in Serum or Plasma |
| 5155 | kudos,vasta-aineet,seerumista |  |  | 120 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  | Tissue Ab in Serum |
| 5156 | leukosyytit,vasta-aineet,seerumista |  |  | 116 | 31 | 100% | name | 100 |  |  |  |  |  |  |  |  | Leukocyte Ab in Serum |
| 5157 | mitokondria,vasta-aineet,seerumista |  |  | 126 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mitochondria Ab in Serum |
| 5158 | myeloperoksidaasi,vasta-aineet,seerumista |  |  | 248 | 205 | 79% | name | 100 |  |  |  |  |  |  |  |  | Myeloperoxidase Ab in Serum |
| 5159 | normetanefriini,seerumi | nmol/l | nmol/l | 104 | 91 | 100% | name+unit+values | 0 | [0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.6, 0.8, 1.1] |  | A[16] |  |  |  |  |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 5160 | prealbumiini,seerumista | g/l | g/l | 282 | 227 | 97% | name+unit+values | 0 | [0.1, 0.13, 0.16, 0.18, 0.2, 0.22, 0.24, 0.26, 0.29] |  | A[132];L[14] |  |  |  |  |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 5161 | prolaktiini,seerumi | mu/l | mu/l | 301 | 214 | 96% | name+unit+values | 0 | [111, 164, 193, 245, 292, 336, 406, 589, 991] |  | A[69];L[6];H[39] |  |  |  |  |  | Prolactin [Units/volume] in Serum or Plasma |
| 5162 | proteinaasi3,vasta-aineet,seerumista |  |  | 260 | 216 | 100% | name | 100 |  |  |  |  |  |  |  |  | Proteinase 3 Ab in Serum |
| 5163 | ruokaryhmä,igevasta-aineet,seerumista | u/ml | u/ml | 105 | 101 | 39% | name+unit+values | 0 | [0.11, 0.12, 0.15, 0.17, 0.22, 0.26, 0.33, 0.4, 0.69] |  | A[27] |  |  |  |  |  | Food Allergen Mix IgE Ab [Units/volume] in Serum |
| 5164 | ruokaryhmä,igevasta-aineet,seerumista |  |  | 164 | 159 | 61% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Food Allergen Mix IgE Ab [Units/volume] in Serum |
| 5165 | s-keliakia,vasta-ainetutkimus,seerumista |  |  | 278 | 258 | 100% | name | 100 |  |  | N[116] |  |  |  | Serum |  | Tissue transglutaminase IgA Ab in Serum |
| 5166 | s-testosteroni,seerumista | nmol/l | nmol/l | 596 | 357 | 79% | name+unit+values | 0 | [1.9, 5.5, 8.3, 10.1, 12, 14.3, 16.9, 19.8, 25.4] | AM[10,38] | N[12];A[217] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 5167 | s-testosteroni,seerumista |  |  | 154 | 95 | 21% | name | 100 |  |  | A[137] | BELOW 23% |  |  | Serum |  | Testosterone in Serum or Plasma |
| 5168 | skleroderma70,vasta-aineet,seerumista |  |  | 230 | 219 | 97% | name | 100 |  |  |  | BELOW 20% |  |  |  |  | Scl-70 extractable nuclear Ab in Serum |
| 5169 | sm,vasta-aineet,seerumista |  |  | 275 | 253 | 94% | name | 100 |  |  |  |  |  |  |  |  | Smith extractable nuclear Ab in Serum |
| 5170 | tuma,vasta-aineet,seerumista |  |  | 154 | 138 | 81% | name | 100 |  |  |  | NEG 45%, BELOW 21% |  |  |  |  | Nuclear Ab in Serum |
| 5171 | tuma,vasta-aineet,tyypitys,seerumista |  |  | 272 | 223 | 100% | name | 100 |  |  | A[30] | POS 15%, NEG 67% |  |  |  |  | Nuclear Ab [Presence] in Serum |
| 5172 | tyreoglobuliini,seerumista |  |  | 109 | 34 | 62% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Thyroglobulin [Mass/volume] in Serum or Plasma |
| 5173 | tyreotropiiniseerumista | mu/l | mu/l | 200 | 129 | 100% | name+unit+values | 0 | [0.56, 0.9, 1.3, 1.54, 1.88, 2.1, 2.6, 3.09, 3.93] | AF[0.5,4.3] AM[0.5,4.3] | N[172];A[28] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 5174 | varaputki,seerumi |  |  | 183 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

