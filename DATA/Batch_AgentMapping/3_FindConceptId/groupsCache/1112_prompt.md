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
Here is group 1112.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 3036472 | Blood group antibodies identified in Serum or Plasma | LOINC | TRUE |  | 1.000 | 50,730 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 40760849 | Centromere Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,651,460 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,461,530 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.980 | 5,430 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.976 | 5,430 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.975 | 0 |
| 3001686 | Cold agglutinin [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 14,620 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 2,360 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.960 | 362,220 |
| 3000458 | DNA double strand Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.959 | 71,410 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.958 | 676,320 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 72,970 |
| 3012718 | DNA double strand Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 106,310 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 96,340 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.948 | 250,920 |
| 3003379 | Centromere Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.946 | 30,750 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 20,000 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.943 | 2,920 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 3003974 | HIV 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 133,950 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 6,430 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3026531 | Cold agglutinin [Titer] in Serum or Plasma by Agglutination | LOINC | TRUE | 1 | 0.936 | 12,240 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3011653 | Blood group antibodies identified in Serum or Plasma from Donor | LOINC | TRUE |  | 0.931 | 0 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 7,356,980 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 1,444,800 |
| 3012997 | Blood group antibodies identified in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.931 | 0 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 249,450 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 69,100 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.925 | 0 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 59,620 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 1,447,250 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.919 | 114,160 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.916 | 8,580 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 0 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.911 | 0 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.910 | 5,546,280 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.907 | 0 |
| 3031774 | Centromere IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 1,860 |
| 3011089 | Cold agglutinin [Titer] in Serum or Plasma by Cord RBC agglutination | LOINC | TRUE | 1 | 0.903 | 0 |
| 40765968 | DNA double strand IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 0 |
| 4017913 | Cold agglutinin titer | SNOMED | TRUE |  | 0.901 | 93,670 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3010554 | Cold agglutinin [Titer] in Serum or Plasma by Adult RBC Agglutination | LOINC | TRUE | 1 | 0.900 | 0 |
| 3051935 | DNA double strand Ab [Units/volume] in Serum by Farr method | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 20,430 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 3007916 | DNA double strand Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.897 | 99,720 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 33,100 |
| 21492226 | Cold agglutinin [Titer] in Serum by 4 deg C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.895 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 242,680 |
| 21493993 | DNA double strand Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.892 | 0 |
| 646220 | Cold agglutinin [Measurement] in Serum | LOINC | FALSE |  | 0.890 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 8,090 |
| 21492225 | Cold agglutinin [Titer] in Serum by 22 degree C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.887 | 0 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 27,120 |
| 40759269 | Smith extractable nuclear Ab and Ribonucleoprotein extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.885 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.884 | 1,077,500 |
| 1176189 | Extractable nuclear antigen Ab.IgG panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3009475 | Histone H2a+H2b Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 1,180 |
| 3044295 | Blood group antibodies identified in Serum or Plasma by Cold absorption | LOINC | TRUE |  | 0.882 | 0 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.882 | 3,300 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.881 | 280,910 |
| 36306118 | Systemic sclerosis panel - Serum by Immunoassay | LOINC | TRUE |  | 0.881 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.880 | 109,190 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.880 | 0 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.880 | 29,030 |
| 21492227 | Cold agglutinin [Titer] in Serum by 4 deg C incubation --24 hour post incubation | LOINC | TRUE | 1 | 0.880 | 0 |
| 3044004 | Blood group antibodies identified in Serum or Plasma by Elution | LOINC | TRUE |  | 0.880 | 3,010 |
| 3002426 | DNA double strand Ab [Presence] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE |  | 0.879 | 75,070 |
| 21492224 | Cold agglutinin [Titer] in Serum by 37 degree C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.879 | 0 |
| 40766252 | Centromere Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.878 | 0 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 76,040 |
| 3044930 | Blood group antibodies identified in Serum or Plasma by Cold incubation | LOINC | TRUE |  | 0.874 | 0 |
| 3015818 | Centromere Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.874 | 40,400 |
| 42529048 | Centromere protein B IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.872 | 2,660 |
| 40766110 | DNA double strand IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.871 | 6,650 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3044025 | Blood group antibodies identified in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.871 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.869 | 2,440 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 1,540 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 3012466 | DNA double strand Ab [Presence] in Serum by Farr method | LOINC | TRUE |  | 0.867 | 2,910 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.867 | 1,190 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.866 | 0 |
| 3041080 | DNA double strand Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.866 | 0 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 100,380 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 3044013 | Blood group antibodies identified in Serum or Plasma by Warm incubation | LOINC | TRUE |  | 0.864 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.861 | 0 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 3023105 | Blood group antibodies identified in Blood product unit | LOINC | TRUE |  | 0.859 | 0 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.858 | 47,090 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.854 | 14,630 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 40765995 | Histone Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.850 | 0 |
| 3044946 | DNA double strand Ab [Titer] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE | 1 | 0.844 | 18,580 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.843 | 0 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.842 | 76,260 |
| 40765953 | DNA double strand Ab [Presence] in Pleural fluid by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 471,230 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.838 | 1,220 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.836 | 117,310 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.835 | 3,200 |
| 40761566 | DNA double strand IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.834 | 8,510 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.831 | 1,058,290 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.831 | 0 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.826 | 0 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.822 | 0 |
| 4016792 | I blood group antibody identification | SNOMED | TRUE |  | 0.820 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.818 | 0 |
| 3029549 | Blood group antibody titered [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 39,820 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 3044287 | Blood group antibodies identified in Blood by Chromogenic method | LOINC | TRUE |  | 0.806 | 0 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.803 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.799 | 27,120 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.783 | 3,460 |
| 4013279 | D blood group antibody identification | SNOMED | TRUE |  | 0.780 | 0 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.779 | 1,370 |
| 40764167 | XXX blood group Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.778 | 1,730 |
| 3029950 | XXX blood group Ab [Titer] in Serum or Plasma by Antihuman globulin | LOINC | TRUE | 1 | 0.776 | 18,480 |
| 4016101 | H blood group antibody identification | SNOMED | TRUE |  | 0.774 | 0 |
| 4016659 | S blood group antibody identification | SNOMED | TRUE |  | 0.773 | 0 |
| 3042976 | IgA IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.770 | 0 |
| 3029320 | XXX blood group IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.770 | 0 |
| 3029308 | XXX blood group IgG Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.768 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.765 | 0 |
| 3031705 | Inflammatory bowel disease Ab panel - Serum | LOINC | TRUE |  | 0.763 | 1,120 |
| 21493399 | B IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.762 | 0 |
| 3045865 | IgA IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.759 | 0 |
| 3000860 | A,B Ab [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.759 | 0 |
| 1988843 | Schistosoma sp Ab bands panel - Serum by Immunoblot | LOINC | TRUE |  | 0.759 | 0 |
| 3051607 | IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.757 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 0 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.752 | 0 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.748 | 0 |
| 3029945 | B IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.748 | 14,340 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.743 | 0 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.743 | 0 |
| 42528599 | Ganglioside Ab panel - Serum by Immunoblot | LOINC | TRUE |  | 0.740 | 0 |
| 3044609 | Paraneoplastic Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.738 | 3,040 |
| 3043997 | Sjogrens syndrome-B extractable nuclear IgG Ab [Units/volume] in Serum by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.737 | 0 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.734 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.731 | 18,220 |
| 42870555 | Ku Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.731 | 0 |
| 40762152 | Inflammatory bowel disease Ab 7 panel - Serum | LOINC | TRUE |  | 0.731 | 0 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.729 | 0 |
| 1259690 | Tick-borne Ab panel - Serum | LOINC | TRUE |  | 0.727 | 0 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.726 | 8,540 |
| 1988651 | Chlamydophila pneumoniae Ab panel - Serum | LOINC | TRUE |  | 0.724 | 0 |
| 42870556 | OJ Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.718 | 8,530 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.715 | 0 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.714 | 8,540 |
| 42529573 | Ha Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.713 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5111 | -sklerodermatutkimus,immunoblottaus |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Scleroderma Ab panel - Serum by Immunoblot |
| 5112 | b-punasoluvasta-aineidentunnistus(neuvola) |  |  | 216 | 128 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 5113 | b-veriryhmä,vasta-aineet,tunnistus |  |  | 138 | 89 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 5114 | b-veriryhmävasta-aineet,raskaudenaikaiset,seurantatutkimus |  |  | 138 | 70 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 5115 | b-veriryhmävasta-aineet,tunnistus |  |  | 141 | 99 | 100% | name | 100 |  |  | N[9] |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 5116 | dna,vasta-aineet,immunofluor |  |  | 206 | 160 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA double strand Ab in Serum by Immunofluorescence |
| 5117 | dna,vasta-aineet,immunofluoresenssi |  |  | 174 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA double strand Ab in Serum by Immunofluorescence |
| 5118 | dna,vasta-aineet,natiivi | kiu/l | kiu/l | 182 | 142 | 95% | name+unit+values | 0 | [0.8, 1, 1.4, 1.8, 2.4, 3.9, 5.8, 11, 28] | AF[0,10] AM[0,10] | N[143];A[39] |  |  |  |  |  | DNA double strand Ab [Units/volume] in Serum |
| 5119 | e-veriryhmäjarhspr |  |  | 105 | 66 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 5120 | e-veriryhmätarkistus |  |  | 472 | 242 | 100% | name | 100 |  |  | N[26] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 5121 | ena,vasta-aineet,spesifit |  |  | 112 | 93 | 100% | name | 100 |  |  | N[6] |  |  |  |  |  | Extractable nuclear Ab panel - Serum |
| 5122 | p-aboabg |  |  | 490 | 61 | 100% | name | 100 |  |  | N[237] |  | P -Veriryhmä, isoagglutiniinit, IgG; P -Veriryhmä, isoagglutiinit, IgG |  | Plasma |  | Blood group A and B Ab.IgG in Serum or Plasma |
| 5123 | p-aboabm |  |  | 183 | 169 | 100% | name | 100 |  |  | N[32] |  | P -Veriryhmä, isoagglutiniinit, IgM; P -Veriryhmä, isoagglutiinit, IgM |  | Plasma |  | Blood group A and B Ab.IgM in Serum or Plasma |
| 5124 | p-veriryhmävasta-aineet,seulonta(kval) |  |  | 198 | 119 | 100% | name | 100 |  |  |  | NEG 7% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 5125 | p-veriryhmävasta-aineet,seulonta,spr |  |  | 360 | 257 | 100% | name | 100 |  |  |  | POS 8%, NEG 92% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 5126 | p-vrabtu1 |  |  | 131 | 85 | 100% | name | 100 |  |  | N[52] |  |  | Veriryhmä, vasta-aineet, tunnistus | Plasma |  | Blood group antibodies identified in Serum or Plasma |
| 5127 | s-borrelia,vasta-aineetiggvarmistustutkimus | au/ml | au/ml | 274 | 218 | 35% | name+unit+values | 0 | [9, 14, 20, 27, 46, 65, 94, 117, 176] | AF[,10] AM[,10] | A[200];H[40] |  |  |  | Serum |  | Borrelia burgdorferi Ab.IgG [Units/volume] in Serum |
| 5128 | s-borrelia,vasta-aineetiggvarmistustutkimus |  |  | 507 | 433 | 65% | name | 95.66 |  |  | N[322];A[82];H[17] | ABOVE 18%, BELOW 77% |  |  | Serum |  | Borrelia burgdorferi Ab.IgG [Units/volume] in Serum |
| 5129 | s-borrelia,vasta-aineetigmvarmistustutkimus | au/ml | au/ml | 558 | 453 | 67% | name+unit+values | 0 | [4, 7, 8, 11, 14, 19, 25, 30, 52] | AF[,18] AM[,18] | N[305];A[150];H[86] |  |  |  | Serum |  | Borrelia burgdorferi Ab.IgM [Units/volume] in Serum |
| 5130 | s-borrelia,vasta-aineetigmvarmistustutkimus |  |  | 279 | 246 | 33% | name+values | 75.99 | [4, 6, 10, 15, 23, 29, 32, 56, 102] | AF[,18] AM[,18] | N[187];A[51];H[30] | ABOVE 16%, BELOW 59% |  |  | Serum |  | Borrelia burgdorferi Ab.IgM [Units/volume] in Serum |
| 5131 | s-dna,vasta-aineet(natiivi) |  |  | 405 | 278 | 91% | name | 100 |  |  | N[21] | BELOW 8% |  |  | Serum |  | DNA double strand Ab in Serum |
| 5132 | s-hi-virus,vasta-aineet,päivystystutkimus |  |  | 220 | 214 | 100% | name | 100 |  |  | N[51] |  |  |  | Serum |  | HIV 1+2 Ab [Presence] in Serum |
| 5133 | s-histoni,vasta-aineet,immunoblotting-tekniikka |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Histone Ab [Presence] in Serum by Immunoblot |
| 5134 | s-jo1,vasta-aineet,immunoblotting-tekniikka |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Jo-1 Ab [Presence] in Serum by Immunoblot |
| 5135 | s-kyhemag | titre | titre | 184 | 105 | 17% | name+unit+values | 1.63 | [8, 16, 16, 32, 32, 64, 128, 500, 1024] |  | N[14];A[64];H[38] |  | S -Kylmähemagglutiniinit |  | Serum |  | Cold agglutinin [Titer] in Serum |
| 5136 | s-kyhemag |  |  | 877 | 724 | 83% | name | 100 |  | AF[,16] | N[160];A[71];H[68] | NEG 44%, ABOVE 16%, BELOW 33% | S -Kylmähemagglutiniinit |  | Serum |  | Cold agglutinin [Titer] in Serum |
| 5137 | s-sentromeeri,vasta-aineet,immunoblotting-tekni |  |  | 244 | 224 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  | Serum |  | Centromere Ab [Presence] in Serum by Immunoblot |
| 5138 | s-skleroderma70,vasta-aineet,immunoblotting-te |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Scl-70 Ab [Presence] in Serum by Immunoblot |
| 5139 | s-sklerodermatutkimus,immunoblottaus |  |  | 117 | 109 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Scleroderma Ab panel - Serum by Immunoblot |
| 5140 | s-sm(smith),vasta-aineet,immunoblotting-teknii |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Smith Ab [Presence] in Serum by Immunoblot |
| 5141 | s-tuma,vasta-aineet,analyysi |  |  | 204 | 195 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Nuclear Ab in Serum |
| 5142 | s-vaskuliittivasta-aineet,pakettitutkimus |  |  | 113 | 104 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Vasculitis Ab panel - Serum |
| 5143 | sklerodermatutkimus,immunoblottaus |  |  | 108 | 103 | 100% | name | 100 |  |  |  |  |  |  |  |  | Scleroderma Ab panel - Serum by Immunoblot |
| 5144 | veriryhmä,tarkistus |  |  | 267 | 188 | 100% | name | 100 |  |  |  |  |  |  |  |  | ABO and Rh group [Type] in Blood |
| 5145 | veriryhmäjarh,tarkistus,osatutk |  |  | 183 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | ABO and Rh group [Type] in Blood |
| 5146 | veriryhmävasta-aineet,raskaudenaikaiset |  |  | 460 | 326 | 100% | name | 100 |  |  | N[74] |  |  |  |  |  | Blood group antibody screen [Presence] in Blood |
| 5147 | veriryhmävasta-aineet,tunnistus,spr |  |  | 115 | 63 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood group antibodies identified in Blood |

