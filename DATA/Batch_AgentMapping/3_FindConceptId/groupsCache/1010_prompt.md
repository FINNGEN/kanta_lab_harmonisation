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
Here is group 1010.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 1.000 | 3,403,090 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,062,850 |
| 3029306 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 85,140 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,062,860 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 3019464 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 87,190 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 143,900 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.970 | 49,040 |
| 3033203 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.968 | 2,067,450 |
| 3013702 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.964 | 3,226,740 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 3042462 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.954 | 0 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.954 | 404,140 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 3019240 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.951 | 63,360 |
| 3004529 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.950 | 194,680 |
| 3001977 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Mayers progressive stain | LOINC | TRUE |  | 0.945 | 0 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.944 | 0 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.940 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.938 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.937 | 1,320 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 554,860 |
| 3046856 | Respiratory syncytial virus Ag [Presence] in Nose | LOINC | TRUE |  | 0.934 | 13,490 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.933 | 0 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.933 | 84,960 |
| 46236091 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.932 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 529,850 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.931 | 0 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.931 | 1,340 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.931 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3032759 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.926 | 19,920 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.925 | 0 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.923 | 13,990 |
| 3028593 | House dust Hausstaub IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 15,420 |
| 3023376 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Harris regressive stain | LOINC | TRUE |  | 0.915 | 0 |
| 3021508 | Respiratory syncytial virus Ag [Presence] in Throat | LOINC | TRUE |  | 0.915 | 0 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.913 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 0 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.910 | 0 |
| 3033333 | House dust AP IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 4,990 |
| 3966585 | Oxygen/Gas total [Partial pressure] adjusted to patient's actual temperature in Arterial blood and Inhaled gas | LOINC | TRUE | mm[Hg] | 0.907 | 0 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 5,030 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 646314 | Respiratory syncytial virus Ag [Measurement] in Nasopharynx | LOINC | FALSE |  | 0.902 | 0 |
| 3029246 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.902 | 0 |
| 3023560 | House dust Greer IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 22,230 |
| 3053227 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.898 | 0 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.898 | 22,460 |
| 3052598 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.897 | 0 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 648025 | Respiratory syncytial virus Ag [Presence] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.895 | 0 |
| 3027791 | Respiratory syncytial virus Ag [Presence] in Nose by Immunofluorescence | LOINC | TRUE |  | 0.895 | 1,040 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.889 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.888 | 20,710 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.884 | 404,160 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 3019907 | Respiratory syncytial virus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.883 | 0 |
| 1617447 | pH of Central venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.882 | 0 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.879 | 0 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.879 | 67,960 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 8,420 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.869 | 2,658,390 |
| 3014146 | American house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 3036900 | European house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 10,340 |
| 3022785 | House dust Hollister Stier IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 20,030 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.866 | 8,120 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3030894 | Polymorphonuclear cells [#/volume] in Body fluid | LOINC | FALSE |  | 0.863 | 30,340 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.860 | 6,450 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.852 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 8,190 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 44786800 | Granulocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.844 | 186,000 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.842 | 109,040 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.842 | 28,650 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3032186 | pH of Venous cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.837 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 43055310 | Granulocytes/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.834 | 0 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.834 | 14,850 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.828 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 3964669 | Hr^s Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3965130 | Hr^B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.823 | 2,047,740 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.822 | 0 |
| 3005627 | Granulocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.821 | 56,710 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.821 | 7,430 |
| 42869453 | Granulocytes/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.821 | 1,800 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.820 | 25,690 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3003351 | S Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 2,280 |
| 3015292 | Granulocytes [Presence] in Synovial fluid by Wright stain | LOINC | TRUE |  | 0.818 | 0 |
| 3013427 | Granulocytes [Presence] in Body fluid by Wright stain | LOINC | TRUE |  | 0.816 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.816 | 11,070 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.816 | 12,370 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.815 | 31,430 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.813 | 0 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.813 | 0 |
| 3026986 | P1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.809 | 2,420 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.807 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.806 | 1,537,530 |
| 3041247 | Bx Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.805 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.805 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 3,062,840 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.802 | 680,130 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.801 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.799 | 682,320 |
| 3965553 | Epidermal Allergen Mix (Dog dander+Cat epithelium+Horse dander) Ab.IgE panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 42869455 | Granulocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.796 | 1,400 |
| 40764019 | European house dust mite IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.794 | 0 |
| 44813793 | Dust mix specific IgE antibody measurement | SNOMED | TRUE |  | 0.789 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.788 | 3,876,790 |
| 3022879 | Dust Allergen Mix A (Cockroach+American house dust mite+European house dust mite+House dust Greer) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.785 | 0 |
| 4016516 | Russell viper venom time | SNOMED | TRUE |  | 0.784 | 85,240 |
| 3011800 | Dust Allergen Mix 2 (Cockroach+American house dust mite+European house dust mite+House dust Hollister Stier) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.781 | 9,190 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.780 | 0 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.779 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.779 | 28,990,570 |
| 3049451 | pH of Cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.777 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.759 | 0 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 0.754 | 2,714,570 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.754 | 409,190 |
| 4289228 | Dilute Russell viper venom time | SNOMED | TRUE |  | 0.728 | 1,406,830 |
| 46235717 | Delta dRVVT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.705 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.666 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.657 | 0 |
| 3011893 | Reptilase time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.655 | 0 |
| 36770446 | Parathyroid glands | Cancer Modifier | TRUE |  | 0.653 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.653 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.648 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 42528945 | Clot formation lag time in Platelet poor plasma | LOINC | TRUE | min | 0.641 | 0 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |
| 36769158 | Parathyroid Lymph Nodes | Cancer Modifier | TRUE |  | 0.627 | 0 |
| 36769832 | Right superior Parathyroid Lymph Nodes | Cancer Modifier | TRUE |  | 0.625 | 0 |
| 3039247 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --2 hours pre XXX challenge | LOINC | TRUE | s | 0.625 | 0 |
| 4306273 | Dilute Russell viper venom ratio measurement | SNOMED | TRUE |  | 0.623 | 0 |
| 42528941 | Spontaneous clot formation [Time] in Platelet poor plasma | LOINC | TRUE | min | 0.622 | 0 |
| 3035969 | Recalcification time in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.621 | 1,840 |
| 36768980 | Right inferior Parathyroid Lymph Nodes | Cancer Modifier | TRUE |  | 0.603 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 353 | -psa-v/t | % | % | 217 | 105 | 33% | name+unit+values | 0 | [11, 14, 16, 18, 20, 23, 25, 28, 34] |  | A[48] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 354 | -psa-v/t |  |  | 435 | 208 | 67% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 355 | -psvs |  |  | 161 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 356 | -punavs2 |  |  | 348 | 149 | 100% | name | 100 |  |  |  |  |  |  |  |  | Red blood cell Ab [Presence] in Serum or Plasma |
| 357 | ab-pco2(t) | kpa | kpa | 5147 | 1547 | 98% | name+unit+values | 0 | [3.8, 4.2, 4.53, 4.8, 5, 5.3, 5.6, 6.1, 7.1] | AF[4.5,6] AM[4.5,6] | A[2480] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 358 | ab-pco2(t) |  |  | 127 | 103 | 2% | name | 70.08 |  | AF[4.5,6] AM[4.5,6] | A[25] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 359 | ab-po2(t) | kpa | kpa | 5149 | 1547 | 98% | name+unit+values | 0 | [7.6, 8.6, 9.3, 9.9, 10.5, 11.2, 12, 13.1, 15.1] | AF[11,14.4] AM[11,14.4] | A[3499] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 360 | ab-po2(t) |  |  | 123 | 100 | 2% | name | 69.92 |  | AF[11,14.4] AM[11,14.4] | A[34] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood |
| 361 | np-päivrsv |  |  | 131 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus Ag [Presence] in Nasopharynx |
| 362 | p-la2 | s | s | 498 | 404 | 26% | name+unit+values | 0 | [32, 34, 35, 37, 39, 41, 43, 47, 54] |  |  |  |  |  | Plasma |  | Russell viper venom time.confirm [Time] in Platelet poor plasma |
| 363 | p-la2 |  |  | 1421 | 1205 | 74% | name | 99.44 |  |  | N[31] |  |  |  | Plasma |  | Russell viper venom time.confirm [Time] in Platelet poor plasma |
| 364 | p-psa-i | % | % | 188 | 101 | 28% | name+unit+values | 0 | [8.7, 11.5, 14, 15.5, 18.2, 19.6, 22.2, 24.4, 28.4] | AM[10,100] | A[25] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 365 | p-psa-i |  |  | 486 | 275 | 72% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 366 | p-psagen | ug/l | ug/l | 1121 | 368 | 72% | name+unit+values | 0 | [0.013, 0.03, 0.053, 0.088, 0.15, 0.25, 0.425, 1, 4.1] |  | N[35];A[9] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 367 | p-psagen |  |  | 443 | 143 | 28% | name | 100 |  |  | N[15] | BELOW 100% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 368 | p-psamob | ug/l | ug/l | 575 | 171 | 67% | name+unit+values | 0 | [0.05, 0.08, 0.12, 0.19, 0.27, 0.42, 0.86, 2.1, 5.84] |  | A[57] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 369 | p-psamob |  |  | 287 | 81 | 33% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 370 | ph(akt) | ph | ph | 16095 | 6589 | 98% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  | N[776] |  |  |  |  |  | pH of Blood |
| 371 | ph(akt) |  |  | 402 | 273 | 2% | name | 95.52 |  |  |  |  |  |  |  |  | pH of Blood |
| 372 | phadiatop | u/ml | u/ml | 369 | 360 | 17% | name+unit+values | 0 | [0.45, 0.67, 1.1, 1.6, 2.8, 5.4, 7.4, 13, 28] |  |  |  |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 373 | phadiatop |  |  | 1814 | 1701 | 83% | name+values | 80.71 | [0.5, 0.82, 1.2, 2, 3.6, 6.2, 10, 18, 35] | AF[,0.35] AM[,0.35] MF[,0.35] | N[7];A[360] | ABOVE <1%, BELOW 79% |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 374 | phakt. | ph | ph | 142 | 76 | 100% | name+unit+values | 0 | [7.35, 7.37, 7.38, 7.39, 7.4, 7.4, 7.42, 7.43, 7.44] |  |  |  |  |  |  |  | pH of Blood |
| 375 | polynuk | osuus | osuus | 181 | 148 | 73% | name+unit+values | 0 | [0.03, 0.05, 0.09, 0.14, 0.17, 0.25, 0.43, 0.63, 0.82] |  |  |  |  |  |  |  | Polymorphonuclear cells/Leukocytes in Body fluid |
| 376 | pt-papanes |  |  | 480 | 361 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 377 | pt-paratyg |  |  | 217 | 212 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Parathyroid Gland Views |
| 378 | pt-pha-avs |  |  | 122 | 111 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 379 | pt-polambl |  |  | 350 | 341 | 100% | name | 100 |  |  | N[9] |  |  |  | Patient |  | Polysomnography panel |
| 380 | pöly-er |  |  | 123 | 108 | 100% | name | 100 |  |  |  |  |  |  |  |  | Dust allergen IgE Ab panel - Serum |
| 381 | s-psa/oma | ug/l | ug/l | 183 | 100 | 100% | name+unit+values | 0 | [0.2, 0.5, 0.7, 1.2, 1.6, 2.1, 2.8, 4.7, 8.5] | AM[0,6.5] | N[148];H[35] |  |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 382 | s-psav/t | % | % | 1118 | 373 | 90% | name+unit+values | 0.09 | [9, 12, 14, 16, 19, 22, 25, 29, 36] | AM[15,] | N[13];A[322];L[10] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 383 | s-psav/t |  |  | 129 | 99 | 10% | name | 100 |  | AM[15,] | N[42];A[22] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 384 | s-pöly-s | u/ml | u/ml | 165 | 144 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.07, 0.1, 0.28, 1.04, 9.36] |  | A[48] |  |  |  | Serum | Stimulation, stimulated | House dust IgE Ab [Units/volume] in Serum |
| 385 | s-pölyryh | u/ml | u/ml | 228 | 225 | 64% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.07, 0.12, 0.36, 1.24, 3.44, 10] | AF[,0.35] AM[,0.35] | A[48];H[44] |  |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 386 | s-pölyryh |  |  | 129 | 128 | 36% | name+values | 38.76 | [0.02, 0.03, 0.05, 0.06, 0.11, 0.25, 0.78, 4.02, 21.2] | AF[0,0.35] | A[16];H[14] | BELOW 35% |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 387 | s-pölyt | u/ml | u/ml | 223 | 223 | 45% | name+unit+values | 0 | [0.14, 0.21, 0.42, 0.87, 1.5, 2.5, 4.49, 10, 17.1] |  | N[20];A[36];H[124] |  |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 388 | s-pölyt |  |  | 272 | 254 | 55% | name | 100 |  |  | N[91] | BELOW 93% |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 389 | sao2 | % | % | 159 | 150 | 6% | name+unit+values | 0 | [94, 96, 96, 97, 97, 98, 98, 99, 99] |  |  |  |  |  |  |  | Oxygen saturation in Arterial blood |
| 390 | sao2 |  |  | 2620 | 1574 | 94% | name+values | 22.82 | [94, 95, 96, 97, 98, 98, 98, 98, 99] |  |  |  |  |  |  |  | Oxygen saturation in Arterial blood |
| 391 | sy-polymor | osuus | osuus | 274 | 188 | 77% | name+unit+values | 0 | [0.14, 0.35, 0.48, 0.62, 0.72, 0.8, 0.87, 0.91, 0.94] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/Leukocytes in Synovial fluid |
| 392 | ts-pad2 |  |  | 137 | 128 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by H&E stain |
| 393 | zb-pco2(t) | kpa | kpa | 157 | 17 | 100% | name+unit | 0 |  |  |  |  |  |  | Central blood |  | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood |
| 394 | zb-ph(t) |  |  | 158 | 17 | 100% | name | 0.63 |  |  | A[30] |  |  |  | Central blood |  | pH adjusted to patient's actual temperature of Mixed venous blood |
| 395 | zb-po2(t) | kpa | kpa | 157 | 17 | 100% | name+unit | 0 |  |  | A[124] |  |  |  | Central blood |  | Oxygen [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood |

