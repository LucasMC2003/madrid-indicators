"""
Multi-model grid visualizer for displaying multiple spatial population models in a grid layout.

This module provides visualization capabilities for displaying all municipality models
in a comprehensive grid layout for easy comparison and analysis.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import geopandas as gpd
from typing import Optional, Dict, Any, List, Tuple
import logging
import math

from ..core.base_visualizer import BaseVisualizer
from ..core.style_config import ModelType

logger = logging.getLogger(__name__)


class MultiModelGridVisualizer(BaseVisualizer):
    """
    Visualizer for displaying multiple spatial population models in a grid layout.
    
    Creates comprehensive comparison views with all loaded models displayed
    in separate subplots with consistent styling and scales.
    """
    
    def __init__(self, municipality: str, output_dir: str = "visualization_outputs"):
        """
        Initialize multi-model grid visualizer.
        
        Args:
            municipality: Municipality name
            output_dir: Directory for saving outputs
        """
        super().__init__(municipality, output_dir)
        self.prepared_gdfs = {}
    
    def create_visualization(self, model_names: Optional[List[str]] = None,
                           grid_layout: Optional[Tuple[int, int]] = None,
                           show_nodes: bool = True,
                           show_areas: bool = True,
                           show_population: bool = True,
                           population_column: str = 'population',
                           shared_colorscale: bool = True,
                           **kwargs) -> plt.Figure:
        """
        Create multi-model grid visualization.
        
        Args:
            model_names: List of model names to include (None for all loaded models)
            grid_layout: Tuple of (rows, cols) for grid layout (None for auto)
            show_nodes: Whether to show node points
            show_areas: Whether to show model areas/regions
            show_population: Whether to color by population
            population_column: Column name for population data
            shared_colorscale: Whether to use shared color scale across models
            **kwargs: Additional visualization parameters
            
        Returns:
            matplotlib.figure.Figure: The created grid visualization
        """
        # Determine which models to visualize
        if model_names is None:
            model_names = list(self.models_data.keys())
        
        if not model_names:
            raise ValueError("No models available for visualization")
        
        # Validate all models exist
        for model_name in model_names:
            if model_name not in self.models_data:
                raise ValueError(f"Model '{model_name}' not found. Load model data first.")
        
        # Prepare geometries for all models
        for model_name in model_names:
            gdf = self.prepare_model_geometries(model_name)
            if gdf is None:
                raise ValueError(f"Failed to prepare geometries for model '{model_name}'")
            self.prepared_gdfs[model_name] = gdf
        
        # Determine grid layout
        if grid_layout is None:
            grid_layout = self._calculate_optimal_grid_layout(len(model_names))
        
        rows, cols = grid_layout
        
        # Calculate figure size
        subplot_width = 8
        subplot_height = 6
        fig_width = cols * subplot_width
        fig_height = rows * subplot_height
        
        # Create figure with subplots
        fig, axes = plt.subplots(rows, cols, figsize=(fig_width, fig_height))
        
        # Handle single subplot case
        if rows == 1 and cols == 1:
            axes = [axes]
        elif rows == 1 or cols == 1:
            axes = axes.flatten()
        else:
            axes = axes.flatten()
        
        # Calculate shared color scale if requested
        shared_vmin, shared_vmax = None, None
        if shared_colorscale and show_population:
            shared_vmin, shared_vmax = self._calculate_shared_population_scale(
                model_names, population_column
            )
        
        # Plot each model
        for i, model_name in enumerate(model_names):
            if i < len(axes):
                self._plot_model_in_subplot(
                    axes[i], model_name, self.prepared_gdfs[model_name],
                    show_nodes, show_areas, show_population, population_column,
                    shared_vmin, shared_vmax
                )
        
        # Hide unused subplots
        for i in range(len(model_names), len(axes)):
            axes[i].set_visible(False)
        
        # Add main title
        fig.suptitle(f"Spatial Population Models Comparison - {self.municipality.title()}",
                    fontsize=20, fontweight='bold', y=0.95)
        
        # Add shared colorbar if using shared color scale
        if shared_colorscale and show_population and shared_vmin is not None:
            self._add_shared_colorbar(fig, axes[:len(model_names)], 
                                    shared_vmin, shared_vmax, population_column)
        
        # Adjust layout
        plt.tight_layout(rect=[0, 0.03, 1, 0.93])
        
        logger.info(f"Created multi-model grid visualization with {len(model_names)} models")
        return fig
    
    def _calculate_optimal_grid_layout(self, n_models: int) -> Tuple[int, int]:
        """
        Calculate optimal grid layout for given number of models.
        
        Args:
            n_models: Number of models to display
            
        Returns:
            Tuple of (rows, cols) for grid layout
        """
        if n_models <= 0:
            return (1, 1)
        elif n_models == 1:
            return (1, 1)
        elif n_models == 2:
            return (1, 2)
        elif n_models <= 4:
            return (2, 2)
        elif n_models <= 6:
            return (2, 3)
        elif n_models <= 9:
            return (3, 3)
        else:
            # For larger numbers, try to make it roughly square
            cols = math.ceil(math.sqrt(n_models))
            rows = math.ceil(n_models / cols)
            return (rows, cols)
    
    def _calculate_shared_population_scale(self, model_names: List[str], 
                                         population_column: str) -> Tuple[Optional[float], Optional[float]]:
        """
        Calculate shared population scale across all models.
        
        Args:
            model_names: List of model names
            population_column: Column name for population data
            
        Returns:
            Tuple of (vmin, vmax) for shared scale
        """
        all_populations = []
        
        for model_name in model_names:
            gdf = self.prepared_gdfs.get(model_name)
            if gdf is not None and population_column in gdf.columns:
                populations = gdf[population_column].values
                all_populations.extend(populations[~np.isnan(populations)])
        
        if all_populations:
            return min(all_populations), max(all_populations)
        else:
            return None, None
    
    def _plot_model_in_subplot(self, ax: plt.Axes, model_name: str, 
                             gdf: gpd.GeoDataFrame, show_nodes: bool,
                             show_areas: bool, show_population: bool,
                             population_column: str, shared_vmin: Optional[float],
                             shared_vmax: Optional[float]) -> None:
        """
        Plot a single model in a subplot.
        
        Args:
            ax: Matplotlib axes for the subplot
            model_name: Name of the model
            gdf: GeoDataFrame with model data
            show_nodes: Whether to show nodes
            show_areas: Whether to show areas
            show_population: Whether to color by population
            population_column: Population column name
            shared_vmin: Shared minimum value for color scale
            shared_vmax: Shared maximum value for color scale
        """
        # Get model styling
        model_type = self.models_data[model_name]['type']
        colors = self.style_config.get_model_colors(model_type)
        
        # Setup subplot
        ax = self.setup_map_axes(ax, model_name)
        
        # Plot municipality boundary
        self.plot_municipality_boundary(ax)
        
        # Plot areas
        if show_areas:
            self._plot_areas_in_subplot(ax, gdf, model_type, colors,
                                      show_population, population_column,
                                      shared_vmin, shared_vmax)
        
        # Plot nodes
        if show_nodes:
            self._plot_nodes_in_subplot(ax, gdf, colors, show_population, 
                                      population_column)
        
        # Add model info text
        self._add_model_info_text(ax, model_name, model_type, gdf)
        
        # Set axis limits
        self._set_axis_limits_for_gdf(ax, gdf)
    
    def _plot_areas_in_subplot(self, ax: plt.Axes, gdf: gpd.GeoDataFrame,
                             model_type: ModelType, colors, show_population: bool,
                             population_column: str, shared_vmin: Optional[float],
                             shared_vmax: Optional[float]) -> None:
        """Plot model areas in subplot."""
        try:
            if show_population and population_column in gdf.columns:
                # Use shared or individual color scale
                if shared_vmin is not None and shared_vmax is not None:
                    vmin, vmax = shared_vmin, shared_vmax
                else:
                    vmin, vmax, _ = self.style_config.get_population_color_scale(
                        gdf[population_column].tolist(), model_type
                    )
                
                cmap = self.style_config.get_colormap(model_type)
                
                gdf.plot(ax=ax,
                        column=population_column,
                        cmap=cmap,
                        vmin=vmin,
                        vmax=vmax,
                        alpha=colors.fill_alpha,
                        edgecolor=colors.boundary_color,
                        linewidth=colors.line_width * 0.8)
            else:
                # Uniform coloring
                gdf.plot(ax=ax,
                        facecolor=colors.primary_color,
                        alpha=colors.fill_alpha,
                        edgecolor=colors.boundary_color,
                        linewidth=colors.line_width * 0.8)
                
        except Exception as e:
            logger.warning(f"Error plotting areas in subplot: {str(e)}")
    
    def _plot_nodes_in_subplot(self, ax: plt.Axes, gdf: gpd.GeoDataFrame,
                             colors, show_population: bool, 
                             population_column: str) -> None:
        """Plot model nodes in subplot."""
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
            
            # Plot nodes with appropriate sizing
            if show_population and population_column in gdf.columns:
                populations = gdf[population_column].values
                # Normalize sizes for subplot
                min_size = colors.node_size * 0.3
                max_size = colors.node_size * 1.2
                sizes = min_size + (max_size - min_size) * (populations - populations.min()) / (populations.max() - populations.min() + 1e-10)
                
                ax.scatter(x_coords, y_coords,
                          s=sizes,
                          c=colors.node_color,
                          alpha=0.8,
                          edgecolors='white',
                          linewidth=0.8,
                          zorder=5)
            else:
                ax.scatter(x_coords, y_coords,
                          s=colors.node_size * 0.8,
                          c=colors.node_color,
                          alpha=0.8,
                          edgecolors='white',
                          linewidth=0.8,
                          zorder=5)
                
        except Exception as e:
            logger.warning(f"Error plotting nodes in subplot: {str(e)}")
    
    def _add_model_info_text(self, ax: plt.Axes, model_name: str, 
                           model_type: ModelType, gdf: gpd.GeoDataFrame) -> None:
        """Add model information text to subplot."""
        try:
            # Create info text
            info_lines = [
                f"Type: {model_type.value.upper()}",
                f"Nodes: {len(gdf)}"
            ]
            
            # Add population info if available
            if 'population' in gdf.columns:
                total_pop = gdf['population'].sum()
                avg_pop = gdf['population'].mean()
                info_lines.extend([
                    f"Total Pop: {total_pop:,.0f}",
                    f"Avg Pop: {avg_pop:.0f}"
                ])
            
            info_text = '\n'.join(info_lines)
            
            # Add text box
            ax.text(0.02, 0.98, info_text,
                   transform=ax.transAxes,
                   verticalalignment='top',
                   bbox=dict(boxstyle='round,pad=0.5', 
                           facecolor='white', alpha=0.8),
                   fontsize=9)
                   
        except Exception as e:
            logger.warning(f"Error adding model info text: {str(e)}")
    
    def _add_shared_colorbar(self, fig: plt.Figure, axes: List[plt.Axes],
                           vmin: float, vmax: float, population_column: str) -> None:
        """Add shared colorbar for population values."""
        try:
            # Use the first model's colormap
            first_model = list(self.models_data.keys())[0]
            model_type = self.models_data[first_model]['type']
            cmap = self.style_config.get_colormap(model_type)
            
            # Create colorbar
            sm = plt.cm.ScalarMappable(cmap=cmap, 
                                     norm=plt.Normalize(vmin=vmin, vmax=vmax))
            sm.set_array([])
            
            # Position colorbar
            cbar_ax = fig.add_axes([0.92, 0.15, 0.02, 0.7])
            cbar = fig.colorbar(sm, cax=cbar_ax)
            cbar.set_label('Population', rotation=270, labelpad=20, fontsize=12)
            
        except Exception as e:
            logger.warning(f"Error adding shared colorbar: {str(e)}")
    
    def _set_axis_limits_for_gdf(self, ax: plt.Axes, gdf: gpd.GeoDataFrame) -> None:
        """Set axis limits for a GeoDataFrame."""
        try:
            if hasattr(gdf, 'geometry') and not gdf.geometry.empty:
                bounds = gdf.total_bounds
                x_buffer = (bounds[2] - bounds[0]) * 0.05
                y_buffer = (bounds[3] - bounds[1]) * 0.05
                
                ax.set_xlim(bounds[0] - x_buffer, bounds[2] + x_buffer)
                ax.set_ylim(bounds[1] - y_buffer, bounds[3] + y_buffer)
            else:
                # Use coordinate columns
                x_coords = gdf.get('centroid_x', gdf.get('x', [])).tolist()
                y_coords = gdf.get('centroid_y', gdf.get('y', [])).tolist()
                
                if x_coords and y_coords:
                    x_min, x_max = min(x_coords), max(x_coords)
                    y_min, y_max = min(y_coords), max(y_coords)
                    
                    x_buffer = (x_max - x_min) * 0.05
                    y_buffer = (y_max - y_min) * 0.05
                    
                    ax.set_xlim(x_min - x_buffer, x_max + x_buffer)
                    ax.set_ylim(y_min - y_buffer, y_max + y_buffer)
                    
        except Exception as e:
            logger.warning(f"Error setting axis limits: {str(e)}")
    
    def create_summary_visualization(self, **kwargs) -> plt.Figure:
        """
        Create a comprehensive summary visualization with statistics.
        
        Args:
            **kwargs: Visualization parameters
            
        Returns:
            matplotlib.figure.Figure: Summary visualization with statistics
        """
        model_names = list(self.models_data.keys())
        
        if not model_names:
            raise ValueError("No models loaded for summary visualization")
        
        # Create main grid visualization
        main_fig = self.create_visualization(model_names, **kwargs)
        
        # Add summary statistics
        self._add_summary_statistics(main_fig, model_names)
        
        return main_fig
    
    def _add_summary_statistics(self, fig: plt.Figure, model_names: List[str]) -> None:
        """Add summary statistics to the visualization."""
        try:
            # Calculate statistics for each model
            stats_data = []
            
            for model_name in model_names:
                gdf = self.prepared_gdfs.get(model_name)
                if gdf is not None:
                    model_type = self.models_data[model_name]['type']
                    
                    stats = {
                        'Model': model_name,
                        'Type': model_type.value.upper(),
                        'Nodes': len(gdf)
                    }
                    
                    if 'population' in gdf.columns:
                        stats.update({
                            'Total Pop': f"{gdf['population'].sum():,.0f}",
                            'Avg Pop': f"{gdf['population'].mean():.0f}",
                            'Max Pop': f"{gdf['population'].max():,.0f}"
                        })
                    
                    stats_data.append(stats)
            
            # Create statistics text
            if stats_data:
                stats_text = "Model Summary Statistics:\n\n"
                for stats in stats_data:
                    stats_text += f"{stats['Model']} ({stats['Type']}):\n"
                    stats_text += f"  Nodes: {stats['Nodes']}\n"
                    if 'Total Pop' in stats:
                        stats_text += f"  Total Pop: {stats['Total Pop']}\n"
                        stats_text += f"  Avg Pop: {stats['Avg Pop']}\n"
                    stats_text += "\n"
                
                # Add text to figure
                fig.text(0.02, 0.02, stats_text,
                        fontsize=10,
                        verticalalignment='bottom',
                        bbox=dict(boxstyle='round,pad=0.5', 
                                facecolor='lightgray', alpha=0.8))
                
        except Exception as e:
            logger.warning(f"Error adding summary statistics: {str(e)}")
    
    def save_grid_visualization(self, model_names: Optional[List[str]] = None,
                              grid_layout: Optional[Tuple[int, int]] = None,
                              **kwargs) -> str:
        """
        Create and save multi-model grid visualization.
        
        Args:
            model_names: List of model names to include
            grid_layout: Grid layout specification
            **kwargs: Visualization parameters
            
        Returns:
            str: Path to saved visualization
        """
        fig = self.create_visualization(model_names, grid_layout, **kwargs)
        
        # Generate filename
        if model_names:
            models_str = "_".join([name.lower().replace(' ', '_') for name in model_names[:3]])
            if len(model_names) > 3:
                models_str += f"_and_{len(model_names)-3}_more"
        else:
            models_str = "all_models"
        
        filename = f"{self.municipality}_{models_str}_grid_comparison"
        
        # Save visualization
        output_path = self.save_visualization(fig, filename)
        
        plt.close(fig)
        return output_path
