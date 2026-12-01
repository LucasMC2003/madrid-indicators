#!/usr/bin/env python3
"""
Zona Sur Accessibility Indicators Visualization

Generates gradient map visualizations for both Standard 2SFCA and Enhanced 2SFCA
healthcare accessibility indicators over the zona sur area (Alcorcón, Fuenlabrada, Leganés).
"""

import logging
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.patches import Patch
from shapely.geometry import Point
import json
from typing import Dict, Any, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add src to path to import shared paths utility
sys.path.append(str(Path(__file__).parent / "src"))
from shared.config.paths import (
    zona_sur_visualization_dir,
    resolve_first_existing,
)

def load_zona_sur_data():
    """Load zona sur accessibility data and create GeoDataFrames"""
    logger.info("Loading zona sur accessibility data...")
    
    # Load Standard 2SFCA results (prefer results/ mirror, fallback to legacy path)
    standard_path = resolve_first_existing(
        Path("results/accessibility_results/zona_sur_schac2_unified_accessibility.csv"),
        Path("accessibility_results/zona_sur_schac2_unified_accessibility.csv"),
    )
    standard_df = pd.read_csv(standard_path)

    # Load Enhanced 2SFCA results (prefer results/ mirror, fallback to legacy path)
    enhanced_path = resolve_first_existing(
        Path("results/accessibility_results/zona_sur_schac2_unified_enhanced_accessibility.csv"),
        Path("accessibility_results/zona_sur_schac2_unified_enhanced_accessibility.csv"),
    )
    enhanced_df = pd.read_csv(enhanced_path)
    
    # Create geometry from coordinates
    standard_gdf = gpd.GeoDataFrame(
        standard_df,
        geometry=[Point(x, y) for x, y in zip(standard_df['centroid_x'], standard_df['centroid_y'])],
        crs='EPSG:25830'
    )
    
    enhanced_gdf = gpd.GeoDataFrame(
        enhanced_df,
        geometry=[Point(x, y) for x, y in zip(enhanced_df['centroid_x'], enhanced_df['centroid_y'])],
        crs='EPSG:25830'
    )
    
    logger.info(f"✓ Loaded Standard 2SFCA: {len(standard_gdf)} nodes")
    logger.info(f"✓ Loaded Enhanced 2SFCA: {len(enhanced_gdf)} nodes")
    
    return standard_gdf, enhanced_gdf

def load_municipality_boundaries():
    """Load municipality boundaries for zona sur"""
    logger.info("Loading municipality boundaries...")
    
    # Try to find municipality boundary files
    boundary_files = []
    for municipality in ['alcorcon', 'fuenlabrada', 'leganes']:
        # Look for boundary files in common locations
        possible_paths = [
            f"Raw-data/28_UA_17012025_SHP/*/LIMITE.shp",
            f"results_{municipality.title()}/municipality_boundary.geojson",
            f"municipality_boundaries/{municipality}.shp"
        ]
        
        # For now, we'll create approximate boundaries from the data points
        logger.info(f"Will derive {municipality} boundary from data points")
    
    return None  # Will use data-derived boundaries

def create_accessibility_gradient_map(gdf, value_column, title, output_path, 
                                    municipality_colors=None, show_zero_areas=True):
    """Create gradient map visualization for accessibility indicators using area coverage"""
    logger.info(f"Creating gradient map: {title}")
    
    # Set up the plot
    fig, ax = plt.subplots(1, 1, figsize=(16, 12))
    
    # Create circular areas based on area_km2 column for proper coverage visualization
    from matplotlib.patches import Circle
    import math
    
    # Define color schemes
    if show_zero_areas and (gdf[value_column] == 0).any():
        # Create custom colormap with distinct color for zero values
        colors = ['#FF0000', '#FFFF00', '#00FF00', '#0000FF']  # Red -> Yellow -> Green -> Blue
        n_bins = 100
        cmap = mcolors.LinearSegmentedColormap.from_list('accessibility', colors, N=n_bins)
        
        # Separate zero and non-zero values
        zero_mask = gdf[value_column] == 0
        non_zero_gdf = gdf[~zero_mask]
        zero_gdf = gdf[zero_mask]
        
        # Plot zero accessibility areas as red circles (lowest value in colormap)
        if len(zero_gdf) > 0:
            for idx, row in zero_gdf.iterrows():
                # Calculate radius from area (area = π * r²)
                area_km2 = row.get('area_km2', 0.01)  # Default small area if missing
                radius_km = math.sqrt(area_km2 / math.pi)
                radius_m = radius_km * 1000  # Convert to meters for UTM coordinates
                
                # Use red color (start of colormap) for zero values
                circle = Circle(
                    (row.geometry.x, row.geometry.y), 
                    radius_m, 
                    color='#FF0000',  # Red color for zero accessibility
                    alpha=0.8,
                    edgecolor='white',
                    linewidth=0.5,
                    label='Zero Accessibility' if idx == zero_gdf.index[0] else ""
                )
                ax.add_patch(circle)
        
        # Plot non-zero values with gradient circles
        if len(non_zero_gdf) > 0:
            # Normalize values for colormap
            vmin, vmax = non_zero_gdf[value_column].min(), non_zero_gdf[value_column].max()
            norm = plt.Normalize(vmin=vmin, vmax=vmax)
            
            for idx, row in non_zero_gdf.iterrows():
                # Calculate radius from area
                area_km2 = row.get('area_km2', 0.01)
                radius_km = math.sqrt(area_km2 / math.pi)
                radius_m = radius_km * 1000
                
                # Get color from colormap
                color = cmap(norm(row[value_column]))
                
                circle = Circle(
                    (row.geometry.x, row.geometry.y),
                    radius_m,
                    color=color,
                    alpha=0.7,
                    edgecolor='white',
                    linewidth=0.5
                )
                ax.add_patch(circle)
            
            # Add colorbar for non-zero values
            sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
            sm.set_array([])
            cbar = plt.colorbar(sm, ax=ax, fraction=0.046, pad=0.04)
            cbar.set_label('Accessibility Score', fontsize=12, fontweight='bold')
    else:
        # Standard gradient without zero handling
        colors = ['#FF0000', '#FFFF00', '#00FF00', '#0000FF']
        cmap = mcolors.LinearSegmentedColormap.from_list('accessibility', colors, N=100)
        
        # Normalize values
        vmin, vmax = gdf[value_column].min(), gdf[value_column].max()
        norm = plt.Normalize(vmin=vmin, vmax=vmax)
        
        # Plot all areas as circles
        for idx, row in gdf.iterrows():
            # Calculate radius from area
            area_km2 = row.get('area_km2', 0.01)
            radius_km = math.sqrt(area_km2 / math.pi)
            radius_m = radius_km * 1000
            
            # Get color from colormap
            color = cmap(norm(row[value_column]))
            
            circle = Circle(
                (row.geometry.x, row.geometry.y),
                radius_m,
                color=color,
                alpha=0.7,
                edgecolor='white',
                linewidth=0.5
            )
            ax.add_patch(circle)
        
        # Add colorbar
        sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
        sm.set_array([])
        cbar = plt.colorbar(sm, ax=ax, fraction=0.046, pad=0.04)
        cbar.set_label('Accessibility Score', fontsize=12, fontweight='bold')
    
    # Add municipality boundaries using convex hulls
    if municipality_colors is None:
        municipality_colors = {
            'Alcorcón': '#FF6B6B',
            'Fuenlabrada': '#4ECDC4', 
            'Leganés': '#45B7D1'
        }
    
    for municipality in gdf['municipality'].unique():
        muni_gdf = gdf[gdf['municipality'] == municipality]
        if len(muni_gdf) > 3:  # Need at least 3 points for convex hull
            try:
                hull = muni_gdf.geometry.union_all().convex_hull
            except AttributeError:
                # Fallback for older geopandas versions
                hull = muni_gdf.geometry.unary_union.convex_hull
            
            hull_gdf = gpd.GeoDataFrame([1], geometry=[hull], crs=gdf.crs)
            hull_gdf.boundary.plot(
                ax=ax, 
                color=municipality_colors.get(municipality, 'gray'),
                linewidth=3,
                alpha=0.8,
                label=f'{municipality} Boundary'
            )
    
    # Styling
    ax.set_title(title, fontsize=16, fontweight='bold', pad=20)
    ax.set_xlabel('UTM Easting (m)', fontsize=12)
    ax.set_ylabel('UTM Northing (m)', fontsize=12)
    
    # Add grid
    ax.grid(True, alpha=0.3)
    
    # Add legend for municipalities
    legend_elements = [
        Patch(facecolor=municipality_colors.get(muni, 'gray'), 
              label=muni, alpha=0.7)
        for muni in gdf['municipality'].unique()
    ]
    
    if show_zero_areas and (gdf[value_column] == 0).any():
        legend_elements.append(Patch(facecolor='#FF0000', label='Zero Accessibility', alpha=0.8))
    
    ax.legend(handles=legend_elements, loc='upper right', fontsize=10)
    
    # Set aspect ratio to equal for proper geographic representation
    ax.set_aspect('equal')
    
    # Set axis limits to encompass all circles
    all_x = [row.geometry.x for _, row in gdf.iterrows()]
    all_y = [row.geometry.y for _, row in gdf.iterrows()]
    max_radius = max([math.sqrt(row.get('area_km2', 0.01) / math.pi) * 1000 for _, row in gdf.iterrows()])
    
    ax.set_xlim(min(all_x) - max_radius * 1.1, max(all_x) + max_radius * 1.1)
    ax.set_ylim(min(all_y) - max_radius * 1.1, max(all_y) + max_radius * 1.1)
    
    # Adjust layout and save
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    logger.info(f"✓ Saved gradient map: {output_path}")
    return output_path

