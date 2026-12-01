"""
ETL Coordinator

Orchestrates the Extract, Transform, Load pipeline for the Madrid Community
geospatial data processing engine.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Union, Any, Tuple
import geopandas as gpd

from .ingestion.shapefile_loader import ShapefileLoader
from .ingestion.archive_extractor import ArchiveExtractor
from .validation.data_validator import DataValidator, ValidationResult
from .transformation.coordinate_transformer import CoordinateTransformer
from .models.municipality import Municipality


logger = logging.getLogger(__name__)


class ETLCoordinator:
    """Coordinates the complete ETL pipeline for Madrid Community data."""
    
    def __init__(
        self, 
        raw_data_path: Union[str, Path],
        target_crs: str = "EPSG:25830",
        temp_dir: Optional[Union[str, Path]] = None
    ):
        """Initialize the ETL coordinator.
        
        Args:
            raw_data_path: Path to raw data directory
            target_crs: Target coordinate reference system
            temp_dir: Temporary directory for extractions
        """
        self.raw_data_path = Path(raw_data_path)
        self.target_crs = target_crs
        
        # Initialize components
        self.shapefile_loader = ShapefileLoader(target_crs=target_crs)
        self.archive_extractor = ArchiveExtractor(temp_dir=temp_dir)
        self.data_validator = DataValidator(target_crs=target_crs)
        self.coordinate_transformer = CoordinateTransformer(target_crs=target_crs)
        
        # Storage for processed data
        self.processed_data: Dict[str, gpd.GeoDataFrame] = {}
        self.municipalities: List[Municipality] = []
        self.validation_results: Dict[str, ValidationResult] = {}
        
    def run_full_pipeline(self) -> Dict[str, Any]:
        """Run the complete ETL pipeline.
        
        Returns:
            Pipeline execution summary
        """
        logger.info("Starting full ETL pipeline")
        
        try:
            # Stage 1: Extract
            extraction_summary = self.extract_data()
            
            # Stage 2: Transform & Validate
            transformation_summary = self.transform_and_validate()
            
            # Stage 3: Load (create Municipality objects)
            load_summary = self.load_municipalities()
            
            # Generate final summary
            pipeline_summary = {
                "status": "success",
                "extraction": extraction_summary,
                "transformation": transformation_summary,
                "load": load_summary,
                "total_municipalities": len(self.municipalities),
                "datasets_processed": list(self.processed_data.keys())
            }
            
            logger.info("ETL pipeline completed successfully")
            return pipeline_summary
            
        except Exception as e:
            logger.error(f"ETL pipeline failed: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "municipalities_created": len(self.municipalities)
            }
            
    def extract_data(self) -> Dict[str, Any]:
        """Extract data from various sources.
        
        Returns:
            Extraction summary
        """
        logger.info("Stage 1: Data Extraction")
        
        extraction_summary = {
            "municipal_boundaries": None,
            "population_data": None,
            "cadastral_files": None,
            "archive_extractions": []
        }
        
        # Extract municipal boundaries
        muni_path = self.raw_data_path / "muni2024"
        if muni_path.exists():
            try:
                boundaries_gdf = self.shapefile_loader.load_municipal_boundaries(muni_path)
                self.processed_data["municipal_boundaries"] = boundaries_gdf
                extraction_summary["municipal_boundaries"] = {
                    "status": "success",
                    "records": len(boundaries_gdf),
                    "path": str(muni_path)
                }
                logger.info(f"Loaded {len(boundaries_gdf)} municipal boundaries")
            except Exception as e:
                logger.error(f"Failed to load municipal boundaries: {str(e)}")
                extraction_summary["municipal_boundaries"] = {
                    "status": "error",
                    "error": str(e)
                }
        else:
            logger.warning(f"Municipal boundaries directory not found: {muni_path}")
            
        # Extract population data
        pop_path = self.raw_data_path / "population"
        if pop_path.exists():
            try:
                population_gdf = self.shapefile_loader.load_population_data(pop_path)
                self.processed_data["population_data"] = population_gdf
                extraction_summary["population_data"] = {
                    "status": "success",
                    "records": len(population_gdf),
                    "path": str(pop_path)
                }
                logger.info(f"Loaded {len(population_gdf)} population records")
            except Exception as e:
                logger.error(f"Failed to load population data: {str(e)}")
                extraction_summary["population_data"] = {
                    "status": "error",
                    "error": str(e)
                }
        else:
            logger.warning(f"Population data directory not found: {pop_path}")
            
        # Extract cadastral files if needed
        cadastral_path = self.raw_data_path / "28_R_17012025_CAT"
        if cadastral_path.exists():
            try:
                extracted_files = self.archive_extractor.extract_cadastral_files(cadastral_path)
                extraction_summary["cadastral_files"] = {
                    "status": "success",
                    "files_extracted": len(extracted_files),
                    "path": str(cadastral_path)
                }
                logger.info(f"Extracted {len(extracted_files)} cadastral files")
            except Exception as e:
                logger.error(f"Failed to extract cadastral files: {str(e)}")
                extraction_summary["cadastral_files"] = {
                    "status": "error",
                    "error": str(e)
                }
                
        # Extract multi-part ZIP if exists
        zip_path = self.raw_data_path / "2025081200184626315_PETICION_DESCARGA_SHA"
        if zip_path.exists():
            try:
                extracted_files = self.archive_extractor.extract_multipart_zip(zip_path)
                extraction_summary["archive_extractions"].append({
                    "archive": str(zip_path),
                    "status": "success",
                    "files_extracted": len(extracted_files)
                })
                logger.info(f"Extracted {len(extracted_files)} files from multi-part archive")
            except Exception as e:
                logger.error(f"Failed to extract multi-part archive: {str(e)}")
                extraction_summary["archive_extractions"].append({
                    "archive": str(zip_path),
                    "status": "error",
                    "error": str(e)
                })
                
        return extraction_summary
        
    def transform_and_validate(self) -> Dict[str, Any]:
        """Transform and validate extracted data.
        
        Returns:
            Transformation and validation summary
        """
        logger.info("Stage 2: Data Transformation and Validation")
        
        transformation_summary = {
            "transformations": {},
            "validations": {},
            "consistency_check": None
        }
        
        # Transform and validate each dataset
        for dataset_name, gdf in self.processed_data.items():
            logger.info(f"Processing dataset: {dataset_name}")
            
            # Transform CRS if needed
            try:
                transformed_gdf = self.coordinate_transformer.transform_geodataframe(gdf)
                self.processed_data[dataset_name] = transformed_gdf
                
                transformation_summary["transformations"][dataset_name] = {
                    "status": "success",
                    "source_crs": str(gdf.crs) if gdf.crs else "None",
                    "target_crs": self.target_crs
                }
                
            except Exception as e:
                logger.error(f"Transformation failed for {dataset_name}: {str(e)}")
                transformation_summary["transformations"][dataset_name] = {
                    "status": "error",
                    "error": str(e)
                }
                continue
                
            # Validate dataset
            try:
                if dataset_name == "municipal_boundaries":
                    validation_result = self.data_validator.validate_municipal_boundaries(transformed_gdf)
                elif dataset_name == "population_data":
                    validation_result = self.data_validator.validate_population_data(transformed_gdf)
                else:
                    validation_result = self.data_validator.validate_geodataframe(transformed_gdf, dataset_name)
                    
                self.validation_results[dataset_name] = validation_result
                
                transformation_summary["validations"][dataset_name] = {
                    "is_valid": validation_result.is_valid,
                    "errors": len(validation_result.errors),
                    "warnings": len(validation_result.warnings)
                }
                
            except Exception as e:
                logger.error(f"Validation failed for {dataset_name}: {str(e)}")
                transformation_summary["validations"][dataset_name] = {
                    "status": "error",
                    "error": str(e)
                }
                
        # Cross-dataset consistency validation
        if ("municipal_boundaries" in self.processed_data and 
            "population_data" in self.processed_data):
            try:
                consistency_result = self.data_validator.validate_data_consistency(
                    self.processed_data["municipal_boundaries"],
                    self.processed_data["population_data"]
                )
                
                transformation_summary["consistency_check"] = {
                    "is_valid": consistency_result.is_valid,
                    "errors": len(consistency_result.errors),
                    "warnings": len(consistency_result.warnings)
                }
                
            except Exception as e:
                logger.error(f"Consistency validation failed: {str(e)}")
                transformation_summary["consistency_check"] = {
                    "status": "error",
                    "error": str(e)
                }
                
        return transformation_summary
        
    def load_municipalities(self) -> Dict[str, Any]:
        """Create Municipality objects from processed data.
        
        Returns:
            Load summary
        """
        logger.info("Stage 3: Loading Municipality Objects")
        
        load_summary = {
            "municipalities_created": 0,
            "status": "success",
            "errors": []
        }
        
        if "municipal_boundaries" not in self.processed_data:
            error_msg = "No municipal boundaries data available for loading"
            logger.error(error_msg)
            load_summary["status"] = "error"
            load_summary["errors"].append(error_msg)
            return load_summary
            
        try:
            boundaries_gdf = self.processed_data["municipal_boundaries"]
            population_gdf = self.processed_data.get("population_data")
            
            # Create Municipality objects
            self.municipalities = self.shapefile_loader.create_municipalities_from_boundaries(
                boundaries_gdf, population_gdf
            )
            
            load_summary["municipalities_created"] = len(self.municipalities)
            logger.info(f"Successfully created {len(self.municipalities)} Municipality objects")
            
        except Exception as e:
            error_msg = f"Failed to create Municipality objects: {str(e)}"
            logger.error(error_msg)
            load_summary["status"] = "error"
            load_summary["errors"].append(error_msg)
            
        return load_summary
        
    def get_municipalities(self) -> List[Municipality]:
        """Get list of created Municipality objects."""
        return self.municipalities
        
    def get_processed_data(self, dataset_name: Optional[str] = None) -> Union[gpd.GeoDataFrame, Dict[str, gpd.GeoDataFrame]]:
        """Get processed data.
        
        Args:
            dataset_name: Specific dataset name (optional)
            
        Returns:
            Single GeoDataFrame or dictionary of all datasets
        """
        if dataset_name:
            return self.processed_data.get(dataset_name)
        return self.processed_data
        
    def get_validation_results(self) -> Dict[str, ValidationResult]:
        """Get validation results for all datasets."""
        return self.validation_results
        
    def generate_pipeline_report(self) -> Dict[str, Any]:
        """Generate comprehensive pipeline execution report.
        
        Returns:
            Detailed pipeline report
        """
        # Generate validation report
        validation_items = [(name, result) for name, result in self.validation_results.items()]
        validation_report = self.data_validator.generate_validation_report(validation_items)
        
        # Generate transformation summary
        transformation_report = self.coordinate_transformer.get_transformation_summary()
        
        # Generate extraction summary
        extraction_report = self.archive_extractor.get_extraction_summary()
        
        return {
            "pipeline_status": "completed" if self.municipalities else "partial",
            "municipalities_created": len(self.municipalities),
            "datasets_processed": list(self.processed_data.keys()),
            "validation_report": validation_report,
            "transformation_report": transformation_report,
            "extraction_report": extraction_report,
            "data_summary": {
                dataset: {
                    "records": len(gdf),
                    "columns": list(gdf.columns),
                    "crs": str(gdf.crs),
                    "bounds": gdf.total_bounds.tolist()
                }
                for dataset, gdf in self.processed_data.items()
            }
        }
        
    def cleanup(self) -> None:
        """Clean up temporary files and clear caches."""
        logger.info("Cleaning up ETL coordinator")
        
        # Clear shapefile loader cache
        self.shapefile_loader.clear_cache()
        
        # Clean up extracted files
        self.archive_extractor.cleanup_extracted_files()
        
        # Clear processed data
        self.processed_data.clear()
        
        logger.info("ETL coordinator cleanup completed")
