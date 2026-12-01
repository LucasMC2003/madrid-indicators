#!/usr/bin/env python3
"""
K-means Clustering Model Implementation for Carabaña Municipality

This script implements K-means clustering analysis for the rural municipality of Carabaña
using the dasymetric parcel-based model output as input data.

Author: TFG Engine
Date: January 2025
"""

import logging
import time
import sys
from pathlib import Path
import pandas as pd
import geopandas as gpd

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from data_processing.models.kmeans_clustering.kmeans_model import KMeansModel, KMeansConfig

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('carabana_kmeans.log')
    ]
)

def create_kmeans_config() -> KMeansConfig:
    """
    Create K-means configuration optimized for Carabaña (rural municipality)
    
    Returns:
        KMeansConfig with parameters tuned for rural characteristics
    """
    return KMeansConfig(
        k=None,  # Auto-select optimal k
        k_range=(2, 8),  # Test 2-8 clusters for rural area
        k_selection_method="silhouette",  # Use silhouette score for optimal k
        initialization_method="kmeans++",
        max_iterations=300,
        tolerance=1e-4,
        use_population_weights=True,
        min_population_threshold=1.0,  # Include all populated nodes
        n_trials=3,
        random_state=42,
        export_formats=['csv', 'geojson', 'summary'],
        generate_voronoi_regions=True,
        voronoi_buffer_factor=0.1
    )

def load_dasymetric_data(input_path: Path) -> pd.DataFrame:
    """
    Load dasymetric nodes data from CSV file
    
    Args:
        input_path: Path to dasymetric nodes CSV file
        
    Returns:
        DataFrame with dasymetric node data
    """
    logger = logging.getLogger(__name__)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Dasymetric input file not found: {input_path}")
    
    logger.info(f"Loading dasymetric data from: {input_path}")
    df = pd.read_csv(input_path)
    
    logger.info(f"Loaded {len(df)} dasymetric nodes")
    logger.info(f"Total population: {df['population'].sum()}")
    logger.info(f"Populated nodes: {len(df[df['population'] > 0])}")
    
    return df

def run_kmeans_for_carabana():
    """
    Main function to run K-means clustering for Carabaña municipality
    """
    logger = logging.getLogger(__name__)
    logger.info("=== Starting K-means Clustering for Carabaña ===")
    
    # Setup paths
    base_dir = Path(__file__).parent
    input_dir = base_dir / "results_Carabaña"
    output_dir = input_dir  # Use same directory for all Carabaña results
    
    logger.info(f"Input directory: {input_dir}")
    logger.info(f"Output directory: {output_dir}")
    
    # Load dasymetric data for validation
    dasymetric_file = input_dir / "dasymetric_nodes.csv"
    dasymetric_data = load_dasymetric_data(dasymetric_file)
    
    # Create K-means configuration
    config = create_kmeans_config()
    logger.info("K-means Configuration:")
    logger.info(f"  K-range: {config.k_range}")
    logger.info(f"  Selection method: {config.k_selection_method}")
    logger.info(f"  Min population threshold: {config.min_population_threshold}")
    logger.info(f"  Initialization method: {config.initialization_method}")
    
    try:
        # Initialize K-means model
        logger.info("Initializing K-means model...")
        kmeans_model = KMeansModel(config)
        
        # Run K-means clustering (pass file path, not DataFrame)
        logger.info("Running K-means clustering...")
        start_time = time.time()
        
        result = kmeans_model.run_complete_model(str(dasymetric_file))
        
        processing_time = time.time() - start_time
        logger.info(f"K-means processing completed in {processing_time:.2f} seconds")
        
        # Display results summary
        logger.info("\n=== K-MEANS RESULTS SUMMARY ===")
        logger.info(f"Municipality: Carabaña (28035)")
        logger.info(f"Processing time: {processing_time:.2f}s")
        logger.info(f"Input nodes: {len(dasymetric_data)}")
        logger.info(f"Filtered nodes: {len(result.preprocessing_result.points_gdf)}")
        logger.info(f"Total population: {result.preprocessing_result.population_values.sum()}")
        logger.info(f"Optimal k: {result.final_k}")
        logger.info(f"Selection method: {config.k_selection_method}")
        logger.info(f"Final WCSS: {result.clustering_result.final_wcss:.2f}")
        logger.info(f"Final Silhouette Score: {result.quality_metrics.get('silhouette_score', 'N/A')}")
        
        # Cluster distribution
        clustered_data = result.preprocessing_result.points_gdf.copy()
        clustered_data['cluster'] = result.clustering_result.cluster_assignments
        
        logger.info("\nCluster distribution:")
        for cluster_id in sorted(clustered_data['cluster'].unique()):
            cluster_data = clustered_data[clustered_data['cluster'] == cluster_id]
            points = len(cluster_data)
            population = cluster_data['population'].sum()
            area = cluster_data['area_km2'].sum()
            logger.info(f"  Cluster {cluster_id}: {points} points, {population} people, {area:.3f} km²")
        
        # Export results
        logger.info("Exporting results...")
        exported_files = kmeans_model.export_results(result, output_dir)
        
        logger.info(f"Generated {len(exported_files)} output files:")
        for file_type, file_path in exported_files.items():
            logger.info(f"  {file_type}: {file_path}")
        
        # Save detailed summary
        summary_data = {
            'municipality': {
                'name': 'Carabaña',
                'code': '28035'
            },
            'processing': {
                'time_seconds': processing_time,
                'input_nodes': len(dasymetric_data),
                'filtered_nodes': len(result.preprocessing_result.points_gdf),
                'total_population': int(result.preprocessing_result.population_values.sum())
            },
            'clustering': {
                'optimal_k': result.final_k,
                'selection_method': config.k_selection_method,
                'final_wcss': result.clustering_result.final_wcss,
                'final_silhouette': result.quality_metrics.get('silhouette_score', 0),
                'convergence_iterations': result.clustering_result.n_iterations
            },
            'cluster_distribution': {}
        }
        
        # Add cluster statistics
        for cluster_id in sorted(clustered_data['cluster'].unique()):
            cluster_data = clustered_data[clustered_data['cluster'] == cluster_id]
            centroid = result.clustering_result.final_centroids[cluster_id]
            summary_data['cluster_distribution'][f'cluster_{cluster_id}'] = {
                'points': len(cluster_data),
                'population': int(cluster_data['population'].sum()),
                'area_km2': float(cluster_data['area_km2'].sum()),
                'centroid_x': float(centroid[0]),
                'centroid_y': float(centroid[1])
            }
        
        # Save detailed summary
        summary_path = output_dir / "carabana_kmeans_summary.json"
        with open(summary_path, 'w') as f:
            import json
            json.dump(summary_data, f, indent=2, default=str)
        logger.info(f"Detailed summary saved to: {summary_path}")
        
        # Check output files
        output_files = list(output_dir.glob("*kmeans*"))
        logger.info(f"\nGenerated {len(output_files)} K-means output files:")
        for file_path in sorted(output_files):
            logger.info(f"  {file_path.name} ({file_path.stat().st_size} bytes)")
        
        logger.info(f"\nResults exported to: {output_dir}")
        logger.info("=== K-means Processing Complete ===")
        
        return result
        
    except Exception as e:
        logger.error(f"Error during K-means processing: {e}")
        raise

if __name__ == "__main__":
    result = run_kmeans_for_carabana()
