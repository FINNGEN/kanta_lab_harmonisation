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
Here is group 46.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 7,008,090 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,410 |
| 42870529 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mmol/L | 1.000 | 316,650 |
| 3046312 | Clarity of Specimen | LOINC | TRUE |  | 1.000 | 4,140,490 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 21,580 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 75,710 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,740 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 1.000 | 1,849,520 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 1.000 | 3,100,570 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 1.000 | 0 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.980 | 44,330 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 646649 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.973 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 647393 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 1469765 | Mycoplasma pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.965 | 5,977,360 |
| 37020392 | Chlamydophila pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,990 |
| 37019690 | Mycoplasma pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,980 |
| 36304237 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020101 | Chlamydophila pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37019853 | Mycoplasma pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 89,710 |
| 36306047 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 648992 | SAE-1 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.953 | 0 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 43,790 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 37019511 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.943 | 180,020 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 37020896 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.942 | 180,010 |
| 36304484 | Chlamydophila pneumoniae DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 36303621 | Chlamydophila pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.939 | 314,180 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 36305584 | Mycoplasma pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.937 | 314,170 |
| 3009966 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mg/L | 0.937 | 28,910,310 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.935 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.935 | 3,119,440 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3042177 | Leukocytes other/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.927 | 3,010 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3030232 | Leukocytes other [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.924 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.924 | 35,660 |
| 3004649 | Leukocytes other/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 236,770 |
| 1469597 | Chlamydophila pneumoniae DNA [Presence] in Sputum by NAA with non-probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 1,380 |
| 3023547 | Leukocytes other/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 56,710 |
| 645620 | Chlamydophila pneumoniae DNA [Presence] in Bronchoalveolar aspirate by NAA with non-probe detection | LOINC | FALSE |  | 0.918 | 0 |
| 3036354 | Leukocytes other [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.913 | 1,720 |
| 3003245 | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.912 | 28,390 |
| 3033169 | Leukocytes other [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.911 | 121,490 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.909 | 3,110,520 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3041067 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 24,930 |
| 42529012 | Complement C1 esterase inhibitor [Units/volume] in Serum or Plasma by Chromogenic method | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 0 |
| 3041423 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 20,970 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 375,926,800 |
| 1091134 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.903 | 0 |
| 3039443 | Prostate specific Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.898 | 219,780 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 0 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 3025059 | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.896 | 39,050 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.896 | 9,190 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.892 | 0 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 21492140 | 9q34 chromosome region deletion [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.889 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.884 | 0 |
| 1988962 | Transferrin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.881 | 0 |
| 3050898 | Methicillin resistant Staphylococcus aureus [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.880 | 0 |
| 40766074 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.880 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.878 | 225,450 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.878 | 1,080,290 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.877 | 6,300 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 20,970 |
| 42529064 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.875 | 0 |
| 3033195 | Leukocytes other [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.874 | 166,840 |
| 1469883 | Sjogrens syndrome-A extractable nuclear 60kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 0 |
| 40759669 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 9,460 |
| 40766269 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.872 | 0 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.871 | 0 |
| 42868729 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 11,370 |
| 3022690 | Leukocytes other/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.870 | 9,330 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.870 | 0 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 26,540 |
| 3033183 | Leukocytes other [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.869 | 0 |
| 3011710 | Leukocytes other [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.867 | 0 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.866 | 17,440 |
| 3007886 | Transferrin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.865 | 0 |
| 3004339 | Complement C1 esterase inhibitor.functional [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.865 | 13,380 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3015154 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.863 | 166,710 |
| 1988945 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 1,400 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.862 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.861 | 11,570 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.860 | 17,170,840 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.859 | 10,800 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.859 | 9,600 |
| 40768828 | Leukocytes other [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.858 | 0 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.858 | 298,720 |
| 3043998 | Sjogrens syndrome-A extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.857 | 83,370 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 124,476,490 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 3039655 | Complement C1 esterase inhibitor bound Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3015094 | Leukocytes other/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.856 | 44,820 |
| 40758490 | Osmolality of Urine--baseline | LOINC | TRUE | mmol/kg | 0.855 | 0 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.855 | 16,300 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.852 | 0 |
| 37398646 | Urine osmolality | SNOMED | TRUE |  | 0.851 | 0 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3036758 | Complement C1 esterase inhibitor [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.848 | 0 |
| 648758 | Sjogrens syndrome-A extractable nuclear 52kD IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.847 | 0 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.847 | 0 |
| 3030941 | Leukocytes other/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.846 | 9,610 |
| 21493504 | Chromosome region 22q11.2 deletion and duplication mutation analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.846 | 0 |
| 37170975 | Carbohydrate deficient transferrin arbitrary concentration in plasma | SNOMED | TRUE |  | 0.845 | 0 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.845 | 18,180 |
| 647135 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.844 | 0 |
| 3023939 | Sjogrens syndrome-A extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 622,390 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.842 | 109,040 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 4018600 | Complement C1 esterase inhibitor, total measurement | SNOMED | TRUE |  | 0.841 | 0 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.839 | 104,540 |
| 37174072 | Complement C1 esterase inhibitor mass concentration in plasma | SNOMED | TRUE |  | 0.839 | 0 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.839 | 2,218,670 |
| 36031732 | 4p16.3 chromosome deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.837 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.836 | 0 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3000020 | Complement C1r2+C1s2 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.834 | 5,086,180 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.833 | 3,361,380 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.833 | 282,360 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.833 | 32,190 |
| 3025552 | Complement C1 esterase inhibitor free IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.831 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.829 | 1,136,100 |
| 3003351 | S Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.829 | 2,280 |
| 21493497 | Chromosome region 16p13.3 deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.826 | 0 |
| 36032135 | Chromosome region 17p11.2 deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.826 | 0 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.825 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.824 | 267,200 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.822 | 5,460 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.821 | 7,430 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.821 | 5,860 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.820 | 0 |
| 3046258 | 19q chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.819 | 0 |
| 40768031 | Sc1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 21494128 | Chromosome region 17p13.1 deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.817 | 0 |
| 1175635 | Transferrin.carbohydrate deficient.trisialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.817 | 0 |
| 21493502 | Chromosome region 1p36 deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.817 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.815 | 3,880,820 |
| 21493501 | Chromosome region 17p13.3 deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.815 | 0 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.814 | 51,210 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 40759265 | CHIC2 gene 4q12 deletion in Blood or Tissue by FISH | LOINC | TRUE |  | 0.811 | 0 |
| 3036413 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.809 | 1,040 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 0.809 | 114,780 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 3043266 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.disialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 40760486 | Osmolality of 12 hour Urine | LOINC | TRUE | mmol/kg | 0.806 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 1,610 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.803 | 131,020 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.802 | 69,690 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.802 | 41,320 |
| 3028160 | Osmolality of Specimen | LOINC | TRUE | mmol/kg | 0.800 | 30,430 |
| 1175793 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.799 | 28,090 |
| 40758467 | Sd sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.795 | 84,710 |
| 36659836 | Osmolality of Urine from Fetus | LOINC | TRUE | mmol/kg | 0.795 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.794 | 989,750 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.794 | 0 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.793 | 68,020 |
| 4237146 | Osmolality | SNOMED | TRUE |  | 0.792 | 0 |
| 3966040 | Es^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.790 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.788 | 55,160 |
| 1001880 | Clarity of Body fluid | LOINC | TRUE |  | 0.787 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.786 | 0 |
| 46236372 | Staphylococcus aureus methicillin resistance SCCmec+orfX junction [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.785 | 1,750 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.784 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.783 | 855,820 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.777 | 0 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.776 | 0 |
| 42529562 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.775 | 33,990 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.768 | 0 |
| 3026433 | Viscosity of Synovial fluid Qualitative | LOINC | TRUE |  | 0.758 | 15,870 |
| 40762243 | Vancomycin resistant enterococcus [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.756 | 0 |
| 3015395 | Clarity of Semen | LOINC | TRUE |  | 0.752 | 1,077,060 |
| 46236285 | Enterobacteriaceae.carbapenem resistant [Presence] in Anorectal or stool specimen by Organism specific culture | LOINC | TRUE |  | 0.749 | 55,400 |
| 21495008 | Discrete genetic variant panel | LOINC | TRUE |  | 0.749 | 0 |
| 3008204 | Clarity of Urine | LOINC | TRUE |  | 0.749 | 13,394,490 |
| 3051427 | Turbidity [Presence] of Synovial fluid Qualitative | LOINC | TRUE |  | 0.747 | 8,130 |
| 21492856 | Neisseria gonorrhoeae [Presence] in Anorectal by Organism specific culture | LOINC | TRUE |  | 0.736 | 0 |
| 3046572 | Appearance of Specimen | LOINC | TRUE |  | 0.727 | 208,260 |
| 21495009 | Complex genetic variant panel | LOINC | TRUE |  | 0.726 | 0 |
| 3012027 | Character of Synovial fluid | LOINC | TRUE |  | 0.724 | 0 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 0.721 | 149,080 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.718 | 0 |
| 4021679 | Consistency of specimen | SNOMED | TRUE |  | 0.717 | 0 |
| 715983 | Next-generation sequencing (NGS) | OMOP Extension | TRUE |  | 0.714 | 0 |
| 3011410 | Pulmonary function test method | LOINC | TRUE |  | 0.714 | 0 |
| 1389540 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 55-74 genes, interrogation for sequence variants, gene copy number amplifications, and gene rearrangements | CPT4 | TRUE |  | 0.712 | 11,470 |
| 4326400 | Crystal identification of synovial fluid | SNOMED | TRUE |  | 0.711 | 10,540 |
| 4142276 | Complex lung function test | SNOMED | TRUE |  | 0.710 | 0 |
| 724549 | Targeted genomic sequence analysis panel, solid organ neoplasm, DNA (523 genes) and RNA (55 genes) by next-generation sequencing, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability, and... | CPT4 | TRUE |  | 0.709 | 0 |
| 745519 | Oncology (solid tumor), cell-free circulating DNA, targeted genomic sequence analysis panel of 84 genes, interrogation for sequence variants, aneuploidy-corrected gene copy number amplifications and losses, gene rearrangements, and microsatellite insta... | CPT4 | TRUE |  | 0.708 | 0 |
| 1733805 | Targeted genomic sequence analysis panel, solid organ neoplasm, circulating cell-free DNA (cfDNA) analysis from plasma of 521 genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, and microsatellite instabili... | CPT4 | FALSE |  | 0.708 | 0 |
| 3040771 | Viscosity of Synovial fluid | LOINC | TRUE | cP | 0.706 | 4,400 |
| 3038762 | Genetic disease DNA analysis panel | LOINC | TRUE |  | 0.701 | 0 |
| 927015 | Targeted genomic sequence analysis panel, acute myelogenous leukemia, DNA analysis, 194 genes, interrogation for sequence variants, copy number variants or rearrangements | CPT4 | TRUE |  | 0.698 | 0 |
| 3046596 | Color of Specimen | LOINC | TRUE |  | 0.694 | 1,045,520 |
| 1092062 | Turbidity [Presence] of Specimen Qualitative | LOINC | TRUE |  | 0.666 | 0 |
| 3965814 | Lung cancer panel | LOINC | TRUE |  | 0.665 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.659 | 0 |
| 44790104 | Complex lung function exercise test | SNOMED | TRUE |  | 0.656 | 0 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.656 | 0 |
| 37394449 | Urine specimen observable | SNOMED | TRUE |  | 0.651 | 0 |
| 36660701 | Reaction wheal [Diameter] --1 day post dose control intradermal | LOINC | TRUE | mm | 0.636 | 0 |
| 36660603 | Reaction wheal [Diameter] --2 day post dose control intradermal | LOINC | TRUE | mm | 0.628 | 0 |
| 3038284 | Candida albicans reaction wheal [Diameter] --1 day post Candida albicans intradermal | LOINC | TRUE | mm | 0.591 | 0 |
| 3024868 | Candida albicans reaction wheal [Diameter] --2 days post 0.1 mL Candida albicans intradermal | LOINC | TRUE | mm | 0.581 | 0 |
| 3024770 | Candida albicans reaction wheal [Diameter] --1 day post 50 ug Candida albicans intradermal | LOINC | TRUE | mm | 0.579 | 4,400 |
| 3043630 | Candida albicans reaction wheal [Diameter] --2 days post Candida albicans intradermal | LOINC | TRUE | mm | 0.575 | 0 |
| 3008231 | Brucella reaction wheal [Diameter] --2 days post 0.1 mL brucellin intradermal | LOINC | TRUE | mm | 0.571 | 0 |
| 3013543 | Candida albicans reaction wheal [Diameter] --2 days post 50 ug Candida albicans intradermal | LOINC | TRUE | mm | 0.569 | 0 |
| 3021742 | Tuberculosis reaction wheal [Diameter] --1 day post dose mammalian tuberculin intradermal | LOINC | TRUE | mm | 0.563 | 0 |
| 3025997 | Coccidioides reaction wheal [Diameter] --2 days post 0.1 mL coccidioidin intradermal | LOINC | TRUE | mm | 0.561 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2070 | -mrsavine |  |  | 825 | 413 | 100% | name | 100 |  |  | N[102] |  |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Nose by Organism specific culture |
| 2071 | -mrsavini |  |  | 835 | 413 | 100% | name | 100 |  |  | N[103] |  |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Throat by Organism specific culture |
| 2072 | -sae1 |  |  | 874 | 765 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | SAE1 Ab [Presence] in Serum |
| 2073 | -sameus |  |  | 1752 | 1263 | 100% | name | 100 |  |  | N[799] |  |  |  |  |  | Clarity of Specimen |
| 2074 | b-mxd | e9/l | e9/l | 3612 | 938 | 88% | name+unit+values | 0 | [0.5, 0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.2] |  |  |  |  |  | Blood |  | Leukocytes other [#/volume] in Blood |
| 2075 | chlampneum |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 2076 | fish-dg |  |  | 519 | 421 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chromosome 22q11.2 deletion [Presence] in Blood or Tissue by FISH |
| 2077 | l-mid | % | % | 1929 | 1326 | 100% | name+unit+values | 0 | [4, 5, 5, 6, 6, 7, 8, 9, 11] |  | L[20];H[17] |  |  |  | Leukocyte |  | Leukocytes other/100 leukocytes in Blood |
| 2078 | l-mxd | % | % | 901 | 522 | 59% | name+unit+values | 0 | [5.8, 7, 8, 9, 9.9, 10.7, 11.9, 13.2, 15.2] | AF[1,18] AM[1,18] MF[0,9] MM[0,9] | N[124];H[35] |  |  |  | Leukocyte |  | Leukocytes other/100 leukocytes in Blood |
| 2079 | l-mxd | e9/l | e9/l | 634 | 292 | 41% | name+unit+values | 0 | [0.4, 0.5, 0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1.1] |  |  |  |  |  | Leukocyte |  | Leukocytes other [#/volume] in Blood |
| 2080 | metapneumo |  |  | 619 | 441 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 2081 | mrsa-nenä |  |  | 1763 | 909 | 100% | name | 100 |  |  | N[15] | NEG 85% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Nose by Organism specific culture |
| 2082 | mrsa-nielu |  |  | 1692 | 838 | 100% | name | 100 |  |  | N[12] | NEG 88% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Throat by Organism specific culture |
| 2083 | mrsa-perin |  |  | 1643 | 813 | 100% | name | 100 |  |  |  | NEG 90% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Perineum by Organism specific culture |
| 2084 | mrsa-sevi |  |  | 3135 | 1408 | 100% | name | 100 |  |  | N[18] |  |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 2085 | mrsaneni |  |  | 3116 | 1362 | 100% | name | 100 |  |  | N[25] | NEG 31% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Nose and Throat by Organism specific culture |
| 2086 | mrsaperin |  |  | 3199 | 1385 | 100% | name | 100 |  |  | N[23] | NEG 30% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Perineum by Organism specific culture |
| 2087 | mrsasevi |  |  | 518 | 242 | 100% | name | 100 |  |  |  | NEG 14% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 2088 | mxd | % | % | 14327 | 2926 | 100% | name+unit+values | 0 | [6.7, 8.1, 9.3, 10.2, 11.1, 12, 13.1, 14.5, 16.7] | AF[1,18] AM[1,18] | N[10056];A[1150] |  |  |  |  |  | Leukocytes other/100 leukocytes in Blood |
| 2089 | mycoppneum |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 2090 | ngspanel |  |  | 771 | 750 | 100% | name | 100 |  |  |  |  |  |  |  |  | Next generation sequencing panel |
| 2091 | p-psa-t | ug/l | ug/l | 11085 | 2276 | 100% | name+unit+values | 0 | [0.1, 0.5, 0.8, 1.1, 1.6, 2.3, 3.4, 5.2, 8.7] | AM[,6.5] | A[2086] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2092 | p-psa-v/t | % | % | 891 | 611 | 9% | name+unit+values | 0 | [11, 14, 16, 18, 20, 22, 25, 29, 35] | AM[26,100] | N[159];L[570] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2093 | p-psa-v/t |  |  | 8602 | 2048 | 91% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2094 | p-psagen | ug/l | ug/l | 1121 | 368 | 72% | name+unit+values | 0 | [0.013, 0.03, 0.053, 0.088, 0.15, 0.25, 0.425, 1, 4.1] |  | N[35];A[9] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2095 | p-psaleik |  |  | 2017 | 400 | 92% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2096 | p-psamob | ug/l | ug/l | 575 | 171 | 67% | name+unit+values | 0 | [0.05, 0.08, 0.12, 0.19, 0.27, 0.42, 0.86, 2.1, 5.84] |  | A[57] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2097 | p-sldl | mmol/l | mmol/l | 2970 | 947 | 91% | name+unit+values | 0 | [1.5, 1.8, 2.1, 2.3, 2.6, 2.9, 3.2, 3.5, 4.1] | AF[0,3] AM[0,3] | N[1877];A[68];H[968] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 2098 | psa-v/psa | % | % | 39227 | 10627 | 81% | name+unit+values | 0 | [8.8, 11.5, 13.9, 16.2, 18.4, 20.8, 23.6, 27.1, 32.7] | AM[15,] | N[245];L[829] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2099 | psa-v/psa |  |  | 9357 | 6400 | 19% | name | 100 |  | AM[15,] | N[6];A[95];L[9192] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2100 | psa-v/psa-suhde | % | % | 4077 | 2481 | 45% | name+unit+values | 0 | [10, 13, 15.1, 18, 20, 23, 25.2, 29, 35] | AM[15,] | N[1461];L[324] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2101 | psa-v/psa-suhde |  |  | 5032 | 3949 | 55% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2102 | pt-fvspidl |  |  | 4655 | 3420 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Pulmonary function test panel |
| 2103 | pt-nainenl |  |  | 716 | 599 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2104 | s-hae |  |  | 779 | 657 | 100% | name | 100 |  |  | N[220] |  |  |  | Serum |  | Complement C1 esterase inhibitor [Units/volume] in Serum |
| 2105 | s-osacdt | mg/l | mg/l | 4577 | 2971 | 91% | name+unit+values | 0 | [29.3, 33, 35.9, 38.2, 40.6, 43.2, 46.4, 50.8, 59.2] |  | N[321] |  |  |  | Serum |  | Carbohydrate deficient transferrin [Mass/volume] in Serum or Plasma |
| 2106 | s-osacdtr | g/l | g/l | 4461 | 2885 | 91% | name+unit+values | 0 | [2.03, 2.22, 2.34, 2.45, 2.55, 2.67, 2.79, 2.94, 3.16] |  | N[317] |  |  |  | Serum |  | Transferrin [Mass/volume] in Serum or Plasma |
| 2107 | s-psa-t | ug/l | ug/l | 36282 | 8832 | 86% | name+unit+values | 0 | [0.3, 0.6, 0.8, 1.1, 1.5, 2, 2.9, 4.2, 6.8] | AM[,6.5] | N[297];A[5159] |  |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2108 | s-psa-t |  |  | 5798 | 1585 | 14% | name+values | 97.96 | [0.4, 0.7, 0.9, 1.4, 1.8, 2.7, 4.6, 6.3, 9.1] | AM[,6.5] | A[489] | BELOW 72% |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2109 | s-psa-v/t | % | % | 13487 | 4351 | 83% | name+unit+values | 0 | [10, 13, 15, 18, 20, 23, 26, 30, 36.66] | AM[15,] | N[349];A[3358];L[114] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2110 | s-psa-v/t |  |  | 2783 | 1833 | 17% | name+values | 77.54 | [9.4, 12.8, 15, 17, 20, 23, 26, 29.4, 36] | AM[15,] | N[648];A[390];L[103] | ABOVE 3% |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2111 | s-psatot+v |  |  | 11471 | 7144 | 100% | name | 99.93 |  |  |  |  |  |  | Serum |  | Prostate specific Ag and Prostate specific Ag.free panel - Serum or Plasma |
| 2112 | s-psav/t | % | % | 1118 | 373 | 90% | name+unit+values | 0.09 | [9, 12, 14, 16, 19, 22, 25, 29, 36] | AM[15,] | N[13];A[322];L[10] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2113 | s-sae1-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | SAE1 Ab [Presence] in Serum |
| 2114 | s-sldl | mmol/l | mmol/l | 2207 | 806 | 93% | name+unit+values | 0 | [1.7, 2.1, 2.4, 2.7, 3, 3.2, 3.5, 3.8, 4.2] | AF[1.7,4.7] | N[1958];L[156];H[93] |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay |
| 2115 | s-ssa-52 |  |  | 3785 | 3160 | 92% | name | 99.71 |  | AF[0,7] AM[0,7] | A[195] | ABOVE 5%, BELOW 21% |  |  | Serum |  | Sjogrens syndrome-A 52kD Ab [Units/volume] in Serum |
| 2116 | s-ssa-60 |  |  | 3897 | 3240 | 95% | name | 99.74 |  | AF[0,7] AM[0,7] | A[237] | ABOVE 6%, BELOW 23% |  |  | Serum |  | Sjogrens syndrome-A 60kD Ab [Units/volume] in Serum |
| 2117 | s-ssa52-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 10%, NEG 89% |  |  | Serum | Qualitative test (also semi-quantitative) | Sjogrens syndrome-A 52kD Ab [Presence] in Serum |
| 2118 | sae1 |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  |  | SAE1 Ab [Presence] in Serum |
| 2119 | saline |  |  | 946 | 621 | 100% | name+values | 3.38 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  | Saline negative control [Diameter] in Skin |
| 2120 | sao2 |  |  | 2620 | 1574 | 94% | name+values | 22.82 | [94, 95, 96, 97, 98, 98, 98, 98, 99] |  |  |  |  |  |  |  | Oxygen saturation in Arterial blood |
| 2121 | sy-sameus |  |  | 508 | 309 | 100% | name+values | 28.74 | [1, 1, 1, 2, 2, 2, 3, 3, 3] |  | N[9];A[331] |  |  |  | Synovial fluid |  | Clarity of Synovial fluid |
| 2122 | u-osmest | mosm/kgh2o | mosm/kgh2o | 100007 | 33720 | 98% | name+unit+values | 0.24 | [262, 327, 378, 425, 476, 526, 584, 660, 768] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[3091];A[90] |  |  |  | Urine |  | Osmolality of Urine |
| 2123 | u-osmest |  |  | 2326 | 1932 | 2% | name | 100 |  | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[22] | BELOW 30% |  |  | Urine |  | Osmolality of Urine |
| 2124 | u-osmoest | e6/l | e6/l | 2426 | 581 | 5% | name+unit+values | 0 | [330, 380, 480, 520, 590, 660, 700, 810, 920] | AF[500,] AM[500,] | N[1767];A[659] |  |  |  | Urine |  | Osmolality of Urine |
| 2125 | u-osmoest | mosm/kgh2o | mosm/kgh2o | 31197 | 8629 | 63% | name+unit+values | 0 | [335, 440, 520, 550, 630, 700, 740, 850, 1000] | AF[500,] AM[500,] MF[500,] MM[500,] | N[9518];A[7922] |  |  |  | Urine |  | Osmolality of Urine |
| 2126 | u-osmoest | mosm/l | mosm/kgh2o | 14299 | 5124 | 29% | name+unit+values | 0.03 | [170, 300, 340, 380, 460, 550, 590, 720, 840] | AF[400,] AM[400,] | N[2032];A[6170] |  |  |  | Urine |  | Osmolality of Urine |
| 2127 | u-osmoest |  |  | 1464 | 1149 | 3% | name | 100 |  | AF[400,] AM[500,] | N[89];A[6] | BELOW <1% |  |  | Urine |  | Osmolality of Urine |
| 2128 | u-osmole | mosm/kgh2o | mosm/kgh2o | 84024 | 35853 | 90% | name+unit+values | 0 | [347, 419, 474, 525, 573, 628, 687, 762, 869] | AF[100,900] AM[100,900] MF[100,900] MM[100,900] | N[1170];A[267] |  |  |  | Urine |  | Osmolality of Urine |
| 2129 | u-osmole |  |  | 9240 | 6527 | 10% | name | 100 |  | AF[100,900] AM[100,900] | N[1059];A[12] | BELOW <1% |  |  | Urine |  | Osmolality of Urine |
| 2130 | u-sed |  |  | 2162 | 622 | 100% | name | 100 |  |  | N[2162] |  |  |  | Urine |  | Urinalysis microscopic panel - Urine |
| 2131 | vb-vka-o2s |  |  | 718 | 85 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |

