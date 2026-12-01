#!/usr/bin/env python3
"""
Dasymetric Model - Step 2: Determine Class Densities/Weights

Defines population density weights for different land use classes based on CAT data.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Union
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class WeightingMethod(Enum):
    """Methods for determining class weights."""
    EXPERT_KNOWLEDGE = "expert_knowledge"
    CONSTRUCTION_AREA = "construction_area"
    HYBRID = "hybrid"


@dataclass
class LandUseClass:
    """Definition of a land use class with population characteristics."""
    code: str
    name: str
    is_inhabited: bool
    base_weight: float
    description: str
    
    def __post_init__(self):
        """Validate class definition."""
        if not self.is_inhabited and self.base_weight > 0:
            raise ValueError(f"Uninhabited class {self.code} cannot have positive weight")


class DasymetricClassWeights:
    """
    Determines population density weights for land use classes.
    
    This class implements Step 2 of the dasymetric algorithm:
    - Classification of land uses as inhabited/uninhabited
    - Assignment of relative population density weights
    - Support for multiple weighting methodologies
    """
    
    def __init__(self, weighting_method: WeightingMethod = WeightingMethod.EXPERT_KNOWLEDGE):
        """
        Initialize class weights calculator.
        
        Args:
            weighting_method: Method for determining weights
        """
        self.weighting_method = weighting_method
        self.land_use_classes = self._initialize_land_use_classes()
        self.class_weights = self._get_base_weights()
        
    def _initialize_land_use_classes(self) -> Dict[str, LandUseClass]:
        """Initialize land use class definitions based on CAT specification."""
        classes = {
            # Residential and inhabited classes
            'V': LandUseClass('V', 'Residencial', True, 10.0, 'Primary residential areas'),
            'G': LandUseClass('G', 'Ocio y Hostelería', True, 3.0, 'Hotels, restaurants, entertainment'),
            'O': LandUseClass('O', 'Oficinas', True, 2.0, 'Office buildings'),
            'C': LandUseClass('C', 'Comercial', True, 1.5, 'Commercial areas'),
            'Y': LandUseClass('Y', 'Sanidad y Beneficencia', True, 1.0, 'Healthcare facilities'),
            'E': LandUseClass('E', 'Cultural', True, 0.5, 'Cultural facilities'),
            'R': LandUseClass('R', 'Religioso', True, 0.2, 'Religious buildings'),
            
            # Mixed use classes (potentially inhabited)
            'P': LandUseClass('P', 'Edificio singular', True, 1.0, 'Special buildings'),
            'I': LandUseClass('I', 'Industrial', True, 0.1, 'Industrial areas with workers'),
            'J': LandUseClass('J', 'Industrial agrario', True, 0.05, 'Agricultural industrial'),
            
            # Uninhabited classes
            'A': LandUseClass('A', 'Almacén - Estacionamiento', False, 0.0, 'Storage and parking'),
            'K': LandUseClass('K', 'Deportivo', False, 0.0, 'Sports facilities'),
            'T': LandUseClass('T', 'Espectáculos', False, 0.0, 'Entertainment venues'),
            'M': LandUseClass('M', 'Obras de urbanización', False, 0.0, 'Urban infrastructure'),
            'B': LandUseClass('B', 'Almacén agrario', False, 0.0, 'Agricultural storage'),
            'Z': LandUseClass('Z', 'Agrario', False, 0.0, 'Agricultural land'),
            
            # Unknown/default
            '00': LandUseClass('00', 'Desconocido', False, 0.0, 'Unknown land use'),
        }
        
        return classes
    
    def _get_base_weights(self) -> Dict[str, float]:
        """Get base weights from class definitions."""
        return {code: cls.base_weight for code, cls in self.land_use_classes.items()}
    
    def calculate_weights_expert_knowledge(self) -> Dict[str, float]:
        """
        Calculate weights based on expert knowledge.
        
        Returns:
            Dictionary mapping land use codes to population density weights
        """
        logger.info("Calculating weights using expert knowledge method")
        
        # Use base weights from class definitions
        weights = self.class_weights.copy()
        
        logger.info(f"Expert knowledge weights: {weights}")
        return weights
    
    def calculate_weights_construction_area(self, cat_data: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate weights based on construction area data from CAT files.
        
        Args:
            cat_data: Parsed CAT data with construction areas
            
        Returns:
            Dictionary mapping land use codes to population density weights
        """
        logger.info("Calculating weights using construction area method")
        
        if cat_data.empty:
            logger.warning("No CAT data provided, falling back to expert knowledge")
            return self.calculate_weights_expert_knowledge()
        
        # Calculate average construction area per land use type
        construction_stats = cat_data.groupby('primary_land_use').agg({
            'total_construction_area_m2': ['mean', 'sum', 'count'],
            'parcel_area_m2': 'mean'
        }).round(2)
        
        construction_stats.columns = ['avg_construction_area', 'total_construction_area', 
                                    'parcel_count', 'avg_parcel_area']
        
        # Calculate construction density (construction area / parcel area)
        construction_stats['construction_density'] = (
            construction_stats['avg_construction_area'] / 
            construction_stats['avg_parcel_area']
        ).fillna(0)
        
        # Convert construction density to population weights
        weights = {}
        max_density = construction_stats['construction_density'].max()
        
        for land_use in self.land_use_classes.keys():
            if land_use in construction_stats.index:
                density = construction_stats.loc[land_use, 'construction_density']
                
                # Check if class should be inhabited based on construction
                if density > 0.01:  # Minimum threshold for inhabited areas
                    # Scale density to weight (0-10 scale)
                    weight = (density / max_density) * 10.0 if max_density > 0 else 0.0
                    
                    # Apply class-specific modifiers
                    if land_use == 'V':  # Residential gets full weight
                        weight = max(weight, 8.0)
                    elif land_use in ['G', 'O', 'C']:  # Commercial/office areas
                        weight = weight * 0.8
                    elif land_use in ['I', 'J']:  # Industrial areas
                        weight = weight * 0.2
                    
                    weights[land_use] = weight
                else:
                    # No construction = uninhabited
                    weights[land_use] = 0.0
            else:
                # Use base weight for classes not in data
                weights[land_use] = self.class_weights[land_use]
        
        logger.info(f"Construction-based weights: {weights}")
        return weights
    
    def calculate_weights_hybrid(self, cat_data: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate weights using hybrid approach (expert knowledge + construction data).
        
        Args:
            cat_data: Parsed CAT data with construction areas
            
        Returns:
            Dictionary mapping land use codes to population density weights
        """
        logger.info("Calculating weights using hybrid method")
        
        expert_weights = self.calculate_weights_expert_knowledge()
        
        if cat_data.empty:
            logger.warning("No CAT data for hybrid method, using expert weights only")
            return expert_weights
        
        construction_weights = self.calculate_weights_construction_area(cat_data)
        
        # Combine weights using weighted average
        hybrid_weights = {}
        expert_factor = 0.6  # Weight for expert knowledge
        construction_factor = 0.4  # Weight for construction data
        
        for land_use in self.land_use_classes.keys():
            expert_w = expert_weights.get(land_use, 0.0)
            construction_w = construction_weights.get(land_use, 0.0)
            
            # For uninhabited classes, keep them uninhabited
            if not self.land_use_classes[land_use].is_inhabited:
                hybrid_weights[land_use] = 0.0
            else:
                hybrid_weights[land_use] = (
                    expert_w * expert_factor + construction_w * construction_factor
                )
        
        logger.info(f"Hybrid weights: {hybrid_weights}")
        return hybrid_weights
    
    def calculate_weights(self, cat_data: Optional[pd.DataFrame] = None) -> Dict[str, float]:
        """
        Calculate population density weights based on configured method.
        
        Args:
            cat_data: Optional CAT data for construction-based methods
            
        Returns:
            Dictionary mapping land use codes to population density weights
        """
        if self.weighting_method == WeightingMethod.EXPERT_KNOWLEDGE:
            return self.calculate_weights_expert_knowledge()
        elif self.weighting_method == WeightingMethod.CONSTRUCTION_AREA:
            return self.calculate_weights_construction_area(cat_data or pd.DataFrame())
        elif self.weighting_method == WeightingMethod.HYBRID:
            return self.calculate_weights_hybrid(cat_data or pd.DataFrame())
        else:
            raise ValueError(f"Unknown weighting method: {self.weighting_method}")
    
    def get_inhabited_classes(self) -> List[str]:
        """Get list of inhabited land use classes."""
        return [code for code, cls in self.land_use_classes.items() if cls.is_inhabited]
    
    def get_uninhabited_classes(self) -> List[str]:
        """Get list of uninhabited land use classes."""
        return [code for code, cls in self.land_use_classes.items() if not cls.is_inhabited]
    
    def validate_weights(self, weights: Dict[str, float]) -> bool:
        """
        Validate calculated weights.
        
        Args:
            weights: Dictionary of land use weights
            
        Returns:
            True if weights are valid
        """
        # Check that uninhabited classes have zero weight
        for land_use, weight in weights.items():
            if land_use in self.land_use_classes:
                cls = self.land_use_classes[land_use]
                if not cls.is_inhabited and weight > 0:
                    logger.error(f"Uninhabited class {land_use} has positive weight: {weight}")
                    return False
        
        # Check for negative weights
        negative_weights = {k: v for k, v in weights.items() if v < 0}
        if negative_weights:
            logger.error(f"Found negative weights: {negative_weights}")
            return False
        
        # Check that at least one class has positive weight
        positive_weights = [w for w in weights.values() if w > 0]
        if not positive_weights:
            logger.error("No classes have positive weights")
            return False
        
        logger.info("Weight validation passed")
        return True
    
    def get_weight_summary(self, weights: Dict[str, float]) -> pd.DataFrame:
        """
        Get summary of calculated weights.
        
        Args:
            weights: Dictionary of land use weights
            
        Returns:
            DataFrame with weight summary
        """
        summary_data = []
        
        for code, weight in weights.items():
            if code in self.land_use_classes:
                cls = self.land_use_classes[code]
                summary_data.append({
                    'land_use_code': code,
                    'land_use_name': cls.name,
                    'is_inhabited': cls.is_inhabited,
                    'weight': weight,
                    'base_weight': cls.base_weight,
                    'description': cls.description
                })
        
        return pd.DataFrame(summary_data).sort_values('weight', ascending=False)
    
    def apply_urban_rural_adjustment(self, 
                                   weights: Dict[str, float], 
                                   municipality_type: str = 'mixed') -> Dict[str, float]:
        """
        Apply urban/rural adjustments to weights.
        
        Args:
            weights: Base weights
            municipality_type: 'urban', 'rural', or 'mixed'
            
        Returns:
            Adjusted weights
        """
        adjusted_weights = weights.copy()
        
        if municipality_type == 'urban':
            # In urban areas, increase weights for commercial/office uses
            for land_use in ['C', 'O', 'G']:
                if land_use in adjusted_weights:
                    adjusted_weights[land_use] *= 1.5
            
            # Decrease agricultural weights
            for land_use in ['Z', 'J', 'B']:
                if land_use in adjusted_weights:
                    adjusted_weights[land_use] *= 0.1
                    
        elif municipality_type == 'rural':
            # In rural areas, increase agricultural weights slightly
            for land_use in ['Z', 'J']:
                if land_use in adjusted_weights:
                    adjusted_weights[land_use] = max(adjusted_weights[land_use], 0.01)
            
            # Decrease commercial weights
            for land_use in ['C', 'O', 'G']:
                if land_use in adjusted_weights:
                    adjusted_weights[land_use] *= 0.5
        
        logger.info(f"Applied {municipality_type} adjustment to weights")
        return adjusted_weights


def create_default_weights() -> Dict[str, float]:
    """Create default expert knowledge weights."""
    calculator = DasymetricClassWeights(WeightingMethod.EXPERT_KNOWLEDGE)
    return calculator.calculate_weights()


if __name__ == "__main__":
    # Test the class weights calculator
    calculator = DasymetricClassWeights(WeightingMethod.EXPERT_KNOWLEDGE)
    
    # Calculate expert weights
    expert_weights = calculator.calculate_weights()
    print("Expert Knowledge Weights:")
    summary = calculator.get_weight_summary(expert_weights)
    print(summary.to_string(index=False))
    
    print(f"\nInhabited classes: {calculator.get_inhabited_classes()}")
    print(f"Uninhabited classes: {calculator.get_uninhabited_classes()}")
    
    # Validate weights
    is_valid = calculator.validate_weights(expert_weights)
    print(f"\nWeights validation: {'PASSED' if is_valid else 'FAILED'}")
