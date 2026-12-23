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
Here is group 55.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 2,690 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 44,200 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.946 | 16,160 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.932 | 0 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.909 | 275,740 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.896 | 0 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 0 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 233,686,740 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.887 | 3,642,490 |
| 3033740 | Microorganism or agent identified in Specimen | LOINC | TRUE |  | 0.875 | 132,650 |
| 3038812 | Alkaline phosphatase.liver 1 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3026863 | Hepatic function 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 131,830 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 0 |
| 3042572 | Alkaline phosphatase.liver 2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 3026942 | Alkaline phosphatase.liver 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.865 | 2,620 |
| 3021434 | Alkaline phosphatase.liver 1/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.864 | 2,710 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.859 | 64,100 |
| 3004595 | Liver cytosol Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.848 | 85,160 |
| 3016914 | Bacteria identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.845 | 87,480 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.842 | 11,270 |
| 36031377 | Macrophages [#/area] in Prostatic fluid by Light microscopy | LOINC | TRUE | 1 | 0.839 | 0 |
| 3016298 | Mycobacterium sp identified in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.820 | 7,880 |
| 3003279 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma by Heat stability | LOINC | TRUE | U/L | 0.819 | 0 |
| 3020458 | Soluble liver Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 0 |
| 4057441 | Identification of microorganisms in CSF | SNOMED | TRUE |  | 0.819 | 0 |
| 40760858 | Liver cytosol Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.816 | 0 |
| 3000088 | Virus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.815 | 2,970 |
| 36305419 | Bacteria identified in Cerebral spinal fluid by Aerobe culture | LOINC | TRUE |  | 0.811 | 0 |
| 3002996 | Fungus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.810 | 6,910 |
| 3012013 | Amoeba identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.806 | 0 |
| 40484956 | Organism isolated in cerebrospinal fluid specimen by microbial culture | SNOMED | TRUE |  | 0.803 | 0 |
| 36031200 | Hepatocellular carcinoma risk panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 46235131 | Bacteria identified in Cerebral spinal fluid by Latex agglutination | LOINC | TRUE |  | 0.801 | 0 |
| 37020961 | Microorganism identified in Isolate or Specimen by Molecular genetics method | LOINC | TRUE |  | 0.800 | 2,870 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 7,800 |
| 40759838 | Liver cytosol Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.797 | 0 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 190,160 |
| 3005354 | Leptospira sp identified in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.796 | 0 |
| 36303545 | Bacteria identified in Cerebral spinal fluid by Anaerobe culture | LOINC | TRUE |  | 0.793 | 0 |
| 3000745 | Histiocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.788 | 0 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.788 | 5,200 |
| 3017611 | Mycoplasma sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.786 | 4,240 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.785 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.782 | 12,736,890 |
| 3044715 | Alkaline phosphatase.liver [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.781 | 0 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.779 | 76,162,200 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.779 | 3,560 |
| 4098135 | Hepatic function panel | SNOMED | TRUE |  | 0.777 | 7,504,200 |
| 3032249 | Soluble liver Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.777 | 0 |
| 645820 | Liver cytosol Ab [Measurement] in Serum | LOINC | FALSE |  | 0.777 | 0 |
| 1091745 | Staphylococcus sp identified in Specimen | LOINC | TRUE |  | 0.776 | 0 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.773 | 0 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 3040478 | Histiocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.770 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3031757 | Liver cytosol Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.768 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 655,680 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.763 | 0 |
| 3048564 | Hepatitis C virus FibroSURE panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 7,290 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.760 | 0 |
| 1091765 | Leukocyte clumps [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.750 | 0 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.750 | 2,169,020 |
| 3051014 | Leukocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.749 | 1,429,420 |
| 3035711 | Parasite identified in Serum by Light microscopy | LOINC | TRUE |  | 0.742 | 0 |
| 3042247 | Macrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.740 | 0 |
| 36305032 | Tobacco use panel | LOINC | TRUE |  | 0.738 | 0 |
| 1091433 | Microorganism identified by MS.MALDI-TOF in Positive blood culture | LOINC | TRUE |  | 0.737 | 0 |
| 3012782 | Monocytes+Macrophages [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 0 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.727 | 0 |
| 3010714 | Monocytes+Macrophages [Presence] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.713 | 0 |
| 40770446 | Leukocyte clumps [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.713 | 493,940 |
| 46235829 | Microorganism identified in Isolate by MS.MALDI-TOF | LOINC | TRUE |  | 0.710 | 0 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.709 | 0 |
| 40766280 | Leukocytes in 24 hour Urine sediment by Microscopy | LOINC | TRUE | /(24.h) | 0.708 | 0 |
| 4059213 | Serology: bacteria identified | SNOMED | TRUE |  | 0.707 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.704 | 407,940 |
| 46273413 | Organism isolated in blood by culture | SNOMED | TRUE |  | 0.702 | 0 |
| 36304235 | Microorganism identified event index case | LOINC | TRUE |  | 0.700 | 0 |
| 3016287 | Viral sequencing [Identifier] in Serum by Sequencing | LOINC | TRUE |  | 0.694 | 0 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.693 | 3,860 |
| 903650 | Cigarettes pack-years smoked during life | OMOP Extension | TRUE |  | 0.689 | 0 |
| 40765290 | PhenX - tobacco - smoking status - adult protocol 030602 | LOINC | TRUE |  | 0.686 | 0 |
| 40765289 | PhenX - tobacco - smoking status - adolescent protocol 030601 | LOINC | TRUE |  | 0.658 | 0 |
| 37208712 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Tobacco total score | SNOMED | TRUE |  | 0.614 | 0 |
| 40765239 | PhenX - tobacco - nicotine dependence protocol 031001 | LOINC | TRUE |  | 0.593 | 0 |
| 4165427 | Reasons for smoking scale | SNOMED | TRUE |  | 0.592 | 0 |
| 40765912 | Tobacco IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.590 | 0 |
| 4165132 | Occasions for smoking scale | SNOMED | TRUE |  | 0.586 | 0 |
| 4203316 | Nicotine measurement | SNOMED | TRUE |  | 0.532 | 295,320 |
| 40765234 | PhenX - tobacco - 30D quantity and frequency - adult protocol 030802 | LOINC | TRUE |  | 0.529 | 0 |
| 40484023 | Number of alcohol units consumed on heaviest drinking day | SNOMED | TRUE |  | 0.527 | 0 |
| 649379 | Nicotine [Measurement] in Urine | LOINC | FALSE |  | 0.514 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2541 | -mikrx |  |  | 1664 | 908 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism identified in Specimen |
| 2542 | -mirc |  |  | 148 | 148 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism identified in Specimen |
| 2543 | b-pakk-e |  |  | 249 | 10 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2544 | f-pakkasl |  |  | 108 | 63 | 100% | name | 100 |  |  | N[19] |  |  |  | Feces |  |  |
| 2545 | fs-pak-1 |  |  | 1304 | 1064 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2546 | fs-pak-3 |  |  | 754 | 568 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2547 | fs-pak-4 |  |  | 1224 | 1084 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2548 | fs-pak-8 |  |  | 263 | 224 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2549 | fs-pak7 |  |  | 252 | 213 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2550 | fs-ttpak11 |  |  | 153 | 121 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2551 | fs-ttpaka |  |  | 5425 | 4680 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2552 | fs-ttpakmu |  |  | 138 | 124 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 2553 | li-mikrobx |  |  | 247 | 211 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Microorganism identified in Cerebral spinal fluid |
| 2554 | maksa-1-is | u/l | u/l | 1048 | 923 | 94% | name+unit+values | 0 | [35, 46, 53, 61, 70, 78, 89, 109, 158] | AF[,68] AM[,67] | A[547] |  |  |  |  | Isoenzymes | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis |
| 2555 | maksa-2-is | u/l | u/l | 1051 | 927 | 94% | name+unit+values | 0 | [4, 5, 6, 7, 9, 12, 18, 28, 56] | AF[,12] AM[,12] | A[432] |  |  |  |  | Isoenzymes | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis |
| 2556 | p-pakk-si |  |  | 268 | 52 | 100% | name | 100 |  |  | N[29] |  |  |  | Plasma |  |  |
| 2557 | s-maksa |  |  | 108 | 91 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatic function panel - Serum or Plasma |
| 2558 | s-maksa-1 | u/l | u/l | 116 | 105 | 95% | name+unit+values | 0 | [30.2, 43, 51.1, 61.1, 65.3, 70.4, 79.4, 87.5, 100.3] |  | H[43] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2559 | s-maksa-2 | u/l | u/l | 111 | 100 | 90% | name+unit+values | 0 | [4, 5, 6, 6.9, 7.3, 8.1, 9.5, 13, 18.2] |  | H[21] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2560 | s-maksa1 | u/l | u/l | 172 | 162 | 95% | name+unit+values | 0 | [35, 43, 52, 58, 67, 81, 90, 101, 154] |  | A[86] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2561 | s-maksa2 | u/l | u/l | 170 | 159 | 94% | name+unit+values | 0 | [4, 5, 6, 8, 9, 11, 15, 22, 46] |  | A[64] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2562 | s-maksaab |  |  | 1129 | 712 | 100% | name | 100 |  |  | N[171] | NEG <1% |  |  | Serum |  | Liver Ab [Presence] in Serum |
| 2563 | s-maksap |  |  | 149 | 124 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatic function panel - Serum or Plasma |
| 2564 | s-makspak |  |  | 778 | 587 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatic function panel - Serum or Plasma |
| 2565 | s-mikrobx |  |  | 358 | 307 | 100% | name | 100 |  |  | N[103] |  |  |  | Serum |  | Microorganism identified in Serum |
| 2566 | s-pakkas |  |  | 1479 | 749 | 100% | name | 100 |  |  | N[386] |  |  |  | Serum |  |  |
| 2567 | s-pakkase |  |  | 264 | 103 | 100% | name | 100 |  |  | N[82] |  |  |  | Serum |  |  |
| 2568 | s-pakkask |  |  | 1070 | 147 | 100% | name | 100 |  |  | N[113] |  |  |  | Serum |  |  |
| 2569 | s-pakkasl |  |  | 927 | 241 | 100% | name | 100 |  |  | N[124] |  |  |  | Serum |  |  |
| 2570 | s-pakkasn |  |  | 563 | 204 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2571 | s-pakkasv |  |  | 366 | 130 | 100% | name | 100 |  |  | N[35] |  |  |  | Serum |  |  |
| 2572 | s-ttpaka |  |  | 407 | 403 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2573 | sp-pakd |  |  | 140 | 21 | 100% | name | 100 |  |  | N[71] |  |  |  | Sperm / semen |  |  |
| 2574 | tupakka | u/24h | u/24h | 599 | 593 | 85% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 10] |  |  |  |  |  |  |  | Cigarettes smoked per day |
| 2575 | tupakka |  |  | 104 | 103 | 15% | name | 100 |  |  |  |  |  |  |  |  | Tobacco smoking status |
| 2576 | u-makrof | u/field | u/field | 130 | 113 | 58% | name+unit+values | 6.92 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Macrophages [#/area] in Urine sediment by Microscopy |
| 2577 | u-makrof. | u/field | u/field | 194 | 143 | 9% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 1] |  | N[194] |  |  |  | Urine |  | Macrophages [#/area] in Urine sediment by Microscopy |
| 2578 | u-makrof. |  |  | 1958 | 577 | 91% | name | 100 |  |  | N[1958] |  |  |  | Urine |  | Macrophages in Urine sediment by Microscopy |

