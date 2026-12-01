"""
Healthcare Data Loader Module

Loads and processes healthcare facility data (hospitals and health centers) 
and integrates capacity information for 2SFCA accessibility analysis.
"""

import logging
import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class HealthcareFacility:
    """Represents a healthcare facility with location and capacity information."""
    facility_id: str
    name: str
    municipality: str
    facility_type: str
    capacity: float
    geometry: any  # Point geometry
    coordinates: Tuple[float, float]  # UTM coordinates
    ownership_type: str = "default"  # e.g. "Público (SERMAS)", "Privado" (factor f_t, thesis §4.4)


class HealthcareDataLoader:
    """
    Loads and processes healthcare facility data for accessibility analysis.
    
    Handles:
    - Hospital shapefile data
    - Health center shapefile data  
    - Capacity data integration
    - Spatial filtering by municipality
    """
    
    def __init__(self, raw_data_path: str = "Raw-data"):
        """
        Initialize the healthcare data loader.
        
        Args:
            raw_data_path: Path to raw data directory
        """
        self.raw_data_path = Path(raw_data_path)
        self.logger = logging.getLogger(__name__)
        
        # Define data paths
        self.hospital_shapefile = self.raw_data_path / "hospital" / "hospital.shp"
        self.health_centers_shapefile = self.raw_data_path / "centrossalud" / "centrosalud.shp"
        self.capacity_data = self.raw_data_path / "hospitales_capacidad.csv"
        
        # Validate data paths
        self._validate_data_paths()
    
    def _validate_data_paths(self):
        """Validate that all required data files exist."""
        required_files = [
            self.hospital_shapefile,
            self.health_centers_shapefile,
            self.capacity_data
        ]
        
        for file_path in required_files:
            if not file_path.exists():
                raise FileNotFoundError(f"Required data file not found: {file_path}")
        
        self.logger.info("✅ All required healthcare data files found")
    
    def load_hospitals(self, municipalities: Optional[List[str]] = None) -> gpd.GeoDataFrame:
        """
        Load hospital data from shapefile.
        
        Args:
            municipalities: Optional list of municipalities to filter by
            
        Returns:
            GeoDataFrame with hospital locations and attributes
        """
        self.logger.info("Loading hospital data...")
        
        # Load hospital shapefile
        hospitals_gdf = gpd.read_file(self.hospital_shapefile)
        
        # Filter by municipalities if specified
        if municipalities:
            hospitals_gdf = hospitals_gdf[hospitals_gdf['MUNICIPIO'].isin(municipalities)]
            self.logger.info(f"Filtered hospitals for municipalities: {municipalities}")
        
        # Ensure CRS is EPSG:25830 (ETRS89 / UTM zone 30N)
        if hospitals_gdf.crs != 'EPSG:25830':
            hospitals_gdf = hospitals_gdf.to_crs('EPSG:25830')
        
        self.logger.info(f"✅ Loaded {len(hospitals_gdf)} hospitals")
        return hospitals_gdf
    
    def load_health_centers(self, municipalities: Optional[List[str]] = None) -> gpd.GeoDataFrame:
        """
        Load health center data from shapefile.
        
        Args:
            municipalities: Optional list of municipalities to filter by
            
        Returns:
            GeoDataFrame with health center locations and attributes
        """
        self.logger.info("Loading health center data...")
        
        # Load health centers shapefile
        centers_gdf = gpd.read_file(self.health_centers_shapefile)
        
        # Filter by municipalities if specified
        if municipalities:
            centers_gdf = centers_gdf[centers_gdf['MUNICIPIO'].isin(municipalities)]
            self.logger.info(f"Filtered health centers for municipalities: {municipalities}")
        
        # Ensure CRS is EPSG:25830 (ETRS89 / UTM zone 30N)
        if centers_gdf.crs != 'EPSG:25830':
            centers_gdf = centers_gdf.to_crs('EPSG:25830')
        
        self.logger.info(f"✅ Loaded {len(centers_gdf)} health centers")
        return centers_gdf
    
    def load_capacity_data(self) -> pd.DataFrame:
        """
        Load hospital capacity data from CSV.
        
        Returns:
            DataFrame with hospital capacity information
        """
        self.logger.info("Loading hospital capacity data...")
        
        capacity_df = pd.read_csv(self.capacity_data)
        
        # Clean and standardize column names
        capacity_df.columns = capacity_df.columns.str.strip()
        
        self.logger.info(f"✅ Loaded capacity data for {len(capacity_df)} hospitals")
        return capacity_df
    
    def integrate_hospital_capacity(self, 
                                  hospitals_gdf: gpd.GeoDataFrame,
                                  capacity_df: pd.DataFrame) -> gpd.GeoDataFrame:
        """
        Integrate capacity data with hospital spatial data.
        
        Args:
            hospitals_gdf: Hospital spatial data
            capacity_df: Hospital capacity data
            
        Returns:
            GeoDataFrame with integrated capacity information
        """
        self.logger.info("Integrating hospital capacity data...")
        
        # Create a mapping from hospital names to capacity
        capacity_mapping = {}
        
        for _, row in capacity_df.iterrows():
            hospital_name = row['Nombre_Hospital']
            municipality = row['Municipio']
            capacity = row['N_Camas']
            
            # Create a key that includes municipality for better matching
            key = f"{municipality}_{hospital_name}"
            capacity_mapping[key] = {
                'capacity': capacity,
                'titularidad': row['Titularidad'],
                'tipo_centro': row['Tipo_Centro']
            }
        
        # Try to match hospitals with capacity data
        hospitals_with_capacity = hospitals_gdf.copy()
        hospitals_with_capacity['capacity'] = 0  # Default capacity
        hospitals_with_capacity['titularidad'] = 'Unknown'
        hospitals_with_capacity['tipo_centro'] = 'Unknown'
        
        matched_count = 0
        
        for idx, hospital in hospitals_with_capacity.iterrows():
            municipality = hospital['MUNICIPIO']
            hospital_desc = hospital['DESCR']
            
            # Try different matching strategies
            possible_keys = [
                f"{municipality}_{hospital_desc}",
                hospital_desc,
                municipality
            ]
            
            # Look for partial matches in capacity data
            for capacity_key, capacity_info in capacity_mapping.items():
                if any(key.lower() in capacity_key.lower() or 
                      capacity_key.lower() in key.lower() 
                      for key in possible_keys):
                    hospitals_with_capacity.loc[idx, 'capacity'] = capacity_info['capacity']
                    hospitals_with_capacity.loc[idx, 'titularidad'] = capacity_info['titularidad']
                    hospitals_with_capacity.loc[idx, 'tipo_centro'] = capacity_info['tipo_centro']
                    matched_count += 1
                    break
        
        # For hospitals without specific capacity data, assign default capacity
        # based on facility type or use a default value
        unmatched_hospitals = hospitals_with_capacity[hospitals_with_capacity['capacity'] == 0]
        if len(unmatched_hospitals) > 0:
            default_capacity = 100  # Default beds for hospitals without data
            hospitals_with_capacity.loc[hospitals_with_capacity['capacity'] == 0, 'capacity'] = default_capacity
            self.logger.warning(f"Assigned default capacity ({default_capacity}) to {len(unmatched_hospitals)} hospitals")
        
        self.logger.info(f"✅ Matched capacity data for {matched_count}/{len(hospitals_with_capacity)} hospitals")
        return hospitals_with_capacity
    
    def create_healthcare_facilities(self, 
                                   facilities_gdf: gpd.GeoDataFrame,
                                   facility_type: str = "hospital") -> List[HealthcareFacility]:
        """
        Convert GeoDataFrame to list of HealthcareFacility objects.
        
        Args:
            facilities_gdf: GeoDataFrame with facility data
            facility_type: Type of facility ("hospital" or "health_center")
            
        Returns:
            List of HealthcareFacility objects
        """
        facilities = []
        
        for idx, row in facilities_gdf.iterrows():
            # Extract coordinates
            point = row.geometry
            coords = (point.x, point.y)
            
            # Determine capacity
            if 'capacity' in row:
                capacity = row['capacity']
            else:
                # Default capacity for health centers
                capacity = 10 if facility_type == "health_center" else 100
            
            # Hospital type and ownership come from the capacity table when matched
            tipo_centro = row.get('tipo_centro', 'Unknown')
            titularidad = row.get('titularidad', 'Unknown')
            facility = HealthcareFacility(
                facility_id=str(row.get('CODIGO', idx)),
                name=row.get('DESCR', f"Facility_{idx}"),
                municipality=row.get('MUNICIPIO', 'Unknown'),
                facility_type=tipo_centro if tipo_centro != 'Unknown' else facility_type,
                capacity=float(capacity),
                geometry=point,
                coordinates=coords,
                ownership_type=titularidad if titularidad != 'Unknown' else 'default',
            )
            
            facilities.append(facility)
        
        self.logger.info(f"✅ Created {len(facilities)} {facility_type} facility objects")
        return facilities
    
    def load_all_healthcare_data(self, 
                               municipalities: List[str],
                               include_health_centers: bool = True) -> Dict[str, List[HealthcareFacility]]:
        """
        Load all healthcare data for specified municipalities.
        
        Args:
            municipalities: List of municipalities to load data for
            include_health_centers: Whether to include health centers
            
        Returns:
            Dictionary with 'hospitals' and optionally 'health_centers' keys
        """
        self.logger.info(f"Loading all healthcare data for: {municipalities}")
        
        result = {}
        
        # Load hospitals
        hospitals_gdf = self.load_hospitals(municipalities)
        capacity_df = self.load_capacity_data()
        hospitals_with_capacity = self.integrate_hospital_capacity(hospitals_gdf, capacity_df)
        result['hospitals'] = self.create_healthcare_facilities(hospitals_with_capacity, "hospital")
        
        # Load health centers if requested
        if include_health_centers:
            centers_gdf = self.load_health_centers(municipalities)
            result['health_centers'] = self.create_healthcare_facilities(centers_gdf, "health_center")
        
        total_facilities = len(result['hospitals'])
        if include_health_centers:
            total_facilities += len(result['health_centers'])
        
        self.logger.info(f"✅ Loaded {total_facilities} total healthcare facilities")
        return result
