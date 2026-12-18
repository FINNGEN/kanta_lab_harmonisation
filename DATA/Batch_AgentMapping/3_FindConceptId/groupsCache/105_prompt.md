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
Here is group 105.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 77,850 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.977 | 35,050 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.963 | 361,155,380 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.954 | 2,606,180 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.932 | 288,870 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.925 | 0 |
| 3043524 | Pregnancy associated plasma protein A multiple of the median [Percentile] | LOINC | TRUE |  | 0.923 | 0 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.911 | 5,502,240 |
| 44807246 | Plasma pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.908 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.908 | 1,963,280 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 44807247 | Serum pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.898 | 0 |
| 3047107 | Calcium [Mass/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mg/L | 0.897 | 734,480 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.895 | 439,500 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.894 | 544,330 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 3013523 | Calcium.ionized [Moles/volume] in Serum or Plasma --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.862 | 18,125,380 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.848 | 0 |
| 37172794 | PAPP-A (pregnancy-associated plasma protein A) multiple of median in plasma | SNOMED | TRUE |  | 0.845 | 0 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.844 | 14,170 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.843 | 77,660 |
| 3049461 | Calcium [Moles/volume] corrected for total protein in Blood | LOINC | TRUE | mmol/L | 0.842 | 0 |
| 3030597 | Calcium [Mass/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mg/L | 0.835 | 0 |
| 3032782 | Calcium.ionized/Calcium.total corrected for albumin in Serum or Plasma | LOINC | TRUE | % | 0.819 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.813 | 11,134,140 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 40768058 | Magnesium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 3007393 | Calcium/Albumin [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 26,150 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.797 | 39,847,170 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.783 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.766 | 59,584,140 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.759 | 46,980 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.758 | 2,795,540 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 1617281 | Inspiratory capacity by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.743 | 0 |
| 44807730 | Percentage of predicted vital capacity after bronchodilation | SNOMED | TRUE |  | 0.731 | 0 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.730 | 163,210 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.727 | 8,650 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 0.718 | 148,800 |
| 44811460 | Percentage of predicted forced vital capacity after bronchodilation | SNOMED | TRUE |  | 0.717 | 0 |
| 37473074 | Post-bronchodilator response evaluation by plethysmography | SNOMED | FALSE |  | 0.715 | 0 |
| 1617391 | Inspiratory capacity by Spirometry --pre bronchodilation | LOINC | TRUE |  | 0.711 | 0 |
| 44807392 | Vital capacity after bronchodilation | SNOMED | TRUE |  | 0.711 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 4158471 | Respiratory function interpretation | SNOMED | TRUE |  | 0.705 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.702 | 0 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.696 | 646,720 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.691 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 21494998 | Respiratory assessment [Interpretation] | LOINC | TRUE |  | 0.667 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 44783056 | Spirometric lung age | SNOMED | TRUE |  | 0.637 | 0 |
| 3024064 | Inspiratory capacity by Spirometry | LOINC | TRUE |  | 0.609 | 0 |
| 4320469 | Respiratory flow volume loop measurement | SNOMED | TRUE |  | 0.600 | 1,785,320 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4718 | b-rdw | % | % | 848 | 735 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] | AF[0,15] AM[0,14] | N[788];A[22] |  |  | Punasolujen kokojakauma | Blood |  | Erythrocyte distribution width [Ratio] in Blood |
| 4719 | e-kokojakauma | % | % | 33553 | 8740 | 100% | name+unit+values | 0 | [12.5, 12.9, 13.2, 13.4, 13.7, 14.1, 14.6, 15.4, 16.8] | AF[0,15] AM[0,15] MF[0,15] MM[0,14] | N[13160];A[6307];H[2662] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4720 | e-punasolujenkokojakaum | % | % | 83929 | 47733 | 100% | name+unit+values | 0 | [12.2, 12.6, 12.9, 13.2, 13.6, 14.1, 14.5, 15, 15.7] | AF[,15] AM[,14] | N[6442];H[2848] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4721 | e-punasolujenkokojakauma | % | % | 293622 | 63502 | 99% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 14, 15, 17] | AF[0,15] AM[0,14] MF[0,15] MM[0,15] | N[46898];A[68426];H[4161] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4722 | e-punasolujenkokojakauma |  |  | 2195 | 1193 | 1% | name+values | 58.45 | [15, 15, 16, 16, 16, 16, 17, 18, 20] | AF[0,15] AM[0,14] | N[159];A[874] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4723 | e-rdw | % | % | 6598517 | 357832 | 99% | name+unit+values | 0.05 | [12.6, 13, 13, 13.6, 14, 14, 15, 16, 17] | AF[0,15] AM[0,14] MF[0,15] MM[0,14] | N[1507634];A[1136173];H[893620] |  | E -Punasolujen kokojakauma |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4724 | e-rdw |  |  | 85296 | 32476 | 1% | name | 100 |  | AF[0,15] AM[0,14] MF[0,15] MM[0,14] | N[3231];A[20673];H[61] |  | E -Punasolujen kokojakauma |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4725 | e-rdw,punasolujenkokojakauma | % | % | 41163 | 6119 | 100% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 16, 17] | AF[,15] AM[,14] | N[239];A[12991] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4726 | fvspido |  |  | 38060 | 24547 | 100% | name | 99.97 |  |  | N[1994] |  | Virtaustilavuus-spirometria ja bronkodilataatiokoe ilman lausuntoa |  |  |  | Spirometry pre and post bronchodilation panel |
| 4727 | fvspio |  |  | 10055 | 5022 | 100% | name | 100 |  |  | N[255] |  | Virtaustilavuus-spirometria ilman lausuntoa |  |  |  | Spirometry panel |
| 4728 | fvspird |  |  | 33624 | 25551 | 100% | name | 99.98 |  |  | N[3358];A[21] |  | Virtaustilavuus-spirometria ja bronkodilaatiokoe |  |  |  | Spirometry pre and post bronchodilation Interpretation |
| 4729 | fvspiro |  |  | 10388 | 8738 | 100% | name | 100 |  |  | N[556] |  | Virtaustilavuus-spirometria, sisältää lausunnon |  |  |  | Spirometry Interpretation |
| 4730 | kalsium,albumiinikorjattu | mmol/l | mmol/l | 5880 | 4429 | 92% | name+unit+values | 0 | [2.34, 2.38, 2.41, 2.43, 2.46, 2.48, 2.51, 2.55, 2.61] | AF[2.15,2.51] AM[2.15,2.51] | N[770];A[1735] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4731 | kalsium,albumiinikorjattu |  |  | 520 | 461 | 8% | name | 100 |  | AF[2.15,2.51] | N[301] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4732 | kalsium,albumiinikorjattu,plasma | mmol/l | mmol/l | 4253 | 1825 | 90% | name+unit+values | 0 | [2.33, 2.37, 2.4, 2.43, 2.46, 2.48, 2.51, 2.55, 2.62] | AF[2.15,2.51] AM[2.15,2.51] | N[53];A[966];H[313] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4733 | kalsium,albumiinikorjattu,plasmasta | mmol/l | mmol/l | 3664 | 1825 | 100% | name+unit+values | 0 | [2.34, 2.38, 2.41, 2.44, 2.47, 2.5, 2.53, 2.57, 2.63] | AF[2.15,2.51] AM[2.15,2.51] | N[68];A[1240] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4734 | kalsium,albumiinikorjattu,plasmasta␤(huom.alb-pitoisuus) | mmol/l | mmol/l | 2007 | 1156 | 100% | name+unit+values | 0 | [2.22, 2.26, 2.29, 2.32, 2.34, 2.37, 2.4, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] | A[246] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4735 | p-ca-albk | mmol/l | mmol/l | 184971 | 69034 | 84% | name+unit+values | 0 | [2.33, 2.38, 2.41, 2.44, 2.47, 2.5, 2.53, 2.57, 2.63] | AF[2.15,2.51] AM[2.15,2.51] MF[2.15,2.65] MM[2.15,2.65] | N[32412];A[26508];L[389];H[34840];HH[195] |  | P -Kalsium, albumiinikorjattu |  | Plasma |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4736 | p-ca-albk |  |  | 36341 | 21592 | 16% | name | 100 |  | AF[2.15,2.51] AM[2.15,2.51] | N[364];A[17];H[6] |  | P -Kalsium, albumiinikorjattu |  | Plasma |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4737 | p-kalsium,alb.korjattu | mmol/l | mmol/l | 2188 | 1809 | 100% | name+unit+values | 0 | [2.16, 2.21, 2.24, 2.27, 2.3, 2.32, 2.35, 2.38, 2.44] | AF[2.15,2.51] | N[1943];L[177];H[68] |  |  |  | Plasma |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4738 | p-kalsium,albumiinikorjattu | mmol/l | mmol/l | 9229 | 6809 | 98% | name+unit+values | 0 | [2.32, 2.37, 2.4, 2.43, 2.46, 2.48, 2.52, 2.56, 2.62] | AF[2.15,2.51] AM[2.15,2.51] | N[3163];A[1524];L[15];H[1331] |  |  |  | Plasma |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4739 | p-kalsium-ioni,aktuaali | mmol/l | mmol/l | 21998 | 6794 | 100% | name+unit+values | 0 | [1.04, 1.08, 1.1, 1.12, 1.14, 1.16, 1.18, 1.2, 1.23] |  | N[23] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 4740 | p-kalsiumioni,aktuaali | mmol/l | mmol/l | 1798 | 678 | 100% | name+unit+values | 0 | [1.06, 1.1, 1.12, 1.15, 1.17, 1.18, 1.2, 1.22, 1.25] |  |  |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 4741 | paastoplasmankalsium-ioni,aktuaali | mmol/l | mmol/l | 759 | 389 | 100% | name+unit+values | 0 | [1.12, 1.15, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.29] |  | N[10] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 4742 | paastoseeruminkalsium-ioni. | mmol/l | mmol/l | 1249 | 786 | 99% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.28, 1.33] | AF[1.16,1.3] AM[1.16,1.3] | N[887];H[168] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 4743 | paastoseeruminkalsium.ioni.aktuaali | mmol/l | mmol/l | 1937 | 833 | 100% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.2, 1.21, 1.23, 1.24, 1.27, 1.31] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 4744 | pt-fvspido |  |  | 18561 | 13545 | 100% | name+values | 98.36 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[500] |  |  | Virtaustilavuus-spirometria ja bronkodilataatiokoe ilman lausuntoa | Patient |  | Spirometry pre and post bronchodilation panel |
| 4745 | pt-fvspio |  |  | 1419 | 1236 | 100% | name | 100 |  |  |  |  |  | Virtaustilavuus-spirometria ilman lausuntoa | Patient |  | Spirometry panel |
| 4746 | pt-fvspird |  |  | 8140 | 6584 | 100% | name | 100 |  |  |  |  |  | Virtaustilavuus-spirometria ja bronkodilaatiokoe | Patient |  | Spirometry pre and post bronchodilation Interpretation |
| 4747 | pt-fvspiro |  |  | 1694 | 1429 | 98% | name+values | 82.94 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[25] |  |  | Virtaustilavuus-spirometria, sisältää lausunnon | Patient |  | Spirometry Interpretation |
| 4748 | pt-spiromd |  |  | 547 | 436 | 100% | name | 100 |  |  |  |  |  | Aika-tilavuusspirometria ja bronkodilaatiokoe | Patient |  | Spirometry pre and post bronchodilation Interpretation |
| 4749 | pt-virtaustilavuus-spirometriajabronkod.koeilmanlausuntoa |  |  | 910 | 643 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4750 | pt-virtaustilavuus-spirometriajabronkodilaatiokoe,eilausuntoa |  |  | 1055 | 967 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4751 | pt-virtaustilavuus-spirometriajabronkodilataatio |  |  | 1025 | 946 | 100% | name | 100 |  |  | N[164] |  |  |  | Patient |  | Spirometry pre and post bronchodilation Interpretation |
| 4752 | pt-virtaustilavuus-spirometriajabronkodilataatiokoeilmanlausuntoa |  |  | 2093 | 1907 | 100% | name | 100 |  |  | N[719] |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4753 | punasolojenkokojakauma | % | % | 1147 | 1091 | 99% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 14, 14, 14] | AF[,15] AM[,14] | N[968];H[179] |  |  |  |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4754 | punasolujenkokojakauma | % | % | 302256 | 79052 | 99% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 15, 17] | AF[0,15] AM[0,14] MF[0,15] MM[0,15] | N[153988];A[37432];H[45114] |  |  |  |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4755 | punasolujenkokojakauma |  |  | 4224 | 2849 | 1% | name | 99.55 |  | AF[0,15] AM[0,14] | N[119] |  |  |  |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4756 | punasolujenkokojakautuma | % | % | 683 | 372 | 100% | name+unit+values | 0 | [13, 13, 13, 13, 13, 14, 14, 14, 15] |  | N[622];A[61] |  |  |  |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4757 | punasolujenkoonvaihtelu | % | % | 3872 | 2220 | 100% | name+unit+values | 0 | [12.5, 12.9, 13.1, 13.3, 13.6, 13.9, 14.3, 14.9, 16] | AF[0,15] AM[0,14] | N[2944] |  |  |  |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4758 | rdw | % | % | 6278 | 2826 | 98% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 15] | AF[,14] | N[5750] |  |  | Punasolujen kokojakauma |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4759 | s-ca-albk | mmol/l | mmol/l | 11291 | 8750 | 91% | name+unit+values | 0 | [2.24, 2.28, 2.31, 2.34, 2.37, 2.39, 2.42, 2.45, 2.51] | AF[2.15,2.51] AM[2.15,2.51] | N[5992];A[377];L[69];H[637] |  | S -Kalsium, albumiinikorjattu |  | Serum |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4760 | s-ca-albk |  |  | 1063 | 827 | 9% | name | 98.31 |  | AF[2.15,2.51] | N[399];A[15];L[15] |  | S -Kalsium, albumiinikorjattu |  | Serum |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 4761 | s-kalsium-ioni.aktuaali | mmol/l | mmol/l | 13654 | 3901 | 99% | name+unit+values | 0 | [1.13, 1.16, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.3] |  | N[24] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 4762 | s-papmom,korjattumom | mom | mom | 526 | 503 | 100% | name+unit+values | 0 | [0.49, 0.62, 0.75, 0.87, 1.02, 1.2, 1.4, 1.73, 2.16] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma |
| 4763 | seeruminkalsium-ioni.aktuaali | mmol/l | mmol/l | 1233 | 783 | 99% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.21, 1.22, 1.24, 1.25, 1.28, 1.33] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |

