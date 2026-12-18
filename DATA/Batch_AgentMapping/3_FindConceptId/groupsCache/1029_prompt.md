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
Here is group 1029.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 2,932,900 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 1,185,480 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,690 |
| 3040926 | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 4,810 |
| 40763480 | Human metapneumovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,830 |
| 3052347 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.974 | 0 |
| 3024614 | Yersinia enterocolitica O:3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.973 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.972 | 10,630 |
| 3028504 | Yersinia enterocolitica O:9 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.966 | 0 |
| 3013924 | Clostridium tetani IgG Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3033701 | Yersinia sp IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.965 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.964 | 48,290 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.963 | 88,370 |
| 3052065 | Yersinia sp IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.962 | 0 |
| 3045439 | Clostridium tetani toxoid Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 22,900 |
| 3011736 | Yersinia pseudotuberculosis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3018786 | Clostridium tetani toxoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 9,740 |
| 3034960 | Yersinia sp IgA Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.959 | 1,320 |
| 3023849 | Yersinia enterocolitica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.959 | 0 |
| 3051042 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool | LOINC | TRUE |  | 0.954 | 0 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 214,350 |
| 1988317 | Clostridium tetani toxoid IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.953 | 0 |
| 3040617 | Yersinia pseudotuberculosis 2 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.952 | 0 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.951 | 1,465,220 |
| 3040944 | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.947 | 0 |
| 3038981 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.945 | 0 |
| 3039183 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 39,120 |
| 3052636 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.940 | 0 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 69,620 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 250,340 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 2,520,530 |
| 3051730 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.935 | 4,190 |
| 3039848 | Human metapneumovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.934 | 5,330 |
| 40766189 | Gliadin peptide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 32,790 |
| 3034959 | Clostridium tetani toxoid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 4,640 |
| 3035630 | Yersinia enterocolitica O:3 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.930 | 75,470 |
| 40761864 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 3042033 | Yersinia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 0 |
| 3038714 | Yersinia pseudotuberculosis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.925 | 0 |
| 3012866 | Yersinia enterocolitica O:9 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.922 | 0 |
| 3004484 | Streptococcus pneumoniae Ag [Presence] in Sputum | LOINC | TRUE |  | 0.920 | 0 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.920 | 72,770 |
| 3005709 | Yersinia enterocolitica O:5 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 3053225 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.919 | 5,600 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 3009873 | Streptococcus pneumoniae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.917 | 4,590 |
| 3965091 | Gliadin peptide IgA+IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3041998 | Yersinia enterocolitica Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.916 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.916 | 19,828,660 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.915 | 17,890 |
| 40766183 | Gliadin peptide IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 39,580 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.912 | 0 |
| 3051390 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.912 | 0 |
| 3006433 | Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.910 | 75,450 |
| 44786800 | Granulocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.909 | 186,000 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 68,730 |
| 37021263 | Human metapneumovirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.907 | 8,710 |
| 3011363 | Streptococcus pneumoniae Ag [Presence] in Urine | LOINC | TRUE |  | 0.907 | 153,240 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.907 | 27,380 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.906 | 1,444,220 |
| 3040606 | Yersinia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 0 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.905 | 26,001,190 |
| 3027124 | Yersinia enterocolitica O:8 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.905 | 0 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 54,340 |
| 3004762 | Giardia lamblia Ag [Presence] in Stool | LOINC | TRUE |  | 0.904 | 75,500 |
| 3014008 | Giardia sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.902 | 64,840 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.902 | 78,960 |
| 646518 | Clostridium tetani toxoid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 3015683 | Streptococcus pneumoniae Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.901 | 0 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 3049481 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 3038784 | Granulocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.899 | 5,830 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 37021514 | Human metapneumovirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.898 | 3,370,090 |
| 3030862 | Granulocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.898 | 0 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.897 | 40,790 |
| 3041488 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.896 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3030872 | Granulocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.893 | 2,800 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 10,280 |
| 40771531 | Immature granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.890 | 1,560 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.890 | 79,580 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.889 | 3,570 |
| 42868500 | Enterovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.888 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.887 | 76,162,200 |
| 3048570 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 648510 | Giardia lamblia+Cryptosporidium sp Ag [Measurement] in Stool | LOINC | FALSE |  | 0.881 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 87,540 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.878 | 2,990 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 278,180,760 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.877 | 0 |
| 3049540 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum --2nd specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 36305650 | Human metapneumovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 44786799 | Granulocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.875 | 2,320 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.875 | 0 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 330,480 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.874 | 102,610 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.874 | 0 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 53,320 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.872 | 6,520 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 3041202 | Yersinia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.869 | 0 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.869 | 19,520 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.867 | 28,640 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 3036523 | Granulocytes/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.865 | 0 |
| 1616497 | Yersinia outer protein N Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.864 | 0 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.864 | 5,250 |
| 3014286 | Streptococcus pneumoniae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.864 | 5,680 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 3,894,180 |
| 3042341 | Yersinia pseudotuberculosis Ab [Presence] in Serum | LOINC | TRUE |  | 0.863 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 282,512,310 |
| 1616919 | Yersinia outer protein P Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.861 | 0 |
| 3009794 | Granulocytes [Presence] in Peritoneal fluid by Wright stain | LOINC | TRUE |  | 0.860 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.860 | 33,370 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.859 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.859 | 0 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.859 | 0 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 43055320 | Granulocytes/Leukocytes [Pure number fraction] in Peritoneal fluid by Manual count | LOINC | TRUE |  | 0.857 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.857 | 0 |
| 3007458 | Neutrophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.857 | 37,930 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.856 | 0 |
| 43055301 | Granulocytes/Leukocytes [Pure number fraction] in Pleural fluid by Manual count | LOINC | TRUE |  | 0.855 | 0 |
| 1616694 | Yersinia outer protein E Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.855 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 3012734 | Streptococcus pneumoniae Ag [Presence] in Sputum by Immunofluorescence | LOINC | TRUE |  | 0.854 | 0 |
| 37172360 | Enterovirus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.853 | 0 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.852 | 0 |
| 3026842 | Granulocytes [Presence] in Cerebral spinal fluid by Wright stain | LOINC | TRUE |  | 0.852 | 0 |
| 43533710 | Streptococcus pneumoniae Ag [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.851 | 0 |
| 3032069 | Thyrotropin Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 7,340 |
| 3013877 | Granulocytes [Presence] in Pleural fluid by Wright stain | LOINC | TRUE |  | 0.849 | 0 |
| 42868498 | Enterovirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.849 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.848 | 644,840 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.841 | 0 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.841 | 3,280 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.840 | 375,926,800 |
| 3038899 | Granulocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3032082 | Thyroid colloidal Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.839 | 0 |
| 42869455 | Granulocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.839 | 1,400 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.837 | 28,720 |
| 3040168 | Immature granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.836 | 22,683,030 |
| 3032363 | Basophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.834 | 65,470 |
| 44807525 | Enterovirus IgG antibody/total antibody measurement | SNOMED | TRUE |  | 0.832 | 0 |
| 3020829 | Basophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.831 | 88,090 |
| 37173957 | Granulocytes percent in blood | SNOMED | TRUE |  | 0.830 | 0 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 0 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.830 | 0 |
| 3024857 | Thyroglobulin Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 38,740 |
| 3051822 | Thyroxine (T4) Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 1,520 |
| 648313 | Thyroid colloidal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.827 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.827 | 474,580 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.826 | 2,169,020 |
| 46235442 | Granulocytes [#] in Peritoneal fluid by Manual count | LOINC | TRUE | 1 | 0.823 | 0 |
| 4198582 | Enterovirus IgM level | SNOMED | TRUE |  | 0.822 | 0 |
| 3050479 | Immature granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.821 | 33,833,080 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.821 | 0 |
| 42528824 | Thyrotropin receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.820 | 0 |
| 46234782 | Granulocytes [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.820 | 0 |
| 3012350 | Thyroid colloidal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 0 |
| 3004916 | Granulocytes/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.816 | 0 |
| 3028208 | Granulocytes/Leukocytes in Vaginal fluid | LOINC | TRUE | % | 0.814 | 0 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.814 | 163,440 |
| 3047065 | Granular casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.814 | 7,140 |
| 46235443 | Granulocytes [#] in Pleural fluid by Manual count | LOINC | TRUE | 1 | 0.814 | 0 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.814 | 0 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.813 | 29,270 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.812 | 57,750 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.811 | 0 |
| 3000745 | Histiocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.810 | 0 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.809 | 0 |
| 3007647 | Enterovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.809 | 0 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.808 | 6,700 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.808 | 0 |
| 3041973 | Echovirus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.801 | 0 |
| 4193585 | Peak expiratory flow rate before bronchodilation | SNOMED | TRUE |  | 0.800 | 646,890 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.800 | 2,990 |
| 40766138 | Thyroid colloidal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.799 | 0 |
| 3008956 | Granulocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.798 | 0 |
| 3028612 | Thyroperoxidase Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 26,510 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.787 | 5,901,020 |
| 4242700 | Pulmonary ventilation perfusion study | SNOMED | TRUE |  | 0.732 | 23,980 |
| 40759134 | Platelet aggregation arachidonate induced ATP secretion in Blood --500 umol/L | LOINC | TRUE |  | 0.732 | 0 |
| 40759140 | Platelet aggregation thrombin induced ATP secretion in Blood --1 U/mL | LOINC | TRUE |  | 0.728 | 0 |
| 4158619 | Neuropsychological battery | SNOMED | TRUE |  | 0.727 | 0 |
| 40759141 | Platelet aggregation thrombin induced ATP secretion in Blood --5 U/mL | LOINC | TRUE |  | 0.726 | 0 |
| 1091078 | Diabetes mellitus type 1 autoimmune panel - Serum or Plasma | LOINC | TRUE |  | 0.725 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.724 | 0 |
| 4313711 | Ventilation-perfusion ratio | SNOMED | TRUE |  | 0.719 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.717 | 0 |
| 4238806 | Distribution of ventilation:perfusion | SNOMED | TRUE |  | 0.715 | 0 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.714 | 3,830 |
| 40759123 | Platelet aggregation ADP induced ATP secretion in Blood --5 umol/L | LOINC | TRUE |  | 0.710 | 0 |
| 1259621 | Platelet aggregation ADP induced ATP secretion in Blood --2 umol/L | LOINC | TRUE | % | 0.710 | 0 |
| 40759128 | Platelet aggregation arachidonate induced in Blood --500 umol/L | LOINC | TRUE |  | 0.709 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.708 | 0 |
| 1989259 | Nerve conduction study panel Nerve | LOINC | TRUE |  | 0.693 | 0 |
| 21490869 | Ventilation-perfusion index Respiratory system | LOINC | TRUE |  | 0.692 | 0 |
| 44816766 | Metabolic disorder therapy monitoring panel - DBS | LOINC | TRUE |  | 0.684 | 0 |
| 44791512 | Ventilation perfusion quotient scan | SNOMED | TRUE |  | 0.676 | 0 |
| 3029340 | Insulin XXX challenge panel - Serum | LOINC | TRUE |  | 0.659 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.656 | 0 |
| 4284253 | Pulmonary ventilation-perfusion study by radioactive nitrogen | SNOMED | TRUE |  | 0.655 | 0 |
| 4099366 | Electrodiagnostic test | SNOMED | TRUE |  | 0.652 | 0 |
| 4208186 | Adequacy of ventilation and alveolar gas exchange | SNOMED | TRUE |  | 0.652 | 0 |
| 4328895 | Pulmonary ventilation-perfusion study by radioactive oxygen | SNOMED | TRUE |  | 0.651 | 0 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.648 | 0 |
| 4198220 | Pulmonary ventilation-perfusion study by radioactive carbon | SNOMED | TRUE |  | 0.643 | 0 |
| 1989483 | Motor nerve conduction panel Nerve | LOINC | TRUE |  | 0.640 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.638 | 0 |
| 4169165 | Luria neuropsychological battery | SNOMED | TRUE |  | 0.638 | 0 |
| 3033145 | Hemoglobin A1c measurement device panel | LOINC | TRUE |  | 0.633 | 1,410 |
| 4037130 | Lipid panel | SNOMED | TRUE |  | 0.631 | 84,851,320 |
| 1989499 | Sensory nerve conduction panel Nerve | LOINC | TRUE |  | 0.630 | 0 |
| 4164974 | Halstead-Reitan battery | SNOMED | TRUE |  | 0.629 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.629 | 61,285,320 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.627 | 0 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.626 | 0 |
| 2212155 | Insulin-induced C-peptide suppression panel This panel must include the following: Insulin (83525) C-peptide (84681 x 5) Glucose (82947 x 5) | CPT4 | TRUE |  | 0.625 | 1,800 |
| 42527816 | Somatotropin monitoring panel | LOINC | TRUE |  | 0.624 | 0 |
| 764135 | Diabetic nephropathy screening | SNOMED | TRUE |  | 0.623 | 0 |
| 4136936 | Luria-Nebraska neuropsychological battery, form 1 | SNOMED | TRUE |  | 0.619 | 0 |
| 4229711 | Pulmonary tissue perfusion status | SNOMED | TRUE |  | 0.617 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.614 | 0 |
| 1988279 | Repetitive motor nerve stimulation panel Nerve | LOINC | TRUE |  | 0.611 | 0 |
| 4164830 | Diabetes wellbeing questionnaire | SNOMED | TRUE |  | 0.609 | 0 |
| 4126642 | Screening test for the Luria-Nebraska neuropsychological battery | SNOMED | TRUE |  | 0.606 | 0 |
| 37399379 | Revised Kendrick Battery for detection of dementia in the elderly | SNOMED | TRUE |  | 0.605 | 0 |
| 1989174 | Motor nerve conduction panel Left ulnar nerve | LOINC | TRUE |  | 0.603 | 0 |
| 44802487 | Repeatable battery for the assessment of neuropsychological status | SNOMED | TRUE |  | 0.602 | 0 |
| 1989011 | Motor nerve conduction panel Right ulnar nerve | LOINC | TRUE |  | 0.599 | 0 |
| 21494462 | Cranial nerve assessment panel | LOINC | TRUE |  | 0.598 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1249 | -hmpvag |  |  | 296 | 231 | 100% | name | 100 |  |  | N[40] | NEG 94% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1250 | -metpnag |  |  | 370 | 356 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1251 | -mpvag |  |  | 253 | 241 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1252 | as-gran | % | % | 146 | 90 | 45% | name+unit+values | 4.11 | [3, 5, 8, 14, 18, 26, 40, 58, 81] |  | A[14] |  |  |  | Ascitic fluid |  | Granulocytes/100 leukocytes in Peritoneal fluid |
| 1253 | as-gran |  |  | 182 | 69 | 55% | name | 88.46 |  |  |  |  |  |  | Ascitic fluid |  | Granulocytes in Peritoneal fluid |
| 1254 | b-gran | e9/l | e9/l | 160 | 101 | 95% | name+unit+values | 0 | [3, 3, 3, 4, 4, 5, 5, 6, 8] |  |  |  |  |  | Blood |  | Granulocytes [#/volume] in Blood |
| 1255 | b-mkvan |  |  | 256 | 248 | 100% | name | 100 |  |  | N[150] |  |  |  | Blood |  |  |
| 1256 | b-trap | auc | auc | 392 | 103 | 100% | name+unit+values | 0 | [29, 40, 50, 59, 68, 79, 95, 107, 126] |  | N[141];A[8];L[196];H[27] |  |  |  | Blood |  | Platelet aggregation.thrombin receptor activating peptide induced [Area under curve] in Blood |
| 1257 | b-verab-o |  |  | 303 | 82 | 100% | name | 100 |  |  |  | POS 21%, NEG 79% |  |  | Blood | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Blood |
| 1258 | cerad |  |  | 268 | 182 | 100% | name | 100 |  |  |  |  |  |  |  |  | CERAD neuropsychological battery panel |
| 1259 | dmpak |  |  | 141 | 123 | 100% | name | 100 |  |  |  |  |  |  |  |  | Diabetes mellitus panel |
| 1260 | dmvuk |  |  | 109 | 89 | 100% | name | 100 |  |  |  |  |  |  |  |  | Diabetes mellitus annual monitoring panel |
| 1261 | f-gicrag |  |  | 162 | 119 | 100% | name | 100 |  |  | N[11] |  |  |  | Feces |  | Giardia lamblia and Cryptosporidium sp Ag [Presence] in Stool |
| 1262 | f-yersnh |  |  | 151 | 124 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Feces |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |
| 1263 | gran | % | % | 206 | 153 | 100% | name+unit+values | 0 | [26, 33, 42, 46, 51, 56, 61, 67, 74] |  |  |  |  |  |  |  | Granulocytes/100 leukocytes in Blood |
| 1264 | hmpvag |  |  | 301 | 210 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1265 | li-gran | % | % | 105 | 75 | 30% | name+unit+values | 0 | [0, 0, 1, 3, 4, 10, 24, 52, 78] |  |  |  |  |  | Cerebrospinal fluid |  | Granulocytes/100 leukocytes in Cerebral spinal fluid |
| 1266 | li-gran |  |  | 245 | 230 | 70% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Granulocytes in Cerebral spinal fluid |
| 1267 | peak |  |  | 104 | 95 | 90% | name | 100 |  |  | L[31] |  |  |  |  |  | Peak expiratory flow |
| 1268 | pf-gran | % | % | 443 | 347 | 75% | name+unit+values | 0.9 | [1, 2, 5, 7, 10, 18, 31, 55, 80] |  | A[69] |  |  |  | Pleural fluid |  | Granulocytes/100 leukocytes in Pleural fluid |
| 1269 | pf-gran |  |  | 145 | 123 | 25% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Granulocytes in Pleural fluid |
| 1270 | pneag |  |  | 244 | 174 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Streptococcus pneumoniae Ag [Presence] in Specimen |
| 1271 | pt-enmg |  |  | 132 | 121 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Electromyography and nerve conduction study |
| 1272 | pt-keupv-g |  |  | 446 | 412 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Lung Ventilation and Perfusion |
| 1273 | s-clteabg | iu/ml | iu/ml | 128 | 122 | 74% | name+unit+values | 0 | [0.2, 0.4, 0.7, 1.1, 1.4, 2, 2.4, 3.9, 5.3] |  | A[6] |  |  |  | Serum |  | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum |
| 1274 | s-enteabg |  |  | 132 | 120 | 86% | name | 100 |  |  | N[34] | NEG 53%, BELOW 36% |  |  | Serum |  | Enterovirus IgG Ab in Serum |
| 1275 | s-glpepabg | au | au | 181 | 176 | 42% | name+unit+values | 0 | [2, 2, 5, 8, 10, 12, 16, 20, 38] |  |  |  |  |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 1276 | s-glpepabg |  |  | 243 | 227 | 56% | name | 96.3 |  |  | A[9] | BELOW 96% |  |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 1277 | s-tyrab |  |  | 253 | 235 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Thyroid Ab in Serum |
| 1278 | s-yer3ab | titre | titre | 385 | 352 | 24% | name+unit+values | 0 | [40, 40, 40, 80, 80, 80, 160, 160, 640] | AF[,320] AM[,320] | N[110];A[34] |  |  |  | Serum |  | Yersinia enterocolitica 3 Ab [Titer] in Serum |
| 1279 | s-yer3ab |  |  | 1224 | 1173 | 76% | name | 98.45 |  | AF[,320] AM[,320] | N[355] | BELOW 98% |  |  | Serum |  | Yersinia enterocolitica 3 Ab [Titer] in Serum |
| 1280 | s-yer9ab | titre | titre | 159 | 142 | 10% | name+unit+values | 0 | [40, 40, 80, 80, 160, 160, 320, 320, 1280] | AF[,160] | N[26];A[40];H[20] |  |  |  | Serum |  | Yersinia enterocolitica 9 Ab [Titer] in Serum |
| 1281 | s-yer9ab |  |  | 1451 | 1381 | 90% | name | 98.97 |  | AF[,160] AM[,160] | N[435] | BELOW 99% |  |  | Serum |  | Yersinia enterocolitica 9 Ab [Titer] in Serum |
| 1282 | s-yerp1ab | titre | titre | 174 | 172 | 11% | name+unit+values | 0 | [40, 40, 40, 40, 40, 40, 40, 40, 80] | AF[,160] AM[,160] | N[27] |  |  |  | Serum |  | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum |
| 1283 | s-yerp1ab |  |  | 1435 | 1359 | 89% | name | 99.23 |  | AF[,160] AM[,160] | N[454] | BELOW 99% |  |  | Serum |  | Yersinia pseudotuberculosis 1 Ab [Titer] in Serum |
| 1284 | s-yersabl |  |  | 385 | 320 | 100% | name | 100 |  |  | N[28] |  |  |  | Serum |  | Yersinia sp Ab [Presence] in Serum by Immunoblot |
| 1285 | u-gran | u/field | u/field | 518 | 431 | 67% | name+unit+values | 5.21 | [0, 0, 0, 1, 1, 1, 1, 2, 6] |  |  |  |  |  | Urine |  | Granulocytes [#/area] in Urine sediment by Microscopy high power field |
| 1286 | u-gran |  |  | 250 | 226 | 33% | name+values | 24.8 | [0, 0, 0, 1, 1, 1, 1, 2, 5] |  |  | ABOVE 16% |  |  | Urine |  | Granulocytes [#/area] in Urine sediment by Microscopy high power field |
| 1287 | u-preg-o |  |  | 103 | 89 | 100% | name | 100 |  |  |  | POS 15%, NEG 85% |  |  | Urine | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Urine |
| 1288 | u-pregact |  |  | 495 | 99 | 100% | name | 100 |  |  |  | POS 6%, NEG 42% |  |  | Urine |  | Choriogonadotropin [Presence] in Urine |

