"""
Evaluation Results Exporter

This module handles the export of indicator evaluation results in multiple formats
including JSON, CSV, and visualization plots. It provides comprehensive reporting
of internal consistency evaluation results.
"""

import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging
from dataclasses import asdict

from .internal_consistency import InternalConsistencyResult


class EvaluationResultsExporter:
    """
    Handles export of indicator evaluation results in multiple formats.
    
    Provides methods for exporting:
    - JSON summaries with complete evaluation metrics
    - CSV files with detailed results
    - Visualization plots for analysis
    - Comparative reports across multiple evaluations
    """
    
    def __init__(self, output_directory: str):
        """
        Initialize results exporter.
        
        Args:
            output_directory: Directory for output files
        """
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def export_complete_evaluation(self,
                                 evaluation_result,  # IndicatorEvaluationResult
                                 export_prefix: Optional[str] = None) -> Dict[str, str]:
        """
        Export complete evaluation results in multiple formats.
        
        Args:
            evaluation_result: Complete evaluation result
            export_prefix: Optional prefix for output files
            
        Returns:
            Dictionary mapping format names to file paths
        """
        if export_prefix is None:
            export_prefix = f"{evaluation_result.municipality}_{evaluation_result.model_type}_{evaluation_result.indicator_name}"
        
        exported_files = {}
        
        # 1. Export JSON summary
        json_path = self._export_json_summary(evaluation_result, export_prefix)
        exported_files['json_summary'] = str(json_path)
        
        # 2. Export detailed CSV
        csv_path = self._export_detailed_csv(evaluation_result, export_prefix)
        exported_files['detailed_csv'] = str(csv_path)
        
        # 3. Export visualizations
        if evaluation_result.config.create_visualizations:
            viz_paths = self._export_visualizations(evaluation_result, export_prefix)
            exported_files.update(viz_paths)
        
        self.logger.info(f"✅ Exported {len(exported_files)} evaluation result files")
        return exported_files
    
    def _export_json_summary(self, evaluation_result, export_prefix: str) -> Path:
        """Export comprehensive JSON summary of evaluation results"""
        
        summary = {
            'evaluation_summary': {
                'indicator_name': evaluation_result.indicator_name,
                'municipality': evaluation_result.municipality,
                'model_type': evaluation_result.model_type,
                'processing_time': evaluation_result.processing_time,
                'evaluation_timestamp': pd.Timestamp.now().isoformat()
            },
            'internal_consistency': evaluation_result.internal_consistency.to_dict(),
            'surface_metadata': evaluation_result.surface_metadata,
            'configuration': {
                'grid_resolution': evaluation_result.config.grid_resolution,
                'interpolation_method': evaluation_result.config.interpolation_method,
                'accuracy_weight': evaluation_result.config.accuracy_weight,
                'ranking_weight': evaluation_result.config.ranking_weight,
                'discriminatory_weight': evaluation_result.config.discriminatory_weight
            },
            'quality_assessment': self._generate_quality_assessment(evaluation_result.internal_consistency)
        }
        
        json_path = self.output_directory / f"{export_prefix}_evaluation_summary.json"
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
        
        self.logger.info(f"Exported JSON summary: {json_path}")
        return json_path
    
    def _export_detailed_csv(self, evaluation_result, export_prefix: str) -> Path:
        """Export detailed CSV with all evaluation metrics"""
        
        # Flatten all metrics into a single row
        metrics_data = {
            'indicator_name': evaluation_result.indicator_name,
            'municipality': evaluation_result.municipality,
            'model_type': evaluation_result.model_type,
            'processing_time': evaluation_result.processing_time,
            
            # Accuracy metrics
            'accuracy_mae': evaluation_result.internal_consistency.accuracy.mae,
            'accuracy_rmse': evaluation_result.internal_consistency.accuracy.rmse,
            'accuracy_mape': evaluation_result.internal_consistency.accuracy.mape,
            'accuracy_r_squared': evaluation_result.internal_consistency.accuracy.r_squared,
            'accuracy_sample_size': evaluation_result.internal_consistency.accuracy.sample_size,
            
            # Ranking stability metrics
            'ranking_spearman_correlation': evaluation_result.internal_consistency.ranking_stability.spearman_correlation,
            'ranking_p_value': evaluation_result.internal_consistency.ranking_stability.p_value,
            'ranking_kendall_tau': evaluation_result.internal_consistency.ranking_stability.kendall_tau,
            'ranking_agreement_percentage': evaluation_result.internal_consistency.ranking_stability.ranking_agreement_percentage,
            'ranking_top_quartile_agreement': evaluation_result.internal_consistency.ranking_stability.top_quartile_agreement,
            
            # Discriminatory power metrics
            'discriminatory_coefficient_of_variation': evaluation_result.internal_consistency.discriminatory_power.coefficient_of_variation,
            'discriminatory_standard_deviation': evaluation_result.internal_consistency.discriminatory_power.standard_deviation,
            'discriminatory_range_ratio': evaluation_result.internal_consistency.discriminatory_power.range_ratio,
            'discriminatory_gini_coefficient': evaluation_result.internal_consistency.discriminatory_power.gini_coefficient,
            'discriminatory_p90_p10_spread': evaluation_result.internal_consistency.discriminatory_power.percentile_spread.get('p90_p10', 0),
            'discriminatory_p75_p25_spread': evaluation_result.internal_consistency.discriminatory_power.percentile_spread.get('p75_p25', 0),
            
            # Overall score
            'overall_score': evaluation_result.internal_consistency.overall_score,
            
            # Surface metadata
            'surface_grid_resolution': evaluation_result.surface_metadata.get('grid_resolution', 0),
            'surface_ground_truth_points': evaluation_result.surface_metadata.get('ground_truth_points', 0),
            'surface_simplified_points': evaluation_result.surface_metadata.get('simplified_points', 0)
        }
        
        df = pd.DataFrame([metrics_data])
        csv_path = self.output_directory / f"{export_prefix}_detailed_metrics.csv"
        df.to_csv(csv_path, index=False)
        
        self.logger.info(f"Exported detailed CSV: {csv_path}")
        return csv_path
    
    def _export_visualizations(self, evaluation_result, export_prefix: str) -> Dict[str, str]:
        """Export visualization plots for evaluation results"""
        
        viz_paths = {}
        
        # 1. Metrics overview plot
        overview_path = self._create_metrics_overview_plot(evaluation_result, export_prefix)
        viz_paths['metrics_overview'] = str(overview_path)
        
        # 2. Component scores radar chart
        radar_path = self._create_radar_chart(evaluation_result, export_prefix)
        viz_paths['radar_chart'] = str(radar_path)
        
        return viz_paths
    
    def _create_metrics_overview_plot(self, evaluation_result, export_prefix: str) -> Path:
        """Create comprehensive metrics overview plot"""
        
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle(f'Indicator Evaluation: {evaluation_result.indicator_name}\n'
                    f'{evaluation_result.municipality} - {evaluation_result.model_type}', 
                    fontsize=16, fontweight='bold')
        
        # Accuracy metrics
        ax1 = axes[0, 0]
        accuracy_metrics = ['MAE', 'RMSE', 'MAPE', 'R²']
        accuracy_values = [
            evaluation_result.internal_consistency.accuracy.mae,
            evaluation_result.internal_consistency.accuracy.rmse,
            evaluation_result.internal_consistency.accuracy.mape,
            evaluation_result.internal_consistency.accuracy.r_squared
        ]
        
        bars1 = ax1.bar(accuracy_metrics, accuracy_values, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
        ax1.set_title('Accuracy Metrics', fontweight='bold')
        ax1.set_ylabel('Value')
        
        # Add value labels on bars
        for bar, value in zip(bars1, accuracy_values):
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height + height*0.01,
                    f'{value:.4f}', ha='center', va='bottom')
        
        # Ranking stability metrics
        ax2 = axes[0, 1]
        ranking_metrics = ['Spearman ρ', 'Ranking Agr.', 'Top Q. Agr.']
        ranking_values = [
            evaluation_result.internal_consistency.ranking_stability.spearman_correlation,
            evaluation_result.internal_consistency.ranking_stability.ranking_agreement_percentage / 100,
            evaluation_result.internal_consistency.ranking_stability.top_quartile_agreement / 100
        ]
        
        bars2 = ax2.bar(ranking_metrics, ranking_values, color=['#F7DC6F', '#BB8FCE', '#85C1E9'])
        ax2.set_title('Ranking Stability Metrics', fontweight='bold')
        ax2.set_ylabel('Correlation / Agreement')
        ax2.set_ylim(0, 1)
        
        for bar, value in zip(bars2, ranking_values):
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2., height + 0.02,
                    f'{value:.3f}', ha='center', va='bottom')
        
        # Discriminatory power metrics
        ax3 = axes[1, 0]
        discrim_metrics = ['CV', 'Gini Coeff.', 'Range Ratio']
        discrim_values = [
            evaluation_result.internal_consistency.discriminatory_power.coefficient_of_variation,
            evaluation_result.internal_consistency.discriminatory_power.gini_coefficient,
            min(evaluation_result.internal_consistency.discriminatory_power.range_ratio, 5)  # Cap for visualization
        ]
        
        bars3 = ax3.bar(discrim_metrics, discrim_values, color=['#FFB6C1', '#DDA0DD', '#98FB98'])
        ax3.set_title('Discriminatory Power Metrics', fontweight='bold')
        ax3.set_ylabel('Value')
        
        for bar, value in zip(bars3, discrim_values):
            height = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width()/2., height + height*0.01,
                    f'{value:.3f}', ha='center', va='bottom')
        
        # Overall score gauge
        ax4 = axes[1, 1]
        overall_score = evaluation_result.internal_consistency.overall_score
        
        # Create a simple gauge-like visualization
        theta = np.linspace(0, np.pi, 100)
        r = np.ones_like(theta)
        
        ax4.plot(theta, r, 'k-', linewidth=3)
        ax4.fill_between(theta, 0, r, alpha=0.3, color='lightgray')
        
        # Score indicator
        score_angle = np.pi * (1 - overall_score)
        ax4.plot([score_angle, score_angle], [0, 1], 'r-', linewidth=4)
        ax4.plot(score_angle, 1, 'ro', markersize=10)
        
        ax4.set_xlim(0, np.pi)
        ax4.set_ylim(0, 1.2)
        ax4.set_title(f'Overall Score: {overall_score:.3f}', fontweight='bold')
        ax4.text(np.pi/2, 0.5, f'{overall_score:.3f}', ha='center', va='center', 
                fontsize=20, fontweight='bold')
        ax4.set_xticks([0, np.pi/2, np.pi])
        ax4.set_xticklabels(['1.0', '0.5', '0.0'])
        ax4.set_yticks([])
        ax4.set_aspect('equal')
        
        plt.tight_layout()
        
        plot_path = self.output_directory / f"{export_prefix}_metrics_overview.png"
        plt.savefig(plot_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        self.logger.info(f"Created metrics overview plot: {plot_path}")
        return plot_path
    
    def _create_radar_chart(self, evaluation_result, export_prefix: str) -> Path:
        """Create radar chart showing component scores"""
        
        # Normalize component scores to 0-1 scale
        accuracy_score = evaluation_result.internal_consistency.accuracy.r_squared
        ranking_score = (evaluation_result.internal_consistency.ranking_stability.spearman_correlation + 1) / 2
        
        # Discriminatory score (optimal CV around 0.5)
        cv = evaluation_result.internal_consistency.discriminatory_power.coefficient_of_variation
        discriminatory_score = max(0, 1 - abs(cv - 0.5) / 0.5)
        
        categories = ['Accuracy\n(R²)', 'Ranking Stability\n(Spearman ρ)', 'Discriminatory Power\n(CV-based)']
        values = [accuracy_score, ranking_score, discriminatory_score]
        
        # Create radar chart
        fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))
        
        # Calculate angles for each category
        angles = np.linspace(0, 2 * np.pi, len(categories), endpoint=False).tolist()
        values += values[:1]  # Complete the circle
        angles += angles[:1]
        
        # Plot
        ax.plot(angles, values, 'o-', linewidth=2, color='#FF6B6B')
        ax.fill(angles, values, alpha=0.25, color='#FF6B6B')
        
        # Customize
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(categories, fontsize=12)
        ax.set_ylim(0, 1)
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_yticklabels(['0.2', '0.4', '0.6', '0.8', '1.0'], fontsize=10)
        ax.grid(True)
        
        # Add title
        plt.title(f'Component Scores Radar Chart\n{evaluation_result.indicator_name} - {evaluation_result.municipality}',
                 size=16, fontweight='bold', pad=20)
        
        # Add score annotations
        for angle, value, category in zip(angles[:-1], values[:-1], categories):
            ax.text(angle, value + 0.1, f'{value:.3f}', 
                   horizontalalignment='center', fontweight='bold', fontsize=11)
        
        plot_path = self.output_directory / f"{export_prefix}_radar_chart.png"
        plt.savefig(plot_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        self.logger.info(f"Created radar chart: {plot_path}")
        return plot_path
    
    def _generate_quality_assessment(self, internal_result: InternalConsistencyResult) -> Dict[str, Any]:
        """Generate qualitative assessment of evaluation results"""
        
        assessment = {
            'overall_quality': self._assess_overall_quality(internal_result.overall_score),
            'accuracy_assessment': self._assess_accuracy(internal_result.accuracy),
            'ranking_assessment': self._assess_ranking_stability(internal_result.ranking_stability),
            'discriminatory_assessment': self._assess_discriminatory_power(internal_result.discriminatory_power),
            'recommendations': self._generate_recommendations(internal_result)
        }
        
        return assessment
    
    def _assess_overall_quality(self, overall_score: float) -> str:
        """Assess overall quality based on score"""
        if overall_score >= 0.8:
            return "Excellent - The simplified indicator maintains high fidelity to the ground truth"
        elif overall_score >= 0.6:
            return "Good - The simplified indicator is reliable for most applications"
        elif overall_score >= 0.4:
            return "Fair - The simplified indicator has moderate reliability"
        else:
            return "Poor - The simplified indicator may not be suitable for decision-making"
    
    def _assess_accuracy(self, accuracy_result) -> str:
        """Assess accuracy component"""
        r_squared = accuracy_result.r_squared
        if r_squared >= 0.8:
            return "High accuracy - Strong correlation with ground truth"
        elif r_squared >= 0.6:
            return "Moderate accuracy - Acceptable correlation"
        else:
            return "Low accuracy - Weak correlation with ground truth"
    
    def _assess_ranking_stability(self, ranking_result) -> str:
        """Assess ranking stability component"""
        spearman = ranking_result.spearman_correlation
        if spearman >= 0.8:
            return "Excellent ranking stability - Reliable for prioritization"
        elif spearman >= 0.6:
            return "Good ranking stability - Suitable for most ranking tasks"
        else:
            return "Poor ranking stability - May not preserve relative ordering"
    
    def _assess_discriminatory_power(self, discriminatory_result) -> str:
        """Assess discriminatory power component"""
        cv = discriminatory_result.coefficient_of_variation
        if 0.3 <= cv <= 0.7:
            return "Good discriminatory power - Effectively differentiates areas"
        elif 0.1 <= cv <= 1.0:
            return "Moderate discriminatory power - Some differentiation capability"
        else:
            return "Poor discriminatory power - Limited ability to differentiate areas"
    
    def _generate_recommendations(self, internal_result: InternalConsistencyResult) -> List[str]:
        """Generate actionable recommendations based on evaluation results"""
        recommendations = []
        
        # Accuracy recommendations
        if internal_result.accuracy.r_squared < 0.6:
            recommendations.append("Consider increasing node density or improving population model resolution")
        
        # Ranking recommendations
        if internal_result.ranking_stability.spearman_correlation < 0.6:
            recommendations.append("Review node placement strategy to better preserve spatial patterns")
        
        # Discriminatory power recommendations
        cv = internal_result.discriminatory_power.coefficient_of_variation
        if cv < 0.2:
            recommendations.append("Indicator may be too uniform - consider adjusting calculation parameters")
        elif cv > 1.0:
            recommendations.append("Indicator may be too variable - consider smoothing or outlier handling")
        
        # Overall recommendations
        if internal_result.overall_score < 0.5:
            recommendations.append("Consider alternative population modeling approach or indicator calculation method")
        
        if not recommendations:
            recommendations.append("Indicator evaluation shows good quality - suitable for intended applications")
        
        return recommendations
    
    def export_comparative_analysis(self,
                                  evaluation_results: List,  # List[IndicatorEvaluationResult]
                                  comparison_name: str = "comparative_analysis") -> Dict[str, str]:
        """
        Export comparative analysis across multiple evaluation results.
        
        Args:
            evaluation_results: List of evaluation results to compare
            comparison_name: Name for the comparison analysis
            
        Returns:
            Dictionary of exported file paths
        """
        if len(evaluation_results) < 2:
            raise ValueError("At least 2 evaluation results required for comparison")
        
        exported_files = {}
        
        # 1. Create comparison DataFrame
        comparison_df = self._create_comparison_dataframe(evaluation_results)
        
        # 2. Export comparison CSV
        csv_path = self.output_directory / f"{comparison_name}_comparison.csv"
        comparison_df.to_csv(csv_path, index=False)
        exported_files['comparison_csv'] = str(csv_path)
        
        # 3. Export comparison visualization
        viz_path = self._create_comparison_visualization(comparison_df, comparison_name)
        exported_files['comparison_plot'] = str(viz_path)
        
        # 4. Export comparison summary JSON
        summary_path = self._export_comparison_summary(evaluation_results, comparison_name)
        exported_files['comparison_summary'] = str(summary_path)
        
        self.logger.info(f"✅ Exported comparative analysis: {len(exported_files)} files")
        return exported_files
    
    def _create_comparison_dataframe(self, evaluation_results: List) -> pd.DataFrame:
        """Create DataFrame comparing multiple evaluation results"""
        
        comparison_data = []
        
        for result in evaluation_results:
            row = {
                'indicator_name': result.indicator_name,
                'municipality': result.municipality,
                'model_type': result.model_type,
                'overall_score': result.internal_consistency.overall_score,
                'accuracy_r_squared': result.internal_consistency.accuracy.r_squared,
                'accuracy_mae': result.internal_consistency.accuracy.mae,
                'accuracy_rmse': result.internal_consistency.accuracy.rmse,
                'ranking_spearman': result.internal_consistency.ranking_stability.spearman_correlation,
                'ranking_agreement': result.internal_consistency.ranking_stability.ranking_agreement_percentage,
                'discriminatory_cv': result.internal_consistency.discriminatory_power.coefficient_of_variation,
                'discriminatory_gini': result.internal_consistency.discriminatory_power.gini_coefficient,
                'processing_time': result.processing_time
            }
            comparison_data.append(row)
        
        return pd.DataFrame(comparison_data)
    
    def _create_comparison_visualization(self, comparison_df: pd.DataFrame, comparison_name: str) -> Path:
        """Create visualization comparing multiple evaluation results"""
        
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle(f'Indicator Evaluation Comparison: {comparison_name}', fontsize=16, fontweight='bold')
        
        # Overall scores comparison
        ax1 = axes[0, 0]
        bars = ax1.bar(range(len(comparison_df)), comparison_df['overall_score'], 
                      color=plt.cm.Set3(np.linspace(0, 1, len(comparison_df))))
        ax1.set_title('Overall Scores', fontweight='bold')
        ax1.set_ylabel('Score')
        ax1.set_xticks(range(len(comparison_df)))
        ax1.set_xticklabels([f"{row['model_type']}\n{row['municipality']}" 
                           for _, row in comparison_df.iterrows()], rotation=45)
        
        # Accuracy comparison
        ax2 = axes[0, 1]
        ax2.scatter(comparison_df['accuracy_mae'], comparison_df['accuracy_r_squared'], 
                   s=100, alpha=0.7, c=range(len(comparison_df)), cmap='viridis')
        ax2.set_xlabel('MAE')
        ax2.set_ylabel('R²')
        ax2.set_title('Accuracy: MAE vs R²', fontweight='bold')
        
        # Ranking stability
        ax3 = axes[1, 0]
        ax3.bar(range(len(comparison_df)), comparison_df['ranking_spearman'],
               color=plt.cm.Pastel1(np.linspace(0, 1, len(comparison_df))))
        ax3.set_title('Ranking Stability (Spearman ρ)', fontweight='bold')
        ax3.set_ylabel('Correlation')
        ax3.set_xticks(range(len(comparison_df)))
        ax3.set_xticklabels([f"{row['model_type']}" for _, row in comparison_df.iterrows()], rotation=45)
        
        # Processing time
        ax4 = axes[1, 1]
        ax4.bar(range(len(comparison_df)), comparison_df['processing_time'],
               color=plt.cm.Set2(np.linspace(0, 1, len(comparison_df))))
        ax4.set_title('Processing Time', fontweight='bold')
        ax4.set_ylabel('Time (seconds)')
        ax4.set_xticks(range(len(comparison_df)))
        ax4.set_xticklabels([f"{row['model_type']}" for _, row in comparison_df.iterrows()], rotation=45)
        
        plt.tight_layout()
        
        plot_path = self.output_directory / f"{comparison_name}_comparison_plot.png"
        plt.savefig(plot_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return plot_path
    
    def _export_comparison_summary(self, evaluation_results: List, comparison_name: str) -> Path:
        """Export JSON summary of comparative analysis"""
        
        # Calculate summary statistics
        overall_scores = [r.internal_consistency.overall_score for r in evaluation_results]
        accuracy_scores = [r.internal_consistency.accuracy.r_squared for r in evaluation_results]
        ranking_scores = [r.internal_consistency.ranking_stability.spearman_correlation for r in evaluation_results]
        
        summary = {
            'comparison_name': comparison_name,
            'evaluation_count': len(evaluation_results),
            'summary_statistics': {
                'overall_score': {
                    'mean': np.mean(overall_scores),
                    'std': np.std(overall_scores),
                    'min': np.min(overall_scores),
                    'max': np.max(overall_scores)
                },
                'accuracy_r_squared': {
                    'mean': np.mean(accuracy_scores),
                    'std': np.std(accuracy_scores),
                    'min': np.min(accuracy_scores),
                    'max': np.max(accuracy_scores)
                },
                'ranking_spearman': {
                    'mean': np.mean(ranking_scores),
                    'std': np.std(ranking_scores),
                    'min': np.min(ranking_scores),
                    'max': np.max(ranking_scores)
                }
            },
            'best_performing': {
                'overall': evaluation_results[np.argmax(overall_scores)].model_type,
                'accuracy': evaluation_results[np.argmax(accuracy_scores)].model_type,
                'ranking': evaluation_results[np.argmax(ranking_scores)].model_type
            },
            'evaluation_timestamp': pd.Timestamp.now().isoformat()
        }
        
        json_path = self.output_directory / f"{comparison_name}_summary.json"
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
        
        return json_path
