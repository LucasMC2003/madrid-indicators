"""
Internal Statistical Consistency Evaluation (Axis 1)

This module implements the first axis of the indicators evaluation framework, focusing on
the internal statistical consistency of indicators. It assesses accuracy, ranking stability,
and discriminatory power when indicators are calculated using simplified node-based models
compared to high-resolution dasymetric surfaces.

The evaluation answers: "How much information and precision is lost when using a simplified
population model instead of the maximum-resolution dasymetric map?"
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from scipy.stats import spearmanr
from sklearn.metrics import mean_absolute_error, mean_squared_error
import logging
from pathlib import Path


@dataclass
class AccuracyTestResult:
    """Results from accuracy testing (MAE, RMSE)"""
    mae: float
    rmse: float
    mape: float  # Mean Absolute Percentage Error
    r_squared: float
    sample_size: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'mae': self.mae,
            'rmse': self.rmse,
            'mape': self.mape,
            'r_squared': self.r_squared,
            'sample_size': self.sample_size
        }


@dataclass
class RankingStabilityResult:
    """Results from ranking stability testing (Spearman correlation)"""
    spearman_correlation: float
    p_value: float
    kendall_tau: Optional[float]
    ranking_agreement_percentage: float
    top_quartile_agreement: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'spearman_correlation': self.spearman_correlation,
            'p_value': self.p_value,
            'kendall_tau': self.kendall_tau,
            'ranking_agreement_percentage': self.ranking_agreement_percentage,
            'top_quartile_agreement': self.top_quartile_agreement
        }


@dataclass
class DiscriminatoryPowerResult:
    """Results from discriminatory power testing (distribution analysis)"""
    coefficient_of_variation: float
    standard_deviation: float
    range_ratio: float  # (max - min) / mean
    percentile_spread: Dict[str, float]  # P90-P10, P75-P25
    gini_coefficient: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'coefficient_of_variation': self.coefficient_of_variation,
            'standard_deviation': self.standard_deviation,
            'range_ratio': self.range_ratio,
            'percentile_spread': self.percentile_spread,
            'gini_coefficient': self.gini_coefficient
        }


@dataclass
class InternalConsistencyResult:
    """Complete internal consistency evaluation results"""
    accuracy: AccuracyTestResult
    ranking_stability: RankingStabilityResult
    discriminatory_power: DiscriminatoryPowerResult
    overall_score: float
    evaluation_metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'accuracy': self.accuracy.to_dict(),
            'ranking_stability': self.ranking_stability.to_dict(),
            'discriminatory_power': self.discriminatory_power.to_dict(),
            'overall_score': self.overall_score,
            'evaluation_metadata': self.evaluation_metadata
        }


class AccuracyTest:
    """
    Accuracy Test: Measures the average magnitude error of the simplified indicator
    compared to the high-fidelity version using MAE, RMSE, MAPE, and R².
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def evaluate(self, 
                ground_truth: np.ndarray, 
                simplified: np.ndarray,
                weights: Optional[np.ndarray] = None) -> AccuracyTestResult:
        """
        Evaluate accuracy between ground truth and simplified indicator values.
        
        Args:
            ground_truth: High-resolution indicator values (from dasymetric surface)
            simplified: Simplified indicator values (from node-based model)
            weights: Optional weights for weighted metrics (e.g., population weights)
            
        Returns:
            AccuracyTestResult with comprehensive accuracy metrics
        """
        self.logger.info("Running accuracy test (MAE, RMSE, MAPE, R²)...")
        
        # Ensure arrays are the same length
        if len(ground_truth) != len(simplified):
            raise ValueError(f"Array length mismatch: {len(ground_truth)} vs {len(simplified)}")
        
        # Remove NaN values
        valid_mask = ~(np.isnan(ground_truth) | np.isnan(simplified))
        gt_clean = ground_truth[valid_mask]
        simp_clean = simplified[valid_mask]
        
        if weights is not None:
            weights_clean = weights[valid_mask]
        else:
            weights_clean = None
        
        # Calculate metrics
        mae = mean_absolute_error(gt_clean, simp_clean, sample_weight=weights_clean)
        rmse = np.sqrt(mean_squared_error(gt_clean, simp_clean, sample_weight=weights_clean))
        
        # Mean Absolute Percentage Error (handle division by zero)
        mape = self._calculate_mape(gt_clean, simp_clean, weights_clean)
        
        # R-squared
        r_squared = self._calculate_r_squared(gt_clean, simp_clean, weights_clean)
        
        result = AccuracyTestResult(
            mae=mae,
            rmse=rmse,
            mape=mape,
            r_squared=r_squared,
            sample_size=len(gt_clean)
        )
        
        self.logger.info(f"✅ Accuracy test completed: MAE={mae:.6f}, RMSE={rmse:.6f}, R²={r_squared:.4f}")
        return result
    
    def _calculate_mape(self, ground_truth: np.ndarray, simplified: np.ndarray, 
                       weights: Optional[np.ndarray] = None) -> float:
        """Calculate Mean Absolute Percentage Error with zero-division handling"""
        # Avoid division by zero
        non_zero_mask = ground_truth != 0
        if np.sum(non_zero_mask) == 0:
            return np.inf
        
        gt_nz = ground_truth[non_zero_mask]
        simp_nz = simplified[non_zero_mask]
        
        ape = np.abs((gt_nz - simp_nz) / gt_nz) * 100
        
        if weights is not None:
            weights_nz = weights[non_zero_mask]
            return np.average(ape, weights=weights_nz)
        else:
            return np.mean(ape)
    
    def _calculate_r_squared(self, ground_truth: np.ndarray, simplified: np.ndarray,
                           weights: Optional[np.ndarray] = None) -> float:
        """Calculate R-squared coefficient of determination"""
        if weights is not None:
            # Weighted R-squared
            mean_gt = np.average(ground_truth, weights=weights)
            ss_tot = np.sum(weights * (ground_truth - mean_gt) ** 2)
            ss_res = np.sum(weights * (ground_truth - simplified) ** 2)
        else:
            # Standard R-squared
            mean_gt = np.mean(ground_truth)
            ss_tot = np.sum((ground_truth - mean_gt) ** 2)
            ss_res = np.sum((ground_truth - simplified) ** 2)
        
        if ss_tot == 0:
            return 1.0 if ss_res == 0 else 0.0
        
        return 1 - (ss_res / ss_tot)


