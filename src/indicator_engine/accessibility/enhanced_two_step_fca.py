"""
Enhanced Two-Step Floating Catchment Area (Enhanced 2SFCA) Model

Implements an enhanced version of the 2SFCA method with three key improvements:
1. Continuous Distance Decay Function (Gaussian)
2. Multi-Criteria Capacity Score (weighted facility attributes)
3. k-Nearest Facilities Approach (patient choice perspective)

Based on the Enhanced Healthcare Accessibility Model design from thesis documentation.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import time
from sklearn.neighbors import NearestNeighbors

from .data_loader import HealthcareFacility
from .cost_matrix import CostMatrixResult

logger = logging.getLogger(__name__)


@dataclass
class EnhancedAccessibilityResult:
    """Results of Enhanced 2SFCA accessibility analysis."""
    demand_accessibility: Dict[str, float]  # demand_id -> enhanced accessibility score
    supply_ratios: Dict[str, float]  # supply_id -> enhanced provider-to-population ratio
    facility_capacity_scores: Dict[str, float]  # supply_id -> weighted capacity score
    k_nearest_facilities: Dict[str, List[str]]  # demand_id -> list of k nearest facility_ids
    max_catchment_threshold: float
    k_facilities: int
    beta_decay_parameter: float
    total_demand_points: int
    total_supply_points: int
    processing_time: float
    method_parameters: Dict[str, any]


class EnhancedTwoStepFCA:
    """
    Enhanced Two-Step Floating Catchment Area (Enhanced 2SFCA) accessibility model.
    
    Mathematical formulation:
    
    Weighted Capacity Score:
    S*_j = f_t * Σ(w_m * c_jm) for m=1 to M
    
    Distance Decay Function (Gaussian):
    W(d_ij) = exp(-d_ij² / (2*β²))
    
    Enhanced Provider-to-Population Ratio:
    R*_j = S*_j / Σ(P_k * W(d_kj)) for all k where d_kj ≤ d_0
    
    Final Accessibility Score:
    A*_i = Σ(R*_j * W(d_ij)) for j ∈ S_k(i)
    
    Where:
    - S*_j: Weighted capacity score for facility j
    - f_t: Facility type factor (public vs private)
    - w_m: Weight for capacity metric m
    - c_jm: Value of capacity metric m for facility j
    - W(d_ij): Gaussian distance decay function
    - β: Decay parameter controlling rate of decay
    - R*_j: Enhanced provider-to-population ratio
    - A*_i: Final accessibility score for demand point i
    - S_k(i): Set of k-nearest facilities to demand point i
    """
    
    def __init__(self, 
                 max_catchment_threshold: float = 3600.0,  # 60 minutes in seconds
                 k_facilities: int = 3,
                 beta_decay_parameter: float = 1800.0,  # 30 minutes decay parameter
                 facility_type_weights: Optional[Dict[str, float]] = None,
                 capacity_metric_weights: Optional[Dict[str, float]] = None):
        """
        Initialize Enhanced 2SFCA model.
        
        Args:
            max_catchment_threshold: Maximum travel time threshold (seconds)
            k_facilities: Number of nearest facilities to consider per demand point
            beta_decay_parameter: Gaussian decay parameter (seconds)
            facility_type_weights: Weights for different facility types
            capacity_metric_weights: Weights for different capacity metrics
        """
        self.max_catchment_threshold = max_catchment_threshold
        self.k_facilities = k_facilities
        self.beta_decay_parameter = beta_decay_parameter
        
        # Default facility type weights (public hospitals get higher weight)
        self.facility_type_weights = facility_type_weights or {
            'Público (SERMAS)': 1.2,
            'Privado': 1.0,
            'default': 1.0
        }
        
        # Default capacity metric weights
        self.capacity_metric_weights = capacity_metric_weights or {
            'beds': 1.0,
            'type_factor': 0.3  # Additional weight for hospital type
        }
        
        self.logger = logging.getLogger(__name__)
    
    def gaussian_decay_function(self, distance: float) -> float:
        """
        Calculate Gaussian distance decay weight.
        
        W(d_ij) = exp(-d_ij² / (2*β²))
        
        Args:
            distance: Travel distance/time
            
        Returns:
            Decay weight between 0 and 1
        """
        return np.exp(-(distance ** 2) / (2 * self.beta_decay_parameter ** 2))
    
    def calculate_weighted_capacity_score(self, facility: HealthcareFacility) -> float:
        """
        Calculate weighted capacity score for a healthcare facility.
        
        S*_j = f_t * Σ(w_m * c_jm)
        
        Args:
            facility: Healthcare facility object
            
        Returns:
            Weighted capacity score
        """
        # Get facility type factor
        facility_type = getattr(facility, 'ownership_type', 'default')
        type_factor = self.facility_type_weights.get(facility_type, 
                                                   self.facility_type_weights['default'])
        
        # Calculate weighted sum of capacity metrics
        capacity_sum = 0.0
        
        # Beds capacity (primary metric)
        beds = facility.capacity
        capacity_sum += self.capacity_metric_weights['beds'] * beds
        
        # Hospital type factor (general hospitals get higher weight)
        facility_type_name = getattr(facility, 'facility_type', '')
        if 'Generales' in facility_type_name:
            type_bonus = 50  # Equivalent to 50 additional beds for general hospitals
        elif 'salud mental' in facility_type_name or 'toxicomanías' in facility_type_name:
            type_bonus = 20  # Specialized hospitals get moderate bonus
        else:
            type_bonus = 30  # Default bonus for other hospital types
        
        capacity_sum += self.capacity_metric_weights['type_factor'] * type_bonus
        
        # Final weighted capacity score
        weighted_score = type_factor * capacity_sum
        
        self.logger.debug(f"Facility {facility.facility_id}: "
                         f"beds={beds}, type_factor={type_factor}, "
                         f"type_bonus={type_bonus}, weighted_score={weighted_score:.2f}")
        
        return weighted_score
    
    def find_k_nearest_facilities(self, 
                                demand_data: pd.DataFrame,
                                supply_facilities: List[HealthcareFacility],
                                cost_matrix: CostMatrixResult) -> Dict[str, List[str]]:
        """
        Find k-nearest facilities for each demand point.
        
        Args:
            demand_data: DataFrame with demand points
            supply_facilities: List of healthcare facilities
            cost_matrix: Cost matrix between demand and supply points
            
        Returns:
            Dictionary mapping demand_id to list of k nearest facility_ids
        """
        self.logger.info(f"Finding {self.k_facilities}-nearest facilities for each demand point...")
        
        k_nearest_map = {}
        
        # For each demand point
        for i, demand_id in enumerate(cost_matrix.demand_ids):
            # Get distances to all facilities
            distances = cost_matrix.cost_matrix[i, :]
            
            # Find k nearest facilities (indices)
            k_actual = min(self.k_facilities, len(supply_facilities))
            nearest_indices = np.argpartition(distances, k_actual)[:k_actual]
            
            # Sort by distance (closest first)
            nearest_indices = nearest_indices[np.argsort(distances[nearest_indices])]
            
            # Map indices to facility IDs
            nearest_facility_ids = [cost_matrix.supply_ids[idx] for idx in nearest_indices]
            k_nearest_map[demand_id] = nearest_facility_ids
            
            self.logger.debug(f"Demand {demand_id}: nearest facilities = {nearest_facility_ids}")
        
        self.logger.info(f"✅ Found k-nearest facilities for {len(k_nearest_map)} demand points")
        return k_nearest_map
    
    def calculate_enhanced_provider_ratios(self,
                                         supply_facilities: List[HealthcareFacility],
                                         demand_data: pd.DataFrame,
                                         cost_matrix: CostMatrixResult,
                                         population_col: str = "population") -> Tuple[Dict[str, float], Dict[str, float]]:
        """
        Step 1: Calculate enhanced provider-to-population ratio for each supply point.
        
        R*_j = S*_j / Σ(P_k * W(d_kj)) for all k where d_kj ≤ d_0
        
        Args:
            supply_facilities: List of healthcare facilities
            demand_data: DataFrame with demand points and population
            cost_matrix: Cost matrix between demand and supply points
            population_col: Column name for population data
            
        Returns:
            Tuple of (enhanced_ratios_dict, capacity_scores_dict)
        """
        self.logger.info("Step 1: Calculating enhanced provider-to-population ratios...")
        
        enhanced_ratios = {}
        capacity_scores = {}
        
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
            
            # Calculate weighted capacity score S*_j
            weighted_capacity = self.calculate_weighted_capacity_score(facility)
            capacity_scores[supply_id] = weighted_capacity
            
            # Find all demand points k within maximum catchment threshold
            total_weighted_demand = 0.0
            catchment_count = 0
            
            for i, demand_id in enumerate(cost_matrix.demand_ids):
                distance = cost_matrix.cost_matrix[i, j]  # d_kj
                
                if distance <= self.max_catchment_threshold:
                    # Demand point k is within catchment of supply point j
                    if demand_id in demand_population:
                        population = demand_population[demand_id]  # P_k
                        decay_weight = self.gaussian_decay_function(distance)  # W(d_kj)
                        weighted_population = population * decay_weight
                        total_weighted_demand += weighted_population
                        catchment_count += 1
            
            # Calculate enhanced provider-to-population ratio: R*_j = S*_j / Σ(P_k * W(d_kj))
            if total_weighted_demand > 0:
                enhanced_ratio = weighted_capacity / total_weighted_demand
            else:
                enhanced_ratio = 0.0  # No population in catchment
            
            enhanced_ratios[supply_id] = enhanced_ratio
            
            self.logger.debug(f"Supply {supply_id}: weighted_capacity={weighted_capacity:.2f}, "
                            f"weighted_demand={total_weighted_demand:.2f}, "
                            f"enhanced_ratio={enhanced_ratio:.6f}, catchment_points={catchment_count}")
        
        self.logger.info(f"✅ Calculated enhanced ratios for {len(enhanced_ratios)} supply points")
        return enhanced_ratios, capacity_scores
    
    def calculate_enhanced_accessibility_scores(self,
                                              enhanced_ratios: Dict[str, float],
                                              k_nearest_facilities: Dict[str, List[str]],
                                              cost_matrix: CostMatrixResult) -> Dict[str, float]:
        """
        Step 2: Calculate enhanced accessibility score for each demand point.
        
        A*_i = Σ(R*_j * W(d_ij)) for j ∈ S_k(i)
        
        Args:
            enhanced_ratios: Enhanced provider-to-population ratios from Step 1
            k_nearest_facilities: k-nearest facilities for each demand point
            cost_matrix: Cost matrix between demand and supply points
            
        Returns:
            Dictionary mapping demand_id to enhanced accessibility score
        """
        self.logger.info("Step 2: Calculating enhanced accessibility scores...")
        
        demand_accessibility = {}
        
        # Create mapping from supply_id to matrix column index
        supply_id_to_index = {supply_id: j for j, supply_id in enumerate(cost_matrix.supply_ids)}
        
        # For each demand point i
        for i, demand_id in enumerate(cost_matrix.demand_ids):
            accessibility_score = 0.0
            accessible_facilities = 0
            
            # Get k-nearest facilities for this demand point
            if demand_id not in k_nearest_facilities:
                self.logger.warning(f"No k-nearest facilities found for demand point {demand_id}")
                demand_accessibility[demand_id] = 0.0
                continue
            
            nearest_facility_ids = k_nearest_facilities[demand_id]
            
            # Sum weighted ratios for k-nearest facilities
            for facility_id in nearest_facility_ids:
                if facility_id in enhanced_ratios and facility_id in supply_id_to_index:
                    j = supply_id_to_index[facility_id]
                    distance = cost_matrix.cost_matrix[i, j]  # d_ij
                    
                    # Only consider facilities within maximum catchment
                    if distance <= self.max_catchment_threshold:
                        enhanced_ratio = enhanced_ratios[facility_id]  # R*_j
                        decay_weight = self.gaussian_decay_function(distance)  # W(d_ij)
                        weighted_ratio = enhanced_ratio * decay_weight
                        accessibility_score += weighted_ratio
                        accessible_facilities += 1
            
            demand_accessibility[demand_id] = accessibility_score
            
            self.logger.debug(f"Demand {demand_id}: accessibility={accessibility_score:.6f}, "
                            f"accessible_facilities={accessible_facilities}/{len(nearest_facility_ids)}")
        
        self.logger.info(f"✅ Calculated enhanced accessibility for {len(demand_accessibility)} demand points")
        return demand_accessibility
    
    def run_enhanced_2sfca_analysis(self,
                                  supply_facilities: List[HealthcareFacility],
                                  demand_data: pd.DataFrame,
                                  cost_matrix: CostMatrixResult,
                                  population_col: str = "population") -> EnhancedAccessibilityResult:
        """
        Run complete Enhanced 2SFCA analysis.
        
        Args:
            supply_facilities: List of healthcare facilities
            demand_data: DataFrame with demand points and population
            cost_matrix: Cost matrix between demand and supply points
            population_col: Column name for population data
            
        Returns:
            EnhancedAccessibilityResult with complete analysis results
        """
        start_time = time.time()
        
        self.logger.info("=== Starting Enhanced 2SFCA Analysis ===")
        self.logger.info(f"Max catchment threshold: {self.max_catchment_threshold} seconds")
        self.logger.info(f"k-facilities: {self.k_facilities}")
        self.logger.info(f"Beta decay parameter: {self.beta_decay_parameter} seconds")
        self.logger.info(f"Supply facilities: {len(supply_facilities)}")
        self.logger.info(f"Demand points: {len(demand_data)}")
        
        # Find k-nearest facilities for each demand point
        k_nearest_facilities = self.find_k_nearest_facilities(
            demand_data=demand_data,
            supply_facilities=supply_facilities,
            cost_matrix=cost_matrix
        )
        
        # Step 1: Calculate enhanced provider-to-population ratios
        enhanced_ratios, capacity_scores = self.calculate_enhanced_provider_ratios(
            supply_facilities=supply_facilities,
            demand_data=demand_data,
            cost_matrix=cost_matrix,
            population_col=population_col
        )
        
        # Step 2: Calculate enhanced accessibility scores
        demand_accessibility = self.calculate_enhanced_accessibility_scores(
            enhanced_ratios=enhanced_ratios,
            k_nearest_facilities=k_nearest_facilities,
            cost_matrix=cost_matrix
        )
        
        processing_time = time.time() - start_time
        
        # Create result object
        result = EnhancedAccessibilityResult(
            demand_accessibility=demand_accessibility,
            supply_ratios=enhanced_ratios,
            facility_capacity_scores=capacity_scores,
            k_nearest_facilities=k_nearest_facilities,
            max_catchment_threshold=self.max_catchment_threshold,
            k_facilities=self.k_facilities,
            beta_decay_parameter=self.beta_decay_parameter,
            total_demand_points=len(demand_data),
            total_supply_points=len(supply_facilities),
            processing_time=processing_time,
            method_parameters={
                'max_catchment_threshold': self.max_catchment_threshold,
                'k_facilities': self.k_facilities,
                'beta_decay_parameter': self.beta_decay_parameter,
                'population_column': population_col,
                'distance_method': cost_matrix.method,
                'facility_type_weights': self.facility_type_weights,
                'capacity_metric_weights': self.capacity_metric_weights
            }
        )
        
        self.logger.info(f"✅ Enhanced 2SFCA analysis completed in {processing_time:.2f} seconds")
        return result
    
    def create_results_dataframe(self, 
                                result: EnhancedAccessibilityResult,
                                demand_data: pd.DataFrame) -> pd.DataFrame:
        """
        Create DataFrame with enhanced accessibility results merged with demand data.
        
        Args:
            result: EnhancedAccessibilityResult from Enhanced 2SFCA analysis
            demand_data: Original demand data
            
        Returns:
            DataFrame with enhanced accessibility scores added
        """
        self.logger.info("Creating enhanced results DataFrame...")
        
        # Create accessibility DataFrame
        accessibility_df = pd.DataFrame([
            {
                'demand_id': demand_id, 
                'enhanced_accessibility_score': score,
                'k_nearest_facilities': ','.join(result.k_nearest_facilities.get(demand_id, []))
            }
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
        results_df['enhanced_accessibility_score'] = results_df['enhanced_accessibility_score'].fillna(0.0)
        
        self.logger.info(f"✅ Created enhanced results DataFrame with {len(results_df)} records")
        return results_df
    
    def calculate_summary_statistics(self, result: EnhancedAccessibilityResult) -> Dict[str, float]:
        """
        Calculate summary statistics for enhanced accessibility results.
        
        Args:
            result: EnhancedAccessibilityResult from Enhanced 2SFCA analysis
            
        Returns:
            Dictionary with summary statistics
        """
        accessibility_scores = list(result.demand_accessibility.values())
        enhanced_ratios = list(result.supply_ratios.values())
        capacity_scores = list(result.facility_capacity_scores.values())
        
        if len(accessibility_scores) == 0:
            return {'error': 'No enhanced accessibility scores calculated'}
        
        # Enhanced accessibility statistics
        accessibility_stats = {
            'enhanced_accessibility_min': float(np.min(accessibility_scores)),
            'enhanced_accessibility_max': float(np.max(accessibility_scores)),
            'enhanced_accessibility_mean': float(np.mean(accessibility_scores)),
            'enhanced_accessibility_median': float(np.median(accessibility_scores)),
            'enhanced_accessibility_std': float(np.std(accessibility_scores)),
            'zero_accessibility_count': int(np.sum(np.array(accessibility_scores) == 0)),
            'zero_accessibility_percentage': float(np.mean(np.array(accessibility_scores) == 0) * 100)
        }
        
        # Enhanced supply ratio statistics
        if len(enhanced_ratios) > 0:
            supply_stats = {
                'enhanced_supply_ratio_min': float(np.min(enhanced_ratios)),
                'enhanced_supply_ratio_max': float(np.max(enhanced_ratios)),
                'enhanced_supply_ratio_mean': float(np.mean(enhanced_ratios)),
                'enhanced_supply_ratio_median': float(np.median(enhanced_ratios)),
                'enhanced_supply_ratio_std': float(np.std(enhanced_ratios))
            }
        else:
            supply_stats = {
                'enhanced_supply_ratio_min': 0.0,
                'enhanced_supply_ratio_max': 0.0,
                'enhanced_supply_ratio_mean': 0.0,
                'enhanced_supply_ratio_median': 0.0,
                'enhanced_supply_ratio_std': 0.0
            }
        
        # Capacity score statistics
        if len(capacity_scores) > 0:
            capacity_stats = {
                'weighted_capacity_score_min': float(np.min(capacity_scores)),
                'weighted_capacity_score_max': float(np.max(capacity_scores)),
                'weighted_capacity_score_mean': float(np.mean(capacity_scores)),
                'weighted_capacity_score_median': float(np.median(capacity_scores)),
                'weighted_capacity_score_std': float(np.std(capacity_scores))
            }
        else:
            capacity_stats = {
                'weighted_capacity_score_min': 0.0,
                'weighted_capacity_score_max': 0.0,
                'weighted_capacity_score_mean': 0.0,
                'weighted_capacity_score_median': 0.0,
                'weighted_capacity_score_std': 0.0
            }
        
        return {**accessibility_stats, **supply_stats, **capacity_stats}
