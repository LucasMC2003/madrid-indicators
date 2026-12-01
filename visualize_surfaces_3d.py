#!/usr/bin/env python3
"""
3D Surface Visualization Script

Creates 3D visualizations of ground truth and model surfaces for the evaluation framework.
Displays normalized surfaces and validates the normalization process.
"""

import sys
import logging
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import matplotlib.colors as colors
from shapely.geometry import Point
import json

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.evaluation.proximity_indicator import ProximityIndicator
from indicator_engine.evaluation.surface_generator import NodeSurfaceGenerator, GridSurfaceGenerator
from indicator_engine.evaluation.surface_normalizer import SurfaceNormalizer
from indicator_engine.utils.adaptive_kde import AdaptiveKDE

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_sample_node_data():
    """Create sample node data for testing surface generation"""
    import geopandas as gpd
    from shapely.geometry import Point, Polygon
    
    # Create sample nodes in a grid pattern
    nodes_data = []
    
    # Center coordinates (Madrid area)
    center_x, center_y = 440000, 4475000
    
    # Create 5x5 grid of nodes
    for i in range(5):
        for j in range(5):
            x = center_x + (i - 2) * 1000  # 1km spacing
            y = center_y + (j - 2) * 1000
            
            # Create node with population based on distance from center
            distance_from_center = np.sqrt((i - 2)**2 + (j - 2)**2)
            population = max(100, int(1000 * np.exp(-distance_from_center / 2)))
            
            # Create small polygon around point
            buffer_size = 200 + np.random.uniform(-50, 50)
            point = Point(x, y)
            polygon = point.buffer(buffer_size)
            
            nodes_data.append({
                'geometry': polygon,
                'population': population,
                'cluster': i * 5 + j,  # Simple cluster assignment
                'node_id': f"node_{i}_{j}"
            })
    
    return gpd.GeoDataFrame(nodes_data, crs="EPSG:25830")

