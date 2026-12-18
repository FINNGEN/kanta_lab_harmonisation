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
Here is group 1070.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,356,980 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 280,910 |
| 3018268 | Fasciola hepatica Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3020171 | HIV 1+2 Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 66,000 |
| 3044866 | Ovary Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3034702 | Rabies virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3050945 | Nuclear pore protein gp210 Ab [Presence] in Serum | LOINC | TRUE |  | 0.985 | 0 |
| 3010021 | HIV 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 3005413 | Rabies virus Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 0 |
| 40761127 | Rabies virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3043060 | Rabies virus Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.947 | 3,200 |
| 3965906 | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.942 | 0 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 3031080 | HIV 1+2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.939 | 242,680 |
| 3021850 | HIV 1+2 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 305,550 |
| 3018803 | Fasciola sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 9,620 |
| 3049147 | HIV 1+O+2 Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 1,421,390 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 1,077,500 |
| 3036352 | Purkinje cells Ab [Presence] in Serum | LOINC | TRUE |  | 0.929 | 4,390 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.928 | 1,058,290 |
| 3965644 | Contactin-associated protein 2 Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.927 | 0 |
| 3965665 | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.927 | 0 |
| 646192 | Fasciola hepatica Ab [Measurement] in Serum | LOINC | FALSE |  | 0.922 | 0 |
| 3006823 | Fasciola sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3037948 | Fasciola hepatica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.920 | 0 |
| 645392 | Leucine-rich glioma-inactivated protein 1 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.919 | 0 |
| 3026325 | Ovary Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.918 | 0 |
| 1175310 | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.917 | 0 |
| 3023388 | Rabies virus Ab [Units/volume] in Tissue | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 648182 | Rabies virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3020089 | HIV 2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 0 |
| 648332 | Nuclear pore protein gp210 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 3022655 | HIV 1 p24 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 0 |
| 3001770 | Rabies virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 42529116 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 3030077 | Nuclear Ab [Titer] in Serum by Hep2 substrate | LOINC | TRUE | 1 | 0.907 | 211,240 |
| 42529062 | Nuclear pore protein gp210 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.907 | 0 |
| 3010131 | Rabies virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 42529526 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.901 | 0 |
| 40761994 | HIV 1+2 Ab+HIV1 p24 Ag [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.900 | 62,810 |
| 1175157 | Contactin-associated protein 2 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.900 | 0 |
| 3012626 | Fasciola hepatica Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.900 | 0 |
| 42529117 | Contactin-associated protein 2 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 42529109 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.899 | 2,890 |
| 3037274 | HIV 1 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 335,980 |
| 3003927 | Nuclear Ab [Titer] in Synovial fluid | LOINC | TRUE | 1 | 0.898 | 0 |
| 3030628 | Neuronal nuclear type 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.896 | 5,380 |
| 648570 | Contactin-associated protein 2 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.896 | 0 |
| 3029093 | HIV 1+2 IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.896 | 1,520 |
| 3012379 | Pseudorabies virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 0 |
| 3017683 | Nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.894 | 2,700 |
| 3964668 | Contactin-associated protein 2 Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.893 | 0 |
| 3004694 | Fasciola sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 3032188 | Neuronal nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.891 | 8,290 |
| 42869324 | Rabies virus Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.890 | 0 |
| 3036648 | Ovary Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 36660239 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.887 | 0 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.887 | 76,260 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.886 | 2,420 |
| 3007919 | Fasciola sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.886 | 0 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.885 | 4,390 |
| 3032813 | Neuronal nuclear type 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 6,720 |
| 3018904 | Nuclear Ab [Titer] in Pleural fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 3026914 | Purkinje cells Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.883 | 3,570 |
| 3018359 | Ovary Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 0 |
| 40760043 | Fasciola hepatica Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.882 | 0 |
| 3009996 | Purkinje cells Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.881 | 2,090 |
| 36660386 | Contactin-associated protein 2 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.878 | 0 |
| 40760042 | Fasciola hepatica Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 76,040 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 42529110 | Contactin-associated protein 2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.872 | 1,720 |
| 3009400 | Neuronal nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.868 | 9,760 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 7,730 |
| 36660141 | Leucine-rich glioma-inactivated protein 1 IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.865 | 6,130 |
| 3966527 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab in Serum by Immunoassay | LOINC | TRUE | % | 0.865 | 0 |
| 645154 | Ovary Ab [Measurement] in Serum | LOINC | FALSE |  | 0.864 | 0 |
| 3052942 | Neuronal nuclear IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 42868443 | Neuronal nuclear type 2 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.862 | 0 |
| 3013960 | Nuclear Ab [Presence] in Synovial fluid | LOINC | TRUE |  | 0.857 | 0 |
| 1176350 | Leucine-rich glioma-inactivated protein 1 Ab [Titer] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.854 | 0 |
| 3016664 | Ovary IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.854 | 0 |
| 646134 | Purkinje cells Ab [Measurement] in Serum | LOINC | FALSE |  | 0.850 | 0 |
| 3045054 | Neuronal nuclear type 2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.848 | 9,460 |
| 3036703 | Ma+Ta Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 1,260 |
| 36031587 | Nuclear pore protein gp210 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.844 | 0 |
| 3022539 | Spermatozoa Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 0 |
| 36660199 | Contactin-associated protein 2 IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.843 | 1,390 |
| 1175495 | Contactin-associated protein 2 Ab [Titer] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.841 | 0 |
| 3029756 | Neuronal nuclear type 2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.839 | 2,450 |
| 3011766 | Ovary Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 3015266 | Ovary IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 0 |
| 3025641 | Purkinje cells Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.838 | 4,060 |
| 649058 | Ovary IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 3031698 | Neuronal nuclear type 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 0 |
| 1470023 | Contactin-associated protein 1 Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.831 | 0 |
| 3014995 | M Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.831 | 2,860 |
| 3966363 | PML Ab [Presence] in Serum | LOINC | TRUE |  | 0.830 | 0 |
| 42528687 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.829 | 0 |
| 40766044 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.828 | 0 |
| 3966229 | Ma2 Antibody [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.827 | 0 |
| 3013223 | Purkinje cells Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.827 | 0 |
| 3013637 | Mi-2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 15,100 |
| 36031674 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.823 | 0 |
| 40759855 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.818 | 0 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.816 | 9,020 |
| 3018870 | Pancreatic islet cell Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 35,930 |
| 3021418 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.813 | 0 |
| 3964991 | Contactin-associated protein 1 IgG Ab [Presence] in Serum or Plasma by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.813 | 0 |
| 42868647 | JC virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.810 | 39,110 |
| 3038491 | Purkinje cells Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.809 | 2,690 |
| 37474139 | Contactin-associated protein-like 2 IgG antibody in cerebrospinal fluid semi-quantitative result | SNOMED | FALSE |  | 0.808 | 0 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.808 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.805 | 190,210 |
| 36031259 | Leucine-rich glioma-inactivated protein 1 Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.805 | 0 |
| 3041395 | Nucleosome Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.804 | 0 |
| 40762159 | sp100 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.803 | 0 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.803 | 12,760 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.802 | 13,030 |
| 3036055 | Teichoate Ab [Presence] in Serum | LOINC | TRUE |  | 0.802 | 0 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 37474138 | Contactin-associated protein-like 2 IgG antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.799 | 0 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 0 |
| 40759839 | Ma+Ta Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.798 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 42529525 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.794 | 0 |
| 44808341 | IA-2 (insulinoma-associated antigen-2) antibody measurement | SNOMED | TRUE |  | 0.794 | 0 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 72,570 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 3039495 | Lysozyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 3009143 | Ax Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 1002162 | 3-Hydroxy-3-Methylglutaryl-coenzyme A reductase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.790 | 2,130 |
| 42868725 | Islet cell 512 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.790 | 0 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.789 | 20,350 |
| 40769532 | Skin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.788 | 0 |
| 3016273 | Islet cell 512 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.788 | 14,660 |
| 3043295 | Pancreatic islet cell Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.787 | 0 |
| 40759653 | Insulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.786 | 0 |
| 649111 | JC virus DNA [Measurement] in Blood | LOINC | FALSE |  | 0.784 | 0 |
| 3045101 | Pancreatic islet cell IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.784 | 1,270 |
| 3020811 | Streptococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.783 | 2,240 |
| 40760081 | Ovary IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.782 | 0 |
| 40759837 | Islet cell 512 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.782 | 11,800 |
| 3046725 | Actinomyces sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.782 | 0 |
| 3021330 | Testes IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.779 | 0 |
| 3039163 | Nuclear membrane pores nuclear Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.778 | 7,140 |
| 3042824 | Spermatozoa IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.775 | 0 |
| 3023566 | Spermatozoa Ab [Presence] in Semen | LOINC | TRUE |  | 0.773 | 0 |
| 3007370 | Saccharopolyspora rectivirgula Ab [Presence] in Serum | LOINC | TRUE |  | 0.769 | 8,120 |
| 3030880 | Pancreatic islet cell Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.768 | 76,900 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.768 | 0 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.768 | 10,370 |
| 3006117 | Myelin associated glycoprotein Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.767 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.767 | 1,610 |
| 36204263 | JC virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.766 | 0 |
| 3032069 | Thyrotropin Ab [Presence] in Serum | LOINC | TRUE |  | 0.765 | 7,340 |
| 3044285 | Asialoganglioside GM2 Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.763 | 0 |
| 3011628 | Adrenal Ab [Presence] in Serum | LOINC | TRUE |  | 0.763 | 1,930 |
| 3043763 | Adrenal cortex Ab [Presence] in Serum | LOINC | TRUE |  | 0.762 | 0 |
| 3044861 | Spermatozoa IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.759 | 0 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 0.757 | 14,560 |
| 3017005 | Myelin associated glycoprotein Ab [Presence] in Serum | LOINC | TRUE |  | 0.755 | 1,330 |
| 40769531 | Skin Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.754 | 0 |
| 3008025 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.753 | 103,210 |
| 3035923 | BK virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.752 | 0 |
| 3018333 | Ribosomal P Ab [Presence] in Serum | LOINC | TRUE |  | 0.751 | 98,550 |
| 3042796 | Spermatozoa IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.751 | 0 |
| 3043632 | Herpes virus 8 Ab [Presence] in Serum | LOINC | TRUE |  | 0.750 | 0 |
| 3012650 | Thermoactinomyces candidus Ab [Presence] in Serum | LOINC | TRUE |  | 0.750 | 14,050 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.749 | 0 |
| 37172714 | HMGCR (3-hydroxy-3-methylglutaryl-coenzyme A reductase) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.744 | 0 |
| 3028394 | Thermoactinomyces vulgaris Ab [Presence] in Serum | LOINC | TRUE |  | 0.744 | 5,720 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.741 | 7,470 |
| 3038427 | Herpes virus 8 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.738 | 0 |
| 3046440 | Herpes virus 6 Ab [Presence] in Serum | LOINC | TRUE |  | 0.732 | 0 |
| 40766205 | BK virus DNA [Presence] in Blood | LOINC | TRUE |  | 0.730 | 7,370 |
| 648000 | Epidermis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.730 | 0 |
| 648040 | JC virus DNA [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.728 | 0 |
| 3004270 | JC virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.728 | 4,750 |
| 1091719 | Skin IgG Ab [Presence] in Serum by Human split skin substrate | LOINC | TRUE |  | 0.726 | 0 |
| 3047229 | 5,10-Methylenetetrahydrofolate reductase [Presence] in Serum | LOINC | TRUE |  | 0.725 | 0 |
| 3006568 | Epidermis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.722 | 0 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.721 | 6,120 |
| 3049325 | Muscle specific receptor tyrosine kinase Ab [Presence] in Serum | LOINC | TRUE |  | 0.716 | 71,380 |
| 3037408 | Myelin associated glycoprotein Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.716 | 1,260 |
| 3019208 | Myelin associated glycoprotein Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.716 | 1,710 |
| 3017536 | Myelin associated glycoprotein IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.712 | 0 |
| 40768028 | MER Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.707 | 0 |
| 3013968 | Basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.704 | 0 |
| 1092398 | Skin IgA Ab [Presence] in Serum by Human split skin substrate | LOINC | TRUE |  | 0.703 | 0 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.702 | 0 |
| 37171348 | Skin antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.690 | 0 |
| 647054 | Skin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.687 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3163 | -ana |  |  | 169 | 162 | 89% | name | 100 |  |  |  | BELOW 43% | -Tuma, vasta-aineet |  |  |  | Nuclear Ab [Presence] in Serum |
| 3164 | b-jcvab |  |  | 187 | 97 | 100% | name | 100 |  |  | A[9] | POS 18%, NEG 52% |  | JC-virus, vasta-aineet | Blood |  | JC polyomavirus Ab [Presence] in Blood |
| 3165 | li-casp2ab |  |  | 114 | 112 | 100% | name | 100 |  |  |  | NEG 93% | Li-CASPR2, vasta-aineet |  | Cerebrospinal fluid |  | Contactin-associated protein-like 2 Ab [Presence] in Cerebral spinal fluid |
| 3166 | li-lgi1ab |  |  | 120 | 116 | 100% | name | 100 |  |  |  | NEG 91% | Li-LGI1, vasta-aineet |  | Cerebrospinal fluid |  | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Cerebral spinal fluid |
| 3167 | s-casp2ab |  |  | 139 | 135 | 100% | name | 100 |  |  |  | NEG 71%, BELOW 21% | S -CASPR2, vasta-aineet |  | Serum |  | Contactin-associated protein-like 2 Ab [Presence] in Serum |
| 3168 | s-crmp5ab |  |  | 179 | 166 | 86% | name | 100 |  |  |  |  | S -CRMP-5/CV2, vasta-aineet |  | Serum |  | Collapsin response mediator protein 5 Ab [Presence] in Serum |
| 3169 | s-fascab | od | od | 215 | 198 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.3] | N[86] |  | S -Fasciola, vasta-aineet |  | Serum |  | Fasciola hepatica Ab [Units/volume] in Serum |
| 3170 | s-gp210ab |  |  | 160 | 156 | 100% | name | 100 |  |  | N[25] |  | S -gp210, vasta-aineet |  | Serum |  | Nuclear pore glycoprotein gp210 Ab [Presence] in Serum |
| 3171 | s-hivab |  |  | 231 | 220 | 100% | name+values | 28.57 | [0.067, 0.072, 0.075, 0.078, 0.081, 0.082, 0.084, 0.088, 0.091] |  | N[9] | NEG 13% | S -HI-virus, vasta-aineet |  | Serum |  | HIV 1+2 Ab [Units/volume] in Serum |
| 3172 | s-hmgcrab |  |  | 192 | 137 | 92% | name | 100 |  |  | N[74] | NEG 16%, BELOW 47% | S -HMGCoAR-vasta-aineet |  | Serum |  | 3-hydroxy-3-methylglutaryl-coenzyme A reductase Ab [Presence] in Serum |
| 3173 | s-huab |  |  | 207 | 194 | 100% | name | 100 |  |  |  | NEG 83% | S -Hu-D, vasta-aineet |  | Serum |  | Neuronal nuclear Hu Ab [Presence] in Serum |
| 3174 | s-ia2ab |  |  | 440 | 419 | 85% | name | 96.36 |  | AM[,15] | N[143];A[28];H[10] | ABOVE 9%, BELOW 75% | S -IA2-vasta-aineet |  | Serum |  | IA-2 Ab [Units/volume] in Serum |
| 3175 | s-iho,vasta-aineet |  |  | 171 | 148 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Skin Ab [Presence] in Serum |
| 3176 | s-kudosvasta-aineet |  |  | 343 | 320 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Tissue Ab [Presence] in Serum |
| 3177 | s-lgi1ab |  |  | 156 | 146 | 100% | name | 100 |  |  |  | NEG 70%, BELOW 21% | S -LGI1, vasta-aineet |  | Serum |  | Leucine-rich glioma-inactivated protein 1 Ab [Presence] in Serum |
| 3178 | s-ma2ab |  |  | 189 | 177 | 100% | name | 100 |  |  |  | NEG 92%, BELOW 8% | S -Ma2 (Ta), vasta-aineet |  | Serum |  | Ma2 Ab [Presence] in Serum |
| 3179 | s-ovarab |  |  | 266 | 228 | 92% | name | 100 |  |  | N[110] | BELOW 97% | S -Munasarja, vasta-aineet |  | Serum |  | Ovary Ab [Titer] in Serum |
| 3180 | s-pmlab |  |  | 160 | 156 | 100% | name | 100 |  |  | N[25] | NEG 100% | S -PML, vasta-aineet |  | Serum |  | Promyelocytic leukemia protein Ab [Presence] in Serum |
| 3181 | s-rabiab |  |  | 105 | 74 | 58% | name | 92.38 |  |  | N[24];L[16];H[11] | ABOVE 40%, BELOW 20% | S -Rabiesvirus, vasta-aineet |  | Serum |  | Rabies virus Ab [Units/volume] in Serum |
| 3182 | s-riab |  |  | 199 | 187 | 100% | name | 100 |  |  |  | NEG 87%, BELOW 13% | S -Ri/Nova-1, vasta-aineet |  | Serum |  | Neuronal nuclear Ri Ab [Presence] in Serum |
| 3183 | s-sp100ab |  |  | 160 | 156 | 100% | name | 100 |  |  | N[25] |  | S -Sp100, vasta-aineet |  | Serum |  | Nuclear antigen Sp100 Ab [Presence] in Serum |
| 3184 | s-teikab |  |  | 418 | 390 | 97% | name | 100 |  | AF[,2] AM[,2] | N[85] | NEG 66%, BELOW 29% | S -Teikkohappo, vasta-aineet |  | Serum |  | Teichoic acid Ab [Presence] in Serum |
| 3185 | s-testab |  |  | 256 | 219 | 94% | name | 100 |  |  | N[109] |  | S -Kives, vasta-aineet |  | Serum |  | Testis Ab [Presence] in Serum |
| 3186 | s-tuma,vasta-aineet | titre | titre | 437 | 388 | 18% | name+unit+values | 1.37 | [80, 160, 200, 320, 320, 320, 320, 640, 1280] | AF[0,320] AM[0,320] | N[111];A[133];H[24] |  |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 3187 | s-tuma,vasta-aineet |  |  | 2000 | 1848 | 82% | name | 100 |  | AF[0,320] AM[0,320] | N[610];A[36] | POS 1%, NEG 8%, BELOW 25% |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 3188 | s-yoab |  |  | 192 | 180 | 100% | name | 100 |  |  |  | NEG 90% | S -Yo (PCA1,CDR62), vasta-aineet |  | Serum |  | Purkinje cell cytoplasmic type 1 Ab [Presence] in Serum |

