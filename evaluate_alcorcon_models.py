#!/usr/bin/env python3
"""
Alcorcón Models Evaluation Script

Executes the evaluation framework on K-means and SCHAC2 models for Alcorcón municipality
using the corrected individual normalization approach.
"""

import sys
import logging
from pathlib import Path
import numpy as np
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
import json
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.evaluation.proximity_indicator import ProximityIndicator
from indicator_engine.evaluation.surface_generator import NodeSurfaceGenerator, SurfaceResult
from indicator_engine.evaluation.surface_normalizer import SurfaceNormalizer
from indicator_engine.evaluation.metrics_calculator import MetricsCalculator
from indicator_engine.evaluation.evaluation_orchestrator import ModelEvaluationFramework, EvaluationConfig

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_alcorcon_models():
    """Load K-means and SCHAC2 models for Alcorcón"""
    logger.info("=== Loading Alcorcón Models ===")
    
    results_dir = Path("results_Alcorcón")
    
    # Load K-means model
    kmeans_path = results_dir / "kmeans_clusters.geojson"
    if not kmeans_path.exists():
        raise FileNotFoundError(f"K-means model not found: {kmeans_path}")
    
    kmeans_gdf = gpd.read_file(kmeans_path)
    print(f"✅ K-means model loaded: {len(kmeans_gdf)} clusters")
    print(f"   - Total population: {kmeans_gdf['population'].sum()}")
    print(f"   - Population range: {kmeans_gdf['population'].min()} - {kmeans_gdf['population'].max()}")
    
    # Load SCHAC2 model
    schac2_path = results_dir / "schac2_population_nodes.geojson"
    if not schac2_path.exists():
        raise FileNotFoundError(f"SCHAC2 model not found: {schac2_path}")
    
    schac2_gdf = gpd.read_file(schac2_path)
    print(f"✅ SCHAC2 model loaded: {len(schac2_gdf)} clusters")
    print(f"   - Total population: {schac2_gdf['population'].sum()}")
    print(f"   - Population range: {schac2_gdf['population'].min()} - {schac2_gdf['population'].max()}")
    
    return kmeans_gdf, schac2_gdf

def generate_ground_truth_surface():
    """Generate ground truth surface for Alcorcón"""
    logger.info("=== Generating Ground Truth Surface ===")
    
    # Initialize proximity indicator
    proximity_indicator = ProximityIndicator(k_neighbors=5)
    
    # Load real POI data
    poi_data = proximity_indicator.load_real_poi_data()
    proximity_indicator.build_knn_model()
    
    print(f"✅ POI data loaded: {poi_data['combined'].shape[0]} total POIs")
    
    # Load Alcorcón municipality bounds - use actual node extent
    try:
        muni_path = Path("Raw-data/muni2024/muni2024.shp")
        if muni_path.exists():
            muni_gdf = gpd.read_file(muni_path)
            alcorcon = muni_gdf[muni_gdf['NAMEUNIT'].str.contains('Alcorcón', case=False, na=False)]
            
            if len(alcorcon) > 0:
                municipality_bounds = alcorcon.geometry.iloc[0]
                print(f"✅ Using real Alcorcón municipal bounds")
            else:
                # Use actual node extent as fallback
                municipality_bounds = Point(429000, 4468000).buffer(4000)
                print(f"⚠️ Using node-based Alcorcón bounds")
        else:
            # Use actual node extent as fallback  
            municipality_bounds = Point(429000, 4468000).buffer(4000)
            print(f"⚠️ Using node-based Alcorcón bounds")
    except Exception as e:
        # Use actual node extent based on debug results
        municipality_bounds = Point(429000, 4468000).buffer(4000)
        print(f"⚠️ Using node-based Alcorcón bounds due to error: {e}")
    
    # Generate ground truth surface
    ground_truth_surface = proximity_indicator.generate_ground_truth_surface(
        municipality_bounds=municipality_bounds,
        resolution=200.0,  # 200m resolution
        idw_power=1.5,
        idw_max_distance=2000.0,
        idw_smoothing=0.1
    )
    
    print(f"📊 Ground Truth Surface:")
    print(f"   - Shape: {ground_truth_surface.surface.shape}")
    print(f"   - Resolution: {ground_truth_surface.resolution}m")
    print(f"   - Value range: {np.nanmin(ground_truth_surface.surface):.1f} - {np.nanmax(ground_truth_surface.surface):.1f}m")
    print(f"   - Coverage: {ground_truth_surface.metadata['coverage_percentage']:.1f}%")
    
    return ground_truth_surface

