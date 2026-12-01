"""
Single model visualizer for displaying individual spatial population models.

This module provides visualization capabilities for displaying a single spatial model
with its nodes, areas, and population distribution on a map.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import geopandas as gpd
from typing import Optional, Dict, Any, List
import logging

from ..core.base_visualizer import BaseVisualizer
from ..core.style_config import ModelType
from ..core.spatial_utils import VoronoiGenerator

logger = logging.getLogger(__name__)


class SingleModelVisualizer(BaseVisualizer):
    """
    Visualizer for individual spatial population models.
    
    Creates detailed maps showing model nodes, their associated areas,
    population distribution, and municipality boundaries.
    """
    
    def __init__(self, municipality: str, output_dir: str = "visualization_outputs"):
        """
        Initialize single model visualizer.
        
        Args:
            municipality: Municipality name
            output_dir: Directory for saving outputs
        """
        super().__init__(municipality, output_dir)
        self.current_model = None
        self.current_gdf = None
    
    def create_visualization(self, model_name: str, 
                           show_nodes: bool = True,
                           show_areas: bool = True,
                           show_population: bool = True,
                           show_labels: bool = False,
                           population_column: str = 'population',
                           **kwargs) -> plt.Figure:
        """
        Create visualization for a single model.
        
        Args:
            model_name: Name of the model to visualize
            show_nodes: Whether to show node points
            show_areas: Whether to show model areas/regions
            show_population: Whether to color by population
            show_labels: Whether to show node labels
            population_column: Column name for population data
            **kwargs: Additional visualization parameters
            
        Returns:
            matplotlib.figure.Figure: The created visualization
        """
        if model_name not in self.models_data:
            raise ValueError(f"Model '{model_name}' not found. Load model data first.")
        
        # Prepare model geometries
        gdf = self.prepare_model_geometries(model_name)
        if gdf is None:
            raise ValueError(f"Failed to prepare geometries for model '{model_name}'")
        
        self.current_model = model_name
        self.current_gdf = gdf
        
        # Get model info and styling
        model_info = self.models_data[model_name]
        model_type = model_info['type']
        colors = self.style_config.get_model_colors(model_type)
        
        # Create figure and axis
        fig, ax = plt.subplots(figsize=self.style_config.base_style['figure_size'])
        
        # Setup map axes
        title = f"{model_name} - {self.municipality.title()}"
        ax = self.setup_map_axes(ax, title)
        
        # Plot municipality boundary first
        self.plot_municipality_boundary(ax)
        
        # Plot model areas if requested
        if show_areas:
            self._plot_model_areas(ax, gdf, model_type, colors, 
                                 show_population, population_column)
        
        # Plot nodes if requested
        if show_nodes:
            self._plot_model_nodes(ax, gdf, colors, 
                                 show_population, population_column)
        
        # Add labels if requested
        if show_labels:
            self._add_node_labels(ax, gdf)
        
        # Add legend
        legend_elements = self._create_legend_elements(model_name, model_type, 
                                                     show_nodes, show_areas, 
                                                     show_population)
        if legend_elements:
            self.add_legend(ax, legend_elements)
        
        # Add population colorbar if showing population
        if show_population and population_column in gdf.columns:
            self._add_population_colorbar(fig, ax, gdf, population_column, model_type)
        
        # Set axis limits based on data
        self._set_axis_limits(ax, gdf)
        
        plt.tight_layout()
        
        logger.info(f"Created single model visualization for '{model_name}'")
        return fig
    
    def _plot_model_areas(self, ax: plt.Axes, gdf: gpd.GeoDataFrame, 
                         model_type: ModelType, colors, 
                         show_population: bool, population_column: str) -> None:
        """Plot model areas/regions."""
        try:
            if model_type == ModelType.CENTROID and 'area_geometry' in gdf.columns:
                # Plot circular areas for centroids
                area_gdf = gpd.GeoDataFrame(gdf, geometry='area_geometry')
                self._plot_areas_with_population(ax, area_gdf, colors, 
                                               show_population, population_column)
                
            elif model_type == ModelType.KMEANS:
                # Plot Voronoi regions
                self._plot_areas_with_population(ax, gdf, colors, 
                                               show_population, population_column)
                
            elif model_type == ModelType.SCHAC2:
                # For SCHAC2, create approximate areas or use existing geometry
                if hasattr(gdf, 'geometry') and not gdf.geometry.empty:
                    self._plot_areas_with_population(ax, gdf, colors, 
                                                   show_population, population_column)
                
            elif model_type == ModelType.DASYMETRIC:
                # Plot dasymetric parcels if not too complex
                if len(gdf) < 1000:  # Avoid plotting too many small parcels
                    self._plot_areas_with_population(ax, gdf, colors, 
                                                   show_population, population_column)
                else:
                    logger.info("Skipping dasymetric areas (too many parcels for clear visualization)")
                    
        except Exception as e:
            logger.warning(f"Error plotting model areas: {str(e)}")
    
    def _plot_areas_with_population(self, ax: plt.Axes, gdf: gpd.GeoDataFrame,
                                  colors, show_population: bool, 
                                  population_column: str) -> None:
        """Plot areas with optional population coloring."""
        if show_population and population_column in gdf.columns:
            # Color by population
            vmin, vmax, cmap = self.style_config.get_population_color_scale(
                gdf[population_column].tolist(), 
                self.models_data[self.current_model]['type']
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
            # Uniform coloring
            gdf.plot(ax=ax,
                    facecolor=colors.primary_color,
                    alpha=colors.fill_alpha,
                    edgecolor=colors.boundary_color,
                    linewidth=colors.line_width)
    
    def _plot_model_nodes(self, ax: plt.Axes, gdf: gpd.GeoDataFrame,
                         colors, show_population: bool, 
                         population_column: str) -> None:
        """Plot model nodes/centroids."""
        try:
            # Extract coordinates
            if hasattr(gdf, 'geometry'):
                # Use geometry centroids
                centroids = gdf.geometry.centroid
                x_coords = centroids.x.tolist()
                y_coords = centroids.y.tolist()
            else:
                # Use coordinate columns
                x_coords = gdf.get('centroid_x', gdf.get('x', [])).tolist()
                y_coords = gdf.get('centroid_y', gdf.get('y', [])).tolist()
            
            if not x_coords or not y_coords:
                logger.warning("No coordinate data found for nodes")
                return
            
            # Plot nodes
            if show_population and population_column in gdf.columns:
                # Size nodes by population
                populations = gdf[population_column].values
                # Normalize sizes
                min_size = colors.node_size * 0.5
                max_size = colors.node_size * 2.0
                sizes = min_size + (max_size - min_size) * (populations - populations.min()) / (populations.max() - populations.min() + 1e-10)
                
                scatter = ax.scatter(x_coords, y_coords,
                                   s=sizes,
                                   c=populations,
                                   cmap=self.style_config.get_colormap(
                                       self.models_data[self.current_model]['type']
                                   ),
                                   alpha=0.8,
                                   edgecolors='white',
                                   linewidth=1,
                                   zorder=5)
            else:
                # Uniform node styling
                ax.scatter(x_coords, y_coords,
                          s=colors.node_size,
                          c=colors.node_color,
                          alpha=0.8,
                          edgecolors='white',
                          linewidth=1,
                          zorder=5)
                
        except Exception as e:
            logger.warning(f"Error plotting model nodes: {str(e)}")
    
    def _add_node_labels(self, ax: plt.Axes, gdf: gpd.GeoDataFrame) -> None:
        """Add labels to nodes."""
        try:
            # Get coordinates and labels
            if hasattr(gdf, 'geometry'):
                centroids = gdf.geometry.centroid
                x_coords = centroids.x.tolist()
                y_coords = centroids.y.tolist()
            else:
                x_coords = gdf.get('centroid_x', gdf.get('x', [])).tolist()
                y_coords = gdf.get('centroid_y', gdf.get('y', [])).tolist()
            
            # Use node_id or index as labels
            labels = gdf.get('node_id', gdf.index).tolist()
            
            for i, (x, y, label) in enumerate(zip(x_coords, y_coords, labels)):
                ax.annotate(str(label), (x, y),
                           xytext=(5, 5), textcoords='offset points',
                           fontsize=8, ha='left', va='bottom',
                           bbox=dict(boxstyle='round,pad=0.3', 
                                   facecolor='white', alpha=0.7))
                
        except Exception as e:
            logger.warning(f"Error adding node labels: {str(e)}")
    
    def _create_legend_elements(self, model_name: str, model_type: ModelType,
                              show_nodes: bool, show_areas: bool,
                              show_population: bool) -> List[Dict]:
        """Create legend elements for the visualization."""
        elements = []
        colors = self.style_config.get_model_colors(model_type)
        
        if show_areas:
            elements.append({
                'color': colors.primary_color,
                'alpha': colors.fill_alpha,
                'label': f'{model_name} Areas',
                'linestyle': '-',
                'linewidth': colors.line_width
            })
        
        if show_nodes:
            elements.append({
                'color': colors.node_color,
                'marker': 'o',
                'markersize': 8,
                'label': f'{model_name} Nodes',
                'linestyle': 'None'
            })
        
        # Municipality boundary
        elements.append({
            'color': self.style_config.base_style['municipality_boundary_color'],
            'linewidth': self.style_config.base_style['municipality_boundary_width'],
            'label': f'{self.municipality.title()} Boundary',
            'linestyle': '-'
        })
        
        return elements
    
    def _add_population_colorbar(self, fig: plt.Figure, ax: plt.Axes,
                               gdf: gpd.GeoDataFrame, population_column: str,
                               model_type: ModelType) -> None:
        """Add population colorbar to the figure."""
        try:
            populations = gdf[population_column].values
            vmin, vmax, cmap = self.style_config.get_population_color_scale(
                populations.tolist(), model_type
            )
            
            # Create colorbar
            sm = plt.cm.ScalarMappable(cmap=cmap, 
                                     norm=plt.Normalize(vmin=vmin, vmax=vmax))
            sm.set_array([])
            
            cbar = fig.colorbar(sm, ax=ax, shrink=0.8, aspect=20)
            cbar.set_label('Population', rotation=270, labelpad=20)
            
        except Exception as e:
            logger.warning(f"Error adding population colorbar: {str(e)}")
    
    def _set_axis_limits(self, ax: plt.Axes, gdf: gpd.GeoDataFrame) -> None:
        """Set appropriate axis limits based on data."""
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
    
    def save_model_visualization(self, model_name: str, **kwargs) -> str:
        """
        Create and save visualization for a model.
        
        Args:
            model_name: Name of the model to visualize
            **kwargs: Visualization parameters
            
        Returns:
            str: Path to saved visualization
        """
        fig = self.create_visualization(model_name, **kwargs)
        
        # Generate filename
        filename = f"{self.municipality}_{model_name.lower().replace(' ', '_')}_single_model"
        
        # Save visualization
        output_path = self.save_visualization(fig, filename)
        
        plt.close(fig)
        return output_path
