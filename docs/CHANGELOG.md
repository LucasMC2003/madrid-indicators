# Changelog of results

Changes that affect numbers reported in the thesis (June 2025). Each entry says what was wrong,
the evidence, the fix (commit) and which thesis results it affects. Results are **not regenerated
yet**; the "Status" column says what remains.

## Phase 2 — verification of thesis results (2026-12-01)

| # | Finding | Evidence | Fix | Thesis results affected | Status |
|---|---------|----------|-----|-------------------------|--------|
| 1 | Ground-truth proximity surface (metres) inverted *before* min-max normalization | `generate_carabana_visualizations.py:170` `1.0 - gt_surface_result.surface_array`; ground truth excluded from normalization | `proximity_to_accessibility()` (06240e3) | Table 6.1, Carabaña MAE 718 / RMSE 737 / SSIM 0 | fixed in library, Carabaña not rerun |
| 2 | Carabaña benchmark used 5 **invented POIs** clustered within ~100 m, not the Nomecalles pharmacies and schools | `generate_carabana_visualizations.py:82-100` `create_pois_carabana()` | none yet: rerun with `farmacias/` and `ceduca_t/` | Table 6.1 Carabaña, Fig. 6.10 | open |
| 3 | Alcobendas benchmark used **random uniform POIs** (8 pharmacies, 6 schools, `np.random.seed(42)`) | `evaluate_alcobendas_models_framework.py:27-60` `create_sample_poi_data()` | none yet: rerun with real POIs | Table 6.1 Alcobendas, Fig. 6.9 | open |
| 4 | Alcorcón used real POIs and the correct order (normalize, then invert); falls back to a 4 km circle if the municipal boundary fails to load | `evaluate_alcorcon_models.py:71-98, 216` | — | Table 6.1 Alcorcón: likely valid, to be confirmed on rerun | verify |
| 5 | Indicator benchmark "ground truth" is the simplified indicator itself plus multiplicative noise scaled by its mean, not the indicator computed on the dasymetric nodes | `test_zona_sur_indicators.py:60-84` `synthetic_values = base_values * (1 + noise * 0.5)` | none yet: compute both 2SFCA variants on dasymetric nodes and compare with SCHAC2 nodes (thesis §3.7.2) | Table 6.2 (R² = 1.0, Spearman = 1.0, overall score), Fig. 6.11 | open |
| 6 | Enhanced 2SFCA ignored ownership and hospital type: every facility had `facility_type="hospital"` and no ownership, so f_t = 1 and the general-hospital bonus never applied | `data_loader.py` `create_healthcare_facilities()` | ownership/type carried from `hospitales_capacidad.csv` (0898241) | Table 6.2, Fig. 6.11 (enhanced scores) | fixed, not rerun |
| 7 | Enhanced 2SFCA crashed when k = number of facilities | `np.argpartition(distances, k)` with k = n | stable argsort (0898241) | none reported (crash) | fixed |
| 8 | Dasymetric model lost population by truncating each parcel's share with `int()` | Carabaña 1,615 of 2,169 (conservation 0.74) in `carabana_dasymetric_summary.json` | `apportion()` largest-remainder rounding (8c3a100) | all dasymetric outputs and everything downstream (K-means, SCHAC2, Tables 6.1-6.2, Figs. 6.1-6.16); effect largest in rural municipalities | fixed, not rerun |
| 9 | Hospital capacity came from a hand-curated table of 5 hospitals whose bed counts do not match the official catalogue, and "José Germain" beds were attached to the wrong site | `hospitales_capacidad.csv` vs CNH 2025: Fuenlabrada 611/413, Severo Ochoa 436/386, Fundación Alcorcón 439/401, Quirónsalud Sur 236/81; Germain 134 belong to Aragón (CH2669), Luna (CH0060) has 41 | **Author decision 2026-12-01: use CNH 2025.** Capacity, ownership and type for 89 of 92 hospitals from CNH via `reference/hospital_cnh_crosswalk.csv`; curated table removed | Table 6.2, Fig. 6.11 (both 2SFCA variants) | fixed in stage 1, not rerun |
| 10 | K-means: per-axis `StandardScaler` (anisotropic distances), global RNG, unweighted WCSS, empty cluster reset to (0,0), stale convergence check | legacy `kmeans_clustering/` (inventory 2026-12-01) | `engine.models.kmeans`, one commit per fix (stage 2 S2); legacy result still pinned by `expected_legacy_*` | Carabaña (k = 7): max centroid shift 1,281.6 m, 223 of 1,615 people change cluster, ARI 0.746 vs legacy — almost all from the isotropic metric; Table 6.1 and K-means figures | fixed, not rerun |
| 11 | SCHAC2: O(n²) contiguity graph with dangling ids, density in /km² swamping the priority score, distance matrix rebuilt per merge, and a hidden 300 m centroid-distance filter (`max_search_distance`) that blocked merges of touching pre-clusters | legacy `schac2/` (inventory + S3 agent) | `engine.models.schac2`, one commit per fix (stage 2 S3). Fixes (a)-(c) change nothing on Carabaña; **author decision 2026-12-02: the filter is kept as `merge_max_distance`, default = `max_search_distance` (thesis implementation); `inf` gives the pure-contiguity variant of fix (d)** | Default: Carabaña nodes identical to the thesis. With `merge_max_distance = inf`: populations [129, 18, 1, 1460, 7] → [18, 6, 1, 1, 1589], max shift 54.3 m, ARI 0.585 | fixed, not rerun |
| 12 | K-means weighted silhouette scored a cluster with a single populated node as s = 1 (a(i) forced to 0), rewarding k values that isolate one outlier; Rousseeuw and scikit-learn define s = 0 | legacy `evaluation_metrics._calculate_silhouette_score` (`a_i = 0.0` for singletons); stage 2 review (S10): labels [0,0,0,1] scored 0.99 instead of 0.74 | `engine.models.kmeans._weighted_silhouette` (S10 commit) | k selection by silhouette. Re-run on the stage 1 tables of the six thesis municipalities: k unchanged (Carabaña 2, El Álamo 4, Alcorcón 2, Alcobendas 2, Fuenlabrada 3, Leganés 5); legacy Carabaña fixture: k = 7 unchanged | fixed, no change observed |

