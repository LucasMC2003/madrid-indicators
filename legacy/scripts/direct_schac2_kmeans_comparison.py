#!/usr/bin/env python3
"""
Direct SCHAC2 vs K-means Comparison for Alcorcón

Uses the working evaluation framework approach to compare both models separately
and then provides a comprehensive comparison analysis.
"""

import logging
import pandas as pd
import numpy as np
import json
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

def run_schac2_evaluation():
    """Run evaluation for SCHAC2 model"""
    logger.info("=== Running SCHAC2 Evaluation ===")
    
    # Create configuration for SCHAC2
    config = create_evaluation_config(
        municipality_name="Alcorcón_SCHAC2",
        results_directory="results_Alcorcón",
        output_directory="evaluation_results/Alcorcón_SCHAC2",
        output_resolution=200.0,
        k_neighbors=3,
        calculate_ssim=True
    )
    
    framework = ModelEvaluationFramework(config)
    
    # Use prepared SCHAC2 data
    models_config = {
        'schac2': {
            'file_path': 'results_Alcorcón/schac2_prepared.csv',
            'type': 'nodes'
        }
    }
    
    result = framework.run_complete_evaluation(models_config)
    return result

def run_kmeans_evaluation():
    """Run evaluation for K-means model"""
    logger.info("=== Running K-means Evaluation ===")
    
    # Create configuration for K-means
    config = create_evaluation_config(
        municipality_name="Alcorcón_Kmeans",
        results_directory="results_Alcorcón", 
        output_directory="evaluation_results/Alcorcón_Kmeans",
        output_resolution=200.0,
        k_neighbors=3,
        calculate_ssim=True
    )
    
    framework = ModelEvaluationFramework(config)
    
    # Use prepared K-means data
    models_config = {
        'kmeans': {
            'file_path': 'results_Alcorcón/kmeans_prepared.csv',
            'type': 'nodes'
        }
    }
    
    result = framework.run_complete_evaluation(models_config)
    return result

def analyze_model_characteristics():
    """Analyze the characteristics of both models"""
    logger.info("=== Analyzing Model Characteristics ===")
    
    # Load original data
    schac2_data = pd.read_csv('results_Alcorcón/schac2_population_nodes.csv')
    kmeans_data = pd.read_csv('results_Alcorcón/kmeans_clusters.csv')
    
    analysis = {
        'schac2': {
            'total_nodes': len(schac2_data),
            'total_population': int(schac2_data['population'].sum()),
            'population_stats': {
                'min': float(schac2_data['population'].min()),
                'max': float(schac2_data['population'].max()),
                'mean': float(schac2_data['population'].mean()),
                'median': float(schac2_data['population'].median()),
                'std': float(schac2_data['population'].std())
            },
            'spatial_extent': {
                'x_range': [float(schac2_data['centroid_x'].min()), float(schac2_data['centroid_x'].max())],
                'y_range': [float(schac2_data['centroid_y'].min()), float(schac2_data['centroid_y'].max())]
            }
        },
        'kmeans': {
            'total_nodes': len(kmeans_data),
            'total_population': int(kmeans_data['population'].sum()),
            'num_clusters': int(kmeans_data['cluster_id'].nunique()),
            'population_stats': {
                'min': float(kmeans_data['population'].min()),
                'max': float(kmeans_data['population'].max()),
                'mean': float(kmeans_data['population'].mean()),
                'median': float(kmeans_data['population'].median()),
                'std': float(kmeans_data['population'].std())
            },
            'spatial_extent': {
                'x_range': [float(kmeans_data['nucleus_x'].min()), float(kmeans_data['nucleus_x'].max())],
                'y_range': [float(kmeans_data['nucleus_y'].min()), float(kmeans_data['nucleus_y'].max())]
            }
        }
    }
    
    return analysis

