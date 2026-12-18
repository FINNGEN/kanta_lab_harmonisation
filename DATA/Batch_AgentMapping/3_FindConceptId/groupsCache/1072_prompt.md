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
Here is group 1072.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 5,430 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 5,430 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 315,360 |
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 3010380 | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3014973 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3014455 | Brucella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 12,220 |
| 3038177 | Helicobacter pylori Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 349,210 |
| 3032743 | Legionella sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 21494567 | Legionella sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3003633 | Ovomucoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 23,010 |
| 3014178 | Parietal cell Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 48,880 |
| 3010915 | Salmonella sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 0 |
| 3028544 | Salmonella sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 0 |
| 3015181 | Sulfatide IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.979 | 0 |
| 3030421 | Legionella pneumophila IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.978 | 0 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.974 | 362,220 |
| 3012304 | Borrelia burgdorferi Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 1,770 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.969 | 68,920 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 163,120 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,430 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 2,360 |
| 3034232 | Legionella pneumophila 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.964 | 0 |
| 3034239 | Legionella pneumophila 1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.964 | 0 |
| 3015547 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.962 | 250,920 |
| 3037040 | Brucella sp IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.961 | 0 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 3009011 | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 3011050 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.958 | 0 |
| 3035128 | Brucella sp Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.957 | 1,110 |
| 3006586 | Sulfatide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 0 |
| 3009618 | Salmonella sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.954 | 0 |
| 3012952 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.954 | 0 |
| 3045857 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3013058 | Helicobacter pylori IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 135,490 |
| 3017397 | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 40759268 | Parietal cell Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.950 | 0 |
| 3033976 | Brucella sp IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.949 | 0 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.949 | 0 |
| 1617047 | Legionella pneumophila IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.949 | 0 |
| 3035118 | Cow hair+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 8,100 |
| 3044763 | Cow epithelium+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 2,360 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 0 |
| 3042621 | Parietal cell IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.947 | 1,060 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 3008452 | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 1091099 | Spermatozoa IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.942 | 0 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 5,780 |
| 3037487 | Legionella pneumophila Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 0 |
| 3003492 | Sulfatide IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 2,297,670 |
| 3005939 | Borrelia burgdorferi IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.938 | 0 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 0 |
| 3050794 | Legionella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 1,220 |
| 3021526 | Borrelia burgdorferi Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 2,530 |
| 3034367 | Borrelia burgdorferi C6 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.936 | 555,580 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.936 | 190,210 |
| 40759574 | Cow dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.936 | 0 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 2,950 |
| 3003250 | Legionella pneumophila atypical IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 0 |
| 3007674 | Sulfatide Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 40761116 | Natalizumab Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 0 |
| 3011392 | Toxoplasma gondii Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 4,840 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 249,450 |
| 36204148 | Brucella sp Ab [Titer] in Serum by Plate agglutination | LOINC | TRUE | 1 | 0.932 | 0 |
| 3028146 | Bartonella henselae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.932 | 0 |
| 648561 | Borrelia burgdorferi IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.931 | 0 |
| 3038497 | Brucella sp Ab [Titer] in Serum by Tube agglutination | LOINC | TRUE | 1 | 0.931 | 0 |
| 3042321 | Cow dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3017697 | Brucella sp Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.930 | 0 |
| 645509 | Borrelia burgdorferi IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.930 | 0 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 0 |
| 3031815 | Borrelia burgdorferi IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.928 | 0 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 3020543 | Brucella melitensis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 0 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.928 | 0 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 4,940 |
| 3043988 | Spermatozoa IgG Ab [Presence] in Semen | LOINC | TRUE |  | 0.928 | 0 |
| 3023426 | Legionella longbeachae 2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 0 |
| 3022474 | Helicobacter pylori IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.927 | 9,400 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.926 | 79,990 |
| 3003802 | Brucella abortus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.926 | 0 |
| 648291 | Parietal cell Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3034844 | Toxoplasma gondii IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.926 | 34,720 |
| 3044713 | Legionella pneumophila 1+3+4+5+6+8 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3000412 | Legionella longbeachae 2 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.925 | 4,450 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3011166 | Borrelia burgdorferi Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.924 | 1,690 |
| 3027961 | Borrelia burgdorferi IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.924 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3016759 | Leptospira sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.924 | 5,170 |
| 3017816 | Listeria sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 3005572 | Legionella non-pneumophila Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 3044859 | Borrelia burgdorferi Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.923 | 0 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3049645 | Basement membrane zone Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.921 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 190,160 |
| 40759634 | Legionella pneumophila IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.921 | 0 |
| 3004597 | Sulfatide IgM Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 0 |
| 1616397 | Ovomucoid IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 434,680 |
| 3008717 | Parietal cell Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 28,580 |
| 3011945 | Helicobacter pylori IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 4,720 |
| 3014708 | Salmonella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3024995 | Toxoplasma gondii IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 27,570 |
| 3021885 | Legionella longbeachae 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 1616427 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 3032773 | Endomysium IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 1,640 |
| 3036308 | Sulfatide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 0 |
| 21491429 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.916 | 0 |
| 42529197 | Borrelia burgdorferi IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.915 | 0 |
| 37019604 | Brucella sp Ab [Titer] in Serum by Immunocapture agglutination | LOINC | TRUE | 1 | 0.914 | 0 |
| 3015707 | Borrelia burgdorferi IgM Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.914 | 1,720 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.914 | 7,420 |
| 647032 | Legionella sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3012459 | Borrelia burgdorferi IgA Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.913 | 0 |
| 647715 | Toxoplasma gondii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3000998 | Ovalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 21,300 |
| 3000174 | Borrelia burgdorferi IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.911 | 0 |
| 3045806 | Bartonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 2,490 |
| 3007440 | Rickettsia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 0 |
| 3011229 | Endomysium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 5,300 |
| 3045152 | Toxoplasma gondii IgM Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.908 | 0 |
| 3002580 | Cow epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 2,630 |
| 36305389 | Ustekinumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.906 | 2,010 |
| 645401 | Endomysium IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3036563 | Toxoplasma gondii Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.906 | 0 |
| 648063 | Borrelia burgdorferi IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 1091389 | Endomysium IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.906 | 0 |
| 3031704 | Borrelia burgdorferi IgG and IgM [Interpretation] in Cerebral spinal fluid | LOINC | TRUE |  | 0.904 | 0 |
| 646969 | Neuronal Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.904 | 0 |
| 647356 | Borrelia burgdorferi IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.903 | 0 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 414,710 |
| 645499 | Natalizumab Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3004238 | Bartonella henselae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 6,010 |
| 646508 | Rickettsia sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3038536 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 35,450 |
| 3026193 | Helicobacter pylori Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 4,800 |
| 3007566 | Smooth muscle Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 100,280 |
| 3014959 | Toxoplasma gondii IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 89,280 |
| 3021255 | Sulfatide IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 0 |
| 3027672 | Toxoplasma gondii IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 0 |
| 3004143 | Legionella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.898 | 2,080 |
| 3005475 | Toxoplasma gondii Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.898 | 2,610 |
| 649388 | Endomysium Ab [Measurement] in Serum | LOINC | FALSE |  | 0.897 | 0 |
| 3017421 | Leptospira sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.895 | 0 |
| 3008811 | Toxoplasma gondii Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.895 | 0 |
| 649002 | Toxoplasma gondii IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.894 | 0 |
| 645399 | Toxoplasma gondii IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 37170895 | Cow dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 3017304 | Leptospira sp Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.893 | 0 |
| 3041655 | Glomerular basement membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.893 | 1,600 |
| 3043348 | Spermatozoa IgG Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 3004664 | Listeria sp Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.893 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3032518 | Natalizumab Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.892 | 0 |
| 3014803 | Sulfate-3-Glucuronyl paragloboside IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 2,520 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3006862 | Bartonella henselae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.891 | 5,990 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 112,440 |
| 3015123 | Egg yolk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 46,600 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 229,430 |
| 3029612 | Listeria sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.890 | 0 |
| 3012767 | Neuronal Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 3008616 | Leptospira sp Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.889 | 0 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.888 | 1,540 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.887 | 85,270 |
| 3033181 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 3020326 | Toxoplasma gondii Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.887 | 0 |
| 648544 | Smooth muscle Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 3010737 | Cow whey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 9,680 |
| 3018001 | Oat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 64,180 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.886 | 0 |
| 3038943 | Toxoplasma gondii IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.886 | 31,440 |
| 645566 | Listeria sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 3033197 | Toxoplasma gondii IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 3037402 | Toxoplasma gondii Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.886 | 0 |
| 3021199 | Sulfatide IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.885 | 3,500 |
| 646367 | Leptospira sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.884 | 0 |
| 646536 | Toxoplasma gondii IgM Ab [Presence] in Serum by Immunoblot | LOINC | FALSE |  | 0.884 | 0 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 38,510 |
| 3002538 | Oyster IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 36,660 |
| 646100 | Domestic cow IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3035654 | Conalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 3027529 | Toxoplasma gondii IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 4,160 |
| 3046839 | Endomysium IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 8,420 |
| 37172404 | Toxoplasma gondii IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.882 | 0 |
| 36303653 | Glomerular basement membrane Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 0 |
| 3003721 | Smooth muscle Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 18,430 |
| 3007902 | Neuronal Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 0 |
| 3020961 | Endomysium IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.881 | 14,650 |
| 1091179 | Spermatozoa IgA+IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.880 | 0 |
| 3018885 | Parietal cell Ab [Presence] in Serum | LOINC | TRUE |  | 0.880 | 28,180 |
| 3051059 | Bartonella elizabethae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.879 | 0 |
| 3001217 | Legionella micdadei Ab [Presence] in Serum | LOINC | TRUE |  | 0.879 | 0 |
| 40761890 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.878 | 0 |
| 3050447 | Bartonella vinsonii berkhoffii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.878 | 0 |
| 3017095 | Rickettsia spotted fever group Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 0 |
| 648007 | Sulfatide IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.878 | 0 |
| 3039041 | Endomysium IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.877 | 0 |
| 3042689 | Endomysium IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 1,660 |
| 3010791 | Endomysium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 9,650 |
| 3018167 | Smooth muscle Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.877 | 65,460 |
| 3051620 | Helicobacter pylori IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.877 | 12,350 |
| 3011561 | Rickettsia sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 3005277 | Mitochondria Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.877 | 94,480 |
| 648480 | Parietal cell IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.876 | 0 |
| 3048246 | Bartonella vinsonii berkhoffii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.876 | 0 |
| 42870506 | Voltage-gated potassium channel Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.875 | 0 |
| 3011613 | Legionella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3003102 | Legionella bozemaniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3023813 | Salmon IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3021760 | Rickettsia rickettsii Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 0 |
| 3002044 | Basement membrane Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.875 | 2,230 |
| 3043528 | Bartonella sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 645126 | Helicobacter pylori Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 40771459 | Voltage-gated potassium channel Ab [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | pmol/L | 0.874 | 0 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.873 | 8,210 |
| 3048517 | Parietal cell IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.872 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.872 | 10,020 |
| 3053318 | Bartonella elizabethae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.872 | 0 |
| 3042824 | Spermatozoa IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 3006605 | Rickettsia typhus group Ab [Presence] in Serum | LOINC | TRUE |  | 0.871 | 0 |
| 3046837 | Bartonella sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 0 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 40763578 | Helicobacter pylori IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.869 | 0 |
| 1616512 | Necrotizing myopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.869 | 0 |
| 3027696 | Helicobacter pylori Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.868 | 0 |
| 3023871 | Helicobacter pylori IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.867 | 105,650 |
| 3010756 | Salmonella typhimurium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3046283 | Spermatozoa IgM Ab [Presence] in Semen | LOINC | TRUE |  | 0.867 | 0 |
| 3027753 | Salmonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 0 |
| 3011286 | Legionella sp Ab [Presence] in Serum --1st specimen | LOINC | TRUE |  | 0.866 | 0 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.866 | 0 |
| 3000782 | Legionella dumoffii Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 1989665 | Leptospira sp Ab panel - Serum by Agglutination | LOINC | TRUE |  | 0.865 | 0 |
| 3024874 | Legionella longbeachae 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3041082 | Glomerular basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.863 | 1,490 |
| 1469924 | Natalizumab Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.863 | 0 |
| 40770974 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.863 | 0 |
| 3017627 | Rickettsia spotted fever group Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.863 | 0 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 11,440 |
| 3035745 | Spermatozoa IgG Ab [Units/volume] in Semen | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 0 |
| 3017833 | Leptospira sp Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.861 | 1,380 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 1,130 |
| 3017915 | Endomysium Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.860 | 12,760 |
| 3009519 | Leptospira interrogans Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 0 |
| 1091215 | Spermatozoa IgA Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.860 | 0 |
| 3018388 | Rickettsia spotted fever group Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.858 | 0 |
| 3031103 | Voltage-gated potassium channel Ab [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.858 | 18,340 |
| 3014575 | Rickettsia honei Ab [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3043733 | Spermatozoa IgA Ab [Presence] in Semen | LOINC | TRUE |  | 0.856 | 0 |
| 3044036 | Mitochondria M4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3022357 | Leptospira sp Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.855 | 0 |
| 3965145 | Mitochondria M2-3E Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 0 |
| 3021808 | Rickettsia (Proteus OX2) Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 0 |
| 3007692 | Neuronal nuclear Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.852 | 1,020 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.852 | 2,400 |
| 3033682 | Smooth muscle Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.852 | 117,990 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 0 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 0 |
| 3005257 | Leptospira sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 0 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.849 | 9,080 |
| 3016156 | Mitochondria M2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.848 | 190,200 |
| 3964621 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.847 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.847 | 14,130 |
| 647800 | Salmonella sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.845 | 0 |
| 1091905 | Intercellular substance and basement membrane Ab.IgG panel - Serum | LOINC | TRUE |  | 0.844 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3013270 | Neuronal Ab [Units/volume] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 0 |
| 36304547 | Proteinase 3 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.841 | 0 |
| 3015577 | Salmonella paratyphi B H Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.841 | 0 |
| 3026305 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.841 | 0 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.840 | 0 |
| 40769532 | Skin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.839 | 0 |
| 40766043 | Proteinase 3 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 4,680 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.838 | 0 |
| 3010090 | Parietal cell Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.837 | 8,620 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 103,140 |
| 3000399 | Parietal cell IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.836 | 0 |
| 3017391 | Smooth muscle IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 3,450 |
| 3014978 | Shigella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 3049001 | Basement membrane zone Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 0 |
| 44805228 | Proteinase 3 IgG antibody measurement | SNOMED | TRUE |  | 0.835 | 0 |
| 3036071 | Salmonella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.835 | 0 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.834 | 0 |
| 3007165 | Listeria monocytogenes Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.831 | 0 |
| 3045090 | Basement membrane zone BP180 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.829 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.828 | 0 |
| 36660518 | Voltage-gated potassium channel Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | pmol/L | 0.828 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.828 | 138,650 |
| 647280 | Myositis specific Ab panel - Serum or Plasma | LOINC | FALSE |  | 0.827 | 0 |
| 3011745 | Borrelia burgdorferi Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.825 | 0 |
| 3012862 | Salmonella enteritidis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 0 |
| 37395368 | Serum adalimumab concentration | SNOMED | TRUE |  | 0.823 | 0 |
| 36306118 | Systemic sclerosis panel - Serum by Immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 3010217 | Salmonella typhi O D Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 0 |
| 1091682 | Intercellular substance and basement membrane Ab.IgA panel - Serum | LOINC | TRUE |  | 0.822 | 0 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 40760847 | Basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.820 | 0 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.820 | 0 |
| 3011207 | Borrelia burgdorferi Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.819 | 3,320 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.819 | 0 |
| 4215239 | Voltage gated potassium channel antibody level | SNOMED | TRUE |  | 0.818 | 0 |
| 37172580 | Skin basement membrane antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.818 | 0 |
| 648413 | Listeria monocytogenes Ab [Measurement] in Serum | LOINC | FALSE |  | 0.817 | 0 |
| 3039086 | Intercellular substance Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.817 | 0 |
| 3965878 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay --trough | LOINC | TRUE | mg/L | 0.817 | 0 |
| 37398886 | Serum adalimumab antibody concentration | SNOMED | TRUE |  | 0.816 | 0 |
| 648010 | Basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.815 | 0 |
| 37477044 | Borrelia burgdorferi antibody detected | SNOMED | FALSE |  | 0.815 | 0 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 13,420 |
| 3053270 | Smooth muscle IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.813 | 3,120 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 40766041 | Proteinase 3 Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.812 | 0 |
| 37172808 | Infliximab antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3050930 | Basement membrane zone BP180 IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 0.812 | 1,190 |
| 37395370 | Serum infliximab antibody concentration | SNOMED | TRUE |  | 0.812 | 0 |
| 3031962 | Borrelia burgdorferi 23kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.812 | 0 |
| 3002048 | Salmonella typhimurium Ab [Presence] in Serum | LOINC | TRUE |  | 0.811 | 0 |
| 4304816 | Measurement of proteinase 3 antibody | SNOMED | TRUE |  | 0.811 | 13,050 |
| 1469964 | Natalizumab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE |  | 0.811 | 0 |
| 3032999 | Listeria sp Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.811 | 0 |
| 36304315 | Certolizumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.810 | 0 |
| 3026240 | Neuronal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.810 | 0 |
| 3008016 | Salmonella enteritidis IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.809 | 0 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.808 | 0 |
| 3014277 | Listeria monocytogenes Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.808 | 0 |
| 3024608 | Listeria sp Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.805 | 0 |
| 646079 | Neuronal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.804 | 0 |
| 37395369 | Serum infliximab concentration | SNOMED | TRUE |  | 0.803 | 0 |
| 3021117 | Striated muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.802 | 25,620 |
| 37173378 | Listeria spp antibody in serum qualitative result | SNOMED | TRUE |  | 0.800 | 0 |
| 3021115 | Voltage-gated calcium channel Ab [Presence] in Serum | LOINC | TRUE |  | 0.800 | 1,770 |
| 21494149 | Actin smooth muscle IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 0 |
| 3001432 | Salmonella paratyphi A O Ab [Presence] in Serum | LOINC | TRUE |  | 0.796 | 0 |
| 649324 | Intercellular substance Ab [Measurement] in Serum | LOINC | FALSE |  | 0.793 | 0 |
| 3012432 | Epidermis Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.791 | 1,350 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.790 | 0 |
| 3007670 | Neutrophil Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.790 | 0 |
| 37172995 | Adalimumab antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.789 | 0 |
| 3025275 | Neuronal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.786 | 0 |
| 1617124 | Voltage-gated potassium channel IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.785 | 0 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.785 | 9,620 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.782 | 8,090 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.782 | 109,190 |
| 1616798 | Myasthenia gravis and Lambert-Eaton syndrome autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.779 | 0 |
| 3008980 | Intercellular substance Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.778 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.778 | 2,900 |
| 40760154 | Cow milk Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.778 | 0 |
| 4197865 | Skin basement membrane antibody measurement | SNOMED | TRUE |  | 0.778 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 13,030 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.776 | 0 |
| 40758526 | Short myasthenia gravis panel - Serum | LOINC | TRUE |  | 0.772 | 0 |
| 1091744 | Intercellular substance IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.772 | 0 |
| 3017718 | Erythrocyte Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.771 | 57,950 |
| 1092433 | Intercellular substance IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.769 | 0 |
| 3027063 | Neuronal Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.767 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.763 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.763 | 0 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.763 | 2,420 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.759 | 29,030 |
| 36769716 | Celiac disease | Cancer Modifier | TRUE |  | 0.757 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.757 | 27,120 |
| 44806086 | Voltage-gated potassium channel IgG antibody measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 3046921 | Lymphocyte Ab [Units/volume] in Serum by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.756 | 35,360 |
| 3016071 | Platelet Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.756 | 3,230 |
| 3040470 | HLA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.755 | 0 |
| 3043254 | Apple IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.754 | 0 |
| 3024013 | HLA-DR [Units/volume] in Leukocytes | LOINC | TRUE | 10*3.[arb'U]/L | 0.753 | 0 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.752 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.748 | 2,040 |
| 40764093 | Cow milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.746 | 0 |
| 3013968 | Basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.744 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.744 | 0 |
| 3002842 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.742 | 1,190 |
| 37019599 | Basement membrane zone BP180 and BP230 IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.742 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.742 | 83,730 |
| 4266627 | Allergen specific IgE antibody measurement, IP type | SNOMED | TRUE |  | 0.740 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.739 | 0 |
| 1176416 | Thymoma and myasthenia gravis antibody panel - Serum | LOINC | TRUE |  | 0.739 | 0 |
| 3046226 | Neutrophil Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.738 | 0 |
| 3023232 | Voltage-gated calcium channel Ab [Moles/volume] in Serum | LOINC | TRUE | fmol/L | 0.738 | 8,500 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.737 | 2,510 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.737 | 375,926,800 |
| 4018041 | Allergen specific IgE antibody measurement | SNOMED | TRUE |  | 0.736 | 10,730 |
| 40764085 | Vanilla IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.734 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.733 | 0 |
| 3029658 | Miscellaneous allergen IgG Ab [Identifier] in Serum | LOINC | TRUE |  | 0.733 | 0 |
| 3039530 | Alternaria alternata IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.733 | 0 |
| 3016421 | Alpha fucosidase [Units/volume] in Leukocytes | LOINC | TRUE |  | 0.733 | 0 |
| 40764099 | Egg white IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.732 | 0 |
| 43055089 | Myosin Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.732 | 0 |
| 4014759 | Allergen specific antibody measurement | SNOMED | TRUE |  | 0.731 | 0 |
| 1175673 | Myeloperoxidase Ab.IgG and Proteinase 3 Ab.IgG Panel - Serum | LOINC | TRUE |  | 0.731 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.731 | 0 |
| 3050765 | Latex IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.731 | 0 |
| 4133679 | Serum voltage-gated potassium channel antibody measurement | SNOMED | TRUE |  | 0.726 | 0 |
| 3001679 | Cow milk boiled IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.722 | 2,370 |
| 3036743 | Cow milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.715 | 2,760 |
| 1988259 | Voltage-gated calcium channel Ab [Moles/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | pmol/L | 0.714 | 0 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.710 | 280,480 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.702 | 0 |
| 40759355 | Cow milk IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.696 | 0 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.695 | 0 |
| 40763605 | Interferon.beta 1a Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.691 | 0 |
| 40764096 | Goat milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.690 | 0 |
| 3024423 | Cow milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.688 | 0 |
| 3041069 | Gliadin Ab [Presence] in Serum | LOINC | TRUE |  | 0.685 | 0 |
| 3018327 | Chicken serum Ab [Presence] in Serum | LOINC | TRUE |  | 0.682 | 0 |
| 3017317 | Gliadin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.677 | 15,150 |
| 40761056 | Cow whey IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.676 | 0 |
| 3049741 | Aquaporin 4 water channel IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.668 | 4,900 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.667 | 2,500 |
| 3017830 | Gliadin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.666 | 14,400 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.663 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.659 | 0 |
| 40764031 | Gluten IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.658 | 0 |
| 40766151 | Gliadin peptide+tissue transglutaminase IgA+IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.658 | 19,090 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.621 | 0 |
| 3033740 | Microorganism or agent identified in Specimen | LOINC | TRUE |  | 0.607 | 132,650 |
| 3012013 | Amoeba identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.597 | 0 |
| 37020422 | Microorganism gene detected [Presence] by Molecular method | LOINC | TRUE |  | 0.596 | 0 |
| 3034384 | Amoeba identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.581 | 0 |
| 37020700 | Microorganism resistance mutation detected [Presence] by Molecular method | LOINC | TRUE |  | 0.575 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3220 | -cnab |  |  | 103 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | Neuronal Ab |
| 3221 | -mikrobi-x,vasta-aineet |  |  | 331 | 189 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism Ab |
| 3222 | allergeeni,igevasta-aineet |  |  | 253 | 48 | 100% | name | 100 |  |  |  |  |  |  |  |  | Allergen IgE Ab |
| 3223 | borrelia,vasta-aineet |  |  | 284 | 219 | 100% | name | 100 |  |  | N[26] |  |  |  |  |  | Borrelia burgdorferi Ab |
| 3224 | infliksimabi,vasta-aineet |  |  | 112 | 67 | 100% | name | 100 |  |  |  | BELOW 8% |  |  |  |  | Infliximab Ab |
| 3225 | keliakiavasta-aineet |  |  | 299 | 283 | 100% | name | 100 |  |  |  |  |  |  |  |  | Celiac disease Ab |
| 3226 | li-borrabg | u | u | 188 | 180 | 3% | name+unit+values | 0 | [6, 8, 9, 14, 30, 90, 166, 432, 2240] |  | H[172] |  | Li-Borrelia, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3227 | li-borrabg | wme | wme | 251 | 236 | 4% | name+unit+values | 0 | [4, 4, 5, 7, 11, 23, 62, 130, 984] | AF[,3] AM[,3] MM[,3] | N[11];A[155];H[71] |  | Li-Borrelia, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3228 | li-borrabg |  |  | 5488 | 5083 | 92% | name | 99.87 |  | AF[,3] AM[,3] MF[,3] MM[,3] | N[935];A[28] | POS 1%, NEG 49%, ABOVE <1%, BELOW 45% | Li-Borrelia, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab in Cerebral spinal fluid |
| 3229 | li-borrabm | wme | wme | 125 | 118 | 2% | name+unit+values | 0 | [4, 5, 6, 8, 10, 13, 18, 114, 358] | AF[,3] AM[,3] | A[80];H[37] |  | Li-Borrelia, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgM Ab [Units/volume] in Cerebral spinal fluid |
| 3230 | li-borrabm |  |  | 5689 | 5290 | 96% | name | 99.81 |  | AF[,3] AM[,3] MF[,3] MM[,3] | N[1086];A[17] | POS <1%, NEG 58%, BELOW 37% | Li-Borrelia, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgM Ab in Cerebral spinal fluid |
| 3231 | li-borrelia,iggvasta-aineet |  |  | 105 | 98 | 83% | name | 100 |  |  |  | BELOW 14% |  |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgG Ab in Cerebral spinal fluid |
| 3232 | li-borrelia,igmvasta-aineet |  |  | 119 | 111 | 94% | name | 100 |  |  |  | NEG 13% |  |  | Cerebrospinal fluid |  | Borrelia burgdorferi IgM Ab in Cerebral spinal fluid |
| 3233 | li-cnab |  |  | 277 | 269 | 100% | name | 100 |  |  |  | NEG 7% | Li-Neuronaaliset vasta-aineet |  | Cerebrospinal fluid |  | Neuronal Ab in Cerebral spinal fluid |
| 3234 | li-kkab |  |  | 128 | 124 | 100% | name | 100 |  |  |  | NEG 60%, BELOW 30% | Li-Kaliumkanava (VGKC), vasta-aineet |  | Cerebrospinal fluid |  | Voltage-gated potassium channel Ab in Cerebral spinal fluid |
| 3235 | proteinaasi3,vasta-aineet |  |  | 146 | 108 | 100% | name | 100 |  |  | N[15] |  |  |  |  |  | Proteinase 3 Ab |
| 3236 | s-adaliab | au/ml | au/ml | 268 | 210 | 11% | name+unit+values | 1.12 | [4.7, 14, 21, 36.4, 44, 61.8, 110, 180, 366.8] |  | A[86];H[57] |  | S -Adalimumabi, vasta-aineet |  | Serum |  | Adalimumab Ab [Units/volume] in Serum |
| 3237 | s-adaliab |  |  | 2255 | 1311 | 89% | name | 99.42 |  | AM[,12] | N[283];A[46];H[21] | ABOVE 3%, BELOW 42% | S -Adalimumabi, vasta-aineet |  | Serum |  | Adalimumab Ab in Serum |
| 3238 | s-bartab |  |  | 434 | 416 | 95% | name | 100 |  |  | N[143] | BELOW 96% | S -Bartonella, vasta-aineet |  | Serum |  | Bartonella sp Ab [Titer] in Serum |
| 3239 | s-borrelia,iggvasta-aineet | au/ml | au/ml | 173 | 155 | 14% | name+unit+values | 0 | [12, 16, 21, 33, 44, 54, 73, 107, 157] |  | A[112] |  |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 3240 | s-borrelia,iggvasta-aineet |  |  | 1082 | 976 | 85% | name | 100 |  | AF[0,4] AM[0,4] | N[123];A[34] | NEG 17%, ABOVE 3%, BELOW 40% |  |  | Serum |  | Borrelia burgdorferi IgG Ab in Serum |
| 3241 | s-borrelia,igmvasta-aineet | au/ml | au/ml | 113 | 102 | 9% | name+unit+values | 0 | [6, 9, 11, 19, 22, 25, 31, 46, 81] |  | N[12];A[58] |  |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 3242 | s-borrelia,igmvasta-aineet |  |  | 1060 | 949 | 89% | name | 100 |  | AF[0,18] | N[30];A[9] | POS 4%, NEG 35%, ABOVE 1%, BELOW 15% |  |  | Serum |  | Borrelia burgdorferi IgM Ab in Serum |
| 3243 | s-borreliaigg,vasta-aineet |  |  | 224 | 173 | 91% | name | 100 |  |  | N[13] | BELOW 93% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 3244 | s-borreliaigm,vasta-aineet |  |  | 247 | 187 | 100% | name | 100 |  |  | N[13] | POS 11%, NEG 76% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 3245 | s-brucab |  |  | 259 | 221 | 92% | name | 100 |  |  | N[111] | NEG 2%, BELOW 85% | S -Brucella, vasta-aineet |  | Serum |  | Brucella sp Ab [Titer] in Serum |
| 3246 | s-endomysium,iggvasta-aineet |  |  | 271 | 265 | 100% | name | 100 |  |  | N[26] | NEG 61% |  |  | Serum |  | Endomysium IgG Ab in Serum |
| 3247 | s-endomysium,vasta-aineet |  |  | 130 | 124 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Endomysium Ab in Serum |
| 3248 | s-gbmab | u/ml | u/ml | 167 | 44 | 3% | name+unit | 19.16 |  | AM[,7] | A[109];H[20] |  | S -Glomerulustyvikalvo, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 3249 | s-gbmab |  |  | 5647 | 4534 | 97% | name | 100 |  | AF[,7] AM[,7] | N[1634] | NEG <1%, BELOW 93% | S -Glomerulustyvikalvo, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 3250 | s-glomerulustyvikalvo,vasta-aineet |  |  | 266 | 238 | 100% | name | 100 |  |  | N[8] | BELOW 48% |  |  | Serum |  | Glomerular basement membrane Ab in Serum |
| 3251 | s-helicobakt.vasta-ainee |  |  | 349 | 345 | 100% | name | 100 |  |  |  | NEG 80% |  |  | Serum |  | Helicobacter pylori Ab [Presence] in Serum |
| 3252 | s-ihonepiteelinvasta-aineet(tyvik.+välia.) |  |  | 144 | 139 | 100% | name | 100 |  |  | N[28] |  |  |  | Serum |  | Skin basement membrane zone and intercellular substance Ab panel - Serum |
| 3253 | s-ihotab | titre | titre | 423 | 252 | 11% | name+unit+values | 0.24 | [10, 40, 50, 80, 200, 200, 200, 1280, 1280] | AF[,10] AM[,10] | N[8];A[237];H[132] |  | S -Ihon epiteelin tyvikalvon vasta-aineet |  | Serum |  | Skin basement membrane zone Ab [Titer] in Serum |
| 3254 | s-ihotab |  |  | 3383 | 2776 | 89% | name | 99.02 |  | AF[,10] AM[,10] | N[989];A[36];H[26] | NEG 38%, ABOVE <1%, BELOW 58% | S -Ihon epiteelin tyvikalvon vasta-aineet |  | Serum |  | Skin basement membrane zone Ab [Titer] in Serum |
| 3255 | s-ihovab | titre | titre | 326 | 249 | 9% | name+unit+values | 0 | [10, 10, 40, 40, 50, 50, 80, 200, 200] | AF[,10] AM[,10] | N[10];A[174];H[69] |  | S -Ihon epiteelin väliaineen vasta-aineet |  | Serum |  | Skin intercellular substance Ab [Titer] in Serum |
| 3256 | s-ihovab |  |  | 3380 | 2701 | 91% | name | 99.32 |  | AF[,10] AM[,10] | N[1053];A[15] | NEG 37%, BELOW 61% | S -Ihon epiteelin väliaineen vasta-aineet |  | Serum |  | Skin intercellular substance Ab [Titer] in Serum |
| 3257 | s-infliab | au/ml | au/ml | 450 | 294 | 9% | name+unit+values | 0.67 | [7.4, 15, 23, 35, 55, 77, 123.1, 192.5, 366] | AF[,12] AM[,12] | A[225];H[87] |  | S -Infliksimabi, vasta-aineet |  | Serum |  | Infliximab Ab [Units/volume] in Serum |
| 3258 | s-infliab |  |  | 4601 | 1664 | 91% | name | 100 |  | AF[,12] AM[,12] MF[,12] MM[,12] | N[792];A[58];H[11] | ABOVE <1%, BELOW 28% | S -Infliksimabi, vasta-aineet |  | Serum |  | Infliximab Ab in Serum |
| 3259 | s-infliksimabi,vasta-aineet |  |  | 113 | 86 | 84% | name | 100 |  |  |  | BELOW 24% |  |  | Serum |  | Infliximab Ab in Serum |
| 3260 | s-kkab |  |  | 274 | 255 | 79% | name | 100 |  |  | N[18] | NEG 47%, BELOW 36% | S -Kaliumkanava (VGKC), vasta-aineet |  | Serum |  | Voltage-gated potassium channel Ab in Serum |
| 3261 | s-legiab |  |  | 471 | 419 | 100% | name | 100 |  |  | N[75] |  | S -Legionella, vasta-aineet |  | Serum |  | Legionella sp Ab in Serum |
| 3262 | s-legiabg |  |  | 376 | 340 | 97% | name | 100 |  |  | N[72] | POS 6%, NEG 79%, BELOW 8% | S -Legionella, IgG-vasta-aineet |  | Serum |  | Legionella sp IgG Ab [Presence] in Serum |
| 3263 | s-legiabm |  |  | 386 | 350 | 100% | name | 96.11 |  |  | N[67] | POS 4%, NEG 86% | S -Legionella, IgM-vasta-aineet |  | Serum |  | Legionella sp IgM Ab [Presence] in Serum |
| 3264 | s-lehmhie | u/ml | u/ml | 102 | 94 | 57% | name+unit+values | 0 | [0, 0.01, 0.02, 0.03, 0.05, 0.13, 0.33, 0.49, 1.5] | AF[,0.35] | N[21];A[19];H[7] |  | S -Lehmän hilse (e4), IgE-vasta-aineet |  | Serum |  | Cow dander IgE Ab [Units/volume] in Serum |
| 3265 | s-leptab |  |  | 115 | 97 | 100% | name | 100 |  |  | N[7] | NEG 9% | S -Leptospira, vasta-aineet |  | Serum |  | Leptospira sp Ab in Serum |
| 3266 | s-listab |  |  | 128 | 94 | 100% | name | 100 |  |  |  | NEG 59% | S -Listeria, vasta-aineet |  | Serum |  | Listeria sp Ab in Serum |
| 3267 | s-maitab |  |  | 241 | 238 | 100% | name | 100 |  |  |  |  | S -Lehmänmaito, vasta-aineet |  | Serum |  | Cow milk Ab in Serum |
| 3268 | s-mitokondria,vasta-aineet |  |  | 308 | 295 | 98% | name | 100 |  | AF[,40] | N[29] | NEG 22%, BELOW 9% |  |  | Serum |  | Mitochondrial Ab in Serum |
| 3269 | s-myosiittitutkimus,vasta-aineet |  |  | 337 | 297 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Myositis Ab panel - Serum |
| 3270 | s-natsuab |  |  | 331 | 131 | 100% | name | 100 |  |  | N[58] | NEG 79%, BELOW 18% | S -Natalitsumabi, vasta-aineet |  | Serum |  | Natalizumab Ab in Serum |
| 3271 | s-ovomukoidi,ige-vasta-aineet |  |  | 102 | 102 | 100% | name | 100 |  |  |  | BELOW 76% |  |  | Serum |  | Ovomucoid IgE Ab [Units/volume] in Serum |
| 3272 | s-psolab |  |  | 496 | 432 | 83% | name | 96.98 |  | AF[,7] | N[113];A[20];H[11] | POS 5%, NEG 18%, ABOVE 3%, BELOW 68% | S -Parietaalisolu, vasta-aineet |  | Serum |  | Parietal cell Ab [Units/volume] in Serum |
| 3273 | s-rickab |  |  | 120 | 104 | 100% | name | 100 |  |  | N[9] |  | S -Rickettsia, vasta-aineet |  | Serum |  | Rickettsia sp Ab in Serum |
| 3274 | s-salmaba |  |  | 227 | 222 | 97% | name | 100 |  | AF[0,4000] AM[,4000] | N[29] | NEG 46%, BELOW 52% | S -Salmonella, IgA-vasta-aineet |  | Serum |  | Salmonella sp IgA Ab [Units/volume] in Serum |
| 3275 | s-salmabg |  |  | 232 | 226 | 100% | name | 100 |  | AF[0,4000] AM[,4000] | N[31] | NEG 45%, BELOW 52% | S -Salmonella, IgG-vasta-aineet |  | Serum |  | Salmonella sp IgG Ab [Units/volume] in Serum |
| 3276 | s-salmabm |  |  | 203 | 199 | 86% | name | 100 |  | AF[0,4000] AM[,4000] | N[24] | NEG 51%, BELOW 43% | S -Salmonella, IgM-vasta-aineet |  | Serum |  | Salmonella sp IgM Ab in Serum |
| 3277 | s-sileälihas,vasta-aineet |  |  | 270 | 262 | 89% | name | 100 |  | AF[,80] | N[20] | NEG 24%, BELOW 6% |  |  | Serum |  | Smooth muscle Ab in Serum |
| 3278 | s-skleroderma,vasta-aineet |  |  | 123 | 88 | 66% | name | 100 |  |  |  | BELOW 47% |  |  | Serum |  | Scleroderma Ab in Serum |
| 3279 | s-toxoplasma,iggvasta-aineet |  |  | 144 | 130 | 96% | name | 100 |  |  | N[6] | NEG 61%, BELOW 6% |  |  | Serum |  | Toxoplasma gondii IgG Ab in Serum |
| 3280 | s-toxoplasma,igmvasta-aineet |  |  | 145 | 131 | 100% | name | 100 |  |  | N[6] |  |  |  | Serum |  | Toxoplasma gondii IgM Ab in Serum |
| 3281 | s-toxoplasma,vasta-aineet |  |  | 144 | 130 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  | Toxoplasma gondii Ab in Serum |
| 3282 | s-ustekab |  |  | 310 | 162 | 100% | name | 100 |  |  | N[50];A[15] | BELOW 93% | S -Ustekinumabi, vasta-aineet |  | Serum |  | Ustekinumab Ab [Units/volume] in Serum |
| 3283 | sp-sperabg |  |  | 114 | 114 | 100% | name | 100 |  |  |  |  | Sp-Siittiö, IgG-vasta-aineet |  | Sperm / semen |  | Spermatozoa IgG Ab in Semen |
| 3284 | sulfatidi,igmvasta-aineet | e6/l | e6/l | 247 | 209 | 43% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 4] |  |  |  |  |  |  |  | Sulfatide IgM Ab [Units/volume] |
| 3285 | sulfatidi,igmvasta-aineet |  |  | 331 | 285 | 57% | name+values | 2.42 | [0, 0, 0, 0, 0, 0, 1, 2, 4] | AF[,10] AM[,10] | N[315];H[8] |  |  |  |  |  | Sulfatide IgM Ab [Units/volume] |
| 3286 | valkosolu,vasta-aineet, |  |  | 182 | 108 | 83% | name | 100 |  |  | N[111] | BELOW 100% |  |  |  |  | Leukocyte Ab [Units/volume] |
| 3287 | vedolitsumabi,vasta-aineet |  |  | 114 | 87 | 100% | name | 100 |  |  | N[45] |  |  |  |  |  | Vedolizumab Ab |

