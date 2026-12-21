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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 224.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 6,007,880 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3049714 | Procollagen type I.N-terminal propeptide [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.991 | 129,690 |
| 42869547 | Procollagen type III.N-terminal propeptide [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.972 | 3,910 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 46236287 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Pleural fluid by Immunoassay | LOINC | TRUE | ng/L | 0.951 | 0 |
| 3051252 | Vasoactive intestinal peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.946 | 0 |
| 46236075 | Procollagen type I.N-terminal propeptide [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.946 | 17,060 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3052295 | Natriuretic peptide B [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.941 | 23,020 |
| 40758355 | Pancreatic polypeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.936 | 0 |
| 36031546 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.936 | 0 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 40760866 | Procollagen type III.N-terminal propeptide [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 3031569 | Natriuretic peptide B [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.929 | 11,995,540 |
| 3041449 | Collagen crosslinked C-telopeptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.926 | 321,910 |
| 3010391 | Collagen crosslinked N-telopeptide/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*6 | 0.924 | 61,200 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 37208672 | Procollagen type III N-terminal propeptide mass concentration in serum | SNOMED | TRUE |  | 0.911 | 0 |
| 3028054 | Vasoactive intestinal peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.908 | 17,460 |
| 3017388 | Collagen crosslinked N-telopeptide/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | /10*6 | 0.908 | 3,740 |
| 646953 | Natriuretic peptide B [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.902 | 0 |
| 3045170 | Collagen crosslinked N-telopeptide/Creatinine [Ratio] in Urine | LOINC | TRUE | mg/mol | 0.900 | 7,950 |
| 37169331 | Collagen cross linked N-telopeptide/creatinine molar concentration ratio in urine | SNOMED | TRUE |  | 0.896 | 0 |
| 3044171 | Collagen crosslinked N-telopeptide/Creatinine [Molar ratio] in Urine by Immunoassay | LOINC | TRUE | /10*6 | 0.895 | 2,120 |
| 1469998 | Natriuretic peptide B [Mass/volume] adjusted for eGFR in Serum or Plasma | LOINC | TRUE | ng/L | 0.891 | 0 |
| 3042993 | Collagen crosslinked N-telopeptide/Creatinine [Molar ratio] in 24 hour Urine by Immunoassay | LOINC | TRUE | /10*6 | 0.884 | 0 |
| 3040526 | Collagen crosslinked C-telopeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.882 | 0 |
| 40759746 | Procollagen type III [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.878 | 0 |
| 3023589 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.876 | 2,670 |
| 37208671 | Procollagen type III N-terminal propeptide arbitrary concentration in serum | SNOMED | TRUE |  | 0.876 | 0 |
| 3053321 | Collagen crosslinked C-telopeptide/Creatinine [Ratio] in Urine | LOINC | TRUE | mg/mol | 0.872 | 0 |
| 3028330 | Procollagen type III [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 647560 | Vasoactive intestinal peptide [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3039416 | Vasoactive intestinal peptide [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 648230 | Collagen crosslinked N-telopeptide [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3045969 | Collagen crosslinked N-telopeptide/Creatinine [Molar ratio] in Specimen by Immunoassay | LOINC | TRUE | /10*3 | 0.858 | 0 |
| 3021530 | Procollagen type I [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.857 | 1,690 |
| 3049183 | Collagen crosslinked C-telopeptide [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.852 | 0 |
| 3033670 | Parathyrin related protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.851 | 75,230 |
| 648631 | Collagen crosslinked N-telopeptide/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.850 | 0 |
| 3014038 | Collagen crosslinked N-telopeptide [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.848 | 37,410 |
| 3044942 | Collagen crosslinked N-telopeptide [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.848 | 4,680 |
| 46236288 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Peritoneal dialysis fluid by Immunoassay | LOINC | TRUE | ng/L | 0.845 | 0 |
| 37169922 | Vasoactive intestinal peptide mass concentration in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 37170328 | Carboxy-terminal telopeptide of type I collagen mass concentration in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 3008440 | Collagen crosslinked N-telopeptide [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.839 | 35,490 |
| 36032414 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --10M post sham feeding | LOINC | TRUE | ng/L | 0.839 | 0 |
| 36031351 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --30M post sham feeding | LOINC | TRUE | ng/L | 0.839 | 0 |
| 36032407 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --25M post sham feeding | LOINC | TRUE | ng/L | 0.838 | 0 |
| 4213656 | Procollagen type III N-terminal propeptide level | SNOMED | TRUE |  | 0.838 | 0 |
| 37172556 | Vasoactive intestinal peptide molar concentration in plasma | SNOMED | TRUE |  | 0.838 | 0 |
| 36031231 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --20M post sham feeding | LOINC | TRUE | ng/L | 0.836 | 0 |
| 36031916 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --15M post sham feeding | LOINC | TRUE | ng/L | 0.834 | 0 |
| 3037024 | Collagen crosslinked N-telopeptide [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 0 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 0.832 | 0 |
| 37173045 | PTH-RP (parathyroid hormone-related protein) molar concentration in serum | SNOMED | TRUE |  | 0.832 | 0 |
| 36031951 | Pancreatic polypeptide [Mass/volume] in Serum or Plasma --5M post sham feeding | LOINC | TRUE | ng/L | 0.832 | 0 |
| 44816885 | Collagen crosslinked C-telopeptide [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 0 |
| 37171010 | Vasoactive intestinal peptide mass concentration in plasma | SNOMED | TRUE |  | 0.828 | 0 |
| 37172253 | Collagen N-telopeptide fragments mass concentration in serum | SNOMED | TRUE |  | 0.827 | 0 |
| 4008117 | Collagen crosslinked N-telopeptide measurement | SNOMED | TRUE |  | 0.827 | 385,400 |
| 646465 | Collagen crosslinked C-telopeptide [Measurement] in Urine | LOINC | FALSE |  | 0.826 | 0 |
| 37173001 | Vasoactive intestinal polypeptide mass concentration in serum | SNOMED | TRUE |  | 0.825 | 0 |
| 40761054 | Collagen crosslinked C-telopeptide [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.824 | 0 |
| 4166553 | Procollagen type I amino-terminal propeptide level | SNOMED | TRUE |  | 0.796 | 7,090 |
| 3018329 | Vasoactive intestinal peptide [Mass/time] in 24 hour Urine | LOINC | TRUE | ng/(24.h) | 0.795 | 0 |
| 37172540 | PTHrP (parathyroid hormone related peptide) molar concentration in plasma | SNOMED | TRUE |  | 0.795 | 0 |
| 37173121 | Fasting beta-carboxy-terminal telopeptide of type I collagen mass concentration in plasma | SNOMED | TRUE |  | 0.788 | 0 |
| 3037534 | Parathyrin related protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.784 | 32,160 |
| 44812287 | Serum procollagen type I N-terminal propeptide measurement | SNOMED | TRUE |  | 0.781 | 0 |
| 3034504 | Parathyrin.C-terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.777 | 0 |
| 40758334 | Vasoactive intestinal peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.769 | 0 |
| 44789299 | Parathyroid hormone related peptide measurement | SNOMED | TRUE |  | 0.767 | 0 |
| 37208840 | PTH (parathyroid hormone) mass concentration in serum | SNOMED | TRUE |  | 0.766 | 0 |
| 3024182 | Parathyrin.mid molecule [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.764 | 0 |
| 4295025 | Plasma parathyroid hormone related peptide measurement | SNOMED | TRUE |  | 0.762 | 0 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.760 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9889 | b-pbnp-vt |  |  | 103 | 86 | 100% | name+values | 16.5 | [154, 244, 474, 976, 1491, 2043, 3093, 4464, 6853] |  |  | ABOVE 10% | B -Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi, vieritutkimus |  | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 9890 | b-probnp | ng/l | ng/l | 1344 | 597 | 88% | name+unit+values | 0 | [130, 215, 345, 567, 843, 1186, 1658, 2403, 4000] | AF[0,300] AM[0,300] | N[297];A[842] |  |  | Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 9891 | b-probnp |  |  | 189 | 154 | 12% | name | 85.19 |  | AF[0,300] AM[0,300] | N[99];A[36] | ABOVE 22%, BELOW 61% |  | Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 9892 | b-probnp-o | ng/l | ng/l | 139 | 102 | 60% | name+unit+values | 0 | [124, 288, 476, 737, 1316, 1813, 2283, 2945, 5451] | AF[,1800] AM[,1800] | N[59];H[13] |  |  |  | Blood | Qualitative test (also semi-quantitative) | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 9893 | fp-kollageenii:nbeta-karboksiterminaalinentelopeptidi | ug/l | ug/l | 429 | 316 | 100% | name+unit+values | 0 | [0.08, 0.14, 0.17, 0.22, 0.26, 0.3, 0.36, 0.47, 0.64] |  | N[152];A[6] |  |  |  | Fasting plasma |  | Collagen type I.beta C-telopeptide [Mass/volume] in Serum or Plasma --fasting |
| 9894 | fp-vip | pmol/l | pmol/l | 434 | 310 | 87% | name+unit+values | 1.38 | [5.4, 7.8, 9.7, 11, 12, 14, 16, 20, 27] | AF[0,23] AM[0,23] | N[106];A[38] |  | fP-Vasoaktiivinen intestinaalinen peptidi |  | Fasting plasma |  | Vasoactive intestinal peptide [Moles/volume] in Serum or Plasma --fasting |
| 9895 | fs-pp | pmol/l | pmol/l | 1224 | 500 | 77% | name+unit+values | 0.33 | [17.2, 24.5, 31.7, 40, 49.1, 64.8, 80.4, 112, 161] | AF[,100] AM[,100] | N[265];A[192];H[91] |  | fS-Haimaperäinen peptidi |  | Fasting serum |  | Pancreatic polypeptide [Moles/volume] in Serum or Plasma --fasting |
| 9896 | fs-pp |  |  | 365 | 174 | 23% | name | 100 |  | AF[,100] AM[,100] | N[87];A[17] | ABOVE 5%, BELOW 87% | fS-Haimaperäinen peptidi |  | Fasting serum |  | Pancreatic polypeptide [Moles/volume] in Serum or Plasma --fasting |
| 9897 | natriureettinenpeptidi,b-tyypinn-terminaalinenpropeptidi,plasmasta | ng/l | ng/l | 190 | 162 | 67% | name+unit+values | 0 | [31, 59, 129, 393, 614, 1404, 2748, 4887, 10150] | AF[,125] | N[64];A[18];H[108] |  |  |  |  |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9898 | p-bnp | ng/l | ng/l | 94632 | 31491 | 94% | name+unit+values | 0 | [20, 37, 59, 89.3, 133, 197, 292, 461, 888] | AF[,100] AM[,100] MF[,35] MM[,35] | N[1782];A[56636];AA[8];H[6037] |  | P -Natriureettinen peptidi, B-tyypin (32-) |  | Plasma |  | Natriuretic peptide B [Mass/volume] in Serum or Plasma |
| 9899 | p-bnp |  |  | 5670 | 3716 | 6% | name | 100 |  | AF[,100] AM[,100] MF[,35] MM[,35] | N[54];A[1802];AA[8] | ABOVE 4%, BELOW 38% | P -Natriureettinen peptidi, B-tyypin (32-) |  | Plasma |  | Natriuretic peptide B [Mass/volume] in Serum or Plasma |
| 9900 | p-natriureett.peptidin-termin.propept.vieritl | ng/l | ng/l | 169 | 111 | 86% | name+unit+values | 0 | [91, 210, 315, 689, 937, 1614, 2254, 3656, 5588] |  | H[149] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9901 | p-natriureettinenpeptidi,b-tyypinn-terminaalin | ng/l | ng/l | 6824 | 3006 | 88% | name+unit+values | 0 | [83, 148, 233, 373, 626, 1036, 1739, 3047, 6029] | AF[,352] AM[,229] | A[4621] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9902 | p-natriureettinenpeptidi,b-tyypinn-terminaalin |  |  | 971 | 747 | 12% | name | 100 |  | AF[,352] AM[,229] |  | BELOW 26% |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9903 | p-natriureettinenpeptidi,b-tyypn-term.propeptidi | ng/l | ng/l | 3583 | 2093 | 91% | name+unit+values | 0 | [101, 180, 296, 491, 842, 1401, 2248, 3775, 7210] | AF[0,738] AM[0,486] | A[2268] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9904 | p-natriureettinenpeptidi,b-tyypn-term.propeptidi |  |  | 335 | 308 | 9% | name | 100 |  | AF[0,738] AM[0,486] |  | BELOW 92% |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9905 | p-probnp | ng/l | ng/l | 395377 | 120049 | 95% | name+unit+values | 0.14 | [81, 143, 238, 396, 664, 1090, 1750, 2904, 5863] | AF[0,352] AM[0,241] MF[0,155] MM[0,84] | N[40788];A[161167];H[77081];HH[10] |  | P -Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9906 | p-probnp |  |  | 22277 | 16094 | 5% | name | 100 |  | AF[0,247] AM[0,194] MF[0,155] MM[0,84] | N[6263];A[654];H[56] | ABOVE 3%, BELOW 82% | P -Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9907 | p-pthrp | pmol/l | pmol/l | 128 | 111 | 14% | name+unit+values | 14.84 | [0.68, 0.77, 0.92, 1.1, 1.4, 1.9, 2.8, 3.5, 6.9] |  | N[11];A[43];H[12] |  | P -Parathormonin kaltainen peptidi |  | Plasma |  | Parathyroid hormone-related protein [Moles/volume] in Serum or Plasma |
| 9908 | p-pthrp |  |  | 788 | 720 | 86% | name | 97.46 |  | AF[0,1.3] AM[,1.3] | N[109];A[8] | BELOW 90% | P -Parathormonin kaltainen peptidi |  | Plasma |  | Parathyroid hormone-related protein [Moles/volume] in Serum or Plasma |
| 9909 | pf-probnp | ng/l | ng/l | 166 | 134 | 66% | name+unit+values | 1.81 | [160, 317, 626, 946, 1372, 2065, 3277, 5590, 9792] |  |  |  | Pf-Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi |  | Pleural fluid |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Pleural fluid |
| 9910 | s-ictp | ug/l | ug/l | 858 | 612 | 92% | name+unit+values | 0 | [2.7, 3.3, 3.8, 4.4, 4.9, 5.8, 6.6, 8.1, 11.3] |  | N[23];A[374];H[18] |  | S -Kollageeni I:n karboksiterminaalinen telopeptidi |  | Serum |  | Collagen type I C-telopeptide [Mass/volume] in Serum or Plasma |
| 9911 | s-piiinp | ug/l | ug/l | 2148 | 1312 | 89% | name+unit+values | 0.14 | [5.2, 6.2, 7.05, 8, 8.9, 9.7, 11, 12.45, 15.3] | AF[4.95,8.1] AM[,8.1] | N[63];A[677];H[79] |  | S -Prokollageeni III:n aminoterminaalinen propeptidi |  | Serum |  | Procollagen type III N-terminal propeptide [Mass/volume] in Serum or Plasma |
| 9912 | s-piiinp |  |  | 235 | 169 | 10% | name+values | 21.7 | [7.1, 8.1, 9, 9.9, 11, 12, 13.8, 15, 17] |  | A[75];H[10] | ABOVE 3% | S -Prokollageeni III:n aminoterminaalinen propeptidi |  | Serum |  | Procollagen type III N-terminal propeptide [Mass/volume] in Serum or Plasma |
| 9913 | s-pinp | ug/l | ug/l | 3765 | 1753 | 97% | name+unit+values | 0 | [17.5, 23, 30, 36, 45, 57, 72, 99, 175] | AF[15,59] AM[15,59] | N[541];A[839];L[37];H[316] |  | S -Prokollageeni I:n aminoterminaalinen propeptidi |  | Serum |  | Procollagen type I N-terminal propeptide [Mass/volume] in Serum or Plasma |
| 9914 | s-pinp |  |  | 134 | 112 | 3% | name | 93.28 |  | AF[15,59] AM[15,59] | A[61] | BELOW 26% | S -Prokollageeni I:n aminoterminaalinen propeptidi |  | Serum |  | Procollagen type I N-terminal propeptide [Mass/volume] in Serum or Plasma |
| 9915 | s-probnp | ng/l | ng/l | 2563 | 2138 | 92% | name+unit+values | 0 | [28.2, 42.7, 58.6, 79.8, 109.3, 151, 219, 430, 1290] | AF[0,125] AM[,125] | N[849];A[81];H[861] |  | S -Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi |  | Serum |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9916 | s-probnp |  |  | 211 | 207 | 8% | name | 93.84 |  |  | N[25];A[14] | BELOW 79% | S -Natriureettinen peptidi, B-tyypin N-terminaalinen propeptidi |  | Serum |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 9917 | u-intp | nmol/mmol | nmol/mmol | 2140 | 1034 | 65% | name+unit+values | 0 | [16, 23, 29, 36, 43, 54, 69, 93, 150] | AF[,65] AM[,63] | N[7];A[468];H[65] |  | U -Kollageeni I:n aminoterminaalinen telopeptidi |  | Urine |  | Collagen type I N-telopeptide/Creatinine [Molar ratio] in Urine |
| 9918 | u-intp |  |  | 1086 | 611 | 33% | name | 95.03 |  |  | N[670];A[17];L[54];H[218] | ABOVE 2%, BELOW 1% | U -Kollageeni I:n aminoterminaalinen telopeptidi |  | Urine |  | Collagen type I N-telopeptide in Urine |

