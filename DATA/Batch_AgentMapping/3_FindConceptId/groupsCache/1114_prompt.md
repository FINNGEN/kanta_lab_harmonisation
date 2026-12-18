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
Here is group 1114.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,588,590 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 4,188,400 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 190,160 |
| 3019832 | Treponema pallidum Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,043,280 |
| 3024784 | Borrelia burgdorferi Ab [Interpretation] in Serum | LOINC | TRUE |  | 1.000 | 16,930 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 1,651,460 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.971 | 146,190 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 7,800 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.959 | 10,020 |
| 3028061 | Treponema pallidum Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.957 | 170,480 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.955 | 0 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.951 | 2,500 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 3,411,940 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 6,461,530 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.947 | 2,521,900 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.946 | 0 |
| 40759879 | Liver kidney microsomal Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 0 |
| 3001820 | Epstein Barr virus nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 645,790 |
| 3011520 | Treponema pallidum Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 261,010 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.940 | 7,420 |
| 3004786 | Treponema pallidum Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.939 | 82,360 |
| 3041375 | Cytomegalovirus IgG Ab avidity [Ratio] in Serum or Plasma by Immunoassay | LOINC | TRUE | % | 0.939 | 3,850 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 72,970 |
| 3019539 | Treponema pallidum Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.938 | 90,860 |
| 3012718 | DNA double strand Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 106,310 |
| 21494568 | Epstein Barr virus capsid IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.937 | 0 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 0 |
| 3007921 | HIV 1 Ag [Presence] in Serum | LOINC | TRUE |  | 0.936 | 0 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 2,510 |
| 3042118 | Hepatitis B virus core IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 86,640 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 0 |
| 3048929 | Epstein Barr virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 72,210 |
| 3043974 | Hepatitis B virus core IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 3011981 | Treponema pallidum IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 1,142,110 |
| 645398 | Epstein Barr virus nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.931 | 0 |
| 3036282 | Hepatitis B virus core Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 2,115,360 |
| 3039592 | Liver kidney microsomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.929 | 5,280 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3024286 | Treponema pallidum Ab [Presence] in Serum by Immobilization | LOINC | TRUE |  | 0.925 | 0 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 3046118 | Liver kidney microsomal 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.922 | 3,560 |
| 3016587 | Treponema sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 23,850 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.918 | 2,270 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.918 | 6,811,540 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 40762165 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.916 | 0 |
| 649568 | Cytomegalovirus IgG Ab avidity [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.916 | 0 |
| 3053307 | Epstein Barr virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 13,700 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.915 | 1,444,800 |
| 3000723 | Epstein Barr virus nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 19,340 |
| 3004772 | Treponema pallidum Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 518,360 |
| 3033479 | HIV 1 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.913 | 43,800 |
| 646708 | Epstein Barr virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 40760151 | Treponema pallidum Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 0 |
| 3965808 | Borrelia burgdorferi Ab [Interpretation] in Serum by IA.MTTT | LOINC | TRUE |  | 0.912 | 0 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.912 | 0 |
| 3010055 | Treponema pallidum Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.911 | 0 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 0.910 | 13,563,770 |
| 3016284 | Epstein Barr virus nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.910 | 3,180 |
| 44790027 | Cytomegalovirus IgG (immunoglobulin G) avidity test | SNOMED | TRUE |  | 0.909 | 0 |
| 646425 | Liver kidney microsomal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.908 | 1,447,250 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.906 | 1,970,780 |
| 3007533 | Epstein Barr virus nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.906 | 1,040 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3021849 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 31,380 |
| 40762001 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 9,820 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 59,620 |
| 40766006 | Liver kidney microsomal 2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 0 |
| 3047171 | Jo-1 extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 68,440 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.902 | 0 |
| 21492711 | Cytomegalovirus IgG Ab avidity [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.902 | 0 |
| 645324 | Treponema pallidum Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.901 | 131,930 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 114,160 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.901 | 2,270 |
| 42868438 | Epstein Barr virus capsid IgG Ab avidity [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 3021871 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.899 | 20,970 |
| 3003974 | HIV 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 133,950 |
| 3015302 | Jo-1 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 296,730 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.897 | 676,320 |
| 3966029 | Borrelia burgdorferi Ab [Interpretation] in Serum Qualitative by IA.MTTT | LOINC | TRUE |  | 0.896 | 0 |
| 36304490 | Epstein Barr virus Ab panel - Serum | LOINC | TRUE |  | 0.896 | 0 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.896 | 648,660 |
| 3015154 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 166,710 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3022222 | Epstein Barr virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 8,020 |
| 42868441 | Liver kidney microsomal 1 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 645249 | Epstein Barr virus nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.891 | 11,539,260 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.890 | 0 |
| 37208983 | Epstein-Barr virus antibody presence in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.889 | 0 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 2,297,670 |
| 3014148 | Varicella zoster virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 82,680 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 9,190 |
| 3050440 | Epstein Barr virus Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.888 | 0 |
| 3000458 | DNA double strand Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.888 | 71,410 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.888 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.887 | 0 |
| 3019307 | Liver kidney microsomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 7,500 |
| 3017612 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 33,440 |
| 21492993 | HIV 1+2 Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.886 | 22,120 |
| 40483774 | Epstein-Barr virus antibody detected in serum | SNOMED | TRUE |  | 0.886 | 0 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 3012732 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.884 | 5,576,950 |
| 21493993 | DNA double strand Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.883 | 0 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.882 | 69,100 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.882 | 0 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 1,380 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 254,950 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 9,720 |
| 3042715 | Varicella zoster virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.880 | 32,350 |
| 3051935 | DNA double strand Ab [Units/volume] in Serum by Farr method | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 20,430 |
| 42869548 | Treponema pallidum Ab [Titer] in Serum or Plasma by Agglutination | LOINC | TRUE | 1 | 0.879 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.877 | 332,110 |
| 3007916 | DNA double strand Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.877 | 99,720 |
| 646049 | Varicella zoster virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 3022594 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.875 | 20,770 |
| 3003220 | Varicella zoster virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.874 | 12,650 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 0 |
| 21492332 | Hepatitis C virus core Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3036086 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 74,590 |
| 647277 | Liver kidney microsomal 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.873 | 0 |
| 3025467 | IgA.secretory [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3007932 | Treponema pallidum Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.872 | 0 |
| 3022386 | Varicella zoster virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 528,850 |
| 3052257 | Borrelia burgdorferi IgG and IgM [Interpretation] in Serum by Immunoassay | LOINC | TRUE |  | 0.871 | 18,030 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 33,100 |
| 3037058 | DNA double strand Ab [Mass/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3021479 | IgA [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.869 | 14,020 |
| 40766110 | DNA double strand IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 6,650 |
| 40759242 | IgA [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3021210 | Phospholipid Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 0 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 100,380 |
| 40760109 | Toxoplasma gondii IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.862 | 0 |
| 3005228 | Sjogrens syndrome-A extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.862 | 16,270 |
| 3010487 | Treponema pallidum Ab [Units/volume] in Serum by Latex agglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.861 | 0 |
| 3008914 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 138,580 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 1,540 |
| 3037456 | Varicella zoster virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.857 | 8,190 |
| 3039650 | Borrelia burgdorferi IgA and IgG and IgM [Interpretation] in Serum by Immunoassay | LOINC | TRUE |  | 0.857 | 0 |
| 4247368 | Treponema pallidum antibody detected by hemagglutination test | SNOMED | TRUE |  | 0.857 | 0 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.857 | 0 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.857 | 163,120 |
| 3041080 | DNA double strand Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.856 | 0 |
| 3027961 | Borrelia burgdorferi IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.856 | 0 |
| 3019371 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.856 | 2,570 |
| 3019014 | Varicella zoster virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 69,560 |
| 3044442 | Hepatitis C virus c100p+5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 0 |
| 3046821 | Varicella zoster virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.855 | 5,970 |
| 3019633 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.855 | 1,523,910 |
| 3022575 | Varicella zoster virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 47,230 |
| 40766142 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.855 | 9,600 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3012466 | DNA double strand Ab [Presence] in Serum by Farr method | LOINC | TRUE |  | 0.854 | 2,910 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 3039361 | Rubella virus IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.852 | 4,730 |
| 3031591 | Treponema pallidum Ab [Titer] in Cerebral spinal fluid by Hemagglutination | LOINC | TRUE | 1 | 0.852 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.852 | 31,430 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.851 | 0 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.851 | 0 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 8,190 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.849 | 2,360 |
| 3029998 | Treponema pallidum Ab [Presence] in Cerebral spinal fluid by Hemagglutination | LOINC | TRUE |  | 0.846 | 0 |
| 40761566 | DNA double strand IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.845 | 8,510 |
| 43055007 | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.844 | 13,340 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.841 | 0 |
| 3007241 | Epstein Barr virus early IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.839 | 1,890 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.839 | 0 |
| 42868544 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3965476 | Ustekinumab and Ustekinumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.837 | 27,120 |
| 1259794 | Measles virus IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 646734 | Epstein Barr virus early IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 645653 | Toxoplasma gondii IgG Ab avidity [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 3021759 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.834 | 3,690 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.831 | 0 |
| 37159171 | Jo-1 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.831 | 0 |
| 1989242 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 1,600 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.828 | 0 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.827 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 37395368 | Serum adalimumab concentration | SNOMED | TRUE |  | 0.823 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.823 | 8,580 |
| 40766124 | Jo-1 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 23,240 |
| 3006627 | Epstein Barr virus early IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 178,240 |
| 40759843 | Sjogrens syndrome-A extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.822 | 0 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3020766 | Epstein Barr virus early IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.821 | 0 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.819 | 14,630 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 40762107 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.819 | 0 |
| 4149306 | Jo-1 antibody detected | SNOMED | TRUE |  | 0.818 | 0 |
| 3043149 | Sjogrens syndrome-A extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.817 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.817 | 14,130 |
| 46284247 | Serum toxoplasma IgG avidity test | SNOMED | TRUE |  | 0.816 | 0 |
| 37474104 | Jo-1 antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.816 | 0 |
| 37398886 | Serum adalimumab antibody concentration | SNOMED | TRUE |  | 0.816 | 0 |
| 3051665 | Epstein Barr virus early IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.815 | 0 |
| 3002861 | Epstein Barr virus early IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.815 | 47,160 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.812 | 0 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.812 | 0 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.812 | 0 |
| 3012828 | Epstein Barr virus early IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.812 | 0 |
| 3029892 | Epstein Barr virus early diffuse IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.811 | 25,210 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.808 | 0 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.807 | 0 |
| 647462 | Phospholipid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.807 | 0 |
| 3964760 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.805 | 0 |
| 40759844 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.805 | 0 |
| 3001322 | Phospholipid Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.804 | 2,660 |
| 3046902 | Cytomegalovirus IgG Ab [Ratio] in Serum or Plasma --1st specimen/2nd specimen | LOINC | TRUE |  | 0.797 | 0 |
| 3002398 | Sjogrens syndrome-B extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.796 | 16,210 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.796 | 0 |
| 3000925 | Sjogrens syndrome-B extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.796 | 4,490 |
| 3966530 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.792 | 0 |
| 40760110 | Toxoplasma gondii IgG Ab avidity [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.789 | 1,790 |
| 37172995 | Adalimumab antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.789 | 0 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.785 | 0 |
| 1469657 | Peanut components allergen IgE panel - Serum by Immunoassay | LOINC | TRUE |  | 0.784 | 0 |
| 37208998 | Cytomegalovirus antibody presence in serum | SNOMED | TRUE |  | 0.781 | 0 |
| 3006454 | Hantavirus puumala IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 3031705 | Inflammatory bowel disease Ab panel - Serum | LOINC | TRUE |  | 0.780 | 1,120 |
| 3011595 | Hantavirus puumala IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.780 | 0 |
| 3007982 | Cytomegalovirus IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.779 | 1,990 |
| 3033231 | Phosphatidylcholine Ab [Presence] in Serum | LOINC | TRUE |  | 0.774 | 0 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.772 | 0 |
| 1091832 | Egg Comprehensive IgE Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.772 | 0 |
| 3021751 | Phospholipid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 0 |
| 3966315 | Systemic lupus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 1091483 | SP100 and GP210 Ab.IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 0 |
| 3050426 | Respiratory allergen panel, US - Southern Florida - Serum | LOINC | TRUE |  | 0.764 | 0 |
| 3025789 | Phospholipid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.764 | 0 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 0 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.758 | 8,210 |
| 36303490 | Coccidioides immitis IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.757 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.757 | 18,220 |
| 40762152 | Inflammatory bowel disease Ab 7 panel - Serum | LOINC | TRUE |  | 0.755 | 0 |
| 36031370 | Dermatology autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.753 | 0 |
| 3009831 | Phospholipid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.749 | 0 |
| 3003920 | Phosphatidylcholine IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.743 | 1,040 |
| 37395370 | Serum infliximab antibody concentration | SNOMED | TRUE |  | 0.737 | 0 |
| 37172533 | Phospholipid antibody arbitrary concentration in plasma | SNOMED | TRUE |  | 0.731 | 0 |
| 3000984 | Phospholipid [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.730 | 2,810 |
| 3965382 | Torch Ab.IgG panel - Serum | LOINC | TRUE |  | 0.728 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.726 | 10,660 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5175 | -hivagab |  |  | 385 | 374 | 100% | name | 100 |  |  | N[25] | NEG 45% | -HI-virus, antigeeni ja vasta-aineet, yhdistelmätutkimus |  |  |  | HIV 1+2 Ag+Ab [Presence] in Serum or Plasma |
| 5176 | adalimumabi,pitoisuusjavasta-aine-paketti |  |  | 181 | 116 | 100% | name | 100 |  |  |  |  |  |  |  |  | Adalimumab and Adalimumab Ab panel - Serum or Plasma |
| 5177 | dna,natiivi,vasta-aineet | kiu/l | kiu/l | 167 | 86 | 82% | name+unit+values | 0 | [0.8, 1.1, 1.4, 1.9, 4.6, 8.7, 15, 34, 157] |  | A[62] | NEG 62% |  |  |  |  | DNA double stranded Ab [Units/volume] in Serum |
| 5178 | dna,natiivi,vasta-aineet,seerumista |  |  | 280 | 205 | 86% | name | 100 |  |  |  | BELOW 40% |  |  |  |  | DNA double stranded Ab in Serum |
| 5179 | epstein-barrinvirus,tuma-antigeeni,vasta-aineet,seerumista |  |  | 132 | 106 | 100% | name | 100 |  |  | A[85] |  |  |  |  |  | Epstein Barr virus nuclear Ab in Serum |
| 5180 | epstein-barrinvirus,vasta-aineet,seerumista |  |  | 133 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Epstein Barr virus Ab in Serum |
| 5181 | fosfolipidi,vasta-aineet,plasma |  |  | 256 | 175 | 100% | name | 100 |  |  |  |  |  |  |  |  | Phospholipid Ab in Plasma |
| 5182 | hi-virus,antigeenijavasta-aineet,seerumista(akkred.) |  |  | 352 | 300 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | HIV 1+2 Ag+Ab [Presence] in Serum |
| 5183 | histidyyli-trna-syntetaasi,vasta-aineet,seerumista |  |  | 237 | 224 | 100% | name | 100 |  |  |  | BELOW 22% |  |  |  |  | Jo-1 Ab in Serum |
| 5184 | hiv,antigeenijavasta-aineet,yhdistelmätutkimus,seerumista |  |  | 247 | 178 | 100% | name | 100 |  |  |  |  |  |  |  |  | HIV 1+2 Ag+Ab [Presence] in Serum |
| 5185 | infliksimabi,pitoisuusjavas |  |  | 110 | 99 | 100% | name | 100 |  |  |  |  |  |  |  |  | Infliximab and Infliximab Ab panel - Serum or Plasma |
| 5186 | infliksimabi,pitoisuusjavasta-aine-paketti |  |  | 211 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Infliximab and Infliximab Ab panel - Serum or Plasma |
| 5187 | infliksimabi,pitoisuusjavasta-aineet-paketti,seerumi |  |  | 123 | 45 | 100% | name | 100 |  |  |  |  |  |  |  |  | Infliximab and Infliximab Ab panel - Serum |
| 5188 | keliakia,totaaliiga,iga-vasta-aineetosatutk |  |  | 142 | 130 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgA [Mass/volume] in Serum or Plasma |
| 5189 | maksa-jamunuaismikrosomi,vasta-aineet,seerumista |  |  | 111 | 105 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Liver kidney microsomal Ab [Presence] in Serum |
| 5190 | p-fosfolipidi,vasta-aineet |  |  | 107 | 75 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Phospholipid Ab in Plasma |
| 5191 | pölyerittely,ruokaerittelyjakomponentit,igevasta-aineet,seerumista |  |  | 104 | 102 | 100% | name | 100 |  |  | N[31] |  |  |  |  |  | Inhalant and food allergen IgE Ab panel - Serum |
| 5192 | pölyryhmä(phadiatop),igevasta-aineet,seerumista | u/ml | u/ml | 158 | 152 | 46% | name+unit+values | 0 | [0.12, 0.19, 0.26, 0.49, 0.65, 1.2, 2.1, 5.1, 14] |  | A[101] |  |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 5193 | pölyryhmä(phadiatop),igevasta-aineet,seerumista |  |  | 187 | 176 | 54% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 5194 | s-adalimumabi,paketti |  |  | 103 | 82 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Adalimumab and Adalimumab Ab panel - Serum |
| 5195 | s-adalimumabipitoisuusmääritys | mg/l | mg/l | 126 | 74 | 100% | name+unit+values | 0 | [5.3, 7.4, 8.9, 9.8, 11.2, 12.3, 13.5, 15.1, 17.3] |  |  |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum |
| 5196 | s-adalimumabivasta-ainemääritys |  |  | 119 | 75 | 84% | name | 100 |  |  | N[38] |  |  |  | Serum |  | Adalimumab Ab in Serum |
| 5197 | s-borrelia,vasta-aineet,lausunto |  |  | 164 | 139 | 100% | name | 100 |  |  | N[134] |  |  |  | Serum |  | Borrelia burgdorferi Ab [Interpretation] in Serum |
| 5198 | s-cmvavi | index | index | 120 | 111 | 2% | name+unit+values | 0 | [0.07, 0.34, 0.483, 0.55, 0.594, 0.625, 0.66, 0.69, 0.73] |  |  |  | S -Cytomegalovirus, vasta-aineet, aviditeetti |  | Serum |  | Cytomegalovirus IgG Ab avidity [Ratio] in Serum |
| 5199 | s-cmvavi |  |  | 5319 | 4058 | 98% | name+values | 85.34 | [0.584, 3, 65, 79.9, 84, 87, 89, 91, 94] |  | N[2713] | ABOVE <1%, BELOW <1% | S -Cytomegalovirus, vasta-aineet, aviditeetti |  | Serum |  | Cytomegalovirus IgG Ab avidity [Ratio] in Serum |
| 5200 | s-cytomegalovirus,vasta-aineet,aviditeetti |  |  | 142 | 121 | 100% | name | 94.37 |  |  |  |  |  |  | Serum |  | Cytomegalovirus IgG Ab avidity in Serum |
| 5201 | s-ebvavi | % | % | 233 | 210 | 6% | name+unit+values | 0 | [8, 12, 20, 31, 42, 56, 65, 75, 83] |  | N[71] |  | S -Epstein-Barrin virus, vasta-aineet, aviditeetti |  | Serum |  | Epstein Barr virus IgG Ab avidity [Ratio] in Serum |
| 5202 | s-ebvavi |  |  | 3882 | 3185 | 94% | name | 100 |  |  | N[2391] |  | S -Epstein-Barrin virus, vasta-aineet, aviditeetti |  | Serum |  | Epstein Barr virus IgG Ab avidity in Serum |
| 5203 | s-hi-virus,antigeenijavasta-aineet,yhdistelmät |  |  | 375 | 363 | 100% | name | 100 |  |  | N[102] |  |  |  | Serum |  | HIV 1+2 Ag+Ab [Presence] in Serum |
| 5204 | s-hi-virus,antigeenijavasta-aineetyhdistelmät |  |  | 351 | 293 | 100% | name | 100 |  |  |  | NEG 78% |  |  | Serum |  | HIV 1+2 Ag+Ab [Presence] in Serum |
| 5205 | s-hivirus,antigeenijavasta-aineet,yhdistelmätutk |  |  | 102 | 82 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Serum |  | HIV 1+2 Ag+Ab [Presence] in Serum |
| 5206 | s-hivirus,antigeenijavasta-aineet,yhdistelmätutk. |  |  | 205 | 194 | 100% | name | 100 |  |  | N[35] | NEG 100% |  |  | Serum |  | HIV 1+2 Ag+Ab [Presence] in Serum |
| 5207 | s-infliksimabi,paketti |  |  | 123 | 84 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Infliximab and Infliximab Ab panel - Serum |
| 5208 | s-infliksimabi,pitoisuusjavasta-aine-paketti |  |  | 194 | 108 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Infliximab and Infliximab Ab panel - Serum |
| 5209 | s-jo1ab | u/ml | u/ml | 162 | 115 | 1% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.7, 1, 7, 19, 52, 92] | AF[,7] AM[,7] | N[8];A[43];H[18] |  | S -Histidyyli-tRNA -syntetaasi, vasta-aineet |  | Serum |  | Jo-1 Ab [Units/volume] in Serum |
| 5210 | s-jo1ab |  |  | 12731 | 10562 | 99% | name+values | 99.35 | [0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.8, 8.7] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[12] | NEG <1%, BELOW 39% | S -Histidyyli-tRNA -syntetaasi, vasta-aineet |  | Serum |  | Jo-1 Ab [Units/volume] in Serum |
| 5211 | s-maksa-jamunuaismikrosomi,vasta-aineet |  |  | 161 | 158 | 100% | name | 100 |  | AF[,40] | N[17] | NEG 53%, BELOW 6% |  |  | Serum |  | Liver kidney microsomal Ab in Serum |
| 5212 | s-puumalavirus,vasta-aineet,igmluokanvasta-aineidenpikatesti |  |  | 141 | 128 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum by Rapid immunoassay |
| 5213 | s-sjögreninsyndroma,a(ro),vasta-aineet,immun |  |  | 244 | 224 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  | Serum |  | Sjogrens syndrome-A Ab [Presence] in Serum |
| 5214 | s-sjögreninsyndroma,b(la),vasta-aineet,immun |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Sjogrens syndrome-B Ab in Serum |
| 5215 | s-sjögreninsyndromaavasta-aineet |  |  | 137 | 112 | 85% | name | 100 |  |  | A[14] | BELOW 7% |  |  | Serum |  | Sjogrens syndrome-A Ab in Serum |
| 5216 | s-sjögreninsyndromabvasta-aineet |  |  | 166 | 133 | 100% | name | 100 |  |  |  | BELOW 7% |  |  | Serum |  | Sjogrens syndrome-B Ab in Serum |
| 5217 | s-treponeemapallidum,vasta-aineet |  |  | 196 | 131 | 100% | name | 100 |  |  |  | NEG 83% |  |  | Serum |  | Treponema pallidum Ab [Presence] in Serum |
| 5218 | s-treponemapallidum,vasta-aineet,osa |  |  | 323 | 278 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Treponema pallidum Ab in Serum |
| 5219 | s-treponemapallidum,vasta-aineetosatutkimus |  |  | 123 | 119 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Serum |  | Treponema pallidum Ab [Presence] in Serum |
| 5220 | s-treponemapallidumhemagglutinaatio |  |  | 350 | 303 | 100% | name | 100 |  |  | N[10] |  |  |  | Serum |  | Treponema pallidum Ab in Serum by Hemagglutination |
| 5221 | s-treponemapallidun,vasta-aineet |  |  | 105 | 101 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Treponema pallidum Ab in Serum |
| 5222 | s-varizella-zostervirus,vasta-aineet,lausunto |  |  | 103 | 102 | 100% | name | 100 |  |  | N[87];A[16] |  |  |  | Serum |  | Varicella zoster virus Ab [Interpretation] in Serum |
| 5223 | sjögreninsyndroma,b(la)vasta-aineet,seerumista |  |  | 285 | 262 | 97% | name | 100 |  |  |  | BELOW 18% |  |  |  |  | Sjogrens syndrome-B Ab in Serum |
| 5224 | tilaatämä,hepatiittib-virus,core-antigeenivasta-aineet,seerumista |  |  | 227 | 208 | 100% | name | 100 |  |  |  | NEG 83% |  |  |  |  | Hepatitis B virus core Ab [Presence] in Serum |
| 5225 | treponemapallidum,vasta-aineet,seerumista |  |  | 271 | 197 | 100% | name | 100 |  |  |  | NEG 62% |  |  |  |  | Treponema pallidum Ab in Serum |
| 5226 | vedolitsumabi,pitoisuus | mg/l | mg/l | 101 | 78 | 100% | name+unit+values | 0 | [16, 22, 26, 30, 33, 37, 41, 47, 57] |  | N[43] |  |  |  |  |  | Vedolizumab [Mass/volume] in Serum or Plasma |
| 5227 | vt-hepatiittic-virus,antigeenijavasta-aineet,yhdistelmätutkimus |  |  | 135 | 133 | 100% | name | 100 |  |  |  |  |  |  | Point-of-care test |  | Hepatitis C virus Ag+Ab [Presence] in Serum or Plasma |

