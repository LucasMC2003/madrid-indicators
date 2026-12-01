"""
Two-Step Floating Catchment Area (2SFCA) Model

Implements the classic 2SFCA method for measuring spatial accessibility to healthcare services.
Based on Luo and Wang (2003) formulation with provider-to-population ratios and accessibility scores.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import time

from .data_loader import HealthcareFacility
from .cost_matrix import CostMatrixResult

logger = logging.getLogger(__name__)


@dataclass
class AccessibilityResult:
    """Results of 2SFCA accessibility analysis."""
    demand_accessibility: Dict[str, float]  # demand_id -> accessibility score
    supply_ratios: Dict[str, float]  # supply_id -> provider-to-population ratio
    catchment_threshold: float
    total_demand_points: int
    total_supply_points: int
    processing_time: float
    method_parameters: Dict[str, any]


class TwoStepFCA:
    """
    Two-Step Floating Catchment Area (2SFCA) accessibility model.
    
    Mathematical formulation:
    
    Step 1 - Provider-to-Population Ratio:
    R_j = S_j / Σ(P_k) for all k where d_kj ≤ d_0
    
    Step 2 - Accessibility Score:
    A_i = Σ(R_j) for all j where d_ij ≤ d_0
    
    Where:
    - R_j: Provider-to-population ratio for supply point j
    - S_j: Capacity of supply point j
    - P_k: Population of demand point k
    - A_i: Accessibility score for demand point i
    - d_ij: Distance between demand point i and supply point j
    - d_0: Catchment threshold distance
    """
    
    def __init__(self, catchment_threshold: float = 5000.0):
        """
        Initialize 2SFCA model.
        
        Args:
            catchment_threshold: Maximum distance for catchment area (meters)
        """
        self.catchment_threshold = catchment_threshold
        self.logger = logging.getLogger(__name__)
    
    def calculate_provider_to_population_ratios(self,
                                               supply_facilities: List[HealthcareFacility],
                                               demand_data: pd.DataFrame,
                                               cost_matrix: CostMatrixResult,
                                               population_col: str = "population") -> Dict[str, float]:
        """
        Step 1: Calculate provider-to-population ratio for each supply point.
        
        Mathematical formulation:
        R_j = S_j / Σ(P_k) for all k where d_kj ≤ d_0
        
        Args:
            supply_facilities: List of healthcare facilities
            demand_data: DataFrame with demand points and population
            cost_matrix: Cost matrix between demand and supply points
            population_col: Column name for population data
            
        Returns:
            Dictionary mapping supply_id to provider-to-population ratio
        """
        self.logger.info("Step 1: Calculating provider-to-population ratios...")
        
        supply_ratios = {}
        
        # Create mapping from supply_id to facility
        supply_mapping = {facility.facility_id: facility for facility in supply_facilities}
        
        # Create mapping from demand_id to population
        if isinstance(demand_data, pd.DataFrame):
            demand_population = dict(zip(
                demand_data.index.astype(str) if 'node_id' not in demand_data.columns 
                else demand_data['node_id'].astype(str),
                demand_data[population_col]
            ))
        else:
            raise ValueError("demand_data must be a pandas DataFrame")
        
        # For each supply point j
        for j, supply_id in enumerate(cost_matrix.supply_ids):
            if supply_id not in supply_mapping:
                self.logger.warning(f"Supply facility {supply_id} not found in facilities list")
                continue
            
            facility = supply_mapping[supply_id]
            supply_capacity = facility.capacity  # S_j
            
            # Find all demand points k within catchment threshold
            total_catchment_population = 0.0
            catchment_count = 0
            
            for i, demand_id in enumerate(cost_matrix.demand_ids):
                distance = cost_matrix.cost_matrix[i, j]  # d_kj
                
                if distance <= self.catchment_threshold:
                    # Demand point k is within catchment of supply point j
                    if demand_id in demand_population:
                        population = demand_population[demand_id]  # P_k
                        total_catchment_population += population
                        catchment_count += 1
            
            # Calculate provider-to-population ratio: R_j = S_j / Σ(P_k)
            if total_catchment_population > 0:
                ratio = supply_capacity / total_catchment_population
            else:
                ratio = 0.0  # No population in catchment
            
            supply_ratios[supply_id] = ratio
            
            self.logger.debug(f"Supply {supply_id}: capacity={supply_capacity}, "
                            f"catchment_pop={total_catchment_population}, "
                            f"ratio={ratio:.6f}, catchment_points={catchment_count}")
        
        self.logger.info(f"✅ Calculated ratios for {len(supply_ratios)} supply points")
        return supply_ratios
    
    def calculate_accessibility_scores(self,
                                     supply_ratios: Dict[str, float],
                                     cost_matrix: CostMatrixResult) -> Dict[str, float]:
        """
        Step 2: Calculate accessibility score for each demand point.
        
        Mathematical formulation:
        A_i = Σ(R_j) for all j where d_ij ≤ d_0
        
        Args:
            supply_ratios: Provider-to-population ratios from Step 1
            cost_matrix: Cost matrix between demand and supply points
            
        Returns:
            Dictionary mapping demand_id to accessibility score
        """
        self.logger.info("Step 2: Calculating accessibility scores...")
        
        demand_accessibility = {}
        
        # For each demand point i
        for i, demand_id in enumerate(cost_matrix.demand_ids):
            accessibility_score = 0.0
            accessible_facilities = 0
            
            # Find all supply points j within catchment threshold
            for j, supply_id in enumerate(cost_matrix.supply_ids):
                distance = cost_matrix.cost_matrix[i, j]  # d_ij
                
                if distance <= self.catchment_threshold:
                    # Supply point j is accessible from demand point i
                    if supply_id in supply_ratios:
                        ratio = supply_ratios[supply_id]  # R_j
                        accessibility_score += ratio
                        accessible_facilities += 1
            
            demand_accessibility[demand_id] = accessibility_score
            
            self.logger.debug(f"Demand {demand_id}: accessibility={accessibility_score:.6f}, "
                            f"accessible_facilities={accessible_facilities}")
        
        self.logger.info(f"✅ Calculated accessibility for {len(demand_accessibility)} demand points")
        return demand_accessibility
    
    def run_2sfca_analysis(self,
                          supply_facilities: List[HealthcareFacility],
                          demand_data: pd.DataFrame,
                          cost_matrix: CostMatrixResult,
                          population_col: str = "population") -> AccessibilityResult:
        """
        Run complete 2SFCA analysis.
        
        Args:
            supply_facilities: List of healthcare facilities
            demand_data: DataFrame with demand points and population
            cost_matrix: Cost matrix between demand and supply points
            population_col: Column name for population data
            
        Returns:
            AccessibilityResult with complete analysis results
        """
        start_time = time.time()
        
        self.logger.info("=== Starting 2SFCA Analysis ===")
        self.logger.info(f"Catchment threshold: {self.catchment_threshold} meters")
        self.logger.info(f"Supply facilities: {len(supply_facilities)}")
        self.logger.info(f"Demand points: {len(demand_data)}")
        
        # Step 1: Calculate provider-to-population ratios
        supply_ratios = self.calculate_provider_to_population_ratios(
            supply_facilities=supply_facilities,
            demand_data=demand_data,
            cost_matrix=cost_matrix,
            population_col=population_col
        )
        
        # Step 2: Calculate accessibility scores
        demand_accessibility = self.calculate_accessibility_scores(
            supply_ratios=supply_ratios,
            cost_matrix=cost_matrix
        )
        
        processing_time = time.time() - start_time
        
        # Create result object
        result = AccessibilityResult(
            demand_accessibility=demand_accessibility,
            supply_ratios=supply_ratios,
            catchment_threshold=self.catchment_threshold,
            total_demand_points=len(demand_data),
            total_supply_points=len(supply_facilities),
            processing_time=processing_time,
            method_parameters={
                'catchment_threshold': self.catchment_threshold,
                'population_column': population_col,
                'distance_method': cost_matrix.method
            }
        )
        
        self.logger.info(f"✅ 2SFCA analysis completed in {processing_time:.2f} seconds")
        return result
    
    def create_results_dataframe(self, 
                                result: AccessibilityResult,
                                demand_data: pd.DataFrame) -> pd.DataFrame:
        """
        Create DataFrame with accessibility results merged with demand data.
        
        Args:
            result: AccessibilityResult from 2SFCA analysis
            demand_data: Original demand data
            
        Returns:
            DataFrame with accessibility scores added
        """
        self.logger.info("Creating results DataFrame...")
        
        # Create accessibility DataFrame
        accessibility_df = pd.DataFrame([
            {'demand_id': demand_id, 'accessibility_score': score}
            for demand_id, score in result.demand_accessibility.items()
        ])
        
        # Merge with original demand data
        if 'node_id' in demand_data.columns:
            demand_data_copy = demand_data.copy()
            demand_data_copy['demand_id'] = demand_data_copy['node_id'].astype(str)
        else:
            demand_data_copy = demand_data.copy()
            demand_data_copy['demand_id'] = demand_data_copy.index.astype(str)
        
        results_df = demand_data_copy.merge(accessibility_df, on='demand_id', how='left')
        
        # Fill missing accessibility scores with 0
        results_df['accessibility_score'] = results_df['accessibility_score'].fillna(0.0)
        
        self.logger.info(f"✅ Created results DataFrame with {len(results_df)} records")
        return results_df
    
    def calculate_summary_statistics(self, result: AccessibilityResult) -> Dict[str, float]:
        """
        Calculate summary statistics for accessibility results.
        
        Args:
            result: AccessibilityResult from 2SFCA analysis
            
        Returns:
            Dictionary with summary statistics
        """
        accessibility_scores = list(result.demand_accessibility.values())
        supply_ratios = list(result.supply_ratios.values())
        
        if len(accessibility_scores) == 0:
            return {'error': 'No accessibility scores calculated'}
        
        # Accessibility statistics
        accessibility_stats = {
            'accessibility_min': float(np.min(accessibility_scores)),
            'accessibility_max': float(np.max(accessibility_scores)),
            'accessibility_mean': float(np.mean(accessibility_scores)),
            'accessibility_median': float(np.median(accessibility_scores)),
            'accessibility_std': float(np.std(accessibility_scores)),
            'zero_accessibility_count': int(np.sum(np.array(accessibility_scores) == 0)),
            'zero_accessibility_percentage': float(np.mean(np.array(accessibility_scores) == 0) * 100)
        }
        
        # Supply ratio statistics
        if len(supply_ratios) > 0:
            supply_stats = {
                'supply_ratio_min': float(np.min(supply_ratios)),
                'supply_ratio_max': float(np.max(supply_ratios)),
                'supply_ratio_mean': float(np.mean(supply_ratios)),
                'supply_ratio_median': float(np.median(supply_ratios)),
                'supply_ratio_std': float(np.std(supply_ratios))
            }
        else:
            supply_stats = {
                'supply_ratio_min': 0.0,
                'supply_ratio_max': 0.0,
                'supply_ratio_mean': 0.0,
                'supply_ratio_median': 0.0,
                'supply_ratio_std': 0.0
            }
        
        return {**accessibility_stats, **supply_stats}
