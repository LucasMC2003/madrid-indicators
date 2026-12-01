#!/usr/bin/env python3
"""
SCHAC2 Clustering Model Implementation for Carabaña Municipality

This script implements the optimized SCHAC2 (Spatially Constrained Hierarchical Agglomerative Clustering)
model for the rural municipality of Carabaña using the dasymetric parcel-based model output as input data.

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

from data_processing.models.schac2.schac2_model import SCHAC2Model, SCHAC2Config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('carabana_schac2.log')
    ]
)

def create_schac2_config() -> SCHAC2Config:
    """
    Create SCHAC2 configuration optimized for Carabaña (rural municipality)
    
    Returns:
        SCHAC2Config with parameters tuned for rural characteristics
    """
    return SCHAC2Config(
        # Pre-clustering parameters for rural area
        top_n_priority_nodes=30,  # Fewer priority nodes for rural
        population_threshold_pct=0.08,  # 8% threshold for rural
        max_preclusters_per_landuse=8,  # Fewer pre-clusters
        
        # Clustering parameters
        min_clusters=5,  # Minimum clusters for rural
        max_clusters=20,  # Maximum clusters for rural
        target_reduction_ratio=15.0,  # Target 15x reduction
        
        # Optimization parameters
        max_search_distance=300.0,  # Larger search distance for rural
        population_weight=0.4,  # Higher population weight
        early_termination_threshold=0.02,  # Slightly higher threshold
        
        # Quality parameters
        min_population_threshold=1.0,  # Include all populated nodes
        land_use_constraint=True,
        contiguity_requirement=True,
        
        # Export parameters
        export_formats=['csv', 'geojson', 'summary', 'performance'],
        random_state=42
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

def run_schac2_for_carabana():
    """
    Main function to run SCHAC2 clustering for Carabaña municipality
    """
    logger = logging.getLogger(__name__)
    logger.info("=== Starting SCHAC2 Clustering for Carabaña ===")
    
    # Setup paths
    base_dir = Path(__file__).parent
    input_dir = base_dir / "results_Carabaña"
    output_dir = input_dir  # Use same directory for all Carabaña results
    
    logger.info(f"Input directory: {input_dir}")
    logger.info(f"Output directory: {output_dir}")
    
    # Load dasymetric data for validation
    dasymetric_file = input_dir / "dasymetric_nodes.csv"
    dasymetric_data = load_dasymetric_data(dasymetric_file)
    
    # Create SCHAC2 configuration
    config = create_schac2_config()
    logger.info("SCHAC2 Configuration:")
    logger.info(f"  Priority nodes: {config.top_n_priority_nodes}")
    logger.info(f"  Cluster range: {config.min_clusters}-{config.max_clusters}")
    logger.info(f"  Target reduction: {config.target_reduction_ratio}x")
    logger.info(f"  Max search distance: {config.max_search_distance} m")
    logger.info(f"  Population threshold: {config.population_threshold_pct*100}%")
    logger.info(f"  Land use constraint: {config.land_use_constraint}")
    
    try:
        # Initialize SCHAC2 model
        logger.info("Initializing SCHAC2 model...")
        schac2_model = SCHAC2Model(config)
        
        # Run SCHAC2 clustering (pass file path)
        logger.info("Running SCHAC2 clustering...")
        start_time = time.time()
        
        result = schac2_model.run_complete_clustering(dasymetric_data)
        
        processing_time = time.time() - start_time
        logger.info(f"SCHAC2 processing completed in {processing_time:.2f} seconds")
        
        # Display results summary
        logger.info("\n=== SCHAC2 RESULTS SUMMARY ===")
        logger.info(f"Municipality: Carabaña (28035)")
        logger.info(f"Processing time: {processing_time:.2f}s")
        logger.info(f"Input nodes: {len(dasymetric_data)}")
        logger.info(f"Final clusters: {len(result.final_population_nodes)}")
        logger.info(f"Total population: {result.final_population_nodes['population'].sum()}")
        logger.info(f"Data reduction: {result.performance_metrics.get('overall_reduction_ratio', 'N/A')}")
        logger.info(f"Population conservation: {result.quality_metrics.get('population_conservation', 'N/A')}")
        
        # Cluster distribution
        cluster_stats = {}
        for idx, row in result.final_population_nodes.iterrows():
            cluster_id = row.get('cluster_id', idx)
            cluster_stats[cluster_id] = {
                'count': 1,
                'population': row['population']
            }
        
        logger.info("\nCluster distribution:")
        for cluster_id, stats in sorted(cluster_stats.items()):
            logger.info(f"  Cluster {cluster_id}: {stats['count']} nodes, {stats['population']} people")
        
        # Export results
        logger.info("Exporting results...")
        exported_files = schac2_model.export_results(result, output_dir)
        
        logger.info(f"Generated {len(exported_files)} output files:")
        for file_type, file_path in exported_files.items():
            logger.info(f"  {file_type}: {file_path}")
        
        # Save detailed summary
        summary_data = {
            'municipality': {
                'name': 'Carabaña',
                'code': '28035',
                'expected_population': 2169
            },
            'processing': {
                'time_seconds': processing_time,
                'input_nodes': len(dasymetric_data),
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
            'cluster_distribution': cluster_stats
        }
        
        # Save detailed summary
        summary_path = output_dir / "carabana_schac2_summary.json"
        with open(summary_path, 'w') as f:
            import json
            json.dump(summary_data, f, indent=2, default=str)
        logger.info(f"Detailed summary saved to: {summary_path}")
        
        # Check output files
        output_files = list(output_dir.glob("*schac2*"))
        logger.info(f"\nGenerated {len(output_files)} SCHAC2 output files:")
        for file_path in sorted(output_files):
            logger.info(f"  {file_path.name} ({file_path.stat().st_size} bytes)")
        
        logger.info(f"\nResults exported to: {output_dir}")
        logger.info("=== SCHAC2 Processing Complete ===")
        
        return result
        
    except Exception as e:
        logger.error(f"Error during SCHAC2 processing: {e}")
        raise

if __name__ == "__main__":
    result = run_schac2_for_carabana()
