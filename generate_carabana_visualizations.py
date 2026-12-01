#!/usr/bin/env python3
"""
Carabaña Municipality Visualization Generation Script

Generates comprehensive visualizations and metrics evaluation for Carabaña
spatial population distribution models (K-means and SCHAC2) using the
evaluation framework.
"""

import logging
import sys
from pathlib import Path
import pandas as pd
import geopandas as gpd
import numpy as np
from typing import Dict, Tuple, Any
from shapely.geometry import Point

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from indicator_engine.evaluation.proximity_indicator import ProximityIndicator
from indicator_engine.evaluation.surface_generator import GridSurfaceGenerator, NodeSurfaceGenerator
from indicator_engine.evaluation.surface_normalizer import SurfaceNormalizer
from indicator_engine.evaluation.metrics_calculator import MetricsCalculator
from indicator_engine.evaluation.visualization_framework import EvaluationVisualizer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_carabana_data():
    """Load Carabaña model data"""
    logger.info("Loading Carabaña model data...")
    
    # Load dasymetric data
    dasymetric_path = Path("results_Carabaña/dasymetric_nodes.csv")
    dasymetric_df = pd.read_csv(dasymetric_path)
    
    # Convert to GeoDataFrame
    dasymetric_gdf = gpd.GeoDataFrame(
        dasymetric_df,
        geometry=gpd.points_from_xy(dasymetric_df.nucleus_x, dasymetric_df.nucleus_y),
        crs="EPSG:25830"
    )
    
    # Load K-means data
    kmeans_path = Path("results_Carabaña/kmeans_clusters.csv")
    kmeans_df = pd.read_csv(kmeans_path)
    
    # Convert to GeoDataFrame
    kmeans_gdf = gpd.GeoDataFrame(
        kmeans_df,
        geometry=gpd.points_from_xy(kmeans_df.nucleus_x, kmeans_df.nucleus_y),
        crs="EPSG:25830"
    )
    
    # Load SCHAC2 data
    schac2_path = Path("results_Carabaña/schac2_population_nodes.csv")
    schac2_df = pd.read_csv(schac2_path)
    
    # Convert to GeoDataFrame
    schac2_gdf = gpd.GeoDataFrame(
        schac2_df,
        geometry=gpd.points_from_xy(schac2_df.centroid_x, schac2_df.centroid_y),
        crs="EPSG:25830"
    )
    
    logger.info(f"✓ Loaded dasymetric: {len(dasymetric_gdf)} nodes")
    logger.info(f"✓ Loaded K-means: {len(kmeans_gdf)} nodes")
    logger.info(f"✓ Loaded SCHAC2: {len(schac2_gdf)} nodes")
    
    return {
        'dasymetric': dasymetric_gdf,
        'kmeans': kmeans_gdf,
        'schac2': schac2_gdf
    }

def create_pois_carabana():
    """Create Points of Interest for Carabaña (rural municipality)"""
    # For rural Carabaña, create representative POIs based on typical rural services
    # Using approximate coordinates within Carabaña bounds
    
    pois_data = [
        # Health centers/pharmacies (rural areas typically have 1-2)
        {'name': 'Centro de Salud Carabaña', 'type': 'health', 'x': 479800, 'y': 4455600},
        {'name': 'Farmacia Rural', 'type': 'pharmacy', 'x': 479850, 'y': 4455650},
        
        # Educational facilities
        {'name': 'Colegio Público Rural', 'type': 'school', 'x': 479900, 'y': 4455700},
        
        # Municipal services
        {'name': 'Ayuntamiento Carabaña', 'type': 'municipal', 'x': 479820, 'y': 4455620},
        
        # Commercial/services (limited in rural areas)
        {'name': 'Centro Comercial Rural', 'type': 'commercial', 'x': 479870, 'y': 4455680}
    ]
    
    pois_gdf = gpd.GeoDataFrame(
        pois_data,
        geometry=gpd.points_from_xy([p['x'] for p in pois_data], [p['y'] for p in pois_data]),
        crs="EPSG:25830"
    )
    
    logger.info(f"✓ Created {len(pois_gdf)} POIs for rural Carabaña")
    return pois_gdf

