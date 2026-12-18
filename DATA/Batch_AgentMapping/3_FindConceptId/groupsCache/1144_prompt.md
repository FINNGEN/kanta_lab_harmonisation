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
Here is group 1144.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 7,008,090 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 26,540 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 3007847 | Interleukin 2 Receptor Soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 4,530 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.962 | 228,960 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.948 | 136,390 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.946 | 9,460 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3046569 | Transferrin receptor.soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.945 | 42,230 |
| 3043509 | Interleukin 2 receptor alpha chain soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 1,040 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 3044301 | Interleukin 2 Receptor Soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.939 | 0 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.931 | 18,841,060 |
| 3044138 | Interleukin 2 receptor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 0 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.927 | 1,760,430 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.924 | 35,660 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.923 | 108,160 |
| 3043649 | Fibrin monomer [Presence] in Platelet poor plasma by Hemagglutination | LOINC | TRUE |  | 0.923 | 3,280 |
| 649439 | Interleukin 2 Receptor Soluble [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.920 | 0 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 3038383 | Fibrin D-dimer [Titer] in Platelet poor plasma | LOINC | TRUE | 1 | 0.911 | 26,440 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.903 | 0 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.902 | 3,550 |
| 648018 | Fibrin D-dimer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.901 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.900 | 25,290 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 3037124 | Interleukin 2 [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.897 | 0 |
| 3002937 | Fibrinogen [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.897 | 134,990 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.896 | 26,150 |
| 649086 | Fibrin monomer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.895 | 0 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3015823 | Fibrin D-dimer [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.885 | 524,360 |
| 3033268 | Albumin [Mass/time] in Urine collected for unspecified duration --supine | LOINC | TRUE |  | 0.884 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 1988962 | Transferrin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.881 | 0 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 3000401 | Fibrin+Fibrinogen fragments [Mass/volume] in Platelet poor plasma | LOINC | TRUE | mg/L | 0.880 | 54,090 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.876 | 176,770 |
| 3025059 | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.875 | 39,050 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.874 | 166,840 |
| 3053118 | Interleukin 2 receptor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 1,040 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.871 | 0 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.871 | 5,860 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.870 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.866 | 0 |
| 3007886 | Transferrin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.865 | 0 |
| 44816699 | Transferrin receptor.soluble/log Ferritin index [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.864 | 14,490 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.861 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.860 | 17,170,840 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 3007059 | Interleukin 2 receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.855 | 2,530 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.853 | 16,300 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.853 | 17,440 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.847 | 10,830 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.844 | 0 |
| 3018097 | Albumin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.844 | 20,000 |
| 37170975 | Carbohydrate deficient transferrin arbitrary concentration in plasma | SNOMED | TRUE |  | 0.843 | 0 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.839 | 0 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.837 | 0 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.833 | 5,460 |
| 1175635 | Transferrin.carbohydrate deficient.trisialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.831 | 0 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 3045699 | Interleukin 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.824 | 4,550 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.817 | 0 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 1001737 | Fibrin monomer [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | g/L | 0.809 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.803 | 0 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.803 | 0 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 3036413 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.800 | 1,040 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3020276 | Fibrin monomer [Units/volume] in Platelet poor plasma by Latex agglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 4,110 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 3008766 | Fibrinogen [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.788 | 0 |
| 646825 | Fibrinogen [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.786 | 0 |
| 37170309 | sTfR (soluble transferrin receptor) mass concentration in serum | SNOMED | TRUE |  | 0.786 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.773 | 0 |
| 3043136 | Platelet factor 4 [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.767 | 32,850 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.739 | 535,060 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.729 | 0 |
| 40761532 | Microalbumin panel - 24 hour Urine | LOINC | TRUE |  | 0.723 | 6,810 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.718 | 1,355,120 |
| 4017498 | Albumin measurement, urine, quantitative | SNOMED | TRUE |  | 0.715 | 23,903,220 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.710 | 38,093,470 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 0.708 | 0 |
| 40757377 | Protein and Glucose panel [Mass/volume] - Body fluid | LOINC | TRUE |  | 0.706 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6447 | -cdt |  | mg/l | 292 | 278 | 63% | name+unit+values | 1.37 | [30.8, 33.8, 36.7, 38.9, 40.5, 42.8, 44.9, 48, 58.9] |  | N[66] |  |  |  |  |  | Carbohydrate-deficient transferrin [Mass/volume] in Serum or Plasma |
| 6448 | -cdt | mg/l | mg/l | 173 | 112 | 37% | name+unit+values | 1.73 | [31.3, 35, 38.7, 42.1, 45, 48.1, 52.8, 59.8, 77] |  | N[16] |  |  |  |  |  | Carbohydrate-deficient transferrin [Mass/volume] in Serum or Plasma |
| 6449 | -fidd-vt |  |  | 110 | 85 | 100% | name+values | 6.36 | [0.14, 0.2, 0.23, 0.28, 0.33, 0.43, 0.54, 0.82, 1.5] |  | A[23] |  |  |  |  |  | Fibrin D-dimer [Mass/volume] in Blood |
| 6450 | -transf | g/l | g/l | 148 | 87 | 32% | name+unit+values | 3.38 | [2.02, 2.28, 2.41, 2.52, 2.62, 2.75, 2.93, 3.1, 3.29] |  | N[16] |  |  |  |  |  | Transferrin [Mass/volume] in Serum or Plasma |
| 6451 | -transf |  |  | 316 | 300 | 68% | name+values | 0.32 | [2.01, 2.21, 2.31, 2.44, 2.54, 2.63, 2.76, 2.88, 3.12] |  | N[65] |  |  |  |  |  | Transferrin [Mass/volume] in Serum or Plasma |
| 6452 | :glutamyylitransferaasi-desialotransferriini-indeksi |  |  | 291 | 214 | 100% | name+values | 0.69 | [2.4, 2.7, 2.9, 3.1, 3.3, 3.5, 3.8, 4, 4.5] |  | H[78] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate-deficient transferrin index in Serum or Plasma |
| 6453 | albumiininjakreatiininsuhde(virtsa) | mg/mmol | mg/mmol | 693 | 440 | 60% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 1, 1.6, 4.1] | AF[0,2.3] AM[0,2.3] | N[591];A[102] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 6454 | albumiininjakreatiininsuhde(virtsa) |  |  | 458 | 323 | 40% | name | 100 |  | AF[0,2.3] AM[0,2.3] | N[458] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 6455 | albumiininjakreatiniininsuh | mg/mmol | mg/mmol | 253 | 198 | 84% | name+unit+values | 0 | [0.9, 1.8, 3.5, 7, 10.8, 20, 44.2, 67.9, 163.3] |  | A[185] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 6456 | albumiininjakreatiniininsuhde | mg/mmol | mg/mmol | 389 | 337 | 33% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.9, 1.3, 2.1, 3.2, 7.1, 34] | AF[0,2.3] AM[0,2.3] | N[209];A[123] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 6457 | albumiininjakreatiniininsuhde |  |  | 797 | 533 | 67% | name | 100 |  | AF[0,2.3] AM[0,2.3] | N[483] | BELOW 26% |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 6458 | albumiininjakreatiniininsuhde,virtsasta |  |  | 218 | 158 | 100% | name+values | 49.54 | [0.4, 0.5, 0.6, 0.8, 1.3, 1.9, 3.3, 6.7, 33.7] | AF[,3] AM[,3] | N[157];A[36] | BELOW 16% |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 6459 | b-fidd | mg/l | mg/l | 1820 | 1414 | 82% | name+unit+values | 0.16 | [0.16, 0.2, 0.25, 0.3, 0.37, 0.47, 0.59, 0.8, 1.4] | AF[0,0.5] AM[0,0.49] | N[898];A[525];H[133] |  | B -Fibriinin D-dimeerit |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 6460 | b-fidd |  |  | 391 | 330 | 18% | name+values | 39.64 | [0.17, 0.24, 0.31, 0.38, 0.47, 0.6, 0.85, 1.1, 1.98] | AF[0,0.5] AM[0,0.5] | N[73];A[100] | NEG 3%, ABOVE 9%, BELOW 25% | B -Fibriinin D-dimeerit |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 6461 | b-fidd-o | mg/l | mg/l | 814 | 627 | 67% | name+unit+values | 0 | [0.16, 0.21, 0.27, 0.32, 0.4, 0.5, 0.62, 0.9, 1.51] | AF[0.1,0.5] AM[0.1,0.5] | N[342];A[64];H[208] |  |  | Fibriinin D-dimeerit (kval) | Blood | Qualitative test (also semi-quantitative) | Fibrin D-dimer [Mass/volume] in Blood |
| 6462 | b-fidd-o |  |  | 392 | 343 | 33% | name+values | 32.91 | [0.1, 0.2, 0.3, 0.35, 0.45, 0.56, 0.7, 0.9, 1.77] | AF[0,0.4] AM[0,0.4] | N[124];H[73] | ABOVE 4%, BELOW 20% |  | Fibriinin D-dimeerit (kval) | Blood | Qualitative test (also semi-quantitative) | Fibrin D-dimer [Mass/volume] in Blood |
| 6463 | fibriinind-dimeerit,pikatesti,veri | mg/l | mg/l | 281 | 258 | 83% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.6, 0.8, 1.2] |  | A[92] |  |  |  |  |  | Fibrin D-dimer [Mass/volume] in Blood |
| 6464 | fp-transferriininrautakyllästeisyys,plasmasta | % | % | 190 | 151 | 100% | name+unit+values | 0 | [8, 12, 15, 18, 20, 23, 27, 32, 39] |  | A[76] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6465 | fs-transferiininrautakyllästeisyys,osatutk. |  |  | 123 | 99 | 100% | name+values | 0 | [0.09, 0.11, 0.16, 0.18, 0.21, 0.24, 0.27, 0.3, 0.36] | AF[0.15,0.45] AM[0.15,0.45] | N[86];A[37] |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6466 | fs-transferiininrautakyllästeisyys,paastotilassa |  |  | 198 | 135 | 100% | name+values | 2.02 | [0.09, 0.14, 0.17, 0.21, 0.23, 0.28, 0.31, 0.34, 0.43] | AF[0.15,0.45] | N[56];A[61] |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6467 | fs-transferriini | g/l | g/l | 183 | 139 | 95% | name+unit+values | 0 | [2.1, 2.3, 2.4, 2.5, 2.7, 2.8, 3, 3.1, 3.4] | AF[2,3.6] AM[1.8,3.2] | N[162] |  |  |  | Fasting serum |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 6468 | fs-transferriininrautakyllästeisyys | % | % | 148 | 132 | 24% | name+unit+values | 0 | [5, 8, 12, 17, 21, 24, 27, 32, 43] |  |  |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6469 | fs-transferriininrautakyllästeisyys |  |  | 461 | 309 | 76% | name+values | 1.3 | [7, 10, 13, 17, 20, 23, 27, 31, 41] |  |  |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6470 | glutamyylitransferaasi-desialotransferriini,seerumista |  |  | 146 | 54 | 91% | name | 4.11 |  |  | N[13];A[41] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate-deficient transferrin index in Serum or Plasma |
| 6471 | glutamyylitransferaasi-desialotransferriini-indeks |  |  | 164 | 78 | 100% | name+values | 2.44 | [2.7, 3.1, 3.4, 3.7, 4, 4.3, 4.5, 4.8, 5.3] |  | N[41];A[86] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate-deficient transferrin index in Serum or Plasma |
| 6472 | glutamyylitransferaasi-desialotransferriini-indeksi |  |  | 275 | 219 | 88% | name+values | 2.18 | [2.6, 3, 3.3, 3.6, 3.8, 4.1, 4.4, 4.7, 5.2] |  | N[38];A[125] |  |  |  |  |  | Gamma glutamyl transferase and Carbohydrate-deficient transferrin index in Serum or Plasma |
| 6473 | interleukiini-2:nreseptori,liukoinen | u/ml | u/ml | 163 | 119 | 87% | name+unit+values | 0 | [23.2, 32.4, 38.7, 48.6, 62.3, 93.8, 247, 431, 777] |  | A[48] |  |  |  |  |  | Interleukin 2 receptor soluble [Units/volume] in Serum or Plasma |
| 6474 | nu-alb-mi | ug/min | ug/min | 165 | 126 | 51% | name+unit+values | 0 | [5, 9, 20, 32, 69, 109, 177, 296, 530] | AM[,20] | N[26];A[67];H[26] |  | nU-Albumiini, mikroalbuminuria |  | Night (morning) urine | Micro | Albumin [Mass/time] in Urine |
| 6475 | nu-alb-mi |  |  | 147 | 122 | 45% | name | 72.79 |  | AF[,20] AM[,20] | N[89];A[27] | BELOW 46% | nU-Albumiini, mikroalbuminuria |  | Night (morning) urine | Micro | Albumin [Mass/time] in Urine |
| 6476 | nu-albkre | mg/mmol | mg/mmol | 438 | 433 | 15% | name+unit+values | 0 | [0.3, 0.5, 0.6, 0.9, 1.3, 2, 4.1, 8.4, 22.8] | AF[,3] AM[,3] | N[29];A[14];H[121] |  |  | Albumiinin ja kreatiniinin suhde | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 6477 | nu-albkre |  |  | 2493 | 1336 | 85% | name+values | 64.54 | [0.4, 0.5, 0.7, 0.9, 1.2, 1.7, 2.8, 6.2, 19] | AF[,3] AM[,3] | N[1267];A[8];H[248] | BELOW 44% |  | Albumiinin ja kreatiniinin suhde | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 6478 | p-fibriinind-dimeerit | mg/l | mg/l | 1586 | 1358 | 86% | name+unit+values | 0.19 | [0.3, 0.3, 0.4, 0.6, 0.7, 0.9, 1.3, 1.9, 3.8] | AF[,0.5] AM[,0.5] | N[22];A[1021];H[16] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 6479 | p-fibriinind-dimeerit |  |  | 250 | 234 | 14% | name | 100 |  | AF[0,0.5] AM[,0.5] | N[14] | BELOW 91% |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 6480 | p-fibriinind-dimeerit,laskimon.vierit.lab:ssa | mg/l | mg/l | 127 | 105 | 93% | name+unit+values | 0 | [0.2, 0.3, 0.3, 0.4, 0.5, 0.6, 0.8, 1.1, 1.9] |  | H[61] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 6481 | p-fibriinind-dimeeritpika,hoitoyksiköt | mg/l | mg/l | 120 | 118 | 58% | name+unit+values | 0 | [0.16, 0.22, 0.3, 0.34, 0.38, 0.45, 0.66, 0.87, 1.22] |  | H[45] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 6482 | p-fidd-vt | mg/l | mg/l | 624 | 504 | 71% | name+unit+values | 0.8 | [0.16, 0.2, 0.3, 0.35, 0.4, 0.5, 0.7, 1.1, 2] |  | N[57];A[246] |  |  | Fibriinin D-dimeerit, vieritutkimus | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 6483 | p-fidd-vt |  |  | 256 | 228 | 29% | name+values | 25 | [0.14, 0.19, 0.26, 0.38, 0.44, 0.52, 0.72, 1.1, 1.83] | AF[,0.5] AM[,0.5] | N[14];A[70] | ABOVE 7%, BELOW 14% |  | Fibriinin D-dimeerit, vieritutkimus | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 6484 | p-fimo-o |  |  | 129 | 118 | 100% | name | 100 |  |  | A[9] | NEG 87% | P -Fibriinimonomeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Fibrin monomer [Presence] in Platelet poor plasma |
| 6485 | p-transferriininrautakyllästeisyys | % | % | 395 | 288 | 100% | name+unit+values | 0 | [8, 12, 16, 19, 22, 26, 29, 34, 42] | AF[12,61] AM[14,59] | N[61];A[99] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 6486 | s-albumiini,indeksi | g/l | g/l | 115 | 110 | 93% | name+unit+values | 0 | [32.7, 36.9, 38.9, 40.2, 40.9, 42.3, 43.5, 44.6, 46.5] |  | N[86] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 6487 | s-desialotransferriin | % | % | 107 | 81 | 100% | name+unit+values | 0 | [1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.7, 1.7, 2] |  |  |  |  |  | Serum |  | Carbohydrate-deficient transferrin/Transferrin.total [Mass Fraction] in Serum or Plasma |
| 6488 | s-desialotransferriini,-osuus | % | % | 111 | 93 | 100% | name+unit+values | 0 | [1.3, 1.3, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8, 2.1] |  |  |  |  |  | Serum |  | Carbohydrate-deficient transferrin/Transferrin.total [Mass Fraction] in Serum or Plasma |
| 6489 | s-desialotransferriini,kontrollitutkimus | mg/l | mg/l | 185 | 138 | 95% | name+unit+values | 0 | [30.4, 32.9, 35.3, 37.3, 39.5, 41.8, 44.1, 47.1, 53.2] |  |  |  |  |  | Serum |  | Carbohydrate-deficient transferrin [Mass/volume] in Serum or Plasma |
| 6490 | s-transferriinireseptori,liukoinen | mg/l | mg/l | 144 | 105 | 100% | name+unit+values | 2.78 | [0.9, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8, 2.2, 3.2] | AF[0.8,1.8] | N[109] |  |  |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 6491 | transferiininrautakyllästeisyys,seerumista,paastotilassa | osuus | osuus | 267 | 138 | 41% | name+unit+values | 0 | [0.09, 0.14, 0.18, 0.21, 0.24, 0.28, 0.31, 0.34, 0.43] |  | A[77] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6492 | transferiininrautakyllästeisyys,seerumista,paastotilassa |  |  | 367 | 214 | 56% | name+values | 4.09 | [0.1, 0.13, 0.16, 0.18, 0.22, 0.25, 0.3, 0.34, 0.42] |  | A[73];L[30];H[8] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 6493 | transferriini | g/l | g/l | 383 | 281 | 100% | name+unit+values | 0 | [1.8, 1.99, 2.1, 2.22, 2.4, 2.56, 2.7, 2.9, 3.16] | AF[1.9,3.3] AM[1.9,3.3] | N[312];L[49] |  |  |  |  |  | Transferrin [Mass/volume] in Serum or Plasma |
| 6494 | transferriinirautakyllästeisyys | % | % | 233 | 148 | 100% | name+unit+values | 0 | [8, 14, 16, 22, 26, 29, 32, 36, 42] |  | N[166];L[59];H[8] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 6495 | transferriinireseptori,liukoinen | mg/l | mg/l | 201 | 150 | 79% | name+unit+values | 0 | [1.6, 2.1, 2.4, 2.6, 2.8, 3, 3.1, 3.5, 4.2] | AF[1.8,4.4] AM[1.8,4.7] | N[174];A[27] |  |  |  |  |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 6496 | transferriinisaturaatio | % | % | 292 | 239 | 100% | name+unit+values | 0 | [7, 9.9, 12.6, 16, 19.1, 22.4, 26, 32.3, 39.2] |  | N[165] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 6497 | trfesat | % | % | 140 | 103 | 100% | name+unit+values | 0 | [6.6, 12, 17, 21.5, 25, 29, 33, 39.7, 44.2] |  | N[52];L[21];H[7] |  |  | -Transferriinin rautakyllästeisyys |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 6498 | u-albumiinijaglukoosi |  |  | 356 | 291 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Albumin and Glucose panel - Urine |
| 6499 | u-albumiininjakreatiniininsuhde(osatutkimus) |  |  | 447 | 434 | 100% | name+values | 40.27 | [0.4, 0.5, 0.6, 0.8, 1.1, 1.6, 2.4, 4.7, 12.5] | AF[,3] AM[,3] | N[378];H[69] | BELOW 40% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |

