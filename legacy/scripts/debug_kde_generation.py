#!/usr/bin/env python3
"""
Debug KDE Generation Script

Investigates step by step why the KDE surfaces are generating all zeros.
"""

import sys
import logging
from pathlib import Path
import numpy as np
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon
import matplotlib.pyplot as plt

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.evaluation.surface_generator import NodeSurfaceGenerator
from indicator_engine.utils.adaptive_kde import AdaptiveKDE, StandardDeviationalEllipse

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_and_inspect_nodes():
    """Load and inspect node data"""
    logger.info("=== Loading and Inspecting Node Data ===")
    
    # Load K-means data
    kmeans_path = Path("results_Alcorcón/kmeans_clusters.geojson")
    kmeans_gdf = gpd.read_file(kmeans_path)
    
    print(f"📊 K-means Data Inspection:")
    print(f"   - Total nodes: {len(kmeans_gdf)}")
    print(f"   - Columns: {list(kmeans_gdf.columns)}")
    print(f"   - CRS: {kmeans_gdf.crs}")
    print(f"   - Geometry type: {kmeans_gdf.geometry.geom_type.iloc[0]}")
    
    # Check coordinate ranges
    bounds = kmeans_gdf.bounds
    print(f"   - X range: {bounds.minx.min():.1f} - {bounds.maxx.max():.1f}")
    print(f"   - Y range: {bounds.miny.min():.1f} - {bounds.maxy.max():.1f}")
    
    # Check population data
    if 'population' in kmeans_gdf.columns:
        pop_stats = kmeans_gdf['population'].describe()
        print(f"   - Population stats:")
        print(f"     * Total: {kmeans_gdf['population'].sum()}")
        print(f"     * Mean: {pop_stats['mean']:.1f}")
        print(f"     * Min: {pop_stats['min']}")
        print(f"     * Max: {pop_stats['max']}")
        print(f"     * Zero population nodes: {(kmeans_gdf['population'] == 0).sum()}")
    
    # Check cluster distribution
    if 'cluster' in kmeans_gdf.columns:
        cluster_counts = kmeans_gdf['cluster'].value_counts()
        print(f"   - Cluster distribution: {dict(cluster_counts.head())}")
    elif 'cluster_id' in kmeans_gdf.columns:
        cluster_counts = kmeans_gdf['cluster_id'].value_counts()
        print(f"   - Cluster distribution: {dict(cluster_counts.head())}")
    
    # Sample first few nodes
    print(f"\n📋 Sample nodes:")
    sample_cols = ['geometry', 'population']
    if 'cluster' in kmeans_gdf.columns:
        sample_cols.append('cluster')
    elif 'cluster_id' in kmeans_gdf.columns:
        sample_cols.append('cluster_id')
    
    for i, row in kmeans_gdf[sample_cols].head(5).iterrows():
        geom = row['geometry']
        pop = row['population']
        cluster = row.get('cluster', row.get('cluster_id', 'N/A'))
        print(f"   Node {i}: ({geom.x:.1f}, {geom.y:.1f}), pop={pop}, cluster={cluster}")
    
    return kmeans_gdf

def test_bounds_calculation():
    """Test bounds calculation"""
    logger.info("=== Testing Bounds Calculation ===")
    
    # Approximate Alcorcón bounds (from previous runs)
    test_bounds = (404000, 4465000, 414000, 4475000)  # x_min, y_min, x_max, y_max
    
    print(f"📏 Test bounds: {test_bounds}")
    print(f"   - Width: {test_bounds[2] - test_bounds[0]:.0f}m")
    print(f"   - Height: {test_bounds[3] - test_bounds[1]:.0f}m")
    
    # Calculate grid dimensions
    resolution = 200.0
    n_x = int(np.ceil((test_bounds[2] - test_bounds[0]) / resolution))
    n_y = int(np.ceil((test_bounds[3] - test_bounds[1]) / resolution))
    
    print(f"   - Grid dimensions: {n_x} x {n_y}")
    print(f"   - Total cells: {n_x * n_y}")
    
    return test_bounds

