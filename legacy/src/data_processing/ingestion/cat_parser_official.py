#!/usr/bin/env python3
"""
Official CAT File Parser

Parses Spanish Cadastral (CAT) files following the official specification.
Extracts land use information for dasymetric modeling.

Based on: Especificación Técnica Completa para Parser del Formato CAT
"""

import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class CatHeader:
    """CAT file header information (Type 01)."""
    record_type: str
    province_code: str
    generation_date: str
    
    @classmethod
    def from_line(cls, line: str) -> 'CatHeader':
        """Parse header from CAT line."""
        if len(line) < 1000:
            raise ValueError(f"Invalid line length: {len(line)}, expected 1000")
        
        return cls(
            record_type=line[0:2].strip(),
            province_code=line[3:5].strip(),
            generation_date=line[32:40].strip()
        )


@dataclass
class CatFinca:
    """CAT Finca/Parcel information (Type 11)."""
    record_type: str
    municipality_code: str
    cadastral_ref: str
    address_type: str
    address_name: str
    address_number: str
    postal_code: str
    parcel_area_m2: str
    coord_x_utm: str
    coord_y_utm: str
    epsg_code: str
    
    @classmethod
    def from_line(cls, line: str) -> 'CatFinca':
        """Parse finca from CAT line."""
        if len(line) < 1000:
            raise ValueError(f"Invalid line length: {len(line)}, expected 1000")
        
        return cls(
            record_type=line[0:2].strip(),
            municipality_code=line[25:28].strip(),
            cadastral_ref=line[40:60].strip(),
            address_type=line[68:73].strip(),
            address_name=line[73:98].strip(),
            address_number=line[100:104].strip(),
            postal_code=line[134:139].strip(),
            parcel_area_m2=line[222:232].strip(),
            coord_x_utm=line[277:286].strip(),
            coord_y_utm=line[286:296].strip(),
            epsg_code=line[414:424].strip()
        )


@dataclass
class CatConstruction:
    """CAT Construction information (Type 14)."""
    record_type: str
    usage_code: str
    floor_identifier: str
    area_m2: str
    
    @classmethod
    def from_line(cls, line: str) -> 'CatConstruction':
        """Parse construction from CAT line."""
        if len(line) < 1000:
            raise ValueError(f"Invalid line length: {len(line)}, expected 1000")
        
        return cls(
            record_type=line[0:2].strip(),
            usage_code=line[114:117].strip(),
            floor_identifier=line[108:112].strip(),
            area_m2=line[126:133].strip()
        )


@dataclass
class CatProperty:
    """CAT Property information (Type 15)."""
    record_type: str
    cadastral_ref: str
    area_m2: str
    land_use_code: str  # Position 428 - Critical for dasymetric modeling
    built_area_m2: str  # Position 442-451
    land_area_m2: str   # Position 452-461
    
    @classmethod
    def from_line(cls, line: str) -> 'CatProperty':
        """Parse property from CAT line."""
        if len(line) < 1000:
            raise ValueError(f"Invalid line length: {len(line)}, expected 1000")
        
        return cls(
            record_type=line[0:2].strip(),
            cadastral_ref=line[30:44].strip(),  # Position 31-44 (14 chars)
            area_m2=line[240:247].strip(),
            land_use_code=line[427:428].strip(),  # Position 428 (1 char) - CRITICAL
            built_area_m2=line[441:451].strip(),  # Position 442-451 (10 chars)
            land_area_m2=line[451:461].strip()    # Position 452-461 (10 chars)
        )


@dataclass
class CatCrop:
    """CAT Crop information (Type 17)."""
    record_type: str
    crop_type: str
    area_hectares: str
    
    @classmethod
    def from_line(cls, line: str) -> 'CatCrop':
        """Parse crop from CAT line."""
        if len(line) < 1000:
            raise ValueError(f"Invalid line length: {len(line)}, expected 1000")
        
        return cls(
            record_type=line[0:2].strip(),
            crop_type=line[65:67].strip(),
            area_hectares=line[80:94].strip()
        )