def generate_model_surfaces(kmeans_gdf, schac2_gdf, ground_truth_surface):
    """Generate surfaces for both models"""
    logger.info("=== Generating Model Surfaces ===")
    
    # Initialize surface generator
    surface_generator = NodeSurfaceGenerator(target_crs="EPSG:25830")
    
    # Get bounds from ground truth for consistency
    bounds = (
        ground_truth_surface.bounds[0],  # x_min
        ground_truth_surface.bounds[1],  # y_min
        ground_truth_surface.bounds[2],  # x_max
        ground_truth_surface.bounds[3]   # y_max
    )
    
    # Generate K-means surface
    print(f"\n🔄 Generating K-means surface...")
    
    # Calculate grid dimensions to match ground truth exactly
    x_min, y_min, x_max, y_max = bounds
    resolution = 200.0
    
    # Calculate exact grid size to match ground truth
    n_x = int(np.ceil((x_max - x_min) / resolution))
    n_y = int(np.ceil((y_max - y_min) / resolution))
    
    print(f"   - Target grid size: {n_x} x {n_y}")
    print(f"   - Ground truth shape: {ground_truth_surface.surface.shape}")
    
    kmeans_surface = surface_generator.generate_surface(
        nodes_data=kmeans_gdf,
        output_resolution=200.0,  # Match ground truth resolution
        bandwidth_factor=1.0,
        min_bandwidth=150.0,
        population_column='population',
        cluster_column='cluster',
        bounds=bounds
    )
    
    print(f"📊 K-means Surface:")
    print(f"   - Shape: {kmeans_surface.surface_array.shape}")
    print(f"   - Value range: {np.nanmin(kmeans_surface.surface_array):.6f} - {np.nanmax(kmeans_surface.surface_array):.6f}")
    print(f"   - Total density: {np.nansum(kmeans_surface.surface_array):.2f}")
    
    # Generate SCHAC2 surface
    print(f"\n🔄 Generating SCHAC2 surface...")
    schac2_surface = surface_generator.generate_surface(
        nodes_data=schac2_gdf,
        output_resolution=200.0,  # Match ground truth resolution
        bandwidth_factor=1.0,
        min_bandwidth=150.0,
        population_column='population',
        cluster_column='cluster',
        bounds=bounds
    )
    
    print(f"📊 SCHAC2 Surface:")
    print(f"   - Shape: {schac2_surface.surface_array.shape}")
    print(f"   - Value range: {np.nanmin(schac2_surface.surface_array):.6f} - {np.nanmax(schac2_surface.surface_array):.6f}")
    print(f"   - Total density: {np.nansum(schac2_surface.surface_array):.2f}")
    
    return kmeans_surface, schac2_surface

def normalize_surfaces(ground_truth_surface, kmeans_surface, schac2_surface):
    """Normalize all surfaces individually"""
    logger.info("=== Normalizing Surfaces (Individual) ===")
    
    normalizer = SurfaceNormalizer()
    
    # Normalize ground truth surface
    ground_truth_norm = normalizer.normalize_surface(
        surface_array=ground_truth_surface.surface,
        method='minmax'
    )
    
    # Normalize K-means surface
    kmeans_norm = normalizer.normalize_surface(
        surface_array=kmeans_surface.surface_array,
        method='minmax'
    )
    
    # Normalize SCHAC2 surface
    schac2_norm = normalizer.normalize_surface(
        surface_array=schac2_surface.surface_array,
        method='minmax'
    )
    
    print(f"📊 Normalization Results (Individual):")
    print(f"   - Ground Truth: [{ground_truth_norm.normalization_stats['original_min']:.1f}, {ground_truth_norm.normalization_stats['original_max']:.1f}] → [0.000, 1.000]")
    print(f"   - K-means: [{kmeans_norm.normalization_stats['original_min']:.6f}, {kmeans_norm.normalization_stats['original_max']:.6f}] → [0.000, 1.000]")
    print(f"   - SCHAC2: [{schac2_norm.normalization_stats['original_min']:.6f}, {schac2_norm.normalization_stats['original_max']:.6f}] → [0.000, 1.000]")
    
    return ground_truth_norm, kmeans_norm, schac2_norm