Verified correct (no change): standard 2SFCA matches a hand-computed example; Gaussian decay
W(d) = exp(-d²/2β²); MAE, RMSE and SSIM implementations; min-max normalization.

Notes:
- The enhanced 2SFCA labels its parameters in seconds (`max_catchment_threshold=3600`,
  `beta_decay_parameter=1800`) but the cost matrix is Euclidean distance in metres, so the
  catchment is 3.6 km and β = 1.8 km, not 60 and 30 minutes as stated in §4.4.
- Golden-master tests (`tests/integration/test_golden_master_carabana.py`) take the stored
  dasymetric CSV as input, so fix 8 does not change them; they will be re-baselined when the
  dasymetric output is regenerated.
- Ownership is now normalized to `public` / `private` / `mutual` (CNH functional dependency). The legacy
  enhanced 2SFCA keys its weights on `Público (SERMAS)` / `Privado`; the stage 2 port must map them.
- SCHAC2 divergences from the thesis found in S3, recorded but not changed (author decisions): density uses
  an assumed 0.01 km² cell instead of the parcel area; `top_n_priority_nodes`, `max_preclusters_per_landuse`,
  `min_population_threshold` and `random_state` have no effect; the land-use constraint applies only when
  building pre-clusters (merging only prefers same land use, 1.5 vs 0.8), so final clusters can mix uses;
  contiguity uses 100 m squares around parcel points, not parcel polygons.
- The legacy Carabaña dasymetric fixture has a duplicate fine `node_id` (`parcel_9866628VK7596N`, two
  zero-population rows); harmless for tests, but legacy outputs could not be written as `node_membership`.