def compare_results(schac2_result, kmeans_result, model_analysis):
    """Compare the evaluation results from both models"""
    logger.info("\n" + "="*80)
    logger.info("COMPREHENSIVE SCHAC2 vs K-MEANS COMPARISON FOR ALCORCÓN")
    logger.info("="*80)
    
    # Extract metrics
    schac2_metrics = schac2_result.model_metrics.get('schac2')
    kmeans_metrics = kmeans_result.model_metrics.get('kmeans')
    
    comparison_results = {
        'municipality': 'Alcorcón',
        'evaluation_date': pd.Timestamp.now().isoformat(),
        'models_compared': ['SCHAC2', 'K-means'],
        'model_characteristics': model_analysis,
        'performance_metrics': {},
        'comparison_summary': {}
    }
    
    if schac2_metrics and kmeans_metrics and hasattr(schac2_metrics, 'mae') and hasattr(kmeans_metrics, 'mae'):
        
        # Performance metrics
        logger.info(f"\n=== PERFORMANCE METRICS COMPARISON ===")
        
        metrics_comparison = {
            'schac2': {
                'mae': float(schac2_metrics.mae),
                'rmse': float(schac2_metrics.rmse),
                'ssim': float(schac2_metrics.ssim),
                'processing_time': float(schac2_metrics.processing_time)
            },
            'kmeans': {
                'mae': float(kmeans_metrics.mae),
                'rmse': float(kmeans_metrics.rmse),
                'ssim': float(kmeans_metrics.ssim),
                'processing_time': float(kmeans_metrics.processing_time)
            }
        }
        
        comparison_results['performance_metrics'] = metrics_comparison
        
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
        
        # Determine winners and calculate improvements
        mae_winner = "SCHAC2" if schac2_metrics.mae < kmeans_metrics.mae else "K-means"
        rmse_winner = "SCHAC2" if schac2_metrics.rmse < kmeans_metrics.rmse else "K-means"
        ssim_winner = "SCHAC2" if schac2_metrics.ssim > kmeans_metrics.ssim else "K-means"
        
        mae_improvement = abs(schac2_metrics.mae - kmeans_metrics.mae) / max(schac2_metrics.mae, kmeans_metrics.mae) * 100
        rmse_improvement = abs(schac2_metrics.rmse - kmeans_metrics.rmse) / max(schac2_metrics.rmse, kmeans_metrics.rmse) * 100
        ssim_improvement = abs(schac2_metrics.ssim - kmeans_metrics.ssim) / max(schac2_metrics.ssim, kmeans_metrics.ssim) * 100
        
        logger.info(f"\n=== DETAILED PERFORMANCE COMPARISON ===")
        logger.info(f"MAE (Lower is better): {mae_winner} wins by {mae_improvement:.1f}%")
        logger.info(f"  SCHAC2: {schac2_metrics.mae:.6f} vs K-means: {kmeans_metrics.mae:.6f}")
        
        logger.info(f"RMSE (Lower is better): {rmse_winner} wins by {rmse_improvement:.1f}%")
        logger.info(f"  SCHAC2: {schac2_metrics.rmse:.6f} vs K-means: {kmeans_metrics.rmse:.6f}")
        
        logger.info(f"SSIM (Higher is better): {ssim_winner} wins by {ssim_improvement:.1f}%")
        logger.info(f"  SCHAC2: {schac2_metrics.ssim:.4f} vs K-means: {kmeans_metrics.ssim:.4f}")
        
        # Overall winner calculation
        wins = {'SCHAC2': 0, 'K-means': 0}
        wins[mae_winner] += 1
        wins[rmse_winner] += 1
        wins[ssim_winner] += 1
        
        overall_winner = max(wins, key=wins.get)
        
        comparison_summary = {
            'overall_winner': overall_winner,
            'metric_winners': {
                'mae': mae_winner,
                'rmse': rmse_winner,
                'ssim': ssim_winner
            },
            'improvements': {
                'mae': float(mae_improvement),
                'rmse': float(rmse_improvement),
                'ssim': float(ssim_improvement)
            },
            'score': {
                'schac2': wins['SCHAC2'],
                'kmeans': wins['K-means']
            }
        }
        
        comparison_results['comparison_summary'] = comparison_summary
        
        logger.info(f"\n🏆 OVERALL WINNER: {overall_winner}")
        logger.info(f"   Final Score: SCHAC2 ({wins['SCHAC2']}/3) vs K-means ({wins['K-means']}/3)")
        
    else:
        logger.warning("Could not compare metrics due to calculation errors")
        if isinstance(schac2_metrics, dict):
            logger.warning(f"SCHAC2 error: {schac2_metrics.get('error', 'Unknown')}")
        if isinstance(kmeans_metrics, dict):
            logger.warning(f"K-means error: {kmeans_metrics.get('error', 'Unknown')}")
    
    # Model characteristics comparison
    logger.info(f"\n=== MODEL CHARACTERISTICS COMPARISON ===")
    
    schac2_char = model_analysis['schac2']
    kmeans_char = model_analysis['kmeans']
    
    logger.info(f"Data Reduction:")
    logger.info(f"  SCHAC2: {schac2_char['total_nodes']} nodes (from original dasymetric data)")
    logger.info(f"  K-means: {kmeans_char['total_nodes']} nodes, {kmeans_char['num_clusters']} clusters")
    
    reduction_ratio_schac2 = (1 - schac2_char['total_nodes'] / kmeans_char['total_nodes']) * 100
    logger.info(f"  SCHAC2 achieves {reduction_ratio_schac2:.1f}% data reduction vs K-means")
    
    logger.info(f"\nPopulation Distribution:")
    logger.info(f"  SCHAC2 - Mean: {schac2_char['population_stats']['mean']:.0f}, "
                f"Std: {schac2_char['population_stats']['std']:.0f}")
    logger.info(f"  K-means - Mean: {kmeans_char['population_stats']['mean']:.0f}, "
                f"Std: {kmeans_char['population_stats']['std']:.0f}")
    
    logger.info(f"\nPopulation Range:")
    logger.info(f"  SCHAC2: {schac2_char['population_stats']['min']:.0f} - {schac2_char['population_stats']['max']:.0f}")
    logger.info(f"  K-means: {kmeans_char['population_stats']['min']:.0f} - {kmeans_char['population_stats']['max']:.0f}")
    
    # Save comparison results
    output_file = "evaluation_results/schac2_kmeans_comparison_alcorcon.json"
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w') as f:
        json.dump(comparison_results, f, indent=2)
    
    logger.info(f"\n=== COMPARISON COMPLETE ===")
    logger.info(f"Detailed comparison results saved to: {output_file}")
    
    return comparison_results

