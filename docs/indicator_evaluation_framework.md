# Indicator Evaluation Framework

## Overview

The Indicator Evaluation Framework provides a comprehensive system for evaluating the quality and reliability of spatial indicators derived from population distribution models. The framework focuses on **Internal Statistical Consistency**, measuring how much information and precision is lost when using simplified node-based models compared to high-resolution dasymetric surfaces.

## Framework Architecture

### Core Question
*"Does a simplified population model produce an indicator that is sufficiently accurate and stable to be useful for decision-making?"*

### Evaluation Axis: Internal Statistical Consistency

The framework evaluates indicators along three complementary dimensions:

#### 1. Accuracy Test (MAE, RMSE, MAPE, R²)
- **Purpose**: Measures the average magnitude error of the simplified indicator compared to the high-fidelity version
- **Metrics**:
  - **MAE (Mean Absolute Error)**: Average absolute difference between indicators
  - **RMSE (Root Mean Square Error)**: Penalizes larger errors more heavily
  - **MAPE (Mean Absolute Percentage Error)**: Relative error as percentage
  - **R² (Coefficient of Determination)**: Proportion of variance explained
- **Interpretation**: Low error means the node model represents the average indicator value well

#### 2. Ranking Stability Test (Spearman's Rank Correlation)
- **Purpose**: Measures whether the simplified indicator correctly orders areas from best to worst
- **Metrics**:
  - **Spearman's ρ**: Rank correlation coefficient
  - **Kendall's τ**: Alternative rank correlation measure
  - **Ranking Agreement %**: Percentage of pairwise ranking agreements
  - **Top Quartile Agreement**: Agreement in identifying top 25% areas
- **Interpretation**: High correlation indicates reliability for prioritizing areas

#### 3. Discriminatory Power Test (Distribution Analysis)
- **Purpose**: Measures whether the indicator effectively differentiates between zones
- **Metrics**:
  - **Coefficient of Variation (CV)**: Standard deviation relative to mean
  - **Gini Coefficient**: Inequality measure
  - **Range Ratio**: (max - min) / mean
  - **Percentile Spreads**: P90-P10, P75-P25 differences
- **Interpretation**: Good indicators have wide value distributions showing real territorial differences

## Module Structure

```
src/indicator_engine/indicator_evaluation/
├── __init__.py                    # Framework exports
├── internal_consistency.py       # Core evaluation classes
├── evaluation_orchestrator.py    # Main orchestrator
└── results_exporter.py          # Results export utilities
```

### Key Classes

#### `InternalConsistencyEvaluator`
Main evaluator coordinating all three test types:
```python
evaluator = InternalConsistencyEvaluator(
    accuracy_weight=0.4,
    ranking_weight=0.4,
    discriminatory_weight=0.2
)

result = evaluator.evaluate_complete(
    ground_truth_indicator=dasymetric_values,
    simplified_indicator=node_values
)
```

#### `IndicatorEvaluationOrchestrator`
High-level orchestrator for complete indicator evaluation:
```python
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

#### `EvaluationResultsExporter`
Comprehensive results export in multiple formats:
```python
exporter = EvaluationResultsExporter(output_directory="results")
exported_files = exporter.export_complete_evaluation(evaluation_result)
```

## Usage Examples

### Basic Evaluation
```python
from indicator_engine.indicator_evaluation import InternalConsistencyEvaluator

# Initialize evaluator
evaluator = InternalConsistencyEvaluator()

# Run evaluation
result = evaluator.evaluate_complete(
    ground_truth_indicator=high_res_accessibility,
    simplified_indicator=node_accessibility
)

print(f"Overall Score: {result.overall_score:.4f}")
print(f"Accuracy R²: {result.accuracy.r_squared:.4f}")
print(f"Ranking Spearman ρ: {result.ranking_stability.spearman_correlation:.4f}")
```

### Complete Accessibility Evaluation
```python
from indicator_engine.indicator_evaluation import (
    IndicatorEvaluationOrchestrator,
    IndicatorEvaluationConfig
)

# Configure evaluation
config = IndicatorEvaluationConfig(
    grid_resolution=100.0,
    interpolation_method="idw",
    accuracy_weight=0.4,
    ranking_weight=0.4,
    discriminatory_weight=0.2
)

# Initialize orchestrator
orchestrator = IndicatorEvaluationOrchestrator(
    raw_data_path="Raw-data",
    output_directory="evaluation_results",
    config=config
)