def create_comparative_visualization(standard_gdf, enhanced_gdf, output_dir):
    """Create side-by-side comparison of both indicators using area coverage"""
    logger.info("Creating comparative visualization...")
    
    from matplotlib.patches import Circle
    import math
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(24, 12))
    
    municipality_colors = {
        'Alcorcón': '#FF6B6B',
        'Fuenlabrada': '#4ECDC4', 
        'Leganés': '#45B7D1'
    }
    
    # Standard 2SFCA (Left panel) - Area coverage visualization
    colors = ['#FF0000', '#FFFF00', '#00FF00', '#0000FF']
    cmap = mcolors.LinearSegmentedColormap.from_list('accessibility', colors, N=100)
    
    # Normalize values for standard 2SFCA
    vmin1, vmax1 = standard_gdf['accessibility_score'].min(), standard_gdf['accessibility_score'].max()
    norm1 = plt.Normalize(vmin=vmin1, vmax=vmax1)
    
    for idx, row in standard_gdf.iterrows():
        # Calculate radius from area
        area_km2 = row.get('area_km2', 0.01)
        radius_km = math.sqrt(area_km2 / math.pi)
        radius_m = radius_km * 1000
        
        # Get color from colormap
        color = cmap(norm1(row['accessibility_score']))
        
        circle = Circle(
            (row.geometry.x, row.geometry.y),
            radius_m,
            color=color,
            alpha=0.7,
            edgecolor='white',
            linewidth=0.5
        )
        ax1.add_patch(circle)
    
    # Enhanced 2SFCA (Right panel) - Area coverage with zero handling
    zero_mask = enhanced_gdf['enhanced_accessibility_score'] == 0
    non_zero_enhanced = enhanced_gdf[~zero_mask]
    zero_enhanced = enhanced_gdf[zero_mask]
    
    # Plot zero areas as red circles (lowest value in colormap)
    for idx, row in zero_enhanced.iterrows():
        area_km2 = row.get('area_km2', 0.01)
        radius_km = math.sqrt(area_km2 / math.pi)
        radius_m = radius_km * 1000
        
        circle = Circle(
            (row.geometry.x, row.geometry.y),
            radius_m,
            color='#FF0000',  # Red color for zero accessibility
            alpha=0.8,
            edgecolor='white',
            linewidth=0.5
        )
        ax2.add_patch(circle)
    
    # Plot non-zero enhanced values
    if len(non_zero_enhanced) > 0:
        vmin2, vmax2 = non_zero_enhanced['enhanced_accessibility_score'].min(), non_zero_enhanced['enhanced_accessibility_score'].max()
        norm2 = plt.Normalize(vmin=vmin2, vmax=vmax2)
        
        for idx, row in non_zero_enhanced.iterrows():
            area_km2 = row.get('area_km2', 0.01)
            radius_km = math.sqrt(area_km2 / math.pi)
            radius_m = radius_km * 1000
            
            color = cmap(norm2(row['enhanced_accessibility_score']))
            
            circle = Circle(
                (row.geometry.x, row.geometry.y),
                radius_m,
                color=color,
                alpha=0.7,
                edgecolor='white',
                linewidth=0.5
            )
            ax2.add_patch(circle)
    
    # Add municipality boundaries to both panels
    for ax, gdf in [(ax1, standard_gdf), (ax2, enhanced_gdf)]:
        for municipality in gdf['municipality'].unique():
            muni_gdf = gdf[gdf['municipality'] == municipality]
            if len(muni_gdf) > 3:
                try:
                    hull = muni_gdf.geometry.union_all().convex_hull
                except AttributeError:
                    hull = muni_gdf.geometry.unary_union.convex_hull
                
                hull_gdf = gpd.GeoDataFrame([1], geometry=[hull], crs=gdf.crs)
                hull_gdf.boundary.plot(
                    ax=ax, 
                    color=municipality_colors.get(municipality, 'gray'),
                    linewidth=2,
                    alpha=0.8
                )
        
        # Set equal aspect and proper limits for each panel
        ax.set_aspect('equal')
        all_x = [row.geometry.x for _, row in gdf.iterrows()]
        all_y = [row.geometry.y for _, row in gdf.iterrows()]
        max_radius = max([math.sqrt(row.get('area_km2', 0.01) / math.pi) * 1000 for _, row in gdf.iterrows()])
        
        ax.set_xlim(min(all_x) - max_radius * 1.1, max(all_x) + max_radius * 1.1)
        ax.set_ylim(min(all_y) - max_radius * 1.1, max(all_y) + max_radius * 1.1)
    
    # Styling
    ax1.set_title('Standard 2SFCA Healthcare Accessibility', fontsize=14, fontweight='bold')
    ax2.set_title('Enhanced 2SFCA Healthcare Accessibility', fontsize=14, fontweight='bold')
    
    for ax in [ax1, ax2]:
        ax.set_xlabel('UTM Easting (m)', fontsize=10)
        ax.set_ylabel('UTM Northing (m)', fontsize=10)
        ax.grid(True, alpha=0.3)
    
    # Add colorbars
    sm1 = plt.cm.ScalarMappable(cmap=cmap, norm=norm1)
    sm1.set_array([])
    cbar1 = plt.colorbar(sm1, ax=ax1, fraction=0.046, pad=0.04)
    cbar1.set_label('Accessibility Score', fontsize=10)
    
    if len(non_zero_enhanced) > 0:
        sm2 = plt.cm.ScalarMappable(cmap=cmap, norm=norm2)
        sm2.set_array([])
        cbar2 = plt.colorbar(sm2, ax=ax2, fraction=0.046, pad=0.04)
        cbar2.set_label('Enhanced Accessibility Score', fontsize=10)
    
    # Add overall title and legend
    fig.suptitle('Zona Sur Healthcare Accessibility Indicators Comparison\n(Alcorcón, Fuenlabrada, Leganés)', 
                 fontsize=16, fontweight='bold', y=0.95)
    
    # Add legend for municipalities
    legend_elements = [
        Patch(facecolor=municipality_colors.get(muni, 'gray'), 
              label=muni, alpha=0.7)
        for muni in standard_gdf['municipality'].unique()
    ]
    legend_elements.append(Patch(facecolor='#FF0000', label='Zero Accessibility (Enhanced)', alpha=0.8))
    
    fig.legend(handles=legend_elements, loc='lower center', ncol=4, fontsize=12, bbox_to_anchor=(0.5, 0.02))
    
    plt.tight_layout()
    plt.subplots_adjust(bottom=0.1, top=0.9)
    
    output_path = output_dir / "zona_sur_accessibility_comparison.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    logger.info(f"✓ Saved comparative visualization: {output_path}")
    return output_path

