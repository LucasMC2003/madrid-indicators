"""
Interpolation Utilities Module

Provides spatial interpolation methods for surface generation,
particularly Inverse Distance Weighting (IDW) for continuous surface creation.
"""

import logging
from typing import List, Tuple, Optional, Union
import numpy as np
from scipy.spatial.distance import cdist


class IDWInterpolator:
    """
    Inverse Distance Weighting (IDW) interpolator for spatial data.
    
    IDW is a deterministic spatial interpolation method that estimates values
    at unsampled locations using a weighted average of known values, where
    weights are inversely proportional to distances.
    
    Mathematical formulation:
    Z(x) = Σ(wi * zi) / Σ(wi)
    where wi = 1 / d(x, xi)^p
    """
    
    def __init__(self, power: float = 2.0, smoothing: float = 0.0, 
                 max_distance: Optional[float] = None, min_points: int = 1):
        """
        Initialize IDW interpolator.
        
        Args:
            power: Power parameter (higher values give more weight to closer points)
            smoothing: Smoothing parameter to avoid division by zero
            max_distance: Maximum distance for point influence (None = no limit)
            min_points: Minimum number of points required for interpolation
        """
        self.power = power
        self.smoothing = smoothing
        self.max_distance = max_distance
        self.min_points = min_points
        self.logger = logging.getLogger(__name__)
    
    def interpolate_points(self, 
                          known_points: List[Tuple[float, float]],
                          known_values: List[float],
                          query_points: List[Tuple[float, float]]) -> np.ndarray:
        """
        Interpolate values at query points using IDW.
        
        Args:
            known_points: List of (x, y) coordinates with known values
            known_values: List of values at known points
            query_points: List of (x, y) coordinates to interpolate
            
        Returns:
            Array of interpolated values at query points
        """
        known_points = np.array(known_points)
        known_values = np.array(known_values)
        query_points = np.array(query_points)
        
        if len(known_points) != len(known_values):
            raise ValueError("Number of known points must match number of known values")
        
        if len(known_points) < self.min_points:
            raise ValueError(f"Need at least {self.min_points} known points for interpolation")
        
        # Calculate distances between query points and known points
        distances = cdist(query_points, known_points)
        
        # Apply maximum distance constraint if specified
        if self.max_distance is not None:
            distances = np.where(distances > self.max_distance, np.inf, distances)
        
        # Add smoothing to avoid division by zero
        distances = distances + self.smoothing
        
        # Calculate weights (inverse distance with power)
        with np.errstate(divide='ignore', invalid='ignore'):
            weights = 1.0 / np.power(distances, self.power)
        
        # Handle infinite weights (exact matches)
        weights = np.where(np.isinf(weights), 1e10, weights)
        
        # Handle cases where no points are within max_distance
        valid_weights = np.isfinite(weights) & (weights > 0)
        
        interpolated_values = np.full(len(query_points), np.nan)
        
        for i in range(len(query_points)):
            valid_mask = valid_weights[i]
            
            if np.any(valid_mask):
                point_weights = weights[i, valid_mask]
                point_values = known_values[valid_mask]
                
                # IDW formula: weighted average
                weighted_sum = np.sum(point_weights * point_values)
                weight_sum = np.sum(point_weights)
                
                if weight_sum > 0:
                    interpolated_values[i] = weighted_sum / weight_sum
        
        return interpolated_values
    
    def interpolate_grid(self,
                        points: List[Tuple[float, float]],
                        values: List[float],
                        grid_x: np.ndarray,
                        grid_y: np.ndarray) -> np.ndarray:
        """
        Interpolate values on a regular grid using IDW.
        
        Args:
            points: List of (x, y) coordinates with known values
            values: List of values at known points
            grid_x: 1D array of x coordinates for output grid
            grid_y: 1D array of y coordinates for output grid
            
        Returns:
            2D array of interpolated values on grid
        """
        # Create meshgrid
        X, Y = np.meshgrid(grid_x, grid_y)
        
        # Flatten grid coordinates for interpolation
        query_points = list(zip(X.ravel(), Y.ravel()))
        
        # Perform interpolation
        interpolated_flat = self.interpolate_points(points, values, query_points)
        
        # Reshape back to grid
        interpolated_grid = interpolated_flat.reshape(X.shape)
        
        return interpolated_grid
    
    def interpolate_bounds(self,
                          points: List[Tuple[float, float]],
                          values: List[float],
                          bounds: Tuple[float, float, float, float],
                          resolution: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Interpolate values within specified bounds at given resolution.
        
        Args:
            points: List of (x, y) coordinates with known values
            values: List of values at known points
            bounds: (x_min, y_min, x_max, y_max) bounding box
            resolution: Grid resolution in map units
            
        Returns:
            Tuple of (interpolated_grid, x_coords, y_coords)
        """
        x_min, y_min, x_max, y_max = bounds
        
        # Create coordinate arrays
        x_coords = np.arange(x_min, x_max + resolution, resolution)
        y_coords = np.arange(y_min, y_max + resolution, resolution)
        
        # Perform interpolation
        interpolated_grid = self.interpolate_grid(points, values, x_coords, y_coords)
        
        return interpolated_grid, x_coords, y_coords


class RBFInterpolator:
    """
    Radial Basis Function (RBF) interpolator as alternative to IDW.
    
    Uses radial basis functions for smooth interpolation with different
    basis function options.
    """
    
    def __init__(self, function: str = 'multiquadric', epsilon: float = 1.0, smooth: float = 0.0):
        """
        Initialize RBF interpolator.
        
        Args:
            function: RBF function type ('multiquadric', 'inverse', 'gaussian', 'linear', 'cubic', 'quintic', 'thin_plate')
            epsilon: Shape parameter for RBF
            smooth: Smoothing parameter
        """
        self.function = function
        self.epsilon = epsilon
        self.smooth = smooth
        self.logger = logging.getLogger(__name__)
    
    def interpolate_points(self,
                          known_points: List[Tuple[float, float]],
                          known_values: List[float],
                          query_points: List[Tuple[float, float]]) -> np.ndarray:
        """
        Interpolate values at query points using RBF.
        
        Args:
            known_points: List of (x, y) coordinates with known values
            known_values: List of values at known points
            query_points: List of (x, y) coordinates to interpolate
            
        Returns:
            Array of interpolated values at query points
        """
        from scipy.interpolate import RBFInterpolator as ScipyRBF
        
        known_points = np.array(known_points)
        known_values = np.array(known_values)
        query_points = np.array(query_points)
        
        # Create RBF interpolator
        rbf = ScipyRBF(
            known_points, 
            known_values,
            kernel=self.function,
            epsilon=self.epsilon,
            smoothing=self.smooth
        )
        
        # Interpolate at query points
        interpolated_values = rbf(query_points)
        
        return interpolated_values
    
    def interpolate_grid(self,
                        points: List[Tuple[float, float]],
                        values: List[float],
                        grid_x: np.ndarray,
                        grid_y: np.ndarray) -> np.ndarray:
        """
        Interpolate values on a regular grid using RBF.
        
        Args:
            points: List of (x, y) coordinates with known values
            values: List of values at known points
            grid_x: 1D array of x coordinates for output grid
            grid_y: 1D array of y coordinates for output grid
            
        Returns:
            2D array of interpolated values on grid
        """
        # Create meshgrid
        X, Y = np.meshgrid(grid_x, grid_y)
        
        # Flatten grid coordinates for interpolation
        query_points = list(zip(X.ravel(), Y.ravel()))
        
        # Perform interpolation
        interpolated_flat = self.interpolate_points(points, values, query_points)
        
        # Reshape back to grid
        interpolated_grid = interpolated_flat.reshape(X.shape)
        
        return interpolated_grid


class KrigingInterpolator:
    """
    Simple Kriging interpolator for geostatistical interpolation.
    
    Note: This is a simplified implementation. For production use,
    consider using specialized geostatistics libraries like PyKrige.
    """
    
    def __init__(self, variogram_model: str = 'spherical', variogram_parameters: Optional[List[float]] = None):
        """
        Initialize Kriging interpolator.
        
        Args:
            variogram_model: Type of variogram model ('spherical', 'exponential', 'gaussian')
            variogram_parameters: Parameters for variogram model [sill, range, nugget]
        """
        self.variogram_model = variogram_model
        self.variogram_parameters = variogram_parameters or [1.0, 1000.0, 0.1]
        self.logger = logging.getLogger(__name__)
    
    def _spherical_variogram(self, h: np.ndarray) -> np.ndarray:
        """Spherical variogram model"""
        sill, range_param, nugget = self.variogram_parameters
        
        result = np.where(
            h <= range_param,
            nugget + (sill - nugget) * (1.5 * h / range_param - 0.5 * (h / range_param) ** 3),
            sill
        )
        
        return result
    
    def _exponential_variogram(self, h: np.ndarray) -> np.ndarray:
        """Exponential variogram model"""
        sill, range_param, nugget = self.variogram_parameters
        
        result = nugget + (sill - nugget) * (1 - np.exp(-3 * h / range_param))
        
        return result
    
    def _gaussian_variogram(self, h: np.ndarray) -> np.ndarray:
        """Gaussian variogram model"""
        sill, range_param, nugget = self.variogram_parameters
        
        result = nugget + (sill - nugget) * (1 - np.exp(-3 * (h / range_param) ** 2))
        
        return result
    
    def interpolate_points(self,
                          known_points: List[Tuple[float, float]],
                          known_values: List[float],
                          query_points: List[Tuple[float, float]]) -> np.ndarray:
        """
        Interpolate values at query points using Simple Kriging.
        
        Args:
            known_points: List of (x, y) coordinates with known values
            known_values: List of values at known points
            query_points: List of (x, y) coordinates to interpolate
            
        Returns:
            Array of interpolated values at query points
        """
        known_points = np.array(known_points)
        known_values = np.array(known_values)
        query_points = np.array(query_points)
        
        n_known = len(known_points)
        n_query = len(query_points)
        
        # Calculate distance matrix between known points
        distances_known = cdist(known_points, known_points)
        
        # Calculate variogram matrix
        if self.variogram_model == 'spherical':
            gamma_matrix = self._spherical_variogram(distances_known)
        elif self.variogram_model == 'exponential':
            gamma_matrix = self._exponential_variogram(distances_known)
        elif self.variogram_model == 'gaussian':
            gamma_matrix = self._gaussian_variogram(distances_known)
        else:
            raise ValueError(f"Unknown variogram model: {self.variogram_model}")
        
        # Add Lagrange multiplier row/column
        A = np.zeros((n_known + 1, n_known + 1))
        A[:n_known, :n_known] = gamma_matrix
        A[n_known, :n_known] = 1
        A[:n_known, n_known] = 1
        
        interpolated_values = np.zeros(n_query)
        
        for i, query_point in enumerate(query_points):
            # Calculate distances from query point to known points
            distances_query = cdist([query_point], known_points)[0]
            
            # Calculate variogram values
            if self.variogram_model == 'spherical':
                gamma_query = self._spherical_variogram(distances_query)
            elif self.variogram_model == 'exponential':
                gamma_query = self._exponential_variogram(distances_query)
            elif self.variogram_model == 'gaussian':
                gamma_query = self._gaussian_variogram(distances_query)
            
            # Set up right-hand side
            b = np.zeros(n_known + 1)
            b[:n_known] = gamma_query
            b[n_known] = 1
            
            # Solve for weights
            try:
                weights = np.linalg.solve(A, b)
                
                # Calculate interpolated value
                interpolated_values[i] = np.sum(weights[:n_known] * known_values)
            except np.linalg.LinAlgError:
                # Fallback to IDW if matrix is singular
                self.logger.warning(f"Singular matrix at query point {i}, falling back to IDW")
                idw = IDWInterpolator(power=2.0)
                interpolated_values[i] = idw.interpolate_points(
                    known_points.tolist(), 
                    known_values.tolist(), 
                    [query_point.tolist()]
                )[0]
        
        return interpolated_values
