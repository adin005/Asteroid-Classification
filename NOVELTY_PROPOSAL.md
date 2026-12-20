# Novelty proposal (revised 20 Dec 2026)

**Student:** Nida Sakina (232040) · **Base paper:** Boukar, arXiv:2504.18605 (2025)

> The first proposal (16 Nov 2026: GNN embeddings → XGBoost) is in this file's Git history. It was
> replaced because embedding-plus-boosting hybrids already exist in other domains, so the idea wasn't
> specific to this dataset. The leakage-aware part of that proposal is kept as N4.

## Gap
The PHA label is a hard rule (MOID ≤ 0.05 AU and H ≤ 22) applied to *measured* quantities. Every ML paper
we found on the JPL SBDB data, the base paper included, treats the label as exact. None uses the per-object
orbit uncertainty columns (`sigma_e/q/i/om/w`) that ship with the dataset. Most also feed MOID and H to
the model, which leaks the label.

## Contribution
* **N1 · Orbit-Uncertainty Label Stability (OULS).** Our own vectorised MOID solver, validated against JPL,
  combined with Monte-Carlo resampling of each orbit from its catalogued σ and an H-uncertainty model,
  gives p_PHA, the probability that the label holds. Labels with 0.05 < p < 0.95 are *fragile*.
* **N2 · Soft-label training** on p_PHA.
* **N3 · Mondrian conformal triage:** HAZARDOUS / SAFE / FOLLOW-UP, with P(PHA called SAFE) ≤ α.
* **N4 · Leakage-aware evaluation** with and without MOID and H.

## Research questions and outcome
| RQ | Hypothesis | Result |
|---|---|---|
| How many labels are fragile? | A non-trivial share near the boundary | 1,880 objects; 17.5% of catalogued PHAs |
| Does the conformal bound hold? | Miss rate ≤ α | Yes, within seed noise, in all 8 configurations |
| Do soft labels align triage with physical uncertainty? | More fragile objects in FOLLOW-UP | 10% → 35% (α=0.01), 23% → 69% (α=0.05) |
| How much is leakage? | Large drop without MOID/H | PR-AUC 0.998 → 0.31 |

Implementation: `research/uncertainty_conformal.py` · results: `results/novelty/` · paper: `paper/`.

## Literature positioning
Base paper [Boukar 2025]; resampling study [Chandra 2025, arXiv:2508.15106]; XAI + anomaly detection
[Mondal et al. 2025, arXiv:2503.15901]; MOID uncertainty and "virtual PHAs" in celestial mechanics
[Gronchi, Tommei & Milani 2007]; catalogue H offsets [Pravec et al. 2012, Icarus 221]; conformal
prediction [Vovk et al. 2005; Angelopoulos & Bates 2021]; label noise [Frénay & Verleysen 2014].
Full references are in `paper/refs.bib`.