def generate_statistics_summary(standard_gdf, enhanced_gdf, output_dir):
    """Generate statistics summary for the visualizations"""
    logger.info("Generating visualization statistics summary...")
    
    stats = {
        'visualization_metadata': {
            'generation_timestamp': pd.Timestamp.now().isoformat(),
            'total_nodes': len(standard_gdf),
            'municipalities': list(standard_gdf['municipality'].unique()),
            'coordinate_system': 'EPSG:25830 (ETRS89/UTM Zone 30N)'
        },
        'standard_2sfca_stats': {
            'min_accessibility': float(standard_gdf['accessibility_score'].min()),
            'max_accessibility': float(standard_gdf['accessibility_score'].max()),
            'mean_accessibility': float(standard_gdf['accessibility_score'].mean()),
            'std_accessibility': float(standard_gdf['accessibility_score'].std()),
            'zero_accessibility_count': int((standard_gdf['accessibility_score'] == 0).sum()),
            'zero_accessibility_percentage': float((standard_gdf['accessibility_score'] == 0).mean() * 100)
        },
        'enhanced_2sfca_stats': {
            'min_accessibility': float(enhanced_gdf['enhanced_accessibility_score'].min()),
            'max_accessibility': float(enhanced_gdf['enhanced_accessibility_score'].max()),
            'mean_accessibility': float(enhanced_gdf['enhanced_accessibility_score'].mean()),
            'std_accessibility': float(enhanced_gdf['enhanced_accessibility_score'].std()),
            'zero_accessibility_count': int((enhanced_gdf['enhanced_accessibility_score'] == 0).sum()),
            'zero_accessibility_percentage': float((enhanced_gdf['enhanced_accessibility_score'] == 0).mean() * 100)
        },
        'municipality_breakdown': {}
    }
    
    # Municipality-level statistics
    for municipality in standard_gdf['municipality'].unique():
        std_muni = standard_gdf[standard_gdf['municipality'] == municipality]
        enh_muni = enhanced_gdf[enhanced_gdf['municipality'] == municipality]
        
        stats['municipality_breakdown'][municipality] = {
            'node_count': len(std_muni),
            'population': int(std_muni['population'].sum()),
            'standard_mean': float(std_muni['accessibility_score'].mean()),
            'enhanced_mean': float(enh_muni['enhanced_accessibility_score'].mean()),
            'standard_zero_pct': float((std_muni['accessibility_score'] == 0).mean() * 100),
            'enhanced_zero_pct': float((enh_muni['enhanced_accessibility_score'] == 0).mean() * 100)
        }
    
    # Save statistics
    stats_path = output_dir / "zona_sur_visualization_statistics.json"
    with open(stats_path, 'w') as f:
        json.dump(stats, f, indent=2)
    
    logger.info(f"✓ Saved statistics: {stats_path}")
    return stats

