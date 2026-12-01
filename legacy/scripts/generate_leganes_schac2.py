#!/usr/bin/env python3
"""
Generate SCHAC2 clustering results for Leganés municipality

This script processes the existing dasymetric results for Leganés through the
optimized SCHAC2 clustering algorithm to generate population nodes with
spatial constraints and hierarchical clustering.
"""

import sys
import logging
import pandas as pd
from pathlib import Path
import time

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from data_processing.models.schac2.schac2_model import SCHAC2Model, SCHAC2Config

def setup_logging():
    """Configure logging for the SCHAC2 processing"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('leganes_schac2.log')
        ]
    )

def load_dasymetric_data(dasymetric_path: str) -> pd.DataFrame:
    """
    Load and prepare dasymetric data for SCHAC2 processing
    
    Args:
        dasymetric_path: Path to dasymetric nodes CSV file
        
    Returns:
        DataFrame with dasymetric data ready for SCHAC2
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Loading dasymetric data from: {dasymetric_path}")
    
    # Load dasymetric results
    df = pd.read_csv(dasymetric_path)
    logger.info(f"Loaded {len(df)} dasymetric cells")
    
    # Filter for populated cells only (SCHAC2 works with populated nodes)
    populated_df = df[df['population'] > 0].copy()
    logger.info(f"Filtered to {len(populated_df)} populated cells")
    
    # Prepare data with expected column names for SCHAC2
    # Map terrain to land use categories expected by SCHAC2
    terrain_mapping = {
        'high_density_residential': 'residential',
        'medium_density_residential': 'residential', 
        'low_density_residential': 'residential',
        'commercial': 'commercial',
        'industrial': 'industrial',
        'infrastructure': 'infrastructure',
        'green_space': 'green',
        'water': 'water',
        'other': 'other'
    }
    
    populated_df['terrain'] = populated_df['terrain'].map(terrain_mapping).fillna('other')
    
    logger.info(f"Land use distribution:")
    for land_use, count in populated_df['terrain'].value_counts().items():
        logger.info(f"  {land_use}: {count} cells")
    
    return populated_df

def create_schac2_config() -> SCHAC2Config:
    """
    Create optimized SCHAC2 configuration for Leganés
    
    Returns:
        SCHAC2Config with parameters tuned for Leganés municipality
    """
    return SCHAC2Config(
        # Pre-clustering parameters - optimized for Leganés size
        top_n_priority_nodes=100,  # Focus on top 100 most populated cells
        population_threshold_pct=0.03,  # 3% of municipal population per pre-cluster
        max_preclusters_per_landuse=15,  # Allow more pre-clusters for better granularity
        
        # Clustering parameters
        min_clusters=5,  # Minimum meaningful clusters for a municipality
        max_clusters=25,  # Maximum to maintain interpretability
        target_reduction_ratio=None,  # Use adaptive strategy
        
        # Optimization parameters
        max_search_distance=300.0,  # 300m search radius for urban areas
        population_weight=0.4,  # Higher weight for population in distance calculations
        early_termination_threshold=0.005,  # Fine-tuned termination threshold
        
        # Quality parameters
        min_population_threshold=1.0,  # Minimum 1 person per cell
        land_use_constraint=True,  # Enforce land use constraints
        contiguity_requirement=True,  # Require spatial contiguity
        
        # Export parameters
        export_formats=['csv', 'geojson', 'summary', 'performance'],
        random_state=42
    )

