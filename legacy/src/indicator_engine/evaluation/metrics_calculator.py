"""
Metrics Calculator Module - Phase 4

Implements quantitative comparison metrics (MAE, RMSE, SSIM) for evaluating
spatial pattern similarity between model surfaces and ground truth.
"""

import logging
import numpy as np
import warnings
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from skimage.metrics import structural_similarity as ssim
import warnings

from .surface_generator import SurfaceResult
from .surface_normalizer import NormalizationResult


@dataclass
class MetricsResult:
    """Results of metrics calculation"""
    mae: float
    rmse: float
    ssim_score: float
    ssim_components: Dict[str, float]
    pixel_count: int
    valid_pixel_count: int
    processing_time: float
    additional_metrics: Dict[str, float]


class MetricsCalculator:
    """
    Calculates comparison metrics between model surfaces and ground truth.
    
    Implements three core metrics:
    - MAE: Mean Absolute Error
    - RMSE: Root Mean Square Error  
    - SSIM: Structural Similarity Index
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def calculate_metrics(self, 
                         predicted_surface: np.ndarray,
                         ground_truth_surface: np.ndarray,
                         calculate_ssim: bool = True,
                         ssim_window_size: Optional[int] = None,
                         additional_metrics: bool = True) -> MetricsResult:
        """
        Calculate all comparison metrics between predicted and ground truth surfaces.
        
        Args:
            predicted_surface: Model-generated surface array
            ground_truth_surface: Ground truth reference surface array
            calculate_ssim: Whether to calculate SSIM (computationally expensive)
            ssim_window_size: Window size for SSIM calculation (auto if None)
            additional_metrics: Whether to calculate additional metrics
            
        Returns:
            MetricsResult with all calculated metrics
        """
        import time
        start_time = time.time()
        
        # Validate inputs
        if predicted_surface.shape != ground_truth_surface.shape:
            raise ValueError(
                f"Surface shape mismatch: predicted {predicted_surface.shape} "
                f"vs ground truth {ground_truth_surface.shape}"
            )
        
        # Find valid pixels (finite in both surfaces)
        valid_mask = (np.isfinite(predicted_surface) & 
                     np.isfinite(ground_truth_surface))
        
        if not np.any(valid_mask):
            raise ValueError("No valid pixels found for comparison")
        
        valid_predicted = predicted_surface[valid_mask]
        valid_ground_truth = ground_truth_surface[valid_mask]
        
        # Calculate basic error metrics
        mae = self._calculate_mae(valid_predicted, valid_ground_truth)
        rmse = self._calculate_rmse(valid_predicted, valid_ground_truth)
        
        # Calculate SSIM if requested
        ssim_score = 0.0
        ssim_components = {}
        
        if calculate_ssim:
            ssim_result = self._calculate_ssim(
                predicted_surface, ground_truth_surface, 
                window_size=ssim_window_size
            )
            ssim_score = ssim_result['ssim']
            ssim_components = ssim_result['components']
        
        # Calculate additional metrics if requested
        additional = {}
        if additional_metrics:
            additional = self._calculate_additional_metrics(
                valid_predicted, valid_ground_truth
            )
        
        processing_time = time.time() - start_time
        
        return MetricsResult(
            mae=mae,
            rmse=rmse,
            ssim_score=ssim_score,
            ssim_components=ssim_components,
            pixel_count=predicted_surface.size,
            valid_pixel_count=int(np.sum(valid_mask)),
            processing_time=processing_time,
            additional_metrics=additional
        )
    
    def calculate_batch_metrics(self,
                               model_surfaces: Dict[str, np.ndarray],
                               ground_truth_surface: np.ndarray,
                               calculate_ssim: bool = True) -> Dict[str, MetricsResult]:
        """
        Calculate metrics for multiple model surfaces against ground truth.
        
        Args:
            model_surfaces: Dictionary mapping model name to surface array
            ground_truth_surface: Ground truth reference surface
            calculate_ssim: Whether to calculate SSIM for all models
            
        Returns:
            Dictionary mapping model name to MetricsResult
        """
        results = {}
        
        self.logger.info(f"Calculating metrics for {len(model_surfaces)} models")
        
        for model_name, model_surface in model_surfaces.items():
            try:
                result = self.calculate_metrics(
                    predicted_surface=model_surface,
                    ground_truth_surface=ground_truth_surface,
                    calculate_ssim=calculate_ssim
                )
                results[model_name] = result
                
                self.logger.info(
                    f"{model_name}: MAE={result.mae:.6f}, "
                    f"RMSE={result.rmse:.6f}, SSIM={result.ssim_score:.4f}"
                )
                
            except Exception as e:
                self.logger.error(f"Failed to calculate metrics for {model_name}: {str(e)}")
                # Create empty result for failed calculations
                results[model_name] = {
                    'mae': float('inf'),
                    'rmse': float('inf'),
                    'ssim_score': 0.0,
                    'error': str(e)
                }
        
        # Create rankings if we have results
        rankings = self.rank_models(results) if results else []
        
        # Create summary report
        summary = {
            'total_models': len(results),
            'rankings': rankings,
            'best_model': rankings[0] if rankings else None,
            'evaluation_timestamp': datetime.now().isoformat(),
            'configuration': {
                'calculate_ssim': calculate_ssim,
                'ssim_window_size': None
            }
        }
        
        return {
            'model_metrics': results,
            'summary': summary,
            'processing_time': 0.0
        }
    
    def _calculate_mae(self, predicted: np.ndarray, ground_truth: np.ndarray) -> float:
        """
        Calculate Mean Absolute Error.
        
        MAE = (1/n) × Σ|predicted - actual|
        """
        return float(np.mean(np.abs(predicted - ground_truth)))
    
    def _calculate_rmse(self, predicted: np.ndarray, ground_truth: np.ndarray) -> float:
        """
        Calculate Root Mean Square Error.
        
        RMSE = √[(1/n) × Σ(predicted - actual)²]
        """
        mse = np.mean((predicted - ground_truth) ** 2)
        return float(np.sqrt(mse))
    
    def _calculate_ssim(self, 
                       predicted: np.ndarray, 
                       ground_truth: np.ndarray,
                       window_size: Optional[int] = None) -> Dict[str, Any]:
        """
        Calculate Structural Similarity Index.
        
        SSIM measures similarity in structure, luminance, and contrast.
        """
        
        # Handle NaN/Inf values by replacing with zeros
        pred_clean = np.where(np.isfinite(predicted), predicted, 0.0)
        gt_clean = np.where(np.isfinite(ground_truth), ground_truth, 0.0)
        
        # Determine appropriate window size
        if window_size is None:
            min_dim = min(pred_clean.shape)
            if min_dim >= 11:
                window_size = 11
            elif min_dim >= 7:
                window_size = 7
            else:
                window_size = min(min_dim, 3)
                if window_size < 3:
                    # Too small for SSIM, return default values
                    return {
                        'ssim': 0.0,
                        'components': {
                            'luminance': 0.0,
                            'contrast': 0.0,
                            'structure': 0.0
                        }
                    }
        
        # Ensure window size is odd and not larger than image dimensions
        window_size = min(window_size, min(pred_clean.shape))
        if window_size % 2 == 0:
            window_size -= 1
        window_size = max(window_size, 3)
        
        try:
            # Calculate SSIM with full output to get components
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                
                ssim_value, ssim_map = ssim(
                    gt_clean, pred_clean,
                    data_range=max(gt_clean.max() - gt_clean.min(), 
                                 pred_clean.max() - pred_clean.min()),
                    win_size=window_size,
                    full=True
                )
            
            # Calculate individual components manually for detailed analysis
            components = self._calculate_ssim_components(pred_clean, gt_clean, window_size)
            
            return {
                'ssim': float(ssim_value),
                'components': components
            }
            
        except Exception as e:
            self.logger.warning(f"SSIM calculation failed: {str(e)}")
            return {
                'ssim': 0.0,
                'components': {
                    'luminance': 0.0,
                    'contrast': 0.0,
                    'structure': 0.0
                }
            }
    
    def _calculate_ssim_components(self, 
                                  predicted: np.ndarray, 
                                  ground_truth: np.ndarray,
                                  window_size: int) -> Dict[str, float]:
        """Calculate individual SSIM components (luminance, contrast, structure)"""
        
        # Constants for SSIM calculation
        C1 = 0.01 ** 2
        C2 = 0.03 ** 2
        
        # Calculate local means
        from scipy.ndimage import uniform_filter
        
        mu1 = uniform_filter(predicted, size=window_size)
        mu2 = uniform_filter(ground_truth, size=window_size)
        
        # Calculate local variances and covariance
        mu1_sq = uniform_filter(predicted * predicted, size=window_size)
        mu2_sq = uniform_filter(ground_truth * ground_truth, size=window_size)
        mu1_mu2 = uniform_filter(predicted * ground_truth, size=window_size)
        
        sigma1_sq = mu1_sq - mu1 * mu1
        sigma2_sq = mu2_sq - mu2 * mu2
        sigma12 = mu1_mu2 - mu1 * mu2
        
        # Calculate SSIM components
        luminance = (2 * mu1 * mu2 + C1) / (mu1 * mu1 + mu2 * mu2 + C1)
        contrast = (2 * np.sqrt(np.maximum(0, sigma1_sq)) * np.sqrt(np.maximum(0, sigma2_sq)) + C2) / (sigma1_sq + sigma2_sq + C2)
        structure = (sigma12 + C2/2) / (np.sqrt(np.maximum(0, sigma1_sq)) * np.sqrt(np.maximum(0, sigma2_sq)) + C2/2)
        
        return {
            'luminance': float(np.mean(luminance)),
            'contrast': float(np.mean(contrast)),
            'structure': float(np.mean(structure))
        }
    
    def _calculate_additional_metrics(self, 
                                    predicted: np.ndarray, 
                                    ground_truth: np.ndarray) -> Dict[str, float]:
        """Calculate additional comparison metrics"""
        
        additional = {}
        
        # Correlation coefficient
        if len(predicted) > 1 and len(ground_truth) > 1:
            correlation_matrix = np.corrcoef(predicted, ground_truth)
            additional['correlation'] = float(correlation_matrix[0, 1]) if not np.isnan(correlation_matrix[0, 1]) else 0.0
        else:
            additional['correlation'] = 0.0
        
        # Mean Bias Error
        additional['mbe'] = float(np.mean(predicted - ground_truth))
        
        # Mean Absolute Percentage Error (handle division by zero)
        with np.errstate(divide='ignore', invalid='ignore'):
            mape_values = np.abs((ground_truth - predicted) / ground_truth)
            mape_values = mape_values[np.isfinite(mape_values)]
            additional['mape'] = float(np.mean(mape_values)) if len(mape_values) > 0 else float('inf')
        
        # Normalized RMSE
        gt_range = np.max(ground_truth) - np.min(ground_truth)
        if gt_range > 0:
            rmse = self._calculate_rmse(predicted, ground_truth)
            additional['nrmse'] = float(rmse / gt_range)
        else:
            additional['nrmse'] = 0.0
        
        # R-squared (coefficient of determination)
        ss_res = np.sum((ground_truth - predicted) ** 2)
        ss_tot = np.sum((ground_truth - np.mean(ground_truth)) ** 2)
        
        if ss_tot > 0:
            additional['r_squared'] = float(1 - (ss_res / ss_tot))
        else:
            additional['r_squared'] = 0.0
        
        # Index of Agreement (Willmott's d)
        numerator = np.sum((predicted - ground_truth) ** 2)
        denominator = np.sum((np.abs(predicted - np.mean(ground_truth)) + 
                            np.abs(ground_truth - np.mean(ground_truth))) ** 2)
        
        if denominator > 0:
            additional['index_of_agreement'] = float(1 - (numerator / denominator))
        else:
            additional['index_of_agreement'] = 1.0
        
        return additional
    
    def rank_models(self, metrics_results: Dict[str, MetricsResult],
                   ranking_weights: Optional[Dict[str, float]] = None) -> List[Tuple[str, float]]:
        """
        Rank models based on composite score from multiple metrics.
        
        Args:
            metrics_results: Dictionary mapping model name to MetricsResult
            ranking_weights: Optional weights for metrics (default: equal weights)
            
        Returns:
            List of (model_name, composite_score) tuples sorted by score (best first)
        """
        
        if not metrics_results:
            return []
        
        # Default weights (lower is better for MAE/RMSE, higher is better for SSIM)
        if ranking_weights is None:
            ranking_weights = {
                'mae': -0.3,      # Negative because lower is better
                'rmse': -0.3,     # Negative because lower is better
                'ssim': 0.4       # Positive because higher is better
            }
        
        model_scores = []
        
        # Normalize metrics across all models for fair comparison
        all_mae = []
        all_rmse = []
        all_ssim = []
        
        for r in metrics_results.values():
            if hasattr(r, 'mae'):
                all_mae.append(r.mae)
                all_rmse.append(r.rmse)
                all_ssim.append(r.ssim_score)
            elif isinstance(r, dict):
                all_mae.append(r.get('mae', float('inf')))
                all_rmse.append(r.get('rmse', float('inf')))
                all_ssim.append(r.get('ssim_score', 0.0))
            else:
                all_mae.append(float('inf'))
                all_rmse.append(float('inf'))
                all_ssim.append(0.0)
        
        mae_range = max(all_mae) - min(all_mae) if max(all_mae) > min(all_mae) else 1.0
        rmse_range = max(all_rmse) - min(all_rmse) if max(all_rmse) > min(all_rmse) else 1.0
        ssim_range = max(all_ssim) - min(all_ssim) if max(all_ssim) > min(all_ssim) else 1.0
        
        for model_name, result in metrics_results.items():
            # Normalize metrics to [0, 1] range
            if hasattr(result, 'mae'):
                mae_val = result.mae
                rmse_val = result.rmse
                ssim_val = result.ssim_score
            elif isinstance(result, dict):
                mae_val = result.get('mae', float('inf'))
                rmse_val = result.get('rmse', float('inf'))
                ssim_val = result.get('ssim_score', 0.0)
            else:
                mae_val = float('inf')
                rmse_val = float('inf')
                ssim_val = 0.0
            
            normalized_mae = (mae_val - min(all_mae)) / mae_range
            normalized_rmse = (rmse_val - min(all_rmse)) / rmse_range
            normalized_ssim = (ssim_val - min(all_ssim)) / ssim_range
            
            # Calculate composite score
            composite_score = (
                ranking_weights.get('mae', 0) * normalized_mae +
                ranking_weights.get('rmse', 0) * normalized_rmse +
                ranking_weights.get('ssim', 0) * normalized_ssim
            )
            
            model_scores.append((model_name, composite_score))
        
        # Sort by composite score (descending - higher is better)
        model_scores.sort(key=lambda x: x[1], reverse=True)
        
        return model_scores
    
    def generate_comparison_report(self, 
                                 metrics_results: Dict[str, MetricsResult],
                                 model_metadata: Optional[Dict[str, Dict]] = None) -> Dict[str, Any]:
        """
        Generate comprehensive comparison report.
        
        Args:
            metrics_results: Dictionary mapping model name to MetricsResult
            model_metadata: Optional metadata about each model
            
        Returns:
            Dictionary with comprehensive comparison report
        """
        
        if not metrics_results:
            return {'error': 'No metrics results provided'}
        
        # Calculate rankings
        rankings = self.rank_models(metrics_results)
        
        # Prepare summary statistics
        all_mae = []
        all_rmse = []
        all_ssim = []
        
        for r in metrics_results.values():
            if hasattr(r, 'mae'):
                all_mae.append(r.mae)
                all_rmse.append(r.rmse)
                all_ssim.append(r.ssim_score)
            elif isinstance(r, dict):
                all_mae.append(r.get('mae', float('inf')))
                all_rmse.append(r.get('rmse', float('inf')))
                all_ssim.append(r.get('ssim_score', 0.0))
        
        summary_stats = {
            'mae': {
                'min': float(np.min(all_mae)),
                'max': float(np.max(all_mae)),
                'mean': float(np.mean(all_mae)),
                'std': float(np.std(all_mae))
            },
            'rmse': {
                'min': float(np.min(all_rmse)),
                'max': float(np.max(all_rmse)),
                'mean': float(np.mean(all_rmse)),
                'std': float(np.std(all_rmse))
            },
            'ssim': {
                'min': float(np.min(all_ssim)),
                'max': float(np.max(all_ssim)),
                'mean': float(np.mean(all_ssim)),
                'std': float(np.std(all_ssim))
            }
        }
        
        # Prepare detailed results
        detailed_results = {}
        for model_name, result in metrics_results.items():
            if hasattr(result, 'mae'):
                detailed_results[model_name] = {
                    'mae': result.mae,
                    'rmse': result.rmse,
                    'ssim': result.ssim_score,
                    'ssim_components': result.ssim_components,
                    'pixel_count': result.pixel_count,
                    'valid_pixel_count': result.valid_pixel_count,
                    'valid_pixel_ratio': result.valid_pixel_count / result.pixel_count,
                    'processing_time': result.processing_time,
                    'additional_metrics': result.additional_metrics
                }
            elif isinstance(result, dict):
                detailed_results[model_name] = {
                    'mae': result.get('mae', float('inf')),
                    'rmse': result.get('rmse', float('inf')),
                    'ssim': result.get('ssim_score', 0.0),
                    'error': result.get('error', 'Unknown error'),
                    'pixel_count': 0,
                    'valid_pixel_count': 0,
                    'valid_pixel_ratio': 0.0,
                    'processing_time': 0.0,
                    'additional_metrics': {}
                }
            
            # Add metadata if available
            if model_metadata and model_name in model_metadata:
                detailed_results[model_name]['metadata'] = model_metadata[model_name]
        
        # Generate recommendations
        best_model = rankings[0][0] if rankings else None
        recommendations = []
        
        if best_model:
            best_result = metrics_results[best_model]
            recommendations.append(f"Best overall model: {best_model}")
            
            # Specific metric recommendations
            valid_results = [(k, v) for k, v in metrics_results.items() if hasattr(v, 'mae')]
            
            if valid_results:
                best_mae_model = min(valid_results, key=lambda x: x[1].mae)[0]
                best_rmse_model = min(valid_results, key=lambda x: x[1].rmse)[0]
                best_ssim_model = max(valid_results, key=lambda x: x[1].ssim_score)[0]
            else:
                best_mae_model = best_rmse_model = best_ssim_model = best_model
            
            if best_mae_model != best_model:
                recommendations.append(f"Best MAE: {best_mae_model}")
            if best_rmse_model != best_model:
                recommendations.append(f"Best RMSE: {best_rmse_model}")
            if best_ssim_model != best_model:
                recommendations.append(f"Best SSIM: {best_ssim_model}")
        
        report = {
            'summary': {
                'model_count': len(metrics_results),
                'best_model': best_model,
                'rankings': rankings,
                'summary_statistics': summary_stats
            },
            'detailed_results': detailed_results,
            'recommendations': recommendations,
            'generation_time': np.sum([r.processing_time if hasattr(r, 'processing_time') else 0.0 for r in metrics_results.values()])
        }
        
        return report
