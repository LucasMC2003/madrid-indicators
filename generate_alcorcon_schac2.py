#!/usr/bin/env python3
"""
SCHAC2 Clustering Model for Alcorcón Municipality

This script implements SCHAC2 (optimized spatially constrained hierarchical clustering)
for Alcorcón municipality, using dasymetric population nodes as input to generate
spatially coherent population clusters with comprehensive performance metrics.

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

from data_processing.models.schac2.schac2_model import (
    SCHAC2Model,
    SCHAC2Config
)
from shared.config.paths import (
    alcorcon_dir,
    resolve_first_existing,
)

def setup_logging():
    """Configure logging for the SCHAC2 model execution."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('alcorcon_schac2.log')
        ]
    )
    return logging.getLogger(__name__)

def main():
    """Main execution function for Alcorcón SCHAC2 clustering."""
    logger = setup_logging()
    logger.info("=== Starting Alcorcón SCHAC2 Clustering ===")
    
    start_time = time.time()
    
    try:
        # Configuration optimized for large urban municipality
        config = SCHAC2Config(
            top_n_priority_nodes=100,  # Urban municipality optimization
            population_threshold_pct=0.05,  # 5% of municipal population
            max_preclusters_per_landuse=15,
            min_clusters=5,
            max_clusters=25,
            max_search_distance=200.0,
            population_weight=0.3,
            min_population_threshold=1.0,
            land_use_constraint=True,
            contiguity_requirement=True,
            export_formats=['csv', 'geojson', 'summary'],
            random_state=42
        )
        
        logger.info("Configuration:")
        logger.info(f"  Priority nodes: {config.top_n_priority_nodes}")
        logger.info(f"  Population threshold: {config.population_threshold_pct}")
        logger.info(f"  Max search distance: {config.max_search_distance}m")
        logger.info(f"  Min clusters: {config.min_clusters}")
        logger.info(f"  Max clusters: {config.max_clusters}")
        logger.info(f"  Land use constraint: {config.land_use_constraint}")
        
        # Load dasymetric data
        dasymetric_path = resolve_first_existing(
            Path("results/results_Alcorcón/dasymetric_nodes.csv"),
            Path("results_Alcorcón/dasymetric_nodes.csv"),
        )
        dasymetric_file = str(dasymetric_path)
        if not os.path.exists(dasymetric_file):
            raise FileNotFoundError(f"Dasymetric data not found: {dasymetric_file}")
        
        logger.info(f"Loading dasymetric data from: {dasymetric_file}")
        dasymetric_data = pd.read_csv(dasymetric_file)
        logger.info(f"Loaded {len(dasymetric_data)} dasymetric nodes")
        
        # Filter populated nodes
        populated_data = dasymetric_data[dasymetric_data['population'] > 0]
        logger.info(f"Filtered to {len(populated_data)} populated nodes")
        
        # Initialize and run SCHAC2 model
        logger.info("Initializing SCHAC2 model...")
        model = SCHAC2Model(config)
        
        logger.info("Running SCHAC2 clustering...")
        result = model.run_complete_clustering(
            dasymetric_data=populated_data,
            population_column='population',
            x_column='nucleus_x',
            y_column='nucleus_y',
            landuse_column='terrain'
        )
        
        # Export model outputs for evaluation framework
        logger.info("Exporting SCHAC2 results...")
        output_dir = alcorcon_dir()
        model.export_results(result, output_dir)
        
        processing_time = time.time() - start_time
        logger.info(f"SCHAC2 processing completed in {processing_time:.2f} seconds")
        
        # Log results summary
        logger.info("\n=== SCHAC2 RESULTS SUMMARY ===")
        logger.info(f"Municipality: Alcorcón (28007)")
        logger.info(f"Processing time: {processing_time:.2f}s")
        logger.info(f"Input nodes: {len(populated_data)}")
        logger.info(f"Final clusters: {len(result.final_population_nodes)}")
        logger.info(f"Total population: {int(result.final_population_nodes['population'].sum())}")
        logger.info(f"Data reduction: {result.performance_metrics.get('overall_reduction_ratio', 'N/A')}")
        logger.info(f"Population conservation: {result.quality_metrics.get('population_conservation', 'N/A')}")
        
        # Cluster distribution
        logger.info("\nCluster distribution:")
        cluster_stats = []
        
        for idx, row in result.final_population_nodes.iterrows():
            cluster_population = row['population']
            cluster_area = row.get('area_km2', 0)
            logger.info(f"  Cluster {idx}: 1 nodes, {cluster_population:.0f} people")
            
            cluster_stats.append({
                'cluster_id': int(idx),
                'nodes': 1,
                'population': int(cluster_population),
                'area_km2': float(cluster_area) if cluster_area else 0.0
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
                'input_nodes': len(populated_data),
                'final_clusters': len(result.final_population_nodes),
                'total_population': int(result.final_population_nodes['population'].sum())
            },
            'clustering': {
                'final_clusters': len(result.final_population_nodes),
                'target_reduction': config.target_reduction_ratio,
                'data_reduction_ratio': result.performance_metrics.get('overall_reduction_ratio', 0),
                'population_conservation': result.quality_metrics.get('population_conservation', 0),
                'spatial_coherence': result.quality_metrics.get('spatial_coherence', 0)
            },
            'performance': {
                'pre_clustering_time': result.performance_metrics.get('pre_clustering_time', 0),
                'hierarchical_clustering_time': result.performance_metrics.get('hierarchical_clustering_time', 0),
                'spatial_connections': result.performance_metrics.get('spatial_connections_built', 0),
                'throughput_nodes_per_second': result.performance_metrics.get('throughput_nodes_per_second', 0)
            },
            'cluster_distribution': cluster_stats,
            'validation': result.quality_metrics if hasattr(result, 'quality_metrics') else {}
        }
        
        summary_path = str(alcorcon_dir() / "alcorcon_schac2_summary.json")
        os.makedirs(os.path.dirname(summary_path), exist_ok=True)
        with open(summary_path, 'w') as f:
            json.dump(summary_data, f, indent=2, default=str)
        
        logger.info(f"Detailed summary saved to: {summary_path}")
        
        # List output files
        output_dir = alcorcon_dir()
        if output_dir.exists():
            schac2_files = list(output_dir.glob("*schac2*"))
            logger.info(f"\nGenerated {len(schac2_files)} SCHAC2 output files:")
            for file_path in sorted(schac2_files):
                if file_path.is_file():
                    file_size = file_path.stat().st_size
                    logger.info(f"  {file_path.name} ({file_size} bytes)")
        
        logger.info(f"\nResults exported to: {output_dir.absolute()}")
        logger.info("=== SCHAC2 Processing Complete ===")
        
    except Exception as e:
        logger.error(f"Error in SCHAC2 processing: {e}")
        raise

if __name__ == "__main__":
    main()
