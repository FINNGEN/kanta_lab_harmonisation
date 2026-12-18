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
Here is group 13.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3016650 | Hepatitis A virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 637,090 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 723,080 |
| 3003867 | Hepatitis E virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 3,790 |
| 3002222 | Hepatitis E virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,580 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,887,370 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,887,060 |
| 42870370 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 1.000 | 412,320 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 15,520 |
| 42528835 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.971 | 49,900 |
| 1091437 | Human papilloma virus 35+39+51+56+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.960 | 0 |
| 46236080 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 48,200 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.959 | 8,210 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.956 | 0 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.955 | 12,870 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.955 | 1,200 |
| 40765218 | Herpes virus 6A DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 3029023 | Hepatitis E virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.954 | 1,850 |
| 37020529 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36204253 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3006922 | Hepatitis E virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 0 |
| 3008075 | Hepatitis C virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.951 | 765,570 |
| 1469726 | Herpes virus 7 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 332,100 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 331,840 |
| 3033564 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.949 | 12,340 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765219 | Herpes virus 6B DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3035456 | Hepatitis A virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 1,345,810 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 3006631 | Hepatitis A virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 505,620 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3002781 | Herpes simplex virus 1+2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 4,340 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 36031556 | Human papilloma virus 35+39+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 36031448 | Human papilloma virus 33+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 42528601 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.932 | 131,370 |
| 36304328 | Hepatitis E virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 21493356 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.932 | 8,850 |
| 3013327 | Hepatitis A virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 847,290 |
| 3015451 | Hepatitis C virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 20,130 |
| 40762355 | Human papilloma virus 18 DNA [Presence] in Cervix by Probe with signal amplification | LOINC | TRUE |  | 0.927 | 48,200 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.927 | 1,480 |
| 21493358 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.926 | 8,850 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.925 | 6,811,540 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 5,960 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.924 | 6,461,530 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.924 | 0 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.924 | 7,100 |
| 3050934 | HIV 1+Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 11,539,260 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.917 | 648,660 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 46236096 | Human papilloma virus 18 DNA [Presence] in Anorectal by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 36032296 | Human papilloma virus 52 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.912 | 93,320 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 40762029 | Hepatitis E virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.911 | 0 |
| 3040257 | Hepatitis A virus Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 0 |
| 3039319 | Hepatitis A virus IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 256,030 |
| 3040363 | Hepatitis A virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.907 | 35,720 |
| 36032213 | Human papilloma virus 51 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 3030141 | Hepatitis C virus RNA panel (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.906 | 13,080 |
| 646215 | Hepatitis A virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.903 | 24,710 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.902 | 0 |
| 3020030 | Yeast [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.901 | 0 |
| 3006735 | Hepatitis A virus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.899 | 254,950 |
| 1469798 | Fungus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.898 | 0 |
| 3039218 | Hepatitis A virus Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.897 | 67,970 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 37019482 | Human papilloma virus genotype [Identifier] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3039401 | Hepatitis C virus RNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3007921 | HIV 1 Ag [Presence] in Serum | LOINC | TRUE |  | 0.894 | 0 |
| 3965717 | Hepatitis E virus IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.894 | 0 |
| 3966021 | Hepatitis E virus IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.893 | 0 |
| 1175245 | Hepatitis E virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3018447 | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*6.[iU]/L | 0.890 | 2,322,600 |
| 3049514 | Human papilloma virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 26,170 |
| 21492332 | Hepatitis C virus core Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 676,320 |
| 648393 | HIV 1+2 Ab+HIV1 p24 Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.885 | 0 |
| 42528658 | Hepatitis C virus genotype 3 [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 2,588,590 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.881 | 0 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 3,411,940 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.879 | 110,020 |
| 1175335 | Human papilloma virus genotype [Identifier] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.874 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.874 | 0 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.872 | 0 |
| 1469515 | Human papilloma virus genotype [Identifier] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 3046989 | Yeast [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.870 | 0 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.869 | 0 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.867 | 0 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.866 | 59,180 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 42529439 | Human papilloma virus 16 and 18+45 E6+E7 mRNA [Identifier] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.860 | 5,600 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.859 | 146,190 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.859 | 0 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.857 | 5,576,950 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.853 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.852 | 0 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 40758441 | Yeast.pseudohyphae [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.849 | 0 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.844 | 6,280 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.841 | 14,770 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.839 | 0 |
| 3042263 | Yeast identified in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.838 | 0 |
| 37020905 | Hepatitis B virus core Ab and surface and little e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.825 | 19,620 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.812 | 42,890 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.812 | 3,750 |
| 40757376 | Respiratory virus Ag [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.811 | 0 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.808 | 459,470 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.805 | 15,420 |
| 37021271 | Adenovirus Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.803 | 0 |
| 3020915 | Virus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.800 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.800 | 1,320 |
| 36305905 | Adenovirus Ag [Presence] in Lower respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.798 | 0 |
| 3045744 | Candida sp identified in Vaginal fluid by Cyto stain | LOINC | TRUE |  | 0.783 | 30,830 |
| 3041732 | Fungus identified in Genital specimen by Culture | LOINC | TRUE |  | 0.780 | 36,030 |
| 3028269 | Bacteria identified in Vaginal fluid by Aerobe culture | LOINC | TRUE |  | 0.778 | 115,580 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.769 | 14,660 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 494 | -hhpvgt |  |  | 2797 | 1716 | 100% | name | 100 |  |  | N[424] |  |  |  |  |  | Human papilloma virus high risk genotype [Identifier] in Cervix by NAA with probe detection |
| 495 | -hhpvty |  |  | 2794 | 1716 | 100% | name | 100 |  |  | N[423] |  |  |  |  |  | Human papilloma virus high risk [Identifier] in Cervix by NAA with probe detection |
| 496 | -hpv16 |  |  | 1010 | 990 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection |
| 497 | -hpv18 |  |  | 1010 | 990 | 100% | name | 100 |  |  |  | POS <1%, NEG 99% |  |  |  |  | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection |
| 498 | -hpvohr |  |  | 1008 | 988 | 100% | name | 100 |  |  |  | POS 12%, NEG 88% |  |  |  |  | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection |
| 499 | -hpvpapa |  |  | 1052 | 1008 | 100% | name | 100 |  |  |  | POS 2%, NEG 10% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Cervix by NAA with probe detection |
| 500 | -hvag |  |  | 676 | 527 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus antigen [Presence] in Specimen by Immunoassay |
| 501 | b-ghb-a1c | % | % | 87835 | 51513 | 86% | name+unit+values | 0 | [5.2, 5.4, 5.6, 5.7, 5.9, 6.1, 6.5, 7.1, 8.1] | AF[4,6] AM[4,6] MF[4,6] MM[4,6] | N[4553];A[25252];H[7752] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 502 | b-ghb-a1c | mmol/mol | mmol/mol | 2333 | 1030 | 2% | name+unit+values | 0 | [37, 40, 42, 44, 46, 49, 52, 59, 68] | AF[20,42] AM[20,42] | A[1406] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 503 | b-ghb-a1c |  |  | 11369 | 4261 | 11% | name | 100 |  | AF[4,6] AM[4,6] MF[4,6] | N[9] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 504 | b-ghb-a1c,tk |  | % | 5305 | 2244 | 100% | name+unit+values | 0.17 | [5.4, 5.8, 6.2, 6.6, 7, 7.5, 7.9, 8.4, 9.3] |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 505 | b-ghba1c | % | % | 3604 | 2424 | 99% | name+unit+values | 0 | [5.4, 5.6, 5.7, 5.9, 6.1, 6.4, 6.8, 7.4, 8.3] | AF[4,6] AM[4,6] | N[82];A[1926] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 506 | b-ghba1c/ | % | % | 566 | 179 | 98% | name+unit+values | 0.35 | [5.6, 5.8, 6, 6.2, 6.4, 6.6, 6.8, 7.2, 7.7] | AF[4,6] AM[4,6] | N[192];H[374] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 507 | b-ghba1c/p | % | % | 506 | 221 | 70% | name+unit+values | 0 | [5.9, 6.3, 6.6, 6.9, 7.1, 7.4, 7.9, 8.3, 9.4] | AF[4,6] AM[4,6] | N[69];H[437] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 508 | b-ghba1c/pika | % | % | 719 | 356 | 84% | name+unit+values | 0.14 | [5.7, 6, 6.3, 6.5, 6.8, 7.2, 7.5, 8, 8.8] | AF[4,6] AM[4,6] | N[151];H[568] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 509 | b-ghba1cp | % | % | 4865 | 1186 | 100% | name+unit+values | 0 | [6, 6.3, 6.6, 6.9, 7.2, 7.4, 7.8, 8.2, 8.9] | AF[4,6] AM[4,6] | N[92];A[401] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 510 | b-hba1c,t |  |  | 10329 | 2049 | 100% | name+values | 49.2 | [33, 40, 43, 47, 52, 57, 62, 68, 78] |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 511 | b-hba1c,tk |  | mmol/mol | 7907 | 2703 | 100% | name+unit+values | 17.88 | [36, 39, 43, 48, 52, 57, 61, 67, 76] |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 512 | b-hba1c-p | mmol/mol | mmol/mol | 867 | 332 | 81% | name+unit+values | 0.35 | [44, 50, 54, 58, 62, 66, 70, 75, 84] | AF[20,39] AM[20,39] | N[8];A[640];H[156] |  |  |  | Blood | Upright (standing) | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 513 | b-hba1c/p | mmol/mol | mmol/mol | 568 | 179 | 35% | name+unit+values | 0.18 | [38, 40, 42, 44, 46, 49, 51, 55, 61] | AF[20,42] AM[20,42] | H[373] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 514 | b-hba1c/p |  |  | 1078 | 392 | 65% | name | 99.07 |  | AM[20,42] | H[10] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 515 | b-hba1c/pi |  |  | 1181 | 425 | 100% | name+values | 16.6 | [40, 44, 47, 51, 53, 57, 61, 66, 76] | AF[20,42] AM[20,42] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 516 | b-hba1c/pika |  |  | 1323 | 624 | 73% | name+values | 26.68 | [39, 42, 46, 49, 52, 56, 60, 65, 74] | AF[20,42] AM[20,42] |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 517 | b-hba1cp | % | % | 1574 | 701 | 10% | name+unit+values | 0.19 | [5.8, 6, 6.2, 6.5, 6.7, 7, 7.3, 7.8, 8.4] | AM[4,6] | N[344];A[1223] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 518 | b-hba1cp | mmol/mol | mmol/mol | 13765 | 2170 | 89% | name+unit+values | 0.02 | [41, 44, 47, 50, 53, 56, 60, 64, 72] | AF[20,42] AM[20,42] | N[996];A[7413];H[27] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 519 | b-hba1cpi | mmol/mol | mmol/mol | 1300 | 307 | 100% | name+unit+values | 0 | [38, 41, 43, 45, 48, 51, 55, 61, 70] |  | H[6] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 520 | b-vthba1c | mmol/mol | mmol/mol | 1184 | 346 | 99% | name+unit+values | 0.08 | [46, 51, 54, 56, 58, 61, 64, 69, 77] | AM[20,42] | A[1107] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 521 | fl-hiivana |  |  | 569 | 447 | 100% | name | 100 |  |  | A[21] | POS 14%, NEG 85% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Wet preparation |
| 522 | fl-hiivavi |  |  | 7555 | 5549 | 100% | name | 100 |  |  | N[1403];A[1091] |  |  |  | Vaginal discharge |  | Yeast identified in Vaginal fluid by Culture |
| 523 | hba1c-pika |  | mmol/mol | 1446 | 214 | 100% | name+unit+values | 0.55 | [41, 44, 46, 49, 51, 55, 58, 65, 72] |  | N[106] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 524 | hba1cpika |  |  | 743 | 424 | 54% | name+values | 9.29 | [33, 42, 45, 49, 52, 56, 61, 65, 74] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 525 | hoihba1c |  |  | 652 | 309 | 100% | name+values | 0.15 | [45, 50, 53, 56, 59, 63, 68, 73, 80] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 526 | hpvpapa |  |  | 1355 | 1251 | 100% | name | 100 |  |  |  | POS 2%, NEG 9% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Cervix by NAA with probe detection |
| 527 | li-hhvnh2 |  |  | 845 | 798 | 100% | name | 100 |  |  | N[161] |  |  |  | Cerebrospinal fluid |  | Human herpesvirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 528 | p-hcvnhjt |  |  | 899 | 672 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Plasma |  | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection |
| 529 | s-havtot |  |  | 3887 | 3646 | 100% | name | 100 |  |  | N[1394];A[417] | POS 57%, NEG 43% |  |  | Serum |  | Hepatitis A virus Ab [Presence] in Serum |
| 530 | s-hbvpak |  |  | 26061 | 18466 | 100% | name | 100 |  |  | N[10662] |  |  |  | Serum |  | Hepatitis B virus panel - Serum |
| 531 | s-hbvtut |  |  | 509 | 449 | 100% | name | 100 |  |  |  | NEG 39% |  |  | Serum |  | Hepatitis B virus panel - Serum |
| 532 | s-hcvagab |  |  | 2974 | 2471 | 100% | name | 100 |  |  | N[8];A[8] | POS 3%, NEG 95% |  |  | Serum |  | Hepatitis C virus Ab and core Ag [Presence] in Serum |
| 533 | s-hevabg |  |  | 3728 | 3469 | 99% | name | 99.28 |  |  | N[834];A[33] | POS 9%, NEG 87% |  |  | Serum |  | Hepatitis E virus IgG Ab [Presence] in Serum |
| 534 | s-hevabm |  |  | 3741 | 3482 | 100% | name | 99.79 |  |  | N[822];A[27] | POS 2%, NEG 93%, BELOW <1% |  |  | Serum |  | Hepatitis E virus IgM Ab [Presence] in Serum |
| 535 | s-hivagabt |  |  | 683 | 514 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HIV 1+2 Ab and HIV1 p24 Ag [Presence] in Serum |

