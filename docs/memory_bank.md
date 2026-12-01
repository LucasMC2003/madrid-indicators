# Memory Bank - Geospatial Data Processing Engine

## Project Context

### Core Information
- **Project Type**: Final degree project (Applied Mathematics and Computation)
- **Language**: All code and documentation in English
- **Communication**: Spanish for discussions, English for all artifacts
- **Python Version**: 3.10 or higher
- **Coding Standards**: PEP 8, Google Style docstrings, type hints mandatory

### Project Objectives
- Create an engine for processing geographical and spatial data
- Transform raw geospatial data into processed data
- Implement various mathematical models for data transformation
- Test and validate models with acquired datasets

## Architecture Components

### Core Classes (as per rules)
- **GeoProcessor**: Main geographical data processing component
- **IndicatorEngine**: Spatial indicators calculation engine
- **Visualizer**: Data visualization and analysis component

### Design Principles
- Modular and object-oriented approach
- Single responsibility functions (max 50 lines)
- Avoid monolithic scripts
- Main script orchestrates module calls
- External dependencies in `requirements.txt`
- Use relative paths or environment variables

## Development Workflow

### Code Standards
- snake_case for variables and functions
- PascalCase for class names
- Google Style docstrings for all public methods
- Type hints for all function signatures
- Comments for complex logic

### Git Workflow
- Conventional Commits specification
- Example: "feat: Add multi-node clustering module"

## Data Processing Pipeline

### Input Data Types - Madrid Community
- **Municipal Boundaries**: muni2024 shapefile (polygon geometries)
- **Population Data**: Population counts and social security data per municipality
- **Cadastral Land Plots**: Detailed land usage shapefiles (~1GB compressed)
- **Cadastral Attributes**: 179 CAT files with property information

### Processing Models
- **Node-based Model**: Population clustering algorithms generating spatial nodes
- **Dasymetric Model**: Population distribution interpolation with grid-based nodes
- **Municipal Analysis Model**: Population density, area calculations
- **Cadastral Analysis Model**: Land usage classification, plot statistics
- **Spatial Relationship Model**: Proximity analysis, spatial autocorrelation
- **Data Integration Model**: Multi-dataset spatial joins and merging
- **Coordinate Transformation Model**: CRS standardization (ETRS89/WGS84)
- **Data Validation Model**: Geometry validation, attribute completeness

### Data Model Structure
- **Municipality Class**: Parent table with 179 Madrid municipalities (identifier, name, inhabitants, land_surface, geographic_position)
- **Node Class**: Child table with 1:n relationship (municipality_id, node_id, nucleus, extension, area, population, population_density, terrain)
- **Model Comparison Framework**: Standardized output enables direct model comparison and metrics extraction

### Output Data
- Municipal-level indicators (density, area, demographics)
- Cadastral statistics (land usage, plot distributions)
- Regional analysis (Madrid Community overview)
- Spatial relationship matrices
- Visualization outputs and analysis reports

## Implementation Progress

### Completed
- Project structure definition
- Documentation framework
- Development guidelines

### In Progress
- [Current tasks will be tracked here]

### Planned
- Model implementation
- Data pipeline creation
- Testing framework
- Validation procedures

## Notes and Decisions

### Technical Decisions
- Python as primary language for mathematical computation capabilities
- Modular architecture for maintainability and testing
- Emphasis on type safety and documentation
- Madrid Community as case study region
- Multi-scale analysis: plot → municipality → regional level
- ETRS89/UTM Zone 30N as standard CRS for Spanish data
- **Object-oriented data model**: SQL-like structure with Municipality (parent) and Node (child) classes
- **Standardized output format**: All models produce homogeneous data structure for comparison

### Project Management
- Todo list tracking for task management
- Memory bank for context preservation
- Incremental model implementation and testing

## Resources and References

### Key Libraries (Confirmed)
- **GeoPandas**: Primary library for geospatial data handling
- **Shapely**: Geometric operations and spatial analysis
- **NumPy/Pandas**: Data manipulation and statistical analysis
- **Matplotlib/Plotly**: Visualization and mapping
- **Fiona**: Shapefile and vector data I/O
- **Pyproj**: Coordinate system transformations
- **Gzip**: Handling compressed CAT files
- **Zipfile**: Multi-part archive extraction

### Documentation Standards
- Markdown for all documentation
- Clear API documentation
- Architecture diagrams when needed
- Code examples and usage patterns