class RankingStabilityTest:
    """
    Ranking Stability Test: Measures whether the simplified indicator correctly orders
    areas from best to worst using Spearman's rank correlation and other ranking metrics.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def evaluate(self, 
                ground_truth: np.ndarray, 
                simplified: np.ndarray,
                area_ids: Optional[List[str]] = None) -> RankingStabilityResult:
        """
        Evaluate ranking stability between ground truth and simplified indicators.
        
        Args:
            ground_truth: High-resolution indicator values
            simplified: Simplified indicator values
            area_ids: Optional area identifiers for detailed analysis
            
        Returns:
            RankingStabilityResult with ranking stability metrics
        """
        self.logger.info("Running ranking stability test (Spearman correlation)...")
        
        # Remove NaN values
        valid_mask = ~(np.isnan(ground_truth) | np.isnan(simplified))
        gt_clean = ground_truth[valid_mask]
        simp_clean = simplified[valid_mask]
        
        if len(gt_clean) < 3:
            raise ValueError("Insufficient data points for ranking analysis")
        
        # Spearman correlation
        spearman_corr, p_value = spearmanr(gt_clean, simp_clean)
        
        # Kendall's tau (alternative rank correlation)
        try:
            from scipy.stats import kendalltau
            kendall_tau, _ = kendalltau(gt_clean, simp_clean)
        except ImportError:
            kendall_tau = None
        
        # Ranking agreement percentage
        ranking_agreement = self._calculate_ranking_agreement(gt_clean, simp_clean)
        
        # Top quartile agreement
        top_quartile_agreement = self._calculate_top_quartile_agreement(gt_clean, simp_clean)
        
        result = RankingStabilityResult(
            spearman_correlation=spearman_corr,
            p_value=p_value,
            kendall_tau=kendall_tau,
            ranking_agreement_percentage=ranking_agreement,
            top_quartile_agreement=top_quartile_agreement
        )
        
        self.logger.info(f"✅ Ranking stability test completed: Spearman ρ={spearman_corr:.4f}, p={p_value:.4f}")
        return result
    
    def _calculate_ranking_agreement(self, ground_truth: np.ndarray, simplified: np.ndarray) -> float:
        """Calculate percentage of pairwise ranking agreements"""
        n = len(ground_truth)
        agreements = 0
        total_pairs = 0
        
        for i in range(n):
            for j in range(i + 1, n):
                # Check if both rankings agree on the relative order
                gt_order = ground_truth[i] > ground_truth[j]
                simp_order = simplified[i] > simplified[j]
                
                if gt_order == simp_order:
                    agreements += 1
                total_pairs += 1
        
        return (agreements / total_pairs) * 100 if total_pairs > 0 else 0.0
    
    def _calculate_top_quartile_agreement(self, ground_truth: np.ndarray, simplified: np.ndarray) -> float:
        """Calculate agreement in top quartile identification"""
        n = len(ground_truth)
        top_n = max(1, n // 4)  # Top 25%
        
        # Get top quartile indices for both rankings
        gt_top_indices = set(np.argsort(ground_truth)[-top_n:])
        simp_top_indices = set(np.argsort(simplified)[-top_n:])
        
        # Calculate overlap
        overlap = len(gt_top_indices.intersection(simp_top_indices))
        return (overlap / top_n) * 100


class DiscriminatoryPowerTest:
    """
    Discriminatory Power Test: Measures whether the indicator effectively differentiates
    between zones through distribution analysis (CV, range, Gini coefficient).
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def evaluate(self, indicator_values: np.ndarray) -> DiscriminatoryPowerResult:
        """
        Evaluate discriminatory power of indicator values.
        
        Args:
            indicator_values: Indicator values to analyze
            
        Returns:
            DiscriminatoryPowerResult with distribution analysis metrics
        """
        self.logger.info("Running discriminatory power test (distribution analysis)...")
        
        # Remove NaN values
        values_clean = indicator_values[~np.isnan(indicator_values)]
        
        if len(values_clean) == 0:
            raise ValueError("No valid indicator values for analysis")
        
        # Basic statistics
        mean_val = np.mean(values_clean)
        std_val = np.std(values_clean)
        
        # Coefficient of variation
        cv = std_val / mean_val if mean_val != 0 else np.inf
        
        # Range ratio
        min_val, max_val = np.min(values_clean), np.max(values_clean)
        range_ratio = (max_val - min_val) / mean_val if mean_val != 0 else np.inf
        
        # Percentile spreads
        percentiles = np.percentile(values_clean, [10, 25, 75, 90])
        percentile_spread = {
            'p90_p10': percentiles[3] - percentiles[0],
            'p75_p25': percentiles[2] - percentiles[1],
            'iqr': percentiles[2] - percentiles[1]  # Interquartile range
        }
        
        # Gini coefficient
        gini_coeff = self._calculate_gini_coefficient(values_clean)
        
        result = DiscriminatoryPowerResult(
            coefficient_of_variation=cv,
            standard_deviation=std_val,
            range_ratio=range_ratio,
            percentile_spread=percentile_spread,
            gini_coefficient=gini_coeff
        )
        
        self.logger.info(f"✅ Discriminatory power test completed: CV={cv:.4f}, Gini={gini_coeff:.4f}")
        return result
    
    def _calculate_gini_coefficient(self, values: np.ndarray) -> float:
        """Calculate Gini coefficient for inequality measurement"""
        # Sort values
        sorted_values = np.sort(values)
        n = len(sorted_values)
        
        # Calculate Gini coefficient
        cumsum = np.cumsum(sorted_values)
        return (2 * np.sum((np.arange(1, n + 1) * sorted_values))) / (n * cumsum[-1]) - (n + 1) / n