class CatParser:
    """
    Parser for Spanish Cadastral (CAT) files.
    
    Follows the official specification for extracting land use information
    suitable for dasymetric modeling.
    """
    
    # Land use codes from official specification
    LAND_USE_CODES = {
        'A': 'Almacén - Estacionamiento',
        'V': 'Residencial',
        'I': 'Industrial',
        'O': 'Oficinas',
        'C': 'Comercial',
        'K': 'Deportivo',
        'T': 'Espectáculos',
        'G': 'Ocio y Hostelería',
        'Y': 'Sanidad y Beneficencia',
        'E': 'Cultural',
        'R': 'Religioso',
        'M': 'Obras de urbanización y jardinería, suelos sin edificar',
        'P': 'Edificio singular',
        'B': 'Almacén agrario',
        'J': 'Industrial agrario',
        'Z': 'Agrario'
    }
    
    def __init__(self):
        self.reset_state()
    
    def reset_state(self):
        """Reset parser state for new file."""
        self.header: Optional[CatHeader] = None
        self.current_finca: Optional[CatFinca] = None
        self.current_constructions: List[CatConstruction] = []
        self.current_properties: List[CatProperty] = []
        self.current_crops: List[CatCrop] = []
        self.parsed_parcels: List[Dict] = []
    
    def parse_file(self, file_path: str) -> pd.DataFrame:
        """
        Parse a CAT file and return structured data.
        
        Args:
            file_path: Path to the CAT file
            
        Returns:
            DataFrame with parcel information and land use data
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"CAT file not found: {file_path}")
        
        self.reset_state()
        
        try:
            with open(file_path, 'r', encoding='latin1') as f:
                lines = f.readlines()
            
            logger.info(f"Processing CAT file: {file_path} ({len(lines)} lines)")
            
            for line_num, line in enumerate(lines, 1):
                try:
                    self._process_line(line, line_num)
                except Exception as e:
                    logger.warning(f"Error processing line {line_num}: {e}")
                    continue
            
            # Process the last finca if exists
            if self.current_finca:
                self._finalize_current_finca()
            
            # Convert to DataFrame
            if self.parsed_parcels:
                df = pd.DataFrame(self.parsed_parcels)
                logger.info(f"Successfully parsed {len(df)} parcels from {file_path}")
                return df
            else:
                logger.warning(f"No parcels found in {file_path}")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Error parsing CAT file {file_path}: {e}")
            raise
    
    def _process_line(self, line: str, line_num: int):
        """Process a single line from CAT file."""
        if len(line.rstrip()) == 0:  # Skip empty lines
            return
        
        # Ensure line has correct length
        if len(line) < 1000:
            line = line.ljust(1000)  # Pad with spaces if needed
        
        record_type = line[0:2]
        
        if record_type == '01':
            self.header = CatHeader.from_line(line)
            logger.debug(f"Parsed header: Province {self.header.province_code}, Date {self.header.generation_date}")
        
        elif record_type == '11':
            # Finalize previous finca before starting new one
            if self.current_finca:
                self._finalize_current_finca()
            
            # Start new finca
            self.current_finca = CatFinca.from_line(line)
            self.current_constructions = []
            self.current_properties = []
            self.current_crops = []
            
        elif record_type == '14':
            if self.current_finca:
                construction = CatConstruction.from_line(line)
                self.current_constructions.append(construction)
        
        elif record_type == '15':
            if self.current_finca:
                property_record = CatProperty.from_line(line)
                self.current_properties.append(property_record)
        
        elif record_type == '17':
            if self.current_finca:
                crop = CatCrop.from_line(line)
                self.current_crops.append(crop)
    
    def _finalize_current_finca(self):
        """Process the current finca and add to results."""
        if not self.current_finca:
            return
        
        # Determine primary land use from constructions
        primary_use = self._determine_primary_land_use()
        
        # Calculate total construction area
        total_construction_area = self._calculate_total_construction_area()
        
        # Parse parcel area
        parcel_area = self._parse_numeric_field(self.current_finca.parcel_area_m2)
        
        # Parse coordinates
        coord_x, coord_y = self._parse_coordinates()
        
        # Create parcel record
        parcel_data = {
            'cadastral_ref': self.current_finca.cadastral_ref,
            'municipality_code': self.current_finca.municipality_code,
            'primary_land_use': primary_use,
            'land_use_description': self.LAND_USE_CODES.get(primary_use, 'Unknown'),
            'parcel_area_m2': parcel_area,
            'total_construction_area_m2': total_construction_area,
            'coord_x_utm': coord_x,
            'coord_y_utm': coord_y,
            'epsg_code': self.current_finca.epsg_code,
            'address_name': self.current_finca.address_name,
            'address_number': self.current_finca.address_number,
            'postal_code': self.current_finca.postal_code,
            'construction_count': len(self.current_constructions),
            'property_count': len(self.current_properties),
            'crop_count': len(self.current_crops),
            'all_usage_codes': [c.usage_code for c in self.current_constructions if c.usage_code]
        }
        
        self.parsed_parcels.append(parcel_data)
    
    def _determine_primary_land_use(self) -> str:
        """Determine primary land use from property records (TIPO 15)."""
        if not self.current_properties:
            # If no properties, check for crops
            if self.current_crops:
                return 'Z'  # Agrario
            return 'M'  # Suelos sin edificar
        
        # Count land use codes by built area from property records
        usage_areas = {}
        for property_record in self.current_properties:
            if property_record.land_use_code and property_record.land_use_code.strip():
                land_use = property_record.land_use_code.strip()
                built_area = self._parse_numeric_field(property_record.built_area_m2)
                
                if land_use not in usage_areas:
                    usage_areas[land_use] = 0
                usage_areas[land_use] += built_area
        
        if not usage_areas:
            # Fallback to construction records if no property land use codes
            return self._determine_land_use_from_constructions()
        
        # Return land use code with largest built area
        return max(usage_areas.items(), key=lambda x: x[1])[0]
    
    def _determine_land_use_from_constructions(self) -> str:
        """Fallback method to determine land use from construction records."""
        if not self.current_constructions:
            return 'M'  # Suelos sin edificar
        
        # Count usage codes by area
        usage_areas = {}
        for construction in self.current_constructions:
            if construction.usage_code:
                area = self._parse_numeric_field(construction.area_m2)
                if construction.usage_code not in usage_areas:
                    usage_areas[construction.usage_code] = 0
                usage_areas[construction.usage_code] += area
        
        if not usage_areas:
            return 'M'  # Default if no valid usage codes
        
        # Return usage code with largest area
        return max(usage_areas.items(), key=lambda x: x[1])[0]
    
    def _calculate_total_construction_area(self) -> float:
        """Calculate total construction area from all construction records."""
        total_area = 0.0
        for construction in self.current_constructions:
            area = self._parse_numeric_field(construction.area_m2)
            total_area += area
        return total_area
    
    def _parse_coordinates(self) -> Tuple[Optional[float], Optional[float]]:
        """Parse and validate coordinates."""
        try:
            x_str = self.current_finca.coord_x_utm
            y_str = self.current_finca.coord_y_utm
            
            if not x_str or not y_str or x_str.isspace() or y_str.isspace():
                return None, None
            
            # Try to parse as numbers
            coord_x = float(x_str)
            coord_y = float(y_str)
            
            # Basic validation for Madrid region (EPSG:25830)
            if 300000 <= coord_x <= 500000 and 4400000 <= coord_y <= 4600000:
                return coord_x, coord_y
            else:
                return None, None
                
        except (ValueError, TypeError):
            return None, None
    
    def _parse_numeric_field(self, field_value: str) -> float:
        """Parse numeric field, returning 0.0 if invalid."""
        if not field_value or field_value.isspace():
            return 0.0
        
        try:
            return float(field_value)
        except (ValueError, TypeError):
            return 0.0
    
    def validate_municipality_code(self, expected_code: str) -> bool:
        """Validate that parsed data matches expected municipality code."""
        if not self.parsed_parcels:
            return False
        
        # Check if all parcels have the expected municipality code
        for parcel in self.parsed_parcels:
            if parcel['municipality_code'] != expected_code:
                logger.warning(f"Municipality code mismatch: expected {expected_code}, found {parcel['municipality_code']}")
                return False
        
        return True
    
    def get_land_use_summary(self) -> Dict[str, int]:
        """Get summary of land use distribution."""
        if not self.parsed_parcels:
            return {}
        
        summary = {}
        for parcel in self.parsed_parcels:
            use_code = parcel['primary_land_use']
            if use_code not in summary:
                summary[use_code] = 0
            summary[use_code] += 1
        
        return summary


def parse_cat_file(file_path: str) -> pd.DataFrame:
    """
    Convenience function to parse a single CAT file.
    
    Args:
        file_path: Path to the CAT file
        
    Returns:
        DataFrame with parcel information
    """
    parser = CatParser()
    return parser.parse_file(file_path)


def parse_municipality_cat(municipality_code: str, cat_directory: str = "Raw-data/28_R_17012025_CAT_descomprimidos") -> pd.DataFrame:
    """
    Parse CAT file for a specific municipality.
    
    Args:
        municipality_code: 3-digit municipality code (e.g., '001')
        cat_directory: Directory containing CAT files
        
    Returns:
        DataFrame with parcel information for the municipality
    """
    # Construct CAT file path
    cat_file = f"28{municipality_code}R_17012025.CAT"
    cat_path = os.path.join(cat_directory, cat_file)
    
    if not os.path.exists(cat_path):
        raise FileNotFoundError(f"CAT file not found for municipality {municipality_code}: {cat_path}")
    
    # Parse the file
    parser = CatParser()
    df = parser.parse_file(cat_path)
    
    # Validate municipality code
    if not df.empty and not parser.validate_municipality_code(municipality_code):
        logger.warning(f"Municipality code validation failed for {municipality_code}")
    
    return df


if __name__ == "__main__":
    # Test the parser with a sample municipality
    test_municipality = "001"  # La Acebeda
    
    try:
        df = parse_municipality_cat(test_municipality)
        print(f"\nParsed {len(df)} parcels for municipality {test_municipality}")
        
        if not df.empty:
            print("\nColumns:", df.columns.tolist())
            print("\nFirst few records:")
            print(df.head())
            
            print("\nLand use summary:")
            land_use_counts = df['primary_land_use'].value_counts()
            for use_code, count in land_use_counts.items():
                description = CatParser.LAND_USE_CODES.get(use_code, 'Unknown')
                print(f"  {use_code}: {count} parcels ({description})")
        
    except Exception as e:
        print(f"Error testing parser: {e}")
