"""
Coordinate Transformer

Handles coordinate reference system (CRS) transformations and standardization
for the Madrid Community geospatial data processing engine.
"""

import logging
from typing import Optional, Union, Dict, Any
import geopandas as gpd
import pandas as pd
from pyproj import CRS, Transformer
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform


logger = logging.getLogger(__name__)


class CoordinateTransformer:
    """Handles CRS transformations and coordinate standardization."""
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        """Initialize the coordinate transformer.
        
        Args:
            target_crs: Target coordinate reference system (default: ETRS89/UTM 30N)
        """
        self.target_crs = target_crs
        self.target_crs_obj = CRS.from_string(target_crs)
        self._transformers: Dict[str, Transformer] = {}
        
    def transform_geodataframe(
        self, 
        gdf: gpd.GeoDataFrame, 
        source_crs: Optional[str] = None
    ) -> gpd.GeoDataFrame:
        """Transform GeoDataFrame to target CRS.
        
        Args:
            gdf: GeoDataFrame to transform
            source_crs: Source CRS (if not defined in GeoDataFrame)
            
        Returns:
            Transformed GeoDataFrame
        """
        if gdf.empty:
            logger.warning("Cannot transform empty GeoDataFrame")
            return gdf.copy()
            
        # Determine source CRS
        if gdf.crs is None:
            if source_crs is None:
                logger.warning("No CRS defined, assuming target CRS")
                gdf_copy = gdf.copy()
                gdf_copy.set_crs(self.target_crs, inplace=True)
                return gdf_copy
            else:
                gdf_copy = gdf.copy()
                gdf_copy.set_crs(source_crs, inplace=True)
                gdf = gdf_copy
                
        # Check if transformation is needed
        if gdf.crs.to_string() == self.target_crs:
            logger.info("GeoDataFrame already in target CRS")
            return gdf.copy()
            
        logger.info(f"Transforming from {gdf.crs} to {self.target_crs}")
        
        try:
            # Perform transformation
            transformed_gdf = gdf.to_crs(self.target_crs)
            
            logger.info("CRS transformation completed successfully")
            return transformed_gdf
            
        except Exception as e:
            logger.error(f"CRS transformation failed: {str(e)}")
            raise
            
    def transform_geometry(
        self, 
        geometry: BaseGeometry, 
        source_crs: str
    ) -> BaseGeometry:
        """Transform a single geometry to target CRS.
        
        Args:
            geometry: Geometry to transform
            source_crs: Source coordinate reference system
            
        Returns:
            Transformed geometry
        """
        if source_crs == self.target_crs:
            return geometry
            
        # Get or create transformer
        transformer_key = f"{source_crs}_to_{self.target_crs}"
        
        if transformer_key not in self._transformers:
            self._transformers[transformer_key] = Transformer.from_crs(
                source_crs, self.target_crs, always_xy=True
            )
            
        transformer = self._transformers[transformer_key]
        
        try:
            # Transform geometry
            transformed_geom = transform(transformer.transform, geometry)
            return transformed_geom
            
        except Exception as e:
            logger.error(f"Geometry transformation failed: {str(e)}")
            raise
            
    def standardize_crs_format(self, crs_input: Union[str, int, CRS]) -> str:
        """Standardize CRS format to EPSG string.
        
        Args:
            crs_input: CRS in various formats
            
        Returns:
            Standardized EPSG string
        """
        try:
            if isinstance(crs_input, str):
                if crs_input.startswith('EPSG:'):
                    return crs_input
                elif crs_input.isdigit():
                    return f"EPSG:{crs_input}"
                else:
                    # Try to parse as CRS string
                    crs_obj = CRS.from_string(crs_input)
                    return crs_obj.to_string()
                    
            elif isinstance(crs_input, int):
                return f"EPSG:{crs_input}"
                
            elif isinstance(crs_input, CRS):
                return crs_input.to_string()
                
            else:
                raise ValueError(f"Unsupported CRS format: {type(crs_input)}")
                
        except Exception as e:
            logger.error(f"CRS standardization failed: {str(e)}")
            raise
            
    def get_crs_info(self, crs: Union[str, CRS]) -> Dict[str, Any]:
        """Get detailed information about a CRS.
        
        Args:
            crs: Coordinate reference system
            
        Returns:
            Dictionary with CRS information
        """
        try:
            if isinstance(crs, str):
                crs_obj = CRS.from_string(crs)
            else:
                crs_obj = crs
                
            info = {
                "name": crs_obj.name,
                "authority": crs_obj.to_authority(),
                "is_geographic": crs_obj.is_geographic,
                "is_projected": crs_obj.is_projected,
                "units": None,
                "area_of_use": None
            }
            
            # Get units
            if hasattr(crs_obj, 'axis_info'):
                axis_info = crs_obj.axis_info
                if axis_info:
                    info["units"] = axis_info[0].unit_name
                    
            # Get area of use
            if hasattr(crs_obj, 'area_of_use'):
                area_of_use = crs_obj.area_of_use
                if area_of_use:
                    info["area_of_use"] = {
                        "name": area_of_use.name,
                        "bounds": [
                            area_of_use.west, area_of_use.south,
                            area_of_use.east, area_of_use.north
                        ]
                    }
                    
            return info
            
        except Exception as e:
            logger.error(f"Failed to get CRS info: {str(e)}")
            return {"error": str(e)}
            
    def validate_crs_for_madrid(self, crs: Union[str, CRS]) -> Dict[str, Any]:
        """Validate if CRS is appropriate for Madrid Community data.
        
        Args:
            crs: Coordinate reference system to validate
            
        Returns:
            Validation result with recommendations
        """
        result = {
            "is_valid": False,
            "is_recommended": False,
            "warnings": [],
            "recommendations": []
        }
        
        try:
            crs_info = self.get_crs_info(crs)
            
            if "error" in crs_info:
                result["warnings"].append(f"Invalid CRS: {crs_info['error']}")
                return result
                
            result["is_valid"] = True
            
            # Check if it's the recommended CRS for Madrid
            if isinstance(crs, str):
                crs_str = crs
            else:
                crs_str = crs.to_string()
                
            if crs_str == self.target_crs:
                result["is_recommended"] = True
                result["recommendations"].append("Perfect! This is the recommended CRS for Madrid Community")
                
            # Check for common Spanish CRS
            elif "25830" in crs_str:  # ETRS89 / UTM zone 30N
                result["is_recommended"] = True
                result["recommendations"].append("Excellent choice for Madrid Community")
                
            elif "4326" in crs_str:  # WGS84
                result["warnings"].append("Geographic CRS - consider projecting to UTM for area calculations")
                result["recommendations"].append(f"Consider transforming to {self.target_crs} for better accuracy")
                
            elif "4258" in crs_str:  # ETRS89
                result["warnings"].append("Geographic CRS - consider projecting to UTM")
                result["recommendations"].append(f"Transform to {self.target_crs} for projected coordinates")
                
            else:
                result["warnings"].append("Non-standard CRS for Madrid Community")
                result["recommendations"].append(f"Consider transforming to {self.target_crs}")
                
            # Check units
            if crs_info.get("units") == "degree":
                result["warnings"].append("Angular units - area calculations may be inaccurate")
                
            return result
            
        except Exception as e:
            result["warnings"].append(f"CRS validation failed: {str(e)}")
            return result
            
    def get_transformation_summary(self) -> Dict[str, Any]:
        """Get summary of transformations performed.
        
        Returns:
            Summary of cached transformers and target CRS info
        """
        return {
            "target_crs": self.target_crs,
            "target_crs_info": self.get_crs_info(self.target_crs),
            "cached_transformers": list(self._transformers.keys()),
            "total_transformers": len(self._transformers)
        }
