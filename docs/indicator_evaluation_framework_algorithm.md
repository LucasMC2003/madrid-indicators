# Indicator Evaluation Framework: Algorithmic Implementation

## Overview

This document details the step-by-step algorithmic procedure for the Indicator Evaluation Framework, which assesses the quality and reliability of spatial indicators derived from simplified population distribution models compared to high-resolution dasymetric surfaces.

---

## \subsubsection{Framework Implementation: A Step-by-Step Algorithmic Procedure}

The framework is structured into four sequential phases that systematically evaluate the internal statistical consistency of spatial indicators.

### \subsubsection*{Phase 1: High-Resolution Reference Indicator Generation}

This phase creates the "ground truth" indicator using the maximum-resolution dasymetric population surface.

**Input:** High-resolution dasymetric population grid where each cell $c$ has population $P_{\text{dasy}}(c)$ and coordinates $(x_c, y_c)$.

**Procedure:**
1. **Load Healthcare Facilities:** Import Points of Interest (POI) dataset containing healthcare service locations $\{s_1, s_2, ..., s_m\}$.

2. **Calculate Accessibility Indicator:** For each populated dasymetric cell $c$:
   - Compute distances $d_{c,s_i}$ from cell centroid to all healthcare facilities
   - Apply accessibility model (e.g., Two-Step Floating Catchment Area):
     $$A_{\text{dasy}}(c) = \sum_{j \in \{d_{cj} \leq d_0\}} \frac{S_j}{\sum_{k \in \{d_{kj} \leq d_0\}} P_k} \times G(d_{cj}, d_0)$$
   - Where $S_j$ is facility capacity, $P_k$ is population, and $G(d, d_0)$ is distance decay function

3. **Surface Interpolation:** 
   - Extract indicator values $A_{\text{dasy}}(c)$ at cell centroids
   - Apply spatial interpolation (Inverse Distance Weighting) to generate continuous surface:
     $$F_{\text{reference}}(x,y) = \frac{\sum_{i=1}^{n} w_i \cdot A_{\text{dasy}}(c_i)}{\sum_{i=1}^{n} w_i}$$
   - Where $w_i = \frac{1}{d_i^p}$ with $d_i$ = distance to point $i$ and power $p = 2$

**Output:** Continuous reference surface $F_{\text{reference}}(x,y)$ representing high-fidelity accessibility patterns.

---

### \subsubsection*{Phase 2: Simplified Model Indicator Generation}

This phase generates comparable indicators using simplified node-based population models.

**Input:** Node-based population model output with nodes $\{n_1, n_2, ..., n_k\}$, where each node $n_i$ has:
- Population $P_{\text{node}}(n_i)$
- Coordinates $(x_{n_i}, y_{n_i})$
- Associated spatial influence area (cluster polygon or Voronoi cell)

**Procedure:**
1. **Calculate Node Accessibility:** For each population node $n_i$:
   - Apply identical accessibility model as Phase 1:
     $$A_{\text{node}}(n_i) = \sum_{j \in \{d_{n_i,j} \leq d_0\}} \frac{S_j}{\sum_{k \in \{d_{n_k,j} \leq d_0\}} P_{\text{node}}(n_k)} \times G(d_{n_i,j}, d_0)$$

2. **Surface Generation:** 
   - Apply spatial interpolation to node indicator values
   - Generate continuous surface using same parameters as Phase 1:
     $$F_{\text{simplified}}(x,y) = \frac{\sum_{i=1}^{k} w_i \cdot A_{\text{node}}(n_i)}{\sum_{i=1}^{k} w_i}$$

**Output:** Continuous simplified surface $F_{\text{simplified}}(x,y)$ for comparison.

---

### \subsubsection*{Phase 3: Surface Normalization and Alignment}

Critical preprocessing step ensuring valid statistical comparison between surfaces.

**Procedure:**
1. **Spatial Alignment:**
   - Resample both surfaces to identical grid resolution (default: 100m)
   - Ensure matching spatial extent and coordinate reference system
   - Align pixel boundaries for cell-by-cell comparison

