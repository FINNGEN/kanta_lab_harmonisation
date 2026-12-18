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
Here is group 93.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.980 | 5,430 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.976 | 5,430 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 2,360 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.964 | 63,960 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.960 | 362,220 |
| 40760109 | Toxoplasma gondii IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.951 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.948 | 250,920 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.944 | 12,760 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.941 | 0 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 6,430 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.931 | 193,180 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 249,450 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.928 | 14,460 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.928 | 21,080 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 3041375 | Cytomegalovirus IgG Ab avidity [Ratio] in Serum or Plasma by Immunoassay | LOINC | TRUE | % | 0.926 | 3,850 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.924 | 0 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 0 |
| 40762648 | HLA IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.913 | 0 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.913 | 15,340 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 645653 | Toxoplasma gondii IgG Ab avidity [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.903 | 188,700 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.900 | 519,720 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.898 | 54,260 |
| 36305433 | Neutrophil cytoplasmic Ab panel - Serum by Immunofluorescence | LOINC | TRUE |  | 0.896 | 0 |
| 3052599 | HLA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 26,800 |
| 3040147 | Neutrophil cytoplasmic Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.891 | 13,500 |
| 42868438 | Epstein Barr virus capsid IgG Ab avidity [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 0 |
| 3011265 | Neutrophil cytoplasmic Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 3003398 | Neutrophil Cytoplasmic Ab atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.880 | 31,030 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.880 | 3,710 |
| 3043453 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum | LOINC | TRUE | 1 | 0.878 | 18,110 |
| 21494568 | Epstein Barr virus capsid IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.875 | 0 |
| 649568 | Cytomegalovirus IgG Ab avidity [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 43055286 | HLA-A+B+C (class I) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.871 | 276,990 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.870 | 35,540 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.869 | 0 |
| 40760110 | Toxoplasma gondii IgG Ab avidity [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.868 | 1,790 |
| 3036472 | Blood group antibodies identified in Serum or Plasma | LOINC | TRUE |  | 0.867 | 50,730 |
| 21492711 | Cytomegalovirus IgG Ab avidity [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.860 | 0 |
| 3023105 | Blood group antibodies identified in Blood product unit | LOINC | TRUE |  | 0.859 | 0 |
| 43055285 | HLA-DP+DQ+DR (class II) IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.856 | 277,130 |
| 46284247 | Serum toxoplasma IgG avidity test | SNOMED | TRUE |  | 0.850 | 0 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.850 | 9,140 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 3049859 | H2a-H2b DNA IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.842 | 0 |
| 44790027 | Cytomegalovirus IgG (immunoglobulin G) avidity test | SNOMED | TRUE |  | 0.840 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.837 | 18,220 |
| 3048411 | HLA-DP+DQ+DR (class II) Ab in Serum | LOINC | TRUE | % | 0.837 | 50,150 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.834 | 0 |
| 36660377 | HLA-A+B+C (class I) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.834 | 26,780 |
| 3039361 | Rubella virus IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.831 | 4,730 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.825 | 0 |
| 3012997 | Blood group antibodies identified in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.825 | 0 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.824 | 4,450 |
| 1259794 | Measles virus IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 3011653 | Blood group antibodies identified in Serum or Plasma from Donor | LOINC | TRUE |  | 0.822 | 0 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.822 | 3,540 |
| 3007241 | Epstein Barr virus early IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.822 | 1,890 |
| 4016792 | I blood group antibody identification | SNOMED | TRUE |  | 0.820 | 0 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.819 | 591,100 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.818 | 0 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.817 | 0 |
| 40763483 | Toxoplasma gondii IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.817 | 0 |
| 647715 | Toxoplasma gondii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.816 | 0 |
| 646734 | Epstein Barr virus early IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.813 | 0 |
| 645786 | HLA-A and B and C (class I) Ab.IgG present [Identifier] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.810 | 0 |
| 46236307 | HLA-A IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.809 | 0 |
| 3020766 | Epstein Barr virus early IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.806 | 0 |
| 3044287 | Blood group antibodies identified in Blood by Chromogenic method | LOINC | TRUE |  | 0.806 | 0 |
| 3014661 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.804 | 0 |
| 3002861 | Epstein Barr virus early IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 47,160 |
| 3031463 | HLA Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.803 | 30,600 |
| 3012828 | Epstein Barr virus early IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.802 | 0 |
| 4201774 | Parvovirus B19 IgG level | SNOMED | TRUE |  | 0.801 | 6,740 |
| 43054957 | HLA-DP+DQ+DR (class II) IgG Ab [Presence] in Serum by Flow cytometry (FC) | LOINC | TRUE |  | 0.801 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.801 | 10,660 |
| 3009550 | Parvovirus B19 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.800 | 0 |
| 3006627 | Epstein Barr virus early IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.800 | 178,240 |
| 3008321 | Parvovirus B19 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.799 | 5,800 |
| 3006410 | Parvovirus B19 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.799 | 2,410 |
| 3053307 | Epstein Barr virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.799 | 13,700 |
| 3040735 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.799 | 0 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.797 | 0 |
| 46236308 | HLA-B IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.797 | 0 |
| 3048757 | HLA-A+B+C (class I) Ab in Serum | LOINC | TRUE | % | 0.797 | 50,170 |
| 37172273 | Parvovirus B19 IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.796 | 0 |
| 36304490 | Epstein Barr virus Ab panel - Serum | LOINC | TRUE |  | 0.796 | 0 |
| 1001606 | ABO and Rh group post transfusion reaction panel - Blood | LOINC | TRUE |  | 0.793 | 0 |
| 3015064 | Parvovirus B19 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.792 | 0 |
| 46236312 | HLA-DR IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.792 | 0 |
| 3038866 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.791 | 0 |
| 645257 | HLA-A and B and C (class I) Ab.IgG absent [Identifier] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.790 | 0 |
| 3046902 | Cytomegalovirus IgG Ab [Ratio] in Serum or Plasma --1st specimen/2nd specimen | LOINC | TRUE |  | 0.790 | 0 |
| 40761831 | Parvovirus B19 IgG and IgM [Interpretation] in Serum | LOINC | TRUE |  | 0.789 | 0 |
| 1002448 | ABO and Rh group panel - Blood from Blood product unit | LOINC | TRUE |  | 0.787 | 0 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.786 | 0 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.785 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.783 | 3,460 |
| 4013279 | D blood group antibody identification | SNOMED | TRUE |  | 0.780 | 0 |
| 4007479 | Measurement of Puumala virus antibody | SNOMED | TRUE |  | 0.779 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.777 | 0 |
| 3002371 | HLA-DQ2 [Presence] | LOINC | TRUE |  | 0.776 | 27,220 |
| 4016101 | H blood group antibody identification | SNOMED | TRUE |  | 0.774 | 0 |
| 4016659 | S blood group antibody identification | SNOMED | TRUE |  | 0.773 | 0 |
| 3012447 | Hantavirus puumala IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.768 | 0 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.768 | 0 |
| 3039510 | HLA-DQ8 [Presence] | LOINC | TRUE |  | 0.767 | 27,590 |
| 3046992 | HLA-DQ2 and HLA-DQ8 [Interpretation] | LOINC | TRUE |  | 0.764 | 1,750 |
| 3016012 | Hantavirus puumala IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.762 | 0 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.761 | 0 |
| 3025003 | Hantavirus puumala IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.761 | 0 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.756 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.753 | 0 |
| 3006454 | Hantavirus puumala IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.752 | 0 |
| 36660223 | HLA-DQA1 and HLA-DQB1 typing panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.751 | 0 |
| 1259758 | HLA-B gene.g.31431780T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 3023062 | HLA-DQ8(3) [Presence] | LOINC | TRUE |  | 0.747 | 0 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.743 | 0 |
| 4098070 | Blood group antibody screening | SNOMED | TRUE |  | 0.743 | 0 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 3035338 | HLA-DQ4 [Presence] | LOINC | TRUE |  | 0.735 | 0 |
| 46236303 | HLA-A and B and C (class I) IgG panel [Identifier] - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.733 | 0 |
| 3042240 | HLA-DQB1*2 [Presence] | LOINC | TRUE |  | 0.730 | 33,160 |
| 40767130 | KIR gene allele 2DL5 [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.728 | 0 |
| 40767131 | KIR gene allele 2DS1 [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.727 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4241 | b-hlakeli |  |  | 3115 | 3043 | 100% | name | 100 |  |  | N[119];A[316] | POS 15%, NEG 16% | B -Keliakia, HLA-tautiassosiaatio, DNA-tutkimus |  | Blood |  | HLA-DQ2 and HLA-DQ8 [Presence] in Blood by Molecular genetics method |
| 4242 | b-veriryhmäjavasta-aineseulonta |  |  | 2389 | 2318 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | ABO and Rh group and Antibody screen panel - Blood |
| 4243 | b-veriryhmävasta-aineet,raskaudenaikaiset |  |  | 4165 | 2576 | 100% | name | 100 |  |  | N[73] |  |  |  | Blood |  | Blood group antibody screen [Presence] in Blood |
| 4244 | b-veriryhmävasta-aineet,raskaudenaikaiset(äidinnäyte) |  |  | 1729 | 1167 | 100% | name | 100 |  |  | N[182] |  |  |  | Blood |  | Blood group antibody screen [Presence] in Blood |
| 4245 | b-vrab-gr |  |  | 67678 | 30437 | 100% | name | 100 |  |  | N[7508] | NEG <1% | B -Veriryhmävasta-aineet, raskaudenaikaiset |  | Blood |  | Blood group antibody screen [Presence] in Blood |
| 4246 | b-vrabgrs |  |  | 2423 | 1075 | 100% | name | 100 |  |  | N[355] |  | B -Veriryhmävasta-aineet, raskaudenaikaiset, seurantatutkimus |  | Blood |  | Blood group antibody screen [Presence] in Blood |
| 4247 | b-vrabtu1 |  |  | 7914 | 4281 | 100% | name | 100 |  |  | N[2384] |  | B -Veriryhmä, vasta-aineet, tunnistus |  | Blood |  | Blood group antibodies identified in Blood |
| 4248 | p-veriryhmävasta-aine,seulonta |  |  | 2218 | 1009 | 100% | name | 100 |  |  | A[155] | POS 7%, NEG 92% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 4249 | p-veriryhmävasta-aineet,seulonta |  |  | 9842 | 7189 | 100% | name | 100 |  |  | N[491] | POS 4%, NEG 79% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 4250 | s-borrelia,vasta-aineetiggvarmistustutkimus |  |  | 507 | 433 | 65% | name | 95.66 |  |  | N[322];A[82];H[17] | ABOVE 18%, BELOW 77% |  |  | Serum |  | Borrelia burgdorferi Ab.IgG [Units/volume] in Serum |
| 4251 | s-borrelia,vasta-aineetigmvarmistustutkimus | au/ml | au/ml | 558 | 453 | 67% | name+unit+values | 0 | [4, 7, 8, 11, 14, 19, 25, 30, 52] | AF[,18] AM[,18] | N[305];A[150];H[86] |  |  |  | Serum |  | Borrelia burgdorferi Ab.IgM [Units/volume] in Serum |
| 4252 | s-c-anca-vasta-aineet,immunofluoresenssi |  |  | 1114 | 1030 | 98% | name | 100 |  |  | N[265] | NEG 4% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic in Serum by Immunofluorescence |
| 4253 | s-cmvavi |  |  | 5319 | 4058 | 98% | name+values | 85.34 | [0.584, 3, 65, 79.9, 84, 87, 89, 91, 94] |  | N[2713] | ABOVE <1%, BELOW <1% | S -Cytomegalovirus, vasta-aineet, aviditeetti |  | Serum |  | Cytomegalovirus Ab.IgG avidity [Ratio] in Serum |
| 4254 | s-ebvavi |  |  | 3882 | 3185 | 94% | name | 100 |  |  | N[2391] |  | S -Epstein-Barrin virus, vasta-aineet, aviditeetti |  | Serum |  | Epstein Barr virus Ab.IgG avidity in Serum |
| 4255 | s-keliakia,vasta-ainetutkimus |  |  | 1276 | 1239 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 4256 | s-leuabi |  |  | 4273 | 1204 | 100% | name | 100 |  |  | N[1247] |  | S -Leukosyyttivasta-aineet, luokka I, IgG, tunnistus |  | Serum |  | HLA Class I Ab.IgG identified in Serum |
| 4257 | s-leuabii |  |  | 3193 | 827 | 100% | name | 100 |  |  | N[911] |  | S -Leukosyyttivasta-aineet, luokka II, IgG, tunnistus |  | Serum |  | HLA Class II Ab.IgG identified in Serum |
| 4258 | s-leuabpr |  |  | 9130 | 2095 | 96% | name | 100 |  |  | N[2635] |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  | HLA Ab.IgG panel reactive in Serum |
| 4259 | s-leukabo |  |  | 7949 | 1831 | 100% | name | 100 |  |  | N[2143];A[434] |  | S -Leukosyyttivasta-aineet, IgG, seulonta |  | Serum |  | HLA Ab.IgG [Presence] in Serum |
| 4260 | s-p-anca-vasta-aineet,immunofluoresenssi |  |  | 1137 | 1038 | 99% | name | 100 |  |  | N[271] | NEG 5% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear in Serum by Immunofluorescence |
| 4261 | s-parvavi |  |  | 638 | 500 | 98% | name | 95.77 |  |  | N[278] |  | S -Parvovirus, vasta-aineet, aviditeetti |  | Serum |  | Parvovirus B19 Ab.IgG avidity in Serum |
| 4262 | s-puumavi |  |  | 1922 | 1745 | 100% | name | 99.17 |  |  | N[703] |  | S -Puumala-virus, vasta-aineet, aviditeetti |  | Serum |  | Puumala virus Ab.IgG avidity in Serum |
| 4263 | s-toxoavi |  |  | 2879 | 2448 | 98% | name+values | 96.98 | [0.4, 0.46, 0.53, 0.56, 0.64, 7, 51, 76, 84] |  | N[1385] |  | S -Toxoplasma, vasta-aineet, aviditeetti |  | Serum |  | Toxoplasma gondii Ab.IgG avidity [Ratio] in Serum |
| 4264 | s-vrab-o |  |  | 320052 | 124804 | 100% | name | 100 |  |  | N[104229] | POS 4%, NEG 93% | S -Veriryhmävasta-aineet, seulonta (kval) |  | Serum | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Serum or Plasma |
| 4265 | veriryhmävasta-aineet,raskaudenaikaiset,verestä |  |  | 613 | 354 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood group antibody screen [Presence] in Blood |
| 4266 | veriryhmävasta-aineet,raskaudenaikaiset,veri |  |  | 541 | 284 | 100% | name | 100 |  |  | N[11] |  |  |  |  |  | Blood group antibody screen [Presence] in Blood |
| 4267 | veriryhmävasta-aineet,seulonta |  |  | 11856 | 8139 | 100% | name | 100 |  |  | N[12];A[74] | POS 3%, NEG 82% |  |  |  |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 4268 | veriryhmävasta-aineet,seulonta,plasmasta |  |  | 8823 | 3570 | 100% | name | 100 |  |  | A[188] | POS 3%, NEG 96% |  |  |  |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 4269 | veriryhmävasta-aineet,seulonta,spr |  |  | 1823 | 1209 | 100% | name | 100 |  |  | N[74] | POS 11%, NEG 86% |  |  |  |  | Blood group antibody screen [Presence] in Serum or Plasma |

