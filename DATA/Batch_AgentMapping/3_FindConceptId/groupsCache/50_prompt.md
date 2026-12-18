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
Here is group 50.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001186 | Copper [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 10,320 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 926,070 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 14,130 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 40762814 | Titanium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 0 |
| 3019832 | Treponema pallidum Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,043,280 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 1.000 | 84,950 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 267,340 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 3001894 | Volume of Semen | LOINC | TRUE | mL | 1.000 | 73,370 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.978 | 8,210 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 40763593 | Tryptase.beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.945 | 0 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.941 | 1,579,940 |
| 3011520 | Treponema pallidum Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 261,010 |
| 3004786 | Treponema pallidum Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.939 | 82,360 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3027126 | Copper [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 302,810 |
| 3011981 | Treponema pallidum IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 1,142,110 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.931 | 0 |
| 46234780 | Titanium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.930 | 0 |
| 3024286 | Treponema pallidum Ab [Presence] in Serum by Immobilization | LOINC | TRUE |  | 0.925 | 0 |
| 3027502 | Tryptase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.922 | 0 |
| 3028061 | Treponema pallidum Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.920 | 170,480 |
| 3031030 | Titanium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.920 | 0 |
| 3004905 | Lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.919 | 23,907,220 |
| 3016587 | Treponema sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 23,850 |
| 3004772 | Treponema pallidum Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 518,360 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 40760151 | Treponema pallidum Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 3010055 | Treponema pallidum Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3003888 | Timothy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 340,140 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.906 | 0 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 2,490 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.906 | 72,776,170 |
| 40762816 | Titanium [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.904 | 0 |
| 3042655 | Tryptase [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.900 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.897 | 0 |
| 3016642 | Titanium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.896 | 0 |
| 36031874 | Copper free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.892 | 684,850 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.890 | 1,518,890 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.889 | 0 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.887 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 646602 | Tryptase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 37170334 | Timothy grass pollen specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.883 | 0 |
| 3031086 | Tryptase.mature [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.878 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3033315 | Trimethoprim [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.868 | 0 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3014412 | Titanium [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.865 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3030381 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.861 | 0 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.858 | 33,030 |
| 645764 | Timothy IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.858 | 0 |
| 3018037 | Trimethoprim [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.855 | 0 |
| 3048718 | Copper [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.853 | 359,320 |
| 3034406 | Trimethoprim [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.851 | 0 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.850 | 0 |
| 3009559 | Thyrotropin [Units/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.849 | 0 |
| 40762817 | Titanium [Mass/mass] in Tissue | LOINC | TRUE | /10*6 | 0.849 | 0 |
| 4213300 | Timothy grass specific IgE antibody measurement | SNOMED | TRUE |  | 0.847 | 0 |
| 40768056 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.845 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.844 | 0 |
| 3005389 | Copper [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.844 | 0 |
| 3001389 | Timothy recombinant (rPhl p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3019448 | Volume of Seminal plasma | LOINC | TRUE | mL | 0.843 | 0 |
| 3018930 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.843 | 0 |
| 3046029 | Thyrotropin [Units/volume] in Serum or Plasma --pre dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.842 | 0 |
| 3014551 | Thyme IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3007438 | Timothy recombinant (rPhl p) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 3044591 | Timothy recombinant (rPhl p) 12 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 36031387 | Copper free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.839 | 2,360 |
| 3023221 | Lipoprotein lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.839 | 274,120 |
| 3019708 | Timothy recombinant (rPhl p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3044598 | Timothy recombinant (rPhl p) 1 + 5b IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 3049240 | Titanium [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.836 | 0 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.835 | 0 |
| 3005758 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH IV | LOINC | TRUE | 10*-3.[iU]/L | 0.834 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.833 | 116,475,150 |
| 36304315 | Certolizumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.833 | 0 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.832 | 6,530 |
| 3030259 | Titanium [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.832 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.831 | 0 |
| 3040811 | Titanium [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.831 | 0 |
| 3048233 | Platelet aggregation panel - Platelet rich plasma | LOINC | TRUE |  | 0.831 | 6,960 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.830 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 0 |
| 3005951 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.830 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.829 | 10,020 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.827 | 336,720 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.827 | 2,360 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 3045177 | Copper [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.826 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 0 |
| 37208812 | Lipase enzyme activity in serum | SNOMED | TRUE |  | 0.825 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.824 | 0 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 46237003 | Prothrombin activity [Units/volume] in Platelet poor plasma by Coagulation assay --immediately after addition of factor II depleted plasma | LOINC | TRUE | 10*3.[iU]/L | 0.823 | 0 |
| 4268541 | Semen volume - finding | SNOMED | TRUE |  | 0.822 | 0 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.821 | 3,040 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.821 | 3,520 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.820 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.818 | 0 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.815 | 166,840 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 3026286 | Lipase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.814 | 30,930 |
| 3006469 | Lipase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.814 | 4,020 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.812 | 16,300 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 0.811 | 3,594,510 |
| 4055560 | Semen volume measurement | SNOMED | TRUE |  | 0.809 | 0 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.809 | 45,150 |
| 648729 | TIF1-gamma Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.809 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.808 | 3,020 |
| 43055237 | Amylase and triacylglycerol lipase panel - Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 3023411 | Lipase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.805 | 0 |
| 646529 | TIF1-gamma IgG Ab [Presence] in Serum by Immunoassay | LOINC | FALSE |  | 0.805 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.803 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 17,170,840 |
| 4197648 | Platelet function test | SNOMED | TRUE |  | 0.802 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.801 | 795,060 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.800 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.800 | 613,875,770 |
| 37172644 | Tryptase enzyme activity in serum | SNOMED | TRUE |  | 0.799 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.799 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.798 | 7,420 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 0.796 | 621,310 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.796 | 0 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.794 | 28,290 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.791 | 2,326,960 |
| 43055222 | Platelet function.collagen + Adenosine diphosphate induced and EPINEPHrine induced panel - Blood | LOINC | TRUE |  | 0.790 | 2,340 |
| 3002681 | Prothrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.789 | 0 |
| 3048603 | Platelet aggregation ADP induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.787 | 33,770 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.786 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.784 | 0 |
| 1761659 | Cortisol free and total panel - Serum or Plasma | LOINC | TRUE |  | 0.784 | 0 |
| 646881 | TIF1-gamma Ab [Measurement] in Serum | LOINC | FALSE |  | 0.783 | 0 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.783 | 29,200 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.782 | 0 |
| 3021977 | Prothrombin Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 3039557 | Volume of Semen--post washing | LOINC | TRUE | mL | 0.780 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.780 | 7,810 |
| 40760554 | Volume of Semen--post concentration | LOINC | TRUE | mL | 0.778 | 0 |
| 3035372 | Lipase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.778 | 0 |
| 3035536 | Lipase [Enzymatic activity/volume] in Body fluid --1st specimen post Sincalide | LOINC | TRUE | U/L | 0.778 | 0 |
| 40761507 | Platelet morphology panel - Blood | LOINC | TRUE |  | 0.777 | 1,420 |
| 648876 | Platelet mapping (function) panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.776 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.776 | 2,660 |
| 1175102 | Platelet function with adenosine diphosphate induction panel - Blood by Resonance TEG | LOINC | TRUE |  | 0.776 | 0 |
| 4014026 | Specimen volume measurement for timed urine collection | SNOMED | TRUE |  | 0.774 | 1,795,890 |
| 3002453 | Volume of 6 hour Urine | LOINC | TRUE | mL | 0.774 | 0 |
| 3041348 | Volume of Semen--pre washing | LOINC | TRUE | mL | 0.774 | 0 |
| 37020970 | INR goal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.772 | 0 |
| 4055338 | Platelet aggregation test | SNOMED | TRUE |  | 0.771 | 3,211,880 |
| 40760502 | Volume [Flow] of 12 hour Urine | LOINC | TRUE | L/(24.h) | 0.770 | 0 |
| 3015227 | Volume of 5 hour Urine | LOINC | TRUE | mL | 0.769 | 0 |
| 3016018 | Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.769 | 15,140 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.767 | 483,130 |
| 3012441 | Differential panel - Pleural fluid | LOINC | TRUE |  | 0.767 | 0 |
| 36305936 | Inhibin A and B panel - Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 4040636 | Platelet aggregation with ADP test | SNOMED | TRUE |  | 0.765 | 0 |
| 42528593 | TIF1-gamma Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.764 | 4,730 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.761 | 0 |
| 1091380 | TIF1-gamma Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.760 | 0 |
| 3033799 | Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.760 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.759 | 0 |
| 40758283 | Biotinidase panel - Serum or Plasma | LOINC | TRUE |  | 0.759 | 0 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.759 | 30,113,660 |
| 40770911 | Transcortin and Cortisol.free panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 40759140 | Platelet aggregation thrombin induced ATP secretion in Blood --1 U/mL | LOINC | TRUE |  | 0.757 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.757 | 0 |
| 21493693 | Estimated Non-liquefied volume [Volume Fraction] in Semen | LOINC | TRUE | % | 0.757 | 0 |
| 42529123 | TIF1-gamma IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.756 | 0 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.756 | 0 |
| 3966559 | Platelet function profile in plasma | LOINC | TRUE |  | 0.756 | 0 |
| 36032110 | Interferon beta IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.756 | 0 |
| 43055243 | Volume of Prostatic fluid | LOINC | TRUE | mL | 0.755 | 0 |
| 40759141 | Platelet aggregation thrombin induced ATP secretion in Blood --5 U/mL | LOINC | TRUE |  | 0.753 | 0 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.750 | 168,540 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.749 | 919,580 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.749 | 275,740 |
| 42868445 | Human upstream binding factor IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.746 | 0 |
| 36031500 | TIF1-gamma Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.745 | 2,710 |
| 3050758 | Platelet aggregation arachidonate induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.744 | 32,370 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.744 | 0 |
| 3037738 | Interferon beta Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.743 | 0 |
| 40759134 | Platelet aggregation arachidonate induced ATP secretion in Blood --500 umol/L | LOINC | TRUE |  | 0.741 | 0 |
| 4274014 | Platelet aggregation with drug test | SNOMED | TRUE |  | 0.738 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.735 | 82,760 |
| 40759132 | Platelet aggregation ADP induced ATP secretion in Blood --10 umol/L | LOINC | TRUE |  | 0.734 | 0 |
| 1617567 | Carnitine free and total and acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.732 | 0 |
| 3047123 | Acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.732 | 104,100 |
| 3015149 | Testosterone [Mass/volume] in Semen | LOINC | TRUE | ng/L | 0.732 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.728 | 0 |
| 21491344 | Platelet aggregation ristocetin induced [Units/volume] in Blood --Low dose | LOINC | TRUE | 10*3.[arb'U]/L | 0.728 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.727 | 1,050 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.716 | 0 |
| 37170975 | Carbohydrate deficient transferrin arbitrary concentration in plasma | SNOMED | TRUE |  | 0.713 | 0 |
| 1001555 | Platelet surface glycoprotein disorders panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.713 | 0 |
| 4021133 | Phosphoethanolamine measurement | SNOMED | TRUE |  | 0.702 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.696 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.693 | 0 |
| 903650 | Cigarettes pack-years smoked during life | OMOP Extension | TRUE |  | 0.689 | 0 |
| 4260903 | Plasma phosphoethanolamine measurement | SNOMED | TRUE |  | 0.688 | 0 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.685 | 5,860 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.673 | 10,830 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.666 | 0 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.665 | 0 |
| 4039199 | Measurement of phosphatidylethanolamine antibody | SNOMED | TRUE |  | 0.663 | 0 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.658 | 0 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.654 | 15,780 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.650 | 164,060 |
| 3001919 | Transferrin.carbohydrate deficient.monosialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.645 | 0 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 3017142 | Phosphoethanolamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.626 | 0 |
| 3011944 | Phosphoethanolamine [Presence] in Urine | LOINC | TRUE |  | 0.620 | 0 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.617 | 3,956,220 |
| 4216311 | Phospholipid antibody screening test | SNOMED | TRUE |  | 0.616 | 0 |
| 645943 | Phosphatidylethanolamine Ab [Measurement] in Serum | LOINC | FALSE |  | 0.610 | 0 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.596 | 92,593,680 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.590 | 34,900 |
| 21491379 | Acenocoumarol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.588 | 0 |
| 3034698 | Nitrate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.571 | 7,019,740 |
| 36305032 | Tobacco use panel | LOINC | TRUE |  | 0.533 | 0 |
| 4203316 | Nicotine measurement | SNOMED | TRUE |  | 0.532 | 295,320 |
| 40765234 | PhenX - tobacco - 30D quantity and frequency - adult protocol 030802 | LOINC | TRUE |  | 0.529 | 0 |
| 40484023 | Number of alcohol units consumed on heaviest drinking day | SNOMED | TRUE |  | 0.527 | 0 |
| 649379 | Nicotine [Measurement] in Urine | LOINC | FALSE |  | 0.514 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2311 | -tif1y |  |  | 874 | 765 | 100% | name | 100 |  |  | A[14] | NEG 98% |  |  |  |  | Transcription intermediary factor 1 gamma Ab [Presence] in Serum |
| 2312 | -tilav. | ml | ml | 1937 | 1317 | 100% | name+unit+values | 0 | [1, 1.5, 2, 2.2, 2.5, 3, 3.5, 4, 4.8] | AM[1.5,] MM[1.5,] | N[998];A[104];L[180] |  |  |  |  |  | Volume of Semen |
| 2313 | b-diflave |  |  | 1310 | 141 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Differential panel - Blood |
| 2314 | b-ti | ug/l | ug/l | 605 | 312 | 39% | name+unit+values | 0 | [2.2, 2.3, 2.5, 2.7, 2.9, 3.2, 3.6, 4.2, 6] |  | A[432] |  | B -Titaani |  | Blood |  | Titanium [Mass/volume] in Blood |
| 2315 | b-ti |  |  | 959 | 447 | 61% | name | 97.91 |  |  | N[151];A[11] | BELOW 97% | B -Titaani |  | Blood |  | Titanium [Mass/volume] in Blood |
| 2316 | b-trfupfa |  |  | 855 | 640 | 100% | name | 100 |  |  | N[181] |  |  |  | Blood |  | Platelet function panel - Blood |
| 2317 | b-trimatp |  |  | 1179 | 1165 | 100% | name | 100 |  |  | N[1037];A[10] |  |  |  | Blood |  | Platelet aggregation and ATP release panel - Blood |
| 2318 | b-trveadp | pru | pru | 767 | 577 | 97% | name+unit+values | 0 | [20, 50, 75, 98, 121, 142, 166, 188, 216] |  | N[319];A[39];H[13] |  |  |  | Blood |  | Platelet ADP reactivity [Units] in Blood by Aggregation |
| 2319 | b-tt-inrv |  |  | 3466 | 162 | 100% | name+values | 0.35 | [1.9, 2.1, 2.2, 2.3, 2.5, 2.6, 2.8, 2.9, 3.3] | AF[2,3] AM[2,3] | A[914] |  |  |  | Blood |  | INR in Blood |
| 2320 | cb-tt-inrp |  |  | 7496 | 219 | 100% | name+values | 0.15 | [1.8, 2, 2.2, 2.4, 2.5, 2.7, 2.8, 3.1, 3.5] |  |  |  |  |  | Capillary blood |  | INR in Capillary blood |
| 2321 | cu-tilav | ml | ml | 2549 | 1068 | 71% | name+unit+values | 0.04 | [340, 440, 550, 630, 710, 800, 950, 1100, 1350] |  | N[14] |  |  |  | Collected urine |  | Volume of Timed urine |
| 2322 | cu-tilav |  |  | 1023 | 703 | 29% | name+values | 22.58 | [320, 430, 500, 580, 665, 760, 870, 990, 1260] |  |  |  |  |  | Collected urine |  | Volume of Timed urine |
| 2323 | du-tilav | ml | ml | 3559 | 1921 | 89% | name+unit+values | 0.93 | [800, 1150, 1400, 1650, 1900, 2150, 2400, 2700, 3150] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 2324 | du-tilavu | ml | ml | 611 | 317 | 96% | name+unit+values | 0 | [1200, 1500, 1770, 2000, 2200, 2400, 2550, 2860, 3200] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 2325 | fp-lipaas | u/l | u/l | 2257 | 508 | 96% | name+unit+values | 0 | [20, 26, 31, 34, 37, 41, 46, 54, 71] | AF[,50] AM[,50] MM[,50] | N[697];A[420];H[48] |  |  | Lipaasi | Fasting plasma |  | Lipase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 2326 | fp-tffesat | % | % | 1121 | 322 | 98% | name+unit+values | 0 | [11, 15, 20, 24, 27, 30, 33, 38, 45] |  |  |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 2327 | fp-trfe-sa | % | % | 1262 | 658 | 84% | name+unit+values | 0 | [11, 14, 17, 20, 22, 25, 28, 32, 38] | AF[17,50] AM[17,50] | A[396] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 2328 | fs-lipaas | u/l | u/l | 2067 | 381 | 99% | name+unit+values | 0 | [17, 22, 26, 30, 35, 41, 48, 61, 95] | AF[13,60] AM[13,60] | N[386];A[402];H[56] |  | fS-Lipaasi |  | Fasting serum |  | Lipase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 2329 | fs-lipalat |  |  | 2055 | 1547 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Lipids and alanine aminotransferase panel - Serum or Plasma --fasting |
| 2330 | fs-ttpaka |  |  | 5425 | 4680 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2331 | p-tffesat | % | % | 2969 | 1611 | 94% | name+unit+values | 0 | [9, 13, 16, 19, 22, 25, 29, 33, 40] | AF[12,61] AM[14,59] | A[216];L[395];H[41] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 2332 | p-tt-inrqc | inr | inr | 767 | 157 | 71% | name+unit+values | 0 | [1.9, 2, 2.2, 2.4, 2.5, 2.6, 2.8, 3.1, 3.5] | AF[0.9,1.2] AM[0.9,1.2] | A[759] |  |  |  | Plasma |  | INR in Platelet poor plasma |
| 2333 | p-tt-spr | % | % | 512 | 464 | 84% | name+unit+values | 0.2 | [72, 81, 86, 90, 95, 100, 107, 112, 124] | AF[75,123] AM[75,123] | A[115] |  |  |  | Plasma |  | Prothrombin time [Relative activity] in Platelet poor plasma |
| 2334 | s-cu | umol/l | umol/l | 1718 | 1300 | 92% | name+unit+values | 0 | [11.5, 13, 13.9, 14.9, 15.8, 16.76, 17.9, 19.4, 22] | AF[10.7,26.6] AM[11,24] | N[581];A[173];L[66];H[30] |  | S -Kupari |  | Serum |  | Copper [Moles/volume] in Serum or Plasma |
| 2335 | s-ifx | mg/l | mg/l | 1299 | 395 | 93% | name+unit+values | 0 | [2.1, 3.7, 4.8, 5.7, 6.7, 7.9, 9.5, 12, 16] |  | N[45] |  |  |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 2336 | s-ifx-ab |  |  | 1032 | 358 | 96% | name | 100 |  |  | N[38];A[6] | ABOVE <1%, BELOW 27% |  |  | Serum | Antibodies | Infliximab Ab [Units/volume] in Serum or Plasma |
| 2337 | s-kipa |  |  | 39615 | 24193 | 100% | name | 100 |  |  | N[600] |  |  |  | Serum |  | Free T4 and TSH panel - Serum or Plasma |
| 2338 | s-lipalat |  |  | 4025 | 2974 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Lipids and alanine aminotransferase panel - Serum or Plasma |
| 2339 | s-tif1g-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | POS <1%, NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | Transcription intermediary factor 1 gamma Ab [Presence] in Serum |
| 2340 | s-timospe | u/ml | u/ml | 739 | 706 | 73% | name+unit+values | 6.36 | [0.02, 0.1, 0.27, 0.6, 1.32, 2.72, 5.11, 9.11, 21.8] |  | A[349] |  |  |  | Serum |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 2341 | s-tryptaasi | ug/l | ug/l | 534 | 421 | 100% | name+unit+values | 0 | [3, 3.8, 4.5, 5.2, 6, 6.8, 8.3, 12.5, 21.2] | AF[,11] AM[,11] | N[330];A[79];H[24] |  |  |  | Serum |  | Tryptase [Mass/volume] in Serum or Plasma |
| 2342 | s-tsh,s-t4v |  |  | 1243 | 1008 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Free T4 and TSH panel - Serum or Plasma |
| 2343 | s-tsh-abr | mu/l | mu/l | 2402 | 947 | 88% | name+unit+values | 0 | [0.52, 0.75, 0.97, 1.22, 1.5, 1.83, 2.29, 3.13, 4.95] |  | N[115] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 2344 | s-tsh-peg | mu/l | mu/l | 565 | 315 | 50% | name+unit+values | 0 | [0.88, 1.65, 2.24, 2.8, 3.28, 3.72, 4.48, 5.38, 7.58] |  |  |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma --post PEG precipitation |
| 2345 | s-tsh-peg |  |  | 568 | 216 | 50% | name+values | 68.13 | [1.21, 1.69, 2.12, 2.56, 3.14, 3.52, 4.16, 5.4, 8.7] |  |  |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma --post PEG precipitation |
| 2346 | s-tshrefl | mu/l | mu/l | 1735 | 921 | 19% | name+unit+values | 0 | [0.47, 0.81, 1.1, 1.3, 1.5, 1.7, 2, 2.6, 3.5] | AF[0.5,3.6] AM[0.5,3.6] | N[288];A[297] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 2347 | s-tshrefl |  |  | 7194 | 5470 | 81% | name | 100 |  | AF[0.5,3.6] | N[5340];A[18] | BELOW <1% |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 2348 | s-tshreflpt |  |  | 1404 | 1278 | 100% | name | 100 |  |  | N[1404] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 2349 | tffesat | % | % | 3996 | 2697 | 87% | name+unit+values | 0 | [7.7, 10.9, 14, 17, 19.8, 22.9, 26.3, 30.6, 37.1] |  |  |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 2350 | tffesat |  |  | 575 | 442 | 13% | name | 100 |  |  |  |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 2351 | tif1y |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 90% |  |  |  |  | Transcription intermediary factor 1 gamma Ab [Presence] in Serum |
| 2352 | timotei |  |  | 541 | 521 | 67% | name+values | 61.74 | [0.46, 0.72, 1.1, 1.8, 3.2, 5.3, 8, 15, 30] | AF[,0.35] AM[,0.35] | N[12];A[204] | ABOVE 2%, BELOW 60% |  |  |  |  | Timothy grass IgE Ab [Units/volume] in Serum |
| 2353 | transf-sat | % | % | 1644 | 689 | 99% | name+unit+values | 0 | [9, 12, 15, 18, 21, 23, 26, 31, 37] | AF[15,50] AM[15,50] | A[504] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 2354 | trimethop |  |  | 600 | 290 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 2355 | trimetopri |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 2356 | trpaab. |  |  | 527 | 524 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Treponema pallidum Ab [Presence] in Serum |
| 2357 | tth-scrcdt |  |  | 6584 | 5855 | 100% | name | 100 |  |  |  |  |  |  |  |  | Health screening and carbohydrate deficient transferrin panel |
| 2358 | tth-screen |  |  | 64145 | 47720 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2359 | tth-screenlaajapethnextgen |  |  | 598 | 549 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2360 | tth-screennextgen |  |  | 19213 | 17571 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2361 | tth-screenpethnextgen |  |  | 3291 | 3101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Health screening and phosphatidylethanol panel |
| 2362 | tth-scrlaa |  |  | 2683 | 2311 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2363 | tth-scrpet |  |  | 748 | 737 | 100% | name | 100 |  |  |  |  |  |  |  |  | Health screening and phosphatidylethanol panel |
| 2364 | tth-scrsup |  |  | 3842 | 3599 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2365 | tupakka | u/24h | u/24h | 599 | 593 | 85% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 10] |  |  |  |  |  |  |  | Cigarettes smoked per day |

