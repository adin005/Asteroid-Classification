# Dataset

**Source:** NASA/JPL Small-Body Database, via the Kaggle
[Asteroid Dataset](https://www.kaggle.com/datasets/sakhawat18/asteroid-dataset):
958,524 objects and 45 columns, about 456 MB. The full CSV is too large for GitHub (>100 MB),
so it isn't committed. Download it and pass `--data` to the scripts.

| File | Rows | What it is |
|---|---|---|
| `asteroids_sample.csv` | 23,289 | Every catalogued PHA, every *fragile* label, and a ~20k random background. Includes the computed novelty columns. |
| `catalog_seed.csv` | 500 | Seeds the PHP catalogue (fragile, stable PHA, near-Earth and main-belt objects). |
| `sample_inputs.csv` | 1 | The example hazardous asteroid used in tests. |
| `prepare_dataset.py` | | Cleaning steps and a PHA-rule consistency check. |

After cleaning: **932,337 objects, 2,066 PHAs (0.22%)**.
Cleaning drops rows with no `pha` flag, no `H` or no `moid`, and the 4 objects with `e >= 1`.

## Data dictionary (columns used)

| Column | Unit | Meaning |
|---|---|---|
| `id`, `full_name` | | SBDB identifier and designation |
| `neo`, `pha` | Y/N | Near-Earth object flag; Potentially Hazardous Asteroid flag (**the label**) |
| `class` | | Orbit class (APO, ATE, AMO, MBA, ...) |
| `H` | mag | Absolute magnitude (smaller means bigger). **Label-defining:** PHA needs H ≤ 22 |
| `diameter` | km | Diameter (missing for ~86%) |
| `albedo` | | Geometric albedo (missing for ~86%) |
| `e` | | Eccentricity |
| `a` | AU | Semi-major axis |
| `q` | AU | Perihelion distance = a(1 − e) |
| `i` | deg | Inclination |
| `om` | deg | Longitude of the ascending node Ω |
| `w` | deg | Argument of perihelion ω |
| `tp` | JD (TDB) | Time of perihelion passage |
| `moid` | AU | Earth minimum orbit intersection distance. **Label-defining:** PHA needs MOID ≤ 0.05 AU |
| `sigma_e, sigma_q, sigma_i, sigma_om, sigma_w` | as above | 1σ orbit-determination uncertainties. **Used by the novelty** |

### Columns added by this project (novelty)

| Column | Meaning |
|---|---|
| `moid_ours` | MOID recomputed with our vectorised solver (validation: median error 1.3e-4 AU against JPL) |
| `p_moid` | P(MOID ≤ 0.05 AU) under the object's catalogued orbit uncertainty (Monte-Carlo, 256 samples) |
| `p_pha` | P(label = PHA) under orbit uncertainty **and** σ_H = 0.3 mag |
| `fragile` | `0.05 < p_pha < 0.95`: the catalogue label could plausibly flip |

## Known data issues

* 56 rows disagree with the PHA rule when it is applied to the catalogue's own `moid`/`H`. All of them
  have H between 21.9 and 22.3, so the flag was set with an older H value
  (`results/novelty/catalog_rule_disagreements.csv`).
* No covariance between orbital elements is provided. The novelty samples elements independently
  (see paper, Limitations).