def transform_ground_truth(ground_truth_norm):
    """Transform ground truth from proximity to accessibility"""
    logger.info("=== Transforming Ground Truth ===")
    
    # Transform: accessibility = 1 - proximity
    ground_truth_transformed = 1.0 - ground_truth_norm.normalized_surface
    
    print(f"📊 Ground Truth Transformation:")
    print(f"   - Before: 0 = closest to services, 1 = farthest")
    print(f"   - After: 0 = farthest from services, 1 = closest")
    print(f"   - Mean accessibility: {np.nanmean(ground_truth_transformed):.3f}")
    
    return ground_truth_transformed

def calculate_metrics(ground_truth_transformed, kmeans_norm, schac2_norm):
    """Calculate comparison metrics between surfaces"""
    logger.info("=== Calculating Metrics ===")
    
    metrics_calculator = MetricsCalculator()
    
    # Ensure all surfaces have the same dimensions
    gt_shape = ground_truth_transformed.shape
    kmeans_shape = kmeans_norm.normalized_surface.shape
    schac2_shape = schac2_norm.normalized_surface.shape
    
    print(f"📏 Surface dimensions:")
    print(f"   - Ground Truth: {gt_shape}")
    print(f"   - K-means: {kmeans_shape}")
    print(f"   - SCHAC2: {schac2_shape}")
    
    # Resize surfaces to match ground truth if needed
    if kmeans_shape != gt_shape:
        from scipy.ndimage import zoom
        zoom_factors = (gt_shape[0] / kmeans_shape[0], gt_shape[1] / kmeans_shape[1])
        kmeans_resized = zoom(kmeans_norm.normalized_surface, zoom_factors, order=1)
        print(f"   - K-means resized to: {kmeans_resized.shape}")
    else:
        kmeans_resized = kmeans_norm.normalized_surface
    
    if schac2_shape != gt_shape:
        from scipy.ndimage import zoom
        zoom_factors = (gt_shape[0] / schac2_shape[0], gt_shape[1] / schac2_shape[1])
        schac2_resized = zoom(schac2_norm.normalized_surface, zoom_factors, order=1)
        print(f"   - SCHAC2 resized to: {schac2_resized.shape}")
    else:
        schac2_resized = schac2_norm.normalized_surface
    
    # Calculate metrics for K-means
    kmeans_metrics = metrics_calculator.calculate_metrics(
        predicted_surface=kmeans_resized,
        ground_truth_surface=ground_truth_transformed
    )
    
    # Calculate metrics for SCHAC2
    schac2_metrics = metrics_calculator.calculate_metrics(
        predicted_surface=schac2_resized,
        ground_truth_surface=ground_truth_transformed
    )
    
    print(f"📊 Model Comparison Metrics:")
    print(f"\n   K-means vs Ground Truth:")
    print(f"   - MAE: {kmeans_metrics.mae:.4f}")
    print(f"   - RMSE: {kmeans_metrics.rmse:.4f}")
    print(f"   - SSIM: {kmeans_metrics.ssim_score:.4f}")
    print(f"   - R²: {kmeans_metrics.additional_metrics['r_squared']:.4f}")
    
    print(f"\n   SCHAC2 vs Ground Truth:")
    print(f"   - MAE: {schac2_metrics.mae:.4f}")
    print(f"   - RMSE: {schac2_metrics.rmse:.4f}")
    print(f"   - SSIM: {schac2_metrics.ssim_score:.4f}")
    print(f"   - R²: {schac2_metrics.additional_metrics['r_squared']:.4f}")
    
    # Determine better model
    print(f"\n🏆 Model Performance Comparison:")
    if kmeans_metrics.ssim_score > schac2_metrics.ssim_score:
        print(f"   - K-means performs better (SSIM: {kmeans_metrics.ssim_score:.4f} vs {schac2_metrics.ssim_score:.4f})")
    else:
        print(f"   - SCHAC2 performs better (SSIM: {schac2_metrics.ssim_score:.4f} vs {kmeans_metrics.ssim_score:.4f})")
    
    return kmeans_metrics, schac2_metrics

