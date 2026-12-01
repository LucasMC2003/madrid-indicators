"""
Municipality Data Loader

Handles loading and validation of municipality data from various sources
including CAT files, SHP files, and population data.
"""

import pandas as pd
import geopandas as gpd
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import logging
from shapely.geometry import Point, Polygon
import re

class DataValidationError(Exception):
    """Raised when municipality data validation fails"""
    pass

@dataclass
class MunicipalityData:
    """Container for municipality data"""
    municipality_code: str
    municipality_name: str
    population: int
    cat_file_path: Path
    shp_directory_path: Optional[Path]
    urban_cat_file_path: Optional[Path]
    
    def __post_init__(self):
        """Validate data after initialization"""
        if not self.cat_file_path.exists():
            raise DataValidationError(f"CAT file not found: {self.cat_file_path}")
        
        if self.shp_directory_path and not self.shp_directory_path.exists():
            raise DataValidationError(f"SHP directory not found: {self.shp_directory_path}")

class MunicipalityDataLoader:
    """Loads and validates municipality data from raw data sources"""
    
    def __init__(self, 
                 raw_data_dir: Path,
                 population_csv_path: Path):
        """
        Initialize data loader
        
        Args:
            raw_data_dir: Path to raw data directory
            population_csv_path: Path to municipality population CSV
        """
        self.raw_data_dir = Path(raw_data_dir)
        self.population_csv_path = Path(population_csv_path)
        self.logger = logging.getLogger(__name__)
        
        # Load population data
        self.population_data = self._load_population_data()
        
        # Discover available data files
        self.available_municipalities = self._discover_municipalities()
        
    def _load_population_data(self) -> pd.DataFrame:
        """Load municipality population data"""
        try:
            df = pd.read_csv(self.population_csv_path)
            required_columns = ['municipality_code', 'municipality_name', 'population', 'full_code']
            
            if not all(col in df.columns for col in required_columns):
                raise DataValidationError(f"Population CSV missing required columns: {required_columns}")
            
            # Convert municipality_code to string with zero padding
            df['municipality_code'] = df['municipality_code'].astype(str).str.zfill(3)
            df['full_code'] = df['full_code'].astype(str)
            
            self.logger.info(f"Loaded population data for {len(df)} municipalities")
            return df
            
        except Exception as e:
            raise DataValidationError(f"Failed to load population data: {e}")
    
    def _discover_municipalities(self) -> Dict[str, Dict[str, Path]]:
        """Discover available municipality data files"""
        municipalities = {}
        
        # Find CAT files (rural)
        cat_rural_dir = self.raw_data_dir / "28_R_17012025_CAT_descomprimidos"
        if cat_rural_dir.exists():
            for cat_file in cat_rural_dir.glob("*.CAT"):
                # Extract municipality code from filename (e.g., 28001R_17012025.CAT -> 001)
                match = re.match(r'28(\d{3})R_', cat_file.name)
                if match:
                    muni_code = match.group(1)
                    if muni_code not in municipalities:
                        municipalities[muni_code] = {}
                    municipalities[muni_code]['rural_cat'] = cat_file
        
        # Find CAT files (urban)
        cat_urban_dir = self.raw_data_dir / "28_U_17012025_CAT_descomprimidos"
        if cat_urban_dir.exists():
            for cat_file in cat_urban_dir.glob("*.CAT"):
                # Extract municipality code from filename (e.g., 28001U_17012025.CAT -> 001)
                match = re.match(r'28(\d{3})U_', cat_file.name)
                if match:
                    muni_code = match.group(1)
                    if muni_code not in municipalities:
                        municipalities[muni_code] = {}
                    municipalities[muni_code]['urban_cat'] = cat_file
        
        # Find SHP directories
        shp_dir = self.raw_data_dir / "28_UA_17012025_SHP"
        if shp_dir.exists():
            for shp_subdir in shp_dir.iterdir():
                if shp_subdir.is_dir():
                    # Extract municipality code from directory name
                    match = re.match(r'28(\d{3})uA', shp_subdir.name)
                    if match:
                        muni_code = match.group(1)
                        if muni_code not in municipalities:
                            municipalities[muni_code] = {}
                        municipalities[muni_code]['shp_dir'] = shp_subdir
        
        self.logger.info(f"Discovered data for {len(municipalities)} municipalities")
        return municipalities
    
    def get_available_municipalities(self) -> List[str]:
        """Get list of available municipality codes"""
        return list(self.available_municipalities.keys())
    
    def load_municipality(self, municipality_code: str) -> MunicipalityData:
        """
        Load data for a specific municipality
        
        Args:
            municipality_code: 3-digit municipality code (e.g., '001', '006')
            
        Returns:
            MunicipalityData object
        """
        # Ensure code is zero-padded
        muni_code = str(municipality_code).zfill(3)
        
        # Check if municipality exists in population data
        pop_row = self.population_data[self.population_data['municipality_code'] == muni_code]
        if pop_row.empty:
            raise DataValidationError(f"Municipality {muni_code} not found in population data")
        
        pop_info = pop_row.iloc[0]
        
        # Check if municipality has available data files
        if muni_code not in self.available_municipalities:
            raise DataValidationError(f"No data files found for municipality {muni_code}")
        
        muni_files = self.available_municipalities[muni_code]
        
        # Rural CAT file is required
        if 'rural_cat' not in muni_files:
            raise DataValidationError(f"Rural CAT file not found for municipality {muni_code}")
        
        return MunicipalityData(
            municipality_code=muni_code,
            municipality_name=pop_info['municipality_name'],
            population=int(pop_info['population']),
            cat_file_path=muni_files['rural_cat'],
            shp_directory_path=muni_files.get('shp_dir'),
            urban_cat_file_path=muni_files.get('urban_cat')
        )
    
    def load_all_municipalities(self) -> List[MunicipalityData]:
        """Load data for all available municipalities"""
        municipalities = []
        
        for muni_code in self.get_available_municipalities():
            try:
                muni_data = self.load_municipality(muni_code)
                municipalities.append(muni_data)
            except DataValidationError as e:
                self.logger.warning(f"Skipping municipality {muni_code}: {e}")
        
        self.logger.info(f"Successfully loaded {len(municipalities)} municipalities")
        return municipalities
    
    def get_municipality_summary(self) -> pd.DataFrame:
        """Get summary of available municipalities with their data files"""
        summary_data = []
        
        for muni_code in self.get_available_municipalities():
            try:
                muni_data = self.load_municipality(muni_code)
                muni_files = self.available_municipalities[muni_code]
                
                summary_data.append({
                    'municipality_code': muni_code,
                    'municipality_name': muni_data.municipality_name,
                    'population': muni_data.population,
                    'has_rural_cat': 'rural_cat' in muni_files,
                    'has_urban_cat': 'urban_cat' in muni_files,
                    'has_shp_dir': 'shp_dir' in muni_files,
                    'rural_cat_path': str(muni_files.get('rural_cat', '')),
                    'urban_cat_path': str(muni_files.get('urban_cat', '')),
                    'shp_dir_path': str(muni_files.get('shp_dir', ''))
                })
            except DataValidationError as e:
                self.logger.warning(f"Error loading municipality {muni_code}: {e}")
        
        return pd.DataFrame(summary_data)