2. **Value Normalization:**
   - Apply Min-Max scaling to each surface independently:
     $$F'_{\text{norm}}(x,y) = \frac{F(x,y) - F_{\text{min}}}{F_{\text{max}} - F_{\text{min}}}$$
   - Transform all values to range [0,1] for comparable analysis

3. **Quality Validation:**
   - Verify complete spatial coverage (no null values)
   - Check statistical properties (mean, variance, distribution)
   - Log surface metadata for evaluation context

**Output:** Normalized, aligned surfaces $F'_{\text{reference}}(x,y)$ and $F'_{\text{simplified}}(x,y)$ ready for comparison.

---

### \subsubsection*{Phase 4: Internal Statistical Consistency Evaluation}

Comprehensive three-dimensional assessment of indicator quality loss.

#### **4.1 Accuracy Test (Magnitude Error Assessment)**
**Purpose:** Quantify average error magnitude between simplified and reference indicators.

**Metrics Calculation:**
- **Mean Absolute Error:** $\text{MAE} = \frac{1}{N} \sum_{i=1}^{N} |F'_{\text{simplified}}(i) - F'_{\text{reference}}(i)|$
- **Root Mean Square Error:** $\text{RMSE} = \sqrt{\frac{1}{N} \sum_{i=1}^{N} (F'_{\text{simplified}}(i) - F'_{\text{reference}}(i))^2}$
- **Mean Absolute Percentage Error:** $\text{MAPE} = \frac{100\%}{N} \sum_{i=1}^{N} \left|\frac{F'_{\text{simplified}}(i) - F'_{\text{reference}}(i)}{F'_{\text{reference}}(i)}\right|$
- **Coefficient of Determination:** $R^2 = 1 - \frac{\sum_{i=1}^{N}(F'_{\text{simplified}}(i) - F'_{\text{reference}}(i))^2}{\sum_{i=1}^{N}(F'_{\text{reference}}(i) - \bar{F'_{\text{reference}}})^2}$

#### **4.2 Ranking Stability Test (Ordinal Consistency Assessment)**
**Purpose:** Evaluate preservation of spatial priority ordering for decision-making.

**Procedure:**
1. **Rank Correlation Analysis:**
   - Calculate Spearman's rank correlation: $\rho = 1 - \frac{6\sum d_i^2}{N(N^2-1)}$
   - Where $d_i$ is rank difference between surfaces at location $i$

2. **Quartile Agreement Analysis:**
   - Identify top 25% accessibility areas in reference surface
   - Calculate percentage agreement with simplified surface rankings
   - Assess critical decision-making reliability

#### **4.3 Discriminatory Power Test (Distribution Differentiation Assessment)**
**Purpose:** Measure indicator's ability to distinguish between different spatial zones.

