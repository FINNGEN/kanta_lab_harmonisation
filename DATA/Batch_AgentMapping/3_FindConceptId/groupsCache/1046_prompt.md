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
Here is group 1046.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 1.000 | 18,841,060 |
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 487,440 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 373,340 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 184,260 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3003888 | Timothy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 340,140 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 500,840 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 15,520 |
| 40765197 | Candida sp DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 202,810 |
| 3035457 | Cefaclor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 4,550 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 12,060 |
| 3044316 | Mercury [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 40765198 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 188,060 |
| 43533860 | Galactose-alpha-1,3-galactose (Alpha-Gal) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.979 | 24,840 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.977 | 63,620 |
| 42870561 | Candida albicans DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.977 | 577,530 |
| 3051409 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.971 | 0 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 90,660 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 13,560 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.965 | 72,770 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 78,960 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.960 | 8,710 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3015137 | Wheat dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.958 | 12,450,240 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 647346 | Codfish IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.955 | 0 |
| 3026097 | Wheat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 2,330 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.953 | 0 |
| 43055022 | Candida tropicalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.953 | 157,120 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 43055122 | Candida parapsilosis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.952 | 128,920 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.949 | 17,550 |
| 645764 | Timothy IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 3016358 | Codfish IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.948 | 85,900 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 43055021 | Candida lusitaniae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.947 | 36,170 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 144,770 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.946 | 13,850 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 43055020 | Candida krusei DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.945 | 51,850 |
| 648440 | Wheat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.944 | 5,787,200 |
| 37020466 | Trichomonas vaginalis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 1988702 | Alpha-1-Microglobulin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.940 | 0 |
| 42870562 | Candida glabrata DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 653,050 |
| 3002329 | Wheat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,060 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 250,340 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 174,410 |
| 37020981 | Trichomonas vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,310 |
| 3044311 | Mercury [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 214,350 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.935 | 138,440 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.935 | 0 |
| 1175208 | Trichomonas vaginalis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 1761788 | Trichomonas vaginalis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 37020653 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.933 | 0 |
| 3044297 | Cefaclor IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 3016377 | Wheat Bran IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 6,220 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3015468 | Gliadin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.931 | 143,310 |
| 40765808 | Cat dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 0.929 | 0 |
| 37020469 | Candida sp DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.929 | 0 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3965481 | Candida glabrata+krusei DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.927 | 1,480 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 3027827 | Cultivated Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 57,540 |
| 42868639 | Trichomonas vaginalis rRNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.926 | 48,280 |
| 40759331 | Cat dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.925 | 0 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.924 | 0 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.924 | 7,100 |
| 3012530 | Timothy IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 4,910 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.923 | 25,290 |
| 1469742 | Trichomonas vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 2,710 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 31,460 |
| 21494261 | Hazelnut recombinant (rCor a) 14 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 13,680 |
| 3035514 | Cat dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 40761847 | Hazelnut recombinant (rCor a) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 13,890 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.914 | 2,520 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.912 | 93,320 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 645137 | Codfish IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.912 | 0 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.909 | 0 |
| 40757275 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by Probe with signal amplification | LOINC | TRUE |  | 0.909 | 73,020 |
| 647451 | Wheat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.908 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.907 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 40767664 | Hazelnut recombinant (rCor a) 1.0401 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.907 | 0 |
| 3034610 | Cladosporium cladosporioides IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.907 | 0 |
| 3039291 | Wheat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 3043915 | Codfish IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 42870531 | Hazelnut recombinant (rCor a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 13,920 |
| 40767668 | Hazelnut recombinant (rCor a) 1.0101 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 0 |
| 21492476 | Cat dander native (nFel d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,600 |
| 3012418 | Timothy IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 0 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.903 | 24,710 |
| 3006843 | Mercury [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.902 | 11,900 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 18,760 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 40766203 | Codfish recombinant (rGad c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 3020030 | Yeast [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.901 | 0 |
| 3049220 | Codfish IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.901 | 4,730 |
| 3015440 | Wheat Stem Rust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 40764057 | Timothy IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3012178 | Ethanol [Mass/volume] in Exhaled gas | LOINC | TRUE | mg/L | 0.899 | 25,840 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 40759349 | Codfish IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.897 | 0 |
| 40759814 | Cephalexin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 3030402 | Cephalosporin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 1,180 |
| 40764029 | Codfish IgG Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 3046986 | Leukocytes [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.892 | 0 |
| 3048267 | Leukocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.892 | 38,800 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3019999 | Cat serum albumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 1,620 |
| 3035741 | Cefuroxime IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3035067 | Mercury [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.888 | 0 |
| 3034773 | Microscopic observation [Identifier] in Vaginal fluid by Non-gynecological cytology method | LOINC | TRUE |  | 0.887 | 0 |
| 3025643 | Ethanol [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.887 | 464,420 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 0 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 21494480 | Alcohol intake panel | LOINC | TRUE |  | 0.886 | 0 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 645361 | Hazelnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.884 | 0 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.884 | 76,162,200 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 0.881 | 407,178,970 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.879 | 136,390 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 8,190 |
| 37170500 | Cat dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.876 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 6,797,280 |
| 40763957 | Albumin [Mass/volume] in Urine from Fetus | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3026610 | Fish IgE Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.875 | 6,420 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.874 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.874 | 0 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.874 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 1617385 | Cephalothin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3012326 | Beta galactosidase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 3011492 | Wormwood IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 26,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3044591 | Timothy recombinant (rPhl p) 12 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3046989 | Yeast [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.870 | 0 |
| 3007953 | Mercury [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.869 | 21,740 |
| 3030015 | Alpha-2-Macroglobulin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.868 | 0 |
| 21493135 | Timothy IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.868 | 0 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.867 | 50,450 |
| 3001057 | Microscopic observation [Identifier] in Genital mucus by Gram stain | LOINC | TRUE |  | 0.866 | 0 |
| 40759829 | Clarithromycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3001389 | Timothy recombinant (rPhl p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.865 | 1,936,440 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.865 | 0 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.864 | 111,620 |
| 3007438 | Timothy recombinant (rPhl p) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.863 | 20,960 |
| 3035897 | Timothy recombinant (rPhl p) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.862 | 2,866,830 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 40759815 | Cloxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.858 | 42,010 |
| 3052318 | Alpha-1-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 37208769 | Globulin mass concentration in serum | SNOMED | TRUE |  | 0.858 | 0 |
| 3032127 | Clindamycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 37170979 | Cefaclor specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 3035060 | Mercury [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.856 | 1,500 |
| 3000130 | Microscopic observation [Identifier] in Cervix by KOH preparation | LOINC | TRUE |  | 0.856 | 0 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.856 | 185,449,030 |
| 3027970 | Globulin [Mass/volume] in Serum by calculation | LOINC | TRUE | g/L | 0.855 | 82,530,300 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.853 | 12,293,620 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.853 | 300,519,620 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.851 | 1,355,120 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.850 | 0 |
| 647156 | Mercury [Measurement] in Urine | LOINC | FALSE |  | 0.850 | 0 |
| 3019781 | Globulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.850 | 9,140 |
| 46235212 | Alpha-1-acid glycoprotein/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.850 | 0 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3039057 | Leukocytes [#/area] in Stool by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.850 | 21,750 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 40758441 | Yeast.pseudohyphae [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.849 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 42,560 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.847 | 5,620,990 |
| 3022011 | Globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.846 | 70,590 |
| 37161369 | Mercury molar concentration in urine | SNOMED | TRUE |  | 0.845 | 0 |
| 3019460 | Gelatin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 2,260 |
| 3039920 | Leukocytes [#/area] in Cervix by Wet preparation | LOINC | TRUE | /[HPF] | 0.844 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.841 | 14,770 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.840 | 0 |
| 40759998 | Lactose IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3030714 | Food Allergen Mix 27 (Hazelnut+Codfish+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3003576 | Lamb IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 20,830 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3049075 | Bacterial vaginosis whiff test [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.836 | 0 |
| 46237005 | Alpha-1-Microglobulin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 3019466 | Alpha aminoadipate/Creatinine [Ratio] in Urine | LOINC | TRUE | mmol/kg | 0.835 | 1,120 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.835 | 414,710 |
| 3008227 | Lactalbumin alpha IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.834 | 29,340 |
| 3033893 | Apple IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.834 | 68,200 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.833 | 6,330 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.832 | 520,380 |
| 3005584 | Leukocytes [#/area] in Nose by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.831 | 0 |
| 37151762 | Mercury molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.831 | 0 |
| 42870567 | Bacterial vaginosis [Interpretation] in Vaginal fluid Qualitative | LOINC | TRUE |  | 0.831 | 1,444,340 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.829 | 29,270 |
| 646324 | Alpha-1-Microglobulin [Measurement] in Urine | LOINC | FALSE |  | 0.829 | 0 |
| 3007437 | Mercury [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 1091963 | Bacterial vaginosis associated bacterium 2 DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.828 | 0 |
| 40759599 | Ethanol [Mass/volume] in Blood by Gas chromatography | LOINC | TRUE | mg/L | 0.828 | 11,300 |
| 3004068 | Alpha aminoadipate/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.828 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.826 | 3,590 |
| 3026229 | Ethanol [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.825 | 3,190 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.821 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.819 | 61,170 |
| 36032273 | Leukocytes [#/area] in Prostatic fluid by Light microscopy | LOINC | TRUE | 1 | 0.819 | 0 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.817 | 14,660 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.813 | 216,800 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.813 | 0 |
| 4057873 | Ethanol measurement, breath | SNOMED | TRUE |  | 0.813 | 958,530 |
| 3010641 | Ethanol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.813 | 7,633,380 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.810 | 0 |
| 3030889 | Ethanol [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.810 | 1,270 |
| 3027686 | Food Allergen Mix A (Peanut+Cow milk+Egg white+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.806 | 0 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.805 | 2,560,900 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.805 | 0 |
| 3044922 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.804 | 0 |
| 3029658 | Miscellaneous allergen IgG Ab [Identifier] in Serum | LOINC | TRUE |  | 0.804 | 0 |
| 42528735 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.803 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.802 | 0 |
| 37172779 | Ethanol mass concentration in blood | SNOMED | TRUE |  | 0.802 | 0 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.802 | 2,520,530 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.800 | 7,890 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.798 | 0 |
| 3965553 | Epidermal Allergen Mix (Dog dander+Cat epithelium+Horse dander) Ab.IgE panel - Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 3009176 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.797 | 0 |
| 3034835 | Trichomonas vaginalis [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.794 | 25,230 |
| 3016106 | Ethanol [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.792 | 26,390 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.788 | 0 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.782 | 18,510 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.779 | 10,280 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.778 | 1,410 |
| 645410 | Ethanol [Measurement] in Blood | LOINC | FALSE |  | 0.777 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.776 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.771 | 160,480 |
| 3048268 | PT and aPTT and Fibrinogen panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.769 | 0 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.769 | 3,570 |
| 1259518 | Bacterial vaginosis RNA [Presence] in Vagina by Probe with amplification | LOINC | TRUE |  | 0.768 | 0 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.766 | 1,444,220 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.765 | 0 |
| 1091658 | Atopobium vaginae DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.764 | 0 |
| 3036372 | Blood group antibody screen.cell III [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.760 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.757 | 82,760 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.756 | 0 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.756 | 11,540 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.754 | 2,990 |
| 3052310 | Blood group antibody screen [Presence] in Serum or Plasma --after transfusion reaction | LOINC | TRUE |  | 0.752 | 1,090 |
| 42870565 | Bacterial vaginosis associated bacterium 2 DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.751 | 586,020 |
| 44792140 | Single alcohol screening questionnaire | SNOMED | TRUE |  | 0.750 | 0 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.746 | 11,020 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.745 | 11,540 |
| 43055495 | Intrinsic coagulation factor activity 4 panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.744 | 0 |
| 43055496 | Extrinsic coagulation factor activity 4 panel - Platelet poor plasma | LOINC | TRUE |  | 0.743 | 0 |
| 4062656 | Alcohol consumption screening | SNOMED | TRUE |  | 0.742 | 4,185,180 |
| 44806202 | Alcohol and glycol screening test | SNOMED | TRUE |  | 0.732 | 0 |
| 40768443 | Skin Pathology biopsy report | LOINC | TRUE |  | 0.711 | 0 |
| 2618148 | Alcohol and/or drug screening | HCPCS | TRUE |  | 0.703 | 1,650,830 |
| 3039059 | Drugs of abuse 7 and Alcohol and Tricyclics panel - Urine by Screen method | LOINC | TRUE |  | 0.692 | 0 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.681 | 0 |
| 4159409 | Alcohol use inventory | SNOMED | TRUE |  | 0.676 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.670 | 0 |
| 21494646 | Bile alcohols panel - Urine | LOINC | TRUE |  | 0.670 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.668 | 0 |
| 1001913 | Ethyl sulfate and Ethyl glucuronide panel - Urine | LOINC | TRUE |  | 0.666 | 0 |
| 3031986 | Acetaldehyde and Paraldehyde panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.658 | 0 |
| 4269350 | Alcohol measurement | SNOMED | TRUE |  | 0.651 | 2,970,260 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.604 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.597 | 57,870 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.597 | 5,702,030 |
| 2213281 | Level II - Surgical pathology, gross and microscopic examination Appendix, incidental Fallopian tube, sterilization Fingers/toes, amputation, traumatic Foreskin, newborn Hernia sac, any location Hydrocele sac Nerve Skin, plastic repair Sympathetic gang... | CPT4 | TRUE |  | 0.595 | 4,487,300 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.589 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.588 | 2,719,960 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2001 | -alk-pak |  |  | 101 | 76 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  | Alcohol panel |
| 2002 | -alk-sul |  |  | 147 | 115 | 100% | name | 100 |  |  | N[110] |  |  |  |  |  | Alcohol screen panel |
| 2003 | alkopuhall |  |  | 327 | 18 | 100% | name | 0.31 |  |  |  |  |  |  |  |  | Ethanol [Mass/volume] in Breath |
| 2004 | b-brovcore |  |  | 355 | 352 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2005 | cladhee | u/ml | u/ml | 177 | 166 | 57% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.1, 0.33] | AF[,0.35] | N[6];A[14] |  |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 2006 | cladhee |  |  | 136 | 128 | 43% | name | 89.71 |  |  |  | BELOW 90% |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 2007 | e-allover |  |  | 114 | 70 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | Blood group alloantibodies [Presence] in Red Blood Cells |
| 2008 | fl-fluor,candna |  |  | 392 | 201 | 100% | name | 100 |  |  |  | POS 8%, NEG 92% |  |  | Vaginal discharge |  | Candida sp DNA [Presence] in Vaginal fluid by NAA with probe detection |
| 2009 | fl-fluor,candvi |  |  | 392 | 201 | 100% | name | 100 |  |  |  | POS 12%, NEG 85% |  |  | Vaginal discharge |  | Candida sp [Presence] in Vaginal fluid by Organism specific culture |
| 2010 | fl-fluor,muuta |  |  | 392 | 201 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid |
| 2011 | fl-fluor,nsv |  |  | 324 | 176 | 100% | name | 100 |  |  |  | POS 19%, NEG 81% |  |  | Vaginal discharge |  | Bacterial vaginosis [Presence] in Vaginal fluid |
| 2012 | fl-fluor,tricna |  |  | 392 | 201 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Vaginal discharge |  | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection |
| 2013 | fluor,nat,fl-clue |  |  | 124 | 70 | 100% | name+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 1] |  |  |  |  |  |  |  | Clue cells [Presence] in Vaginal fluid by Wet preparation |
| 2014 | fluor,nat,fl-hiiva |  |  | 124 | 70 | 100% | name+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  | Yeast [Presence] in Vaginal fluid by Wet preparation |
| 2015 | fluor,nat,fl-leuk |  |  | 125 | 71 | 100% | name+values | 2.4 | [0, 1, 1, 2, 2, 3, 5, 6, 10] |  |  |  |  |  |  |  | Leukocytes [#/area] in Vaginal fluid by Microscopy high power field |
| 2016 | fluor,nat,muuta |  |  | 123 | 70 | 100% | name+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Microscopic observation [Presence] in Vaginal fluid by Wet preparation |
| 2017 | globul | mg/l | mg/l | 113 | 31 | 81% | name+unit | 0 |  |  |  |  |  |  |  |  | Globulin [Mass/volume] in Serum or Plasma |
| 2018 | glucocheck |  |  | 130 | 77 | 100% | name+values | 36.92 | [5.3, 5.5, 5.7, 6, 6.3, 6.7, 7.4, 8.6, 12.4] |  | N[130] |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 2019 | p-vuotope |  |  | 147 | 109 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Coagulation panel - Plasma |
| 2020 | pad2luomea |  |  | 196 | 191 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology study in Skin |
| 2021 | pt-glomfr |  |  | 357 | 245 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M [Volume Rate/Area] |
| 2022 | s-alfgale | u/ml | u/ml | 583 | 557 | 68% | name+unit+values | 11.49 | [0, 0, 0, 0, 0, 0, 0.01, 0.01, 0.07] |  | N[249];A[14];H[16] |  |  |  | Serum |  | Galactose-alpha-1,3-galactose IgE Ab [Units/volume] in Serum |
| 2023 | s-alfgale |  |  | 269 | 253 | 32% | name+values | 59.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  | BELOW 43% |  |  | Serum |  | Galactose-alpha-1,3-galactose IgE Ab [Units/volume] in Serum |
| 2024 | s-allcome |  |  | 144 | 142 | 100% | name | 100 |  |  | N[43] |  |  |  | Serum |  | Allergen mix IgE Ab in Serum |
| 2025 | s-allige,kala(turska)/fisk(torsk) |  |  | 131 | 130 | 92% | name | 100 |  |  |  | NEG 37%, BELOW 54% |  |  | Serum |  | Codfish IgE Ab [Units/volume] in Serum |
| 2026 | s-allige,kissa(hilse)/katt(mjäll) | u/ml | u/ml | 142 | 142 | 22% | name+unit+values | 0 | [0.18, 0.25, 0.52, 0.84, 1.35, 2, 2.6, 4, 6.85] | AF[,0.35] AM[,0.35] | N[38];A[12];H[92] |  |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 2027 | s-allige,kissa(hilse)/katt(mjäll) |  |  | 518 | 513 | 78% | name | 100 |  |  | N[448] | NEG 75%, BELOW 6% |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 2028 | s-allige,koira(hilse)/hund(mjäl) | u/ml | u/ml | 149 | 149 | 23% | name+unit+values | 0 | [0.15, 0.21, 0.29, 0.46, 0.6, 1, 1.6, 2.7, 6.7] | AF[,0.35] AM[,0.35] | N[50];A[13];H[86] |  |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 2029 | s-allige,koira(hilse)/hund(mjäl) |  |  | 510 | 505 | 77% | name | 100 |  |  | N[442] | NEG 75%, BELOW 6% |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 2030 | s-allige,koivu/björk | u/ml | u/ml | 258 | 258 | 33% | name+unit+values | 0 | [0.25, 0.51, 1, 1.7, 3.4, 6.3, 12, 20, 43] | AF[,0.35] AM[,0.35] | N[38];A[67];H[153] |  |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 2031 | s-allige,koivu/björk |  |  | 519 | 513 | 67% | name | 100 |  |  | N[471] | NEG 2%, ABOVE 1%, BELOW 79% |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 2032 | s-allige,pujo/grabo | u/ml | u/ml | 134 | 134 | 17% | name+unit+values | 0 | [0.12, 0.19, 0.27, 0.38, 0.5, 0.71, 1.1, 1.6, 3] | AF[,0.35] AM[,0.35] | N[52];A[36];H[46] |  |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 2033 | s-allige,pujo/grabo |  |  | 651 | 645 | 83% | name | 100 |  |  | N[564] | NEG 4%, BELOW 81% |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 2034 | s-allige,timotei/timotej | u/ml | u/ml | 233 | 233 | 30% | name+unit+values | 0 | [0.29, 0.55, 0.92, 1.33, 2.18, 3.9, 6, 9.7, 18.2] | AF[,0.35] AM[,0.35] | N[32];A[62];H[139] |  |  |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 2035 | s-allige,timotei/timotej |  |  | 544 | 538 | 70% | name | 100 |  |  | N[499] | NEG 3%, BELOW 80% |  |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 2036 | s-allige,vehnä(jauho)/vete(mjöl) |  |  | 104 | 101 | 88% | name | 100 |  |  |  | BELOW 46% |  |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 2037 | s-cefacie | u/ml | u/ml | 177 | 174 | 94% | name+unit+values | 0 | [0.01, 0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.04, 0.06] |  |  |  |  |  | Serum |  | Cefaclor IgE Ab [Units/volume] in Serum |
| 2038 | s-cladcle | u/ml | u/ml | 109 | 108 | 73% | name+unit+values | 0 | [0, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.02, 0.02] |  | N[7] |  |  |  | Serum |  | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum |
| 2039 | s-cora14e | u/ml | u/ml | 832 | 746 | 85% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.01, 0.02, 0.06, 0.62] |  | N[265];A[47];H[50] |  |  |  | Serum |  | Hazelnut Cor a 14 IgE Ab [Units/volume] in Serum |
| 2040 | s-cora14e |  |  | 143 | 141 | 15% | name+values | 17.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] |  |  | BELOW 14% |  |  | Serum |  | Hazelnut Cor a 14 IgE Ab [Units/volume] in Serum |
| 2041 | s-cora9e | u/ml | u/ml | 503 | 477 | 80% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.16, 1.19] |  | N[32];A[67];H[19] |  |  |  | Serum |  | Hazelnut Cor a 9 IgE Ab [Units/volume] in Serum |
| 2042 | s-cora9e |  |  | 124 | 123 | 20% | name+values | 13.71 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] |  |  | BELOW 12% |  |  | Serum |  | Hazelnut Cor a 9 IgE Ab [Units/volume] in Serum |
| 2043 | s-gliadie | u/ml | u/ml | 579 | 538 | 83% | name+unit+values | 0.35 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.07, 0.26] |  | N[287];A[18];H[29] |  |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 2044 | s-gliadie |  |  | 118 | 117 | 17% | name+values | 6.78 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 2045 | s-ruocome | u/ml | u/ml | 803 | 764 | 71% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.08, 0.12, 0.2, 0.36, 1.26] |  | N[548];A[13];H[150] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2046 | s-ruocome |  |  | 321 | 318 | 29% | name | 88.79 |  | AF[,0.35] AM[,0.35] | H[9] | ABOVE 3% |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 2047 | u-a1mikre |  |  | 129 | 80 | 100% | name+values | 10.85 | [0.9, 2.2, 3.5, 6.9, 8.6, 10.4, 13.6, 17.3, 32.1] |  | H[77] |  |  |  | Urine |  | Alpha-1-microglobulin/Creatinine [Ratio] in Urine |
| 2048 | u-alb/kre | g/mol | g/mol | 142 | 67 | 3% | name+unit+values | 0 | [1.8, 3.1, 3.9, 5.3, 8.2, 16.5, 32.9, 51.6, 138.7] |  | A[114] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 2049 | u-alb/kre | mg/mmol | mg/mmol | 2590 | 1380 | 50% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 2, 4, 8.9, 29.1] | AF[0,3] AM[,3] | N[261];A[906];L[10] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 2050 | u-alb/kre |  |  | 2487 | 1352 | 48% | name | 96.82 |  | AF[,3] AM[,3] | N[131];A[29] | BELOW 78% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 2051 | u-alb/kre,u-alb |  |  | 247 | 88 | 100% | name+values | 39.27 | [6.1, 7.3, 9.1, 12, 15.2, 19.1, 36.3, 64.5, 182.7] |  |  | BELOW 38% |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 2052 | u-alb/kre,u-alb/krea | mg/mmol | mg/mmol | 148 | 67 | 60% | name+unit+values | 0 | [0.6, 0.7, 1, 1.4, 1.9, 2.9, 5.3, 10.2, 23.4] |  |  |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 2053 | u-alb/kre,u-krea |  |  | 247 | 88 | 100% | name+values | 0.81 | [3.7, 4.7, 5.9, 6.7, 7.6, 8.6, 9.8, 10.7, 12.9] |  |  |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 2054 | u-hg | nmol/l | nmol/l | 110 | 43 | 79% | name+unit | 0.91 |  |  |  |  | U -Elohopea |  | Urine |  | Mercury [Moles/volume] in Urine |

