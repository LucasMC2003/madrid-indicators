#!/usr/bin/env python3
"""
Test SCHAC Implementation with Alcobendas Data

Tests the complete SCHAC (Spatially Constrained Hierarchical Agglomerative 
Clustering) pipeline using Alcobendas dasymetric output data.
"""

import sys
import logging
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Import SCHAC components
sys.path.insert(0, str(Path(__file__).parent))
from schac_model import SCHACModel, SCHACConfig
from post_processing import RefinementStrategy

import pandas as pd

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_schac_with_alcobendas():
    """Test SCHAC clustering with Alcobendas dasymetric data"""
    
    logger.info("=== Testing SCHAC with Alcobendas Data ===")
    
    # Input and output paths
    input_csv = project_root / "src" / "data_processing" / "models" / "dasymetric" / "alcobendas_results" / "alcobendas_nodes.csv"
    output_dir = project_root / "src" / "data_processing" / "models" / "schac" / "results" / "alcobendas_test"
    
    if not input_csv.exists():
        logger.error(f"Input file not found: {input_csv}")
        return False
    
    try:
        # Load dasymetric data
        logger.info(f"Loading dasymetric data from: {input_csv}")
        dasymetric_data = pd.read_csv(input_csv)
        logger.info(f"Loaded {len(dasymetric_data)} dasymetric cells")
        
        # Configure SCHAC model
        config = SCHACConfig(
            min_population_threshold=1.0,  # Consider cells with at least 1 person
            default_land_use="Residential",
            cell_size=100.0,  # 100m grid cells
            land_use_constraint=True,
            distance_metric='euclidean',
            min_clusters=3,
            max_clusters=50,
            refinement_strategy=RefinementStrategy.OPTION_B,
            size_ratio_threshold=10.0,
            min_population_refinement=5.0,
            min_area_threshold=20000.0,  # 2 hectares
            export_formats=['csv', 'geojson', 'summary', 'dendrogram'],
            random_state=42
        )
        
        # Initialize and run SCHAC model
        logger.info("Initializing SCHAC model")
        model = SCHACModel(config)
        
        logger.info("Running complete SCHAC clustering pipeline")
        result = model.run_complete_clustering(
            dasymetric_data=dasymetric_data,
            population_column='population',
            x_column='nucleus_x',
            y_column='nucleus_y'
        )
        
        # Log results summary
        logger.info("=== SCHAC Results Summary ===")
        logger.info(f"Total processing time: {result.processing_time:.2f} seconds")
        logger.info(f"Initial cells: {result.initialization_result.n_clusters}")
        logger.info(f"Final population nodes: {len(result.final_population_nodes)}")
        logger.info(f"Data reduction ratio: {result.quality_metrics['data_reduction']['reduction_ratio']:.3f}")
        logger.info(f"Population conservation: {result.quality_metrics['population_conservation']['conservation_rate']:.3f}")
        
        # Initialization results
        logger.info("=== Initialization Results ===")
        logger.info(f"Micro-clusters created: {result.initialization_result.n_clusters}")
        logger.info(f"Total population: {result.initialization_result.total_population:.0f}")
        logger.info(f"Total area: {result.initialization_result.total_area/1_000_000:.2f} km²")
        logger.info(f"Initialization time: {result.initialization_result.processing_time:.2f} seconds")
        
        # Clustering results
        logger.info("=== Hierarchical Clustering Results ===")
        logger.info(f"Merge steps performed: {result.clustering_result.n_merge_steps}")
        logger.info(f"Clustering time: {result.clustering_result.processing_time:.2f} seconds")
        if len(result.clustering_result.merge_distances) > 0:
            logger.info(f"Distance range: {result.clustering_result.merge_distances.min():.2f} - {result.clustering_result.merge_distances.max():.2f}")
        
        # Optimal cut results
        logger.info("=== Optimal Cut Analysis ===")
        logger.info(f"Method used: {result.optimal_cut_result.method_used}")
        logger.info(f"Optimal clusters: {result.optimal_cut_result.optimal_n_clusters}")
        logger.info(f"Cut distance: {result.optimal_cut_result.cut_distance:.2f}")
        logger.info(f"Cut step: {result.optimal_cut_result.cut_step}")
        
        # Refinement results
        logger.info("=== Post-Processing Refinement ===")
        logger.info(f"Strategy used: {result.refinement_result.strategy_used}")
        logger.info(f"Absorptions performed: {result.refinement_result.n_absorptions}")
        logger.info(f"Refinement time: {result.refinement_result.processing_time:.2f} seconds")
        if result.refinement_result.n_absorptions > 0:
            logger.info("Absorption details:")
            for absorption in result.refinement_result.absorption_log[:5]:  # Show first 5
                logger.info(f"  - Cluster {absorption['absorbed_cluster_id']} → {absorption['absorbing_cluster_id']} "
                           f"({absorption.get('flagged_reason', 'size_ratio')}: {absorption['absorbed_population']:.1f} people)")
        
        # Final nodes analysis
        logger.info("=== Final Population Nodes ===")
        if not result.final_population_nodes.empty:
            nodes = result.final_population_nodes
            logger.info(f"Number of nodes: {len(nodes)}")
            logger.info(f"Population statistics:")
            logger.info(f"  - Total: {nodes['population'].sum():.0f} people")
            logger.info(f"  - Mean per node: {nodes['population'].mean():.1f} people")
            logger.info(f"  - Range: {nodes['population'].min():.1f} - {nodes['population'].max():.1f} people")
            logger.info(f"Area statistics:")
            logger.info(f"  - Total: {nodes['area_km2'].sum():.2f} km²")
            logger.info(f"  - Mean per node: {nodes['area_km2'].mean():.3f} km²")
            logger.info(f"  - Range: {nodes['area_km2'].min():.3f} - {nodes['area_km2'].max():.3f} km²")
            logger.info(f"Density statistics:")
            logger.info(f"  - Mean: {nodes['population_density_per_km2'].mean():.0f} people/km²")
            logger.info(f"  - Range: {nodes['population_density_per_km2'].min():.0f} - {nodes['population_density_per_km2'].max():.0f} people/km²")
        
        # Validation results
        logger.info("=== Validation Results ===")
        validation_summary = {
            'passed': sum(1 for v in result.validation_results.values() if v),
            'total': len(result.validation_results)
        }
        logger.info(f"Validation: {validation_summary['passed']}/{validation_summary['total']} checks passed")
        
        failed_validations = [k for k, v in result.validation_results.items() if not v]
        if failed_validations:
            logger.warning(f"Failed validations: {', '.join(failed_validations)}")
        else:
            logger.info("✅ All validations passed!")
        
        # Export results
        logger.info("=== Exporting Results ===")
        exported_files = model.export_results(result, str(output_dir))
        logger.info(f"Exported {len(exported_files)} files:")
        for file_type, file_path in exported_files.items():
            file_size = Path(file_path).stat().st_size / 1024  # KB
            logger.info(f"  - {file_type}: {Path(file_path).name} ({file_size:.1f} KB)")
        
        # Performance summary
        logger.info("=== Performance Summary ===")
        time_breakdown = result.quality_metrics['clustering_efficiency']['processing_time_breakdown']
        total_component_time = sum(time_breakdown.values())
        logger.info(f"Component processing times:")
        for component, time_taken in time_breakdown.items():
            percentage = (time_taken / total_component_time * 100) if total_component_time > 0 else 0
            logger.info(f"  - {component}: {time_taken:.2f}s ({percentage:.1f}%)")
        
        logger.info("=== SCHAC Test Completed Successfully ===")
        return True
        
    except Exception as e:
        logger.error(f"SCHAC test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_different_refinement_strategies():
    """Test SCHAC with different refinement strategies"""
    
    logger.info("=== Testing Different Refinement Strategies ===")
    
    input_csv = project_root / "src" / "data_processing" / "models" / "dasymetric" / "alcobendas_results" / "alcobendas_nodes.csv"
    
    if not input_csv.exists():
        logger.error(f"Input file not found: {input_csv}")
        return False
    
    try:
        dasymetric_data = pd.read_csv(input_csv)
        
        strategies = [
            (RefinementStrategy.OPTION_A, "option_a"),
            (RefinementStrategy.OPTION_B, "option_b"),
            (RefinementStrategy.BOTH, "both")
        ]
        
        results_comparison = {}
        
        for strategy, strategy_name in strategies:
            logger.info(f"Testing refinement strategy: {strategy_name}")
            
            config = SCHACConfig(
                min_population_threshold=1.0,
                refinement_strategy=strategy,
                min_clusters=3,
                max_clusters=20,  # Smaller range for faster testing
                export_formats=['summary']
            )
            
            model = SCHACModel(config)
            result = model.run_complete_clustering(dasymetric_data)
            
            results_comparison[strategy_name] = {
                'final_nodes': len(result.final_population_nodes),
                'absorptions': result.refinement_result.n_absorptions,
                'processing_time': result.processing_time,
                'population_conservation': result.quality_metrics['population_conservation']['conservation_rate']
            }
            
            logger.info(f"  - Final nodes: {len(result.final_population_nodes)}")
            logger.info(f"  - Absorptions: {result.refinement_result.n_absorptions}")
            logger.info(f"  - Time: {result.processing_time:.2f}s")
        
        # Compare strategies
        logger.info("=== Strategy Comparison ===")
        for strategy_name, metrics in results_comparison.items():
            logger.info(f"{strategy_name.upper()}:")
            logger.info(f"  Nodes: {metrics['final_nodes']}, "
                       f"Absorptions: {metrics['absorptions']}, "
                       f"Time: {metrics['processing_time']:.2f}s, "
                       f"Conservation: {metrics['population_conservation']:.3f}")
        
        return True
        
    except Exception as e:
        logger.error(f"Strategy comparison test failed: {e}")
        return False

def main():
    """Main test execution"""
    
    # Create results directory
    results_dir = Path(__file__).parent / "results"
    results_dir.mkdir(exist_ok=True)
    
    # Test SCHAC implementation
    success1 = test_schac_with_alcobendas()
    
    # Test different refinement strategies
    success2 = test_different_refinement_strategies()
    
    if success1 and success2:
        logger.info("✅ All SCHAC tests passed successfully!")
        return 0
    else:
        logger.error("❌ Some SCHAC tests failed!")
        return 1

if __name__ == "__main__":
    exit(main())
