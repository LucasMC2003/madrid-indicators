"""
Comparison visualizer for overlaying and comparing two spatial population models.

This module provides visualization capabilities for comparing two models side-by-side
or overlaid on the same map with different colors and transparency levels.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import geopandas as gpd
from typing import Optional, Dict, Any, List, Tuple
import logging

from ..core.base_visualizer import BaseVisualizer
from ..core.style_config import ModelType

logger = logging.getLogger(__name__)


class ComparisonVisualizer(BaseVisualizer):
    """
    Visualizer for comparing two spatial population models.
    
    Provides overlay comparison with transparency, side-by-side comparison,
    and difference analysis between models.
    """
    
    def __init__(self, municipality: str, output_dir: str = "visualization_outputs"):
        """
        Initialize comparison visualizer.
        
        Args:
            municipality: Municipality name
            output_dir: Directory for saving outputs
        """
        super().__init__(municipality, output_dir)
        self.model_gdfs = {}
    
    def create_visualization(self, model1_name: str, model2_name: str,
                           comparison_mode: str = "overlay",
                           show_nodes: bool = True,
                           show_areas: bool = True,
                           show_population: bool = True,
                           population_column: str = 'population',
                           **kwargs) -> plt.Figure:
        """
        Create comparison visualization between two models.
        
        Args:
            model1_name: Name of the first model
            model2_name: Name of the second model
            comparison_mode: "overlay", "side_by_side", or "difference"
            show_nodes: Whether to show node points
            show_areas: Whether to show model areas/regions
            show_population: Whether to color by population
            population_column: Column name for population data
            **kwargs: Additional visualization parameters
            
        Returns:
            matplotlib.figure.Figure: The created comparison visualization
        """
        # Validate models exist
        for model_name in [model1_name, model2_name]:
            if model_name not in self.models_data:
                raise ValueError(f"Model '{model_name}' not found. Load model data first.")
        
        # Prepare geometries for both models
        gdf1 = self.prepare_model_geometries(model1_name)
        gdf2 = self.prepare_model_geometries(model2_name)
        
        if gdf1 is None or gdf2 is None:
            raise ValueError("Failed to prepare geometries for one or both models")
        
        self.model_gdfs = {model1_name: gdf1, model2_name: gdf2}
        
        # Create visualization based on mode
        if comparison_mode == "overlay":
            return self._create_overlay_comparison(model1_name, model2_name, gdf1, gdf2,
                                                 show_nodes, show_areas, show_population,
                                                 population_column, **kwargs)
        elif comparison_mode == "side_by_side":
            return self._create_side_by_side_comparison(model1_name, model2_name, gdf1, gdf2,
                                                      show_nodes, show_areas, show_population,
                                                      population_column, **kwargs)
        elif comparison_mode == "difference":
            return self._create_difference_analysis(model1_name, model2_name, gdf1, gdf2,
                                                  population_column, **kwargs)
        else:
            raise ValueError(f"Unknown comparison mode: {comparison_mode}")
    
    def _create_overlay_comparison(self, model1_name: str, model2_name: str,
                                 gdf1: gpd.GeoDataFrame, gdf2: gpd.GeoDataFrame,
                                 show_nodes: bool, show_areas: bool, show_population: bool,
                                 population_column: str, **kwargs) -> plt.Figure:
        """Create overlay comparison with transparency."""
        # Get model types and colors
        model1_type = self.models_data[model1_name]['type']
        model2_type = self.models_data[model2_name]['type']
        colors1 = self.style_config.get_model_colors(model1_type)
        colors2 = self.style_config.get_model_colors(model2_type)
        
        # Create figure
        fig, ax = plt.subplots(figsize=self.style_config.base_style['figure_size'])
        
        # Setup map
        title = f"{model1_name} vs {model2_name} - {self.municipality.title()}"
        ax = self.setup_map_axes(ax, title)
        
        # Plot municipality boundary
        self.plot_municipality_boundary(ax)
        
        # Plot first model (primary)
        if show_areas:
            self._plot_model_overlay_areas(ax, gdf1, colors1, model1_type,
                                         show_population, population_column,
                                         alpha_override=self.style_config.comparison_style['overlay_alpha_primary'])
        
        if show_nodes:
            self._plot_model_overlay_nodes(ax, gdf1, colors1, 
                                         show_population, population_column,
                                         marker='o', size_factor=1.0)
        
        # Plot second model (secondary)
        if show_areas:
            self._plot_model_overlay_areas(ax, gdf2, colors2, model2_type,
                                         show_population, population_column,
                                         alpha_override=self.style_config.comparison_style['overlay_alpha_secondary'])
        
        if show_nodes:
            self._plot_model_overlay_nodes(ax, gdf2, colors2,
                                         show_population, population_column,
                                         marker='^', size_factor=0.8)
        
        # Add legend
        legend_elements = self._create_comparison_legend(model1_name, model2_name,
                                                       model1_type, model2_type,
                                                       show_nodes, show_areas)
        self.add_legend(ax, legend_elements)
        
        # Set axis limits
        self._set_combined_axis_limits(ax, [gdf1, gdf2])
        
        plt.tight_layout()
        logger.info(f"Created overlay comparison: '{model1_name}' vs '{model2_name}'")
        return fig
    
    def _create_side_by_side_comparison(self, model1_name: str, model2_name: str,
                                      gdf1: gpd.GeoDataFrame, gdf2: gpd.GeoDataFrame,
                                      show_nodes: bool, show_areas: bool, show_population: bool,
                                      population_column: str, **kwargs) -> plt.Figure:
        """Create side-by-side comparison."""
        # Create figure with subplots
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, 10))
        
        # Plot first model
        self._plot_single_model_in_subplot(ax1, model1_name, gdf1, 
                                         show_nodes, show_areas, show_population,
                                         population_column)
        
        # Plot second model
        self._plot_single_model_in_subplot(ax2, model2_name, gdf2,
                                         show_nodes, show_areas, show_population,
                                         population_column)
        
        # Add main title
        fig.suptitle(f"{model1_name} vs {model2_name} - {self.municipality.title()}",
                    fontsize=16, fontweight='bold', y=0.95)
        
        plt.tight_layout()
        logger.info(f"Created side-by-side comparison: '{model1_name}' vs '{model2_name}'")
        return fig
    
    def _create_difference_analysis(self, model1_name: str, model2_name: str,
                                  gdf1: gpd.GeoDataFrame, gdf2: gpd.GeoDataFrame,
                                  population_column: str, **kwargs) -> plt.Figure:
        """Create difference analysis visualization."""
        # Calculate population differences if possible
        if population_column not in gdf1.columns or population_column not in gdf2.columns:
            raise ValueError(f"Population column '{population_column}' not found in both models")
        
        # Try to align models by spatial proximity or ID
        differences = self._calculate_population_differences(gdf1, gdf2, population_column)
        
        if differences is None:
            raise ValueError("Could not calculate differences between models")
        
        # Create figure
        fig, ax = plt.subplots(figsize=self.style_config.base_style['figure_size'])
        
        # Setup map
        title = f"Population Differences: {model1_name} - {model2_name}"
        ax = self.setup_map_axes(ax, title)
        
        # Plot municipality boundary
        self.plot_municipality_boundary(ax)
        
        # Plot differences
        self._plot_population_differences(ax, differences)
        
        # Add colorbar for differences
        self._add_difference_colorbar(fig, ax, differences)
        
        plt.tight_layout()
        logger.info(f"Created difference analysis: '{model1_name}' - '{model2_name}'")
        return fig
    
    def _plot_model_overlay_areas(self, ax: plt.Axes, gdf: gpd.GeoDataFrame,
                                colors, model_type: ModelType, show_population: bool,
                                population_column: str, alpha_override: Optional[float] = None) -> None:
        """Plot model areas for overlay comparison."""
        alpha = alpha_override if alpha_override is not None else colors.fill_alpha
        
        try:
            if show_population and population_column in gdf.columns:
                # Color by population with transparency
                vmin, vmax, cmap = self.style_config.get_population_color_scale(
                    gdf[population_column].tolist(), model_type
                )
                
                gdf.plot(ax=ax,
                        column=population_column,
                        cmap=cmap,
                        vmin=vmin,
                        vmax=vmax,
                        alpha=alpha,
                        edgecolor=colors.boundary_color,
                        linewidth=colors.line_width * 0.8)
            else:
                # Uniform coloring with transparency
                gdf.plot(ax=ax,
                        facecolor=colors.primary_color,
                        alpha=alpha,
                        edgecolor=colors.boundary_color,
                        linewidth=colors.line_width * 0.8)
        except Exception as e:
            logger.warning(f"Error plotting overlay areas: {str(e)}")
    
    def _plot_model_overlay_nodes(self, ax: plt.Axes, gdf: gpd.GeoDataFrame,
                                colors, show_population: bool, population_column: str,
                                marker: str = 'o', size_factor: float = 1.0) -> None:
        """Plot model nodes for overlay comparison."""
        try:
            # Extract coordinates
            if hasattr(gdf, 'geometry'):
                centroids = gdf.geometry.centroid
                x_coords = centroids.x.tolist()
                y_coords = centroids.y.tolist()
            else:
                x_coords = gdf.get('centroid_x', gdf.get('x', [])).tolist()
                y_coords = gdf.get('centroid_y', gdf.get('y', [])).tolist()
            
            if not x_coords or not y_coords:
                return
            
            base_size = colors.node_size * size_factor
            
            if show_population and population_column in gdf.columns:
                populations = gdf[population_column].values
                # Normalize sizes
                min_size = base_size * 0.5
                max_size = base_size * 1.5
                sizes = min_size + (max_size - min_size) * (populations - populations.min()) / (populations.max() - populations.min() + 1e-10)
                
                ax.scatter(x_coords, y_coords,
                          s=sizes,
                          c=colors.node_color,
                          marker=marker,
                          alpha=0.8,
                          edgecolors='white',
                          linewidth=1.5,
                          zorder=6)
            else:
                ax.scatter(x_coords, y_coords,
                          s=base_size,
                          c=colors.node_color,
                          marker=marker,
                          alpha=0.8,
                          edgecolors='white',
                          linewidth=1.5,
                          zorder=6)
                
        except Exception as e:
            logger.warning(f"Error plotting overlay nodes: {str(e)}")
    
    def _plot_single_model_in_subplot(self, ax: plt.Axes, model_name: str,
                                    gdf: gpd.GeoDataFrame, show_nodes: bool,
                                    show_areas: bool, show_population: bool,
                                    population_column: str) -> None:
        """Plot a single model in a subplot."""
        # Get model styling
        model_type = self.models_data[model_name]['type']
        colors = self.style_config.get_model_colors(model_type)
        
        # Setup subplot
        ax = self.setup_map_axes(ax, model_name)
        
        # Plot municipality boundary
        self.plot_municipality_boundary(ax)
        
        # Plot areas
        if show_areas:
            if show_population and population_column in gdf.columns:
                vmin, vmax, cmap = self.style_config.get_population_color_scale(
                    gdf[population_column].tolist(), model_type
                )
                gdf.plot(ax=ax,
                        column=population_column,
                        cmap=cmap,
                        vmin=vmin,
                        vmax=vmax,
                        alpha=colors.fill_alpha,
                        edgecolor=colors.boundary_color,
                        linewidth=colors.line_width)
            else:
                gdf.plot(ax=ax,
                        facecolor=colors.primary_color,
                        alpha=colors.fill_alpha,
                        edgecolor=colors.boundary_color,
                        linewidth=colors.line_width)
        
        # Plot nodes
        if show_nodes:
            if hasattr(gdf, 'geometry'):
                centroids = gdf.geometry.centroid
                x_coords = centroids.x.tolist()
                y_coords = centroids.y.tolist()
            else:
                x_coords = gdf.get('centroid_x', gdf.get('x', [])).tolist()
                y_coords = gdf.get('centroid_y', gdf.get('y', [])).tolist()
            
            if x_coords and y_coords:
                ax.scatter(x_coords, y_coords,
                          s=colors.node_size,
                          c=colors.node_color,
                          alpha=0.8,
                          edgecolors='white',
                          linewidth=1,
                          zorder=5)
        
        # Set axis limits
        self._set_axis_limits_for_gdf(ax, gdf)
    
    def _calculate_population_differences(self, gdf1: gpd.GeoDataFrame, gdf2: gpd.GeoDataFrame,
                                        population_column: str) -> Optional[gpd.GeoDataFrame]:
        """Calculate population differences between models."""
        try:
            # Simple approach: match by index if same length
            if len(gdf1) == len(gdf2):
                diff_gdf = gdf1.copy()
                diff_gdf['population_diff'] = gdf1[population_column] - gdf2[population_column]
                diff_gdf['population_diff_pct'] = (diff_gdf['population_diff'] / (gdf1[population_column] + 1e-10)) * 100
                return diff_gdf
            
            # More complex spatial matching could be implemented here
            logger.warning("Models have different lengths, cannot calculate simple differences")
            return None
            
        except Exception as e:
            logger.error(f"Error calculating population differences: {str(e)}")
            return None
    
    def _plot_population_differences(self, ax: plt.Axes, diff_gdf: gpd.GeoDataFrame) -> None:
        """Plot population differences."""
        try:
            # Use diverging colormap for differences
            import matplotlib.colors as mcolors
            
            diff_values = diff_gdf['population_diff'].values
            max_abs_diff = max(abs(diff_values.min()), abs(diff_values.max()))
            
            # Create diverging colormap
            colors = ['#d73027', '#f46d43', '#fdae61', '#fee08b', '#e6f598', '#abdda4', '#66c2a5', '#3288bd']
            cmap = mcolors.LinearSegmentedColormap.from_list('diff_cmap', colors)
            
            diff_gdf.plot(ax=ax,
                         column='population_diff',
                         cmap=cmap,
                         vmin=-max_abs_diff,
                         vmax=max_abs_diff,
                         alpha=0.7,
                         edgecolor='black',
                         linewidth=0.5)
            
        except Exception as e:
            logger.warning(f"Error plotting population differences: {str(e)}")
    
    def _add_difference_colorbar(self, fig: plt.Figure, ax: plt.Axes,
                               diff_gdf: gpd.GeoDataFrame) -> None:
        """Add colorbar for population differences."""
        try:
            import matplotlib.colors as mcolors
            
            diff_values = diff_gdf['population_diff'].values
            max_abs_diff = max(abs(diff_values.min()), abs(diff_values.max()))
            
            colors = ['#d73027', '#f46d43', '#fdae61', '#fee08b', '#e6f598', '#abdda4', '#66c2a5', '#3288bd']
            cmap = mcolors.LinearSegmentedColormap.from_list('diff_cmap', colors)
            
            sm = plt.cm.ScalarMappable(cmap=cmap,
                                     norm=plt.Normalize(vmin=-max_abs_diff, vmax=max_abs_diff))
            sm.set_array([])
            
            cbar = fig.colorbar(sm, ax=ax, shrink=0.8, aspect=20)
            cbar.set_label('Population Difference', rotation=270, labelpad=20)
            
        except Exception as e:
            logger.warning(f"Error adding difference colorbar: {str(e)}")
    
    def _create_comparison_legend(self, model1_name: str, model2_name: str,
                                model1_type: ModelType, model2_type: ModelType,
                                show_nodes: bool, show_areas: bool) -> List[Dict]:
        """Create legend for comparison visualization."""
        elements = []
        colors1 = self.style_config.get_model_colors(model1_type)
        colors2 = self.style_config.get_model_colors(model2_type)
        
        if show_areas:
            elements.append({
                'color': colors1.primary_color,
                'alpha': self.style_config.comparison_style['overlay_alpha_primary'],
                'label': f'{model1_name} Areas',
                'linestyle': '-',
                'linewidth': colors1.line_width
            })
            elements.append({
                'color': colors2.primary_color,
                'alpha': self.style_config.comparison_style['overlay_alpha_secondary'],
                'label': f'{model2_name} Areas',
                'linestyle': '-',
                'linewidth': colors2.line_width
            })
        
        if show_nodes:
            elements.append({
                'color': colors1.node_color,
                'marker': 'o',
                'markersize': 8,
                'label': f'{model1_name} Nodes',
                'linestyle': 'None'
            })
            elements.append({
                'color': colors2.node_color,
                'marker': '^',
                'markersize': 8,
                'label': f'{model2_name} Nodes',
                'linestyle': 'None'
            })
        
        return elements
    
    def _set_combined_axis_limits(self, ax: plt.Axes, gdfs: List[gpd.GeoDataFrame]) -> None:
        """Set axis limits to encompass all models."""
        try:
            all_bounds = []
            for gdf in gdfs:
                if hasattr(gdf, 'geometry') and not gdf.geometry.empty:
                    all_bounds.append(gdf.total_bounds)
            
            if all_bounds:
                # Combine all bounds
                min_x = min(bounds[0] for bounds in all_bounds)
                min_y = min(bounds[1] for bounds in all_bounds)
                max_x = max(bounds[2] for bounds in all_bounds)
                max_y = max(bounds[3] for bounds in all_bounds)
                
                x_buffer = (max_x - min_x) * 0.05
                y_buffer = (max_y - min_y) * 0.05
                
                ax.set_xlim(min_x - x_buffer, max_x + x_buffer)
                ax.set_ylim(min_y - y_buffer, max_y + y_buffer)
                
        except Exception as e:
            logger.warning(f"Error setting combined axis limits: {str(e)}")
    
    def _set_axis_limits_for_gdf(self, ax: plt.Axes, gdf: gpd.GeoDataFrame) -> None:
        """Set axis limits for a single GeoDataFrame."""
        try:
            if hasattr(gdf, 'geometry') and not gdf.geometry.empty:
                bounds = gdf.total_bounds
                x_buffer = (bounds[2] - bounds[0]) * 0.05
                y_buffer = (bounds[3] - bounds[1]) * 0.05
                
                ax.set_xlim(bounds[0] - x_buffer, bounds[2] + x_buffer)
                ax.set_ylim(bounds[1] - y_buffer, bounds[3] + y_buffer)
                
        except Exception as e:
            logger.warning(f"Error setting axis limits: {str(e)}")
    
    def save_comparison_visualization(self, model1_name: str, model2_name: str,
                                    comparison_mode: str = "overlay", **kwargs) -> str:
        """
        Create and save comparison visualization.
        
        Args:
            model1_name: Name of the first model
            model2_name: Name of the second model
            comparison_mode: Type of comparison visualization
            **kwargs: Visualization parameters
            
        Returns:
            str: Path to saved visualization
        """
        fig = self.create_visualization(model1_name, model2_name, comparison_mode, **kwargs)
        
        # Generate filename
        filename = f"{self.municipality}_{model1_name.lower().replace(' ', '_')}_vs_{model2_name.lower().replace(' ', '_')}_{comparison_mode}"
        
        # Save visualization
        output_path = self.save_visualization(fig, filename)
        
        plt.close(fig)
        return output_path
