#!/usr/bin/env python3
"""
Test Enhanced 2SFCA Accessibility Analysis for Zona Sur

This script tests the Enhanced Healthcare Accessibility Indicator on the unified
Zona Sur dataset and compares results with the standard 2SFCA model.
"""

import logging
import pandas as pd
import numpy as np
import json
import time
import sys
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from indicator_engine.accessibility.enhanced_accessibility_orchestrator import EnhancedAccessibilityOrchestrator
from indicator_engine.accessibility.accessibility_orchestrator import AccessibilityOrchestrator

def setup_logging():
    """Configure logging for the enhanced accessibility test."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('enhanced_accessibility_test.log')
        ]
    )
    return logging.getLogger(__name__)

def run_enhanced_2sfca_analysis():
    """Run Enhanced 2SFCA analysis on Zona Sur unified dataset."""
    logger = logging.getLogger(__name__)
    logger.info("=== Running Enhanced 2SFCA Analysis ===")
    
    # Initialize Enhanced Accessibility Orchestrator
    enhanced_orchestrator = EnhancedAccessibilityOrchestrator(
        raw_data_path="Raw-data",
        output_directory="accessibility_results",
        max_catchment_threshold=3600.0,  # 60 minutes
        k_facilities=3,  # Consider 3 nearest hospitals
        beta_decay_parameter=1800.0,  # 30 minutes decay
        distance_method="euclidean",
        facility_type_weights={
            'Público (SERMAS)': 1.2,  # Public hospitals get 20% bonus
            'Privado': 1.0,
            'default': 1.0
        },
        capacity_metric_weights={
            'beds': 1.0,
            'type_factor': 0.3  # Hospital type contributes 30% to capacity
        }
    )
    
    # Run enhanced analysis on unified Zona Sur data
    start_time = time.time()
    
    enhanced_results = enhanced_orchestrator.run_complete_enhanced_analysis(
        municipality="zona_sur",
        model_type="schac2_unified",
        model_results_path="results_zona_sur",
        include_health_centers=False
    )
    
    enhanced_time = time.time() - start_time
    
    logger.info(f"Enhanced 2SFCA completed in {enhanced_time:.2f} seconds")
    return enhanced_results, enhanced_time

def run_standard_2sfca_analysis():
    """Run standard 2SFCA analysis on Zona Sur unified dataset for comparison."""
    logger = logging.getLogger(__name__)
    logger.info("=== Running Standard 2SFCA Analysis ===")
    
    # Initialize standard Accessibility Orchestrator
    standard_orchestrator = AccessibilityOrchestrator(
        raw_data_path="Raw-data",
        output_directory="accessibility_results",
        catchment_threshold=7500.0,  # Same as previous regional analysis
        distance_method="euclidean"
    )
    
    # Run standard analysis on unified Zona Sur data
    start_time = time.time()
    
    standard_results = standard_orchestrator.run_complete_analysis(
        municipality="zona_sur",
        model_type="schac2_unified",
        model_results_path="results_zona_sur",
        include_health_centers=False
    )
    
    standard_time = time.time() - start_time
    
    logger.info(f"Standard 2SFCA completed in {standard_time:.2f} seconds")
    return standard_results, standard_time

def compare_accessibility_results(enhanced_results, standard_results):
    """Compare Enhanced 2SFCA vs Standard 2SFCA results."""
    logger = logging.getLogger(__name__)
    logger.info("=== Comparing Enhanced vs Standard 2SFCA Results ===")
    
    # Extract accessibility scores
    enhanced_scores = list(enhanced_results['enhanced_accessibility_result'].demand_accessibility.values())
    standard_scores = list(standard_results['accessibility_result'].demand_accessibility.values())
    
    # Calculate statistics
    enhanced_stats = {
        'min': np.min(enhanced_scores),
        'max': np.max(enhanced_scores),
        'mean': np.mean(enhanced_scores),
        'median': np.median(enhanced_scores),
        'std': np.std(enhanced_scores),
        'zero_count': np.sum(np.array(enhanced_scores) == 0)
    }
    
    standard_stats = {
        'min': np.min(standard_scores),
        'max': np.max(standard_scores),
        'mean': np.mean(standard_scores),
        'median': np.median(standard_scores),
        'std': np.std(standard_scores),
        'zero_count': np.sum(np.array(standard_scores) == 0)
    }
    
    # Calculate improvements
    improvements = {
        'mean_improvement': (enhanced_stats['mean'] - standard_stats['mean']) / standard_stats['mean'] * 100,
        'median_improvement': (enhanced_stats['median'] - standard_stats['median']) / standard_stats['median'] * 100,
        'max_improvement': (enhanced_stats['max'] - standard_stats['max']) / standard_stats['max'] * 100,
        'zero_reduction': standard_stats['zero_count'] - enhanced_stats['zero_count']
    }
    
    # Log comparison results
    logger.info("\n" + "="*60)
    logger.info("ACCESSIBILITY COMPARISON RESULTS")
    logger.info("="*60)
    
    logger.info(f"\nEnhanced 2SFCA Statistics:")
    logger.info(f"  Range: {enhanced_stats['min']:.6f} - {enhanced_stats['max']:.6f}")
    logger.info(f"  Mean: {enhanced_stats['mean']:.6f}")
    logger.info(f"  Median: {enhanced_stats['median']:.6f}")
    logger.info(f"  Std Dev: {enhanced_stats['std']:.6f}")
    logger.info(f"  Zero accessibility points: {enhanced_stats['zero_count']}")
    
    logger.info(f"\nStandard 2SFCA Statistics:")
    logger.info(f"  Range: {standard_stats['min']:.6f} - {standard_stats['max']:.6f}")
    logger.info(f"  Mean: {standard_stats['mean']:.6f}")
    logger.info(f"  Median: {standard_stats['median']:.6f}")
    logger.info(f"  Std Dev: {standard_stats['std']:.6f}")
    logger.info(f"  Zero accessibility points: {standard_stats['zero_count']}")
    
    logger.info(f"\nImprovements (Enhanced vs Standard):")
    logger.info(f"  Mean accessibility: {improvements['mean_improvement']:+.2f}%")
    logger.info(f"  Median accessibility: {improvements['median_improvement']:+.2f}%")
    logger.info(f"  Maximum accessibility: {improvements['max_improvement']:+.2f}%")
    logger.info(f"  Zero accessibility reduction: {improvements['zero_reduction']} points")
    
    return {
        'enhanced_stats': enhanced_stats,
        'standard_stats': standard_stats,
        'improvements': improvements
    }

def analyze_enhanced_features(enhanced_results):
    """Analyze the specific enhanced features of the Enhanced 2SFCA model."""
    logger = logging.getLogger(__name__)
    logger.info("=== Analyzing Enhanced 2SFCA Features ===")
    
    enhanced_result = enhanced_results['enhanced_accessibility_result']
    
    # Analyze facility capacity scores
    capacity_scores = enhanced_result.facility_capacity_scores
    logger.info(f"\nWeighted Facility Capacity Scores:")
    for facility_id, score in capacity_scores.items():
        logger.info(f"  {facility_id}: {score:.2f}")
    
    # Analyze k-nearest facilities distribution
    k_nearest = enhanced_result.k_nearest_facilities
    facility_popularity = {}
    
    for demand_id, nearest_facilities in k_nearest.items():
        for facility_id in nearest_facilities:
            facility_popularity[facility_id] = facility_popularity.get(facility_id, 0) + 1
    
    logger.info(f"\nFacility Popularity (times selected as k-nearest):")
    for facility_id, count in sorted(facility_popularity.items(), key=lambda x: x[1], reverse=True):
        percentage = count / len(k_nearest) * 100
        logger.info(f"  {facility_id}: {count} times ({percentage:.1f}%)")
    
    # Analyze algorithm parameters
    logger.info(f"\nEnhanced Algorithm Parameters:")
    logger.info(f"  Max catchment threshold: {enhanced_result.max_catchment_threshold}s ({enhanced_result.max_catchment_threshold/60:.0f} min)")
    logger.info(f"  k-facilities: {enhanced_result.k_facilities}")
    logger.info(f"  Beta decay parameter: {enhanced_result.beta_decay_parameter}s ({enhanced_result.beta_decay_parameter/60:.0f} min)")
    logger.info(f"  Processing time: {enhanced_result.processing_time:.3f}s")
    
    return {
        'capacity_scores': capacity_scores,
        'facility_popularity': facility_popularity,
        'algorithm_parameters': {
            'max_catchment_threshold': enhanced_result.max_catchment_threshold,
            'k_facilities': enhanced_result.k_facilities,
            'beta_decay_parameter': enhanced_result.beta_decay_parameter,
            'processing_time': enhanced_result.processing_time
        }
    }

def save_comparison_results(comparison_results, enhanced_analysis, enhanced_time, standard_time):
    """Save comprehensive comparison results to file."""
    logger = logging.getLogger(__name__)
    
    comparison_summary = {
        'analysis_metadata': {
            'region': 'Zona Sur Madrid',
            'municipalities': ['Leganés', 'Alcorcón', 'Fuenlabrada'],
            'model_type': 'SCHAC2 Unified',
            'comparison_date': pd.Timestamp.now().isoformat(),
            'enhanced_processing_time': enhanced_time,
            'standard_processing_time': standard_time
        },
        'algorithm_comparison': {
            'enhanced_2sfca_features': [
                'Continuous Distance Decay Function (Gaussian)',
                'Multi-Criteria Capacity Score (weighted facility attributes)',
                'k-Nearest Facilities Approach (patient choice perspective)'
            ],
            'standard_2sfca_features': [
                'Binary catchment area (all-or-nothing)',
                'Simple capacity measure (number of beds)',
                'All facilities within catchment considered'
            ]
        },
        'statistical_comparison': comparison_results,
        'enhanced_features_analysis': enhanced_analysis,
        'conclusions': {
            'enhanced_advantages': [],
            'performance_impact': f"Enhanced 2SFCA: {enhanced_time:.2f}s vs Standard 2SFCA: {standard_time:.2f}s",
            'recommendation': ""
        }
    }
    
    # Add conclusions based on results
    if comparison_results['improvements']['mean_improvement'] > 0:
        comparison_summary['conclusions']['enhanced_advantages'].append(
            f"Higher mean accessibility ({comparison_results['improvements']['mean_improvement']:+.2f}%)"
        )
    
    if comparison_results['improvements']['zero_reduction'] > 0:
        comparison_summary['conclusions']['enhanced_advantages'].append(
            f"Reduced zero accessibility areas ({comparison_results['improvements']['zero_reduction']} fewer points)"
        )
    
    if enhanced_time < standard_time * 2:  # If enhanced is not significantly slower
        comparison_summary['conclusions']['enhanced_advantages'].append(
            "Comparable processing performance"
        )
    
    # Generate recommendation
    if len(comparison_summary['conclusions']['enhanced_advantages']) >= 2:
        comparison_summary['conclusions']['recommendation'] = (
            "Enhanced 2SFCA provides superior accessibility measurement with realistic "
            "patient behavior modeling and improved facility capacity assessment."
        )
    else:
        comparison_summary['conclusions']['recommendation'] = (
            "Standard 2SFCA may be sufficient for basic accessibility analysis, "
            "but Enhanced 2SFCA offers more nuanced results."
        )
    
    # Save to file
    output_path = Path("accessibility_results") / "enhanced_vs_standard_2sfca_comparison.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(comparison_summary, f, indent=2, ensure_ascii=False, default=str)
    
    logger.info(f"✅ Comparison results saved to: {output_path}")
    return str(output_path)

def main():
    """Main execution function."""
    logger = setup_logging()
    logger.info("=== Starting Enhanced 2SFCA vs Standard 2SFCA Comparison ===")
    
    total_start_time = time.time()
    
    try:
        # Run Enhanced 2SFCA analysis
        enhanced_results, enhanced_time = run_enhanced_2sfca_analysis()
        
        # Run Standard 2SFCA analysis
        standard_results, standard_time = run_standard_2sfca_analysis()
        
        # Compare results
        comparison_results = compare_accessibility_results(enhanced_results, standard_results)
        
        # Analyze enhanced features
        enhanced_analysis = analyze_enhanced_features(enhanced_results)
        
        # Save comprehensive comparison
        comparison_file = save_comparison_results(
            comparison_results, enhanced_analysis, enhanced_time, standard_time
        )
        
        total_time = time.time() - total_start_time
        
        # Final summary
        logger.info("\n" + "="*70)
        logger.info("ENHANCED 2SFCA IMPLEMENTATION AND TESTING COMPLETE")
        logger.info("="*70)
        logger.info(f"Total analysis time: {total_time:.2f} seconds")
        logger.info(f"Enhanced 2SFCA processing: {enhanced_time:.2f}s")
        logger.info(f"Standard 2SFCA processing: {standard_time:.2f}s")
        logger.info(f"Comparison results: {comparison_file}")
        
        logger.info("\nKey Enhanced 2SFCA Features Implemented:")
        logger.info("  ✅ Gaussian Distance Decay Function")
        logger.info("  ✅ Multi-Criteria Capacity Scoring")
        logger.info("  ✅ k-Nearest Facilities Approach")
        logger.info("  ✅ Facility Type Weighting")
        logger.info("  ✅ Patient Choice Perspective")
        
        logger.info("\n✅ Enhanced Healthcare Accessibility Indicator successfully implemented and tested!")
        
    except Exception as e:
        logger.error(f"Error in enhanced accessibility analysis: {e}")
        raise

if __name__ == "__main__":
    main()
