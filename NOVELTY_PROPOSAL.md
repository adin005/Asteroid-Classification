==============================================================================
NOVELTY PROPOSAL
Hybrid GNN + XGBoost Ensemble for Potentially Hazardous Asteroid (PHA)
Classification, with Leakage-Aware Evaluation
==============================================================================
Student      : Nida Sakina (GitHub: adin005)
Course       : DevOps Lab (ML research project)
Repository   : https://github.com/adin005/Asteroid-Classification
Date         : 16 November 2026
Status       : PROPOSAL. The novelty is defined and the plan is below.
               Implementation of the novelty has NOT started yet (see 9).

------------------------------------------------------------------------------
1. BASE PAPER AND CURRENT STATUS
------------------------------------------------------------------------------
Base paper: B. B. J. Jacques, "Explainable Deep-Learning Based Potentially
Hazardous Asteroids Classification Using Graph Neural Networks,"
arXiv:2504.18605, 2025.

The paper models asteroids as graph nodes (orbital and physical features),
connects each asteroid to its k = 5 nearest neighbours, and classifies nodes
with 3 GCN layers followed by a GAT layer. It uses SMOTE to handle the 0.22%
hazardous rate on the NASA JPL dataset (958,524 records). Reported hazardous-
class results for GNN (SMOTE): precision 0.24, recall 0.78, F1 0.37.

Done so far:
  - Base-paper pipeline reproduced in asteroid_code.py (GNN with SMOTE,
    GNN original, MLP, GAT, Isolation Forest), plus Random Forest and XGBoost
    as extra reference models. Results are in results/metrics_summary.csv.
  - Flask REST API + Angular form, running locally (serves the Random Forest).
  - Code pushed to GitHub, CI (GitHub Actions) passing, Pages workflow added.

------------------------------------------------------------------------------
2. RESEARCH GAP
------------------------------------------------------------------------------
(a) The best GNN configuration in the base paper reaches high recall (0.78)
    but low precision (0.24): roughly three of every four flagged asteroids
    are false alarms. The paper's own discussion points to ensemble methods
    as a way to improve precision without losing recall.

(b) The paper's feature list includes moid and H, the two quantities that
    DEFINE a potentially hazardous asteroid (MOID <= 0.05 AU and H <= 22).
    Performance with these features partly reflects re-learning the labelling
    rule (label leakage). The paper does not evaluate without them.

------------------------------------------------------------------------------
3. PROPOSED NOVELTY
------------------------------------------------------------------------------
Primary contribution (new model):
  A hybrid GNN + XGBoost classifier for PHA detection. The trained GNN is
  used as a graph-aware feature extractor: the 64-d output of its GAT layer
  (the representation that already mixes an asteroid's features with those of
  its 5 nearest neighbours) is fed to an XGBoost classifier, which makes the
  final decision. XGBoost handles heterogeneous, skewed tabular features and
  class imbalance (scale_pos_weight) well, and the aim is to cut false
  positives while keeping recall near the GNN's 0.78.

Secondary contribution (evaluation):
  A leakage-aware study: every model (base GNN, hybrid, Random Forest,
  XGBoost) is also trained with moid and H removed, so that reported skill
  reflects learning from orbital geometry and physical properties rather than
  from the label definition.

Stretch (only if time allows):
  A second sub-problem, risk-tier prediction (e.g. low / medium / high by
  MOID and H bands), to also satisfy the "scale the problem" option.

------------------------------------------------------------------------------
4. RESEARCH QUESTIONS AND HYPOTHESES
------------------------------------------------------------------------------
RQ1. Does feeding GNN node embeddings to XGBoost improve precision and
     PR-AUC over the GNN alone at comparable recall?
     H1: at recall >= 0.75, hybrid precision > GNN (SMOTE) precision.
RQ2. Do graph embeddings add information beyond raw features?
     H2: hybrid PR-AUC > XGBoost on raw features alone.
RQ3. How much of the performance depends on moid and H?
     H3: all models degrade without them; the comparison of the hybrid vs.
     baselines is reported in both settings.
Hypotheses may be rejected. Negative results will be reported as such.

------------------------------------------------------------------------------
5. METHOD (WORKFLOW)
------------------------------------------------------------------------------
Step 1  Reuse the existing split, median imputer, scaler and kNN graph
        (k = 5, edge weight 1/(1+d)) from asteroid_code.py. Stratified
        80/20 train/test; 10% of train kept as validation.
Step 2  Train the base GNN (HazardGNN) exactly as in the reproduction.
Step 3  Add an embed() method to HazardGNN that returns the 64-d GAT output
        before the final linear layer. Extract embeddings for all nodes
        (train, validation, test) with the trained network in eval mode.
Step 4  Train XGBoost on the TRAIN-node embeddings, with early stopping on
        VALIDATION embeddings and scale_pos_weight for imbalance.
        Variants:
          V-A  embeddings only
          V-B  embeddings + original scaled features
          V-C  probability blend: weighted average of GNN probability and
               XGBoost-on-raw-features probability (weight chosen on val)
Step 5  Choose the decision threshold on the validation set (max F1), never
        on the test set. Report test metrics at 0.5 and at the tuned
        threshold.
Step 6  Repeat for 5 random seeds. Report mean +/- std.
Step 7  Repeat Steps 2-6 with moid and H removed
        (REMOVE_LABEL_DEFINING_FEATURES = True in the script).

Stacking-leakage safeguard: XGBoost is trained on embeddings of nodes that
the GNN was already fitted on, which can make those embeddings optimistic.
Mitigations: early stopping on held-out validation embeddings; compare
against a smaller sensitivity run using 5-fold out-of-fold embeddings.

