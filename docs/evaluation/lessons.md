<!-- # What We Learned from the Dev Error Analysis

On the development partition (`20,220` records, `25,707` true pairs, `51,349` blocked candidate pairs), the shipped pipeline (`lgbm-1178755e` + consistent UPGMA clustering across blocking passes `B1`–`B11`) achieves **pairwise F1 `0.9986`** (`0.9989` precision, `0.9983` recall), up from **`0.7328`** for exact name+DOB matching (`E0`) and **`0.9637`** for hand-tuned rules (`E1`). Only **28 false-positive pairs** and **43 false-negative pairs** remain (`docs/evaluation/error_analysis_dev.md`).

---

## 1. Which Record Pairs the System Gets Wrong

### False Positives (28 pairs): Lookalikes That Share Almost Everything
Every single false merge on `dev` comes from household lookalikes:
- **Twins (22 pairs):** Same family name, exact same date of birth, same address, and frequently the same gender and household phone. When one twin's given name undergoes a typo or phonetic shift, the records become nearly indistinguishable.
  - *Example 1 (`score 0.999`):* `ridhi bhat` vs. `radhah bhat` (`2025-08-19`, `F`, phone `9831271684`, `flat 177c srivastava marg, thrissur` vs. `fllat 177c srivastava marg, thrissur`). Both twins share DOB, sex, phone, and address, so the phonetic similarity of `ridhi` and `radhah` pushes the pair to `0.999`.
  - *Example 2 (`score 0.998` / `0.985`):* `stacie dawson` vs. `stacey daswon` (`2022-05-12`, `F`, `2530 thomas crossing, mcculloughberg`, missing member number), and `stacey dawson` (`2022-12-05`, `dob_swap_dm`) vs. `stacie dawson` (`2022-05-12`).
- **Parent / Child `Jr/Sr` with identical names (6 pairs):**
  - *Example 3 (`score 0.995`):* `mike K walker` / `mike walker` (`1981-01-28`, `M`) vs. `michael walker` (`1981-01-28`, `M`, different phones `9377389966` vs. `5749202715`, `old_address`). Nickname folding collapses `mike` and `michael` to the same canonical name, while missing middle initials on one side prevent a mismatch penalty.

### False Negatives (43 pairs): Sparse Records & Stacked Corruptions
Missed true pairs break down into three distinct causes:
1. **Scored below `t_link = 0.56` (21 pairs):** Usually `3`–`5` noise tags co-occurring on the same pair (e.g., initial-only given name + missing address + swapped DOB + old phone).
   - *Example 4 (`score 0.488`):* `anay dugar` (`2010-08-06`, `M`, `6994058646`, `h no 200 77 bhasin zila, akola`) vs. `a dugar` (`2010-06-08`, `M`, `6371909084`, `addr_missing`, `dob_swap_dm`, `initial_given`, `member_missing`, `old_phone`).
2. **Not proposed by blocking (17 pairs):** these are mostly sparse records. Across all `43` misses the most common noise tags are `phone_missing` (`37%` of the misses), `addr_missing` (`37%`), and `family_typo`, `initial_given` and `dob_missing` (`35%` each); `dob_missing` has the highest miss rate in that table (`1.74%` of the pairs carrying it are missed). A pair with no phone, no address or no date of birth gives the keyed blocking passes little to join on.
3. **Scored above threshold, then split by clustering (5 pairs):** the pair was proposed and scored, but the cluster it belongs to was cut apart.
   - *Example 5 (`score 0.890`):* `chandran roy` (`1969-09-17`, `M`, `9560138611`, `h no 160 2 dixit marg, gaya`) vs. `roy chandran` (`M` with missing DOB, phone, and address): a swapped-names pair with almost nothing else to compare, so it sits well above `t_link` yet ends up in different entities.
   - *Example 6 (`score 0.941`):* `c sexton` (`1988-07-17`, `M`, `3894657695`, `784 michele meadow`) vs. `chris sxeton` (`phone_missing`), where a third record (`chris sexton` with an old phone, `score 0.610`) probably lowered the component's average-linkage score inside the UPGMA refinement (we did not trace this one pair through the clustering step).

---

## 2. Root Cause: Data Limits vs. Model Limits

