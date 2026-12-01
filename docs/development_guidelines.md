# Development Guidelines

## Code Standards

### Python Style Guide
- **PEP 8 Compliance**: Strictly follow PEP 8 style guide
- **Line Length**: Maximum 88 characters (Black formatter standard)
- **Imports**: Organize imports in three groups (standard, third-party, local)
- **Naming Conventions**:
  - `snake_case` for variables and functions
  - `PascalCase` for class names
  - `UPPER_CASE` for constants

### Documentation Requirements
- **Docstrings**: Google Style format for all public methods
- **Type Hints**: Mandatory for all function signatures
- **Comments**: Explain complex logic and important assumptions
- **README**: Each module should have clear usage examples

### Example Code Structure
```python
from typing import List, Dict, Optional
import geopandas as gpd
import numpy as np

class GeoProcessor:
    """Main geographical data processing component.
    
    This class handles the core functionality for processing
    geographical and spatial data transformations.
    """
    
    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the GeoProcessor.
        
        Args:
            config: Configuration dictionary with processing parameters.
        """
        self._config = config
        self._logger = self._setup_logger()
    
    def process_data(self, 
                    input_data: gpd.GeoDataFrame, 
                    model_type: str) -> gpd.GeoDataFrame:
        """Process geographical data using specified model.
        
        Args:
            input_data: Input geographical data to process.
            model_type: Type of processing model to apply.
            
        Returns:
            Processed geographical data.
            
        Raises:
            ValueError: If model_type is not supported.
            ProcessingError: If data processing fails.
        """
        # Implementation here
        pass
```

## Project Structure Standards

### Directory Organization
```
Engine/
├── src/                     # Source code
│   ├── core/               # Core components
│   ├── models/             # Processing models
│   ├── utils/              # Utility functions
│   └── main.py             # Main orchestrator
├── tests/                  # Test suite
│   ├── unit/              # Unit tests
│   ├── integration/       # Integration tests
│   └── fixtures/          # Test data
├── data/                   # Data directory
│   ├── raw/               # Raw input data
│   ├── processed/         # Processed output data
│   └── samples/           # Sample datasets
├── config/                 # Configuration files
├── docs/                   # Documentation
└── requirements.txt        # Dependencies
```

### File Naming Conventions
- Python modules: `snake_case.py`
- Classes: `PascalCase`
- Configuration files: `snake_case.yaml` or `snake_case.json`
- Data files: descriptive names with timestamps when relevant

## Testing Standards

### Test Structure
```python
import pytest
from unittest.mock import Mock, patch
from src.core.geo_processor import GeoProcessor

class TestGeoProcessor:
    """Test suite for GeoProcessor class."""
    
    @pytest.fixture
    def sample_geodata(self):
        """Fixture providing sample geographical data."""
        # Return sample GeoDataFrame
        pass
    
    def test_process_data_valid_input(self, sample_geodata):
        """Test data processing with valid input."""
        processor = GeoProcessor(config={})
        result = processor.process_data(sample_geodata, "basic")
        
        assert result is not None
        assert len(result) > 0
    
    def test_process_data_invalid_model(self, sample_geodata):
        """Test data processing with invalid model type."""
        processor = GeoProcessor(config={})
        
        with pytest.raises(ValueError):
            processor.process_data(sample_geodata, "invalid_model")
```

### Test Coverage Requirements
- **Minimum Coverage**: 80% for all modules
- **Critical Components**: 95% coverage for core processing logic
- **Integration Tests**: End-to-end pipeline testing
- **Performance Tests**: Benchmark critical operations

## Git Workflow

### Commit Message Format
Follow Conventional Commits specification:
```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Commit Types
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, etc.)
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

### Examples
```
feat(geo-processor): Add coordinate transformation model
fix(indicator-engine): Resolve null value handling in statistics
docs(api): Update processing model documentation
test(integration): Add end-to-end pipeline tests
```

## Error Handling

### Exception Hierarchy
```python
class EngineError(Exception):
    """Base exception for the processing engine."""
    pass

class DataValidationError(EngineError):
    """Raised when input data validation fails."""
    pass

class ProcessingError(EngineError):
    """Raised when data processing fails."""
    pass

class ConfigurationError(EngineError):
    """Raised when configuration is invalid."""
    pass
```

### Error Handling Pattern
```python
def process_data(self, data: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Process geographical data with proper error handling."""
    try:
        # Validate input
        if not self._validate_input(data):
            raise DataValidationError("Invalid input data format")
        
        # Process data
        result = self._apply_transformations(data)
        
        # Validate output
        if not self._validate_output(result):
            raise ProcessingError("Processing produced invalid results")
        
        return result
        
    except Exception as e:
        self._logger.error(f"Processing failed: {str(e)}")
        raise ProcessingError(f"Data processing failed: {str(e)}") from e
```

## Performance Guidelines

### Optimization Principles
- **Vectorization**: Use NumPy/Pandas vectorized operations
- **Memory Management**: Process data in chunks for large datasets
- **Caching**: Cache expensive computations when appropriate
- **Profiling**: Regular performance profiling of critical paths

### Memory Management
```python
def process_large_dataset(self, data_path: str, chunk_size: int = 10000):
    """Process large datasets in chunks to manage memory."""
    for chunk in pd.read_csv(data_path, chunksize=chunk_size):
        processed_chunk = self._process_chunk(chunk)
        yield processed_chunk
```