def main():
    """Main execution function"""
    logger.info("=== Starting Zona Sur Accessibility Indicators Visualization ===")
    
    try:
        # Create output directory under centralized results/
        output_dir = zona_sur_visualization_dir()
        
        # Load data
        standard_gdf, enhanced_gdf = load_zona_sur_data()
        
        # Generate individual gradient maps
        standard_map = create_accessibility_gradient_map(
            standard_gdf,
            'accessibility_score',
            'Zona Sur - Standard 2SFCA Healthcare Accessibility\n(Alcorcón, Fuenlabrada, Leganés)',
            output_dir / "zona_sur_standard_2sfca_gradient.png",
            show_zero_areas=False
        )
        
        enhanced_map = create_accessibility_gradient_map(
            enhanced_gdf,
            'enhanced_accessibility_score',
            'Zona Sur - Enhanced 2SFCA Healthcare Accessibility\n(Alcorcón, Fuenlabrada, Leganés)',
            output_dir / "zona_sur_enhanced_2sfca_gradient.png",
            show_zero_areas=True
        )
        
        # Generate comparative visualization
        comparison_map = create_comparative_visualization(
            standard_gdf, enhanced_gdf, output_dir
        )
        
        # Generate statistics
        stats = generate_statistics_summary(standard_gdf, enhanced_gdf, output_dir)
        
        # Print summary
        print("\n" + "="*80)
        print("ZONA SUR ACCESSIBILITY INDICATORS VISUALIZATION RESULTS")
        print("="*80)
        print(f"📊 Total Nodes Visualized: {len(standard_gdf):,}")
        print(f"🏘️  Municipalities: {', '.join(standard_gdf['municipality'].unique())}")
        print(f"👥 Total Population: {standard_gdf['population'].sum():,}")
        print(f"📍 Coordinate System: EPSG:25830 (UTM Zone 30N)")
        
        print(f"\n📈 STANDARD 2SFCA STATISTICS:")
        print(f"   • Range: {stats['standard_2sfca_stats']['min_accessibility']:.6f} - {stats['standard_2sfca_stats']['max_accessibility']:.6f}")
        print(f"   • Mean: {stats['standard_2sfca_stats']['mean_accessibility']:.6f}")
        print(f"   • Zero Accessibility: {stats['standard_2sfca_stats']['zero_accessibility_count']} nodes ({stats['standard_2sfca_stats']['zero_accessibility_percentage']:.2f}%)")
        
        print(f"\n🎯 ENHANCED 2SFCA STATISTICS:")
        print(f"   • Range: {stats['enhanced_2sfca_stats']['min_accessibility']:.6f} - {stats['enhanced_2sfca_stats']['max_accessibility']:.6f}")
        print(f"   • Mean: {stats['enhanced_2sfca_stats']['mean_accessibility']:.6f}")
        print(f"   • Zero Accessibility: {stats['enhanced_2sfca_stats']['zero_accessibility_count']} nodes ({stats['enhanced_2sfca_stats']['zero_accessibility_percentage']:.2f}%)")
        
        print(f"\n📁 GENERATED VISUALIZATIONS:")
        print(f"   • Standard 2SFCA Gradient Map: {standard_map.name}")
        print(f"   • Enhanced 2SFCA Gradient Map: {enhanced_map.name}")
        print(f"   • Comparative Visualization: {comparison_map.name}")
        print(f"   • Statistics Summary: zona_sur_visualization_statistics.json")
        
        print(f"\n✅ All visualizations saved to: {output_dir}")
        
        return output_dir
        
    except Exception as e:
        logger.error(f"Visualization generation failed: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    main()
