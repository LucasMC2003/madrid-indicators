#!/usr/bin/env python3
"""
Generate comprehensive visualizations for Alcobendas model evaluation results.
Creates 2D heatmaps, 3D surface plots, and comparative analysis visualizations.
"""

import sys
import os
sys.path.append('/Users/<user>/Documents/TFG/Engine/src')

import pandas as pd
import geopandas as gpd
import numpy as np
from pathlib import Path
import json
import logging
from datetime import datetime
from shapely.geometry import Point

from indicator_engine.evaluation.visualization_framework import EvaluationVisualizer
from indicator_engine.evaluation.evaluation_orchestrator import ModelEvaluationFramework, EvaluationConfig
from indicator_engine.evaluation.surface_generator import GridSurfaceGenerator, NodeSurfaceGenerator
from indicator_engine.evaluation.surface_normalizer import SurfaceNormalizer
from indicator_engine.evaluation.metrics_calculator import MetricsCalculator, MetricsResult
from indicator_engine.poi_services.poi_loader import POILoader
from indicator_engine.evaluation.proximity_indicator import ProximityIndicator
from shared.config.paths import (
    alcobendas_visualizations_dir,
    resolve_first_existing,
)

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_alcobendas_data():
    """Load all Alcobendas model data for visualization"""
    logger.info("Loading Alcobendas model data...")
    
    # Load dasymetric data (prefer results mirror)
    dasymetric_file = resolve_first_existing(
        Path("results/results_Alcobendas/alcobendas_nodes.csv"),
        Path("results_Alcobendas/alcobendas_nodes.csv"),
    )
    dasymetric_df = pd.read_csv(dasymetric_file)
    dasymetric_gdf = gpd.GeoDataFrame(
        dasymetric_df,
        geometry=gpd.points_from_xy(dasymetric_df['nucleus_x'], dasymetric_df['nucleus_y']),
        crs='EPSG:25830'
    )
    
    # Load K-means data
    kmeans_file = resolve_first_existing(
        Path("results/results_Alcobendas/kmeans_clusters.csv"),
        Path("results_Alcobendas/kmeans_clusters.csv"),
    )
    kmeans_df = pd.read_csv(kmeans_file)
    kmeans_gdf = gpd.GeoDataFrame(
        kmeans_df,
        geometry=gpd.points_from_xy(kmeans_df['x'], kmeans_df['y']),
        crs='EPSG:25830'
    )
    
    # Load SCHAC2 data
    schac2_file = resolve_first_existing(
        Path("results/results_Alcobendas/schac2_population_nodes.csv"),
        Path("results_Alcobendas/schac2_population_nodes.csv"),
    )
    schac2_df = pd.read_csv(schac2_file)
    schac2_gdf = gpd.GeoDataFrame(
        schac2_df,
        geometry=gpd.points_from_xy(schac2_df['centroid_x'], schac2_df['centroid_y']),
        crs='EPSG:25830'
    )
    
    logger.info(f"✓ Loaded dasymetric: {len(dasymetric_gdf)} nodes")
    logger.info(f"✓ Loaded K-means: {len(kmeans_gdf)} nodes")
    logger.info(f"✓ Loaded SCHAC2: {len(schac2_gdf)} nodes")
    
    return {
        'dasymetric': dasymetric_gdf,
        'kmeans': kmeans_gdf,
        'schac2': schac2_gdf
    }

def create_sample_poi_data(municipality_bounds):
    """Create sample POI data for evaluation"""
    # Get bounds
    minx, miny, maxx, maxy = municipality_bounds.total_bounds
    
    # Create sample pharmacies
    np.random.seed(42)
    n_pharmacies = 8
    pharmacy_coords = []
    for _ in range(n_pharmacies):
        x = np.random.uniform(minx, maxx)
        y = np.random.uniform(miny, maxy)
        pharmacy_coords.append([x, y])
    
    pharmacies_gdf = gpd.GeoDataFrame({
        'name': [f'Pharmacy_{i+1}' for i in range(n_pharmacies)],
        'type': ['pharmacy'] * n_pharmacies
    }, geometry=gpd.points_from_xy([c[0] for c in pharmacy_coords], 
                                   [c[1] for c in pharmacy_coords]),
       crs='EPSG:25830')
    
    # Create sample schools
    n_schools = 6
    school_coords = []
    for _ in range(n_schools):
        x = np.random.uniform(minx, maxx)
        y = np.random.uniform(miny, maxy)
        school_coords.append([x, y])
    
    schools_gdf = gpd.GeoDataFrame({
        'name': [f'School_{i+1}' for i in range(n_schools)],
        'type': ['school'] * n_schools
    }, geometry=gpd.points_from_xy([c[0] for c in school_coords], 
                                   [c[1] for c in school_coords]),
       crs='EPSG:25830')
    
    # Combine POI data
    poi_data = pd.concat([pharmacies_gdf, schools_gdf], ignore_index=True)
    
    logger.info(f"✓ Created {len(pharmacies_gdf)} pharmacies and {len(schools_gdf)} schools")
    return poi_data

