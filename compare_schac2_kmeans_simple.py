#!/usr/bin/env python3
"""
Simple SCHAC2 vs K-means Comparison for Alcorcón

Direct comparison using the evaluation framework with proper data preprocessing.
"""

import logging
import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.indicator_engine.evaluation.evaluation_orchestrator import (
    ModelEvaluationFramework, 
    create_evaluation_config
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger(__name__)

def prepare_schac2_data():
    """Prepare SCHAC2 data in the expected format"""
    logger.info("Preparing SCHAC2 data...")
    
    # Load SCHAC2 data
    schac2_df = pd.read_csv('results_Alcorcón/schac2_population_nodes.csv')
    
    # Rename columns to match expected format
    schac2_prepared = schac2_df.rename(columns={
        'centroid_x': 'nucleus_x',
        'centroid_y': 'nucleus_y',
        'node_id': 'cluster'
    })
    
    # Save prepared data
    output_path = 'results_Alcorcón/schac2_prepared.csv'
    schac2_prepared.to_csv(output_path, index=False)
    
    logger.info(f"SCHAC2 data prepared: {len(schac2_prepared)} nodes")
    logger.info(f"Total population: {schac2_prepared['population'].sum():.0f}")
    
    return output_path

def prepare_kmeans_data():
    """Prepare K-means data in the expected format"""
    logger.info("Preparing K-means data...")
    
    # Load K-means data
    kmeans_df = pd.read_csv('results_Alcorcón/kmeans_clusters.csv')
    
    # Rename cluster_id to cluster for consistency
    kmeans_prepared = kmeans_df.rename(columns={'cluster_id': 'cluster'})
    
    # Save prepared data
    output_path = 'results_Alcorcón/kmeans_prepared.csv'
    kmeans_prepared.to_csv(output_path, index=False)
    
    logger.info(f"K-means data prepared: {len(kmeans_prepared)} nodes")
    logger.info(f"Total population: {kmeans_prepared['population'].sum():.0f}")
    
    return output_path

def main():
    """Main comparison function"""
    logger.info("=== SCHAC2 vs K-means Comparison for Alcorcón ===")
    
    try:
        # Prepare data files
        schac2_file = prepare_schac2_data()
        kmeans_file = prepare_kmeans_data()
        
        # Create configuration
        config = create_evaluation_config(
            municipality_name="Alcorcón",
            results_directory="results_Alcorcón",
            output_directory="evaluation_results/Alcorcón_comparison",
            output_resolution=200.0,
            k_neighbors=3,
            calculate_ssim=True
        )
        
        logger.info("Initializing evaluation framework...")
        framework = ModelEvaluationFramework(config)
        
        # Define model configurations
        models_config = {
            'schac2': {
                'file_path': schac2_file,
                'type': 'nodes'
            },
            'kmeans': {
                'file_path': kmeans_file,
                'type': 'nodes'
            }
        }
        
        # Run evaluation
        logger.info("Running complete evaluation...")
        result = framework.run_complete_evaluation(models_config)
        
        # Display comparison results
        logger.info("\n" + "="*60)
        logger.info("SCHAC2 vs K-MEANS COMPARISON RESULTS")
        logger.info("="*60)
        
        logger.info(f"Municipality: {result.municipality_name}")
        logger.info(f"Processing time: {result.total_processing_time:.2f}s")
        
        # Model performance comparison
        logger.info(f"\n=== MODEL PERFORMANCE COMPARISON ===")
        
        schac2_metrics = result.model_metrics.get('schac2')
        kmeans_metrics = result.model_metrics.get('kmeans')
        
        if schac2_metrics and kmeans_metrics:
            if hasattr(schac2_metrics, 'mae') and hasattr(kmeans_metrics, 'mae'):
                logger.info(f"SCHAC2 Performance:")
                logger.info(f"  MAE: {schac2_metrics.mae:.6f}")
                logger.info(f"  RMSE: {schac2_metrics.rmse:.6f}")
                logger.info(f"  SSIM: {schac2_metrics.ssim:.4f}")
                
                logger.info(f"\nK-means Performance:")
                logger.info(f"  MAE: {kmeans_metrics.mae:.6f}")
                logger.info(f"  RMSE: {kmeans_metrics.rmse:.6f}")
                logger.info(f"  SSIM: {kmeans_metrics.ssim:.4f}")
                
                # Determine winners
                mae_winner = "SCHAC2" if schac2_metrics.mae < kmeans_metrics.mae else "K-means"
                rmse_winner = "SCHAC2" if schac2_metrics.rmse < kmeans_metrics.rmse else "K-means"
                ssim_winner = "SCHAC2" if schac2_metrics.ssim > kmeans_metrics.ssim else "K-means"
                
                logger.info(f"\n=== PERFORMANCE COMPARISON ===")
                logger.info(f"MAE (Lower is better): {mae_winner} wins")
                logger.info(f"  SCHAC2: {schac2_metrics.mae:.6f} vs K-means: {kmeans_metrics.mae:.6f}")
                mae_diff = abs(schac2_metrics.mae - kmeans_metrics.mae)
                mae_improvement = (mae_diff / max(schac2_metrics.mae, kmeans_metrics.mae)) * 100
                logger.info(f"  Improvement: {mae_improvement:.1f}%")
                
                logger.info(f"RMSE (Lower is better): {rmse_winner} wins")
                logger.info(f"  SCHAC2: {schac2_metrics.rmse:.6f} vs K-means: {kmeans_metrics.rmse:.6f}")
                rmse_diff = abs(schac2_metrics.rmse - kmeans_metrics.rmse)
                rmse_improvement = (rmse_diff / max(schac2_metrics.rmse, kmeans_metrics.rmse)) * 100
                logger.info(f"  Improvement: {rmse_improvement:.1f}%")
                
                logger.info(f"SSIM (Higher is better): {ssim_winner} wins")
                logger.info(f"  SCHAC2: {schac2_metrics.ssim:.4f} vs K-means: {kmeans_metrics.ssim:.4f}")
                ssim_diff = abs(schac2_metrics.ssim - kmeans_metrics.ssim)
                ssim_improvement = (ssim_diff / max(schac2_metrics.ssim, kmeans_metrics.ssim)) * 100
                logger.info(f"  Improvement: {ssim_improvement:.1f}%")
                
                # Overall assessment
                wins = {'SCHAC2': 0, 'K-means': 0}
                wins[mae_winner] += 1
                wins[rmse_winner] += 1
                wins[ssim_winner] += 1
                
                overall_winner = max(wins, key=wins.get)
                logger.info(f"\n🏆 OVERALL WINNER: {overall_winner}")
                logger.info(f"   Score: SCHAC2 ({wins['SCHAC2']}/3) vs K-means ({wins['K-means']}/3)")
                
                # Model characteristics
                logger.info(f"\n=== MODEL CHARACTERISTICS ===")
                
                # Load original data for analysis
                schac2_orig = pd.read_csv('results_Alcorcón/schac2_population_nodes.csv')
                kmeans_orig = pd.read_csv('results_Alcorcón/kmeans_clusters.csv')
                
                logger.info(f"SCHAC2:")
                logger.info(f"  Total nodes: {len(schac2_orig)}")
                logger.info(f"  Population range: {schac2_orig['population'].min():.0f} - {schac2_orig['population'].max():.0f}")
                logger.info(f"  Average population per node: {schac2_orig['population'].mean():.0f}")
                
                logger.info(f"K-means:")
                logger.info(f"  Total nodes: {len(kmeans_orig)}")
                logger.info(f"  Population range: {kmeans_orig['population'].min():.0f} - {kmeans_orig['population'].max():.0f}")
                logger.info(f"  Average population per node: {kmeans_orig['population'].mean():.0f}")
                logger.info(f"  Number of clusters: {kmeans_orig['cluster_id'].nunique()}")
                
            else:
                logger.warning("Some models had calculation errors")
                if isinstance(schac2_metrics, dict):
                    logger.warning(f"SCHAC2: {schac2_metrics.get('error', 'Unknown error')}")
                if isinstance(kmeans_metrics, dict):
                    logger.warning(f"K-means: {kmeans_metrics.get('error', 'Unknown error')}")
        
        # Output files
        logger.info(f"\n=== OUTPUT FILES ===")
        output_dir = Path("evaluation_results/Alcorcón_comparison")
        if output_dir.exists():
            surface_files = list(output_dir.glob("surfaces/*.tif"))
            metrics_files = list(output_dir.glob("metrics/*.json"))
            
            logger.info(f"Surface files: {len(surface_files)}")
            logger.info(f"Metrics files: {len(metrics_files)}")
            logger.info(f"Results saved to: {output_dir}")
        
        logger.info(f"\n=== COMPARISON COMPLETE ===")
        
    except Exception as e:
        logger.error(f"Error in comparison: {e}")
        raise

if __name__ == "__main__":
    main()
