#!/usr/bin/env python3
"""
Generate K-means Clustering Models for Leganés Municipality

This script runs K-means clustering using the dasymetric results as initialization
and generates properly named output files for Leganés.
"""

import sys
import os
sys.path.append('/Users/<user>/Documents/TFG/Engine/src')

import pandas as pd
import geopandas as gpd
import logging
from pathlib import Path
from typing import List, Dict, Any

from data_processing.models.kmeans_clustering.kmeans_model import KMeansModel, KMeansConfig
from data_processing.models.node import Node
from shapely.geometry import Point, Polygon

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_dasymetric_results() -> List[Node]:
    """Load Leganés dasymetric results as Node objects for K-means initialization."""
    logger.info("Loading Leganés dasymetric results...")
    
    # Load the CSV file
    csv_path = Path('src/data_processing/models/dasymetric/result_leganes/leganes_nodes.csv')
    if not csv_path.exists():
        raise FileNotFoundError(f"Dasymetric results not found: {csv_path}")
    
    df = pd.read_csv(csv_path)
    logger.info(f"Loaded {len(df)} dasymetric nodes from CSV")
    
    # Convert to Node objects
    nodes = []
    for _, row in df.iterrows():
        # Create proper Node objects for K-means
        nucleus = Point(row['nucleus_x'], row['nucleus_y'])
        
        # Create a simple square extension around the nucleus (approximate)
        buffer_size = (row['area_km2'] * 1000000) ** 0.5 / 2  # Half side length in meters
        extension = nucleus.buffer(buffer_size)
        
        node = Node(
            municipality_id=str(row['municipality_id']),
            node_id=str(row['node_id']),
            model_type='dasymetric_input',
            nucleus=nucleus,
            extension=extension,
            area=row['area_km2'],
            population=int(row['population']),
            population_density=row['population_density'],
            terrain=str(row['terrain']),
            terrain_confidence=0.8,
            generation_parameters={'source': 'parcel_based_dasymetric'}
        )
        nodes.append(node)
    
    logger.info(f"Converted {len(nodes)} dasymetric results to Node format")
    return nodes

def create_results_directory() -> Path:
    """Create results directory for K-means outputs."""
    results_dir = Path('src/data_processing/models/kmeans_clustering/results_leganes')
    results_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Created results directory: {results_dir}")
    return results_dir

def run_kmeans_standard(nodes: List[Dict], results_dir: Path) -> Dict[str, Any]:
    """Run standard K-means clustering."""
    logger.info("=== Running Standard K-means Clustering ===")
    
    # Configure K-means model
    config = KMeansConfig(
        k=None,  # Auto-select optimal k
        k_range=(3, 12),
        k_selection_method="silhouette",
        initialization_method="kmeans++",
        max_iterations=300,
        use_population_weights=True,
        min_population_threshold=0.1,
        n_trials=5,
        random_state=42,
        export_formats=['csv', 'geojson', 'summary'],
        generate_voronoi_regions=True
    )
    
    # Create K-means model
    model = KMeansModel(config)
    
    # Run clustering
    result = model.run_complete_model(
        data_source=nodes,
        population_column='population',
        x_column='nucleus_x',
        y_column='nucleus_y'
    )
    
    # Export results with proper naming
    output_dir = results_dir / 'standard_kmeans'
    output_dir.mkdir(exist_ok=True)
    
    exported_files = model.export_results(result, str(output_dir))
    
    # Rename files to include 'leganes' prefix
    rename_output_files(output_dir, 'leganes_standard_kmeans')
    
    logger.info(f"Standard K-means completed with k={result.final_k}")
    logger.info(f"Results exported to: {output_dir}")
    
    return {
        'result': result,
        'exported_files': exported_files,
        'final_k': result.final_k,
        'output_dir': output_dir
    }

