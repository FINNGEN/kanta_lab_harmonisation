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
Here is group 1078.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3041942 | Cyclic citrullinated peptide Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 26,660 |
| 3036048 | Francisella tularensis Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 3013139 | Helicobacter pylori Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 78,460 |
| 3004806 | Helicobacter pylori IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 45,800 |
| 3017044 | Thyrotropin receptor Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 1.000 | 268,030 |
| 3038205 | Alternaria alternata IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 576,050 |
| 3011897 | Casein IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 41,530 |
| 3045439 | Clostridium tetani toxoid Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 22,900 |
| 3032026 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,160 |
| 3004141 | Fusarium moniliforme IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 271,060 |
| 3016184 | Myelin associated glycoprotein Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3006062 | Alternaria sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.965 | 19,250 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.965 | 72,770 |
| 40760528 | Thyrotropin receptor Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [iU]/L | 0.964 | 42,380 |
| 3034717 | Cyclic citrullinated peptide Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 125,560 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 78,960 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 3022917 | Fusarium moniliforme IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3015433 | Francisella tularensis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.962 | 3,230 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 250,340 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.961 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.960 | 8,710 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3053011 | Corynebacterium diphtheriae toxin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 3027850 | Alternaria alternata IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 5,220 |
| 3030367 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 470,630 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 2,990 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 6,820 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 3034959 | Clostridium tetani toxoid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 4,640 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 214,350 |
| 3014373 | Corynebacterium diphtheriae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.953 | 0 |
| 646846 | Alternaria alternata IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.953 | 0 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3013620 | Francisella tularensis IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 3,160 |
| 3026884 | Strongyloides sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 4,540 |
| 3005272 | Casein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3022070 | Francisella tularensis Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.946 | 0 |
| 3027491 | Helicobacter pylori IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.946 | 385,060 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 3018198 | Francisella tularensis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 1,980 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3018195 | Helicobacter pylori IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 90,710 |
| 3017895 | Helicobacter pylori Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.945 | 29,460 |
| 3000885 | Alternaria alternata IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3017242 | Casein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3007894 | Helicobacter pylori IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 166,590 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 493,640 |
| 3042927 | Acetylcholine receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 2,060 |
| 3018786 | Clostridium tetani toxoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 9,740 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 0 |
| 3030321 | Francisella tularensis Ab [Titer] in Serum by Tube agglutination | LOINC | TRUE | 1 | 0.940 | 0 |
| 3036271 | Casein IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3009188 | Myelin associated glycoprotein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3029737 | Francisella tularensis IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.940 | 2,080 |
| 43533761 | Phospholipase A2 receptor IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 12,910 |
| 3016100 | Helicobacter pylori Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.938 | 263,890 |
| 3015308 | Myelin associated glycoprotein IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 1,660 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.935 | 138,440 |
| 40766183 | Gliadin peptide IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 39,580 |
| 42528754 | Cyclic citrullinated peptide IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 0 |
| 40766189 | Gliadin peptide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 32,790 |
| 3043302 | Myelin associated glycoprotein Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 0 |
| 3019768 | Coxiella burnetii Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 0 |
| 36660500 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 9,480 |
| 21494860 | Phospholipase A2 receptor IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.931 | 2,540 |
| 3015468 | Gliadin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.931 | 143,310 |
| 3042807 | Francisella tularensis IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 0 |
| 3029765 | Francisella tularensis IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 2,090 |
| 3030954 | Francisella tularensis Ab [Titer] in Serum by Microagglutination | LOINC | TRUE | 1 | 0.930 | 0 |
| 3017903 | Francisella tularensis Ab [Presence] in Serum | LOINC | TRUE |  | 0.929 | 0 |
| 3965091 | Gliadin peptide IgA+IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 1002273 | Francisella tularensis IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.928 | 0 |
| 3008094 | Myelin associated glycoprotein Ab [Units/volume] in Serum by Immunoblot | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 646704 | Francisella tularensis IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 1002424 | Francisella tularensis IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.926 | 0 |
| 40766097 | Thyrotropin receptor Ab [Units/volume] in Body fluid | LOINC | TRUE | [iU]/L | 0.926 | 0 |
| 3048583 | Corynebacterium diphtheriae toxin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.926 | 0 |
| 3036352 | Purkinje cells Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 4,390 |
| 3010614 | Francisella tularensis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3044779 | Acetylcholine receptor binding Ab [Presence] in Serum | LOINC | TRUE |  | 0.923 | 0 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 648583 | Francisella tularensis IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3004183 | Francisella tularensis Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.922 | 0 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 21492861 | Helicobacter pylori Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.921 | 1,420 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 31,460 |
| 36031188 | Dermatophagoides pteronyssinus recombinant (rDer p) 23 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 3026472 | Alternaria sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 0 |
| 646477 | Myelin associated glycoprotein Ab [Measurement] in Serum | LOINC | FALSE |  | 0.919 | 0 |
| 3028091 | Thyrotropin blocking Ab [Units/volume] in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 36031870 | Glycine receptor Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.918 | 0 |
| 3011979 | Strongyloides sp Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 1,540 |
| 3020546 | Myelin associated glycoprotein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 3021097 | Corynebacterium diphtheriae Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 41,190 |
| 40760212 | Cyclic citrullinated peptide IgA+IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 552,920 |
| 3023169 | Fusarium oxysporum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 2,040 |
| 3034266 | Fusarium moniliforme IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.917 | 0 |
| 3015944 | Coxiella burnetii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.917 | 0 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 229,430 |
| 36031528 | Glycine receptor Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 1988317 | Clostridium tetani toxoid IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.916 | 0 |
| 646053 | Cyclic citrullinated peptide Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3014550 | Francisella tularensis IgM Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.914 | 0 |
| 3035997 | Alternaria alternata IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 5,200 |
| 3037089 | Francisella tularensis IgG Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.913 | 0 |
| 40761868 | Alternaria alternata recombinant (rAlt a) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 21494265 | Dermatophagoides pteronyssinus native (nDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 645435 | Francisella tularensis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3000495 | Fusarium solani IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 3041324 | Fusarium moniliforme IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 645669 | Acetylcholine receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.910 | 0 |
| 3016410 | Helicobacter pylori IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.910 | 68,040 |
| 3039530 | Alternaria alternata IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.910 | 0 |
| 3021457 | Helicobacter pylori Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 27,120 |
| 3013924 | Clostridium tetani IgG Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3010921 | Helicobacter pylori IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.909 | 16,270 |
| 3039183 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 39,120 |
| 40766021 | Myelin associated glycoprotein Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 0 |
| 3021260 | Coxiella burnetii Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.907 | 0 |
| 3001102 | Acetylcholine receptor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.907 | 3,310 |
| 648694 | Thyrotropin receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 645377 | Casein IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.906 | 0 |
| 648742 | Phospholipase A2 receptor IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 646348 | Coxiella burnetii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3017226 | Fusarium culmorum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3006257 | Acetylcholine receptor Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.905 | 23,290 |
| 3028339 | Corynebacterium diphtheriae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 3,610 |
| 3043853 | Acetylcholine receptor blocking Ab [Presence] in Serum | LOINC | TRUE |  | 0.905 | 0 |
| 3009066 | Myelin associated glycoprotein IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 4,470 |
| 40767677 | Alternaria alternata recombinant (rAlt a) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 40766206 | Soybean recombinant (rGly m) 4 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 280,480 |
| 40766022 | Myelin associated glycoprotein Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 0 |
| 646518 | Clostridium tetani toxoid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.902 | 0 |
| 3035707 | Francisella tularensis IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.901 | 0 |
| 42868604 | Francisella tularensis IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 0 |
| 40764002 | Casein IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 36717948 | Francisella tularensis IgM antibody level | OMOP Extension | TRUE |  | 0.898 | 0 |
| 3039744 | RNA polymerase III Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 8,890 |
| 3001021 | Coxiella burnetii Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.897 | 0 |
| 3031128 | Streptococcus pneumoniae 12 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.897 | 0 |
| 1469770 | Acetylcholine receptor Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 0 |
| 649355 | Helicobacter pylori IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 1,000 |
| 3043245 | Coxiella burnetii Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.894 | 0 |
| 3029140 | Streptococcus pneumoniae 23 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.894 | 0 |
| 3965120 | NMDAR Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.894 | 0 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.893 | 0 |
| 3014913 | Francisella tularensis Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3037412 | Strongyloides sp Ab [Units/volume] in Serum by Hemagglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 3041323 | Strongyloides sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 1,060 |
| 40766096 | Thyrotropin receptor Ab [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.892 | 0 |
| 3031278 | Streptococcus pneumoniae 14 serotypes IgG panel A [Mass/volume] - Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3020602 | Francisella tularensis IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 0 |
| 3031974 | Streptococcus pneumoniae 14 serotypes IgG panel B [Mass/volume] - Serum | LOINC | TRUE |  | 0.890 | 0 |
| 648641 | Acetylcholine receptor binding Ab [Measurement] in Serum | LOINC | FALSE |  | 0.890 | 0 |
| 3038357 | Casein IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 12,210 |
| 3037634 | Streptococcus pneumoniae 6 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.889 | 0 |
| 40761149 | Strongyloides stercoralis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 0 |
| 40761864 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 529,850 |
| 3036030 | Mite dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 0 |
| 3031967 | Streptococcus pneumoniae 4 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.887 | 0 |
| 40766106 | Fusarium roseum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 40759328 | Casein IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.886 | 1,140 |
| 3002655 | Coxiella burnetii Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.886 | 0 |
| 37158668 | Presence of Helicobacter pylori in stool | SNOMED | TRUE |  | 0.884 | 0 |
| 647998 | Glycine receptor Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3006320 | Francisella tularensis Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.883 | 0 |
| 3026914 | Purkinje cells Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.883 | 3,570 |
| 3009996 | Purkinje cells Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.883 | 2,090 |
| 3045254 | Francisella tularensis Ab [Presence] in Serum by Microagglutination | LOINC | TRUE |  | 0.882 | 0 |
| 3028526 | Coxiella burnetii Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 3032806 | Streptococcus pneumoniae 7 serotypes IgG panel A [Mass/volume] - Serum | LOINC | TRUE |  | 0.881 | 0 |
| 3048440 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 3966764 | NMDAR Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.880 | 0 |
| 40766095 | Thyrotropin receptor Ab [Units/volume] in Blood from Fetus | LOINC | TRUE | [iU]/L | 0.880 | 0 |
| 40761881 | Corynebacterium diphtheriae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 648272 | Helicobacter pylori Ag [Measurement] in Stool | LOINC | FALSE |  | 0.879 | 0 |
| 3005425 | Helicobacter pylori Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 143,900 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 1,540 |
| 3028851 | Streptococcus pneumoniae 7 serotypes IgG panel B [Mass/volume] - Serum | LOINC | TRUE |  | 0.878 | 0 |
| 1617651 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 3041391 | Cyclic citrullinated peptide Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 11,260 |
| 42527811 | NMDAR subunit 1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.876 | 1,070 |
| 648720 | Corynebacterium diphtheriae toxin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 42529119 | NMDAR IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.874 | 0 |
| 3017843 | Thyroxine (T4) Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3032560 | Acetylcholine receptor blocking Ab/Acetylcholine Ab.total in Serum | LOINC | TRUE | % | 0.874 | 11,040 |
| 3013417 | Coxiella burnetii IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 40765949 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3025641 | Purkinje cells Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.871 | 4,060 |
| 3021899 | Fusarium culmorum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 0 |
| 3052540 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum by Immunoassay --1st specimen | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 648648 | Acetylcholine receptor blocking Ab [Measurement] in Serum | LOINC | FALSE |  | 0.870 | 0 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 554,860 |
| 3044877 | Strongyloides sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 19,210 |
| 3027637 | Coxiella burnetii IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.869 | 0 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 40766061 | RNA polymerase III Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 4,040 |
| 42529112 | NMDAR IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.869 | 0 |
| 3003679 | Fusarium solani IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 2,950 |
| 3028497 | Francisella tularensis Ag [Presence] in Serum | LOINC | TRUE |  | 0.867 | 0 |
| 3012855 | Ascaris lumbricoides Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 0 |
| 40766098 | Thyrotropin receptor Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | [iU]/L | 0.863 | 0 |
| 42528688 | Phospholipase A2 receptor IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.862 | 5,440 |
| 40764032 | Soybean IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.862 | 0 |
| 649254 | Strongyloides sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 3018411 | Mung Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 36031502 | Glycine receptor Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.859 | 0 |
| 42529060 | Phospholipase A2 receptor IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.858 | 0 |
| 40759511 | Soybean IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.856 | 0 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 0 |
| 3040779 | Francisella tularensis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 0 |
| 42527812 | AMPAR1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.854 | 0 |
| 3035407 | Clostridium tetani toxoid Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 29,340 |
| 3032018 | Cyclic citrullinated peptide IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 37,360 |
| 1175969 | NMDAR subunit 1 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.851 | 0 |
| 3015522 | RNA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 12,720 |
| 1002432 | NMDAR subunit 1 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.850 | 0 |
| 36031574 | Glycine receptor alpha-1 subunit IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.849 | 0 |
| 645451 | Clostridium tetani Ab [Measurement] in Serum | LOINC | FALSE |  | 0.848 | 0 |
| 36032124 | Glycine receptor Ab [Titer] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.844 | 0 |
| 42528889 | AMPAR1+AMPAR2 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.844 | 0 |
| 37172402 | Saccharomyces cerevisiae antibody in serum qualitative result | SNOMED | TRUE |  | 0.843 | 0 |
| 1002129 | NMDAR subunit 1 IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.843 | 0 |
| 3041672 | Baker's yeast Ab [Presence] in Serum | LOINC | TRUE |  | 0.841 | 0 |
| 646134 | Purkinje cells Ab [Measurement] in Serum | LOINC | FALSE |  | 0.841 | 0 |
| 42528892 | AMPAR1 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.840 | 0 |
| 36305035 | RNA polymerase III Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 0 |
| 42527813 | AMPAR2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 1002090 | NMDAR subunit 1 Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.839 | 1,860 |
| 42528890 | AMPAR1+AMPAR2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.836 | 0 |
| 42527814 | GABABR Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.836 | 0 |
| 36032091 | Glycine receptor Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.835 | 0 |
| 3013223 | Purkinje cells Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 3001863 | Ascaris lumbricoides Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 1175949 | Helicobacter pylori DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 42528891 | AMPAR1 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.835 | 0 |
| 42529118 | AMPAR2 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.832 | 0 |
| 36305957 | RNA polymerase III RP11 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.831 | 2,600 |
| 36304876 | RNA polymerase III RP155 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.830 | 2,600 |
| 46284252 | Serum phospholipase-A2 receptor antibody measurement | SNOMED | TRUE |  | 0.830 | 0 |
| 3038491 | Purkinje cells Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.828 | 2,690 |
| 3006652 | Ascaris sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.828 | 0 |
| 42529111 | AMPAR2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.828 | 0 |
| 3051262 | Streptococcus pneumoniae 14 serotypes and Corynebacterium diphtheriae toxin and Clostridium tetani toxin Ab.IgG panel - Serum | LOINC | TRUE |  | 0.827 | 0 |
| 37172297 | NMDA (N-methyl-D-aspartate) receptor antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.826 | 0 |
| 1176116 | AMPAR1 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.823 | 0 |
| 42529108 | GABABR IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.822 | 0 |
| 3018481 | Phospholipase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 0 |
| 42529115 | GABABR IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.820 | 0 |
| 647718 | RNA polymerase III Ab [Measurement] in Serum | LOINC | FALSE |  | 0.820 | 0 |
| 3013058 | Helicobacter pylori IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 135,490 |
| 1176485 | GABABR Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.819 | 0 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.819 | 0 |
| 645626 | AMPAR2 IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.816 | 0 |
| 648952 | Baker's yeast Ab [Measurement] in Serum | LOINC | FALSE |  | 0.815 | 0 |
| 3001322 | Phospholipid Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.815 | 2,660 |
| 21494813 | NMDAR IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.815 | 1,630 |
| 1002193 | AMPAR2 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.815 | 0 |
| 1259910 | GABAAR IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.814 | 0 |
| 648685 | Streptococcus pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.812 | 0 |
| 3043608 | Purkinje cells Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.812 | 0 |
| 1175415 | AMPAR2 Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.811 | 0 |
| 647636 | AMPAR1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.811 | 0 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 0.811 | 0 |
| 3046854 | Neuronal IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.810 | 0 |
| 3038846 | Helicobacter pylori IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.810 | 0 |
| 1246418 | Detection of Helicobacter pylori antigen in stool | SNOMED | TRUE |  | 0.809 | 0 |
| 645354 | AMPAR2 IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.808 | 0 |
| 646120 | Glycine receptor Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.807 | 0 |
| 21492326 | RNA polymerase III IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.807 | 6,120 |
| 21494812 | NMDAR IgG Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.805 | 1,060 |
| 3965069 | GABAAR IgG Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.805 | 0 |
| 1176496 | NMDAR subunit 1 Ab [Titer] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.804 | 0 |
| 3038177 | Helicobacter pylori Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 349,210 |
| 37172389 | Saccharomyces cerevisiae IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.803 | 0 |
| 40762491 | RNA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.803 | 0 |
| 649063 | AMPAR2 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.802 | 0 |
| 40766044 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.802 | 0 |
| 36032314 | Glycine receptor Ab [Titer] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.802 | 0 |
| 646814 | GABABR IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.801 | 0 |
| 1001879 | GABABR IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.801 | 0 |
| 3027696 | Helicobacter pylori Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.801 | 0 |
| 40759855 | Purkinje cells Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.801 | 0 |
| 37172344 | Saccharomyces cerevisiae IgA antibody in serum qualitative result | SNOMED | TRUE |  | 0.800 | 0 |
| 3041463 | Helicobacter pylori IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.799 | 0 |
| 646872 | Helicobacter pylori IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.799 | 0 |
| 37171070 | NMDA (N-methyl-D-aspartate) receptor antibody arbitrary concentration in CSF | SNOMED | TRUE |  | 0.798 | 0 |
| 3009831 | Phospholipid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 0 |
| 40759904 | Baker's yeast Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.797 | 0 |
| 647173 | GABABR IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.797 | 0 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.797 | 0 |
| 37170086 | AMPA (alpha-amino-3-hydroxy-5-methyl-4-isoxazolepropionic acid) receptor IgG antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.796 | 0 |
| 36659771 | Metabotropic glutamate receptor 1 IgG Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.796 | 0 |
| 1002197 | GABABR Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.794 | 1,980 |
| 37172723 | PLA2R (phospholipase A2 receptor) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.792 | 0 |
| 3004885 | Ribosomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.791 | 0 |
| 1002421 | GABABR IgG Ab [Presence] in Serum or Plasma by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.789 | 0 |
| 1002058 | Metabotropic glutamate receptor 1 IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.783 | 0 |
| 36031483 | Glycine receptor alpha-1 subunit IgG Ab [Presence] in Cerebral spinal fluid by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.781 | 0 |
| 3037405 | Ganglioside GM1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.780 | 0 |
| 21493418 | Baker's yeast IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.777 | 0 |
| 44809164 | Saccharomyces cerevisiae specific IgG antibody measurement | SNOMED | TRUE |  | 0.774 | 0 |
| 37392443 | Saccharomyces cerevisiae antibody specificity | SNOMED | TRUE |  | 0.769 | 0 |
| 40759880 | Baker's yeast Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.768 | 0 |
| 3023048 | Platelet Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.766 | 1,020 |
| 37172900 | PLA2R (phospholipase A2 receptor) antibody arbitrary concentration in plasma | SNOMED | TRUE |  | 0.762 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3528 | asetyylikoliinireseptori,vasta-aineet |  |  | 114 | 107 | 92% | name | 100 |  |  |  |  |  |  |  |  | Acetylcholine receptor Ab in Serum |
| 3529 | cladosporiumherbarum(m2),ige-vasta-aineet |  |  | 137 | 134 | 87% | name | 100 |  |  |  | BELOW 82% |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 3530 | dpteroe | u/ml | u/ml | 218 | 197 | 69% | name+unit+values | 0 | [0.01, 0.02, 0.04, 0.1, 0.16, 0.3, 0.63, 1.3, 9.8] | AF[,0.35] | A[86] |  |  | Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 3531 | helicobacterpylori,antigeeni,ulosteesta |  |  | 152 | 140 | 100% | name | 100 |  |  | A[14] | POS 7%, NEG 82% |  |  |  |  | Helicobacter pylori Ag [Presence] in Stool |
| 3532 | helicobacterpylori,iggvasta-aineet |  |  | 101 | 97 | 88% | name | 100 |  |  |  | BELOW 80% |  |  |  |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3533 | li-amparab |  |  | 128 | 125 | 100% | name | 100 |  |  |  | NEG 95% | Li-AMPA-reseptori (GluR1, GluR2), vasta-aineet |  | Cerebrospinal fluid |  | AMPA receptor Ab [Presence] in Cerebral spinal fluid |
| 3534 | li-gabarab |  |  | 126 | 124 | 100% | name | 100 |  |  |  | NEG 95% | Li-GABA-b-reseptori, vasta-aineet |  | Cerebrospinal fluid |  | GABA B receptor Ab [Presence] in Cerebral spinal fluid |
| 3535 | li-nmdarab |  |  | 167 | 161 | 100% | name | 100 |  |  |  | NEG 92% | Li-NMDA-reseptori (NR1), vasta-aineet |  | Cerebrospinal fluid |  | NMDA receptor Ab [Presence] in Cerebral spinal fluid |
| 3536 | myeliiniinassosioituvaglykoproteiini,vasta-aineet | e6/l | e6/l | 248 | 210 | 43% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 3, 6] |  | A[10] |  |  |  |  |  | Myelin associated glycoprotein Ab [Units/volume] in Serum |
| 3537 | myeliiniinassosioituvaglykoproteiini,vasta-aineet |  |  | 330 | 285 | 57% | name+values | 3.03 | [0, 0, 0, 1, 1, 2, 4, 7, 16] | AF[,10] AM[,10] | N[274];H[49] |  |  |  |  |  | Myelin associated glycoprotein Ab [Units/volume] in Serum |
| 3538 | s-allige,dermatophagoidespteronyssinus,pölypunkki/dammvalster |  |  | 134 | 133 | 79% | name | 100 |  |  | N[134] |  |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 3539 | s-altalte |  |  | 115 | 113 | 76% | name | 100 |  | AF[0,0.35] AM[,0.35] | N[62] | BELOW 54% | S -Alternaria alternata (m6), IgE-vasta-aineet |  | Serum |  | Alternaria alternata IgE Ab [Units/volume] in Serum |
| 3540 | s-amparab |  |  | 176 | 170 | 100% | name | 100 |  |  |  | NEG 71%, BELOW 22% | S -AMPA-reseptori (GluR1, GluR2), vasta-aineet |  | Serum |  | AMPA receptor Ab [Presence] in Serum |
| 3541 | s-asca |  |  | 331 | 307 | 79% | name | 100 |  |  | N[89] |  | S -Saccharomyces cerevisiae, vasta-aineet |  | Serum |  | Saccharomyces cerevisiae Ab in Serum |
| 3542 | s-asetyylikoliinireseptori,vasta-aineet |  |  | 107 | 101 | 90% | name | 100 |  |  |  | BELOW 41% |  |  | Serum |  | Acetylcholine receptor Ab in Serum |
| 3543 | s-ccpab | eliau/ml | eliau/ml | 5660 | 5286 | 5% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.4, 1.7, 2.3] | AF[,7] AM[,7] | N[31];H[200] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3544 | s-ccpab | form | form | 446 | 383 | 0% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.3, 1.6, 2.2] | AF[0,6.9] AM[0,6.9] | N[424];A[15] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3545 | s-ccpab | u/ml | u/ml | 40167 | 31859 | 38% | name+unit+values | 0.05 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 2.1, 16] | AF[0.4,7] AM[0.4,7] MF[0.4,7] MM[0.4,7] | N[9999];A[3366];H[1535] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3546 | s-ccpab |  |  | 58708 | 47264 | 56% | name | 100 |  | AF[,7] AM[,7] MF[,7] MM[,7] | N[19815];A[3708];H[522] | ABOVE 4%, BELOW 92% | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3547 | s-cladosporiumherbarum(m2),ige-vasta-aineet | u/ml | u/ml | 240 | 239 | 78% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.01, 0.02, 0.03, 0.08] | AF[,0.35] | N[98] |  |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 3548 | s-cladosporiumherbarum,igevasta-aineet | u/ml | u/ml | 167 | 165 | 26% | name+unit+values | 0 | [0, 0, 0.01, 0.01, 0.01, 0.01, 0.02, 0.06, 0.37] | AF[,0.35] | N[101];A[16] |  |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 3549 | s-cladosporiumherbarum,igevasta-aineet |  |  | 474 | 458 | 74% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[287] | BELOW 63% |  |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 3550 | s-clteab | iu/ml | iu/ml | 520 | 443 | 69% | name+unit+values | 0 | [0.28, 0.6, 0.8, 0.98, 1.3, 1.6, 2, 2.7, 3.7] | AF[0.1,] | N[205];A[12];L[11] |  | S -Clostridium tetani, vasta-aineet |  | Serum |  | Clostridium tetani toxoid Ab [Units/volume] in Serum |
| 3551 | s-clteab |  |  | 146 | 130 | 19% | name | 60.96 |  |  | N[28];A[15] | ABOVE 38%, BELOW 6% | S -Clostridium tetani, vasta-aineet |  | Serum |  | Clostridium tetani toxoid Ab [Units/volume] in Serum |
| 3552 | s-cobuab |  |  | 356 | 311 | 100% | name | 100 |  |  | N[80] | NEG 6% | S -Coxiella burnetii, vasta-aineet |  | Serum |  | Coxiella burnetii Ab in Serum |
| 3553 | s-codiab | iu/ml | iu/ml | 427 | 348 | 67% | name+unit+values | 0 | [0.02, 0.06, 0.09, 0.14, 0.24, 0.35, 0.48, 0.7, 0.95] |  | N[106];A[59];L[67];H[12] |  | S -Corynebacterium diphtheriae, vasta-aineet |  | Serum |  | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum |
| 3554 | s-codiab |  |  | 132 | 114 | 21% | name | 71.97 |  |  | N[43];A[19];L[12] | ABOVE 43%, BELOW 20% | S -Corynebacterium diphtheriae, vasta-aineet |  | Serum |  | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum |
| 3555 | s-dermatophagoidespteronyssinus,igevasta-aineet | u/ml | u/ml | 187 | 183 | 37% | name+unit+values | 1.07 | [0.02, 0.04, 0.06, 0.12, 0.4, 0.56, 1.06, 1.86, 3.77] | AF[0,0.35] AM[0,0.35] | N[71];A[87];H[10] |  |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 3556 | s-dermatophagoidespteronyssinus,igevasta-aineet |  |  | 316 | 306 | 63% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[194] | BELOW 65% |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 3557 | s-dgpaba | au | au | 236 | 229 | 3% | name+unit+values | 0 | [10, 14, 19, 24, 30, 36, 45, 60, 106] | AF[,150] AM[,150] | A[6] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3558 | s-dgpaba | eliau/ml | eliau/ml | 2482 | 2405 | 32% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 1, 1.2, 1.5, 2, 3.2] | AF[,7] AM[,7] MF[,7] MM[,7] | H[87] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3559 | s-dgpaba | u/ml | u/ml | 1026 | 962 | 13% | name+unit+values | 0.1 | [0.4, 0.7, 0.8, 1.1, 1.3, 1.9, 3.7, 8, 15] | AF[0,7] AM[0,7] MF[,7] MM[,7] | N[347];A[140];H[77] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3560 | s-dgpaba |  |  | 4046 | 3796 | 52% | name+values | 96.17 | [0.8, 1.5, 7, 9, 14, 22, 32, 61, 157] | AF[,7] AM[,7] MF[,7] MM[,7] | N[664];A[61];H[15] | ABOVE <1%, BELOW 93% | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3561 | s-fosfolipaasi-a2-reseptori,vasta-aineet |  |  | 114 | 83 | 72% | name | 100 |  |  | N[86] | BELOW 88% |  |  | Serum |  | Phospholipase A2 receptor Ab [Units/volume] in Serum |
| 3562 | s-francisellatularensis,vasta-aineet |  |  | 153 | 135 | 100% | name | 100 |  |  | N[20] | BELOW 25% |  |  | Serum |  | Francisella tularensis Ab in Serum |
| 3563 | s-frtuab | titre | titre | 135 | 111 | 11% | name+unit+values | 20 | [0, 40, 80, 160, 160, 320, 320, 640, 640] | AM[0,20] | A[56] |  |  | -Francisella tularensis, vasta-aineet | Serum |  | Francisella tularensis Ab [Titer] in Serum |
| 3564 | s-frtuab |  |  | 1104 | 942 | 89% | name | 98.1 |  | AF[0,40] AM[0,20] | N[63];A[8] | NEG 3%, BELOW 80% |  | -Francisella tularensis, vasta-aineet | Serum |  | Francisella tularensis Ab [Titer] in Serum |
| 3565 | s-frtuabg |  |  | 202 | 175 | 95% | name | 100 |  |  | N[7] | POS 18%, NEG 58%, BELOW 16% | S -Francisella tularensis, IgG-vasta-aineet |  | Serum |  | Francisella tularensis IgG Ab in Serum |
| 3566 | s-frtuabm |  |  | 212 | 183 | 100% | name | 100 |  |  | N[9] | POS 5%, NEG 68%, BELOW 19% | S -Francisella tularensis, IgM-vasta-aineet |  | Serum |  | Francisella tularensis IgM Ab in Serum |
| 3567 | s-fusmone | u/ml | u/ml | 104 | 104 | 54% | name+unit+values | 0 | [0, 0, 0.01, 0.01, 0.01, 0.01, 0.01, 0.02, 0.04] |  | N[9] |  | S -Fusarium moniliforme (F. proliferatum, m9), IgE-vasta-aineet |  | Serum |  | Fusarium moniliforme IgE Ab [Units/volume] in Serum |
| 3568 | s-gabarab |  |  | 188 | 180 | 100% | name | 100 |  |  |  | NEG 72%, BELOW 20% | S -GABA-b-reseptori, vasta-aineet |  | Serum |  | GABA B receptor Ab [Presence] in Serum |
| 3569 | s-gliadiini,f98,vehnä,ige-vasta-aineet |  |  | 103 | 103 | 100% | name | 100 |  |  | N[103] | BELOW 78% |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 3570 | s-gliadiinipeptidit,deamidoidut,iga-vasta-aineet | u/ml | u/ml | 305 | 300 | 98% | name+unit+values | 0 | [0.3, 0.5, 0.6, 0.7, 0.8, 1, 1.2, 1.5, 2.4] | AF[0,7] AM[0,7] |  |  |  |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3571 | s-gliadiinipeptidit,deamidoidut,igg-vasta-aineet |  |  | 222 | 219 | 70% | name | 100 |  | AF[0,7] AM[0,7] | N[222] |  |  |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 3572 | s-glyrab |  |  | 108 | 105 | 100% | name | 100 |  |  |  | NEG 77% | S -Glysiinireseptori, vasta-aineet |  | Serum |  | Glycine receptor Ab [Presence] in Serum |
| 3573 | s-goodpab |  |  | 448 | 340 | 85% | name | 94.64 |  | AM[,7] | N[93] | BELOW 94% | S -Goodpasturen syndrooma, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 3574 | s-helicobakterpylori,iggvasta-aineet |  |  | 103 | 101 | 85% | name | 100 |  |  |  | BELOW 7% |  |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3575 | s-hepyabg | eiu | eiu | 215 | 210 | 1% | name+unit+values | 0 | [13.4, 13.8, 14.7, 15, 15.4, 16, 16.6, 17, 17] | AF[,30] AM[,30] | N[30] |  | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3576 | s-hepyabg | index | index | 1202 | 1087 | 5% | name+unit+values | 16.14 | [0.9, 1.05, 1.3, 1.6, 2.1, 2.8, 4.1, 5.3, 6.94] | AF[0,0.8] AM[0,0.8] | A[439];H[562] |  | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Ratio] in Serum |
| 3577 | s-hepyabg | u/ml | u/ml | 5761 | 5297 | 26% | name+unit+values | 0 | [0.1, 0.1, 0.7, 10, 11, 12.4, 17.6, 56, 168] | AF[,18] AM[,18] | N[1191];A[1435];H[861] |  | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3578 | s-hepyabg |  |  | 14646 | 13591 | 67% | name | 100 |  | AF[0,0.8] AM[0,0.8] MF[,10] | N[3456];A[134];H[45] | POS <1%, NEG 29%, ABOVE 2%, BELOW 66% | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3579 | s-magab |  |  | 270 | 229 | 86% | name | 100 |  | AF[,1000] | N[71];A[11] | NEG 10%, BELOW 83% | S -Myeliiniin assosioituva glykoproteiini, vasta-aineet |  | Serum |  | Myelin associated glycoprotein Ab [Units/volume] in Serum |
| 3580 | s-nglym5e | u/ml | u/ml | 344 | 306 | 68% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.02, 0.04, 0.1, 0.36, 1.77] |  | N[113];A[29];H[40] |  | S -Soijapapu, natiivi (nGly m 5, f431), IgE vasta-aineet |  | Serum |  | Soybean nGly m 5 IgE Ab [Units/volume] in Serum |
| 3581 | s-nglym5e |  |  | 159 | 158 | 32% | name | 72.33 |  |  | N[35] | BELOW 65% | S -Soijapapu, natiivi (nGly m 5, f431), IgE vasta-aineet |  | Serum |  | Soybean nGly m 5 IgE Ab [Units/volume] in Serum |
| 3582 | s-nglym6e | u/ml | u/ml | 352 | 315 | 70% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.02, 0.05, 0.13, 0.34, 1.9] |  | N[109];A[27];H[41] |  | S -Soijapapu, natiivi (nGly m 6, f432), IgE vasta-aineet |  | Serum |  | Soybean nGly m 6 IgE Ab [Units/volume] in Serum |
| 3583 | s-nglym6e |  |  | 151 | 150 | 30% | name | 73.51 |  |  | N[35] | BELOW 66% | S -Soijapapu, natiivi (nGly m 6, f432), IgE vasta-aineet |  | Serum |  | Soybean nGly m 6 IgE Ab [Units/volume] in Serum |
| 3584 | s-nkaseie | u/ml | u/ml | 206 | 157 | 64% | name+unit+values | 0.49 | [0.01, 0.02, 0.05, 0.15, 0.23, 0.49, 0.78, 3.92, 21] |  | N[103];A[8];H[80] |  | S -Kaseiini, natiivi (f78, nBos d 8), IgE vasta-aineet |  | Serum |  | Casein IgE Ab [Units/volume] in Serum |
| 3585 | s-nkaseie |  |  | 115 | 114 | 36% | name | 100 |  |  | N[108] | BELOW 73% | S -Kaseiini, natiivi (f78, nBos d 8), IgE vasta-aineet |  | Serum |  | Casein IgE Ab [Units/volume] in Serum |
| 3586 | s-nmdarab |  |  | 409 | 374 | 100% | name | 100 |  | AF[,10] | N[21] | NEG 72%, BELOW 18% | S -NMDA-reseptori (NR1), vasta-aineet |  | Serum |  | NMDA receptor Ab [Presence] in Serum |
| 3587 | s-pla2rab | titre | titre | 459 | 55 | 20% | name+unit | 0 |  | AF[,10] AM[,10] | N[27];A[249];H[61] |  | S -Fosfolipaasi-A2-reseptori, vasta-aineet |  | Serum |  | Phospholipase A2 receptor Ab [Titer] in Serum |
| 3588 | s-pla2rab |  |  | 1852 | 1250 | 79% | name | 100 |  | AF[,10] AM[,10] | N[767];A[7] | BELOW 99% | S -Fosfolipaasi-A2-reseptori, vasta-aineet |  | Serum |  | Phospholipase A2 receptor Ab [Titer] in Serum |
| 3589 | s-rnapoab |  |  | 156 | 148 | 96% | name | 100 |  |  | N[111] | BELOW 91% | S -RNA-polymeraasi, vasta-aineet |  | Serum |  | RNA polymerase Ab [Units/volume] in Serum |
| 3590 | s-spnabnv |  |  | 401 | 219 | 100% | name | 100 |  |  | N[63] |  | S -Streptococcus pneumoniae, (2, 8, 10A, 11A, 12F, 15B, 17F, 20A ja 33F) IgG vasta-aineet |  | Serum |  | Streptococcus pneumoniae serotype IgG Ab panel - Serum |
| 3591 | s-stroab | od | od | 214 | 197 | 86% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.39] | AF[,0.5] | N[85];A[10] |  | S -Strongyloides stercoralis, vasta-aineet |  | Serum |  | Strongyloides stercoralis Ab [Units/volume] in Serum |
| 3592 | s-trab |  |  | 185 | 173 | 100% | name | 100 |  |  |  | NEG 94% | S -Tr (Purkinjensolu, Trotter), vasta-aineet |  | Serum |  | Purkinje cell Tr Ab [Presence] in Serum |
| 3593 | sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 593 | 557 | 71% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2.1] | AF[0.4,] AM[0.4,] | N[69];A[31] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3594 | sitrulliinipeptidi,vasta-aineet |  |  | 237 | 214 | 29% | name | 100 |  |  | A[31] | ABOVE 13%, BELOW 57% |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3595 | tsh-reseptori,vasta-aineet | iu/l | iu/l | 161 | 130 | 67% | name+unit+values | 0 | [1.6, 1.8, 2, 2.1, 2.3, 2.7, 3.2, 3.7, 4.7] |  | A[50] |  |  |  |  |  | Thyrotropin receptor Ab [Units/volume] in Serum |

