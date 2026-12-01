# Visualization Framework Integration

## Overview

The visualization framework has been fully integrated into the spatial model evaluation system, providing comprehensive 2D and 3D visualization capabilities for model comparison and analysis.

## Architecture

### Core Components

1. **EvaluationVisualizer** - Main visualization class
   - Creates 3D surface plots
   - Generates 2D heatmap comparisons
   - Produces metrics visualizations
   - Creates comprehensive analysis summaries

2. **VisualizationIntegrator** - Integration utility
   - Seamlessly integrates visualization capabilities with evaluation framework
   - Enables automatic visualization generation during evaluation

### Integration Points

The visualization framework integrates at multiple levels:

- **Module Level**: Added to `src/indicator_engine/evaluation/__init__.py`
- **Framework Level**: Integrated via `VisualizationIntegrator`
- **Workflow Level**: Automatic visualization generation in evaluation pipeline

## Theoretical Coherence

### Evaluation Framework Phases

The visualization framework aligns with the 5-phase evaluation methodology:

1. **Phase 0**: Data validation and preprocessing
2. **Phase 1**: Ground truth surface generation (proximity indicators)
3. **Phase 2**: Model surface generation (KDE-based)
4. **Phase 3**: Individual surface normalization
5. **Phase 4**: Metrics calculation and comparison

### Visualization Types

#### 3D Surface Visualization
- **Ground Truth (Original)**: Shows proximity patterns in meters
- **Ground Truth (Transformed)**: Shows accessibility patterns [0,1]
- **Model Surfaces**: Shows normalized model outputs [0,1]

#### 2D Heatmap Comparison
- **Original Surfaces**: Side-by-side comparison of ground truth and models
- **Difference Maps**: Absolute differences highlighting discrepancies
- **Model-to-Model**: Direct comparison between different models

#### Metrics Visualization
- **MAE**: Mean Absolute Error comparison
- **RMSE**: Root Mean Square Error comparison
- **SSIM**: Structural Similarity Index comparison
- **R²**: Coefficient of Determination comparison

### Normalization Strategy

**Individual Normalization**: Each surface is normalized independently using min-max scaling:
```
p_normalized = (p - p_min) / (p_max - p_min)
```

This preserves spatial patterns while enabling fair comparison across different value ranges.

### Ground Truth Transformation

**Accessibility Transformation**: Proximity is converted to accessibility:
```
accessibility = 1 - (proximity / max_proximity)
```

This ensures higher values represent better accessibility, consistent with model interpretations.

## Implementation Details

### File Structure
```
src/indicator_engine/evaluation/
├── visualization_framework.py    # Main visualization classes
├── __init__.py                  # Updated with visualization exports
└── ...                         # Other evaluation modules
```

### Key Methods

#### EvaluationVisualizer
- `create_comprehensive_evaluation_report()` - Main orchestrator
- `create_3d_surface_visualization()` - 3D surface plots
- `create_2d_comparison_visualization()` - 2D heatmaps
- `create_metrics_visualization()` - Metrics comparison
- `create_analysis_summary()` - JSON summary generation

#### VisualizationIntegrator
- `integrate_with_evaluation_framework()` - Framework integration

## Output Files

### Generated Visualizations
1. **3D Surfaces**: `{municipality}_3d_surfaces.png`
2. **2D Comparison**: `{municipality}_2d_comparison.png`
3. **Metrics Comparison**: `{municipality}_metrics_comparison.png`
4. **Analysis Summary**: `{municipality}_evaluation_summary.json`

### Summary Structure
```json
{
  "evaluation_summary": {
    "municipality": "...",
    "evaluation_date": "...",
    "normalization_method": "individual",
    "ground_truth_transformation": "accessibility = 1 - proximity",
    "best_performing_model": "..."
  },
  "model_performance": {
    "model_name": {
      "mae": 0.0,
      "rmse": 0.0,
      "ssim": 0.0,
      "r_squared": 0.0,
      "correlation": 0.0,
      "processing_time": 0.0
    }
  },
  "normalization_analysis": {
    "model_name": {
      "original_range": [min, max],
      "normalized_range": [0.0, 1.0],
      "method": "min_max"
    }
  },
  "evaluation_framework": {
    "phases": [...],
    "metrics_used": [...],
    "visualization_types": [...]
  }
}
```

## Validation Results

### Integration Test Results
✅ **Framework Integration**: All visualization components properly integrated  
✅ **Method Availability**: All required visualization methods implemented  
✅ **Theoretical Coherence**: Evaluation phases correctly documented  
✅ **Output Generation**: All visualization files successfully created  
✅ **Data Consistency**: Normalization and transformation methods validated  

### Test Coverage
- Component initialization and method availability
- Integration with evaluation framework
- Mock data visualization generation
- Output file creation and validation
- Theoretical framework alignment
- JSON summary structure validation

## Usage Examples

### Basic Integration
```python
from indicator_engine.evaluation import EvaluationVisualizer, VisualizationIntegrator

# Initialize visualizer
visualizer = EvaluationVisualizer(output_directory="results/")

# Create comprehensive report
output_files = visualizer.create_comprehensive_evaluation_report(
    ground_truth_surface=gt_surface,
    ground_truth_transformed=gt_transformed,
    model_surfaces={"kmeans": kmeans_surface, "schac2": schac2_surface},
    model_metrics=metrics_dict,
    normalization_results=norm_dict,
    bounds=spatial_bounds,
    municipality_name="Municipality"
)
```

### Framework Integration
```python
# Integrate with existing evaluation framework
framework = VisualizationIntegrator.integrate_with_evaluation_framework(
    evaluation_framework=my_framework,
    enable_visualizations=True,
    output_directory="visualizations/"
)

# Visualizations now automatically generated during evaluation
```

## Quality Assurance

### Validation Checks
1. **Component Existence**: All required methods and classes available
2. **Integration Success**: Framework integration working correctly
3. **Output Validation**: All expected files generated
4. **Theoretical Alignment**: Evaluation phases properly documented
5. **Data Consistency**: Normalization methods correctly applied

### Error Handling
- Graceful handling of missing data
- Proper error logging and reporting
- Fallback mechanisms for visualization failures
- Input validation for all parameters

## Performance Considerations

### Optimization Features
- Efficient matplotlib figure management
- Memory-conscious surface rendering
- Batch processing of multiple visualizations
- Automatic figure cleanup to prevent memory leaks

### Scalability
- Supports variable grid sizes
- Handles multiple model comparisons
- Configurable visualization parameters
- Extensible architecture for new visualization types

## Future Enhancements

### Potential Improvements
1. **Interactive Visualizations**: Web-based interactive plots
2. **Animation Support**: Time-series visualization capabilities
3. **Advanced Metrics**: Additional spatial analysis metrics
4. **Custom Styling**: Configurable color schemes and layouts
5. **Export Formats**: Support for additional output formats (SVG, PDF)

## Conclusion

The visualization framework is fully integrated and theoretically coherent with the evaluation methodology. All components have been validated through comprehensive testing, ensuring reliable visualization generation for spatial model comparison and analysis.