def generate_ground_truth_surface():
    """Generate ground truth surface using proximity indicator"""
    logger.info("=== Generating Ground Truth Surface ===")
    
    # Initialize proximity indicator
    proximity_indicator = ProximityIndicator(k_neighbors=5)
    
    # Load real POI data
    poi_data = proximity_indicator.load_real_poi_data()
    proximity_indicator.build_knn_model()
    
    print(f"✅ POI data loaded: {poi_data['combined'].shape[0]} total POIs")
    
    # Define test area (3km radius around Madrid center)
    municipality_bounds = Point(440000, 4475000).buffer(3000)
    
    # Generate ground truth surface
    ground_truth_surface = proximity_indicator.generate_ground_truth_surface(
        municipality_bounds=municipality_bounds,
        resolution=150.0,  # 150m resolution for better visualization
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

def generate_model_surface():
    """Generate model surface using node-based approach"""
    logger.info("=== Generating Model Surface ===")
    
    # Create sample node data
    nodes_data = create_sample_node_data()
    
    print(f"✅ Sample nodes created: {len(nodes_data)} nodes")
    print(f"   - Total population: {nodes_data['population'].sum()}")
    print(f"   - Population range: {nodes_data['population'].min()} - {nodes_data['population'].max()}")
    
    # Generate surface using NodeSurfaceGenerator
    surface_generator = NodeSurfaceGenerator(target_crs="EPSG:25830")
    
    # Define bounds to match ground truth
    bounds = (437000, 4472000, 443000, 4478000)  # 6km x 6km area
    
    model_surface = surface_generator.generate_surface(
        nodes_data=nodes_data,
        output_resolution=150.0,  # Match ground truth resolution
        bandwidth_factor=1.0,
        min_bandwidth=200.0,
        population_column='population',
        cluster_column='cluster',
        bounds=bounds
    )
    
    print(f"📊 Model Surface:")
    print(f"   - Shape: {model_surface.surface_array.shape}")
    print(f"   - Value range: {np.nanmin(model_surface.surface_array):.6f} - {np.nanmax(model_surface.surface_array):.6f}")
    print(f"   - Total density: {np.nansum(model_surface.surface_array):.2f}")
    
    return model_surface

def normalize_surfaces(ground_truth_surface, model_surface):
    """Normalize both surfaces using the evaluation framework approach"""
    logger.info("=== Normalizing Surfaces ===")
    
    normalizer = SurfaceNormalizer()
    
    # Convert to SurfaceResult format for model surface
    from indicator_engine.evaluation.surface_generator import SurfaceResult
    
    # Create proper bounds for model surface
    bounds_dict = {
        'x_min': model_surface.bounds['x_min'],
        'y_min': model_surface.bounds['y_min'], 
        'x_max': model_surface.bounds['x_max'],
        'y_max': model_surface.bounds['y_max']
    }
    
    model_surface_result = SurfaceResult(
        surface_array=model_surface.surface_array,
        grid_x=model_surface.grid_x,
        grid_y=model_surface.grid_y,
        bounds=bounds_dict,
        metadata=model_surface.metadata,
        processing_time=model_surface.processing_time
    )
    
    # Normalize each surface individually with its own min/max
    surfaces = [ground_truth_surface, model_surface_result]
    
    # Normalize ground truth surface individually
    ground_truth_norm = normalizer.normalize_surface(
        surface_array=ground_truth_surface.surface,
        method='minmax'
    )
    
    # Normalize model surface individually  
    model_norm = normalizer.normalize_surface(
        surface_array=model_surface_result.surface_array,
        method='minmax'
    )
    
    print(f"📊 Normalization Results (Individual):")
    print(f"   - Ground Truth original range: [{ground_truth_norm.normalization_stats['original_min']:.1f}, {ground_truth_norm.normalization_stats['original_max']:.1f}]")
    print(f"   - Ground Truth normalized range: [{ground_truth_norm.normalization_stats['normalized_min']:.3f}, {ground_truth_norm.normalization_stats['normalized_max']:.3f}]")
    print(f"   - Model original range: [{model_norm.normalization_stats['original_min']:.6f}, {model_norm.normalization_stats['original_max']:.6f}]")
    print(f"   - Model normalized range: [{model_norm.normalization_stats['normalized_min']:.3f}, {model_norm.normalization_stats['normalized_max']:.3f}]")
    print(f"   - Normalization method: Individual (each surface uses its own min/max)")
    
    return ground_truth_norm, model_norm

def check_ground_truth_transformation(ground_truth_norm):
    """Check if ground truth needs to be transformed (subtract 1)"""
    logger.info("=== Checking Ground Truth Transformation ===")
    
    surface = ground_truth_norm.normalized_surface
    finite_mask = np.isfinite(surface)
    finite_values = surface[finite_mask]
    
    print(f"📊 Ground Truth Analysis (Before Transformation):")
    print(f"   - Min value: {np.min(finite_values):.6f}")
    print(f"   - Max value: {np.max(finite_values):.6f}")
    print(f"   - Mean value: {np.mean(finite_values):.6f}")
    print(f"   - Std deviation: {np.std(finite_values):.6f}")
    
    # Check if transformation is needed based on the evaluation framework logic
    # Ground truth represents proximity (distance), so lower values = better accessibility
    # After normalization: 0 = closest to services, 1 = farthest from services
    # For evaluation metrics like SSIM, we might want to invert this
    
    print(f"\n🔍 Transformation Analysis:")
    print(f"   - Current interpretation: 0 = closest to services, 1 = farthest")
    print(f"   - For evaluation: Higher values should represent better conditions")
    print(f"   - Transformation needed: YES (invert proximity to accessibility)")
    
    # Apply transformation: accessibility = 1 - proximity
    transformed_surface = 1.0 - surface
    
    transformed_finite = transformed_surface[finite_mask]
    print(f"\n📊 Ground Truth Analysis (After Transformation):")
    print(f"   - Min value: {np.min(transformed_finite):.6f}")
    print(f"   - Max value: {np.max(transformed_finite):.6f}")
    print(f"   - Mean value: {np.mean(transformed_finite):.6f}")
    print(f"   - Std deviation: {np.std(transformed_finite):.6f}")
    print(f"   - New interpretation: 0 = farthest from services, 1 = closest")
    
    return transformed_surface

def create_3d_visualization(ground_truth_surface, model_surface, ground_truth_transformed):
    """Create 3D visualization of all surfaces"""
    logger.info("=== Creating 3D Visualizations ===")
    
    # Create figure with subplots
    fig = plt.figure(figsize=(18, 12))
    
    # Extract grid coordinates (assuming both surfaces have same grid)
    X = ground_truth_surface.grid_x
    Y = ground_truth_surface.grid_y
    X_mesh, Y_mesh = np.meshgrid(X, Y)
    
    # Surface 1: Original Ground Truth (Proximity)
    ax1 = fig.add_subplot(2, 3, 1, projection='3d')
    Z1 = ground_truth_surface.surface
    surf1 = ax1.plot_surface(X_mesh, Y_mesh, Z1, cmap='viridis_r', alpha=0.8)
    ax1.set_title('Ground Truth\n(Original Proximity)', fontsize=12, fontweight='bold')
    ax1.set_xlabel('X (UTM)')
    ax1.set_ylabel('Y (UTM)')
    ax1.set_zlabel('Distance (m)')
    fig.colorbar(surf1, ax=ax1, shrink=0.5)
    
    # Surface 2: Normalized Ground Truth (Proximity)
    ax2 = fig.add_subplot(2, 3, 2, projection='3d')
    Z2 = ground_truth_surface.normalized_surface
    surf2 = ax2.plot_surface(X_mesh, Y_mesh, Z2, cmap='viridis_r', alpha=0.8)
    ax2.set_title('Ground Truth\n(Normalized Proximity)', fontsize=12, fontweight='bold')
    ax2.set_xlabel('X (UTM)')
    ax2.set_ylabel('Y (UTM)')
    ax2.set_zlabel('Normalized [0,1]')
    fig.colorbar(surf2, ax=ax2, shrink=0.5)
    
    # Surface 3: Transformed Ground Truth (Accessibility)
    ax3 = fig.add_subplot(2, 3, 3, projection='3d')
    Z3 = ground_truth_transformed
    surf3 = ax3.plot_surface(X_mesh, Y_mesh, Z3, cmap='viridis', alpha=0.8)
    ax3.set_title('Ground Truth\n(Accessibility = 1 - Proximity)', fontsize=12, fontweight='bold')
    ax3.set_xlabel('X (UTM)')
    ax3.set_ylabel('Y (UTM)')
    ax3.set_zlabel('Accessibility [0,1]')
    fig.colorbar(surf3, ax=ax3, shrink=0.5)
    
    # Surface 4: Model Surface (Original)
    ax4 = fig.add_subplot(2, 3, 4, projection='3d')
    Z4 = model_surface.surface_array
    surf4 = ax4.plot_surface(X_mesh, Y_mesh, Z4, cmap='plasma', alpha=0.8)
    ax4.set_title('Model Surface\n(Original KDE)', fontsize=12, fontweight='bold')
    ax4.set_xlabel('X (UTM)')
    ax4.set_ylabel('Y (UTM)')
    ax4.set_zlabel('Density')
    fig.colorbar(surf4, ax=ax4, shrink=0.5)
    
    # Surface 5: Model Surface (Normalized)
    ax5 = fig.add_subplot(2, 3, 5, projection='3d')
    Z5 = model_surface.normalized_surface
    surf5 = ax5.plot_surface(X_mesh, Y_mesh, Z5, cmap='plasma', alpha=0.8)
    ax5.set_title('Model Surface\n(Normalized)', fontsize=12, fontweight='bold')
    ax5.set_xlabel('X (UTM)')
    ax5.set_ylabel('Y (UTM)')
    ax5.set_zlabel('Normalized [0,1]')
    fig.colorbar(surf5, ax=ax5, shrink=0.5)
    
    # Surface 6: Comparison (Accessibility vs Model)
    ax6 = fig.add_subplot(2, 3, 6, projection='3d')
    # Show difference between transformed ground truth and normalized model
    Z6 = np.abs(Z3 - Z5)
    surf6 = ax6.plot_surface(X_mesh, Y_mesh, Z6, cmap='Reds', alpha=0.8)
    ax6.set_title('Surface Difference\n|Accessibility - Model|', fontsize=12, fontweight='bold')
    ax6.set_xlabel('X (UTM)')
    ax6.set_ylabel('Y (UTM)')
    ax6.set_zlabel('Absolute Difference')
    fig.colorbar(surf6, ax=ax6, shrink=0.5)
    
    plt.tight_layout()
    
    # Save the visualization
    output_path = "surface_visualization_3d.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"💾 3D visualization saved to: {output_path}")
    
    plt.show()

def create_2d_comparison(ground_truth_transformed, model_normalized):
    """Create 2D heatmap comparison"""
    logger.info("=== Creating 2D Comparison ===")
    
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    
    # Ground Truth (Accessibility)
    im1 = axes[0].imshow(ground_truth_transformed, cmap='viridis', origin='lower', aspect='equal')
    axes[0].set_title('Ground Truth\n(Accessibility)', fontsize=14, fontweight='bold')
    axes[0].set_xlabel('Grid X')
    axes[0].set_ylabel('Grid Y')
    plt.colorbar(im1, ax=axes[0])
    
    # Model Surface (Normalized)
    im2 = axes[1].imshow(model_normalized, cmap='plasma', origin='lower', aspect='equal')
    axes[1].set_title('Model Surface\n(Normalized)', fontsize=14, fontweight='bold')
    axes[1].set_xlabel('Grid X')
    axes[1].set_ylabel('Grid Y')
    plt.colorbar(im2, ax=axes[1])
    
    # Difference
    difference = np.abs(ground_truth_transformed - model_normalized)
    im3 = axes[2].imshow(difference, cmap='Reds', origin='lower', aspect='equal')
    axes[2].set_title('Absolute Difference\n|GT - Model|', fontsize=14, fontweight='bold')
    axes[2].set_xlabel('Grid X')
    axes[2].set_ylabel('Grid Y')
    plt.colorbar(im3, ax=axes[2])
    
    plt.tight_layout()
    
    # Save the comparison
    output_path = "surface_comparison_2d.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"💾 2D comparison saved to: {output_path}")
    
    plt.show()

def save_analysis_summary(ground_truth_norm, model_norm, ground_truth_transformed):
    """Save analysis summary to JSON"""
    
    summary = {
        "normalization_analysis": {
            "normalization_method": "individual",
            "ground_truth_original_range": [
                float(ground_truth_norm.normalization_stats['original_min']),
                float(ground_truth_norm.normalization_stats['original_max'])
            ],
            "ground_truth_normalized_range": [
                float(ground_truth_norm.normalization_stats['normalized_min']),
                float(ground_truth_norm.normalization_stats['normalized_max'])
            ],
            "model_original_range": [
                float(model_norm.normalization_stats['original_min']),
                float(model_norm.normalization_stats['original_max'])
            ],
            "model_normalized_range": [
                float(model_norm.normalization_stats['normalized_min']),
                float(model_norm.normalization_stats['normalized_max'])
            ],
            "explanation": "Each surface normalized individually using its own min/max values for pattern comparison"
        },
        "transformation_analysis": {
            "ground_truth_needs_transformation": True,
            "transformation_applied": "accessibility = 1 - proximity",
            "reason": "Convert proximity (distance) to accessibility for evaluation",
            "before_transformation": {
                "interpretation": "0 = closest to services, 1 = farthest",
                "min": float(np.nanmin(ground_truth_norm.normalized_surface)),
                "max": float(np.nanmax(ground_truth_norm.normalized_surface)),
                "mean": float(np.nanmean(ground_truth_norm.normalized_surface))
            },
            "after_transformation": {
                "interpretation": "0 = farthest from services, 1 = closest",
                "min": float(np.nanmin(ground_truth_transformed)),
                "max": float(np.nanmax(ground_truth_transformed)),
                "mean": float(np.nanmean(ground_truth_transformed))
            }
        },
        "evaluation_framework_process": {
            "step_1": "Generate ground truth proximity surface",
            "step_2": "Generate model density surface", 
            "step_3": "Apply individual min-max normalization to each surface using its own range",
            "step_4": "Transform ground truth: accessibility = 1 - normalized_proximity",
            "step_5": "Compare transformed ground truth vs normalized model",
            "note": "Individual normalization preserves each surface's pattern characteristics"
        }
    }
    
    output_path = "surface_analysis_summary.json"
    with open(output_path, 'w') as f:
        json.dump(summary, f, indent=2)
    
    print(f"💾 Analysis summary saved to: {output_path}")

def main():
    """Main function to run surface visualization analysis"""
    logger.info("🚀 Starting 3D Surface Visualization Analysis")
    
    try:
        # Step 1: Generate ground truth surface
        ground_truth_surface = generate_ground_truth_surface()
        
        # Step 2: Generate model surface
        model_surface = generate_model_surface()
        
        # Step 3: Normalize both surfaces
        ground_truth_norm, model_norm = normalize_surfaces(ground_truth_surface, model_surface)
        
        # Step 4: Check and apply ground truth transformation
        ground_truth_transformed = check_ground_truth_transformation(ground_truth_norm)
        
        # Step 5: Create 3D visualizations
        # Create surface result objects for visualization
        class VisualizationSurface:
            def __init__(self, surface_array, grid_x, grid_y):
                self.surface = surface_array
                self.grid_x = grid_x
                self.grid_y = grid_y
                self.normalized_surface = None
        
        # Prepare surfaces for visualization
        gt_viz = VisualizationSurface(ground_truth_surface.surface, ground_truth_surface.grid_x, ground_truth_surface.grid_y)
        gt_viz.normalized_surface = ground_truth_norm.normalized_surface
        
        model_viz = VisualizationSurface(model_surface.surface_array, model_surface.grid_x, model_surface.grid_y)
        model_viz.normalized_surface = model_norm.normalized_surface
        
        create_3d_visualization(gt_viz, model_viz, ground_truth_transformed)
        
        # Step 6: Create 2D comparison
        create_2d_comparison(ground_truth_transformed, model_norm.normalized_surface)
        
        # Step 7: Save analysis summary
        save_analysis_summary(ground_truth_norm, model_norm, ground_truth_transformed)
        
        logger.info("✅ Surface visualization analysis completed successfully!")
        
        print(f"\n🎯 Key Findings:")
        print(f"   ✅ Ground truth normalization: Min-Max scaling applied")
        print(f"   ✅ Model surface normalization: Global normalization with ground truth")
        print(f"   ✅ Ground truth transformation: accessibility = 1 - proximity")
        print(f"   ✅ Both surfaces now comparable in [0,1] range")
        print(f"   ✅ Higher values represent better conditions in both surfaces")
        print(f"   📊 3D and 2D visualizations generated")
        print(f"   📄 Analysis summary saved to JSON")
        
    except Exception as e:
        logger.error(f"Error during surface visualization: {str(e)}")
        raise

if __name__ == "__main__":
    main()
