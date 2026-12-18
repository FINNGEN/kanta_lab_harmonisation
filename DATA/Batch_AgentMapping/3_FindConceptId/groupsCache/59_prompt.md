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
Here is group 59.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 1.000 | 71,900 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3022761 | Ku Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 30,750 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 17,550 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 1.000 | 4,180 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 646597 | MDA5 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.975 | 0 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.973 | 184,260 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.971 | 0 |
| 40768023 | Ku Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.958 | 2,160 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 3,940 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.941 | 13,290 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 1,380 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.937 | 2,190 |
| 648852 | MDA5 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.936 | 0 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.936 | 1,334,960 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.936 | 0 |
| 706164 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.934 | 0 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.933 | 0 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.932 | 2,520 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 2,160 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 37021116 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.928 | 5,105,590 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.926 | 0 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 706159 | SARS-related coronavirus+MERS coronavirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 37020753 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.922 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.922 | 50,450 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 13,580 |
| 42529582 | MDA5 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.919 | 4,740 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.919 | 55,160 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.918 | 0 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.917 | 0 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 0 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.914 | 0 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 0.914 | 0 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 0 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 233,686,740 |
| 37021547 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 647635 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.910 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 1091126 | MDA5 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.908 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.907 | 0 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.904 | 98,620 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.903 | 1,080,290 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.902 | 9,465,980 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.898 | 75,064,970 |
| 36303657 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 44787116 | Middle East respiratory syndrome coronavirus (MERS-CoV) N2 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.895 | 0 |
| 44787115 | Middle East respiratory syndrome coronavirus (MERS-CoV) N3 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.893 | 0 |
| 42870555 | Ku Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.892 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.891 | 64,100 |
| 3045001 | Cholesterol in LDL/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.890 | 71,410 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.889 | 0 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 16,160 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 1002341 | TPMT gene and NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.887 | 0 |
| 36305830 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.885 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.885 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.885 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.884 | 0 |
| 3034773 | Microscopic observation [Identifier] in Vaginal fluid by Non-gynecological cytology method | LOINC | TRUE |  | 0.881 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 11,270 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.881 | 175,490 |
| 3025472 | Microscopic observation [Identifier] in Body fluid by Wet preparation | LOINC | TRUE |  | 0.881 | 0 |
| 1469657 | Peanut components allergen IgE panel - Serum by Immunoassay | LOINC | TRUE |  | 0.879 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 8,190 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.877 | 2,069,150 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.877 | 0 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 142,360 |
| 40760960 | Microscopic observation [Identifier] in Urethra by Wet preparation | LOINC | TRUE |  | 0.876 | 0 |
| 3032908 | Unidentified cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.875 | 13,430 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.873 | 0 |
| 37170857 | Mugwort pollen specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.872 | 0 |
| 42528691 | MDA5 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.871 | 31,430 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 111,830 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.866 | 71,043,200 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 1988185 | Stimulants drug panel - Urine by Screen method | LOINC | TRUE |  | 0.866 | 0 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.864 | 16,986,780 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.864 | 11,570 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.862 | 2,380,050 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.861 | 416,130 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.861 | 32,190 |
| 1260067 | MDA5 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 0 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.860 | 8,420 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 40758736 | Triglyceride/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.859 | 13,170 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.858 | 83,690 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.858 | 295,160 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.858 | 4,090 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.856 | 0 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.856 | 9,710 |
| 646972 | Ku Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 42529473 | Bone density quantitative measurement by DXA panel | LOINC | TRUE |  | 0.854 | 799,930 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.854 | 340,180 |
| 3039059 | Drugs of abuse 7 and Alcohol and Tricyclics panel - Urine by Screen method | LOINC | TRUE |  | 0.853 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.853 | 3,880,820 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.851 | 79,800 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 3966317 | NAT2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.849 | 2,100 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 42,560 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 40760091 | Prolactin [Mass/volume] in Serum or Plasma --post precipitation | LOINC | TRUE | ug/L | 0.847 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.847 | 8,120 |
| 3002109 | Cholesterol in LDL/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.846 | 11,690,630 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.846 | 0 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.845 | 50,660 |
| 36306115 | MDA5 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.845 | 11,590 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.844 | 2,218,670 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.844 | 28,280 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.843 | 417,580 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.841 | 16,880 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.840 | 0 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.839 | 2,510 |
| 3030714 | Food Allergen Mix 27 (Hazelnut+Codfish+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3024925 | Prolactin [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ug/L | 0.838 | 0 |
| 1616954 | Amphetamines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.838 | 0 |
| 36660149 | OxyCODONE and metabolites panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.837 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.836 | 97,900 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.836 | 0 |
| 40767502 | Oxygen content in Mixed venous blood by calculation | LOINC | TRUE | % | 0.836 | 0 |
| 36032057 | Opioids panel - Urine by Screen method | LOINC | TRUE |  | 0.835 | 0 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.835 | 3,073,020 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 3966791 | NDUFAF5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.833 | 0 |
| 40768021 | He Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.831 | 0 |
| 3038834 | MUTYH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.831 | 817,190 |
| 3005386 | K Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 2,180 |
| 42528660 | NBN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 3,510 |
| 1002050 | NUDT15 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.829 | 3,000 |
| 40763551 | SLC22A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 3,480 |
| 40759617 | Prolactin [Units/volume] in Serum or Plasma --2 hours post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.829 | 0 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 2,060 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 3045231 | UGT1A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 2,320 |
| 3040847 | Prolactin [Mass/volume] in Serum or Plasma --1 hour post dose triple bolus | LOINC | TRUE | ug/L | 0.828 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.827 | 156,950 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.826 | 2,790 |
| 3002134 | U Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 1001557 | Synthetic opioids panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.825 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.824 | 3,100,570 |
| 3042904 | Prolactin [Units/volume] in Serum or Plasma --pre dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.824 | 0 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 40766001 | Ku Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 3029376 | Prolactin [Mass/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | ug/L | 0.822 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.822 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.822 | 1,509,540 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 3042199 | Prolactin [Mass/volume] in Serum or Plasma --15 minutes post dose triple bolus | LOINC | TRUE | ug/L | 0.820 | 0 |
| 3000162 | Prolactin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.820 | 14,250 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.818 | 113,720 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 1091317 | Ku Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.817 | 0 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.816 | 9,020 |
| 43054905 | Erythrocytes [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.814 | 46,080 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.814 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.813 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.809 | 30,240,600 |
| 40763791 | Oxygen content in Venous blood by calculation | LOINC | TRUE | % | 0.807 | 7,280 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.806 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.805 | 190,210 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.805 | 3,170,000 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.804 | 0 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 12,760 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.802 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.802 | 232,970 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.802 | 13,030 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.800 | 0 |
| 42868607 | Erythrocytes [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.799 | 0 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 0.799 | 621,310 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.798 | 855,820 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.798 | 2,430 |
| 3039071 | Ependymal cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.796 | 0 |
| 3052990 | Drugs of abuse panel - Meconium | LOINC | TRUE |  | 0.796 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.795 | 827,210 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.794 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.793 | 10,082,680 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.792 | 0 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 72,570 |
| 1469562 | Drug toxicology panel - Specimen | LOINC | TRUE |  | 0.791 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.791 | 0 |
| 3044904 | Oxygen content in Blood | LOINC | TRUE | mol/L | 0.790 | 655,970 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.789 | 0 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.789 | 20,350 |
| 40762365 | Oxygen content in Arterial blood by calculation | LOINC | TRUE | % | 0.789 | 3,191,940 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.788 | 0 |
| 4014026 | Specimen volume measurement for timed urine collection | SNOMED | TRUE |  | 0.787 | 1,795,890 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 4018612 | HLA serotyping | SNOMED | TRUE |  | 0.786 | 0 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.784 | 0 |
| 3002453 | Volume of 6 hour Urine | LOINC | TRUE | mL | 0.783 | 0 |
| 3014007 | Fractional oxyhemoglobin in Arterial blood | LOINC | TRUE | % | 0.783 | 6,721,360 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.780 | 15,200 |
| 40758562 | Immature cells/Leukocytes in Blood | LOINC | TRUE | % | 0.779 | 7,261,480 |
| 1469521 | Opiates panel - Urine by LC/MS/MS | LOINC | TRUE |  | 0.779 | 0 |
| 3031314 | Other cells/Leukocytes [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.779 | 2,200 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 40762495 | Oxygen capacity [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.777 | 28,970 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.776 | 540,620 |
| 3014366 | Food Allergen Mix 1 (Peanut+Brazil nut+Coconut+Hazelnut+Almond) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.774 | 0 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.774 | 11,270 |
| 3020368 | Nut Allergen Mix (Cashew+Pecan or Hickory nut+English walnut) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.774 | 0 |
| 36031573 | HLA-A and B and C (class I) typing panel - Blood or Tissue by Low resolution | LOINC | TRUE |  | 0.774 | 0 |
| 46236964 | Erythrocytes.ghost cells [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.773 | 0 |
| 3004123 | Eosinophils [Presence] in Blood by Wright stain | LOINC | TRUE |  | 0.773 | 538,720 |
| 3047222 | HLA typing for narcolepsy panel - Blood | LOINC | TRUE |  | 0.772 | 1,400 |
| 3053155 | Food Allergen Mix 1 (Peanut+Brazil nut+Coconut+Hazelnut+Almond) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.771 | 0 |
| 3034065 | Myeloid cells/cells in Blood | LOINC | TRUE | % | 0.771 | 0 |
| 3017534 | Background stain [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.771 | 1,070 |
| 40763980 | Peanut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.770 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.769 | 0 |
| 4268621 | Lupus anticoagulant assay | SNOMED | TRUE |  | 0.769 | 62,750 |
| 4195512 | Toxicology screening test | SNOMED | TRUE |  | 0.769 | 468,850 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.768 | 0 |
| 3042209 | Waxy casts [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.768 | 560,830 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.767 | 190,160 |
| 3007666 | Histiocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.767 | 2,800 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 4058764 | HLA tissue typing | SNOMED | TRUE |  | 0.766 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 7,160 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.764 | 511,750 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.763 | 211,150 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.763 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 36031724 | HLA-A and B and C (class I) typing panel - Blood or Tissue from Donor by Low resolution | LOINC | TRUE |  | 0.762 | 0 |
| 46236490 | Tumor morphology panel Cancer | LOINC | TRUE |  | 0.762 | 0 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.762 | 1,430 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 1259917 | HLA-DPB1+DPA1 Typing panel - Blood or Tissue | LOINC | TRUE |  | 0.761 | 0 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.761 | 0 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.760 | 0 |
| 3003542 | Nonhematic cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.759 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.757 | 44,370 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.757 | 7,261,480 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.756 | 1,300 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.756 | 0 |
| 3033521 | Obstetric 1996 panel - Serum and Blood | LOINC | TRUE |  | 0.756 | 11,350 |
| 36032168 | HLA-A and B and C (class I) typing panel - Blood or Tissue by High resolution | LOINC | TRUE |  | 0.756 | 0 |
| 36032108 | HLA-DP and DQ and DR (class II) typing panel - Blood or Tissue by Low resolution | LOINC | TRUE |  | 0.755 | 0 |
| 4245394 | HLA class I serotyping | SNOMED | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3011271 | Mesothelial cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.754 | 68,730 |
| 4338230 | HLA class II serotyping | SNOMED | TRUE |  | 0.754 | 0 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.754 | 0 |
| 3031371 | Myeloid cells/cells in Body fluid | LOINC | TRUE | % | 0.754 | 0 |
| 3029692 | CD61 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.753 | 0 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3034689 | CD3 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.752 | 0 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.750 | 28,000 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.750 | 754,790 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.750 | 0 |
| 3030283 | CD81 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.749 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.748 | 58,100 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 3029053 | CD9 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3030186 | CD42 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.744 | 2,440 |
| 3032340 | Malignant cells/Leukocytes in Blood | LOINC | TRUE | % | 0.743 | 0 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.742 | 4,215,980 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.740 | 1,470 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.736 | 8,706,620 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.736 | 4,420 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.735 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 14,030 |
| 3051343 | DXA Bone [Mass/Area] Bone density | LOINC | TRUE |  | 0.734 | 9,132,640 |
| 3028333 | Cardiolipin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.733 | 13,040 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.731 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.730 | 0 |
| 4195803 | Bone density scan | SNOMED | TRUE |  | 0.730 | 182,390 |
| 37174523 | DXA (dual energy x-ray photon absorptiometry) scan Z score | SNOMED | TRUE |  | 0.727 | 0 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.727 | 0 |
| 3050943 | Newborn hearing screening panel | LOINC | TRUE |  | 0.725 | 0 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.724 | 633,130 |
| 3050489 | Study report Skeletal system DXA | LOINC | TRUE |  | 0.723 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.722 | 4,920 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.721 | 31,820 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |
| 3048596 | Maternal screen clinical predictors panel | LOINC | TRUE |  | 0.720 | 0 |
| 4318967 | CT bone density | SNOMED | TRUE |  | 0.718 | 5,000 |
| 1091363 | DXA Spine [T-score] Bone density | LOINC | TRUE |  | 0.707 | 0 |
| 36305093 | Veterinary toxicology panel [Presence] - Specimen | LOINC | TRUE |  | 0.706 | 0 |
| 3965290 | Total score (0 to 7) | LOINC | TRUE |  | 0.704 | 0 |
| 1616370 | Osteoporosis Index of Risk panel | LOINC | TRUE |  | 0.700 | 0 |
| 4253036 | Toxicology substance measurement | SNOMED | TRUE |  | 0.698 | 0 |
| 1260049 | CD34 recipient derived/CD34 cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.697 | 0 |
| 3049581 | DXA Calcaneus [T-score] Bone density | LOINC | TRUE |  | 0.697 | 0 |
| 36204417 | DXA Lumbar spine [Z-score] Bone density | LOINC | TRUE |  | 0.697 | 0 |
| 1988459 | Total score NRS_2002 | LOINC | TRUE |  | 0.696 | 0 |
| 42527794 | Cancer pathology panel - Prostate cancer | LOINC | TRUE |  | 0.696 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.696 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.696 | 239,540 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.694 | 0 |
| 43533765 | Newborn hearing screen panel of Ear - left | LOINC | TRUE |  | 0.694 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.694 | 1,840 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.689 | 7,310 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.686 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.685 | 0 |
| 3966328 | TCRB gene and TCRG gene rearrangements in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.685 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 37175376 | Toxicology laboratory observable | SNOMED | TRUE |  | 0.684 | 0 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.683 | 0 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.682 | 0 |
| 36304971 | Veterinary toxicology quantitative panel - Unspecified specimen | LOINC | TRUE |  | 0.682 | 0 |
| 1988902 | Total score age adjusted | LOINC | TRUE |  | 0.679 | 0 |
| 1092115 | Hereditary thrombosis disorders multigene analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.678 | 0 |
| 3965814 | Lung cancer panel | LOINC | TRUE |  | 0.672 | 0 |
| 44816439 | Oncology (tissue of origin), microarray gene expression profiling of > 2000 genes, utilizing formalin-fixed paraffin-embedded tissue, algorithm reported as tissue similarity scores | CPT4 | TRUE |  | 0.671 | 0 |
| 646654 | Melanoma-associated antigen 4 panel - Tissue by Immune stain | LOINC | FALSE |  | 0.671 | 0 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.670 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.669 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.668 | 0 |
| 3024717 | Tumor marker Cancer | LOINC | TRUE |  | 0.665 | 1,150 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.664 | 5,740 |
| 37021251 | Total score ORT | LOINC | TRUE |  | 0.661 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.660 | 17,050 |
| 4233623 | Molecular genetic test | SNOMED | TRUE |  | 0.659 | 337,930 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.659 | 18,000 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.659 | 0 |
| 40769162 | HBA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.658 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.657 | 0 |
| 36674484 | Alcohol Use Disorders Identification Test for Primary Care score | SNOMED | TRUE |  | 0.657 | 0 |
| 645944 | Hereditary hemolytic anemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.656 | 0 |
| 647564 | Total score Reported.SARC-F | LOINC | FALSE |  | 0.656 | 0 |
| 3032866 | BBS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.652 | 3,480 |
| 46235747 | MBL2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.649 | 0 |
| 1259585 | Total score Hendrich II | LOINC | TRUE |  | 0.647 | 0 |
| 36684305 | Assessment score | SNOMED | TRUE |  | 0.644 | 0 |
| 1175343 | PESI Total score | LOINC | TRUE |  | 0.640 | 0 |
| 4091748 | PUVA test | SNOMED | TRUE |  | 0.584 | 0 |
| 44791396 | Diagnostic ultraviolet skin test | SNOMED | TRUE |  | 0.567 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2721 | -hdl/kol | % | % | 5342 | 3622 | 100% | name+unit+values | 0 | [21, 25, 28, 31, 34, 37, 40, 44, 49] |  | N[912] |  |  |  |  |  | Cholesterol.in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma |
| 2722 | -hdl/kol. | % | % | 6937 | 4436 | 100% | name+unit+values | 0 | [21, 25, 29, 32, 35, 38, 41, 46, 51] |  | N[1234] |  |  |  |  |  | Cholesterol.in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma |
| 2723 | -inrscov |  |  | 3062 | 2109 | 100% | name | 100 |  |  | N[46];A[6] | POS <1%, NEG 3% |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus and SARS-CoV-2 panel - Respiratory specimen by NAA with probe detection |
| 2724 | -ku72/86 |  |  | 1000 | 857 | 100% | name | 100 |  |  | A[13] | POS 2%, NEG 98% |  |  |  |  | Ku Ab [Presence] in Serum |
| 2725 | -mda5 |  |  | 874 | 765 | 100% | name | 100 |  |  |  |  |  |  |  |  | MDA5 Ab [Presence] in Serum |
| 2726 | -neuvola1 |  |  | 593 | 420 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal panel - Serum |
| 2727 | -nudt15 |  |  | 3128 | 3023 | 100% | name+values | 97.63 | [16, 16, 16, 16, 16, 16, 16, 16, 16] |  | N[1450] |  |  |  |  |  | NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 2728 | ab-o2-vol | % | % | 266987 | 26383 | 96% | name+unit+values | 0 | [11.7, 12.6, 13.3, 14, 14.8, 15.6, 16.4, 17.4, 18.8] | AF[18,23] AM[18,23] MF[18,23] MM[18,23] | N[29317];A[38823];L[170923];H[499] |  |  |  | Arterial blood |  | Oxygen content [Volume Fraction] in Arterial blood |
| 2729 | ab-o2-vol | vol% | vol% | 1492 | 427 | 1% | name+unit+values | 0 | [11.9, 13.1, 14.1, 15, 15.7, 16.5, 17.4, 18.4, 19.7] | AF[16,23] AM[16,23] | A[795] |  |  |  | Arterial blood |  | Oxygen content [Volume Fraction] in Arterial blood |
| 2730 | ab-o2-vol |  |  | 9286 | 1920 | 3% | name | 99.5 |  | AF[15,23] AM[15,23] | N[28];A[4867] |  |  |  | Arterial blood |  | Oxygen content [Volume Fraction] in Arterial blood |
| 2731 | audit |  |  | 826 | 730 | 67% | name+values | 4.12 | [0, 1, 1, 2, 3, 4, 4, 6, 8] |  | N[132] | BELOW <1% |  |  |  |  | Total score [AUDIT] |
| 2732 | b-auria10 |  |  | 1807 | 1774 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2733 | b-molbiol |  |  | 592 | 380 | 100% | name | 100 |  |  | N[30] |  |  |  | Blood |  | Molecular genetics study in Blood |
| 2734 | b-myrkkyv |  |  | 653 | 478 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Toxicology panel - Blood |
| 2735 | b-nrbc | /100leuk | /100leuk | 1164 | 349 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  |  |  |  | Blood |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 2736 | b-sopkoe |  |  | 707 | 293 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2737 | bioneuvola |  |  | 2832 | 2695 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2738 | bm-molbiol |  |  | 2435 | 1084 | 100% | name | 100 |  |  | N[151] |  |  |  | Bone marrow |  | Molecular genetics study in Bone marrow |
| 2739 | cu-vm | ml | ml | 2756 | 1051 | 77% | name+unit+values | 0.07 | [297, 375, 450, 524, 604, 682, 783, 909, 1100] |  | N[461] |  |  |  | Collected urine |  | Volume of Timed Urine |
| 2740 | cu-vm |  |  | 828 | 599 | 23% | name+values | 11.47 | [282, 375, 448, 517, 596, 673, 789, 938, 1165] |  | N[710] |  |  |  | Collected urine |  | Volume of Timed Urine |
| 2741 | du-vm | ml | ml | 866 | 478 | 92% | name+unit+values | 0 | [1036, 1280, 1530, 1739, 1930, 2161, 2399, 2690, 3031] |  | N[62] |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 2742 | e-luov-vr |  |  | 538 | 416 | 100% | name | 100 |  |  | N[197] |  |  |  | Erythrocyte | Staining | Erythrocytes [Presence] in Blood by Stain |
| 2743 | e-rdw(ko) | % | % | 509 | 414 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] |  | N[488];A[21] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 2744 | fl-fluor |  |  | 2060 | 1445 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation |
| 2745 | hdl/kol | % | % | 229219 | 49629 | 99% | name+unit+values | 0 | [21, 25, 28, 30, 33, 35, 38, 42, 47] |  | N[23298] |  |  |  |  |  | Cholesterol.in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma |
| 2746 | hdl/kol |  |  | 2193 | 2047 | 1% | name | 100 |  |  | N[7] |  |  |  |  |  | Cholesterol.in HDL/Cholesterol.total [Ratio] in Serum or Plasma |
| 2747 | hdl/kol. | % | % | 20997 | 15359 | 99% | name+unit+values | 0 | [23, 27, 30, 33, 36, 39, 42, 45, 50] |  |  |  |  |  |  |  | Cholesterol.in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma |
| 2748 | ku72/86 |  |  | 1514 | 1335 | 100% | name | 100 |  |  |  | POS <1%, NEG 90% |  |  |  |  | Ku Ab [Presence] in Serum |
| 2749 | li-muutsol |  |  | 944 | 819 | 70% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Cerebrospinal fluid |  | Other cells in Cerebral spinal fluid |
| 2750 | luusto-is | u/l | u/l | 1056 | 929 | 94% | name+unit+values | 0 | [25, 31, 37, 43, 49, 57, 66, 79, 105] | AF[,66] AM[,77] | A[294] |  |  |  |  | Isoenzymes | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2751 | mda5 |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  |  | MDA5 Ab [Presence] in Serum |
| 2752 | mers-cov |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | MERS coronavirus RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 2753 | muut,3-osa | % | % | 3042 | 2440 | 100% | name+unit+values | 0 | [3.4, 3.8, 4.2, 4.5, 4.8, 5.2, 5.6, 6.1, 7.1] | AF[2,17] AM[2,17] MF[2,17] | N[2976];L[6];H[21] |  |  |  |  |  | Mid cells/100 leukocytes in Blood |
| 2754 | neuvola1 |  |  | 12334 | 7694 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal panel - Serum |
| 2755 | neuvolanäy |  |  | 1938 | 1258 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal panel - Serum |
| 2756 | p-lupusak. |  |  | 6637 | 5093 | 100% | name | 100 |  |  | N[2639];A[27] | POS 8%, NEG 75% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Plasma |
| 2757 | pt-audio |  |  | 661 | 601 | 100% | name | 100 |  |  | N[60] |  |  |  | Patient |  | Audiometry panel |
| 2758 | pt-audio-1 |  |  | 1337 | 1181 | 98% | name | 97.31 |  |  |  |  |  |  | Patient |  | Audiometry panel |
| 2759 | pt-kudsop |  |  | 614 | 604 | 100% | name | 100 |  |  | N[442] |  |  |  | Patient |  | HLA typing panel |
| 2760 | pt-luustog |  |  | 1368 | 902 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Bone scan |
| 2761 | pt-luutih2 |  |  | 1701 | 1419 | 100% | name | 100 |  |  | N[201] |  |  |  | Patient |  | DXA Bone density panel |
| 2762 | pt-luutil2 |  |  | 1790 | 1495 | 100% | name | 100 |  |  | N[97] |  |  |  | Patient |  | DXA Bone density panel |
| 2763 | pt-uvb |  |  | 831 | 43 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Ultraviolet B phototherapy |
| 2764 | pujo |  |  | 649 | 625 | 80% | name+values | 81.51 | [0, 0.4, 0.49, 0.63, 0.81, 1, 1.4, 2.3, 4] | AF[,0.35] AM[,0.35] | N[14];A[104] | BELOW 82% |  |  |  |  | Mugwort (Artemisia vulgaris) IgE Ab [Units/volume] in Serum |
| 2765 | s-kuab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 1%, NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Ku Ab [Presence] in Serum |
| 2766 | s-kubico |  |  | 571 | 495 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2767 | s-kudosab |  |  | 1068 | 989 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Serum |  | Tissue Ab [Presence] in Serum |
| 2768 | s-mda5-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | MDA5 Ab [Presence] in Serum |
| 2769 | s-prlbio | mu/l | mu/l | 2635 | 1850 | 94% | name+unit+values | 0 | [126, 173, 214, 264, 328, 422, 544, 727, 1284] |  | N[617] |  |  |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma --post PEG |
| 2770 | s-pujospe | u/ml | u/ml | 646 | 624 | 67% | name+unit+values | 12.85 | [0.01, 0.02, 0.04, 0.1, 0.16, 0.29, 0.52, 1.06, 2.28] |  | A[136] |  |  |  | Serum |  | Mugwort (Artemisia vulgaris) IgE Ab [Units/volume] in Serum |
| 2771 | s-pähcome |  |  | 842 | 798 | 100% | name | 100 |  |  | N[455] |  |  |  | Serum |  | Nut allergen component IgE Ab panel - Serum |
| 2772 | s-ruocome | u/ml | u/ml | 803 | 764 | 71% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.08, 0.12, 0.2, 0.36, 1.26] |  | N[548];A[13];H[150] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2773 | s-ruokaer | u/ml | u/ml | 1309 | 1256 | 60% | name+unit+values | 0 | [0.03, 0.03, 0.04, 0.06, 0.08, 0.11, 0.17, 0.29, 0.69] | AF[,0.35] AM[0,0.35] MF[,0.35] MM[,0.35] | N[111];A[155];H[80] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2774 | s-ruokaer |  |  | 870 | 825 | 40% | name+values | 72.87 | [0.02, 0.03, 0.04, 0.07, 0.09, 0.14, 0.2, 0.42, 1.26] | AF[0,0.35] AM[0,0.35] MF[0,0.35] | N[35];A[17];H[47] | ABOVE 1%, BELOW 64% |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2775 | sy-muutsol | % | % | 994 | 701 | 31% | name+unit+values | 33.4 | [0, 0, 0, 1, 2, 3, 4, 7, 12] |  |  |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 2776 | sy-muutsol |  |  | 2247 | 1629 | 69% | name+values | 94.26 | [0, 0, 1, 1, 2, 3, 4, 7, 11] |  | N[10] |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 2777 | ts-tupa15 |  |  | 583 | 526 | 71% | name | 100 |  |  |  |  |  |  | Tissue |  | Tumor panel - Tissue |
| 2778 | u-huum-ct |  |  | 1657 | 230 | 100% | name | 100 |  |  |  |  |  |  | Urine | Confirmation, confirmatory test | Drugs of abuse panel - Urine by Confirmatory method |
| 2779 | u-huum-su |  |  | 1135 | 132 | 100% | name | 100 |  |  | N[381] |  |  |  | Urine |  | Drugs of abuse panel - Urine by Screen method |
| 2780 | u-huumoct |  |  | 1578 | 862 | 100% | name | 100 |  |  | N[761] |  |  |  | Urine |  | Drugs of abuse panel - Urine by Confirmatory method |
| 2781 | u-huumtof |  |  | 2561 | 691 | 100% | name | 100 |  |  | N[232] | NEG 23% |  |  | Urine |  | Drugs of abuse panel - Urine by Mass spectrometry |
| 2782 | u-liuskakokeet |  |  | 11368 | 6654 | 100% | name | 100 |  |  | N[8] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 2783 | u-muulier | e6/l | e6/l | 11538 | 4271 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.13, 0.14, 0.41] | AF[,1] AM[,1] | N[1277];A[850] |  |  |  | Urine |  | Casts.other [#/volume] in Urine |
| 2784 | u-muulier |  |  | 846 | 607 | 7% | name+values | 36.52 | [0, 0, 0, 0, 0, 0, 0, 0, 0.13] | AF[,1] AM[,1] | N[477];A[78] |  |  |  | Urine |  | Casts.other [#/volume] in Urine |
| 2785 | u-seulonta(liuskakoe) |  |  | 10775 | 4775 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 2786 | vb-o2-vol | % | % | 17383 | 5626 | 100% | name+unit+values | 0.01 | [7, 8.4, 9.3, 10.1, 10.8, 11.5, 12.4, 13.6, 15.7] | AF[13,18] AM[13,18] MM[13,18] | N[3442];A[252];L[12847];H[636] |  |  |  | Venous blood |  | Oxygen content [Volume Fraction] in Venous blood |
| 2787 | zb-o2-vol | % | % | 4877 | 736 | 80% | name+unit+values | 0 | [7.3, 8.3, 9, 9.6, 10.2, 10.9, 11.5, 12.4, 13.5] | AF[13,18] AM[13,18] | N[73];A[3771];L[80] |  |  |  | Central blood |  | Oxygen content [Volume Fraction] in Mixed venous blood |
| 2788 | zb-o2-vol |  |  | 1067 | 145 | 18% | name | 100 |  |  |  |  |  |  | Central blood |  | Oxygen content [Volume Fraction] in Mixed venous blood |