Design choices to decide and document: whether synthetic SMOTE nodes are used
when training XGBoost (default: real training nodes only), and that the graph
is transductive (test node FEATURES take part in neighbour aggregation; their
labels never do).

------------------------------------------------------------------------------
6. EVALUATION PLAN
------------------------------------------------------------------------------
Primary metric : PR-AUC (hazardous class), appropriate for a 0.22% positive
                 rate. Accuracy is not informative here (about 99.8% for a
                 trivial classifier).
Also reported  : precision, recall, F1 (hazardous class), ROC-AUC,
                 confusion-matrix counts, per-seed std.
Comparisons    : GNN (SMOTE), GNN (Original), MLP, GAT, Random Forest,
                 XGBoost (raw features), hybrid V-A / V-B / V-C.
Significance   : bootstrap 95% confidence intervals on test PR-AUC and F1
                 (the test set has few hazardous nodes when using the
                 200,000-row subset, so intervals matter).
Scale          : 200,000-row stratified subset by default; full 958,524-row
                 run if hardware permits.
Interpretation : permutation importance on the hybrid (as in the base
                 paper), compared with the GNN's.

------------------------------------------------------------------------------
7. LITERATURE REVIEW (supports the novelty)
------------------------------------------------------------------------------
Hybrid of GNN representations and gradient boosting:
  - [2] XGNN (Appl. Sci. 2024) jointly trains XGBoost and a GNN for node
    prediction on heterogeneous tabular data and reports gains over either
    alone. Supports using boosting's strengths on tabular features together
    with graph structure.
  - [3] Vatter et al. (2024) use the graph representation obtained by a GNN
    as input to an XGBoost model for classical planner selection. They report
    that the combination performs much better than XGBoost alone and is
    similar to the GNN-only results, and that XGBoost can train on CPU.
    This is the closest precedent for the "embeddings -> XGBoost" design.

Ensembles for class-imbalanced graph node classification:
  - [4] Liang et al. (Appl. Sci. 2025) propose an ensemble GNN framework for
    imbalanced node classification, with gains in accuracy, AUC and Macro-F1.
  - [5] Shi et al. (Front. Neurorobot. 2021) Boosting-GNN combines AdaBoost
    with GNN base classifiers on imbalanced data.
  These motivate ensembling as the response to imbalance, which the base
  paper [1] names as future work.

Positioning: [2]-[5] are in other domains (text, planning, benchmark graph
datasets). To our knowledge, no prior work applies a GNN-embedding + XGBoost
hybrid to potentially hazardous asteroid classification. This claim must be
re-checked with a fresh literature search before submission.

------------------------------------------------------------------------------
8. EXPECTED OUTCOMES AND RISKS
------------------------------------------------------------------------------
Expected   : fewer false positives than the GNN at similar recall (H1), or a
             documented explanation if not. A leakage-aware comparison that
             the base paper lacks.
Risks      : (1) hybrid gains may be small or absent; Random Forest/XGBoost
             may already match the GNN when moid/H are present, because those
             features define the label. (2) Small number of positives in the
             subset makes metrics noisy. (3) Stacking optimism, handled in 5.
Mitigation : multiple seeds, bootstrap CIs, validation-only threshold tuning,
             and reporting negative results honestly.

------------------------------------------------------------------------------
9. WORK PLAN AND STATUS
------------------------------------------------------------------------------
Phase 0  Base-paper reproduction, API, frontend, GitHub, CI     DONE
Phase 1  Add embed(), extract embeddings, train XGBoost V-A      NOT STARTED
Phase 2  Variants V-B and V-C, threshold tuning, 5 seeds         NOT STARTED
Phase 3  Leakage-free runs, bootstrap CIs, importance plots      NOT STARTED
Phase 4  Optional: risk-tier sub-problem                         OPTIONAL
Phase 5  Manuscript draft, then journal submission               per course
         timeline (first draft weeks 11-12, submission week 13)

Deployment link: the web app currently serves the Random Forest, because a
GNN needs a neighbour graph and a single new asteroid has none. If the hybrid
wins, it can be served by attaching a new asteroid to its 5 nearest stored
training nodes, computing its embedding, then calling XGBoost. Otherwise the
app keeps the Random Forest and states why.

------------------------------------------------------------------------------
10. REFERENCES
------------------------------------------------------------------------------
[1] B. B. J. Jacques, "Explainable Deep-Learning Based Potentially Hazardous
    Asteroids Classification Using Graph Neural Networks," arXiv:2504.18605,
    25 Apr 2025. https://arxiv.org/abs/2504.18605
[2] "XGBoost-Enhanced Graph Neural Networks: A New Architecture for
    Heterogeneous Tabular Data," Applied Sciences, vol. 14, no. 13, art. 5826,
    2024. https://www.mdpi.com/2076-3417/14/13/5826
[3] J. Vatter, R. Mayer, H.-A. Jacobsen, H. Samulowitz, M. Katz, "Choosing a
    Classical Planner with Graph Neural Networks," arXiv:2402.04874, 2024.
    https://arxiv.org/abs/2402.04874
[4] Y. Liang et al., "Node Classification of Imbalanced Data Using Ensemble
    Graph Neural Networks," Applied Sciences, vol. 15, no. 19, art. 10440,
    2025. doi:10.3390/app151910440
[5] S. Shi, K. Qiao, S. Yang, L. Wang, J. Chen, B. Yan, "Boosting-GNN:
    Boosting Algorithm for Graph Networks on Imbalanced Node Classification,"
    Frontiers in Neurorobotics, vol. 15, art. 775688, 2021.
    doi:10.3389/fnbot.2021.775688

TO VERIFY BEFORE SUBMISSION: complete author lists for [2] and [4] (the
search results show affiliations and a first author only), and the base
paper's author name format.
==============================================================================
