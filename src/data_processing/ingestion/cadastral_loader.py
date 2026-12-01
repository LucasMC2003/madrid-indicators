"""
Cadastral Data Loader for Dasymetric Mapping Model
Handles loading and parsing of Spanish cadastral data (CAT format and shapefiles)
"""

import os
import logging
import zipfile
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon

logger = logging.getLogger(__name__)


class CadastralLoader:
    """Loads and processes Spanish cadastral data for dasymetric mapping"""
    
    # CAT record type definitions
    RECORD_TYPES = {
        '01': 'header',
        '11': 'finca',  # Property/parcel
        '13': 'unidad_constructiva',  # Construction unit
        '14': 'construccion',  # Construction details
        '15': 'inmueble',  # Real estate unit
        '16': 'reparto',  # Distribution
        '17': 'cultivo',  # Cultivation/land use
        '90': 'trailer'
    }
    
    # Land use codes from Spanish cadastral system
    LAND_USE_CODES = {
        # Urban uses
        'V': 'residential',
        'I': 'industrial', 
        'O': 'office',
        'C': 'commercial',
        'K': 'sports',
        'T': 'entertainment',
        'G': 'leisure_hospitality',
        'Y': 'health',
        'E': 'cultural',
        'R': 'religious',
        'P': 'singular_building',
        'B': 'warehouse_parking',
        'J': 'warehouse_no_parking',
        'Z': 'agricultural_warehouse',
        'A': 'agricultural',
        
        # Rural/agricultural uses
        'C-': 'irrigated_crops',
        'CC': 'greenhouse_crops',
        'CF': 'citrus',
        'CI': 'irrigated_citrus',
        'CS': 'dry_crops',
        'CV': 'vineyard',
        'FV': 'irrigated_vineyard',
        'OC': 'olive_combination',
        'OF': 'fruit_olive',
        'OV': 'vineyard_olive',
        'VO': 'vineyard_fruit',
        'FL': 'deciduous_fruit',
        'FR': 'non_citrus_fruit',
        'FI': 'irrigated_fruit',
        'FS': 'dry_fruit',
        'MA': 'chestnut',
        'MB': 'eucalyptus',
        'MC': 'coniferous',
        'MF': 'hardwood',
        'MM': 'mixed_forest',
        'MP': 'pine_forest',
        'MT': 'riparian_forest',
        
        # Natural/unproductive
        'PA': 'pasture',
        'PD': 'shrubland',
        'PM': 'meadow',
        'PR': 'arboral_pasture',
        'PS': 'shrub_pasture',
        'E-': 'wasteland',
        'I-': 'unproductive',
        'M-': 'forest_mount',
        'VT': 'roads',
        'HG': 'hydrography',
        'AG': 'water_storage'
    }
    
    def __init__(self, geometric_dir: str, cat_dir: str):
        """
        Initialize cadastral loader
        
        Args:
            geometric_dir: Directory containing extracted cadastral shapefiles
            cat_dir: Directory containing CAT format files
        """
        self.geometric_dir = Path(geometric_dir)
        self.cat_dir = Path(cat_dir)
        self.parcels_cache = {}
        self.attributes_cache = {}
        
    def load_municipality_parcels(self, municipality_code: str) -> gpd.GeoDataFrame:
        """
        Load parcel geometries for a specific municipality
        
        Args:
            municipality_code: 5-digit municipality code (e.g., '28005')
            
        Returns:
            GeoDataFrame with parcel geometries and basic attributes
        """
        if municipality_code in self.parcels_cache:
            return self.parcels_cache[municipality_code]
            
        # Find municipality directory
        muni_dirs = list(self.geometric_dir.glob(f"{municipality_code}uA*"))
        
        if not muni_dirs:
            logger.warning(f"No geometric data found for municipality {municipality_code}")
            return gpd.GeoDataFrame()
            
        muni_dir = muni_dirs[0]
        
        # Find and extract PARCELA.ZIP
        parcela_zip = muni_dir / f"{municipality_code}uA_{municipality_code[2:]}*_PARCELA.ZIP"
        parcela_files = list(muni_dir.glob("*PARCELA.ZIP"))
        
        if not parcela_files:
            logger.warning(f"No PARCELA.ZIP found for municipality {municipality_code}")
            return gpd.GeoDataFrame()
            
        # Extract and load shapefile
        with tempfile.TemporaryDirectory() as temp_dir:
            with zipfile.ZipFile(parcela_files[0], 'r') as zf:
                zf.extractall(temp_dir)
                
            shp_file = Path(temp_dir) / "PARCELA.SHP"
            if shp_file.exists():
                gdf = gpd.read_file(shp_file)
                
                # Ensure CRS is EPSG:25830 (ETRS89 / UTM zone 30N)
                if gdf.crs != "EPSG:25830":
                    gdf = gdf.to_crs("EPSG:25830")
                    
                # Clean and standardize columns
                gdf['municipality_code'] = municipality_code
                gdf['parcel_area_m2'] = gdf['AREA'] if 'AREA' in gdf.columns else gdf.geometry.area
                
                self.parcels_cache[municipality_code] = gdf
                logger.info(f"Loaded {len(gdf)} parcels for municipality {municipality_code}")
                return gdf
                
        return gpd.GeoDataFrame()
        
    def parse_cat_file(self, municipality_code: str) -> Dict[str, Dict]:
        """
        Parse CAT file to extract cadastral attributes
        
        Args:
            municipality_code: 5-digit municipality code
            
        Returns:
            Dictionary mapping REFCAT to attributes
        """
        if municipality_code in self.attributes_cache:
            return self.attributes_cache[municipality_code]
            
        # Find CAT file
        cat_pattern = f"{municipality_code}R_*.CAT"
        cat_files = list(self.cat_dir.glob(cat_pattern))
        
        if not cat_files:
            logger.warning(f"No CAT file found for municipality {municipality_code}")
            return {}
            
        attributes = {}
        
        with open(cat_files[0], 'r', encoding='latin-1') as f:
            current_parcel = None
            
            for line in f:
                if len(line) < 2:
                    continue
                    
                record_type = line[:2]
                
                if record_type == '11':  # Finca/Parcel record
                    # Extract REFCAT (positions 31-44)
                    refcat = line[30:44].strip()
                    current_parcel = refcat
                    
                    attributes[refcat] = {
                        'refcat': refcat,
                        'municipality': line[23:28].strip(),
                        'land_uses': [],
                        'constructions': [],
                        'total_built_area': 0
                    }
                    
                elif record_type == '17' and current_parcel:  # Land use record
                    # Extract land use information
                    land_use_code = line[41:43].strip()
                    area = self._parse_area(line[60:70])
                    
                    if land_use_code in self.LAND_USE_CODES:
                        attributes[current_parcel]['land_uses'].append({
                            'code': land_use_code,
                            'type': self.LAND_USE_CODES[land_use_code],
                            'area_m2': area
                        })
                        
                elif record_type == '14' and current_parcel:  # Construction record
                    # Extract construction details
                    built_area = self._parse_area(line[60:67])
                    use_code = line[35:38].strip()
                    
                    attributes[current_parcel]['constructions'].append({
                        'use_code': use_code,
                        'built_area_m2': built_area
                    })
                    attributes[current_parcel]['total_built_area'] += built_area
                    
        self.attributes_cache[municipality_code] = attributes
        logger.info(f"Parsed {len(attributes)} parcels from CAT file for municipality {municipality_code}")
        return attributes
        
    def _parse_area(self, area_str: str) -> float:
        """Parse area string from CAT format to float"""
        try:
            return float(area_str.strip())
        except (ValueError, AttributeError):
            return 0.0
            
    def merge_geometric_and_attributes(self, municipality_code: str) -> gpd.GeoDataFrame:
        """
        Merge geometric and attribute data for a municipality
        
        Args:
            municipality_code: 5-digit municipality code
            
        Returns:
            GeoDataFrame with merged geometric and attribute data
        """
        # Load geometric data
        parcels_gdf = self.load_municipality_parcels(municipality_code)
        
        if parcels_gdf.empty:
            return parcels_gdf
            
        # Load attribute data
        attributes = self.parse_cat_file(municipality_code)
        
        # Merge on REFCAT
        if 'REFCAT' in parcels_gdf.columns and attributes:
            # Create attributes dataframe
            attr_df = pd.DataFrame.from_dict(attributes, orient='index')
            
            # Merge
            merged_gdf = parcels_gdf.merge(
                attr_df,
                left_on='REFCAT',
                right_on='refcat',
                how='left',
                suffixes=('', '_cat')
            )
            
            # Fill missing values
            merged_gdf['land_uses'] = merged_gdf['land_uses'].apply(
                lambda x: x if isinstance(x, list) else []
            )
            merged_gdf['total_built_area'] = merged_gdf['total_built_area'].fillna(0)
            
            # Derive primary land use
            merged_gdf['primary_land_use'] = merged_gdf['land_uses'].apply(
                self._get_primary_land_use
            )
            
            logger.info(f"Merged {len(merged_gdf)} parcels with attributes for municipality {municipality_code}")
            return merged_gdf
            
        return parcels_gdf
        
    def _get_primary_land_use(self, land_uses: List[Dict]) -> str:
        """Determine primary land use from list of uses"""
        if not land_uses:
            return 'unknown'
            
        # Sort by area and return the largest
        sorted_uses = sorted(land_uses, key=lambda x: x.get('area_m2', 0), reverse=True)
        return sorted_uses[0].get('type', 'unknown') if sorted_uses else 'unknown'
        
    def get_land_use_statistics(self, municipality_code: str) -> pd.DataFrame:
        """
        Get land use statistics for a municipality
        
        Args:
            municipality_code: 5-digit municipality code
            
        Returns:
            DataFrame with land use statistics
        """
        merged_gdf = self.merge_geometric_and_attributes(municipality_code)
        
        if merged_gdf.empty:
            return pd.DataFrame()
            
        # Calculate statistics by land use type
        stats = []
        land_use_groups = merged_gdf.groupby('primary_land_use')
        
        for land_use, group in land_use_groups:
            stats.append({
                'land_use': land_use,
                'parcel_count': len(group),
                'total_area_m2': group['parcel_area_m2'].sum(),
                'avg_area_m2': group['parcel_area_m2'].mean(),
                'total_built_area_m2': group['total_built_area'].sum()
            })
            
        return pd.DataFrame(stats).sort_values('total_area_m2', ascending=False)
        
    def prepare_for_dasymetric(self, municipality_code: str) -> gpd.GeoDataFrame:
        """
        Prepare cadastral data for dasymetric mapping
        
        Args:
            municipality_code: 5-digit municipality code
            
        Returns:
            GeoDataFrame ready for dasymetric mapping with land use weights
        """
        merged_gdf = self.merge_geometric_and_attributes(municipality_code)
        
        if merged_gdf.empty:
            return merged_gdf
            
        # Add expert knowledge weights for population distribution
        # Based on land use type likelihood of containing population
        POPULATION_WEIGHTS = {
            'residential': 1.0,
            'commercial': 0.3,
            'office': 0.2,
            'industrial': 0.1,
            'leisure_hospitality': 0.2,
            'health': 0.3,
            'cultural': 0.2,
            'religious': 0.1,
            'sports': 0.1,
            'entertainment': 0.2,
            'warehouse_parking': 0.05,
            'warehouse_no_parking': 0.05,
            'agricultural_warehouse': 0.05,
            'agricultural': 0.02,
            'unknown': 0.1,
            # All crop/forest/natural types
            'default': 0.01
        }
        
        # Assign population weights
        merged_gdf['population_weight'] = merged_gdf['primary_land_use'].apply(
            lambda x: POPULATION_WEIGHTS.get(x, POPULATION_WEIGHTS['default'])
        )
        
        # Calculate weighted area for dasymetric redistribution
        merged_gdf['weighted_area'] = merged_gdf['parcel_area_m2'] * merged_gdf['population_weight']
        
        # Add building density factor if available
        merged_gdf['building_density'] = (
            merged_gdf['total_built_area'] / merged_gdf['parcel_area_m2']
        ).fillna(0)
        
        # Adjust weights based on building density for urban areas
        urban_mask = merged_gdf['primary_land_use'].isin([
            'residential', 'commercial', 'office', 'industrial'
        ])
        merged_gdf.loc[urban_mask, 'population_weight'] *= (1 + merged_gdf.loc[urban_mask, 'building_density'])
        
        logger.info(f"Prepared {len(merged_gdf)} parcels for dasymetric mapping")
        return merged_gdf