def run_schac2_for_leganes():
    """
    Main function to run SCHAC2 clustering for Leganés municipality
    """
    logger = logging.getLogger(__name__)
    logger.info("=== Starting SCHAC2 Processing for Leganés ===")
    
    # Define paths
    base_dir = Path(__file__).parent
    dasymetric_path = base_dir / "src/data_processing/models/dasymetric/result_leganes/dasymetric_nodes.csv"
    output_dir = base_dir / "leganes_results"
    
    # Create output directory
    output_dir.mkdir(exist_ok=True)
    logger.info(f"Output directory: {output_dir}")
    
    try:
        # Load dasymetric data
        dasymetric_data = load_dasymetric_data(str(dasymetric_path))
        
        # Create SCHAC2 configuration
        config = create_schac2_config()
        logger.info("SCHAC2 Configuration:")
        logger.info(f"  Top priority nodes: {config.top_n_priority_nodes}")
        logger.info(f"  Population threshold: {config.population_threshold_pct*100}%")
        logger.info(f"  Cluster range: {config.min_clusters}-{config.max_clusters}")
        logger.info(f"  Search distance: {config.max_search_distance}m")
        
        # Initialize SCHAC2 model
        schac2_model = SCHAC2Model(config)
        
        # Run complete clustering pipeline
        logger.info("Running SCHAC2 clustering pipeline...")
        start_time = time.time()
        
        result = schac2_model.run_complete_clustering(
            dasymetric_data=dasymetric_data,
            population_column='population',
            x_column='nucleus_x',
            y_column='nucleus_y',
            landuse_column='terrain'
        )
        
        processing_time = time.time() - start_time
        logger.info(f"SCHAC2 clustering completed in {processing_time:.2f} seconds")
        
        # Export results with Leganés-specific naming
        logger.info("Exporting SCHAC2 results...")
        exported_files = schac2_model.export_results(result, str(output_dir))
        
        # Rename files to include 'leganes' prefix
        renamed_files = {}
        for format_name, file_path in exported_files.items():
            old_path = Path(file_path)
            new_name = f"leganes_{old_path.name}"
            new_path = old_path.parent / new_name
            old_path.rename(new_path)
            renamed_files[format_name] = str(new_path)
            logger.info(f"Exported {format_name}: {new_path}")
        
        # Print comprehensive summary
        logger.info("\n=== SCHAC2 RESULTS SUMMARY ===")
        logger.info(f"Municipality: Leganés (074)")
        logger.info(f"Input cells: {len(dasymetric_data):,}")
        logger.info(f"Final clusters: {len(result.final_population_nodes)}")
        logger.info(f"Data reduction: {len(dasymetric_data)/len(result.final_population_nodes):.1f}x")
        logger.info(f"Processing time: {result.processing_time:.2f}s")
        
        # Population conservation
        original_pop = dasymetric_data['population'].sum()
        final_pop = result.final_population_nodes['population'].sum()
        conservation_rate = final_pop / original_pop
        logger.info(f"Population conservation: {conservation_rate:.4f} ({final_pop:,.0f}/{original_pop:,.0f})")
        
        # Performance metrics
        perf = result.performance_metrics
        logger.info(f"Throughput: {perf['throughput']['cells_per_second']:.0f} cells/second")
        logger.info(f"Pre-clustering reduction: {perf['efficiency']['preclustering_reduction']:.1f}x")
        logger.info(f"Clustering reduction: {perf['efficiency']['clustering_reduction']:.1f}x")
        
        # Quality metrics
        quality = result.quality_metrics
        spatial_coherence = quality['spatial_coherence']
        if isinstance(spatial_coherence, dict):
            # If spatial coherence is a dict, extract a representative value
            coherence_value = spatial_coherence.get('average', spatial_coherence.get('mean', 0.0))
        else:
            coherence_value = spatial_coherence
        logger.info(f"Spatial coherence: {coherence_value:.3f}")
        
        cluster_stats = quality['cluster_distribution']['population_stats']
        logger.info(f"Cluster population - Mean: {cluster_stats['mean']:.0f}, "
                   f"Std: {cluster_stats['std']:.0f}, "
                   f"Range: {cluster_stats['min']:.0f}-{cluster_stats['max']:.0f}")
        
        # Validation results
        validations = result.validation_results
        passed_validations = sum(validations.values())
        total_validations = len(validations)
        logger.info(f"Validations passed: {passed_validations}/{total_validations}")
        
        for validation, passed in validations.items():
            status = "✓" if passed else "✗"
            logger.info(f"  {status} {validation}")
        
        logger.info(f"\nResults exported to: {output_dir}")
        logger.info("=== SCHAC2 Processing Complete ===")
        
        return result
        
    except Exception as e:
        logger.error(f"Error during SCHAC2 processing: {str(e)}")
        raise

if __name__ == "__main__":
    setup_logging()
    result = run_schac2_for_leganes()
