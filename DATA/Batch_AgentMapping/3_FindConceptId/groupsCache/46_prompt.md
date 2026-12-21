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
Here is group 46.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013244 | Adenovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 3,730 |
| 3028110 | Bile acid [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 231,370 |
| 3025315 | Body weight | LOINC | TRUE |  | 1.000 | 2,198,610,450 |
| 3013762 | Body weight Measured | LOINC | TRUE |  | 1.000 | 8,206,560 |
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 73,550 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 77,850 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 3019832 | Treponema pallidum Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,043,280 |
| 3034274 | Bile acid [Moles/volume] in Serum --fasting | LOINC | TRUE | umol/L | 0.981 | 2,110 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.977 | 35,050 |
| 3050380 | Cytology report of Cervical or vaginal smear or scraping Cyto stain | LOINC | TRUE |  | 0.976 | 1,477,760 |
| 647241 | Brazil Nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.963 | 0 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.955 | 0 |
| 3035798 | Bile acid.dihydroxy [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.954 | 0 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.949 | 113,860 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.948 | 113,860 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.942 | 113,860 |
| 3014854 | Endomysium Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 5,780 |
| 3011520 | Treponema pallidum Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 261,010 |
| 3008509 | Bordetella parapertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 0 |
| 3004786 | Treponema pallidum Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.939 | 82,360 |
| 3011580 | Brazil Nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3027617 | Adenovirus Ab [Titer] in Body fluid by Complement fixation | LOINC | TRUE | 1 | 0.937 | 0 |
| 1091810 | Bordetella parapertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.935 | 0 |
| 3011981 | Treponema pallidum IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 1,142,110 |
| 3034882 | Bile acid.trihydroxy [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.931 | 0 |
| 3042333 | Brazil Nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.930 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3043221 | Adenovirus Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.926 | 0 |
| 3024286 | Treponema pallidum Ab [Presence] in Serum by Immobilization | LOINC | TRUE |  | 0.925 | 0 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.925 | 0 |
| 3045899 | Adenovirus Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3043524 | Pregnancy associated plasma protein A multiple of the median [Percentile] | LOINC | TRUE |  | 0.923 | 0 |
| 37171253 | Adenovirus antibody titre in serum by complement fixation | SNOMED | TRUE |  | 0.922 | 0 |
| 3028061 | Treponema pallidum Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.920 | 170,480 |
| 3016587 | Treponema sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 23,850 |
| 40767663 | Brazil Nut recombinant (rBer e) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 5,860 |
| 3004772 | Treponema pallidum Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 518,360 |
| 40760151 | Treponema pallidum Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 0 |
| 37170000 | Paraprotein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.912 | 0 |
| 40759319 | Brazil Nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 0 |
| 4086522 | Weight change | SNOMED | TRUE |  | 0.909 | 7,919,630 |
| 646349 | Brazil Nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.909 | 0 |
| 40765813 | Brazil Nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.909 | 0 |
| 44807246 | Plasma pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.908 | 0 |
| 3010055 | Treponema pallidum Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3011229 | Endomysium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 5,300 |
| 3039228 | Parainfluenza virus 4 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 3024715 | Adenovirus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.906 | 0 |
| 40758227 | Parainfluenza virus 1 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.906 | 2,580 |
| 3019968 | Adenovirus Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.905 | 0 |
| 3001540 | Adenovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 6,690 |
| 3051971 | Cytology report of Cervical or vaginal smear or scraping Cyto stain.thin prep | LOINC | TRUE |  | 0.904 | 7,511,830 |
| 40758228 | Parainfluenza virus 2 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.903 | 2,740 |
| 3044114 | Bordetella parapertussis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.901 | 0 |
| 3027146 | Parainfluenza virus 1+2+3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.900 | 0 |
| 40758229 | Parainfluenza virus 3 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.900 | 2,580 |
| 1092022 | Parainfluenza virus 4 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.899 | 0 |
| 3011892 | Adenovirus Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.899 | 0 |
| 44807247 | Serum pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.898 | 0 |
| 649388 | Endomysium Ab [Measurement] in Serum | LOINC | FALSE |  | 0.897 | 0 |
| 3019247 | Parainfluenza virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.896 | 1,100 |
| 1091289 | Parainfluenza virus 2 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.895 | 0 |
| 3014584 | Bordetella pertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 0 |
| 1092030 | Parainfluenza virus 1 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.892 | 0 |
| 3016278 | Endomysium IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 434,680 |
| 3018680 | Endomysium Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.892 | 0 |
| 1092103 | Parainfluenza virus 3 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.891 | 0 |
| 3042164 | Endomysium IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 0 |
| 3009449 | Parainfluenza virus 3 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3026121 | Parainfluenza virus 2 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3026217 | Bile acid [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.889 | 1,310 |
| 3026731 | Adenovirus Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.888 | 0 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 328,080 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 3019249 | Bordetella pertussis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.884 | 2,360 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 189,160 |
| 37173399 | Paraprotein mass concentration in serum | SNOMED | TRUE |  | 0.881 | 0 |
| 37170483 | Brazil nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.880 | 0 |
| 3024473 | Bile acid.dihydroxy [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.879 | 0 |
| 1091469 | Bordetella pertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.879 | 0 |
| 3025634 | Parainfluenza virus 1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 329,480 |
| 3010791 | Endomysium Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 9,650 |
| 3012158 | Parainfluenza virus 2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.877 | 329,480 |
| 645902 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.877 | 0 |
| 3006262 | Parainfluenza virus 3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 329,480 |
| 3006046 | Bile acid [Moles/volume] in Serum --2 hours post meal | LOINC | TRUE | umol/L | 0.875 | 0 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3029954 | Bile acid [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.867 | 0 |
| 3026138 | Bile acid.trihydroxy [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.866 | 0 |
| 3046839 | Endomysium IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.866 | 8,420 |
| 43533747 | Bile acid [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.866 | 0 |
| 36304243 | Parainfluenza virus 2 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.865 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 3012014 | Bordetella parapertussis Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 4178502 | Body weight measure | SNOMED | TRUE |  | 0.861 | 0 |
| 1091389 | Endomysium IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.861 | 0 |
| 3017915 | Endomysium Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.860 | 12,760 |
| 3018553 | Bordetella parapertussis Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 0 |
| 37169715 | Paraprotein mass concentration in urine | SNOMED | TRUE |  | 0.859 | 0 |
| 3031879 | Bile acid fractions panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3037875 | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 49,960 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3046126 | Bordetella parapertussis Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.854 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.852 | 2,660 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 8,190 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 37172794 | PAPP-A (pregnancy-associated plasma protein A) multiple of median in plasma | SNOMED | TRUE |  | 0.845 | 0 |
| 3010908 | Cytology study comment Cervical or vaginal smear or scraping Cyto stain | LOINC | TRUE |  | 0.845 | 2,174,100 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.844 | 0 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3034655 | Protein.monoclonal [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.835 | 59,860 |
| 3011054 | Body weight Measured --without clothes | LOINC | TRUE |  | 0.833 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 0 |
| 3010220 | Body weight Measured --with clothes | LOINC | TRUE |  | 0.832 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.820 | 1,440 |
| 40758853 | Apolipoprotein A-I and A-II and B and C panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.819 | 1,360 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 4135426 | 24 hour urine paraprotein output | SNOMED | TRUE |  | 0.816 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 3027492 | Dry body weight Measured | LOINC | TRUE |  | 0.813 | 13,743,980 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 3028419 | Globulin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.811 | 1,290 |
| 3029390 | Protein.monoclonal [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.810 | 0 |
| 36660436 | Gamma globulin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/(24.h) | 0.808 | 0 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.808 | 233,663,530 |
| 40761858 | IgM [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.807 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3012296 | Gamma globulin [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.805 | 8,820 |
| 40761330 | Body weight Measured --when specimen taken | LOINC | TRUE |  | 0.803 | 0 |
| 3049361 | Cytology report of Specimen Cyto stain | LOINC | TRUE |  | 0.802 | 154,730 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 37170083 | Paraprotein percent in serum | SNOMED | TRUE |  | 0.800 | 0 |
| 3018810 | IgG.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.800 | 0 |
| 42536495 | Current body weight | SNOMED | TRUE |  | 0.800 | 0 |
| 3024516 | IgM.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.800 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.796 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 40759044 | IgG [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.794 | 0 |
| 3011043 | Birth weight Measured | LOINC | TRUE |  | 0.792 | 46,280 |
| 3028026 | IgM [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.792 | 2,325,670 |
| 43533987 | Body muscle mass/Body weight Measured | LOINC | TRUE |  | 0.792 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.792 | 4,080 |
| 4095212 | Paraprotein measurement | SNOMED | TRUE |  | 0.791 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.788 | 919,580 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.784 | 76,920 |
| 3023166 | Body weight Stated | LOINC | TRUE |  | 0.783 | 424,400 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 483,130 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 40768795 | Lymph node Pathology biopsy report | LOINC | TRUE |  | 0.774 | 0 |
| 3048545 | Microorganism identified in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.774 | 167,070 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.772 | 5,030 |
| 4181041 | Body weight characteristic | SNOMED | TRUE |  | 0.772 | 0 |
| 4093979 | Weight trend | SNOMED | TRUE |  | 0.767 | 0 |
| 3049717 | Cytology report of Urine Cyto stain | LOINC | TRUE |  | 0.766 | 4,470 |
| 3026593 | Cytologist who read Cyto stain of Cervical or vaginal smear or scraping | LOINC | TRUE |  | 0.759 | 10,836,800 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.758 | 0 |
| 3026600 | Body weight Estimated | LOINC | TRUE |  | 0.758 | 6,120 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.757 | 9,850 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 3051661 | Cytology report of Sputum Cyto stain | LOINC | TRUE |  | 0.746 | 0 |
| 3013125 | Reviewing cytologist who read Cyto stain of Cervical or vaginal smear or scraping | LOINC | TRUE |  | 0.745 | 65,250 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.743 | 716,020 |
| 3027343 | Pathologist who read Cyto stain of Cervical or vaginal smear or scraping | LOINC | TRUE |  | 0.739 | 7,902,070 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.739 | 0 |
| 40768793 | Breast Pathology biopsy report | LOINC | TRUE |  | 0.738 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.738 | 3,700 |
| 4181668 | Usual body weight | SNOMED | TRUE |  | 0.734 | 0 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.730 | 10,175,810 |
| 40768799 | Ovary Pathology biopsy report | LOINC | TRUE |  | 0.727 | 0 |
| 4042755 | Serum fasting lipoprotein measurement | SNOMED | TRUE |  | 0.723 | 0 |
| 2617226 | Screening cytopathology, cervical or vaginal (any reporting system), collected in preservative fluid, automated thin layer preparation, requiring interpretation by physician | HCPCS | TRUE |  | 0.717 | 724,060 |
| 40768803 | Thyroid Pathology biopsy report | LOINC | TRUE |  | 0.713 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.713 | 17,650 |
| 40768442 | Cervix Pathology biopsy report | LOINC | TRUE |  | 0.710 | 2,180 |
| 4093980 | Percentage change in weight | SNOMED | TRUE |  | 0.706 | 2,714,230 |
| 2617225 | Screening cytopathology, cervical or vaginal (any reporting system), collected in preservative fluid, automated thin layer preparation, screening by cytotechnologist under physician supervision | HCPCS | TRUE |  | 0.705 | 4,637,160 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.705 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.702 | 247,690 |
| 3005983 | Pathology report Cancer Narrative | LOINC | TRUE |  | 0.700 | 16,470 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.700 | 57,870 |
| 2617237 | Screening cytopathology, cervical or vaginal (any reporting system), collected in preservative fluid, automated thin layer preparation, with manual screening and rescreening by cytotechnologist under physician supervision | HCPCS | TRUE |  | 0.699 | 98,900 |
| 1617408 | Cancer pathology panel - Endometrial cancer specimen | LOINC | TRUE |  | 0.698 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.696 | 2,172,990 |
| 4268890 | Weight loss from baseline weight | SNOMED | TRUE |  | 0.695 | 5,260 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.695 | 16,562,420 |
| 2617238 | Screening cytopathology, cervical or vaginal (any reporting system), collected in preservative fluid, automated thin layer preparation, with screening by automated system, under physician supervision | HCPCS | TRUE |  | 0.695 | 65,740 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.693 | 140,080 |
| 37311268 | Weight gain | SNOMED | TRUE |  | 0.677 | 0 |
| 37311267 | Weight loss | SNOMED | TRUE |  | 0.667 | 20,206,620 |
| 36770446 | Parathyroid glands | Cancer Modifier | TRUE |  | 0.653 | 0 |
| 36769158 | Parathyroid Lymph Nodes | Cancer Modifier | TRUE |  | 0.627 | 0 |
| 36769832 | Right superior Parathyroid Lymph Nodes | Cancer Modifier | TRUE |  | 0.625 | 0 |
| 36768980 | Right inferior Parathyroid Lymph Nodes | Cancer Modifier | TRUE |  | 0.603 | 0 |
| 3025791 | Fasting glucose [Presence] in Urine | LOINC | TRUE |  | 0.589 | 3,060 |
| 4208595 | Fasting kidney panel | SNOMED | TRUE |  | 0.541 | 0 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.520 | 596,910 |
| 4150326 | Fasting blood lipids | SNOMED | TRUE |  | 0.510 | 0 |
| 4090059 | Fasting lipid profile | SNOMED | TRUE |  | 0.508 | 6,350 |
| 3015875 | Fat [Presence] in Body fluid | LOINC | TRUE |  | 0.500 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2082 | b-karyot |  |  | 686 | 612 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 2083 | b-pax-dna |  |  | 299 | 298 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2084 | b-paxgenp |  |  | 135 | 60 | 100% | name | 100 |  |  | N[96] |  |  |  | Blood |  |  |
| 2085 | b.parapert |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella parapertussis [Presence] in Specimen |
| 2086 | du-parprot |  |  | 369 | 106 | 100% | name | 100 |  |  |  |  |  |  | 24-hour urine |  | Paraprotein [Mass/time] in 24 hour Urine |
| 2087 | fs-apot |  |  | 258 | 241 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Apolipoprotein panel - Serum or Plasma --fasting |
| 2088 | fs-sappih | umol/l | umol/l | 5440 | 3291 | 88% | name+unit+values | 0.04 | [1.7, 2, 2.6, 3, 4, 5, 6, 8, 13] | AF[,6] AM[,6] | N[320];A[1175];H[368] |  |  | Sappihapot | Fasting serum |  | Bile acid [Moles/volume] in Serum or Plasma --fasting |
| 2089 | fs-sappih |  |  | 716 | 550 | 12% | name | 100 |  | AF[,6] | N[9];A[53] | BELOW 58% |  | Sappihapot | Fasting serum |  | Bile acid [Moles/volume] in Serum or Plasma --fasting |
| 2090 | fs-sappihapot | umol/l | umol/l | 324 | 234 | 88% | name+unit+values | 0 | [1.4, 1.7, 2, 2.3, 2.8, 3.5, 4.4, 5.5, 9.2] | AF[,6] | N[32];A[53] |  |  |  | Fasting serum |  | Bile acid [Moles/volume] in Serum or Plasma --fasting |
| 2091 | ln-padsenf |  |  | 1320 | 1273 | 100% | name | 100 |  |  |  |  |  |  | Lymph node |  | Pathology report [Interpretation] in Sentinel lymph node |
| 2092 | p-apot |  |  | 113 | 110 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Apolipoprotein panel - Serum or Plasma |
| 2093 | paino | kg | kg | 3076 | 459 | 99% | name+unit+values | 0 | [53.1, 60.8, 67, 72.9, 77.6, 81.9, 88.2, 94.3, 105.6] |  |  |  |  |  |  |  | Body weight |
| 2094 | painom | kg | kg | 167 | 149 | 100% | name+unit+values | 0 | [62, 68.5, 71, 76.5, 80, 85, 91, 98.5, 110] |  |  |  |  |  |  |  | Body weight Measured |
| 2095 | painonmitt | kg | kg | 2018 | 1947 | 99% | name+unit+values | 0 | [61, 68, 73, 78, 83, 88, 94, 101, 112] |  |  |  |  |  |  |  | Body weight Measured |
| 2096 | painonmuutoskg | kg | kg | 3004 | 383 | 100% | name+unit+values | 0 | [0.4, 0.8, 1.2, 1.4, 1.7, 2, 2.2, 2.5, 3] |  |  |  |  |  |  |  | Body weight change |
| 2097 | papa |  |  | 1138 | 625 | 100% | name | 100 |  |  | N[1120] |  |  |  |  |  | Cytology report of Cervical or vaginal smear or scraping by Cyto stain |
| 2098 | pappakmom |  | ratio | 22332 | 14901 | 100% | name+unit+values | 5.31 | [0.5, 0.65, 0.79, 0.92, 1.07, 1.24, 1.45, 1.74, 2.22] |  | N[4344] |  |  |  |  |  | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma |
| 2099 | parainf1 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 1 [Presence] in Specimen |
| 2100 | parainf2 |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Parainfluenza virus 2 [Presence] in Specimen |
| 2101 | parainf3 |  |  | 619 | 441 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% |  |  |  |  | Parainfluenza virus 3 [Presence] in Specimen |
| 2102 | parainf4 |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 [Presence] in Specimen |
| 2103 | paxgene |  |  | 480 | 262 | 100% | name | 100 |  |  | N[39] |  |  |  |  |  |  |
| 2104 | phadiatop | u/ml | u/ml | 369 | 360 | 17% | name+unit+values | 0 | [0.45, 0.67, 1.1, 1.6, 2.8, 5.4, 7.4, 13, 28] |  |  |  |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 2105 | phadiatop |  |  | 1814 | 1701 | 83% | name+values | 80.71 | [0.5, 0.82, 1.2, 2, 3.6, 6.2, 10, 18, 35] | AF[,0.35] AM[,0.35] MF[,0.35] | N[7];A[360] | ABOVE <1%, BELOW 79% |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 2106 | pt-nainenl |  |  | 716 | 599 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2107 | pt-nainenp |  |  | 310 | 278 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2108 | pt-paino | kg | kg | 2695 | 905 | 95% | name+unit+values | 0.19 | [60.7, 67, 72, 75, 80, 83, 87, 93, 102] |  |  |  |  |  | Patient |  | Body weight |
| 2109 | pt-paino |  |  | 153 | 132 | 5% | name+values | 4.58 | [60, 65, 70, 74, 78, 82, 85, 90, 100] |  |  |  |  |  | Patient |  | Body weight |
| 2110 | pt-papa |  |  | 6414 | 4827 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cytology report of Cervical or vaginal smear or scraping by Cyto stain |
| 2111 | pt-papa-tk |  |  | 15247 | 12296 | 100% | name | 100 |  |  | N[724];A[116];AA[9] |  |  |  | Patient |  | Cytology report of Cervical or vaginal smear or scraping by Cyto stain |
| 2112 | pt-papa1 |  |  | 4531 | 3409 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cytology report of Cervical or vaginal smear or scraping by Cyto stain |
| 2113 | pt-papanes |  |  | 480 | 361 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cytology report of Cervical or vaginal smear or scraping by Thin prep |
| 2114 | pt-papepyy |  |  | 461 | 370 | 100% | name | 97.18 |  |  |  |  |  |  | Patient |  |  |
| 2115 | pt-paratyg |  |  | 217 | 212 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Parathyroid gland Views |
| 2116 | s-adencf | titre | titre | 487 | 416 | 46% | name+unit+values | 1.03 | [8, 8, 8, 8, 16, 16, 32, 32, 64] |  | N[9] |  |  |  | Serum |  | Adenovirus Ab [Titer] in Serum by Complement fixation |
| 2117 | s-adencf |  |  | 565 | 496 | 54% | name | 92.57 |  |  | N[29] | BELOW 86% |  |  | Serum |  | Adenovirus Ab [Titer] in Serum by Complement fixation |
| 2118 | s-aitendo |  |  | 220 | 179 | 100% | name | 100 |  |  | N[62] |  |  |  | Serum |  | Endomysium Ab in Serum |
| 2119 | s-apot |  |  | 755 | 557 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Apolipoprotein panel - Serum or Plasma |
| 2120 | s-pakast5 |  |  | 915 | 228 | 100% | name | 100 |  |  | N[240] |  |  |  | Serum |  |  |
| 2121 | s-pakast7 |  |  | 109 | 34 | 100% | name | 100 |  |  | N[27] |  |  |  | Serum |  |  |
| 2122 | s-pakaste |  |  | 353 | 146 | 100% | name | 100 |  |  | N[85] |  |  |  | Serum |  |  |
| 2123 | s-papp-a | mu/l | mu/l | 533 | 410 | 61% | name+unit+values | 0 | [221, 356, 456, 566, 707, 898, 1150, 1394, 2162] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 2124 | s-papp-a |  |  | 338 | 245 | 39% | name+values | 2.37 | [157.8, 315.3, 451.7, 565, 696.3, 904, 1130, 1340, 1793] |  | N[55] |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 2125 | s-pappmom | mom | mom | 461 | 439 | 100% | name+unit+values | 0 | [0.48, 0.63, 0.76, 0.89, 1.03, 1.22, 1.42, 1.66, 2.13] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma |
| 2126 | s-parapäe | u/ml | u/ml | 908 | 836 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.05, 0.28] |  | N[619];A[24];H[54] |  |  |  | Serum |  | Brazil nut IgE Ab [Units/volume] in Serum |
| 2127 | s-parprot |  |  | 1578 | 288 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Paraprotein [Mass/volume] in Serum or Plasma |
| 2128 | s-sappih | umol/l | umol/l | 11054 | 4472 | 90% | name+unit+values | 0.3 | [2, 3, 3.3, 4.1, 5.6, 7, 10, 15.4, 30] | AF[0,6] AM[0,6] MF[,6] MM[,6] | N[2249];A[3131];H[1681] |  | S -Sappihapot |  | Serum |  | Bile acid [Moles/volume] in Serum or Plasma |
| 2129 | s-sappih |  |  | 1168 | 902 | 10% | name | 100 |  | AF[0,6] AM[0,6] MF[,6] MM[,6] | N[184] | ABOVE <1%, BELOW 73% | S -Sappihapot |  | Serum |  | Bile acid [Moles/volume] in Serum or Plasma |
| 2130 | s-trpaab,s-tpha |  |  | 125 | 86 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Treponema pallidum Ab [Presence] in Serum |
| 2131 | sappihapot | umol/l | umol/l | 286 | 114 | 91% | name+unit+values | 0 | [3, 4, 5, 6, 8, 10, 12, 20, 39] | AF[0,6] AM[0,6] | N[71];A[81];H[88] |  |  |  |  |  | Bile acid [Moles/volume] in Serum or Plasma |
| 2132 | ts-pad-endo |  |  | 118 | 98 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology report [Interpretation] in Endometrium |
| 2133 | ttpaasto |  |  | 104 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fasting [Presence] |

