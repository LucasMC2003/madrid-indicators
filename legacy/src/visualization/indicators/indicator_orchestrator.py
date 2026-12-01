"""
Orchestrator for indicator visualization workflows.

This module coordinates the entire indicator visualization pipeline from data loading
through interpolation, surface generation, and final visualization output.
"""

import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import logging

from .interpolation_engine import InterpolationEngine, InterpolationMethod
from .surface_generator import SurfaceGenerator
from .indicator_visualizer import IndicatorVisualizer

logger = logging.getLogger(__name__)


class IndicatorVisualizationOrchestrator:
    """
    Main orchestrator for indicator visualization workflows.
    
    Coordinates data loading, interpolation, surface generation, and visualization
    for spatial indicators with a streamlined API.
    """
    
    def __init__(self, municipality: str, output_dir: str = "indicator_visualizations"):
        """
        Initialize indicator visualization orchestrator.
        
        Args:
            municipality: Municipality name
            output_dir: Base output directory
        """
        self.municipality = municipality
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Initialize components
        self.interpolation_engine = InterpolationEngine()
        self.surface_generator = SurfaceGenerator()
        self.visualizer = IndicatorVisualizer(municipality, str(self.output_dir))
        
        # Data registry
        self.loaded_indicators = {}
        self.generated_surfaces = {}
        
        logger.info(f"Initialized indicator visualization orchestrator for {municipality}")
    
    def load_indicator_data(self, indicator_name: str, data_path: str,
                          indicator_column: str, x_col: str = None, y_col: str = None,
                          **kwargs) -> bool:
        """
        Load indicator data from file.
        
        Args:
            indicator_name: Name identifier for the indicator
            data_path: Path to data file (CSV or GeoJSON)
            indicator_column: Column containing indicator values
            x_col: X coordinate column (auto-detected if None)
            y_col: Y coordinate column (auto-detected if None)
            **kwargs: Additional loading parameters
            
        Returns:
            True if data loaded successfully
        """
        try:
            # Load data based on file extension
            if data_path.endswith('.geojson'):
                data = gpd.read_file(data_path)
                # Extract coordinates from geometry if needed
                if x_col is None or y_col is None:
                    coords = data.geometry.apply(lambda geom: (geom.x, geom.y) if hasattr(geom, 'x') else (geom.centroid.x, geom.centroid.y))
                    data['x'] = coords.apply(lambda c: c[0])
                    data['y'] = coords.apply(lambda c: c[1])
                    x_col = x_col or 'x'
                    y_col = y_col or 'y'
            else:
                data = pd.read_csv(data_path)
            
            # Auto-detect coordinate columns if not specified
            if x_col is None:
                possible_x_cols = ['x', 'centroid_x', 'nucleus_x', 'longitude', 'lon']
                for col in possible_x_cols:
                    if col in data.columns:
                        x_col = col
                        break
                if x_col is None:
                    raise ValueError(f"Could not find X coordinate column in {list(data.columns)}")
            
            if y_col is None:
                possible_y_cols = ['y', 'centroid_y', 'nucleus_y', 'latitude', 'lat']
                for col in possible_y_cols:
                    if col in data.columns:
                        y_col = col
                        break
                if y_col is None:
                    raise ValueError(f"Could not find Y coordinate column in {list(data.columns)}")
            
            # Validate indicator column
            if indicator_column not in data.columns:
                raise ValueError(f"Indicator column '{indicator_column}' not found in data")
            
            # Store loaded data
            self.loaded_indicators[indicator_name] = {
                'data': data,
                'indicator_column': indicator_column,
                'x_col': x_col,
                'y_col': y_col,
                'data_path': data_path,
                'metadata': kwargs
            }
            
            logger.info(f"Loaded indicator '{indicator_name}': {len(data)} records")
            logger.info(f"Value range: {data[indicator_column].min():.6f} - {data[indicator_column].max():.6f}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error loading indicator data '{indicator_name}': {str(e)}")
            return False
    
    def generate_indicator_surface(self, indicator_name: str,
                                 interpolation_method: InterpolationMethod = InterpolationMethod.IDW,
                                 grid_resolution: int = 100,
                                 **interpolation_params) -> bool:
        """
        Generate interpolated surface for an indicator.
        
        Args:
            indicator_name: Name of loaded indicator
            interpolation_method: Interpolation method to use
            grid_resolution: Grid resolution for surface
            **interpolation_params: Parameters for interpolation method
            
        Returns:
            True if surface generated successfully
        """
        if indicator_name not in self.loaded_indicators:
            logger.error(f"Indicator '{indicator_name}' not loaded")
            return False
        
        try:
            # Get indicator data
            indicator_info = self.loaded_indicators[indicator_name]
            data = indicator_info['data']
            indicator_column = indicator_info['indicator_column']
            x_col = indicator_info['x_col']
            y_col = indicator_info['y_col']
            
            # Setup interpolation engine
            self.interpolation_engine = InterpolationEngine(
                method=interpolation_method,
                grid_resolution=grid_resolution,
                **interpolation_params
            )
            
            # Generate interpolated surface
            X_grid, Y_grid, Z_surface = self.interpolation_engine.interpolate_surface(
                data, indicator_column, x_col, y_col
            )
            
            # Create surface data
            surface_data = self.surface_generator.create_surface_from_grid(
                X_grid, Y_grid, Z_surface, self.visualizer.municipality_boundary
            )
            
            # Store generated surface
            self.generated_surfaces[indicator_name] = {
                'surface_data': surface_data,
                'interpolation_method': interpolation_method,
                'grid_resolution': grid_resolution,
                'interpolation_params': interpolation_params
            }
            
            logger.info(f"Generated surface for indicator '{indicator_name}'")
            return True
            
        except Exception as e:
            logger.error(f"Error generating surface for '{indicator_name}': {str(e)}")
            return False
    
    def create_indicator_visualization(self, indicator_name: str,
                                     color_scheme: str = 'accessibility',
                                     title: Optional[str] = None,
                                     show_contours: bool = False,
                                     output_filename: Optional[str] = None,
                                     **viz_params) -> Optional[str]:
        """
        Create visualization for an indicator surface.
        
        Args:
            indicator_name: Name of indicator with generated surface
            color_scheme: Color scheme to use
            title: Optional custom title
            show_contours: Whether to show contour lines
            output_filename: Optional custom output filename
            **viz_params: Additional visualization parameters
            
        Returns:
            Path to saved visualization or None if failed
        """
        if indicator_name not in self.generated_surfaces:
            logger.error(f"No surface generated for indicator '{indicator_name}'")
            return None
        
        try:
            # Get surface data
            surface_info = self.generated_surfaces[indicator_name]
            surface_data = surface_info['surface_data']
            
            # Create visualization
            fig = self.visualizer.create_indicator_surface_map(
                surface_data=surface_data,
                indicator_name=indicator_name,
                color_scheme=color_scheme,
                title=title,
                show_contours=show_contours,
                **viz_params
            )
            
            # Save visualization
            output_path = self.visualizer.save_indicator_visualization(
                fig, indicator_name, output_filename
            )
            
            logger.info(f"Created visualization for '{indicator_name}': {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating visualization for '{indicator_name}': {str(e)}")
            return None
    
    def create_comparative_visualization(self, indicator_names: List[str],
                                       color_schemes: Optional[List[str]] = None,
                                       title: Optional[str] = None,
                                       output_filename: Optional[str] = None,
                                       **viz_params) -> Optional[str]:
        """
        Create comparative visualization of multiple indicators.
        
        Args:
            indicator_names: List of indicator names to compare
            color_schemes: Optional list of color schemes
            title: Optional overall title
            output_filename: Optional custom output filename
            **viz_params: Additional visualization parameters
            
        Returns:
            Path to saved visualization or None if failed
        """
        # Check that all indicators have surfaces
        missing_surfaces = [name for name in indicator_names 
                          if name not in self.generated_surfaces]
        if missing_surfaces:
            logger.error(f"Missing surfaces for indicators: {missing_surfaces}")
            return None
        
        try:
            # Collect surface data
            surface_data_list = []
            for indicator_name in indicator_names:
                surface_info = self.generated_surfaces[indicator_name]
                surface_data_list.append(surface_info['surface_data'])
            
            # Create comparative visualization
            fig = self.visualizer.create_comparative_surface_map(
                surface_data_list=surface_data_list,
                indicator_names=indicator_names,
                color_schemes=color_schemes,
                title=title,
                **viz_params
            )
            
            # Save visualization
            if output_filename is None:
                safe_names = '_vs_'.join([name.lower().replace(' ', '_') 
                                        for name in indicator_names])
                output_filename = f"{self.municipality}_{safe_names}_comparison.png"
            
            output_path = self.visualizer.save_visualization(fig, output_filename)
            
            logger.info(f"Created comparative visualization: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating comparative visualization: {str(e)}")
            return None
    
    def process_indicator_workflow(self, indicator_name: str, data_path: str,
                                 indicator_column: str,
                                 interpolation_method: InterpolationMethod = InterpolationMethod.IDW,
                                 color_scheme: str = 'accessibility',
                                 **kwargs) -> Optional[str]:
        """
        Complete workflow: load data, generate surface, create visualization.
        
        Args:
            indicator_name: Name for the indicator
            data_path: Path to indicator data
            indicator_column: Column with indicator values
            interpolation_method: Interpolation method to use
            color_scheme: Color scheme for visualization
            **kwargs: Additional parameters for each step
            
        Returns:
            Path to final visualization or None if failed
        """
        try:
            # Step 1: Load data
            load_success = self.load_indicator_data(
                indicator_name, data_path, indicator_column, **kwargs
            )
            if not load_success:
                return None
            
            # Step 2: Generate surface
            surface_success = self.generate_indicator_surface(
                indicator_name, interpolation_method, **kwargs
            )
            if not surface_success:
                return None
            
            # Step 3: Create visualization
            viz_path = self.create_indicator_visualization(
                indicator_name, color_scheme, **kwargs
            )
            
            return viz_path
            
        except Exception as e:
            logger.error(f"Error in indicator workflow for '{indicator_name}': {str(e)}")
            return None
    
    def get_available_indicators(self) -> List[str]:
        """Get list of loaded indicators."""
        return list(self.loaded_indicators.keys())
    
    def get_available_surfaces(self) -> List[str]:
        """Get list of indicators with generated surfaces."""
        return list(self.generated_surfaces.keys())
    
    def get_indicator_summary(self, indicator_name: str) -> Optional[Dict[str, Any]]:
        """
        Get summary information for an indicator.
        
        Args:
            indicator_name: Name of indicator
            
        Returns:
            Dictionary with indicator information
        """
        if indicator_name not in self.loaded_indicators:
            return None
        
        indicator_info = self.loaded_indicators[indicator_name]
        data = indicator_info['data']
        indicator_column = indicator_info['indicator_column']
        
        summary = {
            'name': indicator_name,
            'data_path': indicator_info['data_path'],
            'indicator_column': indicator_column,
            'coordinate_columns': (indicator_info['x_col'], indicator_info['y_col']),
            'record_count': len(data),
            'value_statistics': {
                'min': float(data[indicator_column].min()),
                'max': float(data[indicator_column].max()),
                'mean': float(data[indicator_column].mean()),
                'std': float(data[indicator_column].std()),
                'null_count': int(data[indicator_column].isnull().sum())
            }
        }
        
        # Add surface information if available
        if indicator_name in self.generated_surfaces:
            surface_info = self.generated_surfaces[indicator_name]
            summary['surface_info'] = {
                'interpolation_method': surface_info['interpolation_method'].value,
                'grid_resolution': surface_info['grid_resolution'],
                'surface_statistics': surface_info['surface_data']['statistics']
            }
        
        return summary