class CadastralDataValidator:
    """Validates cadastral data quality and completeness"""
    
    @staticmethod
    def validate_parcels(gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """
        Validate parcel geometries and attributes
        
        Args:
            gdf: GeoDataFrame with parcels
            
        Returns:
            Validation report dictionary
        """
        report = {
            'total_parcels': len(gdf),
            'valid_geometries': 0,
            'invalid_geometries': 0,
            'missing_refcat': 0,
            'missing_land_use': 0,
            'geometry_issues': [],
            'coverage_area_m2': 0
        }
        
        for idx, row in gdf.iterrows():
            # Check geometry validity
            if row.geometry and row.geometry.is_valid:
                report['valid_geometries'] += 1
            else:
                report['invalid_geometries'] += 1
                report['geometry_issues'].append(idx)
                
            # Check REFCAT
            if 'REFCAT' not in gdf.columns or pd.isna(row.get('REFCAT')):
                report['missing_refcat'] += 1
                
            # Check land use
            if 'primary_land_use' not in gdf.columns or row.get('primary_land_use') == 'unknown':
                report['missing_land_use'] += 1
                
        # Calculate total coverage area
        if 'parcel_area_m2' in gdf.columns:
            report['coverage_area_m2'] = gdf['parcel_area_m2'].sum()
        else:
            report['coverage_area_m2'] = gdf.geometry.area.sum()
            
        report['validation_score'] = (
            report['valid_geometries'] / report['total_parcels']
            if report['total_parcels'] > 0 else 0
        )
        
        return report
