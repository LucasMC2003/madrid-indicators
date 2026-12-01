"""
Generic Shapefile Loader

Handles loading and basic processing of shapefiles for the Madrid Community
geospatial data processing engine.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Union, Any
import geopandas as gpd
import pandas as pd
from shapely.geometry.base import BaseGeometry

from ..models.municipality import Municipality


logger = logging.getLogger(__name__)


class ShapefileLoader:
    """Generic loader for shapefiles with validation and standardization."""
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        """Initialize the shapefile loader.
        
        Args:
            target_crs: Target coordinate reference system (default: ETRS89/UTM 30N)
        """
        self.target_crs = target_crs
        self.loaded_data: Dict[str, gpd.GeoDataFrame] = {}
        
    def load_shapefile(
        self, 
        shapefile_path: Union[str, Path],
        dataset_name: str,
        encoding: str = "utf-8"
    ) -> gpd.GeoDataFrame:
        """Load a shapefile and standardize its format.
        
        Args:
            shapefile_path: Path to the shapefile (.shp)
            dataset_name: Identifier for the dataset
            encoding: Character encoding for the shapefile
            
        Returns:
            Loaded and standardized GeoDataFrame
            
        Raises:
            FileNotFoundError: If shapefile doesn't exist
            ValueError: If shapefile is invalid or empty
        """
        shapefile_path = Path(shapefile_path)
        
        if not shapefile_path.exists():
            raise FileNotFoundError(f"Shapefile not found: {shapefile_path}")
            
        logger.info(f"Loading shapefile: {shapefile_path}")
        
        try:
            # Load shapefile
            gdf = gpd.read_file(shapefile_path, encoding=encoding)
            
            if gdf.empty:
                raise ValueError(f"Shapefile is empty: {shapefile_path}")
                
            # Standardize CRS
            if gdf.crs is None:
                logger.warning(f"No CRS found for {dataset_name}, assuming {self.target_crs}")
                gdf.set_crs(self.target_crs, inplace=True)
            elif gdf.crs.to_string() != self.target_crs:
                logger.info(f"Reprojecting {dataset_name} from {gdf.crs} to {self.target_crs}")
                gdf = gdf.to_crs(self.target_crs)
                
            # Store loaded data
            self.loaded_data[dataset_name] = gdf
            
            logger.info(f"Successfully loaded {len(gdf)} features from {dataset_name}")
            return gdf
            
        except Exception as e:
            logger.error(f"Error loading shapefile {shapefile_path}: {str(e)}")
            raise
            
    def load_municipal_boundaries(self, muni_path: Union[str, Path]) -> gpd.GeoDataFrame:
        """Load municipal boundary shapefile.
        
        Args:
            muni_path: Path to municipal boundaries directory or .shp file
            
        Returns:
            GeoDataFrame with municipal boundaries
        """
        muni_path = Path(muni_path)
        
        # Handle directory vs direct file path
        if muni_path.is_dir():
            shp_files = list(muni_path.glob("*.shp"))
            if not shp_files:
                raise FileNotFoundError(f"No .shp files found in {muni_path}")
            shapefile_path = shp_files[0]  # Take first .shp file
        else:
            shapefile_path = muni_path
            
        return self.load_shapefile(shapefile_path, "municipal_boundaries")
        
    def load_population_data(self, pop_path: Union[str, Path]) -> gpd.GeoDataFrame:
        """Load population data shapefile.
        
        Args:
            pop_path: Path to population data directory or .shp file
            
        Returns:
            GeoDataFrame with population data
        """
        pop_path = Path(pop_path)
        
        # Handle directory vs direct file path
        if pop_path.is_dir():
            shp_files = list(pop_path.glob("*.shp"))
            if not shp_files:
                raise FileNotFoundError(f"No .shp files found in {pop_path}")
            shapefile_path = shp_files[0]  # Take first .shp file
        else:
            shapefile_path = pop_path
            
        return self.load_shapefile(shapefile_path, "population_data")
        
    def create_municipalities_from_boundaries(
        self, 
        boundaries_gdf: gpd.GeoDataFrame,
        population_gdf: Optional[gpd.GeoDataFrame] = None
    ) -> List[Municipality]:
        """Create Municipality objects from boundary and population data.
        
        Args:
            boundaries_gdf: GeoDataFrame with municipal boundaries
            population_gdf: Optional GeoDataFrame with population data
            
        Returns:
            List of Municipality objects
        """
        municipalities = []
        
        for idx, row in boundaries_gdf.iterrows():
            # Extract basic information
            name = self._extract_municipality_name(row)
            identifier = self._extract_municipality_id(row)
            geometry = row.geometry
            
            # Calculate area in km²
            area_km2 = geometry.area / 1_000_000  # Convert m² to km²
            
            # Get population data if available
            population = 0
            if population_gdf is not None:
                population = self._get_municipality_population(identifier, population_gdf)
                
            # Create Municipality object
            municipality = Municipality(
                identifier=identifier,
                name=name,
                inhabitants=population,
                land_surface=area_km2,
                geographic_position=geometry,
                data_source="Madrid Community - Instituto de Estadística"
            )
            
            municipalities.append(municipality)
            
        logger.info(f"Created {len(municipalities)} Municipality objects")
        return municipalities
        
    def _extract_municipality_name(self, row: pd.Series) -> str:
        """Extract municipality name from shapefile row."""
        # Common column names for municipality names
        name_columns = ['NOMBRE', 'NAME', 'MUNICIPIO', 'MUNICIPALITY', 'NOM_MUN']
        
        for col in name_columns:
            if col in row.index and pd.notna(row[col]):
                return str(row[col]).strip()
                
        # Fallback to first string column
        for col in row.index:
            if isinstance(row[col], str) and row[col].strip():
                logger.warning(f"Using column '{col}' as municipality name")
                return row[col].strip()
                
        return f"Municipality_{row.name}"
        
    def _extract_municipality_id(self, row: pd.Series) -> str:
        """Extract municipality identifier from shapefile row."""
        # Common column names for municipality IDs
        id_columns = ['CODIGO', 'CODE', 'ID', 'CODMUN', 'COD_MUN', 'MUNICIPIO_ID']
        
        for col in id_columns:
            if col in row.index and pd.notna(row[col]):
                return str(row[col]).strip()
                
        # Fallback to index
        logger.warning(f"No municipality ID found, using row index: {row.name}")
        return str(row.name)
        
    def _get_municipality_population(
        self, 
        municipality_id: str, 
        population_gdf: gpd.GeoDataFrame
    ) -> int:
        """Get population for a municipality from population data."""
        # Try to match by ID or name
        pop_columns = ['POBLACION', 'POPULATION', 'HABITANTES', 'POP']
        
        # First try exact ID match
        id_match = population_gdf[
            population_gdf.astype(str).apply(
                lambda row: any(str(municipality_id) in str(val) for val in row), 
                axis=1
            )
        ]
        
        if not id_match.empty:
            for col in pop_columns:
                if col in id_match.columns:
                    pop_value = id_match.iloc[0][col]
                    if pd.notna(pop_value):
                        return int(pop_value)
                        
        return 0  # Default if no population found
        
    def get_loaded_datasets(self) -> List[str]:
        """Get list of loaded dataset names."""
        return list(self.loaded_data.keys())
        
    def get_dataset(self, dataset_name: str) -> Optional[gpd.GeoDataFrame]:
        """Get a loaded dataset by name."""
        return self.loaded_data.get(dataset_name)
        
    def clear_cache(self) -> None:
        """Clear all loaded data from memory."""
        self.loaded_data.clear()
        logger.info("Cleared shapefile loader cache")
