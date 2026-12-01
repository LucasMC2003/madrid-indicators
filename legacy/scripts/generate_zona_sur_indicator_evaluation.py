#!/usr/bin/env python3
"""
Zona Sur Indicator Evaluation Framework

Generates comprehensive evaluation table comparing Standard 2SFCA vs Enhanced 2SFCA
healthcare accessibility indicators for the merged zona sur municipalities 
(Alcorcón, Fuenlabrada, Leganés) using the indicator evaluation framework.
"""

import logging
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add src to import shared paths utility
sys.path.append(str(Path(__file__).parent / "src"))
from shared.config.paths import (
    zona_sur_indicator_evaluation_dir,
    resolve_first_existing,
)

def load_zona_sur_accessibility_data():
    """Load zona sur accessibility data for both indicators"""
    logger.info("Loading zona sur accessibility data...")
    
    # Load Standard 2SFCA results (prefer results/ mirror, fallback to legacy path)
    standard_path = resolve_first_existing(
        Path("results/accessibility_results/zona_sur_schac2_unified_accessibility.csv"),
        Path("accessibility_results/zona_sur_schac2_unified_accessibility.csv"),
    )
    standard_df = pd.read_csv(standard_path)
    
    # Load Enhanced 2SFCA results (prefer results/ mirror, fallback to legacy path)
    enhanced_path = resolve_first_existing(
        Path("results/accessibility_results/zona_sur_schac2_unified_enhanced_accessibility.csv"),
        Path("accessibility_results/zona_sur_schac2_unified_enhanced_accessibility.csv"),
    )
    enhanced_df = pd.read_csv(enhanced_path)
    
    # Load evaluation summary (prefer results/ mirror)
    eval_summary_path = resolve_first_existing(
        Path("results/indicator_evaluation_results/zona_sur_indicators_evaluation_summary.json"),
        Path("indicator_evaluation_results/zona_sur_indicators_evaluation_summary.json"),
    )
    with open(eval_summary_path, 'r') as f:
        eval_summary = json.load(f)
    
    logger.info(f"✓ Loaded Standard 2SFCA: {len(standard_df)} nodes")
    logger.info(f"✓ Loaded Enhanced 2SFCA: {len(enhanced_df)} nodes")
    logger.info("✓ Loaded evaluation framework results")
    
    return {
        'standard_2sfca': standard_df,
        'enhanced_2sfca': enhanced_df,
        'evaluation_summary': eval_summary
    }

def calculate_descriptive_statistics(df, value_column):
    """Calculate descriptive statistics for accessibility values"""
    values = df[value_column].dropna()
    
    stats = {
        'count': len(values),
        'mean': float(values.mean()),
        'std': float(values.std()),
        'min': float(values.min()),
        'q25': float(values.quantile(0.25)),
        'median': float(values.median()),
        'q75': float(values.quantile(0.75)),
        'max': float(values.max()),
        'cv': float(values.std() / values.mean()) if values.mean() != 0 else 0,
        'zero_count': int((values == 0).sum()),
        'zero_percentage': float((values == 0).sum() / len(values) * 100)
    }
    
    return stats

def calculate_municipality_statistics(df, value_column):
    """Calculate statistics by municipality"""
    municipality_stats = {}
    
    for municipality in df['municipality'].unique():
        muni_df = df[df['municipality'] == municipality]
        values = muni_df[value_column].dropna()
        
        municipality_stats[municipality] = {
            'count': len(values),
            'mean': float(values.mean()),
            'std': float(values.std()),
            'population': int(muni_df['population'].sum()),
            'zero_count': int((values == 0).sum()),
            'zero_percentage': float((values == 0).sum() / len(values) * 100)
        }
    
    return municipality_stats