def run_kmeans_population_weighted(nodes: List[Dict], results_dir: Path) -> Dict[str, Any]:
    """Run population-weighted K-means clustering."""
    logger.info("=== Running Population-Weighted K-means Clustering ===")
    
    # Configure K-means model with population weighting
    config = KMeansConfig(
        k=None,  # Auto-select optimal k
        k_range=(3, 12),
        k_selection_method="silhouette",
        initialization_method="population_weighted",
        max_iterations=300,
        use_population_weights=True,
        min_population_threshold=1.0,  # Higher threshold for population-weighted
        n_trials=5,
        random_state=42,
        export_formats=['csv', 'geojson', 'summary'],
        generate_voronoi_regions=True
    )
    
    # Create K-means model
    model = KMeansModel(config)
    
    # Run clustering
    result = model.run_complete_model(
        data_source=nodes,
        population_column='population',
        x_column='nucleus_x',
        y_column='nucleus_y'
    )
    
    # Export results with proper naming
    output_dir = results_dir / 'population_weighted_kmeans'
    output_dir.mkdir(exist_ok=True)
    
    exported_files = model.export_results(result, str(output_dir))
    
    # Rename files to include 'leganes' prefix
    rename_output_files(output_dir, 'leganes_population_weighted_kmeans')
    
    logger.info(f"Population-weighted K-means completed with k={result.final_k}")
    logger.info(f"Results exported to: {output_dir}")
    
    return {
        'result': result,
        'exported_files': exported_files,
        'final_k': result.final_k,
        'output_dir': output_dir
    }

def rename_output_files(output_dir: Path, prefix: str):
    """Rename output files to include proper Leganés prefix."""
    logger.info(f"Renaming output files with prefix: {prefix}")
    
    # Common file patterns to rename
    patterns = [
        ('kmeans_clusters.csv', f'{prefix}_clusters.csv'),
        ('kmeans_clusters.geojson', f'{prefix}_clusters.geojson'),
        ('cluster_centroids.csv', f'{prefix}_centroids.csv'),
        ('cluster_centroids.geojson', f'{prefix}_centroids.geojson'),
        ('voronoi_regions.geojson', f'{prefix}_voronoi_regions.geojson'),
        ('model_summary.json', f'{prefix}_summary.json')
    ]
    
    for old_name, new_name in patterns:
        old_path = output_dir / old_name
        new_path = output_dir / new_name
        
        if old_path.exists():
            old_path.rename(new_path)
            logger.info(f"Renamed: {old_name} -> {new_name}")

def generate_comparison_summary(standard_result: Dict, weighted_result: Dict, results_dir: Path):
    """Generate a comparison summary of both K-means implementations."""
    logger.info("Generating comparison summary...")
    
    summary = {
        'leganes_kmeans_comparison': {
            'municipality': 'Leganés',
            'municipality_code': '074',
            'input_data': {
                'source': 'parcel_based_dasymetric',
                'total_nodes': len(standard_result['result'].preprocessing_result.original_coordinates),
                'total_population': standard_result['result'].preprocessing_result.total_population
            },
            'standard_kmeans': {
                'optimal_k': standard_result['final_k'],
                'silhouette_score': standard_result['result'].quality_metrics['silhouette_score'],
                'cluster_balance': standard_result['result'].quality_metrics['cluster_balance'],
                'final_wcss': standard_result['result'].clustering_result.final_wcss,
                'convergence_achieved': standard_result['result'].clustering_result.convergence_achieved,
                'processing_time': standard_result['result'].processing_time
            },
            'population_weighted_kmeans': {
                'optimal_k': weighted_result['final_k'],
                'silhouette_score': weighted_result['result'].quality_metrics['silhouette_score'],
                'cluster_balance': weighted_result['result'].quality_metrics['cluster_balance'],
                'final_wcss': weighted_result['result'].clustering_result.final_wcss,
                'convergence_achieved': weighted_result['result'].clustering_result.convergence_achieved,
                'processing_time': weighted_result['result'].processing_time
            }
        }
    }
    
    # Export comparison summary
    summary_path = results_dir / 'leganes_kmeans_comparison.json'
    import json
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2, default=str)
    
    logger.info(f"Comparison summary saved to: {summary_path}")
    return summary

def main():
    """Main execution function."""
    try:
        logger.info("Starting K-means clustering for Leganés municipality...")
        
        # Load dasymetric results
        nodes = load_dasymetric_results()
        
        # Create results directory
        results_dir = create_results_directory()
        
        # Run both K-means implementations
        standard_result = run_kmeans_standard(nodes, results_dir)
        weighted_result = run_kmeans_population_weighted(nodes, results_dir)
        
        # Generate comparison summary
        comparison = generate_comparison_summary(standard_result, weighted_result, results_dir)
        
        logger.info("=== K-means Clustering Complete ===")
        logger.info(f"Standard K-means: k={standard_result['final_k']}")
        logger.info(f"Population-weighted K-means: k={weighted_result['final_k']}")
        logger.info(f"Results saved to: {results_dir}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in K-means clustering: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