def generate_surfaces_for_visualization(geodata: Dict[str, gpd.GeoDataFrame], pois: gpd.GeoDataFrame):
    """Generate surfaces for visualization"""
    logger.info("Generating surfaces for visualization...")
    
    # Calculate unified bounds from all datasets
    all_bounds = []
    for name, gdf in geodata.items():
        all_bounds.append(gdf.total_bounds)
    
    # Get overall bounds
    all_bounds = np.array(all_bounds)
    unified_bounds = (
        np.min(all_bounds[:, 0]),  # x_min
        np.min(all_bounds[:, 1]),  # y_min  
        np.max(all_bounds[:, 2]),  # x_max
        np.max(all_bounds[:, 3])   # y_max
    )
    
    logger.info(f"Unified bounds: {unified_bounds}")
    
    # Generate ground truth surface using dasymetric model
    logger.info("Generating ground truth surface...")
    
    # Calculate proximity for dasymetric nodes
    proximity_calculator = ProximityIndicator(k_neighbors=min(3, len(pois)))
    
    # Set POI data manually
    proximity_calculator.combined_pois = pois
    proximity_calculator.pharmacies = pois[pois['type'].isin(['pharmacy', 'health'])]
    proximity_calculator.schools = pois[pois['type'] == 'school']
    
    # Build k-NN model
    proximity_calculator.build_knn_model()
    
    # Extract points from dasymetric nodes
    dasymetric_points = [Point(row.nucleus_x, row.nucleus_y) for _, row in geodata['dasymetric'].iterrows()]
    dasymetric_ids = [str(i) for i in range(len(dasymetric_points))]
    
    # Calculate proximity
    proximity_result = proximity_calculator.calculate_proximity_for_points(
        points=dasymetric_points,
        point_ids=dasymetric_ids
    )
    
    # Add proximity to dasymetric data
    enhanced_dasymetric = geodata['dasymetric'].copy()
    enhanced_dasymetric['proximity'] = list(proximity_result.indicator_values.values())
    
    # Generate ground truth surface (proximity)
    grid_generator = GridSurfaceGenerator()
    gt_surface_result = grid_generator.generate_surface(
        enhanced_dasymetric,
        output_resolution=100.0,
        interpolation_power=2.0,
        population_column='proximity',
        bounds=unified_bounds
    )
    
    # Transform to accessibility (1 - proximity)
    gt_accessibility = 1.0 - gt_surface_result.surface_array
    
    # K-means surface
    node_generator = NodeSurfaceGenerator()
    kmeans_surface_result = node_generator.generate_surface(
        geodata['kmeans'],
        output_resolution=100.0,
        population_column='population',
        bounds=unified_bounds
    )
    
    # SCHAC2 surface
    schac2_surface_result = node_generator.generate_surface(
        geodata['schac2'],
        output_resolution=100.0,
        population_column='population',
        bounds=unified_bounds
    )
    
    logger.info(f"✓ Generated surfaces: GT {gt_surface_result.surface_array.shape}, "
                f"K-means {kmeans_surface_result.surface_array.shape}, "
                f"SCHAC2 {schac2_surface_result.surface_array.shape}")
    
    return {
        'ground_truth_original': gt_surface_result.surface_array,
        'ground_truth_transformed': gt_accessibility,
        'kmeans': kmeans_surface_result.surface_array,
        'schac2': schac2_surface_result.surface_array,
        'bounds': unified_bounds
    }

def normalize_surfaces(surfaces):
    """Normalize all surfaces for comparison"""
    logger.info("Normalizing surfaces...")
    
    normalizer = SurfaceNormalizer()
    normalized_surfaces = {}
    normalization_results = {}
    
    # Normalize model surfaces (not ground truth)
    for name, surface in surfaces.items():
        if name not in ['ground_truth_original', 'ground_truth_transformed', 'bounds']:
            norm_result = normalizer.normalize_surface(surface, method='minmax')
            normalized_surfaces[name] = norm_result.normalized_surface
            normalization_results[name] = norm_result
            logger.info(f"✓ Normalized {name}: {surface.shape} -> range [{norm_result.normalized_surface.min():.3f}, {norm_result.normalized_surface.max():.3f}]")
    
    return normalized_surfaces, normalization_results

def calculate_metrics(ground_truth, model_surfaces):
    """Calculate comparison metrics"""
    logger.info("Calculating comparison metrics...")
    
    calculator = MetricsCalculator()
    model_metrics = {}
    
    for model_name, model_surface in model_surfaces.items():
        metrics = calculator.calculate_metrics(
            predicted_surface=model_surface,
            ground_truth_surface=ground_truth
        )
        model_metrics[model_name] = metrics
        logger.info(f"✓ {model_name}: MAE={metrics.mae:.4f}, RMSE={metrics.rmse:.4f}, SSIM={metrics.ssim_score:.4f}")
    
    return model_metrics

def create_visualizations():
    """Main function to create comprehensive visualizations"""
    logger.info("=== Starting Carabaña Visualization Generation ===")
    
    # Load data
    geodata = load_carabana_data()
    pois = create_pois_carabana()
    
    # Generate surfaces
    surfaces = generate_surfaces_for_visualization(geodata, pois)
    
    # Normalize surfaces
    normalized_surfaces, normalization_results = normalize_surfaces(surfaces)
    
    # Calculate metrics
    model_metrics = calculate_metrics(
        surfaces['ground_truth_transformed'], 
        normalized_surfaces
    )
    
    # Create output directory
    output_dir = Path("results_Carabaña/visualizations")
    output_dir.mkdir(exist_ok=True)
    
    # Create visualizer
    visualizer = EvaluationVisualizer(output_directory=str(output_dir))
    
    # Generate comprehensive visualization report
    logger.info("=== Creating Comprehensive Evaluation Report ===")
    output_files = visualizer.create_comprehensive_evaluation_report(
        ground_truth_surface=surfaces['ground_truth_original'],
        ground_truth_transformed=surfaces['ground_truth_transformed'],
        model_surfaces=normalized_surfaces,
        model_metrics=model_metrics,
        normalization_results=normalization_results,
        bounds=surfaces['bounds'],
        municipality_name="Carabaña"
    )
    
    # Print summary
    logger.info("=== Visualization Generation Complete ===")
    logger.info("Generated files:")
    for file_type, file_path in output_files.items():
        logger.info(f"  {file_type}: {file_path}")
    
    return output_files

if __name__ == "__main__":
    try:
        output_files = create_visualizations()
        print("\n=== VISUALIZATION SUMMARY ===")
        print("Successfully generated comprehensive visualizations for Carabaña model evaluation:")
        for file_type, file_path in output_files.items():
            print(f"  • {file_type}: {Path(file_path).name}")
        print(f"\nAll files saved in: results_Carabaña/visualizations/")
    except Exception as e:
        logger.error(f"Visualization generation failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