def generate_comprehensive_table(data):
    """Generate comprehensive comparison table"""
    logger.info("Generating comprehensive indicator comparison table...")
    
    standard_df = data['standard_2sfca']
    enhanced_df = data['enhanced_2sfca']
    eval_summary = data['evaluation_summary']
    
    # Calculate descriptive statistics
    standard_stats = calculate_descriptive_statistics(standard_df, 'accessibility_score')
    enhanced_stats = calculate_descriptive_statistics(enhanced_df, 'enhanced_accessibility_score')
    
    # Calculate municipality-level statistics
    standard_muni_stats = calculate_municipality_statistics(standard_df, 'accessibility_score')
    enhanced_muni_stats = calculate_municipality_statistics(enhanced_df, 'enhanced_accessibility_score')
    
    # Create comprehensive results dictionary
    results = {
        'evaluation_metadata': {
            'evaluation_date': eval_summary['evaluation_timestamp'],
            'municipalities': ['Alcorcón', 'Fuenlabrada', 'Leganés'],
            'total_nodes': len(standard_df),
            'total_population': int(standard_df['population'].sum())
        },
        'indicator_comparison': {
            'standard_2sfca': {
                'overall_framework_score': eval_summary['standard_2sfca']['overall_score'],
                'quality_assessment': eval_summary['standard_2sfca']['quality_assessment'],
                'descriptive_statistics': standard_stats,
                'municipality_breakdown': standard_muni_stats,
                'framework_metrics': eval_summary['standard_2sfca']
            },
            'enhanced_2sfca': {
                'overall_framework_score': eval_summary['enhanced_2sfca']['overall_score'],
                'quality_assessment': eval_summary['enhanced_2sfca']['quality_assessment'],
                'descriptive_statistics': enhanced_stats,
                'municipality_breakdown': enhanced_muni_stats,
                'framework_metrics': eval_summary['enhanced_2sfca']
            }
        },
        'comparative_analysis': {
            'improvement_percent': eval_summary['comparison']['improvement_percent'],
            'better_performer': eval_summary['comparison']['better_performer'],
            'mean_difference': enhanced_stats['mean'] - standard_stats['mean'],
            'cv_comparison': {
                'standard': standard_stats['cv'],
                'enhanced': enhanced_stats['cv'],
                'improvement': (enhanced_stats['cv'] - standard_stats['cv']) / standard_stats['cv'] * 100
            },
            'zero_accessibility_comparison': {
                'standard_zero_percentage': standard_stats['zero_percentage'],
                'enhanced_zero_percentage': enhanced_stats['zero_percentage'],
                'improvement': standard_stats['zero_percentage'] - enhanced_stats['zero_percentage']
            }
        }
    }
    
    return results

def create_formatted_tables(results):
    """Create formatted tables for presentation"""
    logger.info("Creating formatted presentation tables...")
    
    # Table 1: Overall Indicator Evaluation Framework Results
    framework_table = pd.DataFrame({
        'Metric': [
            'Overall Framework Score',
            'Quality Assessment',
            'Accuracy (MAE)',
            'Accuracy (RMSE)', 
            'Accuracy (R²)',
            'Ranking Stability (Spearman)',
            'Ranking Agreement (%)',
            'Discriminatory Power (CV)',
            'Discriminatory Power (Gini)'
        ],
        'Standard 2SFCA': [
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['overall_score']:.4f}",
            results['indicator_comparison']['standard_2sfca']['framework_metrics']['quality_assessment'],
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['accuracy']['mae']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['accuracy']['rmse']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['accuracy']['r_squared']:.4f}",
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['ranking_stability']['spearman_correlation']:.4f}",
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['ranking_stability']['ranking_agreement_percentage']:.2f}%",
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['discriminatory_power']['coefficient_of_variation']:.4f}",
            f"{results['indicator_comparison']['standard_2sfca']['framework_metrics']['discriminatory_power']['gini_coefficient']:.4f}"
        ],
        'Enhanced 2SFCA': [
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['overall_score']:.4f}",
            results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['quality_assessment'],
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['accuracy']['mae']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['accuracy']['rmse']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['accuracy']['r_squared']:.4f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['ranking_stability']['spearman_correlation']:.4f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['ranking_stability']['ranking_agreement_percentage']:.2f}%",
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['discriminatory_power']['coefficient_of_variation']:.4f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['framework_metrics']['discriminatory_power']['gini_coefficient']:.4f}"
        ]
    })
    
    # Table 2: Descriptive Statistics Comparison
    descriptive_table = pd.DataFrame({
        'Statistic': [
            'Count (Nodes)',
            'Mean Accessibility',
            'Standard Deviation',
            'Minimum Value',
            'Q1 (25th percentile)',
            'Median (Q2)',
            'Q3 (75th percentile)', 
            'Maximum Value',
            'Coefficient of Variation',
            'Zero Accessibility Count',
            'Zero Accessibility (%)'
        ],
        'Standard 2SFCA': [
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['count']:,}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['mean']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['std']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['min']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['q25']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['median']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['q75']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['max']:.6f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['cv']:.4f}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['zero_count']:,}",
            f"{results['indicator_comparison']['standard_2sfca']['descriptive_statistics']['zero_percentage']:.2f}%"
        ],
        'Enhanced 2SFCA': [
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['count']:,}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['mean']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['std']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['min']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['q25']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['median']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['q75']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['max']:.6f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['cv']:.4f}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['zero_count']:,}",
            f"{results['indicator_comparison']['enhanced_2sfca']['descriptive_statistics']['zero_percentage']:.2f}%"
        ]
    })
    
    # Table 3: Municipality-Level Breakdown
    municipalities = ['Alcorcón', 'Fuenlabrada', 'Leganés']
    municipality_data = []
    
    for municipality in municipalities:
        if municipality in results['indicator_comparison']['standard_2sfca']['municipality_breakdown']:
            standard_muni = results['indicator_comparison']['standard_2sfca']['municipality_breakdown'][municipality]
            enhanced_muni = results['indicator_comparison']['enhanced_2sfca']['municipality_breakdown'][municipality]
            
            municipality_data.append({
                'Municipality': municipality,
                'Population': f"{standard_muni['population']:,}",
                'Nodes': f"{standard_muni['count']:,}",
                'Standard 2SFCA Mean': f"{standard_muni['mean']:.6f}",
                'Enhanced 2SFCA Mean': f"{enhanced_muni['mean']:.6f}",
                'Standard Zero %': f"{standard_muni['zero_percentage']:.2f}%",
                'Enhanced Zero %': f"{enhanced_muni['zero_percentage']:.2f}%"
            })
    
    municipality_table = pd.DataFrame(municipality_data)
    
    return {
        'framework_evaluation': framework_table,
        'descriptive_statistics': descriptive_table,
        'municipality_breakdown': municipality_table
    }

