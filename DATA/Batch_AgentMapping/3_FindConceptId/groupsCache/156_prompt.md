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
Here is group 156.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025149 | Bordetella pertussis IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 1,000 |
| 3026048 | Bordetella pertussis IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 11,090 |
| 3026883 | Bordetella pertussis IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3036048 | Francisella tularensis Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3016184 | Myelin associated glycoprotein Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3037988 | Bordetella pertussis IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.966 | 9,080 |
| 3031664 | Bordetella pertussis IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.965 | 4,030 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 3037670 | Bordetella pertussis IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 9,480 |
| 3015433 | Francisella tularensis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.962 | 3,230 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 6,820 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3013620 | Francisella tularensis IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 3,160 |
| 3020616 | Bordetella pertussis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3022070 | Francisella tularensis Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.946 | 0 |
| 3018198 | Francisella tularensis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 1,980 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 0 |
| 3030321 | Francisella tularensis Ab [Titer] in Serum by Tube agglutination | LOINC | TRUE | 1 | 0.940 | 0 |
| 3009188 | Myelin associated glycoprotein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3029737 | Francisella tularensis IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.940 | 2,080 |
| 3015308 | Myelin associated glycoprotein IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 1,660 |
| 3026555 | Bordetella pertussis.pertussis toxin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.935 | 7,000 |
| 3013136 | Bordetella pertussis.pertussis toxin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 1,280 |
| 3026011 | Bordetella pertussis.pertussis toxin IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 2,980 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.934 | 78,960 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.933 | 72,770 |
| 3026994 | Bordetella pertussis filamentous hemagglutinin IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 1,720 |
| 3043302 | Myelin associated glycoprotein Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3042807 | Francisella tularensis IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 0 |
| 3029765 | Francisella tularensis IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 2,090 |
| 3023593 | Bordetella pertussis Ab [Presence] in Serum | LOINC | TRUE |  | 0.930 | 0 |
| 3030954 | Francisella tularensis Ab [Titer] in Serum by Microagglutination | LOINC | TRUE | 1 | 0.930 | 0 |
| 3017903 | Francisella tularensis Ab [Presence] in Serum | LOINC | TRUE |  | 0.929 | 0 |
| 1002273 | Francisella tularensis IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.928 | 0 |
| 3010398 | Bordetella pertussis filamentous hemagglutinin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3008094 | Myelin associated glycoprotein Ab [Units/volume] in Serum by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 646704 | Francisella tularensis IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 1002424 | Francisella tularensis IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.926 | 0 |
| 3010614 | Francisella tularensis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 648583 | Francisella tularensis IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3004183 | Francisella tularensis Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.922 | 0 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 647442 | Bordetella pertussis IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.922 | 0 |
| 3012971 | Bordetella pertussis filamentous hemagglutinin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 7,420 |
| 645325 | Bordetella pertussis IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.920 | 0 |
| 36031188 | Dermatophagoides pteronyssinus recombinant (rDer p) 23 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 646477 | Myelin associated glycoprotein Ab [Measurement] in Serum | LOINC | FALSE |  | 0.919 | 0 |
| 3020546 | Myelin associated glycoprotein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.917 | 8,710 |
| 646022 | Bordetella pertussis IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.916 | 0 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 250,340 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 214,350 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 3014550 | Francisella tularensis IgM Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.914 | 0 |
| 3037089 | Francisella tularensis IgG Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.913 | 0 |
| 21494265 | Dermatophagoides pteronyssinus native (nDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 645435 | Francisella tularensis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.908 | 138,440 |
| 40766021 | Myelin associated glycoprotein Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 0 |
| 3015468 | Gliadin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.906 | 143,310 |
| 3009066 | Myelin associated glycoprotein IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 4,470 |
| 40766022 | Myelin associated glycoprotein Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 0 |
| 3035707 | Francisella tularensis IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.901 | 0 |
| 42868604 | Francisella tularensis IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 36717948 | Francisella tularensis IgM antibody level | OMOP Extension | TRUE |  | 0.898 | 0 |
| 3016179 | Bordetella pertussis IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.898 | 0 |
| 646044 | Bordetella pertussis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 3025018 | Bordetella pertussis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.895 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.895 | 0 |
| 40766189 | Gliadin peptide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.893 | 32,790 |
| 3014913 | Francisella tularensis Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3020602 | Francisella tularensis IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.891 | 31,430 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 529,850 |
| 3018553 | Bordetella parapertussis Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 0 |
| 40766183 | Gliadin peptide IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 39,580 |
| 3036030 | Mite dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 0 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 3006320 | Francisella tularensis Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.883 | 0 |
| 3045254 | Francisella tularensis Ab [Presence] in Serum by Microagglutination | LOINC | TRUE |  | 0.882 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 143,900 |
| 1617651 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 3007732 | Bordetella pertussis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 2,640 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 554,860 |
| 1989618 | Bordetella pertussis Ab.IgG panel - Serum | LOINC | TRUE |  | 0.870 | 0 |
| 3008860 | Bordetella pertussis IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.869 | 4,510 |
| 3015099 | Bordetella pertussis IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 3028497 | Francisella tularensis Ag [Presence] in Serum | LOINC | TRUE |  | 0.867 | 0 |
| 3041069 | Gliadin Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 0 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.865 | 0 |
| 3008640 | Bordetella pertussis IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.865 | 0 |
| 37021531 | Myelin oligodendrocyte glycoprotein Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.864 | 5,990 |
| 3008427 | Bordetella pertussis IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.860 | 7,820 |
| 3017005 | Myelin associated glycoprotein Ab [Presence] in Serum | LOINC | TRUE |  | 0.858 | 1,330 |
| 3029768 | Myelin associated glycoprotein Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.855 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3040779 | Francisella tularensis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 0 |
| 1469489 | Myelin oligodendrocyte glycoprotein IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.853 | 0 |
| 3017073 | Bordetella pertussis IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.850 | 9,900 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 8,190 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.847 | 0 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.847 | 0 |
| 3017317 | Gliadin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.847 | 15,150 |
| 1175331 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.846 | 0 |
| 3017536 | Myelin associated glycoprotein IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 0 |
| 3014418 | Myelin associated glycoprotein Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.843 | 1,880 |
| 3017830 | Gliadin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.842 | 14,400 |
| 42529447 | Myelin oligodendrocyte glycoprotein IgG Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.838 | 1,260 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.837 | 0 |
| 3033161 | Myelin associated glycoprotein/Sulfated glucuronic paragloboside Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.836 | 0 |
| 42528734 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.836 | 0 |
| 37020271 | Myelin oligodendrocyte glycoprotein Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.834 | 0 |
| 3034890 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.833 | 0 |
| 1469657 | Peanut components allergen IgE panel - Serum by Immunoassay | LOINC | TRUE |  | 0.822 | 0 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3050371 | Gliadin peptide IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.819 | 92,610 |
| 1091832 | Egg Comprehensive IgE Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3048403 | Gliadin peptide IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.817 | 21,630 |
| 648378 | Gliadin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.816 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 3966346 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.813 | 0 |
| 646403 | Gliadin IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.811 | 0 |
| 3965553 | Epidermal Allergen Mix (Dog dander+Cat epithelium+Horse dander) Ab.IgE panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 3050426 | Respiratory allergen panel, US - Southern Florida - Serum | LOINC | TRUE |  | 0.789 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6965 | -frtuab |  |  | 1237 | 1101 | 94% | name | 99.51 |  |  | N[257];A[7] | POS <1%, NEG 11%, BELOW 70% | -Francisella tularensis, vasta-aineet |  |  |  | Francisella tularensis Ab [Titer] in Serum |
| 6966 | cladosporiumherbarum(m2),ige-vasta-aineet |  |  | 137 | 134 | 87% | name | 100 |  |  |  | BELOW 82% |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6967 | dpteroe | u/ml | u/ml | 218 | 197 | 69% | name+unit+values | 0 | [0.01, 0.02, 0.04, 0.1, 0.16, 0.3, 0.63, 1.3, 9.8] | AF[,0.35] | A[86] |  |  | Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 6968 | myeliiniinassosioituvaglykoproteiini,vasta-aineet | e6/l | e6/l | 248 | 210 | 43% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 3, 6] |  | A[10] |  |  |  |  |  | Myelin associated glycoprotein Ab [Units/volume] in Serum |
| 6969 | myeliiniinassosioituvaglykoproteiini,vasta-aineet |  |  | 330 | 285 | 57% | name+values | 3.03 | [0, 0, 0, 1, 1, 2, 4, 7, 16] | AF[,10] AM[,10] | N[274];H[49] |  |  |  |  |  | Myelin associated glycoprotein Ab [Units/volume] in Serum |
| 6970 | pölyerittely,ruokaerittelyjakomponentit,igevasta-aineet,seerumista |  |  | 104 | 102 | 100% | name | 100 |  |  | N[31] |  |  |  |  |  | Allergen IgE Ab panel - Serum |
| 6971 | pölyryhmä(phadiatop),igevasta-aineet,seerumista | u/ml | u/ml | 158 | 152 | 46% | name+unit+values | 0 | [0.12, 0.19, 0.26, 0.49, 0.65, 1.2, 2.1, 5.1, 14] |  | A[101] |  |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 6972 | pölyryhmä(phadiatop),igevasta-aineet,seerumista |  |  | 187 | 176 | 54% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 6973 | s-allige,cladosporiumherbarum,home/mögel |  |  | 730 | 725 | 96% | name | 100 |  |  | N[608] | NEG 5%, BELOW 82% |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6974 | s-allige,dermatophagoidespteronyssinus,pölypun |  |  | 515 | 511 | 85% | name | 100 |  |  | N[431] | NEG 4%, BELOW 78% |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 6975 | s-allige,dermatophagoidespteronyssinus,pölypunkki/dammvalster |  |  | 134 | 133 | 79% | name | 100 |  |  | N[134] |  |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 6976 | s-bopeab |  |  | 4312 | 3658 | 100% | name | 100 |  |  | N[619] | POS <1%, NEG <1% | S -Bordetella pertussis, vasta-aineet |  | Serum |  | Bordetella pertussis Ab in Serum |
| 6977 | s-bopeaba | iu/ml | iu/ml | 1117 | 1037 | 27% | name+unit+values | 0 | [1.3, 1.8, 2.1, 2.8, 3.5, 4.7, 7.2, 13.3, 23] | AF[,10] AM[,10] | N[263];A[87];H[155] |  | S -Bordetella pertussis, IgA-vasta-aineet |  | Serum |  | Bordetella pertussis IgA Ab [Units/volume] in Serum |
| 6978 | s-bopeaba |  |  | 3015 | 2845 | 73% | name+values | 95.72 | [3, 5, 7, 11, 15, 20, 25, 29, 44] | AF[0,12] AM[0,12] MF[,12] MM[,12] | N[678];A[80];H[39] | POS 2%, NEG 34%, ABOVE 1%, BELOW 56% | S -Bordetella pertussis, IgA-vasta-aineet |  | Serum |  | Bordetella pertussis IgA Ab [Units/volume] in Serum |
| 6979 | s-bopeabg | iu/ml | iu/ml | 1233 | 1145 | 35% | name+unit+values | 0 | [1.3, 3.6, 6.1, 8.4, 11.3, 16, 27, 51, 91] | AF[,40] AM[,40] MF[,40] | N[269];A[101];H[193] |  | S -Bordetella pertussis, IgG-vasta-aineet |  | Serum |  | Bordetella pertussis IgG Ab [Units/volume] in Serum |
| 6980 | s-bopeabg |  |  | 2147 | 2039 | 62% | name+values | 93.99 | [10, 20.1, 32, 62, 130, 1700, 3200, 4900, 5900] | AF[0,40] AM[0,40] | N[539];A[45];H[31] | POS 2%, NEG 11%, ABOVE 4%, BELOW 75% | S -Bordetella pertussis, IgG-vasta-aineet |  | Serum |  | Bordetella pertussis IgG Ab [Units/volume] in Serum |
| 6981 | s-bopeabm | index | index | 136 | 109 | 6% | name+unit+values | 0 | [0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.7, 2, 2.3] | AF[,1.1] | N[9];A[53];H[33] |  | S -Bordetella pertussis, IgM-vasta-aineet |  | Serum |  | Bordetella pertussis IgM Ab [Ratio] in Serum |
| 6982 | s-bopeabm |  |  | 2130 | 2010 | 92% | name+values | 95.96 | [1, 2, 410, 550, 670, 860, 1000, 1200, 1900] | AF[,1.1] AM[,1.1] MF[,1.1] MM[,1.1] | N[553];A[25];H[6] | POS 2%, NEG 30%, BELOW 62% | S -Bordetella pertussis, IgM-vasta-aineet |  | Serum |  | Bordetella pertussis IgM Ab [Units/volume] in Serum |
| 6983 | s-bordetellapertussis,igavasta-aineet |  |  | 143 | 133 | 85% | name | 100 |  |  | N[31] | NEG 34%, BELOW 26% |  |  | Serum |  | Bordetella pertussis IgA Ab [Units/volume] in Serum |
| 6984 | s-bordetellapertussis,vasta-aineet |  |  | 157 | 150 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | Bordetella pertussis Ab in Serum |
| 6985 | s-cladosporiumherbarum(m2),ige-vasta-aineet | u/ml | u/ml | 240 | 239 | 78% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.01, 0.02, 0.03, 0.08] | AF[,0.35] | N[98] |  |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6986 | s-cladosporiumherbarum,igevasta-aineet | u/ml | u/ml | 167 | 165 | 26% | name+unit+values | 0 | [0, 0, 0.01, 0.01, 0.01, 0.01, 0.02, 0.06, 0.37] | AF[,0.35] | N[101];A[16] |  |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6987 | s-cladosporiumherbarum,igevasta-aineet |  |  | 474 | 458 | 74% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[287] | BELOW 63% |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6988 | s-clahere | u/ml | u/ml | 2501 | 2337 | 33% | name+unit+values | 0.16 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.04, 0.12, 0.42] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1828];A[57];H[202] |  | S -Cladosporium herbarum (m2), IgE-vasta-aineet |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6989 | s-clahere |  |  | 5022 | 4841 | 67% | name+values | 97.11 | [0, 0.01, 0.01, 0.02, 0.03, 0.08, 0.14, 0.31, 0.92] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1172];A[16];H[12] | NEG <1%, BELOW 92% | S -Cladosporium herbarum (m2), IgE-vasta-aineet |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 6990 | s-dermatophagoidespteronyssinus,igevasta-aineet | u/ml | u/ml | 187 | 183 | 37% | name+unit+values | 1.07 | [0.02, 0.04, 0.06, 0.12, 0.4, 0.56, 1.06, 1.86, 3.77] | AF[0,0.35] AM[0,0.35] | N[71];A[87];H[10] |  |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 6991 | s-dermatophagoidespteronyssinus,igevasta-aineet |  |  | 316 | 306 | 63% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[194] | BELOW 65% |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 6992 | s-dgpab |  |  | 1995 | 1779 | 99% | name | 100 |  |  | N[235];A[6] | BELOW <1% | S -Gliadiinipeptidit, deamidoidut, vasta-aineet |  | Serum |  | Gliadin.deamidated Ab in Serum |
| 6993 | s-dgpaba | au | au | 236 | 229 | 3% | name+unit+values | 0 | [10, 14, 19, 24, 30, 36, 45, 60, 106] | AF[,150] AM[,150] | A[6] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin.deamidated IgA Ab [Units/volume] in Serum |
| 6994 | s-dgpaba | eliau/ml | eliau/ml | 2482 | 2405 | 32% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 1, 1.2, 1.5, 2, 3.2] | AF[,7] AM[,7] MF[,7] MM[,7] | H[87] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin.deamidated IgA Ab [Units/volume] in Serum |
| 6995 | s-dgpaba | u/ml | u/ml | 1026 | 962 | 13% | name+unit+values | 0.1 | [0.4, 0.7, 0.8, 1.1, 1.3, 1.9, 3.7, 8, 15] | AF[0,7] AM[0,7] MF[,7] MM[,7] | N[347];A[140];H[77] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin.deamidated IgA Ab [Units/volume] in Serum |
| 6996 | s-dgpaba |  |  | 4046 | 3796 | 52% | name+values | 96.17 | [0.8, 1.5, 7, 9, 14, 22, 32, 61, 157] | AF[,7] AM[,7] MF[,7] MM[,7] | N[664];A[61];H[15] | ABOVE <1%, BELOW 93% | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin.deamidated IgA Ab [Units/volume] in Serum |
| 6997 | s-dgpabg | au | au | 593 | 569 | 4% | name+unit+values | 0 | [2, 3, 6, 8, 12, 15, 20, 26, 50] | AF[,150] AM[,150] | A[14] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin.deamidated IgG Ab [Units/volume] in Serum |
| 6998 | s-dgpabg | eliau/ml | eliau/ml | 1023 | 976 | 7% | name+unit+values | 0 | [0.4, 0.4, 0.5, 0.6, 0.7, 0.9, 1.3, 1.8, 4.4] | AF[,7] AM[,7] MF[,7] | H[67] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin.deamidated IgG Ab [Units/volume] in Serum |
| 6999 | s-dgpabg | u/ml | u/ml | 513 | 443 | 4% | name+unit+values | 0.19 | [0.6, 0.9, 1.6, 6, 9, 11, 15, 27, 47] | AF[0,7] AM[,7] MF[,7] | N[82];A[222];H[58] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin.deamidated IgG Ab [Units/volume] in Serum |
| 7000 | s-dgpabg |  |  | 12350 | 11461 | 85% | name+values | 95.94 | [2, 3, 6, 9, 12, 17, 23, 33, 75] | AF[,7] AM[,7] MF[,7] MM[,7] | N[1371];A[94];H[7] | ABOVE <1%, BELOW 94% | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin.deamidated IgG Ab [Units/volume] in Serum |
| 7001 | s-dpteroe | u/ml | u/ml | 5946 | 5387 | 50% | name+unit+values | 1.65 | [0.03, 0.04, 0.05, 0.09, 0.13, 0.22, 0.41, 0.79, 2.36] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1954];A[807];H[981] |  | S -Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 7002 | s-dpteroe |  |  | 5888 | 5622 | 50% | name+values | 91.78 | [0.03, 0.06, 0.11, 0.16, 0.29, 0.44, 0.74, 1.18, 2.89] | AF[,0.35] AM[,0.35] MF[0,0.35] MM[,0.35] | N[1162];A[112];H[105] | NEG <1%, ABOVE <1%, BELOW 79% | S -Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 7003 | s-francisellatularensis,vasta-aineet |  |  | 153 | 135 | 100% | name | 100 |  |  | N[20] | BELOW 25% |  |  | Serum |  | Francisella tularensis Ab in Serum |
| 7004 | s-frtuab | titre | titre | 135 | 111 | 11% | name+unit+values | 20 | [0, 40, 80, 160, 160, 320, 320, 640, 640] | AM[0,20] | A[56] |  |  | -Francisella tularensis, vasta-aineet | Serum |  | Francisella tularensis Ab [Titer] in Serum |
| 7005 | s-frtuab |  |  | 1104 | 942 | 89% | name | 98.1 |  | AF[0,40] AM[0,20] | N[63];A[8] | NEG 3%, BELOW 80% |  | -Francisella tularensis, vasta-aineet | Serum |  | Francisella tularensis Ab [Titer] in Serum |
| 7006 | s-frtuabg |  |  | 202 | 175 | 95% | name | 100 |  |  | N[7] | POS 18%, NEG 58%, BELOW 16% | S -Francisella tularensis, IgG-vasta-aineet |  | Serum |  | Francisella tularensis IgG Ab in Serum |
| 7007 | s-frtuabm |  |  | 212 | 183 | 100% | name | 100 |  |  | N[9] | POS 5%, NEG 68%, BELOW 19% | S -Francisella tularensis, IgM-vasta-aineet |  | Serum |  | Francisella tularensis IgM Ab in Serum |
| 7008 | s-gliadiinipeptidit,deamidoidut,iga-vasta-aineet | u/ml | u/ml | 305 | 300 | 98% | name+unit+values | 0 | [0.3, 0.5, 0.6, 0.7, 0.8, 1, 1.2, 1.5, 2.4] | AF[0,7] AM[0,7] |  |  |  |  | Serum |  | Gliadin.deamidated IgA Ab [Units/volume] in Serum |
| 7009 | s-gliadiinipeptidit,deamidoidut,igg-vasta-aineet |  |  | 222 | 219 | 70% | name | 100 |  | AF[0,7] AM[0,7] | N[222] |  |  |  | Serum |  | Gliadin.deamidated IgG Ab [Units/volume] in Serum |
| 7010 | s-magab |  |  | 270 | 229 | 86% | name | 100 |  | AF[,1000] | N[71];A[11] | NEG 10%, BELOW 83% | S -Myeliiniin assosioituva glykoproteiini, vasta-aineet |  | Serum |  | Myelin associated glycoprotein Ab [Units/volume] in Serum |
| 7011 | s-mogab |  |  | 591 | 518 | 97% | name | 100 |  |  | N[290] | NEG 23%, BELOW 74% | S -Myeliinioligodendrosyyttiglykoproteiini, vasta-aineet |  | Serum |  | Myelin oligodendrocyte glycoprotein Ab in Serum |
| 7012 | s-pölyer(ent.phadiatop)tykslab | u/ml | u/ml | 154 | 152 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.06, 0.09, 0.24, 0.9, 2.71, 6.65] |  | N[101];A[53] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 7013 | s-pölyerittely(phadiatop),igevasta-aineet | u/ml | u/ml | 330 | 330 | 54% | name+unit+values | 0 | [0.14, 0.25, 0.54, 1.09, 1.7, 2.91, 5.14, 8.02, 19.2] | AF[,0.35] | N[80];H[250] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 7014 | s-pölyerittely(phadiatop),igevasta-aineet |  |  | 282 | 280 | 46% | name | 100 |  |  | N[165] | NEG 20% |  |  | Serum |  | Inhalant allergen mix IgE Ab in Serum |