class InternalConsistencyEvaluator:
    """
    Main evaluator for internal statistical consistency (Axis 1).
    Coordinates all three test types and produces a comprehensive evaluation.
    """
    
    def __init__(self, 
                 accuracy_weight: float = 0.4,
                 ranking_weight: float = 0.4,
                 discriminatory_weight: float = 0.2):
        """
        Initialize evaluator with component weights.
        
        Args:
            accuracy_weight: Weight for accuracy test in overall score
            ranking_weight: Weight for ranking stability test in overall score
            discriminatory_weight: Weight for discriminatory power test in overall score
        """
        self.accuracy_weight = accuracy_weight
        self.ranking_weight = ranking_weight
        self.discriminatory_weight = discriminatory_weight
        
        # Normalize weights
        total_weight = accuracy_weight + ranking_weight + discriminatory_weight
        self.accuracy_weight /= total_weight
        self.ranking_weight /= total_weight
        self.discriminatory_weight /= total_weight
        
        self.accuracy_test = AccuracyTest()
        self.ranking_test = RankingStabilityTest()
        self.discriminatory_test = DiscriminatoryPowerTest()
        
        self.logger = logging.getLogger(__name__)
    
    def evaluate_complete(self,
                         ground_truth_indicator: np.ndarray,
                         simplified_indicator: np.ndarray,
                         weights: Optional[np.ndarray] = None,
                         area_ids: Optional[List[str]] = None,
                         metadata: Optional[Dict[str, Any]] = None) -> InternalConsistencyResult:
        """
        Run complete internal consistency evaluation.
        
        Args:
            ground_truth_indicator: High-resolution indicator values (dasymetric-based)
            simplified_indicator: Simplified indicator values (node-based)
            weights: Optional weights for weighted metrics
            area_ids: Optional area identifiers
            metadata: Optional evaluation metadata
            
        Returns:
            InternalConsistencyResult with complete evaluation
        """
        self.logger.info("=== Starting Internal Statistical Consistency Evaluation ===")
        
        # Run individual tests
        accuracy_result = self.accuracy_test.evaluate(
            ground_truth_indicator, simplified_indicator, weights
        )
        
        ranking_result = self.ranking_test.evaluate(
            ground_truth_indicator, simplified_indicator, area_ids
        )
        
        discriminatory_result = self.discriminatory_test.evaluate(simplified_indicator)
        
        # Calculate overall score
        overall_score = self._calculate_overall_score(
            accuracy_result, ranking_result, discriminatory_result
        )
        
        # Prepare metadata
        eval_metadata = {
            'component_weights': {
                'accuracy': self.accuracy_weight,
                'ranking': self.ranking_weight,
                'discriminatory': self.discriminatory_weight
            },
            'evaluation_timestamp': pd.Timestamp.now().isoformat(),
            **(metadata or {})
        }
        
        result = InternalConsistencyResult(
            accuracy=accuracy_result,
            ranking_stability=ranking_result,
            discriminatory_power=discriminatory_result,
            overall_score=overall_score,
            evaluation_metadata=eval_metadata
        )
        
        self.logger.info(f"✅ Internal consistency evaluation completed: Overall score={overall_score:.4f}")
        return result
    
    def _calculate_overall_score(self,
                               accuracy: AccuracyTestResult,
                               ranking: RankingStabilityResult,
                               discriminatory: DiscriminatoryPowerResult) -> float:
        """Calculate weighted overall score from individual test results"""
        
        # Normalize accuracy score (higher R² is better, lower RMSE is better)
        accuracy_score = accuracy.r_squared * 0.7 + (1 - min(1.0, accuracy.rmse)) * 0.3
        
        # Normalize ranking score (higher correlation is better)
        ranking_score = (ranking.spearman_correlation + 1) / 2  # Convert from [-1,1] to [0,1]
        
        # Normalize discriminatory score (moderate CV is good, too high or low is bad)
        # Optimal CV around 0.3-0.7 for good discrimination
        optimal_cv = 0.5
        cv_penalty = abs(discriminatory.coefficient_of_variation - optimal_cv) / optimal_cv
        discriminatory_score = max(0, 1 - cv_penalty)
        
        # Calculate weighted overall score
        overall_score = (
            self.accuracy_weight * accuracy_score +
            self.ranking_weight * ranking_score +
            self.discriminatory_weight * discriminatory_score
        )
        
        return overall_score
