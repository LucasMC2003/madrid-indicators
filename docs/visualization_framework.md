# Spatial Model Visualization Framework

## Overview

The Visualization Framework provides comprehensive capabilities for visualizing and comparing spatial population models on maps. It supports multiple visualization modes including individual model views, two-model comparisons, and multi-model grid layouts.

## Architecture

```
src/visualization/
├── __init__.py                     # Main module exports
├── visualization_orchestrator.py   # Central coordinator
├── core/                          # Core components
│   ├── __init__.py
│   ├── base_visualizer.py         # Abstract base class
│   ├── spatial_utils.py           # Spatial operations & Voronoi
│   └── style_config.py            # Styling & color schemes
└── visualizers/                   # Specialized visualizers
    ├── __init__.py
    ├── single_model.py            # Individual model visualization
    ├── comparison.py              # Two-model comparison
    └── multi_model_grid.py        # Multi-model grid layout
```

## Supported Model Types

- **CENTROID**: Point-based models with circular areas
- **KMEANS**: K-means clustering with Voronoi regions
- **SCHAC2**: SCHAC2 population nodes
- **DASYMETRIC**: Dasymetric population parcels

## Visualization Modes

### 1. Single Model Visualization

Displays individual models with:
- Node points (centroids/cluster centers)
- Associated areas (circles, Voronoi regions, parcels)
- Population-based coloring and sizing
- Municipality boundaries
- Optional node labels

```python
from visualization import VisualizationOrchestrator, ModelType

orchestrator = VisualizationOrchestrator("municipality_name")
orchestrator.load_model_data("Model Name", ModelType.SCHAC2, "data.csv")
orchestrator.create_single_model_visualization("Model Name")
```

### 2. Comparison Visualization

Compares two models with three modes:

#### Overlay Mode
- Transparent overlays with different colors
- Different node markers (circles vs triangles)
- Shared legend and boundaries

#### Side-by-Side Mode
- Two subplots with identical styling
- Easy visual comparison
- Shared color scales

#### Difference Mode
- Population difference analysis
- Diverging color scheme
- Statistical comparison

```python
orchestrator.create_comparison_visualization(
    "Model 1", "Model 2", 
    comparison_mode="overlay"
)
```

### 3. Multi-Model Grid

Displays all models in grid layout:
- Automatic grid sizing (2x2, 3x3, etc.)
- Shared color scales across models
- Model statistics overlay
- Comprehensive comparison view

```python
orchestrator.create_grid_visualization(
    model_names=["Model1", "Model2", "Model3"],
    shared_colorscale=True
)
```

## Key Features

### Voronoi Region Generation
Automatic generation of Voronoi diagrams for K-means models:
- Boundary clipping to municipality limits
- Spatial relationship preservation
- Error handling for edge cases

### Styling System
Consistent color schemes and styling:
- Model-specific color palettes
- Population-based sizing and coloring
- Configurable transparency levels
- Professional cartographic styling

### Shapefile Integration
Municipality boundary support:
- Automatic shapefile loading
- Coordinate system handling
- Boundary visualization and clipping

## Usage Examples

### Basic Single Model
```python
from visualization import VisualizationOrchestrator, ModelType

# Initialize
viz = VisualizationOrchestrator("alcorcon")

# Load model data
viz.load_model_data("SCHAC2", ModelType.SCHAC2, "schac2_data.csv")

# Create visualization
output_path = viz.create_single_model_visualization(
    "SCHAC2",
    show_nodes=True,
    show_areas=True,
    show_population=True
)
```

### Model Comparison
```python
# Load two models
viz.load_model_data("SCHAC2", ModelType.SCHAC2, "schac2.csv")
viz.load_model_data("K-means", ModelType.KMEANS, "kmeans.csv")

# Create overlay comparison
viz.create_comparison_visualization(
    "SCHAC2", "K-means",
    comparison_mode="overlay"
)

# Create side-by-side comparison
viz.create_comparison_visualization(
    "SCHAC2", "K-means", 
    comparison_mode="side_by_side"
)
```

