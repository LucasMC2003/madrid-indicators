# API Reference

## Core Components

### GeoProcessor

Main geographical data processing component.

```python
class GeoProcessor:
    """Core geographical data processing component."""
    
    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the GeoProcessor with configuration."""
        
    def load_data(self, source: str, format: str = "auto") -> gpd.GeoDataFrame:
        """Load geographical data from various sources.
        
        Args:
            source: Path to data source or connection string
            format: Data format (geojson, shapefile, csv, auto)
            
        Returns:
            Loaded geographical data
        """
        
    def transform_crs(self, data: gpd.GeoDataFrame, target_crs: str) -> gpd.GeoDataFrame:
        """Transform coordinate reference system.
        
        Args:
            data: Input geographical data
            target_crs: Target CRS (e.g., 'EPSG:4326')
            
        Returns:
            Data transformed to target CRS
        """
        
    def validate_geometry(self, data: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Validate and fix geometry issues.
        
        Args:
            data: Input geographical data
            
        Returns:
            Data with validated geometries
        """
```

### IndicatorEngine

Spatial indicators calculation engine.

```python
class IndicatorEngine:
    """Engine for calculating spatial indicators and statistics."""
    
    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the IndicatorEngine."""
        
    def calculate_area(self, data: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Calculate area for polygon geometries.
        
        Args:
            data: Input geographical data with polygon geometries
            
        Returns:
            Data with area calculations added
        """
        
    def calculate_distance_matrix(self, data: gpd.GeoDataFrame) -> np.ndarray:
        """Calculate distance matrix between all geometries.
        
        Args:
            data: Input geographical data
            
        Returns:
            Distance matrix as numpy array
        """
        
    def spatial_autocorrelation(self, data: gpd.GeoDataFrame, 
                              attribute: str) -> Dict[str, float]:
        """Calculate spatial autocorrelation statistics.
        
        Args:
            data: Input geographical data
            attribute: Attribute column for analysis
            
        Returns:
            Dictionary with Moran's I and other statistics
        """
```

### Visualizer

Data visualization and analysis component.

```python
class Visualizer:
    """Component for data visualization and analysis."""
    
    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the Visualizer."""
        
    def plot_map(self, data: gpd.GeoDataFrame, 
                 column: Optional[str] = None,
                 **kwargs) -> matplotlib.figure.Figure:
        """Create a map visualization.
        
        Args:
            data: Geographical data to plot
            column: Column to use for coloring
            **kwargs: Additional plotting parameters
            
        Returns:
            Matplotlib figure object
        """
        
    def plot_statistics(self, data: Dict[str, Any]) -> matplotlib.figure.Figure:
        """Create statistical plots.
        
        Args:
            data: Statistical data to plot
            
        Returns:
            Matplotlib figure object
        """
        
    def generate_report(self, analysis_results: Dict[str, Any]) -> str:
        """Generate analysis report.
        
        Args:
            analysis_results: Results from analysis operations
            
        Returns:
            HTML report as string
        """
```

## Processing Models

### BaseModel

Abstract base class for all processing models.

```python
from abc import ABC, abstractmethod

class BaseModel(ABC):
    """Abstract base class for all processing models."""
    
    @abstractmethod
    def process(self, input_data: Any) -> Any:
        """Main processing method.
        
        Args:
            input_data: Input data to process
            
        Returns:
            Processed data
        """
        
    @abstractmethod
    def validate(self, data: Any) -> bool:
        """Validate input/output data.
        
        Args:
            data: Data to validate
            
        Returns:
            True if data is valid, False otherwise
        """
        
    def get_parameters(self) -> Dict[str, Any]:
        """Get model parameters.
        
        Returns:
            Dictionary of current parameters
        """
        
    def set_parameters(self, params: Dict[str, Any]) -> None:
        """Set model parameters.
        
        Args:
            params: Dictionary of parameters to set
        """
```

## Utility Functions

### Data Validation

```python
def validate_geodataframe(data: gpd.GeoDataFrame) -> bool:
    """Validate GeoDataFrame structure and content.
    
    Args:
        data: GeoDataFrame to validate
        
    Returns:
        True if valid, False otherwise
    """

def validate_crs(crs: str) -> bool:
    """Validate coordinate reference system string.
    
    Args:
        crs: CRS string to validate
        
    Returns:
        True if valid CRS, False otherwise
    """
```

### Data Loading

```python
def load_from_file(filepath: str, **kwargs) -> gpd.GeoDataFrame:
    """Load geographical data from file.
    
    Args:
        filepath: Path to data file
        **kwargs: Additional parameters for data loading
        
    Returns:
        Loaded geographical data
    """

def save_to_file(data: gpd.GeoDataFrame, 
                filepath: str, 
                format: str = "geojson") -> None:
    """Save geographical data to file.
    
    Args:
        data: Geographical data to save
        filepath: Output file path
        format: Output format (geojson, shapefile, etc.)
    """
```

## Configuration

### Engine Configuration

```python
# Example configuration structure
config = {
    "geo_processor": {
        "default_crs": "EPSG:4326",
        "validation_enabled": True,
        "chunk_size": 10000
    },
    "indicator_engine": {
        "distance_method": "euclidean",
        "spatial_weights": "queen",
        "significance_level": 0.05
    },
    "visualizer": {
        "default_style": "modern",
        "figure_size": (12, 8),
        "dpi": 300
    }
}
```

## Error Handling

### Custom Exceptions

```python
class EngineError(Exception):
    """Base exception for the processing engine."""

class DataValidationError(EngineError):
    """Raised when input data validation fails."""

class ProcessingError(EngineError):
    """Raised when data processing fails."""

class ConfigurationError(EngineError):
    """Raised when configuration is invalid."""
```

## Usage Examples

### Basic Processing Pipeline

```python
from src.core import GeoProcessor, IndicatorEngine, Visualizer

# Initialize components
processor = GeoProcessor(config["geo_processor"])
engine = IndicatorEngine(config["indicator_engine"])
visualizer = Visualizer(config["visualizer"])

# Load and process data
data = processor.load_data("data/raw/sample.geojson")
data = processor.transform_crs(data, "EPSG:3857")
data = processor.validate_geometry(data)

# Calculate indicators
data = engine.calculate_area(data)
stats = engine.spatial_autocorrelation(data, "population")

# Visualize results
fig = visualizer.plot_map(data, column="area")
report = visualizer.generate_report({"statistics": stats})
```