def main():
    """Main comparison execution"""
    logger.info("Starting comprehensive SCHAC2 vs K-means comparison for Alcorcón")
    
    try:
        # Prepare data (reuse from previous script)
        logger.info("Preparing model data...")
        
        # Prepare SCHAC2 data
        schac2_df = pd.read_csv('results_Alcorcón/schac2_population_nodes.csv')
        schac2_prepared = schac2_df.rename(columns={
            'centroid_x': 'nucleus_x',
            'centroid_y': 'nucleus_y',
            'node_id': 'cluster'
        })
        schac2_prepared.to_csv('results_Alcorcón/schac2_prepared.csv', index=False)
        
        # Prepare K-means data
        kmeans_df = pd.read_csv('results_Alcorcón/kmeans_clusters.csv')
        kmeans_prepared = kmeans_df.rename(columns={'cluster_id': 'cluster'})
        kmeans_prepared.to_csv('results_Alcorcón/kmeans_prepared.csv', index=False)
        
        # Analyze model characteristics
        model_analysis = analyze_model_characteristics()
        
        # Run separate evaluations
        schac2_result = run_schac2_evaluation()
        kmeans_result = run_kmeans_evaluation()
        
        # Compare results
        comparison = compare_results(schac2_result, kmeans_result, model_analysis)
        
        logger.info("Comparison analysis completed successfully!")
        
    except Exception as e:
        logger.error(f"Error in comparison analysis: {e}")
        raise

if __name__ == "__main__":
    main()
