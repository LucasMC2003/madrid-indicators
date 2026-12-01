"""
Visualization Framework Module

Provides comprehensive visualization capabilities for the evaluation framework,
including 2D heatmaps, 3D surface plots, and comparative analysis visualizations.
"""

import logging
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import json
from datetime import datetime

from .surface_normalizer import NormalizationResult
from .metrics_calculator import MetricsResult

logger = logging.getLogger(__name__)


class EvaluationVisualizer:
    """
    Comprehensive visualization framework for model evaluation results.
    
    Provides methods for:
    - 3D surface visualization
    - 2D heatmap comparison
    - Difference analysis
    - Metrics visualization
    - Report generation
    """
    
    def __init__(self, output_directory: str = "."):
        """
        Initialize the visualization framework.
        
        Args:
            output_directory: Directory to save visualization outputs
        """
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def create_comprehensive_evaluation_report(self,
                                             ground_truth_surface: np.ndarray,
                                             ground_truth_transformed: np.ndarray,
                                             model_surfaces: Dict[str, np.ndarray],
                                             model_metrics: Dict[str, MetricsResult],
                                             normalization_results: Dict[str, NormalizationResult],
                                             bounds: Tuple[float, float, float, float],
                                             municipality_name: str = "Municipality") -> Dict[str, str]:
        """
        Create a comprehensive evaluation report with all visualizations.
        
        Args:
            ground_truth_surface: Original ground truth surface
            ground_truth_transformed: Transformed ground truth surface
            model_surfaces: Dictionary of model name -> normalized surface
            model_metrics: Dictionary of model name -> metrics results
            normalization_results: Dictionary of model name -> normalization results
            bounds: Spatial bounds (x_min, y_min, x_max, y_max)
            municipality_name: Name of the municipality being evaluated
            
        Returns:
            Dictionary with paths to generated files
        """
        self.logger.info("=== Creating Comprehensive Evaluation Report ===")
        
        output_files = {}
        
        # 1. Create 3D visualization
        viz_3d_path = self.create_3d_surface_visualization(
            ground_truth_surface=ground_truth_surface,
            ground_truth_transformed=ground_truth_transformed,
            model_surfaces=model_surfaces,
            bounds=bounds,
            municipality_name=municipality_name
        )
        output_files['3d_visualization'] = str(viz_3d_path)
        
        # 2. Create 2D comparison
        viz_2d_path = self.create_2d_comparison_visualization(
            ground_truth_transformed=ground_truth_transformed,
            model_surfaces=model_surfaces,
            municipality_name=municipality_name
        )
        output_files['2d_comparison'] = str(viz_2d_path)
        
        # 3. Create metrics visualization
        metrics_path = self.create_metrics_visualization(
            model_metrics=model_metrics,
            municipality_name=municipality_name
        )
        output_files['metrics_visualization'] = str(metrics_path)
        
        # 4. Create analysis summary
        summary_path = self.create_analysis_summary(
            model_metrics=model_metrics,
            normalization_results=normalization_results,
            municipality_name=municipality_name
        )
        output_files['analysis_summary'] = str(summary_path)
        
        self.logger.info(f"✅ Comprehensive report created with {len(output_files)} files")
        return output_files
    
    def create_3d_surface_visualization(self,
                                      ground_truth_surface: np.ndarray,
                                      ground_truth_transformed: np.ndarray,
                                      model_surfaces: Dict[str, np.ndarray],
                                      bounds: Tuple[float, float, float, float],
                                      municipality_name: str = "Municipality") -> Path:
        """
        Create 3D surface visualization comparing ground truth and models.
        
        Args:
            ground_truth_surface: Original ground truth surface (not used)
            ground_truth_transformed: Transformed ground truth surface (1-POI_normalized)
            model_surfaces: Dictionary of model surfaces
            bounds: Spatial bounds
            municipality_name: Municipality name
            
        Returns:
            Path to saved visualization
        """
        self.logger.info("Creating 3D surface visualization")
        
        # Show only 3 surfaces: Ground Truth + 2 models
        n_models = len(model_surfaces)
        n_cols = 3  # GT transformed + models
        n_rows = 1
        
        fig = plt.figure(figsize=(18, 6))  # 3 plots in a row
        
        # Create coordinate grid
        gt_shape = ground_truth_transformed.shape
        x_min, y_min, x_max, y_max = bounds
        x_coords = np.linspace(x_min, x_max, gt_shape[1])
        y_coords = np.linspace(y_min, y_max, gt_shape[0])
        X, Y = np.meshgrid(x_coords, y_coords)
        
        plot_idx = 1
        
        # Plot 1: Ground Truth (Accessibility - Final Model)
        ax1 = fig.add_subplot(n_rows, n_cols, plot_idx, projection='3d')
        # Invert Z-axis by flipping the surface data
        ground_truth_inverted = np.max(ground_truth_transformed) - ground_truth_transformed
        surf1 = ax1.plot_surface(X, Y, ground_truth_inverted, cmap='viridis', alpha=0.8)
        ax1.set_title('Ground Truth\n(1-POI_normalized)', fontsize=12, fontweight='bold')
        ax1.set_xlabel('X (UTM)')
        ax1.set_ylabel('Y (UTM)')
        ax1.set_zlabel('Accessibility [0,1]')
        fig.colorbar(surf1, ax=ax1, shrink=0.5)
        plot_idx += 1
        
        # Plot models (K-means and SCHAC2)
        for model_name, model_surface in model_surfaces.items():
            if plot_idx <= n_cols:
                ax = fig.add_subplot(n_rows, n_cols, plot_idx, projection='3d')
                surf = ax.plot_surface(X, Y, model_surface, cmap='plasma', alpha=0.8)
                ax.set_title(f'{model_name.upper()} Model\n(Normalized)', fontsize=12, fontweight='bold')
                ax.set_xlabel('X (UTM)')
                ax.set_ylabel('Y (UTM)')
                ax.set_zlabel('Density [0,1]')
                fig.colorbar(surf, ax=ax, shrink=0.5)
                plot_idx += 1
        
        plt.suptitle(f'{municipality_name} - 3D Surface Comparison', fontsize=16, fontweight='bold')
        plt.tight_layout()
        
        # Save visualization
        output_path = self.output_directory / f"{municipality_name.lower()}_3d_surfaces.png"
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return output_path
    
    def create_2d_comparison_visualization(self,
                                         ground_truth_transformed: np.ndarray,
                                         model_surfaces: Dict[str, np.ndarray],
                                         municipality_name: str = "Municipality") -> Path:
        """
        Create 2D heatmap comparison visualization.
        
        Args:
            ground_truth_transformed: Transformed ground truth surface
            model_surfaces: Dictionary of model surfaces
            municipality_name: Municipality name
            
        Returns:
            Path to saved visualization
        """
        self.logger.info("Creating 2D comparison visualization")
        
        n_models = len(model_surfaces)
        n_cols = 3
        n_rows = 2
        
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(18, 12))
        
        # Row 1: Original surfaces
        col_idx = 0
        
        # Ground Truth
        im1 = axes[0, col_idx].imshow(ground_truth_transformed, cmap='viridis', origin='lower', aspect='equal')
        axes[0, col_idx].set_title('Ground Truth\n(Accessibility)', fontsize=14, fontweight='bold')
        axes[0, col_idx].set_xlabel('Grid X')
        axes[0, col_idx].set_ylabel('Grid Y')
        plt.colorbar(im1, ax=axes[0, col_idx])
        col_idx += 1
        
        # Models
        model_names = list(model_surfaces.keys())
        for i, (model_name, model_surface) in enumerate(model_surfaces.items()):
            if col_idx < n_cols:
                im = axes[0, col_idx].imshow(model_surface, cmap='plasma', origin='lower', aspect='equal')
                axes[0, col_idx].set_title(f'{model_name.upper()} Model\n(Normalized)', fontsize=14, fontweight='bold')
                axes[0, col_idx].set_xlabel('Grid X')
                axes[0, col_idx].set_ylabel('Grid Y')
                plt.colorbar(im, ax=axes[0, col_idx])
                col_idx += 1
        
        # Row 2: Differences
        col_idx = 0
        
        # Model differences vs Ground Truth
        for model_name, model_surface in model_surfaces.items():
            if col_idx < n_cols:
                diff = np.abs(ground_truth_transformed - model_surface)
                im = axes[1, col_idx].imshow(diff, cmap='Reds', origin='lower', aspect='equal')
                axes[1, col_idx].set_title(f'{model_name.upper()} Difference\n|GT - {model_name.upper()}|', 
                                         fontsize=14, fontweight='bold')
                axes[1, col_idx].set_xlabel('Grid X')
                axes[1, col_idx].set_ylabel('Grid Y')
                plt.colorbar(im, ax=axes[1, col_idx])
                col_idx += 1
        
        # Model vs Model difference (if multiple models)
        if len(model_names) >= 2 and col_idx < n_cols:
            model1_surface = model_surfaces[model_names[0]]
            model2_surface = model_surfaces[model_names[1]]
            model_diff = np.abs(model1_surface - model2_surface)
            
            im = axes[1, col_idx].imshow(model_diff, cmap='RdYlBu', origin='lower', aspect='equal')
            axes[1, col_idx].set_title(f'Model Difference\n|{model_names[0].upper()} - {model_names[1].upper()}|', 
                                     fontsize=14, fontweight='bold')
            axes[1, col_idx].set_xlabel('Grid X')
            axes[1, col_idx].set_ylabel('Grid Y')
            plt.colorbar(im, ax=axes[1, col_idx])
        
        plt.suptitle(f'{municipality_name} - 2D Surface Comparison', fontsize=16, fontweight='bold')
        plt.tight_layout()
        
        # Save visualization
        output_path = self.output_directory / f"{municipality_name.lower()}_2d_comparison.png"
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return output_path
    
    def create_metrics_visualization(self,
                                   model_metrics: Dict[str, MetricsResult],
                                   municipality_name: str = "Municipality") -> Path:
        """
        Create metrics comparison visualization.
        
        Args:
            model_metrics: Dictionary of model metrics
            municipality_name: Municipality name
            
        Returns:
            Path to saved visualization
        """
        self.logger.info("Creating metrics visualization")
        
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        
        model_names = list(model_metrics.keys())
        metrics_data = {
            'MAE': [model_metrics[name].mae for name in model_names],
            'RMSE': [model_metrics[name].rmse for name in model_names],
            'SSIM': [model_metrics[name].ssim_score for name in model_names],
            'R²': [model_metrics[name].additional_metrics.get('r_squared', 0) for name in model_names]
        }
        
        # MAE comparison
        axes[0, 0].bar(model_names, metrics_data['MAE'], color=['skyblue', 'lightcoral'][:len(model_names)])
        axes[0, 0].set_title('Mean Absolute Error (MAE)', fontweight='bold')
        axes[0, 0].set_ylabel('MAE')
        axes[0, 0].tick_params(axis='x', rotation=45)
        
        # RMSE comparison
        axes[0, 1].bar(model_names, metrics_data['RMSE'], color=['lightgreen', 'orange'][:len(model_names)])
        axes[0, 1].set_title('Root Mean Square Error (RMSE)', fontweight='bold')
        axes[0, 1].set_ylabel('RMSE')
        axes[0, 1].tick_params(axis='x', rotation=45)
        
        # SSIM comparison
        axes[1, 0].bar(model_names, metrics_data['SSIM'], color=['gold', 'purple'][:len(model_names)])
        axes[1, 0].set_title('Structural Similarity Index (SSIM)', fontweight='bold')
        axes[1, 0].set_ylabel('SSIM')
        axes[1, 0].tick_params(axis='x', rotation=45)
        
        # R² comparison
        axes[1, 1].bar(model_names, metrics_data['R²'], color=['pink', 'brown'][:len(model_names)])
        axes[1, 1].set_title('Coefficient of Determination (R²)', fontweight='bold')
        axes[1, 1].set_ylabel('R²')
        axes[1, 1].tick_params(axis='x', rotation=45)
        
        plt.suptitle(f'{municipality_name} - Model Performance Metrics', fontsize=16, fontweight='bold')
        plt.tight_layout()
        
        # Save visualization
        output_path = self.output_directory / f"{municipality_name.lower()}_metrics_comparison.png"
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        return output_path
    
    def create_analysis_summary(self,
                              model_metrics: Dict[str, MetricsResult],
                              normalization_results: Dict[str, NormalizationResult],
                              municipality_name: str = "Municipality") -> Path:
        """
        Create comprehensive analysis summary in JSON format.
        
        Args:
            model_metrics: Dictionary of model metrics
            normalization_results: Dictionary of normalization results
            municipality_name: Municipality name
            
        Returns:
            Path to saved summary file
        """
        self.logger.info("Creating analysis summary")
        
        # Determine best model based on SSIM
        best_model = max(model_metrics.keys(), 
                        key=lambda k: model_metrics[k].ssim_score)
        
        summary = {
            "evaluation_summary": {
                "municipality": municipality_name,
                "evaluation_date": datetime.now().isoformat(),
                "normalization_method": "individual",
                "ground_truth_transformation": "accessibility = 1 - proximity",
                "best_performing_model": best_model
            },
            "model_performance": {},
            "normalization_analysis": {},
            "evaluation_framework": {
                "phases": [
                    "Phase 0: Data validation and preprocessing",
                    "Phase 1: Ground truth surface generation (proximity indicators)",
                    "Phase 2: Model surface generation (KDE-based)",
                    "Phase 3: Individual surface normalization",
                    "Phase 4: Metrics calculation and comparison"
                ],
                "metrics_used": ["MAE", "RMSE", "SSIM", "R²"],
                "visualization_types": ["3D surfaces", "2D heatmaps", "Difference maps", "Metrics comparison"]
            }
        }
        
        # Add model performance data
        for model_name, metrics in model_metrics.items():
            summary["model_performance"][model_name] = {
                "mae": float(metrics.mae),
                "rmse": float(metrics.rmse),
                "ssim": float(metrics.ssim_score),
                "r_squared": float(metrics.additional_metrics.get('r_squared', 0)),
                "correlation": float(metrics.additional_metrics.get('correlation', 0)),
                "processing_time": float(metrics.processing_time)
            }
        
        # Add normalization analysis
        for model_name, norm_result in normalization_results.items():
            summary["normalization_analysis"][model_name] = {
                "original_range": [
                    float(norm_result.normalization_stats['original_min']),
                    float(norm_result.normalization_stats['original_max'])
                ],
                "normalized_range": [
                    float(norm_result.normalization_stats['normalized_min']),
                    float(norm_result.normalization_stats['normalized_max'])
                ],
                "method": norm_result.normalization_stats['method']
            }
        
        # Save summary
        output_path = self.output_directory / f"{municipality_name.lower()}_evaluation_summary.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        return output_path


class VisualizationIntegrator:
    """
    Integrates visualization capabilities into the evaluation framework.
    """
    
    @staticmethod
    def integrate_with_evaluation_framework(evaluation_framework, 
                                          enable_visualizations: bool = True,
                                          output_directory: str = "."):
        """
        Integrate visualization capabilities with the evaluation framework.
        
        Args:
            evaluation_framework: The main evaluation framework instance
            enable_visualizations: Whether to enable automatic visualizations
            output_directory: Directory for visualization outputs
        """
        if enable_visualizations:
            visualizer = EvaluationVisualizer(output_directory)
            evaluation_framework.visualizer = visualizer
            
            # Add visualization methods to the framework
            evaluation_framework.create_visualizations = visualizer.create_comprehensive_evaluation_report
        
        return evaluation_framework