### Comprehensive Suite
```python
# Load multiple models
models_config = {
    "SCHAC2": {"type": "schac2", "path": "schac2.csv"},
    "K-means": {"type": "kmeans", "path": "kmeans.csv"},
    "Dasymetric": {"type": "dasymetric", "path": "dasymetric.csv"}
}

viz.load_models_from_directory(models_config)

# Generate all visualization types
results = viz.create_comprehensive_visualization_suite()
```

## Configuration Options

### Visualization Parameters
- `show_nodes`: Display node points
- `show_areas`: Display model areas/regions
- `show_population`: Color by population values
- `show_labels`: Add node ID labels
- `population_column`: Column name for population data

### Styling Parameters
- `shared_colorscale`: Use consistent colors across models
- `grid_layout`: Custom grid dimensions (rows, cols)
- Model-specific color schemes and transparency

### Output Options
- PNG and PDF export formats
- High-resolution output (300 DPI)
- Configurable output directories
- Automatic filename generation

## Technical Requirements

### Dependencies
```python
matplotlib >= 3.5.0
pandas >= 1.3.0
geopandas >= 0.10.0
shapely >= 1.8.0
scipy >= 1.7.0
numpy >= 1.21.0
```

### Data Format Requirements

#### CSV Files
Required columns:
- `centroid_x`, `centroid_y`: Coordinate columns
- `population`: Population values (optional)
- `node_id`: Node identifiers (optional)

#### GeoJSON Files
- Standard GeoJSON format with geometry
- Population data in properties
- Coordinate reference system: EPSG:25830 (recommended)

### Performance Considerations

#### Dasymetric Models
- Automatic filtering for models with >1000 parcels
- Simplified visualization for complex geometries
- Memory-efficient processing

#### Large Datasets
- Chunked processing for large models
- Optimized geometry operations
- Progress logging for long operations

## Error Handling

### Data Validation
- Automatic coordinate system detection
- Missing data handling
- Geometry validation and repair

### Graceful Degradation
- Fallback to point visualization if areas fail
- Warning messages for missing features
- Continued processing despite individual failures

## Output Structure

```
visualization_outputs/
├── municipality_model_single_model.png
├── municipality_model_single_model.pdf
├── municipality_model1_vs_model2_overlay.png
├── municipality_model1_vs_model2_side_by_side.png
├── municipality_all_models_grid_comparison.png
└── municipality_visualization_suite_summary.json
```

## Integration with Existing Framework

### Data Loading
Compatible with existing model outputs:
- SCHAC2 unified results
- K-means clustering outputs
- Dasymetric model results
- Accessibility indicator results

### Coordinate Systems
- Automatic CRS handling
- UTM Zone 30N (EPSG:25830) default
- Transformation support for different projections

### Municipality Support
- Shapefile integration with existing data structure
- Support for Zona Sur unified regions
- Individual municipality processing

## Future Enhancements

### Interactive Visualizations
- Plotly/Bokeh integration for web-based maps
- Zoom and pan capabilities
- Dynamic filtering and selection

### Advanced Analytics
- Statistical overlay comparisons
- Spatial autocorrelation visualization
- Model performance metrics display

### Export Formats
- SVG vector export
- Interactive HTML maps
- GeoTIFF raster export for GIS integration

## Troubleshooting

### Common Issues

#### Missing Shapefiles
```python
# Manual boundary loading
viz.load_municipality_boundary("/path/to/shapefile.shp")
```

#### Coordinate System Problems
```python
# Specify CRS explicitly
viz.load_model_data("Model", ModelType.SCHAC2, "data.csv", crs="EPSG:25830")
```

#### Memory Issues with Large Models
```python
# Disable areas for complex models
viz.create_visualization("Model", show_areas=False, show_nodes=True)
```

### Debug Mode
Enable detailed logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Testing

Run the comprehensive test suite:
```bash
python test_visualization_framework.py
```

Tests include:
- Single model visualization
- Comparison modes
- Grid layouts
- Voronoi generation
- Error handling
- Performance benchmarks