def generate_surfaces_for_visualization(geodata, poi_data):
    """Generate all surfaces needed for visualization"""
    logger.info("Generating surfaces for visualization...")
    
    # Get unified bounds
    all_bounds = []
    for name, gdf in geodata.items():
        all_bounds.append(gdf.total_bounds)
    
    # Calculate unified bounds
    all_bounds = np.array(all_bounds)
    unified_bounds = (
        all_bounds[:, 0].min(),  # min x
        all_bounds[:, 1].min(),  # min y
        all_bounds[:, 2].max(),  # max x
        all_bounds[:, 3].max()   # max y
    )
    
    logger.info(f"Unified bounds: {unified_bounds}")
    
    # Generate ground truth surface with proximity indicator
    logger.info("Generating ground truth surface...")
    proximity_calc = ProximityIndicator()
    
    # Load POI data properly
    pharmacies_gdf = poi_data[poi_data['type'] == 'pharmacy'].copy()
    schools_gdf = poi_data[poi_data['type'] == 'school'].copy()
    
    # Set POI data directly
    proximity_calc.pharmacies = pharmacies_gdf
    proximity_calc.schools = schools_gdf
    proximity_calc.combined_pois = poi_data
    proximity_calc.build_knn_model()
    
    # Calculate proximity for dasymetric points
    dasymetric_points = [Point(x, y) for x, y in zip(geodata['dasymetric']['nucleus_x'], geodata['dasymetric']['nucleus_y'])]
    proximity_result = proximity_calc.calculate_proximity_for_points(dasymetric_points)
    
    # Extract numeric values from ProximityResult object
    proximity_values = list(proximity_result.indicator_values.values())
    
    # Create enhanced dasymetric data
    enhanced_dasymetric = geodata['dasymetric'].copy()
    enhanced_dasymetric['proximity'] = proximity_values
    
    # Generate surfaces
    grid_generator = GridSurfaceGenerator()
    node_generator = NodeSurfaceGenerator()
    
    # Ground truth surface (proximity)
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
    
    for name, surface in model_surfaces.items():
        metrics = calculator.calculate_metrics(ground_truth, surface)
        model_metrics[name] = metrics
        logger.info(f"✓ {name}: MAE={metrics.mae:.4f}, RMSE={metrics.rmse:.4f}, SSIM={metrics.ssim_score:.4f}")
    
    return model_metrics

def create_visualizations():
    """Main function to create all visualizations"""
    logger.info("=== Starting Alcobendas Visualization Generation ===")
    
    # Create output directory
    output_dir = alcobendas_visualizations_dir()
    
    # Load data
    geodata = load_alcobendas_data()
    poi_data = create_sample_poi_data(geodata['dasymetric'])
    
    # Generate surfaces
    surfaces = generate_surfaces_for_visualization(geodata, poi_data)
    
    # Normalize surfaces
    normalized_surfaces, normalization_results = normalize_surfaces(surfaces)
    
    # Calculate metrics
    model_metrics = calculate_metrics(
        surfaces['ground_truth_transformed'],
        normalized_surfaces
    )
    
    # Create visualizer
    visualizer = EvaluationVisualizer(output_directory=str(output_dir))
    
    # Generate comprehensive visualization report
    output_files = visualizer.create_comprehensive_evaluation_report(
        ground_truth_surface=surfaces['ground_truth_original'],
        ground_truth_transformed=surfaces['ground_truth_transformed'],
        model_surfaces=normalized_surfaces,
        model_metrics=model_metrics,
        normalization_results=normalization_results,
        bounds=surfaces['bounds'],
        municipality_name="Alcobendas"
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
        print("Successfully generated comprehensive visualizations for Alcobendas model evaluation:")
        for file_type, file_path in output_files.items():
            print(f"  • {file_type}: {Path(file_path).name}")
        print(f"\nAll files saved in: results_Alcobendas/visualizations/")
        
    except Exception as e:
        logger.error(f"Visualization generation failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
