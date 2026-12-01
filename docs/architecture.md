# Project Architecture

## System Overview

The Geospatial Data Processing Engine follows a three-module architecture designed for granular separation of concerns, scalability, and maintainability. Each module has distinct responsibilities in the data processing pipeline.

## Core Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Main Orchestrator                        │
└─────────────────────┬───────────────────────────────────────┘
                      │
    ┌─────────────────┼─────────────────┐
    │                 │                 │
┌───▼────────────┐ ┌──▼──────────────┐ ┌▼─────────────────┐
│ Data Processing│ │ Indicator Engine│ │  Visualization   │
│    Module      │ │     Module      │ │     Module       │
└────────────────┘ └─────────────────┘ └──────────────────┘
         │                   │                   │
         ▼                   ▼                   ▼
┌────────────────┐ ┌─────────────────┐ ┌──────────────────┐
│ Analysis-Ready │ │ Indicator-       │ │ Interactive Maps │
│     Data       │ │ Enriched Data   │ │ & Visualizations │
└────────────────┘ └─────────────────┘ └──────────────────┘
```

## Module Responsibilities

### Data Processing Module
- **Purpose**: Transform raw geospatial and demographic data into analysis-ready format
- **Core Responsibilities**:
  - Raw data ingestion (shapefiles, CAT files, compressed archives)
  - Data validation and quality assurance
  - Coordinate system transformations (ETRS89/UTM Zone 30N)
  - Model application (node-based, dasymetric models)
  - Data structure standardization
  - Geometric operations and spatial joins

### Indicator Engine Module
- **Purpose**: Analytical core for composite indicator calculation
- **Core Responsibilities**:
  - Configurable rule-based indicator computation
  - Multi-criteria analysis algorithms
  - Statistical aggregation and weighting
  - Spatial autocorrelation analysis
  - Performance metrics calculation
  - Indicator validation and quality control

### Visualization Module
- **Purpose**: Interactive map generation and result presentation
- **Core Responsibilities**:
  - Interactive map rendering
  - Choropleth and thematic mapping
  - Statistical chart generation
  - Dashboard creation
  - Export capabilities (PNG, PDF, HTML)
  - User interface for result interpretation

## Data Flow Pipeline

```
Raw Madrid Data → Data Processing → Indicator Engine → Visualization → Interactive Output
      ↓               Module            Module           Module           ↓
┌─────────────┐  ┌──────────────┐  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐
│ Municipal   │  │ Analysis-    │  │ Composite   │  │ Interactive  │  │ Final       │
│ Boundaries  │→ │ Ready        │→ │ Indicators  │→ │ Maps &       │→ │ Dashboard   │
│ Population  │  │ Structured   │  │ Calculated  │  │ Charts       │  │ & Reports   │
│ Cadastral   │  │ Data         │  │ Data        │  │ Generated    │  │             │
└─────────────┘  └──────────────┘  └─────────────┘  └──────────────┘  └─────────────┘
```

## Granular Module Structure

```
src/
├── data_processing/
│   ├── __init__.py
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── shapefile_loader.py
│   │   ├── cat_file_parser.py
│   │   └── archive_extractor.py
│   ├── validation/
│   │   ├── __init__.py
│   │   ├── geometry_validator.py
│   │   ├── attribute_validator.py
│   │   └── quality_checker.py
│   ├── transformation/
│   │   ├── __init__.py
│   │   ├── crs_transformer.py
│   │   ├── spatial_joiner.py
│   │   └── data_standardizer.py
│   └── models/
│       ├── __init__.py
│       ├── node_based_model.py
│       ├── dasymetric_model.py
│       └── base_processing_model.py
├── indicator_engine/
│   ├── __init__.py
│   ├── calculators/
│   │   ├── __init__.py
│   │   ├── composite_calculator.py
│   │   ├── spatial_statistics.py
│   │   └── aggregation_engine.py
│   ├── rules/
│   │   ├── __init__.py
│   │   ├── rule_parser.py
│   │   ├── weight_manager.py
│   │   └── criteria_evaluator.py
│   └── validators/
│       ├── __init__.py
│       ├── indicator_validator.py
│       └── result_checker.py
├── visualization/
│   ├── __init__.py
│   ├── mapping/
│   │   ├── __init__.py
│   │   ├── choropleth_mapper.py
│   │   ├── interactive_map.py
│   │   └── basemap_provider.py
│   ├── charts/
│   │   ├── __init__.py
│   │   ├── statistical_plots.py
│   │   ├── comparison_charts.py
│   │   └── distribution_plots.py
│   ├── dashboard/
│   │   ├── __init__.py
│   │   ├── dashboard_builder.py
│   │   ├── widget_manager.py
│   │   └── layout_controller.py
│   └── export/
│       ├── __init__.py
│       ├── image_exporter.py
│       ├── report_generator.py
│       └── data_exporter.py
├── shared/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py
│   │   └── model_configs.py
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── logging_utils.py
│   │   ├── file_utils.py
│   │   └── validation_utils.py
│   └── exceptions/
│       ├── __init__.py
│       ├── processing_exceptions.py
│       ├── indicator_exceptions.py
│       └── visualization_exceptions.py
└── main.py
```

## Design Patterns

### Strategy Pattern
- **Data Processing Models**: Node-based and dasymetric models implement common interface
- **Indicator Calculators**: Multiple calculation strategies for different indicator types
- **Visualization Renderers**: Different mapping and charting strategies

### Factory Pattern
- **Model Factory**: Creates processing models based on configuration
- **Calculator Factory**: Instantiates appropriate indicator calculators
- **Visualizer Factory**: Creates visualization components based on data type

### Observer Pattern
- **Progress Tracking**: Real-time updates during data processing
- **Event-driven Updates**: Module communication through events
- **Logging System**: Decoupled monitoring across all modules

### Command Pattern
- **Processing Pipeline**: Each processing step as executable command
- **Undo/Redo Capability**: Reversible operations for data transformations
- **Batch Processing**: Queue multiple operations for execution

## Module Interfaces

### Data Processing Module Interface
```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List
import geopandas as gpd

