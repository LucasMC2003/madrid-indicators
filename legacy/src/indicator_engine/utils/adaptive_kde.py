"""
Adaptive KDE Module

Implements adaptive Kernel Density Estimation with Standard Deviational Ellipse
for node-based models in the evaluation framework.
"""

import logging
from typing import Tuple, List, Optional, Dict, Any
from dataclasses import dataclass
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon, Point
from scipy.stats import multivariate_normal
from scipy.spatial.distance import pdist, squareform
import math


@dataclass
class EllipseParameters:
    """Parameters defining a Standard Deviational Ellipse"""
    center_x: float
    center_y: float
    semi_major: float
    semi_minor: float
    rotation_angle: float  # in radians
    area: float


class StandardDeviationalEllipse:
    """
    Calculates Standard Deviational Ellipse (SDE) for spatial point distributions.
    
    The SDE summarizes the spatial dispersion and orientation of points within
    a cluster, providing parameters for adaptive elliptical kernels.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def calculate_sde(self, points: List[Tuple[float, float]], 
                     weights: Optional[List[float]] = None) -> EllipseParameters:
        """
        Calculate Standard Deviational Ellipse for a set of points.
        
        Args:
            points: List of (x, y) coordinate tuples
            weights: Optional weights for each point (e.g., population)
            
        Returns:
            EllipseParameters defining the ellipse
        """
        if len(points) < 2:
            raise ValueError("Need at least 2 points to calculate SDE")
        
        points_array = np.array(points)
        
        if weights is None:
            weights = np.ones(len(points))
        else:
            weights = np.array(weights)
        
        # Normalize weights
        weights = weights / np.sum(weights)
        
        # Calculate weighted centroid
        center_x = np.sum(weights * points_array[:, 0])
        center_y = np.sum(weights * points_array[:, 1])
        
        # Calculate deviations from centroid
        dx = points_array[:, 0] - center_x
        dy = points_array[:, 1] - center_y
        
        # Calculate weighted variance and covariance
        var_x = np.sum(weights * dx**2)
        var_y = np.sum(weights * dy**2)
        cov_xy = np.sum(weights * dx * dy)
        
        # Calculate eigenvalues and eigenvectors of covariance matrix
        cov_matrix = np.array([[var_x, cov_xy], [cov_xy, var_y]])
        eigenvals, eigenvecs = np.linalg.eigh(cov_matrix)
        
        # Sort by eigenvalue (largest first)
        sort_indices = np.argsort(eigenvals)[::-1]
        eigenvals = eigenvals[sort_indices]
        eigenvecs = eigenvecs[:, sort_indices]
        
        # Calculate semi-axes lengths (standard deviations)
        semi_major = np.sqrt(eigenvals[0])
        semi_minor = np.sqrt(eigenvals[1])
        
        # Calculate rotation angle (angle of major axis)
        rotation_angle = np.arctan2(eigenvecs[1, 0], eigenvecs[0, 0])
        
        # Calculate ellipse area
        area = np.pi * semi_major * semi_minor
        
        return EllipseParameters(
            center_x=center_x,
            center_y=center_y,
            semi_major=semi_major,
            semi_minor=semi_minor,
            rotation_angle=rotation_angle,
            area=area
        )
    
    def calculate_sde_from_polygon(self, polygon: Polygon, 
                                  sample_points: int = 100) -> EllipseParameters:
        """
        Calculate SDE from polygon by sampling points within it.
        
        Args:
            polygon: Shapely polygon geometry
            sample_points: Number of points to sample within polygon
            
        Returns:
            EllipseParameters defining the ellipse
        """
        # Get polygon bounds
        minx, miny, maxx, maxy = polygon.bounds
        
        # Generate random points within bounding box
        points_in_polygon = []
        attempts = 0
        max_attempts = sample_points * 10
        
        while len(points_in_polygon) < sample_points and attempts < max_attempts:
            x = np.random.uniform(minx, maxx)
            y = np.random.uniform(miny, maxy)
            point = Point(x, y)
            
            if polygon.contains(point):
                points_in_polygon.append((x, y))
            
            attempts += 1
        
        if len(points_in_polygon) < 2:
            # Fallback: use polygon centroid and bounds
            centroid = polygon.centroid
            width = maxx - minx
            height = maxy - miny
            
            return EllipseParameters(
                center_x=centroid.x,
                center_y=centroid.y,
                semi_major=max(width, height) / 4,
                semi_minor=min(width, height) / 4,
                rotation_angle=0.0,
                area=polygon.area
            )
        
        return self.calculate_sde(points_in_polygon)


class AdaptiveKDE:
    """
    Adaptive Kernel Density Estimation using elliptical kernels.
    
    Creates smooth density surfaces from discrete nodes using kernels whose
    shape and orientation are adapted to the underlying cluster geometry.
    """
    
    def __init__(self, bandwidth_factor: float = 1.0, min_bandwidth: float = 100.0):
        """
        Initialize Adaptive KDE.
        
        Args:
            bandwidth_factor: Multiplier for automatic bandwidth calculation
            min_bandwidth: Minimum bandwidth to prevent overly narrow kernels
        """
        self.bandwidth_factor = bandwidth_factor
        self.min_bandwidth = min_bandwidth
        self.logger = logging.getLogger(__name__)
    
    def generate_kde_surface(self,
                           nodes_data: List[Dict[str, Any]],
                           grid_x: np.ndarray,
                           grid_y: np.ndarray,
                           use_adaptive_kernels: bool = True) -> np.ndarray:
        """
        Generate KDE surface from node data.
        
        Args:
            nodes_data: List of node dictionaries with keys:
                       - 'geometry': Point or Polygon geometry
                       - 'population': Population weight
                       - 'cluster_id': Optional cluster identifier
            grid_x: 1D array of x coordinates for output grid
            grid_y: 1D array of y coordinates for output grid
            use_adaptive_kernels: Whether to use adaptive elliptical kernels
            
        Returns:
            2D array representing density surface
        """
        if not nodes_data:
            raise ValueError("No node data provided")
        
        # Create output grid
        X, Y = np.meshgrid(grid_x, grid_y)
        surface = np.zeros_like(X, dtype=float)
        
        self.logger.info(f"Generating KDE surface for {len(nodes_data)} nodes on {X.shape} grid")
        
        # Group nodes by cluster if cluster_id is available
        if use_adaptive_kernels and 'cluster_id' in nodes_data[0]:
            clusters = self._group_by_cluster(nodes_data)
            
            for cluster_id, cluster_nodes in clusters.items():
                cluster_surface = self._generate_cluster_kde(cluster_nodes, X, Y)
                surface += cluster_surface
        else:
            # Use individual kernels for each node
            for node in nodes_data:
                node_surface = self._generate_node_kde(node, X, Y, use_adaptive_kernels)
                surface += node_surface
        
        return surface
    
    def _group_by_cluster(self, nodes_data: List[Dict[str, Any]]) -> Dict[Any, List[Dict[str, Any]]]:
        """Group nodes by cluster ID"""
        clusters = {}
        
        for node in nodes_data:
            cluster_id = node.get('cluster_id', 0)
            if cluster_id not in clusters:
                clusters[cluster_id] = []
            clusters[cluster_id].append(node)
        
        return clusters
    
    def _generate_cluster_kde(self, cluster_nodes: List[Dict[str, Any]], 
                            X: np.ndarray, Y: np.ndarray) -> np.ndarray:
        """Generate KDE surface for a single cluster using adaptive kernel"""
        
        # Extract points and weights
        points = []
        weights = []
        
        for node in cluster_nodes:
            geom = node['geometry']
            if isinstance(geom, Point):
                points.append((geom.x, geom.y))
            elif isinstance(geom, Polygon):
                centroid = geom.centroid
                points.append((centroid.x, centroid.y))
            else:
                continue
            
            weights.append(node.get('population', 1.0))
        
        if len(points) < 2:
            # Fallback to individual node KDE
            surface = np.zeros_like(X, dtype=float)
            for node in cluster_nodes:
                node_surface = self._generate_node_kde(node, X, Y, use_adaptive_kernels=False)
                surface += node_surface
            return surface
        
        # Calculate Standard Deviational Ellipse
        sde_calc = StandardDeviationalEllipse()
        ellipse_params = sde_calc.calculate_sde(points, weights)
        
        # Apply bandwidth factor and minimum bandwidth
        bandwidth_major = max(ellipse_params.semi_major * self.bandwidth_factor, self.min_bandwidth)
        bandwidth_minor = max(ellipse_params.semi_minor * self.bandwidth_factor, self.min_bandwidth)
        
        # Create covariance matrix for elliptical kernel
        cos_theta = np.cos(ellipse_params.rotation_angle)
        sin_theta = np.sin(ellipse_params.rotation_angle)
        
        # Rotation matrix
        R = np.array([[cos_theta, -sin_theta], [sin_theta, cos_theta]])
        
        # Diagonal covariance matrix in principal axes
        cov_diag = np.array([[bandwidth_major**2, 0], [0, bandwidth_minor**2]])
        
        # Rotated covariance matrix
        cov_matrix = R @ cov_diag @ R.T
        
        # Generate surface using multivariate normal
        surface = np.zeros_like(X, dtype=float)
        
        # Calculate total population for normalization
        total_population = sum(weights)
        
        # Create grid points
        grid_points = np.column_stack([X.ravel(), Y.ravel()])
        
        # Calculate density for each cluster node
        for i, (point, weight) in enumerate(zip(points, weights)):
            # Create multivariate normal distribution
            mvn = multivariate_normal(mean=point, cov=cov_matrix)
            
            # Calculate density at grid points
            density = mvn.pdf(grid_points)
            
            # Reshape and weight by population
            density_grid = density.reshape(X.shape)
            surface += density_grid * (weight / total_population)
        
        return surface
    
    def _generate_node_kde(self, node: Dict[str, Any], X: np.ndarray, Y: np.ndarray,
                          use_adaptive_kernels: bool = True) -> np.ndarray:
        """Generate KDE surface for a single node"""
        
        geom = node['geometry']
        population = node.get('population', 1.0)
        
        if population <= 0:
            return np.zeros_like(X, dtype=float)
        
        # Get node center point
        if isinstance(geom, Point):
            center = (geom.x, geom.y)
            
            if use_adaptive_kernels and hasattr(geom, 'bounds'):
                # Use geometry bounds to estimate bandwidth
                minx, miny, maxx, maxy = geom.bounds
                bandwidth_x = max((maxx - minx) / 4, self.min_bandwidth)
                bandwidth_y = max((maxy - miny) / 4, self.min_bandwidth)
            else:
                # Use fixed circular kernel
                bandwidth_x = bandwidth_y = self.min_bandwidth
                
        elif isinstance(geom, Polygon):
            center = (geom.centroid.x, geom.centroid.y)
            
            if use_adaptive_kernels:
                # Calculate SDE for polygon
                sde_calc = StandardDeviationalEllipse()
                ellipse_params = sde_calc.calculate_sde_from_polygon(geom)
                
                bandwidth_x = max(ellipse_params.semi_major * self.bandwidth_factor, self.min_bandwidth)
                bandwidth_y = max(ellipse_params.semi_minor * self.bandwidth_factor, self.min_bandwidth)
                rotation_angle = ellipse_params.rotation_angle
            else:
                # Use bounding box for bandwidth
                minx, miny, maxx, maxy = geom.bounds
                bandwidth_x = max((maxx - minx) / 4, self.min_bandwidth)
                bandwidth_y = max((maxy - miny) / 4, self.min_bandwidth)
                rotation_angle = 0.0
        else:
            return np.zeros_like(X, dtype=float)
        
        # Create covariance matrix
        if use_adaptive_kernels and 'rotation_angle' in locals():
            cos_theta = np.cos(rotation_angle)
            sin_theta = np.sin(rotation_angle)
            
            R = np.array([[cos_theta, -sin_theta], [sin_theta, cos_theta]])
            cov_diag = np.array([[bandwidth_x**2, 0], [0, bandwidth_y**2]])
            cov_matrix = R @ cov_diag @ R.T
        else:
            cov_matrix = np.array([[bandwidth_x**2, 0], [0, bandwidth_y**2]])
        
        # Create multivariate normal distribution
        mvn = multivariate_normal(mean=center, cov=cov_matrix)
        
        # Calculate density at grid points
        grid_points = np.column_stack([X.ravel(), Y.ravel()])
        density = mvn.pdf(grid_points)
        
        # Reshape and weight by population
        density_grid = density.reshape(X.shape)
        
        return density_grid * population
    
    def estimate_bandwidth(self, points: List[Tuple[float, float]], 
                          method: str = 'scott') -> float:
        """
        Estimate optimal bandwidth for KDE.
        
        Args:
            points: List of (x, y) coordinate tuples
            method: Bandwidth estimation method ('scott', 'silverman', 'manual')
            
        Returns:
            Estimated bandwidth value
        """
        if len(points) < 2:
            return self.min_bandwidth
        
        points_array = np.array(points)
        n = len(points)
        
        if method == 'scott':
            # Scott's rule: n^(-1/(d+4)) where d is dimension
            bandwidth = n ** (-1.0 / 6.0)  # d=2 for 2D
            
        elif method == 'silverman':
            # Silverman's rule
            std_x = np.std(points_array[:, 0])
            std_y = np.std(points_array[:, 1])
            avg_std = (std_x + std_y) / 2
            bandwidth = avg_std * (4.0 / (3.0 * n)) ** (1.0 / 5.0)
            
        else:
            # Manual bandwidth based on point spread
            distances = pdist(points_array)
            bandwidth = np.median(distances) / 4
        
        # Apply bandwidth factor and minimum
        bandwidth *= self.bandwidth_factor
        bandwidth = max(bandwidth, self.min_bandwidth)
        
        return bandwidth
