"""
Municipality Data Model

Represents a municipality in the Madrid Community with basic demographic
and geographic information.
"""

from datetime import datetime
from typing import Optional
from dataclasses import dataclass
from shapely.geometry.base import BaseGeometry


@dataclass
class Municipality:
    """Parent class representing a municipality in Madrid Community.
    
    This class follows the SQL-like structure defined in the project
    architecture to ensure standardized data representation.
    """
    
    # Primary identification
    identifier: str
    """Unique municipality identifier (e.g., '28001', '28079')"""
    
    name: str
    """Official municipality name"""
    
    # Demographic data
    inhabitants: int
    """Total population count"""
    
    # Geographic data
    land_surface: float
    """Total surface area in km²"""
    
    geographic_position: BaseGeometry
    """Boundary polygon or representative point"""
    
    # Metadata
    data_source: Optional[str] = None
    """Source of the data (e.g., 'INE', 'CAM')"""
    
    last_updated: Optional[datetime] = None
    """Last data update timestamp"""
    
    def __post_init__(self) -> None:
        """Validate municipality data after initialization."""
        self._validate()
    
    def _validate(self) -> None:
        """Validate municipality instance data."""
        if not self.identifier:
            raise ValueError("Municipality identifier cannot be empty")
        
        if not self.name:
            raise ValueError("Municipality name cannot be empty")
        
        if self.inhabitants < 0:
            raise ValueError("Inhabitants count cannot be negative")
        
        if self.land_surface <= 0:
            raise ValueError("Land surface must be positive")
        
        if self.geographic_position is None:
            raise ValueError("Geographic position is required")
    
    def get_population_density(self) -> float:
        """Calculate population density (inhabitants per km²).
        
        Returns:
            Population density in inhabitants/km²
        """
        if self.land_surface == 0:
            return 0.0
        return self.inhabitants / self.land_surface
    
    def to_dict(self) -> dict:
        """Convert municipality to dictionary representation.
        
        Returns:
            Dictionary with municipality data
        """
        return {
            'identifier': self.identifier,
            'name': self.name,
            'inhabitants': self.inhabitants,
            'land_surface': self.land_surface,
            'population_density': self.get_population_density(),
            'data_source': self.data_source,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None
        }
    
    def __str__(self) -> str:
        """String representation of municipality."""
        return f"Municipality({self.identifier}: {self.name}, {self.inhabitants:,} inhabitants)"
    
    def __repr__(self) -> str:
        """Detailed string representation for debugging."""
        return (f"Municipality(identifier='{self.identifier}', name='{self.name}', "
                f"inhabitants={self.inhabitants}, land_surface={self.land_surface})")