- **False positives are primarily a data-identifiability limit, with one model gap.** When twins share surname, exact DOB, gender, address, and a household phone (or missing member suffix), no field in the record reliably distinguishes them—these belong in the human review queue (`0.306`–`0.90`). However, `docs/evaluation/ablations.md` shows `consistent clustering` cuts FPs dramatically (lifting F1 from `0.9948` for plain connected components to `0.9986`). The remaining `jr_sr` merges happen when the model treats a shared address + same name as overriding differing phones or missing member suffixes.
- **False negatives are primarily a blocking-recall limit, plus multi-noise degradation.** Our robustness experiment (`docs/evaluation/robustness.md`) proves this directly: at `3x` noise, pairwise F1 drops from `0.9986` to `0.9875` because blocking recall drops from `99.8%` to `95.8%`, whereas retraining LightGBM on the `3x` noisy data changes F1 by less than `0.001`. Adding `B10` and `B11` recovered blocking recall from `93.2%` to `95.8%` on `3x` noise, confirming candidate generation—not classifier capacity—is the bottleneck.
- **Sparse-probe overconfidence (serving insight):** Online probes with only a name and sex (`John Smith`) originally scored `0.917` via `names_swap_sim` because all other features were `NaN`. Capping sparse probes (`limited_evidence` / `sparse_record`, see `docs/limitations.md`) prevents unsafe auto-links on the online path; the batch pipeline is unaffected (dev precision `0.9989`).

---

## 3. Three Changes We Would Try Next (In Order)

1. **Lookalike & household-conflict guardrails (fix `jr_sr` & twin FPs):**
   Add explicit conflict features distinguishing *shared household* from *same person*—e.g. a flag for `exact_dob + exact_surname + different_non_null_phone + different_given_jw < 0.85` (twin signature) and `same_name + different_member_suffix` (`HOSP`/`CLINIC` suffixes differ per household member even when `PHARM`/`CLAIMS` prefixes match). Route those to `review` instead of auto-merging.
2. **Targeted initial + swapped-DOB blocking rescue (recover the 17 missed pairs):**
   Add a narrow SQL pass for `(family_dm, birth_year)` relaxed by `given_initial = left(given_norm, 1)` + `postal` (or `birth_md` swapped), which targets `initial_given` + `dob_swap_dm` pairs like `anay dugar` vs. `a dugar` without blowing up candidate volume (`B1`–`B11` currently stay at `0.99975` reduction ratio).
3. **Train and calibrate on correlated/bursty real-world noise:**
   In real clinics and pharmacies, errors correlate across fields (one bad scan or clerk drops phone + address + typos DOB together), and isotonic calibration creates step-function score ties in `/v1/review/queue`. Modeling correlated field-corruption bursts and using smooth Platt/spline calibration (or raw-score secondary sorting everywhere) would improve queue ordering and real-world generalization. -->

   # What We Learned from the Dev Error Analysis

On the development partition (`20,220` records, `25,707` true pairs, `51,349` blocked candidate pairs), the shipped pipeline (`lgbm-1178755e` + consistent UPGMA clustering across blocking passes `B1`–`B11`) achieves **pairwise F1 `0.9986`** (`0.9989` precision, `0.9983` recall), up from **`0.7328`** for exact name+DOB matching (`E0`) and **`0.9637`** for hand-tuned rules (`E1`). Only **28 false-positive pairs** and **43 false-negative pairs** remain (`docs/evaluation/error_analysis_dev.md`).

---

## 1. Which Record Pairs the System Gets Wrong

### False Positives (28 pairs): Lookalikes That Share Almost Everything
Every single false merge on `dev` comes from household lookalikes:
- **Twins (22 pairs):** Same family name, exact same date of birth, same address, and frequently the same gender and household phone. When one twin's given name undergoes a typo or phonetic shift, the records become nearly indistinguishable.
  - *Example 1 (`score 0.999`):* `ridhi bhat` vs. `radhah bhat` (`2025-08-19`, `F`, phone `9831271684`, `flat 177c srivastava marg, thrissur` vs. `fllat 177c srivastava marg, thrissur`). Both records share DOB, sex, phone and address, and the given names differ by only a few letters (noise tag `given_phonetic`), so the model scores the pair `0.999`. We did not trace which features drove that score.
  - *Example 2 (`score 0.998` / `0.985`):* `stacie dawson` vs. `stacey daswon` (`2022-05-12`, `F`, `2530 thomas crossing, mcculloughberg`, missing member number), and `stacey dawson` (`2022-12-05`, `dob_swap_dm`) vs. `stacie dawson` (`2022-05-12`).
- **Parent / Child `Jr/Sr` with identical names (6 pairs):**
  - *Example 3 (`score 0.995`):* `mike K walker` / `mike walker` (`1981-01-28`, `M`) vs. `michael walker` (`1981-01-28`, `M`, different phones `9377389966` vs. `5749202715`, `old_address`). Two pairs scored `0.995` here (`mike K walker` vs. `michael walker`, and `mike walker` vs. `michael walker`). Nickname folding makes `mike` and `michael` the same canonical name, so the name evidence looks identical. We have not traced why the differing phones and addresses did not stop the merge.