**Metrics Calculation:**
- **Coefficient of Variation:** $CV = \frac{\sigma}{\mu}$ (relative variability)
- **Gini Coefficient:** $G = \frac{2\sum_{i=1}^{N} i \cdot F'_{\text{sorted}}(i)}{N \sum_{i=1}^{N} F'_{\text{sorted}}(i)} - \frac{N+1}{N}$
- **Range Ratio:** $RR = \frac{F'_{\text{max}} - F'_{\text{min}}}{\bar{F'}}$
- **Percentile Spreads:** $P_{90} - P_{10}$ and $P_{75} - P_{25}$

#### **4.4 Weighted Overall Score Calculation**
**Integration Formula:**
$$\text{Overall Score} = w_a \cdot S_{\text{accuracy}} + w_r \cdot S_{\text{ranking}} + w_d \cdot S_{\text{discriminatory}}$$

Where:
- $w_a = 0.4$ (accuracy weight)
- $w_r = 0.4$ (ranking stability weight)  
- $w_d = 0.2$ (discriminatory power weight)
- Individual scores $S_i$ normalized to [0,1] scale

---

## \subsubsection{Methodological Strengths}

### **Comprehensive Multi-Dimensional Assessment**
The framework evaluates indicators across three complementary dimensions rather than relying on single metrics. This provides a holistic view of information loss, addressing different aspects critical for spatial decision-making:
- **Magnitude accuracy** for quantitative analysis
- **Ranking preservation** for prioritization tasks
- **Discriminatory capability** for territorial differentiation

### **Methodological Robustness Through Surface Comparison**
By transforming both reference and simplified indicators into continuous surfaces, the framework avoids direct point-to-point comparisons that would be invalidated by the Modifiable Areal Unit Problem (MAUP). The surface-based approach enables:
- **Scale-independent evaluation** through normalization
- **Spatially coherent comparison** via interpolation
- **Pattern-focused assessment** rather than absolute value matching

### **Standardized Evaluation Pipeline**
The framework provides a reproducible, automated workflow that:
- **Ensures methodological consistency** across different models and municipalities
- **Handles heterogeneous data formats** (grid-based vs. node-based models)
- **Maintains evaluation parameter transparency** for result interpretation

### **Decision-Making Relevance**
The evaluation dimensions directly correspond to real-world indicator usage:
- **Accuracy metrics** inform confidence in quantitative estimates
- **Ranking stability** validates prioritization reliability
- **Discriminatory power** ensures meaningful territorial distinctions

---

## \subsubsection{Limitations and Considerations}

### **Computational Requirements**
The framework's comprehensiveness requires significant computational resources:
- **Surface interpolation** for high-resolution grids (100m resolution)
- **Pixel-by-pixel comparison** across entire municipal areas
- **Multiple metric calculation** for each evaluation dimension
- **Processing time** scales with municipality size and grid resolution

### **Parameter Sensitivity**
Several framework parameters can influence evaluation outcomes:
- **Interpolation method selection** (IDW vs. Kriging vs. RBF)
- **Grid resolution choice** affecting surface detail level
- **Distance decay parameters** in accessibility calculations
- **Weighting scheme** for overall score calculation

Future implementations should include sensitivity analysis to quantify parameter impact on evaluation conclusions.

### **Reference Surface Quality Dependence**
The framework's validity critically depends on:
- **Dasymetric model accuracy** as the reference standard
- **Healthcare facility data completeness** and accuracy
- **Population data quality** and temporal consistency
- **Spatial data alignment** and coordinate system accuracy

Any systematic errors in reference data will propagate through the entire evaluation framework.

### **Scope Limitations**
The current implementation focuses exclusively on **Internal Statistical Consistency**. The framework does not address:
- **External validity** against real-world outcomes
- **Temporal stability** of indicator patterns
- **Cross-municipal transferability** of evaluation results
- **Uncertainty quantification** in indicator estimates

---

## \subsubsection{Implementation Architecture}

### **Core Components**
```python
# Main evaluation classes
InternalConsistencyEvaluator     # Coordinates three-test evaluation
AccuracyTest                     # Magnitude error assessment
RankingStabilityTest            # Ordinal consistency evaluation  
DiscriminatoryPowerTest         # Distribution analysis
IndicatorEvaluationOrchestrator # Complete workflow coordination
```

### **Workflow Integration**
```python
# Typical evaluation workflow
orchestrator = IndicatorEvaluationOrchestrator(
    raw_data_path="Raw-data",
    output_directory="evaluation_results"
)

result = orchestrator.evaluate_accessibility_indicator(
    municipality="zona_sur",
    node_model_type="schac2_unified", 
    indicator_type="standard_2sfca"
)
```

### **Output Products**
- **Quantitative metrics** (JSON format with all calculated statistics)
- **Comparative surfaces** (GeoTIFF rasters for spatial analysis)
- **Visualization plots** (metric summaries, distribution comparisons)
- **Evaluation summary** (interpretation guidelines and recommendations)

---

This algorithmic framework provides a systematic, reproducible approach for evaluating the quality of spatial indicators derived from simplified population models, enabling evidence-based decisions about model appropriateness for specific analytical applications.