# Evaluate accessibility indicator
result = orchestrator.evaluate_accessibility_indicator(
    municipality="zona_sur",
    node_model_type="schac2_unified",
    node_results_path="results_zona_sur",
    dasymetric_results_path="results_Alcorcón",
    indicator_type="standard_2sfca"
)

# Export results
exported_files = orchestrator.export_evaluation_results(result)
```

### Comparative Analysis
```python
# Evaluate multiple indicators
standard_result = orchestrator.evaluate_accessibility_indicator(
    indicator_type="standard_2sfca", ...
)

enhanced_result = orchestrator.evaluate_accessibility_indicator(
    indicator_type="enhanced_2sfca", ...
)

# Compare results
comparison_files = orchestrator.results_exporter.export_comparative_analysis(
    evaluation_results=[standard_result, enhanced_result],
    comparison_name="standard_vs_enhanced_2sfca"
)
```

## Output Files

### JSON Summary
Complete evaluation metrics and quality assessment:
```json
{
  "evaluation_summary": {
    "indicator_name": "standard_2sfca_accessibility",
    "municipality": "zona_sur",
    "model_type": "schac2_unified",
    "processing_time": 0.15
  },
  "internal_consistency": {
    "accuracy": {
      "mae": 0.001234,
      "rmse": 0.002456,
      "r_squared": 0.8567
    },
    "ranking_stability": {
      "spearman_correlation": 0.9123,
      "ranking_agreement_percentage": 87.5
    },
    "discriminatory_power": {
      "coefficient_of_variation": 0.4567,
      "gini_coefficient": 0.3456
    },
    "overall_score": 0.8234
  },
  "quality_assessment": {
    "overall_quality": "Good - The simplified indicator is reliable for most applications",
    "recommendations": [...]
  }
}
```

### Detailed CSV
Flattened metrics for analysis:
```csv
indicator_name,municipality,model_type,accuracy_mae,accuracy_rmse,accuracy_r_squared,ranking_spearman_correlation,discriminatory_coefficient_of_variation,overall_score
standard_2sfca_accessibility,zona_sur,schac2_unified,0.001234,0.002456,0.8567,0.9123,0.4567,0.8234
```

### Visualizations
- **Metrics Overview Plot**: Comprehensive dashboard with all metrics
- **Radar Chart**: Component scores visualization
- **Comparison Plots**: Multi-indicator comparative analysis

## Quality Assessment

### Overall Score Interpretation
- **≥ 0.8**: Excellent - High fidelity to ground truth
- **≥ 0.6**: Good - Reliable for most applications  
- **≥ 0.4**: Fair - Moderate reliability
- **< 0.4**: Poor - May not be suitable for decision-making

### Component Guidelines
- **Accuracy R² ≥ 0.8**: High accuracy
- **Ranking Spearman ρ ≥ 0.8**: Excellent ranking stability
- **Discriminatory CV 0.3-0.7**: Good differentiation capability

## Integration with Existing Systems

The framework integrates seamlessly with existing indicator calculation systems:

- **Accessibility Indicators**: Standard and Enhanced 2SFCA
- **Proximity Indicators**: k-NN based proximity measures
- **Population Models**: Dasymetric, SCHAC2, K-means clustering
- **Export Systems**: JSON, CSV, GeoJSON formats

## Testing

Run the comprehensive test suite:
```bash
python test_indicator_evaluation_framework.py
```

The test includes:
1. Individual component testing with synthetic data
2. Full accessibility indicator evaluation
3. Comparative analysis between indicators
4. Results export verification

## External Validity

While this framework focuses on Internal Statistical Consistency, External Validity evaluation (correlation with real-world phenomena) should be conducted separately using external data sources such as:

- Health outcome statistics
- Service utilization rates
- Demographic indicators
- Socioeconomic measures

## Technical Requirements

- **Python 3.7+**
- **Dependencies**: numpy, pandas, scipy, scikit-learn, matplotlib, seaborn
- **Data Requirements**: Population models and indicator calculation results
- **Memory**: Scales with grid resolution and dataset size
- **Processing**: Sub-second evaluation for typical municipal datasets

## Future Enhancements

Potential framework extensions:
- Additional interpolation methods (Kriging, RBF)
- Temporal consistency evaluation
- Multi-scale analysis capabilities
- Integration with external validation data sources
- Advanced visualization options
