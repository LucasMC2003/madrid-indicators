#!/usr/bin/env python3
"""
Dasymetric Model - Step 4: Generate Final Population Surface

Creates the final population surface with spatial metadata and export capabilities.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import from_bounds
from rasterio.crs import CRS
import logging
from typing import Dict, Tuple, Optional, List, Union
from dataclasses import dataclass
from pathlib import Path
import time
from shapely.geometry import Point, Polygon
from ..node import Node

logger = logging.getLogger(__name__)


@dataclass
class SurfaceMetadata:
    """Metadata for the population surface."""
    crs: str
    transform: rasterio.Affine
    bounds: Tuple[float, float, float, float]
    resolution: float
    grid_shape: Tuple[int, int]
    total_population: float
    max_density: float
    mean_density: float
    creation_time: str
    processing_parameters: Dict


@dataclass
class PopulationSurface:
    """Complete population surface with data and metadata."""
    population_grid: np.ndarray
    density_grid: np.ndarray
    metadata: SurfaceMetadata
    zone_statistics: Optional[pd.DataFrame] = None
    land_use_statistics: Optional[pd.DataFrame] = None


class PopulationSurfaceGenerator:
    """
    Generates final population surface from dasymetric redistribution results.
    
    This class implements Step 4 of the dasymetric algorithm:
    - Creates population density grids
    - Adds spatial reference information
    - Provides export capabilities for various formats
    - Generates summary statistics and visualizations
    """
    
    def __init__(self, target_crs: str = "EPSG:25830"):
        """
        Initialize surface generator.
        
        Args:
            target_crs: Target coordinate reference system
        """
        self.target_crs = target_crs
        
    def generate_surface(self, 
                        population_grid: np.ndarray,
                        bounds: Tuple[float, float, float, float],
                        resolution: float,
                        zone_statistics: Optional[pd.DataFrame] = None,
                        land_use_statistics: Optional[pd.DataFrame] = None,
                        processing_parameters: Optional[Dict] = None) -> PopulationSurface:
        """
        Generate complete population surface with metadata.
        
        Args:
            population_grid: Grid with population counts per cell
            bounds: Spatial bounds (minx, miny, maxx, maxy)
            resolution: Grid resolution in map units
            zone_statistics: Statistics from redistribution process
            land_use_statistics: Land use distribution statistics
            processing_parameters: Parameters used in processing
            
        Returns:
            PopulationSurface object with data and metadata
        """
        logger.info("Generating final population surface...")
        start_time = time.time()
        
        # Calculate cell area
        cell_area_m2 = resolution * resolution
        
        # Generate density grid (people per km²)
        density_grid = self._calculate_density_grid(population_grid, cell_area_m2)
        
        # Create spatial transform
        transform = from_bounds(*bounds, population_grid.shape[1], population_grid.shape[0])
        
        # Calculate statistics
        total_population = np.sum(population_grid)
        max_density = np.max(density_grid)
        mean_density = np.mean(density_grid[density_grid > 0]) if np.any(density_grid > 0) else 0
        
        # Create metadata
        metadata = SurfaceMetadata(
            crs=self.target_crs,
            transform=transform,
            bounds=bounds,
            resolution=resolution,
            grid_shape=population_grid.shape,
            total_population=total_population,
            max_density=max_density,
            mean_density=mean_density,
            creation_time=pd.Timestamp.now().isoformat(),
            processing_parameters=processing_parameters or {}
        )
        
        # Create surface object
        surface = PopulationSurface(
            population_grid=population_grid,
            density_grid=density_grid,
            metadata=metadata,
            zone_statistics=zone_statistics,
            land_use_statistics=land_use_statistics
        )
        
        processing_time = time.time() - start_time
        logger.info(f"Population surface generated in {processing_time:.2f} seconds")
        logger.info(f"Total population: {total_population:,.0f}")
        logger.info(f"Max density: {max_density:,.1f} people/km²")
        
        return surface
    
    def _calculate_density_grid(self, population_grid: np.ndarray, 
                              cell_area_m2: float) -> np.ndarray:
        """
        Calculate population density grid in people per km².
        
        Args:
            population_grid: Grid with population counts
            cell_area_m2: Cell area in square meters
            
        Returns:
            Density grid in people per km²
        """
        cell_area_km2 = cell_area_m2 / 1_000_000
        density_grid = population_grid / cell_area_km2
        
        # Handle division by zero and infinite values
        density_grid = np.where(np.isfinite(density_grid), density_grid, 0)
        
        return density_grid
    
    def export_geotiff(self, surface: PopulationSurface, 
                      output_path: str, 
                      data_type: str = 'population') -> str:
        """
        Export population surface as GeoTIFF.
        
        Args:
            surface: PopulationSurface object
            output_path: Output file path
            data_type: Type of data to export ('population' or 'density')
            
        Returns:
            Path to exported file
        """
        logger.info(f"Exporting {data_type} surface to GeoTIFF: {output_path}")
        
        # Select data to export
        if data_type == 'population':
            data = surface.population_grid.astype(np.float32)
            nodata_value = 0
        elif data_type == 'density':
            data = surface.density_grid.astype(np.float32)
            nodata_value = 0
        else:
            raise ValueError(f"Invalid data_type: {data_type}")
        
        # Create output directory
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Write GeoTIFF
        with rasterio.open(
            output_path,
            'w',
            driver='GTiff',
            height=data.shape[0],
            width=data.shape[1],
            count=1,
            dtype=data.dtype,
            crs=surface.metadata.crs,
            transform=surface.metadata.transform,
            nodata=nodata_value,
            compress='lzw'
        ) as dst:
            dst.write(data, 1)
            
            # Add metadata
            dst.update_tags(
                TITLE=f"Dasymetric {data_type.title()} Surface",
                DESCRIPTION=f"Population {data_type} from dasymetric mapping",
                CREATION_TIME=surface.metadata.creation_time,
                TOTAL_POPULATION=str(surface.metadata.total_population),
                RESOLUTION=str(surface.metadata.resolution),
                CRS=surface.metadata.crs
            )
        
        logger.info(f"GeoTIFF exported successfully: {output_path}")
        return output_path
    
    def export_vector_grid(self, surface: PopulationSurface, 
                          output_path: str,
                          min_population: float = 0.1) -> str:
        """
        Export population surface as vector grid (polygons).
        
        Args:
            surface: PopulationSurface object
            output_path: Output file path
            min_population: Minimum population to include in output
            
        Returns:
            Path to exported file
        """
        logger.info(f"Exporting vector grid: {output_path}")
        
        # Get grid cells with population above threshold
        pop_mask = surface.population_grid >= min_population
        rows, cols = np.where(pop_mask)
        
        if len(rows) == 0:
            logger.warning("No cells meet minimum population threshold")
            return output_path
        
        # Create cell geometries
        from shapely.geometry import box
        
        geometries = []
        populations = []
        densities = []
        cell_ids = []
        
        transform = surface.metadata.transform
        
        for i, (row, col) in enumerate(zip(rows, cols)):
            # Calculate cell bounds
            minx = transform.c + col * transform.a
            maxx = minx + transform.a
            maxy = transform.f + row * transform.e
            miny = maxy + transform.e
            
            # Create polygon
            geom = box(minx, miny, maxx, maxy)
            
            geometries.append(geom)
            populations.append(surface.population_grid[row, col])
            densities.append(surface.density_grid[row, col])
            cell_ids.append(f"{row}_{col}")
        
        # Create GeoDataFrame
        gdf = gpd.GeoDataFrame({
            'cell_id': cell_ids,
            'population': populations,
            'density_km2': densities,
            'row': rows,
            'col': cols
        }, geometry=geometries, crs=surface.metadata.crs)
        
        # Create output directory
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Export
        gdf.to_file(output_path)
        
        logger.info(f"Vector grid exported: {len(gdf)} cells to {output_path}")
        return output_path
    
    def export_summary_statistics(self, surface: PopulationSurface, 
                                output_path: str) -> str:
        """
        Export comprehensive summary statistics.
        
        Args:
            surface: PopulationSurface object
            output_path: Output file path
            
        Returns:
            Path to exported file
        """
        logger.info(f"Exporting summary statistics: {output_path}")
        
        # Create summary dictionary
        summary = {
            'metadata': {
                'crs': surface.metadata.crs,
                'bounds': surface.metadata.bounds,
                'resolution_m': surface.metadata.resolution,
                'grid_shape': surface.metadata.grid_shape,
                'creation_time': surface.metadata.creation_time,
                'total_cells': surface.metadata.grid_shape[0] * surface.metadata.grid_shape[1]
            },
            'population_statistics': {
                'total_population': float(surface.metadata.total_population),
                'populated_cells': int(np.sum(surface.population_grid > 0)),
                'max_cell_population': float(np.max(surface.population_grid)),
                'mean_cell_population': float(np.mean(surface.population_grid[surface.population_grid > 0])) if np.any(surface.population_grid > 0) else 0,
                'median_cell_population': float(np.median(surface.population_grid[surface.population_grid > 0])) if np.any(surface.population_grid > 0) else 0
            },
            'density_statistics': {
                'max_density_km2': float(surface.metadata.max_density),
                'mean_density_km2': float(surface.metadata.mean_density),
                'median_density_km2': float(np.median(surface.density_grid[surface.density_grid > 0])) if np.any(surface.density_grid > 0) else 0
            }
        }
        
        # Add zone statistics if available
        if (surface.zone_statistics is not None and 
            len(surface.zone_statistics) > 0 and 
            'input_population' in surface.zone_statistics.columns):
            zone_stats = surface.zone_statistics
            summary['zone_statistics'] = {
                'total_zones': len(zone_stats),
                'zones_with_population': len(zone_stats[zone_stats['input_population'] > 0]),
                'average_conservation_ratio': float(zone_stats['conservation_ratio'].mean()),
                'min_conservation_ratio': float(zone_stats['conservation_ratio'].min()),
                'max_conservation_ratio': float(zone_stats['conservation_ratio'].max()),
                'redistribution_methods': zone_stats['redistribution_method'].value_counts().to_dict()
            }
        else:
            summary['zone_statistics'] = {
                'total_zones': 0,
                'zones_with_population': 0,
                'average_conservation_ratio': 1.0,
                'min_conservation_ratio': 1.0,
                'max_conservation_ratio': 1.0,
                'redistribution_methods': {}
            }
        
        # Add land use statistics if available
        if surface.land_use_statistics is not None:
            lu_stats = surface.land_use_statistics
            summary['land_use_statistics'] = {
                'total_land_use_classes': len(lu_stats),
                'inhabited_classes': len(lu_stats[lu_stats['is_inhabited']]),
                'top_weighted_classes': lu_stats.head(5)[['land_use', 'weight', 'percentage']].to_dict('records')
            }
        
        # Create output directory
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Export as JSON
        import json
        with open(output_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"Summary statistics exported: {output_path}")
        return output_path
    
    def create_population_contours(self, surface: PopulationSurface,
                                 contour_levels: Optional[List[float]] = None) -> gpd.GeoDataFrame:
        """
        Create population density contours.
        
        Args:
            surface: PopulationSurface object
            contour_levels: Density levels for contours (people/km²)
            
        Returns:
            GeoDataFrame with contour polygons
        """
        try:
            import matplotlib.pyplot as plt
            from matplotlib.path import Path as MplPath
            from shapely.geometry import Polygon
        except ImportError:
            logger.error("matplotlib required for contour generation")
            raise
        
        if contour_levels is None:
            # Auto-generate contour levels
            max_density = surface.metadata.max_density
            contour_levels = [max_density * i / 10 for i in range(1, 11)]
        
        logger.info(f"Creating contours for {len(contour_levels)} levels")
        
        # Create coordinate grids
        transform = surface.metadata.transform
        height, width = surface.density_grid.shape
        
        x = np.linspace(transform.c, transform.c + width * transform.a, width)
        y = np.linspace(transform.f, transform.f + height * transform.e, height)
        X, Y = np.meshgrid(x, y)
        
        # Generate contours
        fig, ax = plt.subplots(figsize=(1, 1))
        cs = ax.contour(X, Y, surface.density_grid, levels=contour_levels)
        plt.close(fig)
        
        # Convert contours to polygons
        contour_polygons = []
        contour_levels_out = []
        
        for i, collection in enumerate(cs.collections):
            level = contour_levels[i]
            for path in collection.get_paths():
                if len(path.vertices) >= 3:  # Valid polygon
                    try:
                        polygon = Polygon(path.vertices)
                        if polygon.is_valid:
                            contour_polygons.append(polygon)
                            contour_levels_out.append(level)
                    except Exception as e:
                        logger.warning(f"Invalid contour polygon at level {level}: {e}")
        
        # Create GeoDataFrame
        if contour_polygons:
            gdf = gpd.GeoDataFrame({
                'density_level': contour_levels_out,
                'area_km2': [geom.area / 1_000_000 for geom in contour_polygons]
            }, geometry=contour_polygons, crs=surface.metadata.crs)
        else:
            # Empty GeoDataFrame
            gdf = gpd.GeoDataFrame(columns=['density_level', 'area_km2'], 
                                 geometry=[], crs=surface.metadata.crs)
        
        logger.info(f"Created {len(gdf)} contour polygons")
        return gdf
    
    def validate_surface(self, surface: PopulationSurface) -> Dict[str, bool]:
        """
        Validate the population surface for common issues.
        
        Args:
            surface: PopulationSurface object
            
        Returns:
            Dictionary of validation results
        """
        validation_results = {}
        
        # Check for negative values
        validation_results['no_negative_population'] = not np.any(surface.population_grid < 0)
        validation_results['no_negative_density'] = not np.any(surface.density_grid < 0)
        
        # Check for infinite or NaN values
        validation_results['finite_population'] = np.all(np.isfinite(surface.population_grid))
        validation_results['finite_density'] = np.all(np.isfinite(surface.density_grid))
        
        # Check grid consistency
        validation_results['consistent_grid_shape'] = (
            surface.population_grid.shape == surface.density_grid.shape
        )
        
        # Check metadata consistency
        expected_cells = surface.metadata.grid_shape[0] * surface.metadata.grid_shape[1]
        actual_cells = surface.population_grid.size
        validation_results['metadata_shape_consistent'] = (expected_cells == actual_cells)
        
        # Check population conservation (if zone statistics available)
        if (surface.zone_statistics is not None and 
            len(surface.zone_statistics) > 0 and 
            'input_population' in surface.zone_statistics.columns):
            total_input = surface.zone_statistics['input_population'].sum()
            total_output = surface.zone_statistics['output_population'].sum()
            conservation_ratio = total_output / total_input if total_input > 0 else 1.0
            validation_results['good_population_conservation'] = conservation_ratio >= 0.95
        else:
            validation_results['good_population_conservation'] = True  # No data to validate
        
        # Overall validation
        validation_results['overall_valid'] = all(validation_results.values())
        
        # Log validation results
        failed_checks = [k for k, v in validation_results.items() if not v and k != 'overall_valid']
        if failed_checks:
            logger.warning(f"Surface validation failed: {failed_checks}")
        else:
            logger.info("Surface validation passed all checks")
        
        return validation_results
    
    def generate_nodes_from_surface(self, surface: PopulationSurface, 
                                   municipality_id: str, 
                                   min_population: float = 1.0) -> List[Node]:
        """
        Generate Node class instances from population surface grid.
        
        Args:
            surface: PopulationSurface object
            municipality_id: Municipality identifier
            min_population: Minimum population threshold for node creation
            
        Returns:
            List of Node instances
        """
        logger.info(f"Generating nodes from population surface (min_pop: {min_population})")
        
        nodes = []
        population_grid = surface.population_grid
        transform = surface.metadata.transform
        cell_size = surface.metadata.resolution
        
        # Get populated cells
        populated_mask = population_grid >= min_population
        populated_rows, populated_cols = np.where(populated_mask)
        
        logger.info(f"Found {len(populated_rows)} populated cells")
        
        for i, (row, col) in enumerate(zip(populated_rows, populated_cols)):
            population = float(population_grid[row, col])
            
            # Calculate cell center coordinates
            x, y = rasterio.transform.xy(transform, row, col, offset='center')
            nucleus = Point(x, y)
            
            # Create cell polygon (extension)
            cell_bounds = rasterio.transform.xy(transform, 
                                              [row - 0.5, row + 0.5, row + 0.5, row - 0.5, row - 0.5],
                                              [col - 0.5, col - 0.5, col + 0.5, col + 0.5, col - 0.5])
            extension = Polygon(zip(cell_bounds[0], cell_bounds[1]))
            
            # Calculate area in km²
            area_km2 = (cell_size * cell_size) / 1_000_000
            
            # Calculate population density
            population_density = population / area_km2 if area_km2 > 0 else 0.0
            
            # Determine terrain based on population density
            if population_density > 5000:
                terrain = 'high_density_residential'
                terrain_confidence = 0.8
            elif population_density > 1000:
                terrain = 'medium_density_residential'
                terrain_confidence = 0.7
            elif population_density > 100:
                terrain = 'low_density_residential'
                terrain_confidence = 0.6
            else:
                terrain = 'mixed_use'
                terrain_confidence = 0.5
            
            # Create Node instance
            node = Node(
                municipality_id=municipality_id,
                node_id=f"dasy_{row:04d}_{col:04d}",
                model_type='dasymetric',
                nucleus=nucleus,
                extension=extension,
                area=area_km2,
                population=int(population),
                population_density=population_density,
                terrain=terrain,
                terrain_confidence=terrain_confidence,
                generation_parameters={
                    'grid_row': int(row),
                    'grid_col': int(col),
                    'cell_size_m': cell_size,
                    'min_population_threshold': min_population
                },
                quality_score=min(1.0, population / 100.0)  # Quality based on population
            )
            
            nodes.append(node)
        
        logger.info(f"Generated {len(nodes)} nodes from population surface")
        return nodes
    
    def export_nodes_csv(self, nodes: List[Node], output_path: str) -> str:
        """
        Export nodes to CSV file.
        
        Args:
            nodes: List of Node instances
            output_path: Output file path
            
        Returns:
            Path to exported CSV file
        """
        logger.info(f"Exporting {len(nodes)} nodes to CSV: {output_path}")
        
        # Convert nodes to DataFrame
        data = []
        for node in nodes:
            row = node.to_dict()
            # Add extension geometry info
            row['extension_area_m2'] = node.extension.area
            row['extension_centroid_x'] = node.extension.centroid.x
            row['extension_centroid_y'] = node.extension.centroid.y
            data.append(row)
        
        df = pd.DataFrame(data)
        
        # Reorder columns for better readability
        column_order = [
            'municipality_id', 'node_id', 'full_node_id', 'model_type',
            'nucleus_x', 'nucleus_y', 'area', 'population', 'population_density',
            'terrain', 'terrain_confidence', 'quality_score', 'is_populated',
            'extension_area_m2', 'extension_centroid_x', 'extension_centroid_y',
            'generation_parameters'
        ]
        
        # Ensure all columns exist
        for col in column_order:
            if col not in df.columns:
                df[col] = None
        
        df = df[column_order]
        
        # Export to CSV
        df.to_csv(output_path, index=False)
        
        logger.info(f"Nodes CSV exported successfully: {output_path}")
        return output_path


def generate_population_surface_simple(population_grid: np.ndarray,
                                      bounds: Tuple[float, float, float, float],
                                      resolution: float,
                                      crs: str = "EPSG:25830") -> PopulationSurface:
    """
    Simplified function to generate population surface.
    
    Args:
        population_grid: Grid with population counts
        bounds: Spatial bounds (minx, miny, maxx, maxy)
        resolution: Grid resolution in map units
        crs: Coordinate reference system
        
    Returns:
        PopulationSurface object
    """
    generator = PopulationSurfaceGenerator(target_crs=crs)
    return generator.generate_surface(population_grid, bounds, resolution)


if __name__ == "__main__":
    # Test the surface generator with synthetic data
    logger.setLevel(logging.INFO)
    
    # Create test population grid
    population_grid = np.array([
        [0, 100, 200, 0],
        [50, 300, 150, 0],
        [0, 0, 0, 0],
        [25, 75, 0, 0]
    ], dtype=np.float64)
    
    # Test bounds and resolution
    bounds = (400000, 4400000, 404000, 4404000)  # UTM coordinates
    resolution = 1000  # 1km resolution
    
    # Generate surface
    generator = PopulationSurfaceGenerator()
    surface = generator.generate_surface(population_grid, bounds, resolution)
    
    print(f"Total population: {surface.metadata.total_population}")
    print(f"Max density: {surface.metadata.max_density:.1f} people/km²")
    print(f"Grid shape: {surface.metadata.grid_shape}")
    
    # Validate surface
    validation = generator.validate_surface(surface)
    print(f"Validation passed: {validation['overall_valid']}")
    
    # Test export (commented out to avoid file creation in test)
    # generator.export_geotiff(surface, "/tmp/test_population.tif", "population")
    # generator.export_summary_statistics(surface, "/tmp/test_summary.json")