class DataProcessingModule(ABC):
    """Abstract interface for data processing module."""
    
    @abstractmethod
    def ingest_data(self, data_sources: Dict[str, str]) -> Dict[str, gpd.GeoDataFrame]:
        """Ingest raw data from multiple sources."""
        pass
    
    @abstractmethod
    def validate_data(self, data: Dict[str, gpd.GeoDataFrame]) -> bool:
        """Validate ingested data quality and structure."""
        pass
    
    @abstractmethod
    def apply_model(self, data: Dict[str, gpd.GeoDataFrame], 
                   model_type: str) -> gpd.GeoDataFrame:
        """Apply selected processing model to data."""
        pass
    
    @abstractmethod
    def get_analysis_ready_data(self) -> gpd.GeoDataFrame:
        """Return processed, analysis-ready data."""
        pass
```

### Indicator Engine Module Interface
```python
class IndicatorEngineModule(ABC):
    """Abstract interface for indicator engine module."""
    
    @abstractmethod
    def configure_rules(self, rules_config: Dict[str, Any]) -> None:
        """Configure indicator calculation rules and weights."""
        pass
    
    @abstractmethod
    def calculate_indicators(self, data: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Calculate composite indicators based on configured rules."""
        pass
    
    @abstractmethod
    def validate_indicators(self, indicator_data: gpd.GeoDataFrame) -> bool:
        """Validate calculated indicators for quality and consistency."""
        pass
    
    @abstractmethod
    def get_indicator_metadata(self) -> Dict[str, Any]:
        """Return metadata about calculated indicators."""
        pass
```

### Visualization Module Interface
```python
class VisualizationModule(ABC):
    """Abstract interface for visualization module."""
    
    @abstractmethod
    def create_interactive_map(self, data: gpd.GeoDataFrame, 
                             config: Dict[str, Any]) -> Any:
        """Create interactive map visualization."""
        pass
    
    @abstractmethod
    def generate_charts(self, data: gpd.GeoDataFrame, 
                       chart_types: List[str]) -> Dict[str, Any]:
        """Generate statistical charts and plots."""
        pass
    
    @abstractmethod
    def build_dashboard(self, maps: Any, charts: Dict[str, Any]) -> Any:
        """Build complete dashboard with maps and charts."""
        pass
    
    @abstractmethod
    def export_results(self, dashboard: Any, 
                      export_formats: List[str]) -> Dict[str, str]:
        """Export visualization results in specified formats."""
        pass
```

## Inter-Module Communication

### Data Contracts
- **Standardized GeoDataFrame Schema**: Consistent column names and data types
- **Metadata Standards**: Common metadata format across modules
- **Error Handling Protocol**: Standardized exception handling and propagation

### Event System
```python
class ModuleEvent:
    """Standard event structure for inter-module communication."""
    def __init__(self, source_module: str, event_type: str, 
                 data: Any, timestamp: datetime):
        self.source_module = source_module
        self.event_type = event_type
        self.data = data
        self.timestamp = timestamp
```

### Configuration Management
- **Centralized Configuration**: Single source of truth for all module settings
- **Environment-specific Configs**: Development, testing, production configurations
- **Runtime Configuration Updates**: Dynamic parameter adjustment without restart

## Object-Oriented Data Model Integration

### Standardized Output Classes

All processing models output standardized class instances to ensure homogeneous data structure regardless of the model used.

#### Municipality Class (Parent)
```python
class Municipality:
    """Parent class representing a Madrid Community municipality."""
    identifier: str          # Unique municipality ID (e.g., "28079")
    name: str               # Official municipality name
    inhabitants: int        # Total population count
    land_surface: float     # Surface area in km²
    geographic_position: Geometry  # Boundary polygon
```

#### Node Class (Child)
```python
class Node:
    """Child class representing spatial nodes within municipalities."""
    municipality_id: str    # Foreign key to Municipality
    node_id: str           # Unique node identifier
    model_type: str        # Processing model used
    nucleus: Point         # Node center coordinates
    extension: Geometry    # Geographic zone represented
    area: float           # Area in km²
    population: int       # Population within node
    population_density: float  # People per km²
    terrain: str          # Land use classification
```

### Model Output Standardization

#### Processing Model Interface
```python
class ProcessingModelBase(ABC):
    """Base class ensuring standardized output from all models."""
    
    @abstractmethod
    def process_municipality(self, municipality: Municipality, 
                           raw_data: Dict[str, Any]) -> List[Node]:
        """Process municipality and return standardized Node instances."""
        pass
```

### Benefits of Standardized Output

1. **Model Comparison**: Direct comparison between node-based and dasymetric models
2. **Metrics Extraction**: Consistent performance evaluation across models
3. **Visualization Integration**: Seamless data flow to visualization module
4. **Quality Assessment**: Standardized quality metrics and validation

### SQL-like Relational Structure

```sql
-- Conceptual database schema
Municipality (1) → Node (n)

Municipality:
- identifier (PK)
- name, inhabitants, land_surface, geographic_position

Node:
- municipality_id (FK)
- node_id (PK)
- nucleus, extension, area, population, population_density, terrain
```