def create_3d_visualization(ground_truth_surface, ground_truth_transformed, 
                           kmeans_surface, kmeans_norm, schac2_surface, schac2_norm):
    """Create 3D visualization of all surfaces"""
    logger.info("=== Creating 3D Visualization ===")
    
    # Create figure with subplots
    fig = plt.figure(figsize=(20, 12))
    
    # Create grid coordinates matching ground truth dimensions
    gt_shape = ground_truth_transformed.shape
    resolution = 200.0
    bounds = ground_truth_surface.bounds
    
    # Create coordinates that match the ground truth grid exactly
    x_coords = np.linspace(bounds[0], bounds[2], gt_shape[1])
    y_coords = np.linspace(bounds[1], bounds[3], gt_shape[0])
    X, Y = np.meshgrid(x_coords, y_coords)
    
    # Resize model surfaces to match ground truth if needed
    from scipy.ndimage import zoom
    
    if kmeans_norm.normalized_surface.shape != gt_shape:
        zoom_factors = (gt_shape[0] / kmeans_norm.normalized_surface.shape[0], 
                       gt_shape[1] / kmeans_norm.normalized_surface.shape[1])
        kmeans_resized = zoom(kmeans_norm.normalized_surface, zoom_factors, order=1)
    else:
        kmeans_resized = kmeans_norm.normalized_surface
        
    if schac2_norm.normalized_surface.shape != gt_shape:
        zoom_factors = (gt_shape[0] / schac2_norm.normalized_surface.shape[0], 
                       gt_shape[1] / schac2_norm.normalized_surface.shape[1])
        schac2_resized = zoom(schac2_norm.normalized_surface, zoom_factors, order=1)
    else:
        schac2_resized = schac2_norm.normalized_surface
    
    # Surface 1: Ground Truth (Original Proximity)
    ax1 = fig.add_subplot(2, 3, 1, projection='3d')
    Z1 = ground_truth_surface.surface
    surf1 = ax1.plot_surface(X, Y, Z1, cmap='viridis_r', alpha=0.8)
    ax1.set_title('Ground Truth\n(Original Proximity)', fontsize=12, fontweight='bold')
    ax1.set_xlabel('X (UTM)')
    ax1.set_ylabel('Y (UTM)')
    ax1.set_zlabel('Distance (m)')
    fig.colorbar(surf1, ax=ax1, shrink=0.5)
    
    # Surface 2: Ground Truth (Transformed Accessibility)
    ax2 = fig.add_subplot(2, 3, 2, projection='3d')
    Z2 = ground_truth_transformed
    surf2 = ax2.plot_surface(X, Y, Z2, cmap='viridis', alpha=0.8)
    ax2.set_title('Ground Truth\n(Accessibility)', fontsize=12, fontweight='bold')
    ax2.set_xlabel('X (UTM)')
    ax2.set_ylabel('Y (UTM)')
    ax2.set_zlabel('Accessibility [0,1]')
    fig.colorbar(surf2, ax=ax2, shrink=0.5)
    
    # Surface 3: K-means (Normalized)
    ax3 = fig.add_subplot(2, 3, 3, projection='3d')
    Z3 = kmeans_resized
    surf3 = ax3.plot_surface(X, Y, Z3, cmap='plasma', alpha=0.8)
    ax3.set_title('K-means Model\n(Normalized)', fontsize=12, fontweight='bold')
    ax3.set_xlabel('X (UTM)')
    ax3.set_ylabel('Y (UTM)')
    ax3.set_zlabel('Density [0,1]')
    fig.colorbar(surf3, ax=ax3, shrink=0.5)
    
    # Surface 4: SCHAC2 (Normalized)
    ax4 = fig.add_subplot(2, 3, 4, projection='3d')
    Z4 = schac2_resized
    surf4 = ax4.plot_surface(X, Y, Z4, cmap='plasma', alpha=0.8)
    ax4.set_title('SCHAC2 Model\n(Normalized)', fontsize=12, fontweight='bold')
    ax4.set_xlabel('X (UTM)')
    ax4.set_ylabel('Y (UTM)')
    ax4.set_zlabel('Density [0,1]')
    fig.colorbar(surf4, ax=ax4, shrink=0.5)
    
    # Surface 5: K-means vs Ground Truth Difference
    ax5 = fig.add_subplot(2, 3, 5, projection='3d')
    Z5 = np.abs(Z2 - Z3)
    surf5 = ax5.plot_surface(X, Y, Z5, cmap='Reds', alpha=0.8)
    ax5.set_title('K-means Difference\n|GT - K-means|', fontsize=12, fontweight='bold')
    ax5.set_xlabel('X (UTM)')
    ax5.set_ylabel('Y (UTM)')
    ax5.set_zlabel('Absolute Difference')
    fig.colorbar(surf5, ax=ax5, shrink=0.5)
    
    # Surface 6: SCHAC2 vs Ground Truth Difference
    ax6 = fig.add_subplot(2, 3, 6, projection='3d')
    Z6 = np.abs(Z2 - Z4)
    surf6 = ax6.plot_surface(X, Y, Z6, cmap='Reds', alpha=0.8)
    ax6.set_title('SCHAC2 Difference\n|GT - SCHAC2|', fontsize=12, fontweight='bold')
    ax6.set_xlabel('X (UTM)')
    ax6.set_ylabel('Y (UTM)')
    ax6.set_zlabel('Absolute Difference')
    fig.colorbar(surf6, ax=ax6, shrink=0.5)
    
    plt.tight_layout()
    
    # Save the visualization
    output_path = "alcorcon_evaluation_3d.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"💾 3D visualization saved to: {output_path}")
    
    plt.show()

