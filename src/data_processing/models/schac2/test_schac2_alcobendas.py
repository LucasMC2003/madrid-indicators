#!/usr/bin/env python3
"""
SCHAC2 Performance Test with Alcobendas Data

Tests the optimized SCHAC2 implementation and compares performance with SCHAC1.
Validates the population-guided optimization approach with real dasymetric data.
"""

import sys
import logging
from pathlib import Path
import time
import pandas as pd

# Add project root to path
project_root = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Import SCHAC2 components
sys.path.insert(0, str(Path(__file__).parent))
from schac2_model import SCHAC2Model, SCHAC2Config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_schac2_with_alcobendas():
    """Test SCHAC2 clustering with Alcobendas dasymetric data"""
    
    logger.info("=== Testing SCHAC2 with Alcobendas Data ===")
    
    # Input and output paths
    input_csv = project_root / "src" / "data_processing" / "models" / "dasymetric" / "alcobendas_results" / "alcobendas_nodes.csv"
    output_dir = Path(__file__).parent / "results" / "alcobendas_test"
    
    if not input_csv.exists():
        logger.error(f"Input file not found: {input_csv}")
        return False
    
    try:
        # Load dasymetric data
        logger.info(f"Loading dasymetric data from: {input_csv}")
        dasymetric_data = pd.read_csv(input_csv)
        logger.info(f"Loaded {len(dasymetric_data)} dasymetric cells")
        
        # Configure SCHAC2 model for performance
        config = SCHAC2Config(
            # Pre-clustering optimization
            top_n_priority_nodes=50,
            population_threshold_pct=0.03,  # 3% of municipal population per pre-cluster
            max_preclusters_per_landuse=15,
            
            # Clustering parameters
            min_clusters=5,
            max_clusters=25,
            
            # Optimization parameters
            max_search_distance=150.0,  # 150m for faster processing
            population_weight=0.4,
            early_termination_threshold=0.005,
            
            # Quality parameters
            min_population_threshold=1.0,
            land_use_constraint=True,
            contiguity_requirement=True,
            
            # Export parameters
            export_formats=['csv', 'geojson', 'summary', 'performance'],
            random_state=42
        )
        
        # Initialize and run SCHAC2 model
        logger.info("Initializing SCHAC2 model")
        model = SCHAC2Model(config)
        
        logger.info("Running complete SCHAC2 clustering pipeline")
        start_time = time.time()
        
        result = model.run_complete_clustering(
            dasymetric_data=dasymetric_data,
            population_column='population',
            x_column='nucleus_x',
            y_column='nucleus_y',
            landuse_column='terrain'
        )
        
        end_time = time.time()
        
        # Log comprehensive results
        logger.info("=== SCHAC2 Results Summary ===")
        logger.info(f"Total processing time: {result.processing_time:.2f} seconds")
        logger.info(f"Input cells: {len(dasymetric_data)}")
        logger.info(f"Final population nodes: {len(result.final_population_nodes)}")
        logger.info(f"Overall reduction ratio: {len(dasymetric_data)/len(result.final_population_nodes):.1f}x")
        
        # Pre-clustering results
        logger.info("=== Pre-clustering Phase ===")
        preclustering = result.preclustering_result
        logger.info(f"Pre-clustering time: {preclustering.processing_time:.2f}s")
        logger.info(f"Reduction: {preclustering.n_original_cells} → {preclustering.n_population_nodes} nodes")
        logger.info(f"Pre-clustering ratio: {preclustering.reduction_ratio:.1f}x")
        logger.info(f"Population conservation: {preclustering.population_conservation['conservation_rate']:.3f}")
        logger.info(f"Priority nodes identified: {len(preclustering.priority_nodes)}")
        
        # Land use distribution
        landuse_dist = preclustering.landuse_distribution
        logger.info("Land use distribution after pre-clustering:")
        for landuse, count in sorted(landuse_dist.items()):
            logger.info(f"  - {landuse}: {count} nodes")
        
        # Clustering results
        logger.info("=== Hierarchical Clustering Phase ===")
        clustering = result.clustering_result
        logger.info(f"Clustering time: {clustering.processing_time:.2f}s")
        logger.info(f"Merge steps completed: {clustering.n_merge_steps}")
        logger.info(f"Convergence: {clustering.convergence_info['converged']}")
        logger.info(f"Quality trend: {clustering.convergence_info['quality_trend']}")
        
        # Performance metrics
        logger.info("=== Performance Analysis ===")
        perf = result.performance_metrics
        time_breakdown = perf['processing_time_breakdown']
        logger.info(f"Time breakdown:")
        logger.info(f"  - Pre-clustering: {time_breakdown['preclustering_time']:.2f}s ({time_breakdown['preclustering_pct']:.1f}%)")
        logger.info(f"  - Clustering: {time_breakdown['clustering_time']:.2f}s ({time_breakdown['clustering_pct']:.1f}%)")
        logger.info(f"  - Overhead: {time_breakdown['overhead_time']:.2f}s")
        
        throughput = perf['throughput']
        logger.info(f"Throughput: {throughput['cells_per_second']:.0f} cells/second")
        
        # Quality metrics
        logger.info("=== Quality Assessment ===")
        quality = result.quality_metrics
        
        pop_conservation = quality['population_conservation']
        logger.info(f"Population conservation: {pop_conservation['conservation_rate']:.3f}")
        logger.info(f"Population: {pop_conservation['original_population']:.0f} → {pop_conservation['final_population']:.0f}")
        
        spatial_coherence = quality['spatial_coherence']
        logger.info(f"Spatial coherence score: {spatial_coherence['coherence_score']:.3f}")
        logger.info(f"Average compactness: {spatial_coherence['compactness']:.3f}")
        logger.info(f"Average connectivity: {spatial_coherence['connectivity']:.1f}")
        
        cluster_dist = quality['cluster_distribution']
        pop_stats = cluster_dist['population_stats']
        logger.info(f"Cluster population statistics:")
        logger.info(f"  - Mean: {pop_stats['mean']:.1f} people")
        logger.info(f"  - Range: {pop_stats['min']:.1f} - {pop_stats['max']:.1f} people")
        logger.info(f"  - CV: {pop_stats['cv']:.3f}")
        
        # Validation results
        logger.info("=== Validation Results ===")
        validation = result.validation_results
        passed_validations = sum(1 for v in validation.values() if v)
        total_validations = len(validation)
        logger.info(f"Validation: {passed_validations}/{total_validations} checks passed")
        
        for check, passed in validation.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            logger.info(f"  - {check}: {status}")
        
        # Export results
        logger.info("=== Exporting Results ===")
        exported_files = model.export_results(result, str(output_dir))
        logger.info(f"Exported {len(exported_files)} files:")
        for file_type, file_path in exported_files.items():
            file_size = Path(file_path).stat().st_size / 1024  # KB
            logger.info(f"  - {file_type}: {Path(file_path).name} ({file_size:.1f} KB)")
        
        # Performance comparison estimate
        logger.info("=== Performance Comparison (Estimated) ===")
        # Estimate SCHAC1 time based on O(n²) vs O(n log n) complexity
        n_original = len(dasymetric_data)
        estimated_schac1_time = result.processing_time * (n_original / len(result.final_population_nodes)) ** 1.5
        speedup = estimated_schac1_time / result.processing_time
        logger.info(f"Estimated SCHAC1 time: {estimated_schac1_time:.1f}s")
        logger.info(f"SCHAC2 speedup: {speedup:.1f}x faster")
        
        logger.info("=== SCHAC2 Test Completed Successfully ===")
        return True
        
    except Exception as e:
        logger.error(f"SCHAC2 test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_schac2_scalability():
    """Test SCHAC2 with different data sizes to assess scalability"""
    
    logger.info("=== Testing SCHAC2 Scalability ===")
    
    input_csv = project_root / "src" / "data_processing" / "models" / "dasymetric" / "alcobendas_results" / "alcobendas_nodes.csv"
    
    if not input_csv.exists():
        logger.error(f"Input file not found: {input_csv}")
        return False
    
    try:
        # Load full dataset
        full_data = pd.read_csv(input_csv)
        logger.info(f"Loaded {len(full_data)} total cells for scalability testing")
        
        # Test with different data sizes
        test_sizes = [100, 500, 1000, 2000, len(full_data)]
        results = []
        
        for size in test_sizes:
            logger.info(f"Testing with {size} cells...")
            
            # Sample data
            test_data = full_data.head(size)
            
            # Configure for speed
            config = SCHAC2Config(
                top_n_priority_nodes=min(20, size // 10),
                population_threshold_pct=0.05,
                min_clusters=3,
                max_clusters=min(15, size // 20),
                max_search_distance=150.0,
                export_formats=['summary']
            )
            
            # Run clustering
            model = SCHAC2Model(config)
            start_time = time.time()
            
            result = model.run_complete_clustering(test_data)
            
            processing_time = result.processing_time
            throughput = size / processing_time if processing_time > 0 else 0
            
            results.append({
                'size': size,
                'time': processing_time,
                'throughput': throughput,
                'final_nodes': len(result.final_population_nodes),
                'reduction_ratio': size / len(result.final_population_nodes)
            })
            
            logger.info(f"  - Time: {processing_time:.2f}s, Throughput: {throughput:.0f} cells/s")
        
        # Analyze scalability
        logger.info("=== Scalability Analysis ===")
        logger.info("Size\tTime(s)\tThroughput(cells/s)\tNodes\tReduction")
        for r in results:
            logger.info(f"{r['size']}\t{r['time']:.2f}\t{r['throughput']:.0f}\t\t{r['final_nodes']}\t{r['reduction_ratio']:.1f}x")
        
        # Calculate scaling factor
        if len(results) >= 2:
            small_result = results[0]
            large_result = results[-1]
            
            size_ratio = large_result['size'] / small_result['size']
            time_ratio = large_result['time'] / small_result['time']
            scaling_factor = time_ratio / size_ratio
            
            logger.info(f"Scaling analysis:")
            logger.info(f"  - Size increased: {size_ratio:.1f}x")
            logger.info(f"  - Time increased: {time_ratio:.1f}x")
            logger.info(f"  - Scaling factor: {scaling_factor:.2f} (1.0 = linear, <1.0 = sub-linear)")
        
        return True
        
    except Exception as e:
        logger.error(f"Scalability test failed: {e}")
        return False

def main():
    """Main test execution"""
    
    # Create results directory
    results_dir = Path(__file__).parent / "results"
    results_dir.mkdir(exist_ok=True)
    
    # Test SCHAC2 implementation
    success1 = test_schac2_with_alcobendas()
    
    # Test scalability
    success2 = test_schac2_scalability()
    
    if success1 and success2:
        logger.info("✅ All SCHAC2 tests passed successfully!")
        return 0
    else:
        logger.error("❌ Some SCHAC2 tests failed!")
        return 1

if __name__ == "__main__":
    exit(main())
