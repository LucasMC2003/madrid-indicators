#!/usr/bin/env python3
"""
Dasymetric Model - Step 3: Population Redistribution

Implements the pycnophylactic principle to redistribute population based on land use weights.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass
import time

logger = logging.getLogger(__name__)


@dataclass
class RedistributionResult:
    """Results from population redistribution."""
    population_grid: np.ndarray
    zone_statistics: pd.DataFrame
    processing_time: float
    total_population_input: float
    total_population_output: float
    conservation_ratio: float


class PopulationRedistributor:
    """
    Redistributes population using the pycnophylactic principle.
    
    This class implements Step 3 of the dasymetric algorithm:
    - Calculates weighted areas for each source zone
    - Applies the multi-class dasymetric formula
    - Ensures population conservation within each zone
    """
    
    def __init__(self, validate_conservation: bool = True, conservation_threshold: float = 0.99):
        """
        Initialize population redistributor.
        
        Args:
            validate_conservation: Whether to validate population conservation
            conservation_threshold: Minimum acceptable conservation ratio
        """
        self.validate_conservation = validate_conservation
        self.conservation_threshold = conservation_threshold
        
    def redistribute_population(self, 
                              zone_raster: np.ndarray,
                              ancillary_raster: np.ndarray,
                              population_data: pd.DataFrame,
                              class_weights: Dict[str, float],
                              zone_id_column: str = 'zone_id',
                              population_column: str = 'population') -> RedistributionResult:
        """
        Redistribute population using dasymetric mapping.
        
        Args:
            zone_raster: Rasterized population zones (zone IDs)
            ancillary_raster: Land use classification raster
            population_data: DataFrame with zone populations
            class_weights: Dictionary of land use weights
            zone_id_column: Name of zone ID column
            population_column: Name of population column
            
        Returns:
            RedistributionResult with population grid and statistics
        """
        start_time = time.time()
        logger.info("Starting population redistribution...")
        
        # Validate inputs
        self._validate_inputs(zone_raster, ancillary_raster, population_data, 
                            class_weights, zone_id_column, population_column)
        
        # Initialize population grid
        population_grid = np.zeros_like(zone_raster, dtype=np.float64)
        
        # Get unique zones
        unique_zones = np.unique(zone_raster[zone_raster > 0])
        logger.info(f"Processing {len(unique_zones)} population zones")
        
        # Create population lookup
        pop_lookup = population_data.set_index(zone_id_column)[population_column].to_dict()
        
        # Statistics tracking
        zone_stats = []
        total_input_pop = 0
        total_output_pop = 0
        
        # Process each zone
        for zone_id in unique_zones:
            try:
                zone_pop = pop_lookup.get(zone_id, 0)
                total_input_pop += zone_pop
                
                if zone_pop <= 0:
                    continue
                
                # Get cells belonging to this zone
                zone_mask = (zone_raster == zone_id)
                zone_cells = np.sum(zone_mask)
                
                if zone_cells == 0:
                    continue
                
                # Calculate weighted area for this zone
                weighted_area = self._calculate_zone_weighted_area(
                    zone_mask, ancillary_raster, class_weights
                )
                
                if weighted_area <= 0:
                    # No inhabitable area - distribute uniformly
                    cell_population = zone_pop / zone_cells
                    population_grid[zone_mask] = cell_population
                    redistribution_method = 'uniform'
                else:
                    # Apply dasymetric formula
                    zone_pop_distributed = self._apply_dasymetric_formula(
                        zone_mask, ancillary_raster, class_weights, 
                        zone_pop, weighted_area, population_grid
                    )
                    redistribution_method = 'dasymetric'
                
                # Calculate zone statistics
                zone_output_pop = np.sum(population_grid[zone_mask])
                total_output_pop += zone_output_pop
                
                zone_stats.append({
                    'zone_id': zone_id,
                    'input_population': zone_pop,
                    'output_population': zone_output_pop,
                    'conservation_ratio': zone_output_pop / zone_pop if zone_pop > 0 else 1.0,
                    'zone_cells': zone_cells,
                    'weighted_area': weighted_area,
                    'redistribution_method': redistribution_method
                })
                
            except Exception as e:
                logger.warning(f"Error processing zone {zone_id}: {e}")
                continue
        
        # Create results
        processing_time = time.time() - start_time
        zone_statistics = pd.DataFrame(zone_stats)
        
        conservation_ratio = total_output_pop / total_input_pop if total_input_pop > 0 else 1.0
        
        result = RedistributionResult(
            population_grid=population_grid,
            zone_statistics=zone_statistics,
            processing_time=processing_time,
            total_population_input=total_input_pop,
            total_population_output=total_output_pop,
            conservation_ratio=conservation_ratio
        )
        
        # Validate conservation
        if self.validate_conservation:
            self._validate_conservation(result)
        
        logger.info(f"Population redistribution completed in {processing_time:.2f} seconds")
        logger.info(f"Conservation ratio: {conservation_ratio:.4f}")
        
        return result
    
    def _validate_inputs(self, zone_raster: np.ndarray, ancillary_raster: np.ndarray,
                        population_data: pd.DataFrame, class_weights: Dict[str, float],
                        zone_id_column: str, population_column: str):
        """Validate input data for redistribution."""
        if zone_raster.shape != ancillary_raster.shape:
            raise ValueError(f"Raster shape mismatch: {zone_raster.shape} vs {ancillary_raster.shape}")
        
        if zone_id_column not in population_data.columns:
            raise ValueError(f"Zone ID column '{zone_id_column}' not found in population data")
        
        if population_column not in population_data.columns:
            raise ValueError(f"Population column '{population_column}' not found in population data")
        
        if not class_weights:
            raise ValueError("Class weights dictionary is empty")
        
        # Check for negative weights
        negative_weights = {k: v for k, v in class_weights.items() if v < 0}
        if negative_weights:
            raise ValueError(f"Negative weights found: {negative_weights}")
    
    def _calculate_zone_weighted_area(self, zone_mask: np.ndarray, 
                                    ancillary_raster: np.ndarray,
                                    class_weights: Dict[str, float]) -> float:
        """
        Calculate total weighted area for a zone.
        
        Args:
            zone_mask: Boolean mask for zone cells
            ancillary_raster: Land use classification raster
            class_weights: Dictionary of land use weights
            
        Returns:
            Total weighted area for the zone
        """
        weighted_area = 0.0
        
        # Get land use classes within the zone
        zone_land_uses = ancillary_raster[zone_mask]
        
        # Count cells by land use class
        unique_classes, class_counts = np.unique(zone_land_uses, return_counts=True)
        
        # Calculate weighted area
        for land_use, count in zip(unique_classes, class_counts):
            weight = class_weights.get(str(land_use), 0.0)
            weighted_area += count * weight
        
        return weighted_area
    
    def _apply_dasymetric_formula(self, zone_mask: np.ndarray,
                                ancillary_raster: np.ndarray,
                                class_weights: Dict[str, float],
                                zone_population: float,
                                zone_weighted_area: float,
                                population_grid: np.ndarray) -> float:
        """
        Apply the multi-class dasymetric formula to redistribute population.
        
        Formula: Pc = Ps * Wu / Σ(Nsk * Wk)
        
        Args:
            zone_mask: Boolean mask for zone cells
            ancillary_raster: Land use classification raster
            class_weights: Dictionary of land use weights
            zone_population: Total population for the zone
            zone_weighted_area: Total weighted area for the zone
            population_grid: Grid to update with population values
            
        Returns:
            Total population distributed
        """
        total_distributed = 0.0
        
        # Get zone cells
        zone_rows, zone_cols = np.where(zone_mask)
        
        # Process each cell in the zone
        for row, col in zip(zone_rows, zone_cols):
            land_use = str(ancillary_raster[row, col])
            cell_weight = class_weights.get(land_use, 0.0)
            
            if cell_weight > 0 and zone_weighted_area > 0:
                # Apply dasymetric formula
                cell_population = zone_population * cell_weight / zone_weighted_area
                population_grid[row, col] = cell_population
                total_distributed += cell_population
        
        return total_distributed
    
    def _validate_conservation(self, result: RedistributionResult):
        """Validate population conservation."""
        if result.conservation_ratio < self.conservation_threshold:
            logger.warning(f"Poor conservation ratio: {result.conservation_ratio:.4f} "
                         f"(threshold: {self.conservation_threshold})")
        
        # Check zone-level conservation if statistics exist
        if len(result.zone_statistics) > 0 and 'conservation_ratio' in result.zone_statistics.columns:
            poor_conservation = result.zone_statistics[
                result.zone_statistics['conservation_ratio'] < self.conservation_threshold
            ]
            
            if len(poor_conservation) > 0:
                logger.warning(f"{len(poor_conservation)} zones have poor conservation ratios")
    
    def get_redistribution_summary(self, result: RedistributionResult) -> Dict:
        """Get summary statistics from redistribution result."""
        stats = result.zone_statistics
        
        return {
            'total_zones_processed': len(stats),
            'total_input_population': result.total_population_input,
            'total_output_population': result.total_population_output,
            'overall_conservation_ratio': result.conservation_ratio,
            'processing_time_seconds': result.processing_time,
            'zones_with_perfect_conservation': len(stats[stats['conservation_ratio'] >= 0.999]),
            'zones_with_poor_conservation': len(stats[stats['conservation_ratio'] < 0.95]),
            'average_zone_conservation': stats['conservation_ratio'].mean(),
            'min_zone_conservation': stats['conservation_ratio'].min(),
            'max_zone_conservation': stats['conservation_ratio'].max(),
            'redistribution_methods': stats['redistribution_method'].value_counts().to_dict()
        }
    
    def analyze_land_use_distribution(self, ancillary_raster: np.ndarray,
                                    class_weights: Dict[str, float]) -> pd.DataFrame:
        """
        Analyze land use distribution in the study area.
        
        Args:
            ancillary_raster: Land use classification raster
            class_weights: Dictionary of land use weights
            
        Returns:
            DataFrame with land use statistics
        """
        # Count cells by land use
        unique_classes, class_counts = np.unique(ancillary_raster, return_counts=True)
        
        # Calculate statistics
        total_cells = ancillary_raster.size
        land_use_stats = []
        
        for land_use, count in zip(unique_classes, class_counts):
            land_use_str = str(land_use)
            weight = class_weights.get(land_use_str, 0.0)
            
            land_use_stats.append({
                'land_use': land_use_str,
                'cell_count': count,
                'percentage': (count / total_cells) * 100,
                'weight': weight,
                'weighted_cells': count * weight,
                'is_inhabited': weight > 0
            })
        
        df = pd.DataFrame(land_use_stats)
        df = df.sort_values('weighted_cells', ascending=False)
        
        return df
    
    def create_population_density_grid(self, population_grid: np.ndarray,
                                     cell_area_m2: float) -> np.ndarray:
        """
        Convert population counts to population density (people per km²).
        
        Args:
            population_grid: Grid with population counts per cell
            cell_area_m2: Area of each cell in square meters
            
        Returns:
            Population density grid (people per km²)
        """
        cell_area_km2 = cell_area_m2 / 1_000_000
        density_grid = population_grid / cell_area_km2
        
        # Handle division by zero
        density_grid = np.where(np.isfinite(density_grid), density_grid, 0)
        
        return density_grid
    
    def export_redistribution_diagnostics(self, result: RedistributionResult,
                                        output_dir: str):
        """
        Export diagnostic information about the redistribution process.
        
        Args:
            result: RedistributionResult object
            output_dir: Directory to save diagnostic files
        """
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        # Export zone statistics
        zone_stats_path = os.path.join(output_dir, 'zone_statistics.csv')
        result.zone_statistics.to_csv(zone_stats_path, index=False)
        
        # Export summary
        summary = self.get_redistribution_summary(result)
        summary_path = os.path.join(output_dir, 'redistribution_summary.json')
        
        import json
        with open(summary_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"Diagnostic files exported to {output_dir}")


def redistribute_population_simple(zone_raster: np.ndarray,
                                 ancillary_raster: np.ndarray,
                                 population_data: pd.DataFrame,
                                 class_weights: Dict[str, float]) -> np.ndarray:
    """
    Simplified function for population redistribution.
    
    Args:
        zone_raster: Rasterized population zones
        ancillary_raster: Land use classification raster
        population_data: DataFrame with zone populations
        class_weights: Dictionary of land use weights
        
    Returns:
        Population grid
    """
    redistributor = PopulationRedistributor()
    result = redistributor.redistribute_population(
        zone_raster, ancillary_raster, population_data, class_weights
    )
    return result.population_grid


if __name__ == "__main__":
    # Test the population redistributor with synthetic data
    logger.setLevel(logging.INFO)
    
    # Create test data
    zone_raster = np.array([
        [1, 1, 2, 2],
        [1, 1, 2, 2],
        [3, 3, 3, 0],
        [3, 3, 0, 0]
    ])
    
    ancillary_raster = np.array([
        ['V', 'V', 'C', 'C'],
        ['V', 'M', 'C', 'Z'],
        ['Z', 'Z', 'Z', 'M'],
        ['Z', 'M', 'M', 'M']
    ])
    
    population_data = pd.DataFrame({
        'zone_id': [1, 2, 3],
        'population': [1000, 500, 200]
    })
    
    class_weights = {
        'V': 10.0,  # Residential
        'C': 2.0,   # Commercial
        'Z': 0.0,   # Agricultural
        'M': 0.0    # Infrastructure
    }
    
    # Test redistribution
    redistributor = PopulationRedistributor()
    result = redistributor.redistribute_population(
        zone_raster, ancillary_raster, population_data, class_weights
    )
    
    print("Population Grid:")
    print(result.population_grid)
    print(f"\nConservation ratio: {result.conservation_ratio:.4f}")
    print("\nZone Statistics:")
    print(result.zone_statistics.to_string(index=False))
