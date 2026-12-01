#!/usr/bin/env python3
"""
K-means Clustering Model for Alcorcón Municipality

This script implements K-means clustering analysis on dasymetric population nodes
for Alcorcón municipality, using population-weighted centroids and comprehensive
evaluation metrics including silhouette scoring and Voronoi regions generation.

Municipality: Alcorcón (28007)
Population: 171,576 (2021)
Input: Dasymetric population nodes from parcel-based model
"""

import logging
import time
import os
import sys
from pathlib import Path
import pandas as pd
import json

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from data_processing.models.kmeans_clustering.kmeans_model import (
    KMeansModel,
    KMeansConfig
)

def setup_logging():
    """Configure logging for the K-means model execution."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('alcorcon_kmeans.log')
        ]
    )
    return logging.getLogger(__name__)

def main():
    """Main execution function for Alcorcón K-means clustering."""
    logger = setup_logging()
    logger.info("=== Starting Alcorcón K-means Clustering ===")
    
    start_time = time.time()
    
    try:
        # Configuration optimized for urban municipality
        config = KMeansConfig(
            k_range=(2, 15),  # Extended range for large urban area
            k_selection_method="silhouette",
            initialization_method="population_weighted",
            use_population_weights=True,
            min_population_threshold=0.1,
            max_iterations=300,
            n_trials=3,
            random_state=42,
            export_formats=['csv', 'geojson', 'summary'],
            generate_voronoi_regions=True
        )
        
        logger.info("Configuration:")
        logger.info(f"  K range: {config.k_range}")
        logger.info(f"  K selection method: {config.k_selection_method}")
        logger.info(f"  Max iterations: {config.max_iterations}")
        logger.info(f"  Population threshold: {config.min_population_threshold}")
        logger.info(f"  Initialization: {config.initialization_method}")
        logger.info(f"  Generate Voronoi: {config.generate_voronoi_regions}")
        
        # Load dasymetric data
        dasymetric_file = "results_Alcorcón/dasymetric_nodes.csv"
        if not os.path.exists(dasymetric_file):
            raise FileNotFoundError(f"Dasymetric data not found: {dasymetric_file}")
        
        logger.info(f"Loading dasymetric data from: {dasymetric_file}")
        
        # Initialize and run K-means model
        logger.info("Initializing K-means model...")
        model = KMeansModel(config)
        
        logger.info("Running K-means clustering...")
        result = model.run_complete_model(
            data_source=dasymetric_file,
            population_column='population',
            x_column='nucleus_x',
            y_column='nucleus_y'
        )
        
        processing_time = time.time() - start_time
        logger.info(f"K-means processing completed in {processing_time:.2f} seconds")
        
        # Export results
        logger.info("Exporting results...")
        exported_files = model.export_results(result, "results_Alcorcón")
        
        # Log results summary
        logger.info("\n=== K-MEANS RESULTS SUMMARY ===")
        logger.info(f"Municipality: Alcorcón (28007)")
        logger.info(f"Processing time: {processing_time:.2f}s")
        logger.info(f"Final clusters: {result.clustering_result.final_k}")
        logger.info(f"Silhouette score: {result.clustering_result.silhouette_score:.3f}")
        logger.info(f"Final WCSS: {result.clustering_result.final_wcss:.2f}")
        logger.info(f"Convergence: {result.clustering_result.converged}")
        
        # Log cluster distribution
        logger.info("\nCluster distribution:")
        for i, size in enumerate(result.clustering_result.cluster_sizes):
            logger.info(f"  Cluster {i}: {size} points")
        
        # Load clustered data for detailed analysis
        clustered_file = os.path.join("results_Alcorcón", "kmeans_clusters.csv")
        if os.path.exists(clustered_file):
            clustered_df = pd.read_csv(clustered_file)
            
            for cluster_id in sorted(clustered_df['cluster'].unique()):
                cluster_data = clustered_df[clustered_df['cluster'] == cluster_id]
                cluster_population = cluster_data['population'].sum()
                cluster_points = len(cluster_data)
                cluster_area = cluster_data['area_km2'].sum() if 'area_km2' in cluster_data.columns else 0
                
                logger.info(f"  Cluster {cluster_id}: {cluster_points} points, {cluster_population:.0f} people, {cluster_area:.3f} km²")
                
                cluster_stats.append({
                    'cluster_id': int(cluster_id),
                    'points': int(cluster_points),
                    'population': int(cluster_population),
                    'area_km2': float(cluster_area)
                })
        
        # Export detailed summary
        summary_data = {
            'municipality': {
                'name': 'Alcorcón',
                'code': '28007',
                'expected_population': 171576
            },
            'processing': {
                'time_seconds': processing_time,
                'input_nodes': result.preprocessing_result.total_input_nodes,
                'filtered_nodes': result.preprocessing_result.filtered_nodes,
                'optimal_k': result.evaluation_result.optimal_k
            },
            'clustering': {
                'method': config.k_selection_method,
                'silhouette_score': getattr(result.evaluation_result, 'silhouette_score', None),
                'final_wcss': result.clustering_result.final_wcss,
                'iterations': result.clustering_result.iterations,
                'converged': result.clustering_result.converged
            },
            'evaluation': {
                'k_range': list(config.k_range),
                'wcss_scores': result.evaluation_result.wcss_scores,
                'silhouette_scores': getattr(result.evaluation_result, 'silhouette_scores', [])
            },
            'cluster_distribution': cluster_stats,
            'validation': result.validation_results if hasattr(result, 'validation_results') else {}
        }
        
        summary_path = "results_Alcorcón/alcorcon_kmeans_summary.json"
        os.makedirs(os.path.dirname(summary_path), exist_ok=True)
        with open(summary_path, 'w') as f:
            json.dump(summary_data, f, indent=2, default=str)
        
        logger.info(f"Detailed summary saved to: {summary_path}")
        
        # List output files
        output_dir = Path("results_Alcorcón")
        if output_dir.exists():
            kmeans_files = list(output_dir.glob("*kmeans*")) + list(output_dir.glob("*cluster*")) + list(output_dir.glob("*voronoi*")) + list(output_dir.glob("*evaluation*"))
            logger.info(f"\nGenerated {len(kmeans_files)} K-means output files:")
            for file_path in sorted(kmeans_files):
                if file_path.is_file():
                    file_size = file_path.stat().st_size
                    logger.info(f"  {file_path.name} ({file_size} bytes)")
        
        logger.info(f"\nResults exported to: {output_dir.absolute()}")
        logger.info("=== K-means Processing Complete ===")
        
    except Exception as e:
        logger.error(f"Error in K-means processing: {e}")
        raise

if __name__ == "__main__":
    main()
