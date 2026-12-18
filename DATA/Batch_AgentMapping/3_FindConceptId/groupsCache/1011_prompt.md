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
Here is group 1011.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013244 | Adenovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 3,730 |
| 3025315 | Body weight | LOINC | TRUE |  | 1.000 | 2,198,610,450 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3030125 | Parainfluenza virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 1.000 | 3,020 |
| 44816653 | Placental growth factor [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.981 | 0 |
| 1259807 | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum | LOINC | TRUE | % | 0.980 | 0 |
| 44816655 | Soluble fms-like tyrosine kinase-1/placental growth factor [Ratio] in Serum | LOINC | TRUE | % | 0.977 | 2,510 |
| 3019801 | Parainfluenza virus 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.967 | 19,420 |
| 3004631 | Parainfluenza virus 2 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.962 | 0 |
| 3013004 | Penicillium sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 0 |
| 3013101 | Penicillium notatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 463,240 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 3012668 | Parainfluenza virus 3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.959 | 0 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 3034719 | Porphobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.957 | 0 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 3026868 | Penicillium brevicompactum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 0 |
| 3020833 | Penicillium frequentans IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 0 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 5,780 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3009457 | Calcitonin [Mass/volume] in Serum or Plasma --pre 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.939 | 0 |
| 3037699 | Calcitonin [Mass/volume] in Serum or Plasma --2 minutes post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.939 | 0 |
| 3036643 | Calcitonin [Mass/volume] in Serum or Plasma --10 minutes post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.938 | 0 |
| 3027617 | Adenovirus Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.937 | 0 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 3020919 | Calcitonin [Mass/volume] in Serum or Plasma --3 minutes post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.934 | 0 |
| 3003894 | Parainfluenza virus 1 Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.934 | 0 |
| 3030796 | Parainfluenza virus 1+2+3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.933 | 0 |
| 3026132 | Calcitonin [Mass/volume] in Serum or Plasma --5 minutes post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.933 | 0 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 3036877 | Calcitonin [Mass/volume] in Serum or Plasma --1 minute post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.932 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 3031645 | Calcitonin [Mass/volume] in Serum or Plasma --pre 2 mg/kg calcium and 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.929 | 0 |
| 3004443 | Parainfluenza virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.929 | 0 |
| 3027012 | Platinum [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.928 | 0 |
| 3051653 | Calcitonin [Mass/volume] in Serum or Plasma --7 minutes post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.928 | 0 |
| 3023937 | Calcitonin [Mass/volume] in Serum or Plasma --90 seconds post 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.928 | 0 |
| 3032237 | Calcitonin [Mass/volume] in Serum or Plasma --10 minutes post 2 mg/kg calcium and 0.5 ug/kg pentagastrin IV | LOINC | TRUE | ng/L | 0.928 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.927 | 795,060 |
| 3043221 | Adenovirus Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.926 | 0 |
| 3045899 | Adenovirus Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3026029 | Penicillin V IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 74,360 |
| 37171253 | Adenovirus antibody titre in serum by complement fixation | SNOMED | TRUE |  | 0.922 | 0 |
| 3033095 | Parainfluenza virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.919 | 23,920 |
| 3006365 | Parainfluenza virus 3 Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.918 | 0 |
| 3037297 | Penicillin G IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 99,370 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 3007523 | Parainfluenza virus 2 Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.914 | 0 |
| 3015666 | Penicillium notatum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 1,920 |
| 4077657 | Porphobilinogen in urine - finding | SNOMED | TRUE |  | 0.910 | 0 |
| 645233 | Penicillium mold IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.910 | 0 |
| 3011229 | Endomysium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 5,300 |
| 3024715 | Adenovirus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.906 | 0 |
| 3019968 | Adenovirus Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.905 | 0 |
| 3001540 | Adenovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 6,690 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.901 | 58,800 |
| 1617143 | Penicillium expansum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 1617442 | Penicillium digitatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 3011892 | Adenovirus Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.899 | 0 |
| 3021891 | Penicillium roqueforti IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 0 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.897 | 0 |
| 649388 | Endomysium Ab [Measurement] in Serum | LOINC | FALSE |  | 0.897 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.896 | 48,290 |
| 3025145 | Paecilomyces sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.896 | 0 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.895 | 3,280 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.893 | 30,113,660 |
| 3009672 | Porphobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.893 | 0 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 434,680 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.892 | 0 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3033888 | Pepsinogen I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.889 | 22,490 |
| 40758222 | PDGFRA gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.889 | 0 |
| 3022426 | Pepsinogen II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.888 | 22,490 |
| 3026731 | Adenovirus Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.888 | 0 |
| 40763951 | Prothrombin time (PT) in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | s | 0.887 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 3010791 | Endomysium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 9,650 |
| 3013364 | Pepsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 14,780 |
| 645629 | Porphobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.872 | 0 |
| 37169005 | Porphobilinogen molar concentration in urine | SNOMED | TRUE |  | 0.868 | 0 |
| 37171537 | Penicilloyl V IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 3046839 | Endomysium IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.866 | 8,420 |
| 36017912 | PDGFRA gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.865 | 0 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 37173119 | Penicilloyl G IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.863 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 1091389 | Endomysium IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.861 | 0 |
| 3017915 | Endomysium Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.860 | 12,760 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.857 | 2,580 |
| 21492158 | PDGFRB gene rearrangements [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.857 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.855 | 0 |
| 37169875 | Porphobilinogen molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.855 | 0 |
| 1616615 | Piperacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 0 |
| 37170581 | Penicilloyl V specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.853 | 0 |
| 37155644 | Penicilloyl G specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.853 | 0 |
| 3031767 | Vascular endothelial growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.851 | 16,400 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.847 | 160,480 |
| 3021574 | Platinum [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.846 | 0 |
| 1616450 | Penicillamine IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 0 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.844 | 77,850 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.843 | 7,019,740 |
| 3017750 | Porphobilinogen [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.843 | 2,060 |
| 44816662 | Soluble fms-like tyrosine kinase-1 and placental growth factor panel - Serum or Plasma | LOINC | TRUE |  | 0.842 | 0 |
| 37174403 | sFlt-1 (soluble fms-like tyrosine kinase 1)/PlGF (placental growth factor) mass concentration ratio in serum | SNOMED | TRUE |  | 0.837 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.836 | 72,776,170 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.835 | 0 |
| 46235359 | Vascular endothelial growth factor A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.833 | 17,700 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 35,050 |
| 3012916 | Platinum [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.826 | 0 |
| 3015021 | Porphobilinogen [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.826 | 0 |
| 3029590 | Platinum [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.825 | 0 |
| 3002395 | Porphobilinogen [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.822 | 4,200 |
| 1616748 | Vascular endothelial growth factor C [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.821 | 0 |
| 3020207 | Porphobilinogen [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.819 | 0 |
| 42529047 | Vascular endothelial growth factor D [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 0 |
| 3038198 | Pepsinogen [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.815 | 0 |
| 36017913 | PDGFRB gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.814 | 0 |
| 1617671 | Fibroblast growth factor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.813 | 0 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 3034423 | Pepsinogen I [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.811 | 0 |
| 3001091 | Platinum [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.806 | 0 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 42536495 | Current body weight | SNOMED | TRUE |  | 0.800 | 0 |
| 1469583 | PDGFRA gene full mutation analysis [Presence] in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.800 | 0 |
| 4178502 | Body weight measure | SNOMED | TRUE |  | 0.800 | 0 |
| 3013762 | Body weight Measured | LOINC | TRUE |  | 0.797 | 8,206,560 |
| 21491670 | FGFR1 gene rearrangements [Presence] in Blood or Tissue by FISH | LOINC | TRUE |  | 0.797 | 0 |
| 21492165 | PDGFRB gene rearrangements [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.792 | 0 |
| 4017223 | Pepsinogen I measurement | SNOMED | TRUE |  | 0.791 | 0 |
| 1617162 | Platelet-derived growth factor B+BB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.790 | 0 |
| 4020557 | Pepsinogen II measurement | SNOMED | TRUE |  | 0.789 | 0 |
| 40763178 | Palladium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.786 | 0 |
| 40763226 | Platinum [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.784 | 0 |
| 21492672 | Hepatocyte growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.783 | 0 |
| 3023166 | Body weight Stated | LOINC | TRUE |  | 0.783 | 424,400 |
| 3002728 | Epidermal growth factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.781 | 57,770 |
| 3033635 | Gold [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.780 | 0 |
| 3039605 | Platinum [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.780 | 0 |
| 46237012 | PDGFRA gene p.Asp842Val [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.778 | 0 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.776 | 397,450 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.775 | 7,868,940 |
| 19644534 | PDGFRA::ETV6 gene fusion measurement | OMOP Genomic | FALSE |  | 0.774 | 0 |
| 3044592 | Porphobilinogen [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.773 | 0 |
| 19643512 | PDGFB gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.772 | 0 |
| 4181041 | Body weight characteristic | SNOMED | TRUE |  | 0.772 | 0 |
| 646336 | Platinum [Measurement] in Urine | LOINC | FALSE |  | 0.771 | 0 |
| 3021925 | Trypsin+Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.766 | 0 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 0.764 | 3,594,510 |
| 3026600 | Body weight Estimated | LOINC | TRUE |  | 0.758 | 6,120 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.755 | 0 |
| 648335 | Histopathological diagnosis Stomach Endoscopy | LOINC | FALSE |  | 0.754 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.749 | 0 |
| 745556 | Obstetrics (preeclampsia), sflt-1/plgf ratio, immunoassay, utilizing serum or plasma, reported as a value (Deprecated) | CPT4 | TRUE |  | 0.749 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.747 | 404,120 |
| 646837 | Histopathological diagnosis Colon Endoscopy | LOINC | FALSE |  | 0.741 | 0 |
| 4181668 | Usual body weight | SNOMED | TRUE |  | 0.734 | 0 |
| 40768797 | Stomach Pathology biopsy report | LOINC | TRUE |  | 0.734 | 0 |
| 1617408 | Cancer pathology panel - Endometrial cancer specimen | LOINC | TRUE |  | 0.731 | 0 |
| 745514 | Obstetrics (preeclampsia), biochemical assay of soluble fms-like tyrosine kinase 1 (sFlt-1) and placental growth factor (PlGF), serum, ratio reported for sFlt-1/PlGF, with risk of progression for preeclampsia with severe features within 2 weeks | CPT4 | TRUE |  | 0.720 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.720 | 0 |
| 4093979 | Weight trend | SNOMED | TRUE |  | 0.714 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.712 | 0 |
| 4162526 | Nucleic acid assay | SNOMED | TRUE |  | 0.704 | 1,720 |
| 3011054 | Body weight Measured --without clothes | LOINC | TRUE |  | 0.699 | 0 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.693 | 0 |
| 3966146 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.690 | 0 |
| 1616827 | Angiopoietin receptor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.688 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.686 | 82,760 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.685 | 17,650 |
| 37393866 | Plasma free:total protein S ratio | SNOMED | TRUE |  | 0.684 | 0 |
| 1617632 | Background endometrium findings in Endometrial cancer specimen | LOINC | TRUE |  | 0.679 | 0 |
| 3022145 | Colonoscopy Study observation | LOINC | TRUE |  | 0.677 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.675 | 33,030 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.674 | 0 |
| 3046007 | Polyps in Specimen Narrative | LOINC | TRUE |  | 0.672 | 0 |
| 3028257 | Colonoscopy study | LOINC | TRUE |  | 0.671 | 219,480 |
| 3044640 | Blood type and Crossmatch panel - Blood | LOINC | TRUE |  | 0.670 | 318,400 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.670 | 684,850 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.664 | 0 |
| 36203796 | Cancer pathology panel - Colorectal cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.663 | 0 |
| 3026279 | Fetal Colon Study observation US | LOINC | TRUE |  | 0.663 | 0 |
| 1616452 | Colonoscopy+US Study | LOINC | TRUE |  | 0.662 | 0 |
| 3018856 | Colonoscopy.thru stoma Study observation | LOINC | TRUE |  | 0.662 | 0 |
| 4183583 | Histochemical stain with frozen section | SNOMED | TRUE |  | 0.660 | 0 |
| 42527704 | Polyps [Presence] in Specimen | LOINC | TRUE |  | 0.658 | 0 |
| 36203126 | Polyp in which invasive carcinoma arose [Type] in Colorectal cancer specimen by Light microscopy | LOINC | TRUE |  | 0.654 | 0 |
| 649534 | Histopathological diagnosis Duodenum Endoscopy | LOINC | FALSE |  | 0.652 | 0 |
| 37160150 | Surgical margin involved by primary malignant neoplasm of stomach in gastrectomy specimen | SNOMED | TRUE |  | 0.652 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.651 | 0 |
| 21494722 | Surgical resection Stomach cancer | LOINC | TRUE |  | 0.651 | 0 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.647 | 0 |
| 4182930 | Endometrium, hysterectomy surgical margin, involved by tumor | SNOMED | TRUE |  | 0.646 | 0 |
| 21492978 | Gastric cancer pathology panel | LOINC | TRUE |  | 0.642 | 0 |
| 37160337 | Presence of primary malignant neoplasm of endometrium at paracervical surgical margin in hysterectomy specimen | SNOMED | TRUE |  | 0.642 | 0 |
| 37160268 | Presence of primary malignant neoplasm of endometrium at ectocervical surgical margin in hysterectomy specimen | SNOMED | TRUE |  | 0.640 | 0 |
| 40768799 | Ovary Pathology biopsy report | LOINC | TRUE |  | 0.640 | 0 |
| 40756845 | Macroscopic examination, dissection, and preparation of tissue for non-microscopic analytical studies (eg, nucleic acid-based molecular studies); in conjunction with a touch imprint, intraoperative consultation, or frozen section, each tis... (Deprecated) | CPT4 | TRUE |  | 0.640 | 2,720 |
| 647384 | Histopathological diagnosis Small bowel Endoscopy | LOINC | FALSE |  | 0.639 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.638 | 57,870 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.638 | 0 |
| 646375 | Histopathological diagnosis Esophagus Endoscopy | LOINC | FALSE |  | 0.638 | 0 |
| 3041080 | DNA double strand Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.638 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.637 | 0 |
| 4245732 | Surgical mucosal margin finding | SNOMED | TRUE |  | 0.637 | 0 |
| 43530786 | Microscopic cytologic examination of specimen from female genital tract | SNOMED | TRUE |  | 0.636 | 174,020 |
| 648434 | Endoscopic findings Stomach Endoscopy | LOINC | FALSE |  | 0.636 | 0 |
| 4288547 | Surgical endocervical margin finding | SNOMED | TRUE |  | 0.636 | 0 |
| 3012808 | Fetal Colon Narrative Study observation US | LOINC | TRUE |  | 0.636 | 0 |
| 705000 | Measurement of Severe acute respiratory syndrome coronavirus 2 (SARS-CoV-2) using Nucleic acid amplification technique in Blood | OMOP Extension | TRUE |  | 0.635 | 0 |
| 37160163 | Surgical margin involved by primary malignant neoplasm of endometrium in hysterectomy specimen | SNOMED | TRUE |  | 0.635 | 0 |
| 649345 | Histopathological diagnosis Head and Neck Endoscopy | LOINC | FALSE |  | 0.634 | 0 |
| 645759 | Adenovirus DNA [Measurement] in Blood | LOINC | FALSE |  | 0.631 | 0 |
| 21494730 | Tumor type in Stomach cancer by Macroscopy | LOINC | TRUE |  | 0.628 | 0 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.628 | 5,702,030 |
| 36770615 | Polypoid Tumor Growth | Cancer Modifier | TRUE |  | 0.628 | 0 |
| 36203755 | Adenovirus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.627 | 2,690 |
| 3017683 | Nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.627 | 2,700 |
| 40768442 | Cervix Pathology biopsy report | LOINC | TRUE |  | 0.624 | 2,180 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.624 | 2,719,960 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.623 | 0 |
| 3028736 | Colposcopy study | LOINC | TRUE |  | 0.623 | 0 |
| 646903 | DNA double strand Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.622 | 0 |
| 645294 | Usutu virus RNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.620 | 0 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.620 | 140,080 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.620 | 0 |
| 36204235 | Herpes virus 8 DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.620 | 0 |
| 4162083 | Presence of neoplasm at surgical margin in polypectomy specimen | SNOMED | TRUE |  | 0.618 | 0 |
| 43055123 | DNA double strand [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.613 | 11,070 |
| 37160187 | Surgical margin involved by primary malignant neoplasm of oral soft tissue in excised tissue specimen | SNOMED | TRUE |  | 0.613 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.612 | 0 |
| 44786776 | P504S Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.611 | 0 |
| 4192546 | Blood porphyrin DNA analysis | SNOMED | TRUE |  | 0.611 | 0 |
| 3029042 | MSH-6 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.610 | 3,600 |
| 44786878 | Immunohistochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.609 | 0 |
| 44817161 | P504S and p63 and Cytokeratin 903 Ag [Identifier] in Tissue by Immune stain | LOINC | TRUE |  | 0.609 | 0 |
| 3032721 | Cytokeratin 19 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.608 | 1,020 |
| 3049069 | Cancer Ag 72-4 [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.607 | 0 |
| 1552078 | Oncology (breast ductal carcinoma in situ), protein expression profiling by immunohistochemistry of 7 proteins (COX2, FOXA1, HER2, Ki-67, p16, PR, SIAH2), with 4 clinicopathologic factors (size, age, margin status, palpability), utilizing formalin-fixe... | CPT4 | TRUE |  | 0.606 | 0 |
| 37168842 | Surgical margin involved by noninvasive premalignant neoplasm in excised oral soft tissue specimen | SNOMED | TRUE |  | 0.602 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.601 | 2,926,940 |
| 37019823 | Microscopic observation [Identifier] in Genital specimen by Giemsa stain | LOINC | TRUE |  | 0.589 | 0 |
| 646380 | Parvovirus B19 DNA [Measurement] in Blood | LOINC | FALSE |  | 0.587 | 0 |
| 645963 | Herpes virus 8 DNA [Measurement] in Blood | LOINC | FALSE |  | 0.585 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.585 | 0 |
| 1762080 | Bacillus anthracis DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.581 | 0 |
| 2213281 | Level II - Surgical pathology, gross and microscopic examination Appendix, incidental Fallopian tube, sterilization Fingers/toes, amputation, traumatic Foreskin, newborn Hernia sac, any location Hydrocele sac Nerve Skin, plastic repair Sympathetic gang... | CPT4 | TRUE |  | 0.577 | 4,487,300 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 396 | -pakfinag3 |  |  | 245 | 234 | 100% | name | 100 |  |  |  | NEG 3% |  |  |  |  |  |
| 397 | as-pmn | % | % | 152 | 97 | 81% | name+unit+values | 0 | [4, 7, 10, 14, 17, 23, 27, 41, 57] |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 398 | b-panel-l |  |  | 163 | 153 | 100% | name | 100 |  |  | N[77] |  |  |  | Blood |  | Panel - Blood |
| 399 | b-panel-m |  |  | 306 | 294 | 100% | name | 100 |  |  | N[72] |  |  |  | Blood | Supine (lying down) | Panel - Blood |
| 400 | b-pax-dna |  |  | 299 | 298 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | DNA in Blood |
| 401 | b-paxgenp |  |  | 135 | 60 | 100% | name | 100 |  |  | N[96] |  |  |  | Blood |  | Nucleic acid in Blood |
| 402 | fs-pt |  |  | 238 | 201 | 100% | name | 100 |  |  |  |  |  | Platina | Fasting serum |  | Platinum [Mass/volume] in Serum or Plasma --fasting |
| 403 | p-pbnp-lb | ng/l | ng/l | 1243 | 583 | 88% | name+unit+values | 0 | [112, 182, 286, 449, 697, 1048, 1454, 2139, 3782] | AF[,125] AM[,125] | A[1103] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 404 | p-pbnp-lb |  |  | 174 | 141 | 12% | name | 100 |  | AM[,125] | A[37] | ABOVE 20%, BELOW 76% |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 405 | p-pbnp-o | ng/l | ng/l | 223 | 165 | 86% | name+unit+values | 0 | [128, 233, 362, 716, 1077, 1724, 2546, 4639, 5969] |  | A[16];H[78] |  |  |  | Plasma | Qualitative test (also semi-quantitative) | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 406 | p-pg1/pg2 |  |  | 214 | 208 | 100% | name+values | 3.27 | [5.71, 7.28, 7.9, 8.44, 9.13, 9.67, 10.2, 11.31, 12.54] |  | N[15] |  |  |  | Plasma |  | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum or Plasma |
| 407 | p-pt | s | s | 184 | 25 | 100% | name+unit | 0 |  |  | A[32] |  |  | Platina | Plasma |  | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay |
| 408 | painom | kg | kg | 167 | 149 | 100% | name+unit+values | 0 | [62, 68.5, 71, 76.5, 80, 85, 91, 98.5, 110] |  |  |  |  |  |  |  | Body weight |
| 409 | paketinosa |  |  | 236 | 163 | 88% | name | 100 |  |  |  |  |  |  |  |  |  |
| 410 | paxgene |  |  | 480 | 262 | 100% | name | 100 |  |  | N[39] |  |  |  |  |  | Nucleic acid in Blood |
| 411 | pdgfr |  |  | 466 | 436 | 100% | name | 100 |  |  |  |  |  |  |  |  | PDGFRA gene rearrangement [Presence] |
| 412 | penicilg |  |  | 184 | 181 | 100% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Penicilloyl G IgE Ab [Units/volume] in Serum |
| 413 | penicilv |  |  | 182 | 179 | 100% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Penicilloyl V IgE Ab [Units/volume] in Serum |
| 414 | pgb |  |  | 350 | 68 | 100% | name | 100 |  |  |  | POS 6%, NEG 94% |  |  |  |  | Porphobilinogen [Presence] |
| 415 | pt-paino | kg | kg | 2695 | 905 | 95% | name+unit+values | 0.19 | [60.7, 67, 72, 75, 80, 83, 87, 93, 102] |  |  |  |  |  | Patient |  | Body weight |
| 416 | pt-paino |  |  | 153 | 132 | 5% | name+values | 4.58 | [60, 65, 70, 74, 78, 82, 85, 90, 100] |  |  |  |  |  | Patient |  | Body weight |
| 417 | pt-papepyy |  |  | 461 | 370 | 100% | name | 97.18 |  |  |  |  |  |  | Patient |  |  |
| 418 | pt-pentaca |  |  | 426 | 30 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Calcitonin [Mass/volume] in Serum or Plasma --post pentagastrin |
| 419 | s-adencf | titre | titre | 487 | 416 | 46% | name+unit+values | 1.03 | [8, 8, 8, 8, 16, 16, 32, 32, 64] |  | N[9] |  |  |  | Serum |  | Adenovirus Ab [Titer] in Serum by Complement fixation |
| 420 | s-adencf |  |  | 565 | 496 | 54% | name | 92.57 |  |  | N[29] | BELOW 86% |  |  | Serum |  | Adenovirus Ab [Titer] in Serum by Complement fixation |
| 421 | s-aitendo |  |  | 220 | 179 | 100% | name | 100 |  |  | N[62] |  |  |  | Serum |  | Endomysium Ab in Serum |
| 422 | s-flt/pgf |  |  | 326 | 204 | 100% | name+values | 1.23 | [2.25, 4.49, 7.49, 14.06, 24.98, 41.76, 56.32, 84.19, 135.5] |  |  |  |  |  | Serum |  | Soluble fms-like tyrosine kinase-1/Placental growth factor [Ratio] in Serum or Plasma |
| 423 | s-papp-a | mu/l | mu/l | 533 | 410 | 61% | name+unit+values | 0 | [221, 356, 456, 566, 707, 898, 1150, 1394, 2162] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 424 | s-papp-a |  |  | 338 | 245 | 39% | name+values | 2.37 | [157.8, 315.3, 451.7, 565, 696.3, 904, 1130, 1340, 1793] |  | N[55] |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 425 | s-pensppe | u/ml | u/ml | 160 | 150 | 80% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.02, 0.02, 0.03, 0.03, 0.04, 0.07] |  | N[13] |  |  |  | Serum |  | Penicillium sp IgE Ab [Units/volume] in Serum |
| 426 | s-pincf | titre | titre | 711 | 609 | 68% | name+unit+values | 0 | [8, 8, 8, 16, 16, 16, 32, 32, 64] |  | N[11];H[8] |  |  |  | Serum |  | Parainfluenza virus Ab [Titer] in Serum by Complement fixation |
| 427 | s-pincf |  |  | 337 | 295 | 32% | name | 84.57 |  |  | N[25] | BELOW 75% |  |  | Serum |  | Parainfluenza virus Ab [Titer] in Serum by Complement fixation |
| 428 | s-plgf | ng/l | ng/l | 289 | 185 | 100% | name+unit+values | 0 | [58.5, 79.1, 106.6, 128, 157, 207, 288, 412, 651] |  |  |  |  |  | Serum |  | Placental growth factor [Mass/volume] in Serum or Plasma |
| 429 | sy-pmn | % | % | 1206 | 793 | 78% | name+unit+values | 0 | [8, 19, 33, 49, 62, 73, 81, 88, 92] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 430 | sy-pmn |  |  | 334 | 302 | 22% | name+values | 75.45 | [5, 19, 36, 50, 61, 79, 82, 86, 93] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 431 | ts-pad-0-u |  |  | 194 | 170 | 100% | name | 100 |  |  | N[9] |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 432 | ts-pad-1x2 |  |  | 118 | 112 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 433 | ts-pad-1x3 |  |  | 272 | 258 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 434 | ts-pad-2tu |  |  | 299 | 285 | 100% | name | 100 |  |  | N[8];AA[24] |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 435 | ts-pad-3co |  |  | 176 | 165 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Colon |
| 436 | ts-pad-endo |  |  | 118 | 98 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Endometrium |
| 437 | ts-pad-ih2 |  |  | 308 | 276 | 100% | name | 100 |  |  | N[16];A[34] |  |  |  | Tissue |  | Surgical pathology study in Tissue by Immunohistochemistry |
| 438 | ts-pad-ihu |  |  | 170 | 128 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 439 | ts-pad-pol |  |  | 275 | 256 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Polyp |
| 440 | ts-padgas |  |  | 139 | 133 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Stomach |
| 441 | ts-padgyn |  |  | 290 | 152 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Genital tract |
| 442 | ts-padpak3 |  |  | 473 | 448 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 443 | ts-padsuu |  |  | 348 | 320 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Oral cavity |
| 444 | ts-padtuor |  |  | 102 | 81 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue --frozen section |
| 445 | u-pgb |  |  | 144 | 11 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Porphobilinogen in Urine |

