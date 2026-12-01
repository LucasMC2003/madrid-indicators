"""
Spatial interpolation engine for generating continuous indicator surfaces.

This module provides various interpolation methods to convert point-based indicator
values into continuous spatial surfaces for visualization.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.spatial.distance import cdist
from scipy.interpolate import griddata, Rbf
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel as C
from enum import Enum
from typing import Tuple, Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class InterpolationMethod(Enum):
    """Available spatial interpolation methods."""
    IDW = "inverse_distance_weighting"
    KRIGING = "kriging"
    RBF = "radial_basis_function"
    SPLINE = "spline"
    LINEAR = "linear"
    CUBIC = "cubic"


class InterpolationEngine:
    """
    Engine for spatial interpolation of indicator values.
    
    Converts discrete point-based indicator measurements into continuous
    spatial surfaces using various interpolation techniques.
    """
    
    def __init__(self, method: InterpolationMethod = InterpolationMethod.IDW,
                 grid_resolution: int = 100, **kwargs):
        """
        Initialize interpolation engine.
        
        Args:
            method: Interpolation method to use
            grid_resolution: Resolution of output grid (NxN)
            **kwargs: Method-specific parameters
        """
        self.method = method
        self.grid_resolution = grid_resolution
        self.parameters = kwargs
        
        # Default parameters for each method
        self.default_params = {
            InterpolationMethod.IDW: {'power': 2.0, 'smoothing': 0.0},
            InterpolationMethod.KRIGING: {'length_scale': 1000.0, 'noise_level': 0.1},
            InterpolationMethod.RBF: {'function': 'multiquadric', 'epsilon': 1.0},
            InterpolationMethod.SPLINE: {'smooth': 0.0},
            InterpolationMethod.LINEAR: {},
            InterpolationMethod.CUBIC: {}
        }
        
        # Merge default parameters with user parameters
        if method in self.default_params:
            self.parameters = {**self.default_params[method], **self.parameters}
        
        logger.info(f"Initialized interpolation engine with method: {method.value}")
    
    def interpolate_surface(self, points_data: pd.DataFrame,
                          indicator_column: str,
                          x_col: str = 'x', y_col: str = 'y',
                          bounds: Optional[Tuple[float, float, float, float]] = None
                          ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate interpolated surface from point data.
        
        Args:
            points_data: DataFrame with point coordinates and indicator values
            indicator_column: Column name containing indicator values
            x_col: Column name for x coordinates
            y_col: Column name for y coordinates
            bounds: Optional bounds (xmin, ymin, xmax, ymax)
            
        Returns:
            Tuple of (X_grid, Y_grid, Z_surface) arrays
        """
        try:
            # Extract coordinates and values
            points = points_data[[x_col, y_col]].values
            values = points_data[indicator_column].values
            
            # Remove NaN values
            valid_mask = ~(np.isnan(values) | np.isnan(points).any(axis=1))
            points = points[valid_mask]
            values = values[valid_mask]
            
            if len(points) < 3:
                raise ValueError(f"Need at least 3 valid points for interpolation, got {len(points)}")
            
            # Determine bounds
            if bounds is None:
                xmin, ymin = points.min(axis=0)
                xmax, ymax = points.max(axis=0)
                
                # Add 5% buffer
                x_range = xmax - xmin
                y_range = ymax - ymin
                xmin -= 0.05 * x_range
                xmax += 0.05 * x_range
                ymin -= 0.05 * y_range
                ymax += 0.05 * y_range
            else:
                xmin, ymin, xmax, ymax = bounds
            
            # Create interpolation grid
            x_grid = np.linspace(xmin, xmax, self.grid_resolution)
            y_grid = np.linspace(ymin, ymax, self.grid_resolution)
            X_grid, Y_grid = np.meshgrid(x_grid, y_grid)
            grid_points = np.column_stack([X_grid.ravel(), Y_grid.ravel()])
            
            # Perform interpolation based on method
            if self.method == InterpolationMethod.IDW:
                Z_surface = self._idw_interpolation(points, values, grid_points)
            elif self.method == InterpolationMethod.KRIGING:
                Z_surface = self._kriging_interpolation(points, values, grid_points)
            elif self.method == InterpolationMethod.RBF:
                Z_surface = self._rbf_interpolation(points, values, grid_points)
            elif self.method == InterpolationMethod.SPLINE:
                Z_surface = self._spline_interpolation(points, values, grid_points)
            elif self.method == InterpolationMethod.LINEAR:
                Z_surface = self._scipy_interpolation(points, values, grid_points, 'linear')
            elif self.method == InterpolationMethod.CUBIC:
                Z_surface = self._scipy_interpolation(points, values, grid_points, 'cubic')
            else:
                raise ValueError(f"Unsupported interpolation method: {self.method}")
            
            # Reshape to grid
            Z_surface = Z_surface.reshape(X_grid.shape)
            
            logger.info(f"Generated {self.grid_resolution}x{self.grid_resolution} interpolated surface")
            logger.info(f"Surface value range: {Z_surface.min():.6f} - {Z_surface.max():.6f}")
            
            return X_grid, Y_grid, Z_surface
            
        except Exception as e:
            logger.error(f"Error during interpolation: {str(e)}")
            raise
    
    def _idw_interpolation(self, points: np.ndarray, values: np.ndarray, 
                          grid_points: np.ndarray) -> np.ndarray:
        """Inverse Distance Weighting interpolation."""
        power = self.parameters.get('power', 2.0)
        smoothing = self.parameters.get('smoothing', 0.0)
        
        # Calculate distances
        distances = cdist(grid_points, points)
        
        # Avoid division by zero
        distances = np.maximum(distances, smoothing)
        
        # Calculate weights
        weights = 1.0 / (distances ** power)
        
        # Normalize weights
        weights_sum = weights.sum(axis=1)
        weights = weights / weights_sum[:, np.newaxis]
        
        # Interpolate
        interpolated = (weights * values).sum(axis=1)
        
        return interpolated
    
    def _kriging_interpolation(self, points: np.ndarray, values: np.ndarray,
                             grid_points: np.ndarray) -> np.ndarray:
        """Gaussian Process (Kriging) interpolation."""
        length_scale = self.parameters.get('length_scale', 1000.0)
        noise_level = self.parameters.get('noise_level', 0.1)
        
        # Define kernel
        kernel = C(1.0, (1e-3, 1e3)) * RBF(length_scale, (1e2, 1e4))
        
        # Fit Gaussian Process
        gp = GaussianProcessRegressor(
            kernel=kernel,
            alpha=noise_level,
            n_restarts_optimizer=3,
            normalize_y=True
        )
        
        gp.fit(points, values)
        
        # Predict
        interpolated, _ = gp.predict(grid_points, return_std=False)
        
        return interpolated
    
    def _rbf_interpolation(self, points: np.ndarray, values: np.ndarray,
                          grid_points: np.ndarray) -> np.ndarray:
        """Radial Basis Function interpolation."""
        function = self.parameters.get('function', 'multiquadric')
        epsilon = self.parameters.get('epsilon', 1.0)
        
        # Create RBF interpolator
        rbf = Rbf(points[:, 0], points[:, 1], values, 
                 function=function, epsilon=epsilon)
        
        # Interpolate
        interpolated = rbf(grid_points[:, 0], grid_points[:, 1])
        
        return interpolated
    
    def _spline_interpolation(self, points: np.ndarray, values: np.ndarray,
                            grid_points: np.ndarray) -> np.ndarray:
        """Thin plate spline interpolation."""
        smooth = self.parameters.get('smooth', 0.0)
        
        # Use RBF with thin plate spline
        rbf = Rbf(points[:, 0], points[:, 1], values, 
                 function='thin_plate', smooth=smooth)
        
        interpolated = rbf(grid_points[:, 0], grid_points[:, 1])
        
        return interpolated
    
    def _scipy_interpolation(self, points: np.ndarray, values: np.ndarray,
                           grid_points: np.ndarray, method: str) -> np.ndarray:
        """SciPy griddata interpolation."""
        interpolated = griddata(
            points, values, grid_points, 
            method=method, fill_value=np.nan
        )
        
        # Handle NaN values by using nearest neighbor
        nan_mask = np.isnan(interpolated)
        if nan_mask.any():
            nearest_values = griddata(
                points, values, grid_points[nan_mask], 
                method='nearest'
            )
            interpolated[nan_mask] = nearest_values
        
        return interpolated
    
    def get_interpolation_info(self) -> Dict[str, Any]:
        """
        Get information about the interpolation configuration.
        
        Returns:
            Dictionary with interpolation parameters and metadata
        """
        return {
            'method': self.method.value,
            'grid_resolution': self.grid_resolution,
            'parameters': self.parameters,
            'description': self._get_method_description()
        }
    
    def _get_method_description(self) -> str:
        """Get description of the current interpolation method."""
        descriptions = {
            InterpolationMethod.IDW: "Inverse Distance Weighting - weights decrease with distance",
            InterpolationMethod.KRIGING: "Gaussian Process Regression - statistical interpolation",
            InterpolationMethod.RBF: "Radial Basis Functions - smooth interpolation",
            InterpolationMethod.SPLINE: "Thin Plate Splines - minimal curvature surface",
            InterpolationMethod.LINEAR: "Linear interpolation - piecewise linear surface",
            InterpolationMethod.CUBIC: "Cubic interpolation - smooth cubic surface"
        }
        return descriptions.get(self.method, "Unknown interpolation method")