def test_kde_parameters(nodes_gdf, bounds):
    """Test KDE parameter calculation"""
    logger.info("=== Testing KDE Parameters ===")
    
    # Filter nodes within bounds
    x_min, y_min, x_max, y_max = bounds
    
    # Get node coordinates
    node_coords = []
    node_populations = []
    
    for idx, row in nodes_gdf.iterrows():
        x, y = row.geometry.x, row.geometry.y
        pop = row['population']
        
        # Check if node is within bounds
        if x_min <= x <= x_max and y_min <= y <= y_max:
            node_coords.append((x, y))
            node_populations.append(pop)
    
    print(f"📍 Nodes within bounds:")
    print(f"   - Total nodes in dataset: {len(nodes_gdf)}")
    print(f"   - Nodes within bounds: {len(node_coords)}")
    print(f"   - Percentage within bounds: {len(node_coords)/len(nodes_gdf)*100:.1f}%")
    
    if len(node_coords) == 0:
        print("❌ NO NODES WITHIN BOUNDS - This explains the zero KDE values!")
        return None
    
    # Test bandwidth calculation
    bandwidth_factor = 1.0
    min_bandwidth = 150.0
    
    # Calculate adaptive bandwidth for first few nodes
    sde_calculator = StandardDeviationalEllipse()
    
    print(f"\n🔧 Testing bandwidth calculation:")
    print(f"   - Bandwidth factor: {bandwidth_factor}")
    print(f"   - Min bandwidth: {min_bandwidth}")
    
    # Test with first cluster
    cluster_col = 'cluster' if 'cluster' in nodes_gdf.columns else 'cluster_id'
    first_cluster = nodes_gdf[cluster_col].iloc[0]
    cluster_nodes = nodes_gdf[nodes_gdf[cluster_col] == first_cluster]
    
    if len(cluster_nodes) > 0:
        # Extract coordinates and weights
        coords = [(row.geometry.x, row.geometry.y) for _, row in cluster_nodes.iterrows()]
        weights = cluster_nodes['population'].values
        
        print(f"   - Testing cluster {first_cluster}: {len(cluster_nodes)} nodes")
        print(f"   - Total population: {weights.sum()}")
        
        if len(coords) >= 3 and weights.sum() > 0:
            try:
                sde_result = sde_calculator.calculate_sde(coords, weights)
                print(f"   - SDE calculation successful:")
                print(f"     * Semi-major axis: {sde_result['semi_major_axis']:.1f}m")
                print(f"     * Semi-minor axis: {sde_result['semi_minor_axis']:.1f}m")
                print(f"     * Rotation angle: {sde_result['rotation_angle']:.1f}°")
            except Exception as e:
                print(f"   - SDE calculation failed: {e}")
        else:
            print(f"   - Insufficient data for SDE calculation")
    
    return node_coords, node_populations

def test_kde_generation_step_by_step(nodes_gdf, bounds):
    """Test KDE generation step by step"""
    logger.info("=== Testing KDE Generation Step by Step ===")
    
    # Initialize surface generator
    surface_generator = NodeSurfaceGenerator(target_crs="EPSG:25830")
    
    print(f"🔄 Testing surface generation:")
    print(f"   - Target CRS: EPSG:25830")
    print(f"   - Bounds: {bounds}")
    
    # Test with small subset first
    test_nodes = nodes_gdf.head(10).copy()
    
    print(f"   - Testing with {len(test_nodes)} nodes")
    
    try:
        # Generate surface with debug info
        surface = surface_generator.generate_surface(
            nodes_data=test_nodes,
            output_resolution=200.0,
            bandwidth_factor=1.0,
            min_bandwidth=150.0,
            population_column='population',
            cluster_column='cluster' if 'cluster' in test_nodes.columns else 'cluster_id',
            bounds=bounds
        )
        
        print(f"✅ Surface generation successful:")
        print(f"   - Shape: {surface.surface_array.shape}")
        print(f"   - Value range: {np.nanmin(surface.surface_array):.6f} - {np.nanmax(surface.surface_array):.6f}")
        print(f"   - Total density: {np.nansum(surface.surface_array):.6f}")
        print(f"   - Non-zero cells: {np.count_nonzero(surface.surface_array)}")
        print(f"   - Processing time: {surface.processing_time:.3f}s")
        
        return surface
        
    except Exception as e:
        print(f"❌ Surface generation failed: {e}")
        logger.exception("Detailed error:")
        return None