def export_results(results, tables):
    """Export results to files"""
    logger.info("Exporting results...")
    
    # Create output directory under centralized results/
    output_dir = zona_sur_indicator_evaluation_dir()
    
    # Export comprehensive JSON results
    json_path = output_dir / "zona_sur_comprehensive_indicator_evaluation.json"
    with open(json_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    # Export tables to CSV
    tables['framework_evaluation'].to_csv(
        output_dir / "zona_sur_framework_evaluation_table.csv", 
        index=False
    )
    
    tables['descriptive_statistics'].to_csv(
        output_dir / "zona_sur_descriptive_statistics_table.csv", 
        index=False
    )
    
    tables['municipality_breakdown'].to_csv(
        output_dir / "zona_sur_municipality_breakdown_table.csv", 
        index=False
    )
    
    logger.info(f"✓ Results exported to {output_dir}/")
    return output_dir

def print_summary_tables(tables, results):
    """Print formatted tables to console"""
    print("\n" + "="*80)
    print("ZONA SUR INDICATOR EVALUATION FRAMEWORK RESULTS")
    print("Municipalities: Alcorcón, Fuenlabrada, Leganés")
    print(f"Total Population: {results['evaluation_metadata']['total_population']:,}")
    print(f"Total Nodes: {results['evaluation_metadata']['total_nodes']:,}")
    print("="*80)
    
    print("\n📊 TABLE 1: INDICATOR EVALUATION FRAMEWORK METRICS")
    print("-" * 80)
    print(tables['framework_evaluation'].to_string(index=False))
    
    print("\n📈 TABLE 2: DESCRIPTIVE STATISTICS COMPARISON")
    print("-" * 80)
    print(tables['descriptive_statistics'].to_string(index=False))
    
    print("\n🏘️ TABLE 3: MUNICIPALITY-LEVEL BREAKDOWN")
    print("-" * 80)
    print(tables['municipality_breakdown'].to_string(index=False))
    
    print("\n🎯 KEY FINDINGS:")
    print("-" * 40)
    print(f"• Overall Framework Improvement: {results['comparative_analysis']['improvement_percent']:.2f}%")
    print(f"• Better Performer: {results['comparative_analysis']['better_performer']}")
    print(f"• Mean Accessibility Difference: {results['comparative_analysis']['mean_difference']:.6f}")
    print(f"• Zero Accessibility Improvement: {results['comparative_analysis']['zero_accessibility_comparison']['improvement']:.2f} percentage points")
    print(f"• Enhanced 2SFCA Quality: {results['indicator_comparison']['enhanced_2sfca']['quality_assessment']}")
    print(f"• Standard 2SFCA Quality: {results['indicator_comparison']['standard_2sfca']['quality_assessment']}")

def main():
    """Main execution function"""
    logger.info("=== Starting Zona Sur Indicator Evaluation Framework Analysis ===")
    
    try:
        # Load data
        data = load_zona_sur_accessibility_data()
        
        # Generate comprehensive analysis
        results = generate_comprehensive_table(data)
        
        # Create formatted tables
        tables = create_formatted_tables(results)
        
        # Export results
        output_dir = export_results(results, tables)
        
        # Print summary
        print_summary_tables(tables, results)
        
        print(f"\n✅ Analysis complete! Results saved to: {output_dir}")
        
        return output_dir
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    main()