### False Negatives (43 pairs): Sparse Records & Stacked Corruptions
Missed true pairs break down into three distinct causes:
1. **Scored below `t_link = 0.56` (21 pairs):** Usually `3`–`5` noise tags co-occurring on the same pair (e.g., initial-only given name + missing address + swapped DOB + old phone).
   - *Example 4 (`score 0.488`):* `anay dugar` (`2010-08-06`, `M`, `6994058646`, `h no 200 77 bhasin zila, akola`) vs. `a dugar` (`2010-06-08`, `M`, `6371909084`, `addr_missing`, `dob_swap_dm`, `initial_given`, `member_missing`, `old_phone`).
2. **Not proposed by blocking (17 pairs):** these are mostly sparse records. Across all `43` misses the most common noise tags are `phone_missing` (`37%` of the misses), `addr_missing` (`37%`), and `family_typo`, `initial_given` and `dob_missing` (`35%` each); `dob_missing` has the highest miss rate in that table (`1.74%` of the pairs carrying it are missed). A pair with no phone, no address or no date of birth gives the keyed blocking passes little to join on.
3. **Scored above threshold, then split by clustering (5 pairs):** the pair was proposed and scored, but the cluster it belongs to was cut apart.
   - *Example 5 (`score 0.890`):* `chandran roy` (`1969-09-17`, `M`, `9560138611`, `h no 160 2 dixit marg, gaya`) vs. `roy chandran` (`M` with missing DOB, phone, and address): a swapped-names pair with almost nothing else to compare, so it sits well above `t_link` yet ends up in different entities.
   - *Example 6 (`score 0.941`):* `c sexton` (`1988-07-17`, `M`, `3894657695`, `784 michele meadow`) vs. `chris sxeton` (`phone_missing`), where a third record (`chris sexton` with an old phone, `score 0.610`) probably lowered the component's average-linkage score inside the UPGMA refinement (we did not trace this one pair through the clustering step).

---

## 2. Root Cause: Data Limits vs. Model Limits

- **False positives are primarily a data-identifiability limit, with one model gap.** When twins share surname, exact DOB, gender, address, and a household phone (or missing member suffix), no field in the record reliably distinguishes them—these belong in the human review queue (`0.306`–`0.90`). However, `docs/evaluation/ablations.md` shows `consistent clustering` cuts FPs dramatically (lifting F1 from `0.9948` for plain connected components to `0.9986`). The remaining `jr_sr` merges happen when the model treats a shared address + same name as overriding differing phones or missing member suffixes.
- **False negatives are primarily a blocking-recall limit, plus multi-noise degradation.** Our robustness experiment (`docs/evaluation/robustness.md`) proves this directly: at `3x` noise, pairwise F1 drops from `0.9986` to `0.9875` because blocking recall drops from `99.8%` to `95.8%`, whereas retraining LightGBM on the `3x` noisy data changes F1 by less than `0.001`. Adding `B10` and `B11` recovered blocking recall from `93.2%` to `95.8%` on `3x` noise, confirming candidate generation—not classifier capacity—is the bottleneck.
- **Sparse-probe overconfidence (serving insight):** Online probes with only a name and sex (`John Smith`) originally scored `0.917` via `names_swap_sim` because all other features were `NaN`. Capping sparse probes (`limited_evidence` / `sparse_record`, see `docs/limitations.md`) prevents unsafe auto-links on the online path; the batch pipeline is unaffected (dev precision `0.9989`).

---

## 3. Three Changes We Would Try Next (In Order)

1. **Lookalike & household-conflict guardrails (fix `jr_sr` & twin FPs):**
   Add explicit conflict features distinguishing *shared household* from *same person*—e.g. a flag for `exact_dob + exact_surname + different_non_null_phone + different_given_jw < 0.85` (twin signature) and `same_name + different_member_suffix` (`HOSP`/`CLINIC` suffixes differ per household member even when `PHARM`/`CLAIMS` prefixes match). Route those to `review` instead of auto-merging.
2. **Targeted initial + swapped-DOB blocking rescue (recover the 17 missed pairs):**
   Add a narrow SQL pass for `(family_dm, birth_year)` relaxed by `given_initial = left(given_norm, 1)` + `postal` (or `birth_md` swapped), which targets `initial_given` + `dob_swap_dm` pairs like `anay dugar` vs. `a dugar` without blowing up candidate volume (`B1`–`B11` currently stay at `0.99975` reduction ratio).
3. **Train and calibrate on correlated/bursty real-world noise:**
   In real clinics and pharmacies, errors correlate across fields (one bad scan or clerk drops phone + address + typos DOB together), and isotonic calibration creates step-function score ties in `/v1/review/queue`. Modeling correlated field-corruption bursts and using smooth Platt/spline calibration (or raw-score secondary sorting everywhere) would improve queue ordering and real-world generalization.
