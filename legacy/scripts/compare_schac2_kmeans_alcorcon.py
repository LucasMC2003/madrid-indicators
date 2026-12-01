#!/usr/bin/env python3
"""
SCHAC2 vs K-means Comparison for Alcorcón Municipality

This script compares the SCHAC2 and K-means spatial population distribution models
for Alcorcón using the comprehensive evaluation framework.
"""

import logging
import time
import sys
from pathlib import Path
import pandas as pd
import geopandas as gpd

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from src.indicator_engine.evaluation.evaluation_orchestrator import (
    ModelEvaluationFramework, 
    create_evaluation_config
)

def setup_logging():
    """Configure logging for the comparison evaluation."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def main():
    """Main execution function for SCHAC2 vs K-means comparison."""
    logger = setup_logging()
    logger.info("=== SCHAC2 vs K-means Comparison for Alcorcón ===")
    
    start_time = time.time()
    
    try:
        # Create configuration using the helper function
        config = create_evaluation_config(
            municipality_name="Alcorcón",
            results_directory="results_Alcorcón",
            output_directory="evaluation_results/Alcorcón",
            output_resolution=200.0,
            k_neighbors=3,
            calculate_ssim=True
        )
        
        logger.info(f"Configuration: {config}")
        
        # Initialize evaluation framework
        logger.info("Initializing evaluation framework...")
        framework = ModelEvaluationFramework(config)
        
        # Define model configurations for SCHAC2 and K-means
        models_config = {
            'schac2': {
                'file_path': 'results_Alcorcón/schac2_population_nodes.csv',
                'type': 'nodes',
                'population_column': 'population',
                'x_column': 'centroid_x',
                'y_column': 'centroid_y',
                'cluster_column': 'node_id'
            },
            'kmeans': {
                'file_path': 'results_Alcorcón/kmeans_clusters.csv',
                'type': 'nodes',
                'population_column': 'population',
                'x_column': 'nucleus_x',
                'y_column': 'nucleus_y',
                'cluster_column': 'cluster_id'
            }
        }
        
        # Run complete evaluation
        logger.info("Running complete evaluation with SCHAC2 and K-means models...")
        result = framework.run_complete_evaluation(models_config)
        
        processing_time = time.time() - start_time
        logger.info(f"Comparison evaluation completed in {processing_time:.2f} seconds")
        
        # Display detailed comparison results
        logger.info("\n" + "="*60)
        logger.info("SCHAC2 vs K-MEANS COMPARISON RESULTS")
        logger.info("="*60)
        
        logger.info(f"Municipality: {result.municipality_name}")
        logger.info(f"Total processing time: {processing_time:.2f}s")
        logger.info(f"Evaluation framework time: {result.total_processing_time:.2f}s")
        
        # Phase timings
        logger.info(f"\n=== PROCESSING PHASE TIMINGS ===")
        for phase, timing in result.phase_timings.items():
            logger.info(f"{phase}: {timing:.2f}s")
        
        # Model performance comparison
        logger.info(f"\n=== MODEL PERFORMANCE COMPARISON ===")
        
        # Extract metrics for both models
        schac2_metrics = result.model_metrics.get('schac2')
        kmeans_metrics = result.model_metrics.get('kmeans')
        
        if schac2_metrics and kmeans_metrics:
            # Check if metrics are MetricsResult objects or error dicts
            if hasattr(schac2_metrics, 'mae') and hasattr(kmeans_metrics, 'mae'):
                logger.info(f"SCHAC2 Performance:")
                logger.info(f"  MAE: {schac2_metrics.mae:.6f}")
                logger.info(f"  RMSE: {schac2_metrics.rmse:.6f}")
                logger.info(f"  SSIM: {schac2_metrics.ssim:.4f}")
                logger.info(f"  Processing time: {schac2_metrics.processing_time:.3f}s")
                
                logger.info(f"\nK-means Performance:")
                logger.info(f"  MAE: {kmeans_metrics.mae:.6f}")
                logger.info(f"  RMSE: {kmeans_metrics.rmse:.6f}")
                logger.info(f"  SSIM: {kmeans_metrics.ssim:.4f}")
                logger.info(f"  Processing time: {kmeans_metrics.processing_time:.3f}s")
                
                # Performance comparison
                logger.info(f"\n=== PERFORMANCE COMPARISON ===")
                mae_winner = "SCHAC2" if schac2_metrics.mae < kmeans_metrics.mae else "K-means"
                rmse_winner = "SCHAC2" if schac2_metrics.rmse < kmeans_metrics.rmse else "K-means"
                ssim_winner = "SCHAC2" if schac2_metrics.ssim > kmeans_metrics.ssim else "K-means"
                
                logger.info(f"MAE (Lower is better): {mae_winner} wins")
                logger.info(f"  SCHAC2: {schac2_metrics.mae:.6f} vs K-means: {kmeans_metrics.mae:.6f}")
                logger.info(f"  Improvement: {abs(schac2_metrics.mae - kmeans_metrics.mae):.6f}")
                
                logger.info(f"RMSE (Lower is better): {rmse_winner} wins")
                logger.info(f"  SCHAC2: {schac2_metrics.rmse:.6f} vs K-means: {kmeans_metrics.rmse:.6f}")
                logger.info(f"  Improvement: {abs(schac2_metrics.rmse - kmeans_metrics.rmse):.6f}")
                
                logger.info(f"SSIM (Higher is better): {ssim_winner} wins")
                logger.info(f"  SCHAC2: {schac2_metrics.ssim:.4f} vs K-means: {kmeans_metrics.ssim:.4f}")
                logger.info(f"  Improvement: {abs(schac2_metrics.ssim - kmeans_metrics.ssim):.4f}")
                
                # Overall winner
                wins = {'SCHAC2': 0, 'K-means': 0}
                wins[mae_winner] += 1
                wins[rmse_winner] += 1
                wins[ssim_winner] += 1
                
                overall_winner = max(wins, key=wins.get)
                logger.info(f"\n🏆 OVERALL WINNER: {overall_winner}")
                logger.info(f"   Wins: SCHAC2 ({wins['SCHAC2']}/3) vs K-means ({wins['K-means']}/3)")
                
            else:
                logger.warning("Some models had calculation errors:")
                if isinstance(schac2_metrics, dict):
                    logger.warning(f"SCHAC2: {schac2_metrics.get('error', 'Unknown error')}")
                if isinstance(kmeans_metrics, dict):
                    logger.warning(f"K-means: {kmeans_metrics.get('error', 'Unknown error')}")
        
        # Model rankings
        logger.info(f"\n=== MODEL RANKINGS ===")
        for i, (model_name, rank_info) in enumerate(result.model_rankings.items(), 1):
            if isinstance(rank_info, dict) and 'score' in rank_info:
                logger.info(f"{i}. {model_name}: score={rank_info['score']:.4f}")
            else:
                logger.info(f"{i}. {model_name}: {rank_info}")
        
        # Surface generation details
        logger.info(f"\n=== SURFACE GENERATION DETAILS ===")
        logger.info(f"Ground truth surface: {result.surface_metadata.get('ground_truth', {}).get('shape', 'N/A')}")
        for model_name in models_config.keys():
            surface_info = result.surface_metadata.get(model_name, {})
            logger.info(f"{model_name} surface: {surface_info.get('shape', 'N/A')} ({surface_info.get('type', 'unknown')})")
        
        # Output files
        logger.info(f"\n=== GENERATED OUTPUT FILES ===")
        output_dir = Path("evaluation_results/Alcorcón")
        if output_dir.exists():
            surface_files = list(output_dir.glob("surfaces/*.tif"))
            metrics_files = list(output_dir.glob("metrics/*.json"))
            
            logger.info(f"Surface files ({len(surface_files)}):")
            for file_path in sorted(surface_files):
                file_size = file_path.stat().st_size / 1024  # KB
                logger.info(f"  {file_path.name} ({file_size:.1f} KB)")
            
            logger.info(f"Metrics files ({len(metrics_files)}):")
            for file_path in sorted(metrics_files):
                file_size = file_path.stat().st_size / 1024  # KB
                logger.info(f"  {file_path.name} ({file_size:.1f} KB)")
        
        logger.info(f"\n=== COMPARISON COMPLETE ===")
        logger.info(f"Results saved to: evaluation_results/Alcorcón/")
        
    except Exception as e:
        logger.error(f"Error in comparison evaluation: {e}")
        raise

if __name__ == "__main__":
    main()