def create_2d_comparison(ground_truth_transformed, kmeans_norm, schac2_norm):
    """Create 2D heatmap comparison"""
    logger.info("=== Creating 2D Comparison ===")
    
    # Resize model surfaces to match ground truth if needed
    from scipy.ndimage import zoom
    gt_shape = ground_truth_transformed.shape
    
    if kmeans_norm.normalized_surface.shape != gt_shape:
        zoom_factors = (gt_shape[0] / kmeans_norm.normalized_surface.shape[0], 
                       gt_shape[1] / kmeans_norm.normalized_surface.shape[1])
        kmeans_resized = zoom(kmeans_norm.normalized_surface, zoom_factors, order=1)
    else:
        kmeans_resized = kmeans_norm.normalized_surface
        
    if schac2_norm.normalized_surface.shape != gt_shape:
        zoom_factors = (gt_shape[0] / schac2_norm.normalized_surface.shape[0], 
                       gt_shape[1] / schac2_norm.normalized_surface.shape[1])
        schac2_resized = zoom(schac2_norm.normalized_surface, zoom_factors, order=1)
    else:
        schac2_resized = schac2_norm.normalized_surface
    
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    
    # Row 1: Original surfaces
    im1 = axes[0, 0].imshow(ground_truth_transformed, cmap='viridis', origin='lower', aspect='equal')
    axes[0, 0].set_title('Ground Truth\n(Accessibility)', fontsize=14, fontweight='bold')
    axes[0, 0].set_xlabel('Grid X')
    axes[0, 0].set_ylabel('Grid Y')
    plt.colorbar(im1, ax=axes[0, 0])
    
    im2 = axes[0, 1].imshow(kmeans_resized, cmap='plasma', origin='lower', aspect='equal')
    axes[0, 1].set_title('K-means Model\n(Normalized)', fontsize=14, fontweight='bold')
    axes[0, 1].set_xlabel('Grid X')
    axes[0, 1].set_ylabel('Grid Y')
    plt.colorbar(im2, ax=axes[0, 1])
    
    im3 = axes[0, 2].imshow(schac2_resized, cmap='plasma', origin='lower', aspect='equal')
    axes[0, 2].set_title('SCHAC2 Model\n(Normalized)', fontsize=14, fontweight='bold')
    axes[0, 2].set_xlabel('Grid X')
    axes[0, 2].set_ylabel('Grid Y')
    plt.colorbar(im3, ax=axes[0, 2])
    
    # Row 2: Differences
    kmeans_diff = np.abs(ground_truth_transformed - kmeans_resized)
    schac2_diff = np.abs(ground_truth_transformed - schac2_resized)
    model_diff = np.abs(kmeans_resized - schac2_resized)
    
    im4 = axes[1, 0].imshow(kmeans_diff, cmap='Reds', origin='lower', aspect='equal')
    axes[1, 0].set_title('K-means Difference\n|GT - K-means|', fontsize=14, fontweight='bold')
    axes[1, 0].set_xlabel('Grid X')
    axes[1, 0].set_ylabel('Grid Y')
    plt.colorbar(im4, ax=axes[1, 0])
    
    im5 = axes[1, 1].imshow(schac2_diff, cmap='Reds', origin='lower', aspect='equal')
    axes[1, 1].set_title('SCHAC2 Difference\n|GT - SCHAC2|', fontsize=14, fontweight='bold')
    axes[1, 1].set_xlabel('Grid X')
    axes[1, 1].set_ylabel('Grid Y')
    plt.colorbar(im5, ax=axes[1, 1])
    
    im6 = axes[1, 2].imshow(model_diff, cmap='RdYlBu', origin='lower', aspect='equal')
    axes[1, 2].set_title('Model Difference\n|K-means - SCHAC2|', fontsize=14, fontweight='bold')
    axes[1, 2].set_xlabel('Grid X')
    axes[1, 2].set_ylabel('Grid Y')
    plt.colorbar(im6, ax=axes[1, 2])
    
    plt.tight_layout()
    
    # Save the comparison
    output_path = "alcorcon_evaluation_2d.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"💾 2D comparison saved to: {output_path}")
    
    plt.show()

