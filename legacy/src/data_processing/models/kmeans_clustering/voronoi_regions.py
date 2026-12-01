#!/usr/bin/env python3
"""
Voronoi Regions Generation Module

Implements efficient Voronoi tessellation for K-means clustering results.
Creates spatial influence zones for each cluster centroid, clipped to administrative boundaries.
"""

import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon, Point, MultiPolygon
from shapely.ops import unary_union
from scipy.spatial import Voronoi
from typing import Tuple, Optional, List, Dict
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class VoronoiResult:
    """Results from Voronoi regions generation"""
    voronoi_regions: gpd.GeoDataFrame
    clipped_regions: gpd.GeoDataFrame
    centroids_gdf: gpd.GeoDataFrame
    total_area_covered: float
    boundary_geometry: Polygon
    n_regions: int
    processing_time: float

class VoronoiRegionsGenerator:
    """
    Generates Voronoi regions (influence zones) for K-means clustering centroids.
    
    Mathematical formulation:
    For centroids M = {μ₁, μ₂, ..., μₖ}, the Voronoi cell Rⱼ is:
    Rⱼ = {x | ||x - μⱼ|| ≤ ||x - μᵢ|| for all i ≠ j}
    
    Features:
    - Efficient Voronoi tessellation using scipy.spatial.Voronoi
    - Administrative boundary clipping
    - Proper handling of infinite regions
    - Area and coverage statistics
    """
    
    def __init__(self, buffer_factor: float = 0.1):
        """
        Initialize Voronoi regions generator.
        
        Args:
            buffer_factor: Buffer factor for extending computation bounds
        """
        self.buffer_factor = buffer_factor
    
    def generate_voronoi_regions(self,
                                centroids: np.ndarray,
                                boundary_geometry: Optional[Polygon] = None,
                                coordinate_bounds: Optional[Tuple[float, float, float, float]] = None,
                                cluster_info: Optional[Dict] = None) -> VoronoiResult:
        """
        Generate Voronoi regions for given centroids.
        
        Args:
            centroids: Array of centroid coordinates (k, 2)
            boundary_geometry: Administrative boundary for clipping
            coordinate_bounds: (minx, miny, maxx, maxy) for computation bounds
            cluster_info: Additional cluster information (sizes, populations, etc.)
            
        Returns:
            VoronoiResult with Voronoi regions and statistics
        """
        import time
        start_time = time.time()
        
        logger.info(f"Generating Voronoi regions for {len(centroids)} centroids")
        
        if len(centroids) < 2:
            raise ValueError("At least 2 centroids required for Voronoi tessellation")
        
        # Step 1: Determine computation bounds
        if coordinate_bounds is None:
            coordinate_bounds = self._calculate_bounds_from_centroids(centroids)
        
        # Step 2: Create boundary geometry if not provided
        if boundary_geometry is None:
            boundary_geometry = self._create_bounding_box(coordinate_bounds)
        
        # Step 3: Generate Voronoi diagram
        voronoi_diagram = self._compute_voronoi_diagram(centroids, coordinate_bounds)
        
        # Step 4: Convert Voronoi regions to polygons
        voronoi_regions_gdf = self._create_voronoi_polygons(
            voronoi_diagram, centroids, coordinate_bounds, cluster_info
        )
        
        # Step 5: Clip regions to administrative boundary
        clipped_regions_gdf = self._clip_regions_to_boundary(
            voronoi_regions_gdf, boundary_geometry
        )
        
        # Step 6: Create centroids GeoDataFrame
        centroids_gdf = self._create_centroids_geodataframe(centroids, cluster_info)
        
        # Step 7: Calculate statistics
        total_area = clipped_regions_gdf.geometry.area.sum()
        processing_time = time.time() - start_time
        
        logger.info(f"Voronoi regions generated in {processing_time:.2f} seconds")
        logger.info(f"Total area covered: {total_area/1_000_000:.2f} km²")
        
        return VoronoiResult(
            voronoi_regions=voronoi_regions_gdf,
            clipped_regions=clipped_regions_gdf,
            centroids_gdf=centroids_gdf,
            total_area_covered=total_area,
            boundary_geometry=boundary_geometry,
            n_regions=len(centroids),
            processing_time=processing_time
        )
    
    def _calculate_bounds_from_centroids(self, centroids: np.ndarray) -> Tuple[float, float, float, float]:
        """Calculate computation bounds from centroids with buffer"""
        minx, miny = centroids.min(axis=0)
        maxx, maxy = centroids.max(axis=0)
        
        # Add buffer for computation
        width = maxx - minx
        height = maxy - miny
        buffer_x = width * self.buffer_factor
        buffer_y = height * self.buffer_factor
        
        return (minx - buffer_x, miny - buffer_y, maxx + buffer_x, maxy + buffer_y)
    
    def _create_bounding_box(self, bounds: Tuple[float, float, float, float]) -> Polygon:
        """Create bounding box polygon from bounds"""
        minx, miny, maxx, maxy = bounds
        return Polygon([
            (minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy), (minx, miny)
        ])
    
    def _compute_voronoi_diagram(self,
                                centroids: np.ndarray,
                                bounds: Tuple[float, float, float, float]) -> Voronoi:
        """Compute Voronoi diagram using scipy"""
        
        # Add boundary points to handle infinite regions
        minx, miny, maxx, maxy = bounds
        boundary_points = np.array([
            [minx, miny], [maxx, miny], [maxx, maxy], [minx, maxy],
            [minx, (miny + maxy) / 2], [maxx, (miny + maxy) / 2],
            [(minx + maxx) / 2, miny], [(minx + maxx) / 2, maxy]
        ])
        
        # Combine centroids with boundary points
        all_points = np.vstack([centroids, boundary_points])
        
        # Compute Voronoi diagram
        voronoi = Voronoi(all_points)
        
        logger.debug(f"Voronoi diagram computed with {len(voronoi.vertices)} vertices")
        
        return voronoi
    
    def _create_voronoi_polygons(self,
                                voronoi: Voronoi,
                                centroids: np.ndarray,
                                bounds: Tuple[float, float, float, float],
                                cluster_info: Optional[Dict] = None) -> gpd.GeoDataFrame:
        """Convert Voronoi diagram to polygon GeoDataFrame"""
        
        polygons = []
        cluster_ids = []
        centroid_coords = []
        
        # Only process regions for original centroids (not boundary points)
        n_centroids = len(centroids)
        
        for i in range(n_centroids):
            region_index = voronoi.point_region[i]
            vertex_indices = voronoi.regions[region_index]
            
            if len(vertex_indices) == 0 or -1 in vertex_indices:
                # Handle infinite regions by clipping to bounds
                polygon = self._handle_infinite_region(voronoi, i, bounds)
            else:
                # Create polygon from vertices
                vertices = voronoi.vertices[vertex_indices]
                if len(vertices) >= 3:
                    polygon = Polygon(vertices)
                else:
                    # Fallback: create small circle around centroid
                    polygon = Point(centroids[i]).buffer(100)
            
            polygons.append(polygon)
            cluster_ids.append(i)
            centroid_coords.append(centroids[i])
        
        # Create GeoDataFrame
        data = {
            'cluster_id': cluster_ids,
            'centroid_x': [coord[0] for coord in centroid_coords],
            'centroid_y': [coord[1] for coord in centroid_coords],
            'region_area_m2': [poly.area for poly in polygons]
        }
        
        # Add cluster information if provided
        if cluster_info:
            for key, values in cluster_info.items():
                if len(values) == n_centroids:
                    data[key] = values
        
        gdf = gpd.GeoDataFrame(data, geometry=polygons, crs='EPSG:25830')
        
        logger.debug(f"Created {len(gdf)} Voronoi polygons")
        
        return gdf
    
    def _handle_infinite_region(self,
                               voronoi: Voronoi,
                               point_index: int,
                               bounds: Tuple[float, float, float, float]) -> Polygon:
        """Handle infinite Voronoi regions by clipping to bounds"""
        
        minx, miny, maxx, maxy = bounds
        bounding_box = Polygon([
            (minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy), (minx, miny)
        ])
        
        # Create a large polygon around the point and intersect with bounds
        point = voronoi.points[point_index]
        large_polygon = Point(point).buffer(max(maxx - minx, maxy - miny))
        
        # Find neighboring regions to create proper boundaries
        region_index = voronoi.point_region[point_index]
        vertex_indices = voronoi.regions[region_index]
        
        if vertex_indices and -1 not in vertex_indices:
            vertices = voronoi.vertices[vertex_indices]
            if len(vertices) >= 3:
                try:
                    polygon = Polygon(vertices)
                    return polygon.intersection(bounding_box)
                except:
                    pass
        
        # Fallback: intersection with bounding box
        return large_polygon.intersection(bounding_box)
    
    def _clip_regions_to_boundary(self,
                                 voronoi_gdf: gpd.GeoDataFrame,
                                 boundary: Polygon) -> gpd.GeoDataFrame:
        """Clip Voronoi regions to administrative boundary"""
        
        logger.info("Clipping Voronoi regions to administrative boundary")
        
        clipped_geometries = []
        clipped_areas = []
        
        for idx, row in voronoi_gdf.iterrows():
            try:
                # Clip region to boundary
                clipped_geom = row.geometry.intersection(boundary)
                
                # Handle MultiPolygon results
                if isinstance(clipped_geom, MultiPolygon):
                    # Take the largest polygon
                    clipped_geom = max(clipped_geom.geoms, key=lambda p: p.area)
                
                # Ensure we have a valid polygon
                if clipped_geom.is_empty or not isinstance(clipped_geom, Polygon):
                    # Fallback: create small buffer around centroid
                    centroid_point = Point(row.centroid_x, row.centroid_y)
                    clipped_geom = centroid_point.buffer(50).intersection(boundary)
                
                clipped_geometries.append(clipped_geom)
                clipped_areas.append(clipped_geom.area)
                
            except Exception as e:
                logger.warning(f"Failed to clip region {idx}: {e}")
                # Fallback geometry
                centroid_point = Point(row.centroid_x, row.centroid_y)
                fallback_geom = centroid_point.buffer(50).intersection(boundary)
                clipped_geometries.append(fallback_geom)
                clipped_areas.append(fallback_geom.area)
        
        # Create new GeoDataFrame with clipped geometries
        clipped_gdf = voronoi_gdf.copy()
        clipped_gdf.geometry = clipped_geometries
        clipped_gdf['clipped_area_m2'] = clipped_areas
        clipped_gdf['clipped_area_km2'] = [area / 1_000_000 for area in clipped_areas]
        
        logger.info(f"Clipped {len(clipped_gdf)} regions to boundary")
        
        return clipped_gdf
    
    def _create_centroids_geodataframe(self,
                                     centroids: np.ndarray,
                                     cluster_info: Optional[Dict] = None) -> gpd.GeoDataFrame:
        """Create GeoDataFrame for centroids"""
        
        geometries = [Point(x, y) for x, y in centroids]
        
        data = {
            'cluster_id': range(len(centroids)),
            'centroid_x': centroids[:, 0],
            'centroid_y': centroids[:, 1]
        }
        
        # Add cluster information if provided
        if cluster_info:
            for key, values in cluster_info.items():
                if len(values) == len(centroids):
                    data[key] = values
        
        return gpd.GeoDataFrame(data, geometry=geometries, crs='EPSG:25830')
    
    def calculate_coverage_statistics(self, result: VoronoiResult) -> Dict:
        """Calculate comprehensive coverage statistics"""
        
        stats = {
            'n_regions': result.n_regions,
            'total_boundary_area_km2': result.boundary_geometry.area / 1_000_000,
            'total_covered_area_km2': result.total_area_covered / 1_000_000,
            'coverage_ratio': result.total_area_covered / result.boundary_geometry.area,
            'processing_time_seconds': result.processing_time
        }
        
        # Region-specific statistics
        if not result.clipped_regions.empty:
            areas_km2 = result.clipped_regions['clipped_area_km2']
            stats.update({
                'mean_region_area_km2': float(areas_km2.mean()),
                'median_region_area_km2': float(areas_km2.median()),
                'std_region_area_km2': float(areas_km2.std()),
                'min_region_area_km2': float(areas_km2.min()),
                'max_region_area_km2': float(areas_km2.max()),
                'region_areas_km2': areas_km2.tolist()
            })
        
        # Population-based statistics if available
        if 'cluster_population' in result.clipped_regions.columns:
            populations = result.clipped_regions['cluster_population']
            areas = result.clipped_regions['clipped_area_km2']
            densities = populations / areas
            
            stats.update({
                'total_population': int(populations.sum()),
                'mean_population_density_per_km2': float(densities.mean()),
                'population_densities_per_km2': densities.tolist()
            })
        
        return stats
    
    def validate_voronoi_result(self, result: VoronoiResult) -> Dict[str, bool]:
        """Validate Voronoi tessellation result"""
        
        validations = {}
        
        # Basic validations
        validations['has_regions'] = len(result.voronoi_regions) > 0
        validations['has_clipped_regions'] = len(result.clipped_regions) > 0
        validations['regions_count_match'] = len(result.voronoi_regions) == len(result.clipped_regions)
        
        # Geometry validations
        validations['all_regions_valid'] = all(
            geom.is_valid for geom in result.clipped_regions.geometry
        )
        validations['no_empty_regions'] = not any(
            geom.is_empty for geom in result.clipped_regions.geometry
        )
        
        # Coverage validation
        total_boundary_area = result.boundary_geometry.area
        coverage_ratio = result.total_area_covered / total_boundary_area
        validations['reasonable_coverage'] = 0.8 <= coverage_ratio <= 1.2
        
        # Area consistency
        if 'clipped_area_m2' in result.clipped_regions.columns:
            calculated_total = result.clipped_regions['clipped_area_m2'].sum()
            validations['area_consistency'] = abs(calculated_total - result.total_area_covered) < 1000
        
        # Overall validation
        validations['overall_valid'] = all(validations.values())
        
        if not validations['overall_valid']:
            logger.warning("Voronoi result validation failed")
            for key, value in validations.items():
                if not value:
                    logger.warning(f"  - {key}: FAILED")
        
        return validations
    
    def export_voronoi_results(self,
                              result: VoronoiResult,
                              output_dir: str,
                              export_formats: List[str] = None) -> Dict[str, str]:
        """Export Voronoi results in multiple formats"""
        
        if export_formats is None:
            export_formats = ['geojson', 'shapefile', 'csv']
        
        from pathlib import Path
        import json
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = {}
        
        # Export clipped regions
        if 'geojson' in export_formats:
            geojson_path = output_dir / "voronoi_regions.geojson"
            result.clipped_regions.to_file(geojson_path, driver='GeoJSON')
            exported_files['regions_geojson'] = str(geojson_path)
        
        if 'shapefile' in export_formats:
            shp_path = output_dir / "voronoi_regions.shp"
            result.clipped_regions.to_file(shp_path)
            exported_files['regions_shapefile'] = str(shp_path)
        
        # Export centroids
        if 'geojson' in export_formats:
            centroids_path = output_dir / "cluster_centroids.geojson"
            result.centroids_gdf.to_file(centroids_path, driver='GeoJSON')
            exported_files['centroids_geojson'] = str(centroids_path)
        
        # Export statistics as CSV
        if 'csv' in export_formats:
            csv_path = output_dir / "voronoi_statistics.csv"
            stats_df = result.clipped_regions.drop('geometry', axis=1)
            stats_df.to_csv(csv_path, index=False)
            exported_files['statistics_csv'] = str(csv_path)
        
        # Export summary statistics
        summary_path = output_dir / "voronoi_summary.json"
        summary_stats = self.calculate_coverage_statistics(result)
        with open(summary_path, 'w') as f:
            json.dump(summary_stats, f, indent=2, default=str)
        exported_files['summary_json'] = str(summary_path)
        
        logger.info(f"Exported {len(exported_files)} Voronoi result files")
        
        return exported_files
