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
Here is group 132.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 1.000 | 43,000 |
| 42869527 | Mitogen stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 332,780 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 1.000 | 1,136,100 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.963 | 361,155,380 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.953 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.943 | 0 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.940 | 46,710 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.933 | 6,430 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 1,001,130 |
| 42869529 | Mitogen stimulated gamma interferon [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.919 | 432,200 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.914 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 170,440 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.903 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 66,300 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.900 | 2,530 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.899 | 2,850 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.896 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.895 | 1,963,280 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3018543 | Iron.microscopic observation [Identifier] in Bone marrow by Potassium ferrocyanide stain | LOINC | TRUE |  | 0.894 | 13,090 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.893 | 0 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.893 | 0 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 686,690 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.890 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.888 | 0 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 332,100 |
| 40764144 | Human papilloma virus 53 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.883 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.881 | 2,280,550 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 3018042 | Microscopic observation [Identifier] in Specimen by Wright Giemsa stain | LOINC | TRUE |  | 0.879 | 0 |
| 3011030 | Human papilloma virus rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 6,100 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.878 | 2,881,070 |
| 37019579 | Human papilloma virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.875 | 926,070 |
| 3031677 | Microscopic observation [Identifier] in Bronchial specimen by Cyto stain | LOINC | TRUE |  | 0.874 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.873 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.871 | 1,258,310 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.869 | 989,750 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.867 | 9,850 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 935,450 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.864 | 282,360 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.860 | 754,360 |
| 1092385 | Gamma interferon background [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 21493420 | Microscopic observation [Identifier] in Bone marrow by Acetate esterase stain | LOINC | TRUE |  | 0.857 | 0 |
| 42869531 | Gamma interferon background [Units/volume] in Blood by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 698,980 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.852 | 0 |
| 3027661 | Interferon gamma [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.847 | 3,960 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 45,150 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.842 | 0 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.841 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.838 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.835 | 18,125,380 |
| 40761178 | Urinalysis complete W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.829 | 1,649,240 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.820 | 1,440 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.817 | 3,119,440 |
| 44786923 | Mitogen stimulated gamma interferon positive control spot count [#] in Blood | LOINC | TRUE | 1 | 0.815 | 92,600 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.813 | 11,134,140 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.811 | 2,371,690 |
| 42528654 | Gamma interferon.negative control [Units/volume] in Blood | LOINC | TRUE | 1 | 0.811 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.810 | 652,380 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.810 | 0 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.807 | 7,670 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.802 | 225,450 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.798 | 4,080 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.798 | 83,690 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.797 | 39,847,170 |
| 1092282 | Methadone Confirmatory panel - Urine | LOINC | TRUE |  | 0.795 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.791 | 613,875,770 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.791 | 71,900 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.787 | 17,050 |
| 1259758 | HLA-B gene.g.31431780T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 1091832 | Egg Comprehensive IgE Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 3042009 | Drugs identified in Urine by Confirmatory method | LOINC | TRUE |  | 0.784 | 340,180 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 36660223 | HLA-DQA1 and HLA-DQB1 typing panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.779 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.778 | 0 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.778 | 34,740 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 40761809 | Adulterants panel - Urine | LOINC | TRUE |  | 0.775 | 0 |
| 1988866 | Antipsychotics drug panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.775 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.774 | 76,920 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.773 | 1,890 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.773 | 5,030 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.772 | 1,998,680 |
| 40760409 | HLA-A [Type] by High resolution | LOINC | TRUE |  | 0.772 | 3,250 |
| 3003823 | Parathyrin.intact and Calcium panel - Serum or Plasma | LOINC | TRUE |  | 0.770 | 23,980 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.770 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 44,370 |
| 36303490 | Coccidioides immitis IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 36660136 | Multiplex allergen panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 1259859 | Cat epithelium IgE panel - Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.766 | 59,584,140 |
| 3042517 | Benzodiazepines panel - Urine | LOINC | TRUE |  | 0.764 | 1,470 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.763 | 3,700 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.762 | 267,200 |
| 3043232 | HLA-B SBT [Type] by High resolution | LOINC | TRUE |  | 0.761 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.761 | 2,770 |
| 3040711 | Drugs identified in Urine | LOINC | TRUE |  | 0.760 | 700,180 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.760 | 11,590 |
| 3040316 | HLA-DRB1 SBT [Type] in Specimen by High resolution | LOINC | TRUE |  | 0.759 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.758 | 13,290 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.758 | 0 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.758 | 8,070 |
| 1470037 | Subepithelial autoimmune blistering disease panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 40760410 | HLA-B [Type] by High resolution | LOINC | TRUE |  | 0.758 | 4,580 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.758 | 15,180,960 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.756 | 2,670 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.754 | 0 |
| 36031370 | Dermatology autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.754 | 0 |
| 3046192 | HLA-DRB1 SBT [Type] by High resolution | LOINC | TRUE |  | 0.754 | 0 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.754 | 0 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.753 | 6,330 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 0.753 | 0 |
| 1616954 | Amphetamines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.752 | 0 |
| 4020714 | Drug, confirmation assay | SNOMED | TRUE |  | 0.752 | 1,600,860 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.752 | 655,680 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.752 | 275,740 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.751 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.751 | 0 |
| 43054946 | Parathyrin.intact intraoperative panel - Serum or Plasma | LOINC | TRUE |  | 0.751 | 13,940 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 3046063 | HLA-A SBT [Type] by High resolution | LOINC | TRUE |  | 0.749 | 0 |
| 40761143 | HLA-B SBT [Type] in Bone marrow by High resolution | LOINC | TRUE |  | 0.748 | 0 |
| 46235198 | Antipsychotics drug panel - Urine by Screen method | LOINC | TRUE |  | 0.748 | 0 |
| 4097590 | Human leukocyte antigen DRB1 genotype determination | SNOMED | TRUE |  | 0.746 | 0 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.746 | 3,640 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.746 | 0 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.745 | 1,660 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.745 | 237,200 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.745 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.745 | 0 |
| 3025311 | HLA-B [Type] | LOINC | TRUE |  | 0.744 | 35,120 |
| 1988185 | Stimulants drug panel - Urine by Screen method | LOINC | TRUE |  | 0.743 | 0 |
| 40760412 | HLA-DRB1 [Type] by High resolution | LOINC | TRUE |  | 0.743 | 3,250 |
| 40760413 | HLA-DRB3 [Type] by High resolution | LOINC | TRUE |  | 0.743 | 3,250 |
| 4095326 | Human leukocyte antigen DRB3 genotype determination | SNOMED | TRUE |  | 0.743 | 0 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.742 | 0 |
| 3007245 | HLA-A+B [Type] | LOINC | TRUE |  | 0.741 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.739 | 0 |
| 40760417 | HLA-DRB1 [Type] | LOINC | TRUE |  | 0.735 | 12,440 |
| 46236982 | HLA-A [Type] by Low resolution | LOINC | TRUE |  | 0.734 | 11,720 |
| 40767137 | KIR gene allele 3DL1 [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.734 | 0 |
| 3040541 | Urinalysis other formed elements panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.733 | 0 |
| 3043464 | HLA-A2 SBT [Type] by High resolution | LOINC | TRUE |  | 0.733 | 0 |
| 4236973 | HLA-A serotyping | SNOMED | TRUE |  | 0.732 | 0 |
| 46236302 | HLA-C [Type] by High resolution typing | LOINC | TRUE |  | 0.732 | 3,220 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.731 | 2,795,540 |
| 40765090 | Chromosome analysis panel - Blood from Fetus by G-banded | LOINC | TRUE |  | 0.730 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.730 | 0 |
| 3047015 | HLA-C SBT [Type] by High resolution | LOINC | TRUE |  | 0.730 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.728 | 0 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.728 | 0 |
| 1092152 | HBG1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.727 | 0 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.727 | 0 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.727 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.723 | 0 |
| 36032057 | Opioids panel - Urine by Screen method | LOINC | TRUE |  | 0.723 | 0 |
| 4211232 | Semen analysis, motility and count | SNOMED | TRUE |  | 0.720 | 113,630 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.719 | 0 |
| 3043937 | Drugs identified in Specimen by Confirmatory method | LOINC | TRUE |  | 0.714 | 1,700 |
| 4043595 | Semen examination - general | SNOMED | TRUE |  | 0.709 | 232,050 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.694 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.686 | 0 |
| 40768795 | Lymph node Pathology biopsy report | LOINC | TRUE |  | 0.679 | 0 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.670 | 716,020 |
| 1617658 | Protocol used for examination of sentinel lymph nodes | LOINC | TRUE |  | 0.653 | 0 |
| 37019862 | Sentinel lymph nodes with metastasis [#] in Cancer specimen | LOINC | TRUE | 1 | 0.648 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.643 | 10,175,810 |
| 36203178 | Sentinel lymph nodes examined [#] in Cancer specimen by Light microscopy | LOINC | TRUE | 1 | 0.639 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.636 | 0 |
| 3039150 | Biopsy [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.636 | 76,070 |
| 36768184 | Sentinel Lymph Nodes | Cancer Modifier | TRUE |  | 0.631 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.624 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5769 | -syto |  |  | 5695 | 4049 | 100% | name | 100 |  |  | N[356];A[16];AA[838] |  | -Irtosolututkimus, muu |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 5770 | b-erybla,osatutkimus(19978b-erybla) | e9/l | e9/l | 1577 | 976 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5771 | b-erybla,osatutkimus(b-erybla) | e9/l | e9/l | 3732 | 1897 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5772 | b-hlaad |  |  | 1527 | 1502 | 96% | name | 100 |  |  | N[358] |  | B -HLA-A, DNA-tutkimus |  | Blood |  | HLA-A [Type] in Blood by Molecular genetics method |
| 5773 | b-hlabd |  |  | 1638 | 1537 | 96% | name | 100 |  |  | N[369] |  | B -HLA-B, DNA-tutkimus |  | Blood |  | HLA-B [Type] in Blood by Molecular genetics method |
| 5774 | b-hladrbd |  |  | 1486 | 1463 | 96% | name | 100 |  |  | N[346] |  | B -HLA-DRB, DNA-tutkimus |  | Blood |  | HLA-DRB [Type] in Blood by Molecular genetics method |
| 5775 | b-kromhem |  |  | 664 | 599 | 100% | name | 100 |  |  | N[35] |  | B -Kromosomitutkimus, hematologinen |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 5776 | b-kromos |  |  | 1994 | 1944 | 97% | name | 100 |  |  | N[398] |  | B -Kromosomitutkimus |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 5777 | b-mito,osatutkimus |  |  | 606 | 557 | 100% | name | 100 |  |  | N[29] |  |  |  | Blood |  | Mitogen stimulated gamma interferon [Units/volume] in Blood |
| 5778 | b-nil,osatutkimus |  |  | 649 | 595 | 100% | name | 100 |  |  | N[29] |  |  |  | Blood |  | Unstimulated gamma interferon [Units/volume] in Blood |
| 5779 | b-nipttri |  |  | 2476 | 2222 | 96% | name | 100 |  |  | N[399] |  | B -Sikiön trisomiatutkimus äidin verinäytteestä |  | Blood |  | Fetal trisomy panel - Maternal blood |
| 5780 | b-pvk+t,osatutkimus |  |  | 1055 | 309 | 100% | name | 100 |  |  | N[1055] |  |  |  | Blood |  | CBC panel - Blood |
| 5781 | b-pvk+t,osatutkimus2474 |  |  | 632 | 183 | 100% | name | 100 |  |  | N[632] |  |  |  | Blood |  | CBC panel - Blood |
| 5782 | b-tb1,osatutkimus |  |  | 646 | 593 | 100% | name | 100 |  |  | N[143] | BELOW 48% |  |  | Blood |  | Mycobacterium tuberculosis TB1 stimulated gamma interferon [Units/volume] in Blood |
| 5783 | b-tb2,osatutkimus |  |  | 648 | 595 | 100% | name | 100 |  |  | N[143] | BELOW 48% |  |  | Blood |  | Mycobacterium tuberculosis TB2 stimulated gamma interferon [Units/volume] in Blood |
| 5784 | bm-kromos |  |  | 4235 | 3554 | 99% | name | 100 |  |  | N[839];A[34] |  | Bm-Kromosomitutkimus |  | Bone marrow |  | Chromosome analysis [Interpretation] in Bone marrow |
| 5785 | bm-mggfe | form | form | 660 | 470 | 5% | name+unit | 100 |  |  |  |  | Bm-Luuydintutkimus, MGG- ja rautavärjäys |  | Bone marrow |  | Microscopic observation [Identifier] in Bone marrow by May-Grunwald-Giemsa and Iron stain |
| 5786 | bm-mggfe |  |  | 12278 | 7151 | 95% | name | 100 |  |  | N[2124];A[106] |  | Bm-Luuydintutkimus, MGG- ja rautavärjäys |  | Bone marrow |  | Microscopic observation [Identifier] in Bone marrow by May-Grunwald-Giemsa and Iron stain |
| 5787 | e-rdw,osatutkimus(19976e-rdw) | % | % | 1578 | 976 | 100% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 14] | AF[0,15] AM[0,14] | N[1478];A[100] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 5788 | e-rdw,osatutkimus(e-rdw) | % | % | 3731 | 1897 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] | AF[0,15] AM[0,14] | N[3515];A[216] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 5789 | hpvaptimapanther,apututkimustulostensiirtoon |  |  | 649 | 447 | 100% | name | 100 |  |  |  | POS 37%, NEG 63% |  |  |  |  | Human papillomavirus high risk [Presence] in Specimen by NAA with probe detection |
| 5790 | huume-jalääkeainetutkimus,laaja,varmistus |  |  | 749 | 181 | 100% | name | 100 |  |  | N[36] | NEG 3% |  |  |  |  | Drugs and medications confirmation panel |
| 5791 | keliakiaperustutkimuspaketti |  |  | 2590 | 2548 | 100% | name | 100 |  |  | N[1278] |  |  |  |  |  | Celiac disease panel - Serum or Plasma |
| 5792 | kilpirauhasentutkimuspaketti |  |  | 9919 | 7371 | 100% | name | 100 |  |  | N[4933] |  |  |  |  |  | Thyroid function panel - Serum or Plasma |
| 5793 | laajatutkimuspaketti,mies |  |  | 5536 | 3990 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5794 | laajatutkimuspaketti,nainen |  |  | 2800 | 2293 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5795 | ln-padsent |  |  | 3157 | 2991 | 100% | name | 100 |  |  | N[151];A[61];AA[75] |  | Ln-Vartijaimusolmuketutkimus (sentinel node) |  | Lymph node |  | Pathology study [Interpretation] in Sentinel lymph node |
| 5796 | p-krea,osatutki4600 | umol/l | umol/l | 589 | 161 | 98% | name+unit+values | 0 | [54, 62, 70, 77, 87, 98, 111, 127, 157] | AF[50,90] AM[60,100] | N[296];A[293] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 5797 | p-krea,osatutkimus | umol/l | umol/l | 914 | 283 | 99% | name+unit+values | 0 | [58, 64, 69, 73, 80, 87, 96, 107, 135] | AF[50,90] AM[60,100] | N[576];A[338] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 5798 | perusteellinentutkimuspaketti |  |  | 2925 | 2457 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5799 | perustutkimus,esitiedot |  |  | 7384 | 4810 | 100% | name | 100 |  |  | N[982] |  |  |  |  |  |  |
| 5800 | perustutkimus,esitiedot(u-tutkesi) |  |  | 655 | 486 | 100% | name | 100 |  |  | N[655] |  |  |  |  |  |  |
| 5801 | pt-sper-1 |  |  | 766 | 664 | 99% | name | 98.83 |  |  | N[60];A[15] | POS 4%, NEG 21% | Pt-Siemennestetutkimus, suppea |  | Patient |  | Semen analysis panel - Semen |
| 5802 | pt-sper-2 |  |  | 516 | 435 | 93% | name | 100 |  |  | N[28] |  | Pt-Siemennestetutkimus, laaja |  | Patient |  | Semen analysis panel - Semen |
| 5803 | pt-sper-3 |  |  | 745 | 645 | 100% | name | 100 |  |  |  |  | Pt-Siemennestetutkimus, laaja lisätutkimuksin |  | Patient |  | Semen analysis panel - Semen |
| 5804 | syto |  |  | 1107 | 814 | 100% | name | 100 |  |  |  |  |  | -Irtosolututkimus, muu; Peritoneaalinesteen irtosolututkimus; Bronkuseritteen irtosolututkimus; Likvorin irtosolututkimus; Mahalaukun irtosolututkimus; Nenän irtosolututkimus; Pleuranesteen irtosolututkimus; Rintarauhaseritteen irtosolututkimus; Virtsan irtosolututkimus; Ysköksen irtosolututkimus; Kohdun irtosolututkimus; Irtosolututkimus, nivelneste; Irtosolututkimus, poskiontelo; Irtosolututkimus, silmän sidekalvo |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 5805 | ts-kromhem |  |  | 895 | 734 | 100% | name | 100 |  |  | N[17] |  | Ts-Kromosomitutkimus, hematologinen |  | Tissue |  | Chromosome analysis [Interpretation] in Tissue |
| 5806 | u-huumlct |  |  | 17848 | 4927 | 100% | name | 100 |  |  | N[8151] | POS <1%, NEG 5% | U -Huume- ja lääkeainetutkimus, laaja, varmistus |  | Urine |  | Drugs and medications confirmation panel - Urine |
| 5807 | u-laajahuume-jalääkeainetutkimus |  |  | 709 | 90 | 100% | name | 100 |  |  |  | NEG 4% |  |  | Urine |  | Drugs and medications panel - Urine |
| 5808 | u-laajahuume-jalääkeainetutkimus,semikvantitatiivinen |  |  | 771 | 157 | 100% | name | 100 |  |  |  | NEG 12% |  |  | Urine |  | Drugs and medications semiquantitative panel - Urine |
| 5809 | u-tutk-1 |  |  | 10761 | 4570 | 100% | name+values | 93.26 | [0, 0, 1, 2, 5, 5, 5, 6, 7] |  | N[768];A[87] | POS 3%, NEG 3% | U -Virtsatutkimus 1 |  | Urine |  | Urinalysis panel - Urine |
| 5810 | u-tutk-2 |  |  | 2373 | 1480 | 100% | name | 100 |  |  | N[53] |  | U -Virtsatutkimus 2 |  | Urine |  | Urinalysis complete panel - Urine |