def save_evaluation_results(kmeans_metrics, schac2_metrics, ground_truth_norm, 
                           kmeans_norm, schac2_norm):
    """Save evaluation results to JSON"""
    
    results = {
        "evaluation_summary": {
            "municipality": "Alcorcón",
            "normalization_method": "individual",
            "ground_truth_transformation": "accessibility = 1 - proximity",
            "evaluation_date": "2025-09-08"
        },
        "model_metrics": {
            "kmeans": {
                "mae": float(kmeans_metrics.mae),
                "rmse": float(kmeans_metrics.rmse),
                "ssim": float(kmeans_metrics.ssim_score),
                "r_squared": float(kmeans_metrics.additional_metrics['r_squared']),
                "original_range": [
                    float(kmeans_norm.normalization_stats['original_min']),
                    float(kmeans_norm.normalization_stats['original_max'])
                ]
            },
            "schac2": {
                "mae": float(schac2_metrics.mae),
                "rmse": float(schac2_metrics.rmse),
                "ssim": float(schac2_metrics.ssim_score),
                "r_squared": float(schac2_metrics.additional_metrics['r_squared']),
                "original_range": [
                    float(schac2_norm.normalization_stats['original_min']),
                    float(schac2_norm.normalization_stats['original_max'])
                ]
            }
        },
        "ground_truth_stats": {
            "original_range": [
                float(ground_truth_norm.normalization_stats['original_min']),
                float(ground_truth_norm.normalization_stats['original_max'])
            ],
            "mean_accessibility": float(np.nanmean(1.0 - ground_truth_norm.normalized_surface))
        },
        "performance_comparison": {
            "better_model": "kmeans" if kmeans_metrics.ssim_score > schac2_metrics.ssim_score else "schac2",
            "ssim_difference": float(abs(kmeans_metrics.ssim_score - schac2_metrics.ssim_score)),
            "mae_difference": float(abs(kmeans_metrics.mae - schac2_metrics.mae))
        }
    }
    
    output_path = "alcorcon_evaluation_results.json"
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"💾 Evaluation results saved to: {output_path}")

def main():
    """Main evaluation function"""
    logger.info("🚀 Starting Alcorcón Models Evaluation")
    
    try:
        # Step 1: Load models
        kmeans_gdf, schac2_gdf = load_alcorcon_models()
        
        # Step 2: Generate ground truth surface
        ground_truth_surface = generate_ground_truth_surface()
        
        # Step 3: Generate model surfaces
        kmeans_surface, schac2_surface = generate_model_surfaces(
            kmeans_gdf, schac2_gdf, ground_truth_surface
        )
        
        # Step 4: Normalize surfaces individually
        ground_truth_norm, kmeans_norm, schac2_norm = normalize_surfaces(
            ground_truth_surface, kmeans_surface, schac2_surface
        )
        
        # Step 5: Transform ground truth
        ground_truth_transformed = transform_ground_truth(ground_truth_norm)
        
        # Step 6: Calculate metrics
        kmeans_metrics, schac2_metrics = calculate_metrics(
            ground_truth_transformed, kmeans_norm, schac2_norm
        )
        
        # Step 7: Create visualizations
        create_3d_visualization(
            ground_truth_surface, ground_truth_transformed,
            kmeans_surface, kmeans_norm, schac2_surface, schac2_norm
        )
        
        create_2d_comparison(ground_truth_transformed, kmeans_norm, schac2_norm)
        
        # Step 8: Save results
        save_evaluation_results(
            kmeans_metrics, schac2_metrics, ground_truth_norm, 
            kmeans_norm, schac2_norm
        )
        
        logger.info("✅ Alcorcón models evaluation completed successfully!")
        
        print(f"\n🎯 Evaluation Summary:")
        print(f"   ✅ Individual normalization applied to each surface")
        print(f"   ✅ Ground truth transformed to accessibility metric")
        print(f"   ✅ Comprehensive metrics calculated for both models")
        print(f"   ✅ 3D and 2D visualizations generated")
        print(f"   ✅ Results saved to JSON file")
        
    except Exception as e:
        logger.error(f"Error during evaluation: {str(e)}")
        raise

if __name__ == "__main__":
    main()
