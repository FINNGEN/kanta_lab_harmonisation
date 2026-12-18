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
Here is group 1004.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40771025 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 340,880 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 175,910 |
| 3044621 | Salmonella typhi O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3004652 | Salmonella typhi O D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.971 | 0 |
| 3037960 | Salmonella typhi O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.959 | 0 |
| 40765040 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.949 | 12,297,920 |
| 3051659 | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.944 | 0 |
| 3044613 | Salmonella typhi H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.943 | 0 |
| 3024390 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 14,300 |
| 42529188 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 3043892 | Salmonella typhi O D Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.931 | 0 |
| 1469740 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3052884 | Salmonella typhi H D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.931 | 0 |
| 3011418 | Salmonella paratyphi B O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.926 | 0 |
| 3000593 | Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 25,971,160 |
| 3030938 | Salmonella paratyphi A O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.920 | 0 |
| 43054903 | Holo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 646074 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3019444 | Salmonella typhimurium Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.903 | 0 |
| 3037615 | Salmonella typhi H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.899 | 13,150 |
| 3006096 | Cobalamin (Vitamin B12).unsaturated Binding Capacity [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.896 | 2,550 |
| 3049536 | 25-hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.890 | 446,260 |
| 36659751 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3020149 | 25-hydroxyvitamin D3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.883 | 36,451,450 |
| 40757507 | Cobalamin (Vitamin B12) [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 3025222 | Cobalamin (Vitamin B12).unsaturated Binding Capacity [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.854 | 15,250 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.854 | 0 |
| 40757509 | Cobalamin (Vitamin B12) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.851 | 0 |
| 44817196 | Complement lectin pathway actual/normal in Serum by Immunoassay | LOINC | TRUE | % | 0.847 | 0 |
| 3011152 | Cobalamin (Vitamin B12) [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.833 | 96,780 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.820 | 0 |
| 3022648 | Aquacobalamin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 1,050,440 |
| 4148855 | Vitamin B12 binding capacity measurement | SNOMED | TRUE |  | 0.808 | 39,320 |
| 40762302 | Transcobalamin I+Transcobalamin III [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3017647 | Transcobalamin [Mass/volume] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 43054900 | Apo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.805 | 0 |
| 3009577 | Iron binding capacity [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.803 | 308,110 |
| 43054901 | Apo-transcobalamin I [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.803 | 0 |
| 3006844 | Transcobalamin I [Mass/volume] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 3002532 | Iron binding capacity.unsaturated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.760 | 36,850 |
| 3030970 | Complement C1s actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.757 | 0 |
| 3044000 | Complement C1r actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.736 | 0 |
| 44817194 | Complement alternate pathway AH50 actual/normal in Serum by Immunoassay | LOINC | TRUE | % | 0.710 | 4,230 |
| 3047566 | Complement C4b binding protein actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.703 | 0 |
| 40761783 | Complement C5 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.691 | 0 |
| 3038588 | Complement C2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.691 | 0 |
| 3049668 | Complement C3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.689 | 10,100 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.682 | 6,300 |
| 645411 | Complement C2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.681 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 87 | 10081 | mmol/l | mmol/l | 240 | 48 | 100% | name+unit | 0 |  |  | A[111] |  |  |  |  |  |  |
| 88 | 10299 | mmol/l | mmol/l | 25390 | 6491 | 99% | name+unit+values | 0 | [1.14, 1.19, 1.21, 1.24, 1.25, 1.27, 1.29, 1.31, 1.35] | AF[1.2,1.33] AM[1.2,1.33] MF[1.2,1.33] | A[8918] |  |  |  |  |  |  |
| 89 | 10299 |  |  | 159 | 148 | 1% | name | 100 |  | AF[1.2,1.33] AM[1.2,1.33] |  |  |  |  |  |  |  |
| 90 | 11090 |  |  | 115 | 105 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 91 | 11092 |  |  | 169 | 89 | 81% | name | 100 |  |  |  |  |  |  |  |  |  |
| 92 | 12510 | umol/l | umol/l | 161 | 120 | 37% | name+unit+values | 0 | [0.05, 0.08, 0.13, 0.18, 0.29, 0.39, 0.53, 0.9, 1.4] |  | A[78] |  |  |  |  |  |  |
| 93 | 12510 |  |  | 279 | 174 | 63% | name | 100 |  |  |  |  |  |  |  |  |  |
| 94 | 13157 |  |  | 122 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 95 | 13185 | % | % | 145 | 95 | 88% | name+unit+values | 0 | [43, 59, 72, 76, 82, 86, 90, 92, 96] |  |  |  |  |  |  |  |  |
| 96 | 13187 | % | % | 1165 | 761 | 84% | name+unit+values | 0 | [8, 12, 19, 27, 38, 51, 67, 81, 92] |  |  |  |  |  |  |  |  |
| 97 | 13187 |  |  | 218 | 197 | 16% | name | 100 |  |  |  |  |  |  |  |  |  |
| 98 | 13192 | % | % | 211 | 139 | 26% | name+unit+values | 0 | [0, 1, 3, 8, 22, 41, 58, 74, 84] |  |  |  |  |  |  |  |  |
| 99 | 13192 |  |  | 600 | 528 | 74% | name | 100 |  |  |  |  |  |  |  |  |  |
| 100 | 13193 | % | % | 211 | 139 | 26% | name+unit+values | 0 | [18, 28, 42, 59, 79, 93, 97, 99, 100] |  |  |  |  |  |  |  |  |
| 101 | 13193 |  |  | 604 | 530 | 74% | name | 100 |  |  |  |  |  |  |  |  |  |
| 102 | 13983 | ug/l | ug/l | 860 | 325 | 78% | name+unit+values | 0 | [0.014, 0.03, 0.052, 0.087, 0.124, 0.175, 0.271, 0.406, 0.749] |  |  |  |  |  |  |  |  |
| 103 | 13983 |  |  | 238 | 132 | 22% | name | 100 |  |  |  | BELOW 100% |  |  |  |  |  |
| 104 | 13984 | ug/l | ug/l | 985 | 300 | 79% | name+unit+values | 0 | [0.018, 0.056, 0.135, 0.302, 0.848, 2.5, 5.13, 6.87, 8.98] |  |  |  |  |  |  |  |  |
| 105 | 13984 |  |  | 260 | 102 | 21% | name | 92.31 |  |  |  | BELOW 92% |  |  |  |  |  |
| 106 | 14021 |  |  | 203 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 107 | 14025 | mg/l | mg/l | 110 | 51 | 100% | name+unit | 3.64 |  |  |  |  |  |  |  |  |  |
| 108 | 21585 | ug/l | ug/l | 1430 | 276 | 81% | name+unit+values | 0 | [0.09, 0.14, 0.25, 0.51, 1.4, 3.24, 5.53, 7.58, 10.4] |  | A[444] |  |  |  |  |  |  |
| 109 | 21585 |  |  | 333 | 85 | 19% | name | 100 |  |  |  |  |  |  |  |  |  |
| 110 | 22057 |  |  | 109 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 111 | 22058 |  |  | 214 | 169 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 112 | 22080 |  |  | 103 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 113 | 22089 |  |  | 320 | 307 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 114 | 22102 | nmol/l | nmol/l | 218 | 165 | 97% | name+unit+values | 0 | [49, 66, 79, 89, 99, 111, 127, 175, 291] |  | A[95] |  |  |  |  |  |  |
| 115 | 23266 |  |  | 132 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 116 | 23267 |  |  | 132 | 82 | 100% | name | 100 |  |  |  | NEG 78% |  |  |  |  |  |
| 117 | 23268 |  |  | 132 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 118 | 23269 |  |  | 132 | 82 | 100% | name | 100 |  |  |  | NEG 92% |  |  |  |  |  |
| 119 | 23270 |  |  | 132 | 82 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 120 | 23271 |  |  | 132 | 82 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  |  |
| 121 | 23272 |  |  | 133 | 83 | 100% | name | 100 |  |  |  | NEG 91% |  |  |  |  |  |
| 122 | 23581 |  |  | 105 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 123 | 23583 |  |  | 390 | 383 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 124 | 50073 |  |  | 454 | 291 | 100% | name | 97.14 |  |  |  |  |  |  |  |  |  |
| 125 | 5382 | mmol/l | mmol/l | 814 | 550 | 89% | name+unit+values | 0 | [-7.3, -4, -1.9, -0.7, 0.4, 1.5, 2.7, 4.2, 6.9] |  | A[411] |  |  |  |  |  |  |
| 126 | 5382 |  |  | 102 | 83 | 11% | name | 60.78 |  |  |  |  |  |  |  |  |  |
| 127 | 5386 | mmol/l | mmol/l | 500 | 396 | 83% | name+unit+values | 0 | [-5.7, -1.9, 0.1, 1.2, 2.1, 3, 4, 5.2, 6.8] |  | A[283] |  |  |  |  |  |  |
| 128 | 5386 |  |  | 103 | 86 | 17% | name+values | 33.01 | [-6.8, -4.7, -3.9, -3.1, -2.7, -1.7, -1.4, -0.8, -0.6] |  | A[29] |  |  |  |  |  |  |
| 129 | 5400 | mmol/l | mmol/l | 129 | 89 | 24% | name+unit+values | 0 | [0.1, 0.4, 0.9, 1.4, 2.1, 2.9, 3.3, 4.3, 5.7] |  | A[47] |  |  |  |  |  |  |
| 130 | 5400 |  |  | 399 | 140 | 76% | name+values | 6.52 | [-8.5, -6.4, -5.5, -4.6, -3.7, -3.1, -2.3, -1.6, -0.9] |  | A[224] |  |  |  |  |  |  |
| 131 | p-b12-bc | pmol/l | pmol/l | 129 | 126 | 64% | name+unit+values | 0 | [48, 59, 64, 73, 83, 88, 97, 108, 119] |  |  |  |  |  | Plasma | Binding capacity | Cobalamin (Vitamin B12) binding capacity [Moles/volume] in Serum or Plasma |
| 132 | s-b12-akt | pmol/l | pmol/l | 3424 | 1989 | 91% | name+unit+values | 0 | [63, 78, 92, 104, 118, 133, 148, 171, 210] | AF[50,] AM[50,] | A[129] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 133 | s-b12-akt |  |  | 325 | 238 | 9% | name | 100 |  | AF[50,] AM[50,] |  |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 134 | s-b12t-c2 | pmol/l | pmol/l | 132 | 81 | 40% | name+unit+values | 0 | [56.6, 72.5, 83.2, 90.1, 100.9, 108.5, 116.7, 123.7, 134.5] |  | A[7] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 135 | s-b12t-c2 |  |  | 200 | 129 | 60% | name | 100 |  |  |  | ABOVE 100% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 136 | s-b12vit | pmol/l | pmol/l | 147 | 127 | 100% | name+unit+values | 0 | [201, 244, 289, 330, 359, 427, 505, 594, 877] |  | A[27] |  |  |  | Serum |  | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 137 | s-ch100mbl | % | % | 143 | 135 | 95% | name+unit+values | 0 | [1, 5, 28, 50, 83, 103, 117, 125, 145] |  |  |  |  |  | Serum |  | Complement mannose-binding lectin pathway [Actual/normal] in Serum |
| 138 | s-d-25-32 | nmol/l | nmol/l | 1987 | 1223 | 95% | name+unit+values | 0 | [43, 53, 60, 66, 72, 79, 85, 94, 108] | AF[50,] AM[50,] MF[50,] MM[50,] | N[246];A[241];L[24];H[14] |  |  |  | Serum |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 139 | s-d-25-32 |  |  | 110 | 106 | 5% | name+values | 31.82 | [39, 42, 47, 52, 63, 66, 76, 85, 101] | AF[50,] | A[16];H[10] |  |  |  | Serum |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 140 | s-w-o9.12 | titre | titre | 172 | 153 | 16% | name+unit+values | 0 | [80, 80, 80, 160, 160, 160, 160, 160, 320] | AF[,160] | N[20];A[20];H[9] |  |  |  | Serum |  | Salmonella typhi O Ab [Titer] in Serum by Agglutination |
| 141 | s-w-o9.12 |  |  | 886 | 843 | 84% | name | 97.18 |  | AF[,160] AM[,160] | N[178] | BELOW 96% |  |  | Serum |  | Salmonella typhi O Ab [Titer] in Serum by Agglutination |

