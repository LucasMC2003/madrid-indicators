# Data Inventory - Madrid Community Geospatial Data

## Overview

This project processes geospatial data from the Madrid Community (Comunidad de Madrid) to analyze municipal boundaries, population distribution, and cadastral land usage patterns.

## Data Sources

- **Primary Source**: Instituto de Estadística de la Comunidad de Madrid
- **Secondary Source**: Spanish Social Security System (Seguridad Social)
- **Last Update**: October 2024
- **Geographic Scope**: Madrid Community, Spain

## Dataset Structure

### 1. Municipal Boundaries (`Raw-data/muni2024/`)

**Purpose**: Polygon geometries defining municipal boundaries in Madrid Community

**Files**:
- `muni2024.shp` (3.3 MB) - Main shapefile with polygon geometries
- `muni2024.dbf` (23 KB) - Attribute table with municipal information
- `muni2024.shx` (1.5 KB) - Spatial index
- `muni2024.prj` (404 bytes) - Projection information
- `muni2024.cpg` (5 bytes) - Code page information

**Data Type**: Vector (Polygons)
**Coordinate System**: To be determined from .prj file
**Expected Attributes**: Municipality codes, names, administrative data

### 2. Population Data (`Raw-data/population/`)

**Purpose**: Population and demographic information per municipality

**Files**:
- `population.shp` (1.7 KB) - Population geometries
- `population.shx` (564 bytes) - Spatial index
- `segsoc.dbf` (64 KB) - Social security data attributes
- `segsoc.shx` (564 bytes) - Social security spatial index
- `segsoc.prj` (404 bytes) - Projection information
- `segsoc.cpg` (5 bytes) - Code page information
- `segsoc.qix` (1.3 KB) - Spatial index file
- `segsoc_fuenteynotas.txt` - Data source and legal information

**Data Type**: Vector (Points/Polygons) + Tabular
**Content**: Population counts, social security data per municipality
**Source Details**: Instituto Nacional de la Seguridad Social (INSS), Instituto Social de la Marina (ISM)

### 3. Cadastral Land Plots (`Raw-data/2025081200184626315_PETICION_DESCARGA_SHA/`)

**Purpose**: Detailed cadastral information with land usage classification

**Files**:
- `28_UA_17012025_SHP.zip` (7.9 MB) - Main cadastral shapefile
- `28_UA_17012025_SHP.z01` (314 MB) - Split archive part 1
- `28_UA_17012025_SHP.z02` (314 MB) - Split archive part 2  
- `28_UA_17012025_SHP.z03` (314 MB) - Split archive part 3

**Data Type**: Vector (Polygons)
**Total Size**: ~950 MB (compressed)
**Content**: Individual land plot geometries with usage classification
**Format**: Multi-part ZIP archive requiring extraction

### 4. Cadastral Attribute Data (`Raw-data/28_R_17012025_CAT/`)

**Purpose**: Detailed cadastral attributes for each municipality

**Files**: 179 compressed files in format `28XXXR_17012025.CAT.gz`
- Municipality codes range from 28001 to 28900
- File sizes vary from 7 KB to 1.1 MB per municipality
- Total compressed size: ~50 MB

**Data Type**: Tabular (CAT format)
**Content**: Cadastral reference numbers, land classifications, ownership data
**Coverage**: All municipalities in Madrid Community

## Data Processing Pipeline

### Stage 1: Data Extraction and Validation
1. **Extract compressed files** (cadastral shapefiles and CAT files)
2. **Validate file integrity** and format compatibility
3. **Check coordinate reference systems** consistency
4. **Inventory attribute schemas** across datasets

### Stage 2: Data Integration
1. **Spatial join** municipal boundaries with population data
2. **Link cadastral plots** to municipal boundaries
3. **Merge cadastral attributes** with geometric data
4. **Standardize coordinate systems** across all datasets

### Stage 3: Data Processing Models
1. **Municipal Analysis Model**: Population density, area calculations
2. **Cadastral Analysis Model**: Land usage classification, plot statistics
3. **Spatial Relationship Model**: Proximity analysis, spatial autocorrelation
4. **Aggregation Model**: Multi-level spatial aggregation (plot → municipality → region)

## Expected Processing Outputs

### Municipal Level Analysis
- Population density per municipality
- Total area and land usage distribution
- Municipal boundary statistics
- Demographic indicators

### Cadastral Level Analysis
- Land usage classification statistics
- Plot size distribution
- Ownership patterns
- Spatial clustering of land uses

### Regional Analysis
- Madrid Community overview statistics
- Inter-municipal relationships
- Regional spatial patterns
- Comparative analysis between municipalities

## Technical Considerations

### File Format Handling
- **Shapefiles**: Standard ESRI format, requires all component files
- **CAT files**: Spanish cadastral format, may require specific parsing
- **Compressed archives**: Multi-part ZIP extraction needed
- **Encoding**: Spanish characters, UTF-8/CP1252 encoding expected

### Coordinate Systems
- **Expected CRS**: ETRS89 / UTM Zone 30N (EPSG:25830) for Spain
- **Alternative**: WGS84 Geographic (EPSG:4326)
- **Processing CRS**: To be standardized across all datasets

### Data Volume Considerations
- **Large datasets**: Cadastral data ~1GB uncompressed
- **Memory management**: Process in chunks for large files
- **Storage**: Processed data will require significant disk space
- **Performance**: Spatial operations on detailed cadastral data will be computationally intensive

## Quality Assurance

### Data Validation Checks
- Geometry validity (no self-intersections, proper topology)
- Attribute completeness (missing values, data types)
- Spatial consistency (overlaps, gaps in coverage)
- Coordinate system accuracy

### Expected Data Issues
- Encoding problems with Spanish characters
- Coordinate system mismatches between datasets
- Missing or incomplete cadastral records
- Temporal consistency (different update dates)

## Legal and Usage Notes

**Source Attribution**: Instituto de Estadística de la Comunidad de Madrid
**Usage Rights**: Free consultation and copying for internal use, with source citation required
**Restrictions**: No commercial use without permission, no content manipulation
**Disclaimer**: Data provided for informational purposes only, no warranty of accuracy
