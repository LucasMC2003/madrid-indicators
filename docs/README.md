# Geospatial Data Processing Engine - Madrid Community Analysis

## Project Overview

This is a final degree project for Applied Mathematics and Computation that focuses on creating an engine to process geographical and spatial data from the Madrid Community (Comunidad de Madrid). The engine transforms raw geospatial data into processed data through various mathematical and computational models, analyzing municipal boundaries, population distribution, and cadastral land usage patterns.

## Project Structure

```
Engine/
├── docs/                    # Documentation and memory bank
├── src/                     # Three-module architecture
│   ├── data_processing/    # Data Processing Module
│   ├── indicator_engine/   # Indicator Engine Module
│   ├── visualization/      # Visualization Module
│   ├── shared/            # Shared utilities and config
│   └── main.py            # Main orchestrator
├── Raw-data/                # Madrid Community raw datasets
│   ├── muni2024/           # Municipal boundary shapefiles
│   ├── population/         # Population and demographic data
│   ├── 2025081200184626315_PETICION_DESCARGA_SHA/  # Cadastral plots
│   └── 28_R_17012025_CAT/  # Cadastral attributes (179 files)
├── data/                    # Processed data outputs
├── tests/                   # Unit and integration tests
├── config/                  # Configuration files
└── requirements.txt         # Python dependencies
```

## Three-Module Architecture

### Data Processing Module
- **Purpose**: Transform raw Madrid geospatial data into analysis-ready format
- **Components**: Data ingestion, validation, transformation, and model application
- **Models**: Node-based and dasymetric processing models

### Indicator Engine Module  
- **Purpose**: Calculate composite indicators using configurable rules
- **Components**: Rule-based calculators, spatial statistics, aggregation engines
- **Features**: Multi-criteria analysis and indicator validation

### Visualization Module
- **Purpose**: Generate interactive maps and dashboards for result presentation
- **Components**: Interactive mapping, statistical charts, dashboard builder
- **Outputs**: Interactive maps, statistical visualizations, exportable reports

## Madrid Community Datasets

- **Municipal Boundaries** (muni2024): Polygon geometries for all municipalities
- **Population Data**: Demographic information and social security statistics
- **Cadastral Land Plots** (~1GB): Detailed land usage geometries
- **Cadastral Attributes** (179 files): Property information per municipality

## Getting Started

1. Install dependencies: `pip install -r requirements.txt`
2. Configure the engine using files in `config/`
3. Run the main processing pipeline
4. View results and visualizations

## Documentation

- [Project Architecture](./architecture.md)
- [Data Models](./data_models.md)
- [Data Model Design](./data_model_design.md) - Object-oriented SQL-like structure
- [Data Inventory](./data_inventory.md) - Madrid Community datasets
- [API Reference](./api_reference.md)
- [Development Guidelines](./development_guidelines.md)
- [Memory Bank](./memory_bank.md)