def test_adaptive_kde_directly(nodes_gdf, bounds):
    """Test AdaptiveKDE class directly"""
    logger.info("=== Testing AdaptiveKDE Directly ===")
    
    # Create grid
    x_min, y_min, x_max, y_max = bounds
    resolution = 200.0
    
    x_coords = np.arange(x_min, x_max + resolution, resolution)
    y_coords = np.arange(y_min, y_max + resolution, resolution)
    X, Y = np.meshgrid(x_coords, y_coords)
    
    print(f"🔢 Grid setup:")
    print(f"   - X coords: {len(x_coords)} points ({x_coords[0]:.0f} to {x_coords[-1]:.0f})")
    print(f"   - Y coords: {len(y_coords)} points ({y_coords[0]:.0f} to {y_coords[-1]:.0f})")
    print(f"   - Grid shape: {X.shape}")
    
    # Prepare node data
    cluster_col = 'cluster' if 'cluster' in nodes_gdf.columns else 'cluster_id'
    
    # Test with first cluster only
    first_cluster = nodes_gdf[cluster_col].iloc[0]
    cluster_nodes = nodes_gdf[nodes_gdf[cluster_col] == first_cluster].head(5)  # Just first 5 nodes
    
    print(f"🎯 Testing with cluster {first_cluster}: {len(cluster_nodes)} nodes")
    
    # Extract data
    node_data = []
    for idx, row in cluster_nodes.iterrows():
        node_data.append({
            'x': row.geometry.x,
            'y': row.geometry.y,
            'population': row['population'],
            'cluster': row[cluster_col]
        })
    
    print(f"📍 Node positions and populations:")
    for i, node in enumerate(node_data):
        print(f"   Node {i}: ({node['x']:.1f}, {node['y']:.1f}), pop={node['population']}")
    
    # Check if nodes are within bounds
    nodes_in_bounds = 0
    for node in node_data:
        if x_min <= node['x'] <= x_max and y_min <= node['y'] <= y_max:
            nodes_in_bounds += 1
    
    print(f"   - Nodes within bounds: {nodes_in_bounds}/{len(node_data)}")
    
    if nodes_in_bounds == 0:
        print("❌ NO NODES WITHIN BOUNDS!")
        print(f"   - Bounds: ({x_min}, {y_min}) to ({x_max}, {y_max})")
        print(f"   - Node X range: {min(n['x'] for n in node_data):.1f} to {max(n['x'] for n in node_data):.1f}")
        print(f"   - Node Y range: {min(n['y'] for n in node_data):.1f} to {max(n['y'] for n in node_data):.1f}")
        return None
    
    # Initialize AdaptiveKDE
    try:
        adaptive_kde = AdaptiveKDE()
        
        # Generate surface
        kde_surface = adaptive_kde.generate_kde_surface(
            node_data=node_data,
            grid_x=X,
            grid_y=Y,
            bandwidth_factor=1.0,
            min_bandwidth=150.0
        )
        
        print(f"✅ Direct KDE generation successful:")
        print(f"   - Surface shape: {kde_surface.shape}")
        print(f"   - Value range: {np.nanmin(kde_surface):.6f} - {np.nanmax(kde_surface):.6f}")
        print(f"   - Total density: {np.nansum(kde_surface):.6f}")
        print(f"   - Non-zero cells: {np.count_nonzero(kde_surface)}")
        
        return kde_surface
        
    except Exception as e:
        print(f"❌ Direct KDE generation failed: {e}")
        logger.exception("Detailed error:")
        return None

