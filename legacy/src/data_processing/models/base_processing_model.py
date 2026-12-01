"""
Base Processing Model

Abstract base class for all data processing models to ensure standardized
output format and consistent interface across different model implementations.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from .municipality import Municipality
from .node import Node


class ProcessingModelBase(ABC):
    """Abstract base class for all processing models.
    
    This class defines the interface that all processing models must implement
    to ensure standardized output format regardless of the specific model used.
    This enables model comparison, metrics extraction, and seamless integration
    with visualization and analysis workflows.
    """
    
    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the processing model with configuration.
        
        Args:
            config: Configuration dictionary with model parameters
        """
        self.config = config
        self._validate_config()
    
    @abstractmethod
    def process_municipality(self, municipality: Municipality, 
                           raw_data: Dict[str, Any]) -> List[Node]:
        """Process municipality data and return standardized Node instances.
        
        This is the main processing method that each model must implement.
        It takes a Municipality instance and raw data, applies the specific
        processing algorithm, and returns a list of Node instances.
        
        Args:
            municipality: Municipality instance to process
            raw_data: Raw input data (cadastral, demographic, etc.)
            
        Returns:
            List of Node instances representing the processed spatial analysis
            
        Raises:
            ProcessingError: If processing fails
            ValidationError: If input data is invalid
        """
        pass
    
    @abstractmethod
    def get_model_metadata(self) -> Dict[str, Any]:
        """Return metadata about the processing model.
        
        Returns:
            Dictionary containing model information such as:
            - model_name: Name of the model
            - model_version: Version of the model
            - parameters: Current model parameters
            - description: Brief description of the model
        """
        pass
    
    @abstractmethod
    def validate_input_data(self, municipality: Municipality, 
                          raw_data: Dict[str, Any]) -> bool:
        """Validate input data before processing.
        
        Args:
            municipality: Municipality instance to validate
            raw_data: Raw input data to validate
            
        Returns:
            True if data is valid, False otherwise
            
        Raises:
            ValidationError: If validation fails with specific error details
        """
        pass
    
    def _validate_config(self) -> None:
        """Validate model configuration.
        
        Raises:
            ValueError: If configuration is invalid
        """
        if not isinstance(self.config, dict):
            raise ValueError("Configuration must be a dictionary")
    
    def get_parameters(self) -> Dict[str, Any]:
        """Get current model parameters.
        
        Returns:
            Dictionary of current model parameters
        """
        return self.config.copy()
    
    def set_parameters(self, params: Dict[str, Any]) -> None:
        """Set model parameters.
        
        Args:
            params: Dictionary of parameters to set
        """
        self.config.update(params)
        self._validate_config()
    
    def validate_output_nodes(self, nodes: List[Node]) -> bool:
        """Validate generated nodes for consistency and quality.
        
        Args:
            nodes: List of generated Node instances
            
        Returns:
            True if all nodes are valid, False otherwise
        """
        if not nodes:
            return False
        
        try:
            for node in nodes:
                # Basic validation is handled by Node.__post_init__
                # Additional model-specific validation can be added here
                if not node.municipality_id:
                    return False
                if not node.node_id:
                    return False
                if node.area <= 0:
                    return False
        except Exception:
            return False
        
        return True
    
    def calculate_model_quality_metrics(self, nodes: List[Node]) -> Dict[str, float]:
        """Calculate quality metrics for the generated nodes.
        
        Args:
            nodes: List of generated Node instances
            
        Returns:
            Dictionary with quality metrics
        """
        if not nodes:
            return {'total_nodes': 0, 'average_quality': 0.0}
        
        total_nodes = len(nodes)
        populated_nodes = sum(1 for node in nodes if node.is_populated())
        total_population = sum(node.population for node in nodes)
        total_area = sum(node.area for node in nodes)
        
        quality_scores = [node.quality_score for node in nodes if node.quality_score is not None]
        average_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0.0
        
        return {
            'total_nodes': total_nodes,
            'populated_nodes': populated_nodes,
            'population_coverage_ratio': populated_nodes / total_nodes if total_nodes > 0 else 0.0,
            'total_population': total_population,
            'total_area': total_area,
            'average_population_density': total_population / total_area if total_area > 0 else 0.0,
            'average_quality_score': average_quality
        }
    
    def __str__(self) -> str:
        """String representation of the model."""
        metadata = self.get_model_metadata()
        return f"{metadata.get('model_name', 'Unknown')} Processing Model"
    
    def __repr__(self) -> str:
        """Detailed string representation for debugging."""
        metadata = self.get_model_metadata()
        return f"{self.__class__.__name__}(model_name='{metadata.get('model_name', 'Unknown')}')"
