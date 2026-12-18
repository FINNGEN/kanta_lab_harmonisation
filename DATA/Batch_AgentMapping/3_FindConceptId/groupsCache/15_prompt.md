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
Here is group 15.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013803 | Aspergillus fumigatus IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 5,170 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3020716 | Inhaled oxygen concentration | LOINC | TRUE |  | 1.000 | 527,455,540 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3006665 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 65,290 |
| 36204005 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 65,180 |
| 36204094 | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 64,960 |
| 3000899 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 63,760 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 331,840 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 332,100 |
| 40759301 | Aspergillus fumigatus IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.977 | 1,970 |
| 3041896 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.974 | 22,420 |
| 3039571 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.970 | 22,520 |
| 36204002 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.970 | 22,450 |
| 36204091 | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.969 | 23,040 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.968 | 4,832,210 |
| 36204003 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.968 | 0 |
| 3018048 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 0 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 36204092 | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 0 |
| 3024832 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 5,960 |
| 3032017 | Streptococcus pneumoniae Danish serotype 19B IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.963 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.961 | 4,788,950 |
| 3026908 | Streptococcus pneumoniae Danish serotype 18C Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.960 | 11,140 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.959 | 4,817,960 |
| 36203997 | Streptococcus pneumoniae Danish serotype 18F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.958 | 0 |
| 3044549 | Streptococcus pneumoniae Danish serotype 19A IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.957 | 46,020 |
| 36204029 | Streptococcus pneumoniae Danish serotype 22F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.957 | 17,890 |
| 36204001 | Streptococcus pneumoniae Danish serotype 19F Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.956 | 13,400 |
| 3026606 | Streptococcus pneumoniae Danish serotype 7F Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.956 | 7,690 |
| 36204090 | Streptococcus pneumoniae Danish serotype 23F Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.956 | 10,800 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.954 | 118,510 |
| 3019805 | Aspergillus fumigatus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 6,010 |
| 646031 | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.948 | 0 |
| 3038232 | Streptococcus pneumoniae Danish serotype 33F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.948 | 17,700 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.946 | 2,453,870 |
| 36203231 | Streptococcus pneumoniae Danish serotype 12F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.946 | 62,290 |
| 36203990 | Streptococcus pneumoniae Danish serotype 17F IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.945 | 17,660 |
| 646760 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.944 | 0 |
| 649217 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.941 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.940 | 1,887,370 |
| 3025980 | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 170,440 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.938 | 1,887,060 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.936 | 0 |
| 3002425 | Aspergillus fumigatus IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 36203821 | Streptococcus pneumoniae Danish serotype 1 IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.934 | 63,060 |
| 36203998 | Streptococcus pneumoniae Danish serotype 18F IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3021098 | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3023238 | Streptococcus pneumoniae Danish serotype 7F Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 0 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 645339 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.929 | 0 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 3031544 | Aspergillus fumigatus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 647450 | Aspergillus fumigatus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 21494697 | CYP3A5 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.923 | 1,100 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.923 | 46,710 |
| 40765901 | Aspergillus nidulans IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.922 | 0 |
| 40765898 | Aspergillus terreus IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.922 | 0 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 510,120 |
| 40764147 | Human papilloma virus 66 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 40764145 | Human papilloma virus 58 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 3049082 | CYP2C9 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.917 | 5,770 |
| 43534056 | CYP2B6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.916 | 0 |
| 40762473 | Aspergillus versicolor IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.916 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 421,865,550 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.907 | 410,617,930 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 645864 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.904 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.902 | 1,537,530 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.901 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.901 | 394,272,380 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.896 | 0 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.896 | 88,370 |
| 3042168 | TPMT gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.893 | 2,030 |
| 40759285 | CYP2C9 gene allele 2 [Identifier] in Blood by Molecular genetics method Nominal | LOINC | TRUE |  | 0.891 | 2,230 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 21494696 | CYP3A4 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.888 | 0 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.888 | 0 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.885 | 2,850 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.884 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.883 | 7,525,580 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.883 | 35,200 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.881 | 3,040,140 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.880 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.879 | 6,720,790 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.879 | 15,852,820 |
| 40759286 | CYP2C9 gene allele 3 [Identifier] in Blood by Molecular genetics method Nominal | LOINC | TRUE |  | 0.879 | 2,230 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 36,910 |
| 3032512 | TPMT gene c.460G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.878 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.874 | 4,177,890 |
| 43055531 | CYP3A5 gene c.6986A>G(*3) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.872 | 0 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.871 | 0 |
| 42870298 | TPMT gene c.238G>C+460G>A+719A>G [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.871 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.870 | 228,640 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.868 | 229,070 |
| 3964707 | CYP2C Cluster Allele [Genotype] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.867 | 0 |
| 43533706 | CYP2D6 gene allele 2 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.867 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.866 | 544,310 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.866 | 208,750 |
| 21491851 | CYP2C8 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.865 | 0 |
| 3033015 | TPMT gene c.238G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.865 | 0 |
| 3030112 | TPMT gene c.719A>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.863 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.863 | 544,340 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.862 | 1,125,480 |
| 43533707 | CYP2D6 gene allele 1 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.862 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.861 | 0 |
| 1761632 | TPMT gene c.460G>A and c.719A>G [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.858 | 0 |
| 21493420 | Microscopic observation [Identifier] in Bone marrow by Acetate esterase stain | LOINC | TRUE |  | 0.857 | 0 |
| 1001906 | CYP4F2 gene c.1297G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.856 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.855 | 534,400 |
| 3041162 | CYP2D6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.854 | 3,940 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.854 | 78,560 |
| 3037060 | TPMT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.854 | 9,200 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.854 | 33,740 |
| 40766184 | TPMT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.853 | 0 |
| 3017994 | Microscopic observation [Identifier] in Bone marrow by Butyrate esterase stain | LOINC | TRUE |  | 0.852 | 0 |
| 43534058 | CYP1A2 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.849 | 0 |
| 21493707 | TPMT gene mutations found [Identifier] in Blood or Tissue by Sequencing Nominal | LOINC | TRUE |  | 0.845 | 0 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.844 | 162,840 |
| 21493567 | CYP2C9 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.843 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.841 | 1,226,520 |
| 3029058 | Nuclear matrix protein 22 [Presence] in Urine | LOINC | TRUE |  | 0.840 | 20,130 |
| 3042547 | Nuclear matrix Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.835 | 350,670 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.833 | 7,356,980 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 0.830 | 2,714,570 |
| 36204154 | AST to platelet ratio index in Serum and Blood by calculation | LOINC | TRUE | % | 0.830 | 2,900 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.830 | 9,793,470 |
| 3005396 | Chloride [Moles/volume] in Vitreous fluid | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.825 | 0 |
| 1002341 | TPMT gene and NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.825 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.823 | 33,200 |
| 1001778 | Sodium [Moles/volume] in Serum or Plasma --1 hour post dose vasopressin | LOINC | TRUE | mmol/L | 0.822 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.822 | 34,820 |
| 4353613 | Respired oxygen concentration | SNOMED | TRUE |  | 0.821 | 0 |
| 1002415 | Sodium [Moles/volume] in Serum or Plasma --2 hours post dose vasopressin | LOINC | TRUE | mmol/L | 0.821 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.819 | 409,190 |
| 3010825 | Potassium [Moles/volume] in Vitreous fluid | LOINC | TRUE | mmol/L | 0.817 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.812 | 4,390 |
| 3005629 | Inhaled oxygen flow rate | LOINC | TRUE |  | 0.808 | 172,450,490 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.805 | 34,440 |
| 3042232 | Nuclear matrix Ab pattern [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.804 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.804 | 5,800 |
| 3041395 | Nucleosome Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 0 |
| 4353612 | Oxygen concentration | SNOMED | TRUE |  | 0.803 | 0 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 7,730 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.802 | 0 |
| 4353936 | Inspired oxygen concentration | SNOMED | TRUE |  | 0.802 | 8,620,020 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 3050945 | Nuclear pore protein gp210 Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.797 | 114,270 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.794 | 18,220 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.794 | 6,280 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.793 | 1,077,500 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.790 | 242,680 |
| 1617420 | DNA mismatch repair in Cancer specimen by Immune stain Narrative | LOINC | TRUE |  | 0.781 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 36031181 | DNA mismatch repair protein Msh3 [Presence] in Cancer specimen by Immune stain | LOINC | TRUE |  | 0.767 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.766 | 682,320 |
| 36031552 | DNA mismatch repair protein Mlh3 [Presence] in Cancer specimen by Immune stain | LOINC | TRUE |  | 0.765 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.763 | 3,403,090 |
| 4137378 | Delivered oxygen concentration | SNOMED | TRUE |  | 0.759 | 0 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.758 | 0 |
| 4108437 | Oxygen concentration in equipment | SNOMED | TRUE |  | 0.753 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 4315792 | pH measurement, venous | SNOMED | TRUE |  | 0.751 | 959,590 |
| 40482644 | Oxygen percentage delivered | SNOMED | TRUE |  | 0.747 | 0 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.745 | 0 |
| 646654 | Melanoma-associated antigen 4 panel - Tissue by Immune stain | LOINC | FALSE |  | 0.737 | 0 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.735 | 0 |
| 4353937 | Expired oxygen concentration | SNOMED | TRUE |  | 0.731 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 1076796 | GPR - gamma glutamyl transpeptidase to platelet ratio | SNOMED | TRUE |  | 0.726 | 0 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.711 | 4,675,240 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.710 | 46,980 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 4019456 | Aspartate amino transferase/alanine amino transferase ratio measurement | SNOMED | TRUE |  | 0.707 | 0 |
| 3031903 | MSH-2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.706 | 3,600 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.704 | 163,210 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.702 | 0 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.701 | 8,650 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 0.698 | 148,800 |
| 44806062 | Aspartate transaminase/alanine transaminase ratio measurement | SNOMED | TRUE |  | 0.697 | 0 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.696 | 646,720 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.695 | 20,710 |
| 4307179 | Activated partial thromboplastin time ratio | SNOMED | TRUE |  | 0.694 | 6,090 |
| 42870571 | ERCC1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.694 | 0 |
| 3029042 | MSH-6 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.693 | 3,600 |
| 44790105 | Simple lung function exercise test | SNOMED | TRUE |  | 0.692 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.691 | 0 |
| 4094433 | Platelet aggregation ratio measurement | SNOMED | TRUE |  | 0.685 | 0 |
| 40765594 | Microsatellite instability [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.680 | 0 |
| 3031597 | MLH-1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.679 | 3,650 |
| 37165156 | AST/ALT (aspartate aminotransferase/alanine aminotransferase) arbitrary concentration ratio in serum | SNOMED | TRUE |  | 0.671 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 37174395 | Presence of DNA mismatch repair protein Mlh1 in primary malignant neoplasm of colon by immunohistochemistry | SNOMED | TRUE |  | 0.664 | 0 |
| 44790104 | Complex lung function exercise test | SNOMED | TRUE |  | 0.627 | 0 |
| 40768344 | Test challenge type Respiratory system | LOINC | TRUE |  | 0.613 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 574 | -cyp2b6 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2B6 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 575 | -cyp2c9 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2C9 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 576 | -cyp3a5 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP3A5 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 577 | -cyp4f2 |  |  | 3121 | 3016 | 100% | name+values | 46.78 | [11, 11, 11, 11, 11, 11, 13, 13, 13] |  | N[1450] |  |  |  |  |  | CYP4F2 gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 578 | -nxp2 |  |  | 874 | 765 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Nuclear matrix protein 2 Ab [Presence] in Serum |
| 579 | -tpmt |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | TPMT gene allele [Identifier] in Blood or Tissue by Molecular genetics method |
| 580 | ap-k | mmol/l | mmol/l | 50273 | 10798 | 100% | name+unit+values | 0.04 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.6] | AF[3.4,4.7] AM[3.4,4.7] MF[3.4,4.7] MM[3.4,4.7] | A[6416];L[916];H[633];HH[66] |  |  | Kalium |  |  | Potassium [Moles/volume] in Arterial plasma |
| 581 | ap-na | mmol/l | mmol/l | 50288 | 10809 | 100% | name+unit+values | 0.07 | [131, 133, 135, 136, 137, 138, 139, 140, 142] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | N[16];A[18534];L[4460];LL[632];H[452] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Arterial plasma |
| 582 | b-tpmt-d |  |  | 616 | 588 | 95% | name | 100 |  |  | N[40] |  |  |  | Blood | DNA test | TPMT gene allele [Identifier] in Blood by Molecular genetics method |
| 583 | bm-aspir |  |  | 2021 | 1112 | 100% | name | 98.66 |  |  |  |  |  |  | Bone marrow |  | Microscopic observation [Identifier] in Bone marrow |
| 584 | fs-tp-1 |  |  | 1698 | 1432 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 585 | fs-tp-3 |  |  | 868 | 693 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 586 | fs-tp-4 |  |  | 927 | 845 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 587 | happi | % | % | 838 | 168 | 48% | name+unit+values | 0.24 | [26, 30, 35, 40, 45, 50, 55, 65, 85] |  |  |  |  |  |  |  | Inhaled oxygen concentration |
| 588 | happi |  |  | 774 | 418 | 44% | name | 93.54 |  |  |  |  |  |  |  |  | Inhaled oxygen concentration |
| 589 | nxp2 |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  |  | Nuclear matrix protein 2 Ab [Presence] in Serum |
| 590 | pf-pmn | % | % | 562 | 398 | 92% | name+unit+values | 0 | [2, 3, 5, 8, 11, 16, 25, 39, 64] |  |  |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 591 | pt-apri |  |  | 1030 | 809 | 100% | name+values | 5.05 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 0.9, 1.5] | AF[,0.5] AM[,0.5] | N[173];A[187];H[173] |  |  |  | Patient |  | Aspartate aminotransferase to Platelet ratio index [Ratio] |
| 592 | pt-spird-x |  |  | 9267 | 7226 | 100% | name | 100 |  |  | N[695] |  |  |  | Patient |  | Spirometry panel |
| 593 | pt-spiro-x |  |  | 850 | 781 | 100% | name | 100 |  |  | N[23] |  |  |  | Patient |  | Spirometry panel |
| 594 | pt-spirob, |  |  | 746 | 586 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 595 | pt-spirob,tk |  |  | 986 | 724 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 596 | pt-spr |  |  | 752 | 437 | 100% | name | 100 |  |  | N[148] |  |  |  | Patient |  | Spirometry exercise challenge panel |
| 597 | pt-utp-1 |  |  | 3450 | 3164 | 100% | name | 100 |  |  | N[362];A[75];AA[1548] |  |  |  | Patient |  |  |
| 598 | s-aspfumg | mg/l | mg/l | 745 | 580 | 89% | name+unit+values | 0 | [8, 12.7, 18.1, 24.7, 32.6, 43.2, 56.7, 78.8, 120] |  | N[151] |  |  |  | Serum |  | Aspergillus fumigatus IgG Ab [Mass/volume] in Serum |
| 599 | s-hephiv |  |  | 965 | 635 | 100% | name | 100 |  |  | N[181];A[26] |  |  |  | Serum |  | Hepatitis B and C and HIV panel - Serum |
| 600 | s-nxp2-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | Nuclear matrix protein 2 Ab [Presence] in Serum |
| 601 | s-stpn18c | mg/l | mg/l | 547 | 363 | 71% | name+unit+values | 0 | [0.054, 0.11, 0.22, 0.37, 0.6, 0.86, 1.5, 3, 7] |  | N[148] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 18C IgG Ab [Mass/volume] in Serum |
| 602 | s-stpn19f | mg/l | mg/l | 506 | 340 | 66% | name+unit+values | 0 | [0.1, 0.17, 0.27, 0.52, 0.85, 1.3, 2.6, 4.5, 9.5] |  | N[128] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 19F IgG Ab [Mass/volume] in Serum |
| 603 | s-stpn23f | mg/l | mg/l | 526 | 348 | 68% | name+unit+values | 0 | [0.046, 0.1, 0.19, 0.36, 0.53, 0.91, 1.6, 2.9, 8.7] |  | N[140] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 23F IgG Ab [Mass/volume] in Serum |
| 604 | s-stpn7f | mg/l | mg/l | 542 | 355 | 70% | name+unit+values | 0 | [0.071, 0.15, 0.26, 0.48, 0.7, 1.2, 1.9, 2.8, 5.1] |  | N[140] |  |  |  | Serum |  | Streptococcus pneumoniae Danish serotype 7F IgG Ab [Mass/volume] in Serum |
| 605 | sy-pmn | % | % | 1206 | 793 | 78% | name+unit+values | 0 | [8, 19, 33, 49, 62, 73, 81, 88, 92] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 606 | ts-hnpccih |  |  | 1515 | 1419 | 100% | name | 100 |  |  | N[84];A[25];AA[641] |  |  |  | Tissue |  | DNA mismatch repair protein panel - Tissue by Immune stain |
| 607 | tyyppi16hpv |  |  | 1348 | 1291 | 100% | name | 100 |  |  | A[9] | POS 2%, NEG 98% |  |  |  |  | Human papillomavirus 16 DNA [Presence] in Specimen by NAA with probe detection |
| 608 | tyyppi18hpv |  |  | 1348 | 1291 | 100% | name | 100 |  |  | A[7] | POS <1%, NEG 99% |  |  |  |  | Human papillomavirus 18 DNA [Presence] in Specimen by NAA with probe detection |
| 609 | u-epi | e6/l | e6/l | 8723 | 2678 | 98% | name+unit+values | 0 | [0.2, 0.8, 1, 1.7, 2.2, 3.4, 5, 8.8, 18.4] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] |  |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 610 | u-epit | e6/l | e6/l | 189498 | 74467 | 94% | name+unit+values | 0.13 | [0.2, 1, 1, 1.8, 2, 3.1, 5, 8, 16.3] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[3511];A[19793];H[2070] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 611 | u-epit |  |  | 10746 | 7848 | 5% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[0,10] | N[1072];A[112];H[18] | NEG <1%, ABOVE 1% |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 612 | vp-cl | mmol/l | mmol/l | 10891 | 4603 | 98% | name+unit+values | 0 | [100, 102, 104, 105, 106, 107, 108, 110, 111] | AF[100,110] AM[100,110] MF[96,107] MM[100,110] | A[3297] |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Venous plasma |
| 613 | vp-k | mmol/l | mmol/l | 10892 | 4606 | 98% | name+unit+values | 0 | [3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5, 4.7] | AF[3.5,4.8] AM[3.5,4.8] | A[1524] |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous plasma |
| 614 | vp-na | mmol/l | mmol/l | 10895 | 4607 | 98% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 140, 141, 143] | AF[137,145] AM[137,145] MF[137,145] MM[137,145] | A[3165] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous plasma |
| 615 | vp-ph |  |  | 5129 | 1015 | 100% | name+values | 1.38 | [7.27, 7.3, 7.32, 7.33, 7.35, 7.36, 7.37, 7.39, 7.42] | AF[7.32,7.42] AM[7.32,7.42] | A[2027] | BELOW <1% |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Venous plasma |