def visualize_debug_results(nodes_gdf, bounds, kde_surface=None):
    """Create debug visualization"""
    logger.info("=== Creating Debug Visualization ===")
    
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    
    # Plot 1: Node locations vs bounds
    ax1 = axes[0]
    
    # Plot bounds rectangle
    x_min, y_min, x_max, y_max = bounds
    rect_x = [x_min, x_max, x_max, x_min, x_min]
    rect_y = [y_min, y_min, y_max, y_max, y_min]
    ax1.plot(rect_x, rect_y, 'r-', linewidth=2, label='Evaluation bounds')
    
    # Plot nodes
    x_coords = [geom.x for geom in nodes_gdf.geometry]
    y_coords = [geom.y for geom in nodes_gdf.geometry]
    populations = nodes_gdf['population']
    
    scatter = ax1.scatter(x_coords, y_coords, c=populations, s=50, alpha=0.7, cmap='viridis')
    ax1.set_xlabel('X (UTM)')
    ax1.set_ylabel('Y (UTM)')
    ax1.set_title('Node Locations vs Evaluation Bounds')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    plt.colorbar(scatter, ax=ax1, label='Population')
    
    # Plot 2: KDE surface (if available)
    ax2 = axes[1]
    
    if kde_surface is not None:
        im = ax2.imshow(kde_surface, origin='lower', cmap='plasma', aspect='equal')
        ax2.set_title('KDE Surface')
        ax2.set_xlabel('Grid X')
        ax2.set_ylabel('Grid Y')
        plt.colorbar(im, ax=ax2, label='Density')
    else:
        ax2.text(0.5, 0.5, 'KDE Surface\nNot Generated', 
                ha='center', va='center', transform=ax2.transAxes, fontsize=14)
        ax2.set_title('KDE Surface (Failed)')
    
    plt.tight_layout()
    
    # Save visualization
    output_path = "kde_debug_visualization.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"💾 Debug visualization saved to: {output_path}")
    
    plt.show()

def main():
    """Main debug function"""
    logger.info("🔍 Starting KDE Generation Debug")
    
    try:
        # Step 1: Load and inspect nodes
        nodes_gdf = load_and_inspect_nodes()
        
        # Step 2: Test bounds calculation
        bounds = test_bounds_calculation()
        
        # Step 3: Test KDE parameters
        node_coords, node_populations = test_kde_parameters(nodes_gdf, bounds)
        
        if node_coords is None:
            print("\n❌ CRITICAL ISSUE: No nodes within evaluation bounds!")
            print("🔧 SOLUTION: Adjust bounds to include node locations or check coordinate systems")
            return
        
        # Step 4: Test KDE generation step by step
        surface = test_kde_generation_step_by_step(nodes_gdf, bounds)
        
        # Step 5: Test AdaptiveKDE directly
        kde_surface = test_adaptive_kde_directly(nodes_gdf, bounds)
        
        # Step 6: Create debug visualization
        visualize_debug_results(nodes_gdf, bounds, kde_surface)
        
        print(f"\n🎯 Debug Summary:")
        print(f"   - Nodes loaded: ✅")
        print(f"   - Bounds calculated: ✅")
        print(f"   - Nodes within bounds: {'✅' if node_coords else '❌'}")
        print(f"   - Surface generation: {'✅' if surface else '❌'}")
        print(f"   - Direct KDE: {'✅' if kde_surface is not None else '❌'}")
        
        if kde_surface is not None and np.nanmax(kde_surface) > 0:
            print(f"   - KDE values: ✅ (max: {np.nanmax(kde_surface):.6f})")
        else:
            print(f"   - KDE values: ❌ (all zeros)")
        
    except Exception as e:
        logger.error(f"Debug failed: {str(e)}")
        raise

if __name__ == "__main__":
    main()
