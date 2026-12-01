"""
Surface Normalizer Module - Phase 3

Applies Min-Max normalization to surfaces for pattern comparison in evaluation framework.
Ensures all surfaces are in [0,1] range for fair comparison using SSIM and other metrics.
"""

import logging
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
import numpy as np

from .surface_generator import SurfaceResult


@dataclass
class NormalizationResult:
    """Results of surface normalization process"""
    normalized_surface: np.ndarray
    original_range: Tuple[float, float]
    normalization_stats: Dict[str, float]
    processing_time: float


def proximity_to_accessibility(proximity_surface: np.ndarray) -> np.ndarray:
    """Build the objective surface F* = 1 - F'_ground_truth (thesis §4.3.5, phase 3).

    The proximity indicator is a mean distance in metres: low where services are
    close. It must be min-max normalized *before* inversion so that F* lies in
    [0, 1] and is comparable with normalized population surfaces.

    Args:
        proximity_surface: Interpolated k-NN mean distance surface, in metres.

    Returns:
        Accessibility surface in [0, 1], 1 where services are closest.
    """
    normalized = SurfaceNormalizer().normalize_surface(
        proximity_surface, method="minmax", preserve_zeros=False
    ).normalized_surface
    return 1.0 - normalized


class SurfaceNormalizer:
    """
    Normalizes surfaces using Min-Max scaling for pattern comparison.
    
    Mathematical formulation:
    p_normalized = (p - p_min) / (p_max - p_min)
    
    This transforms all surfaces to [0,1] range, enabling fair comparison
    of spatial patterns independent of absolute magnitude differences.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def normalize_surface(self, surface_array: np.ndarray, 
                         method: str = 'minmax',
                         preserve_zeros: bool = True) -> NormalizationResult:
        """
        Normalize a single surface array.
        
        Args:
            surface_array: Input surface array to normalize
            method: Normalization method ('minmax', 'zscore', 'robust')
            preserve_zeros: Whether to preserve zero values as zeros
            
        Returns:
            NormalizationResult with normalized surface and statistics
        """
        import time
        start_time = time.time()
        
        if surface_array.size == 0:
            raise ValueError("Cannot normalize empty surface array")
        
        # Handle NaN values
        finite_mask = np.isfinite(surface_array)
        if not np.any(finite_mask):
            raise ValueError("Surface contains no finite values")
        
        finite_values = surface_array[finite_mask]
        original_min = np.min(finite_values)
        original_max = np.max(finite_values)
        
        if method == 'minmax':
            normalized_array = self._minmax_normalize(
                surface_array, original_min, original_max, preserve_zeros
            )
        elif method == 'zscore':
            normalized_array = self._zscore_normalize(surface_array, finite_values)
        elif method == 'robust':
            normalized_array = self._robust_normalize(surface_array, finite_values)
        else:
            raise ValueError(f"Unknown normalization method: {method}")
        
        # Calculate normalization statistics
        normalized_finite = normalized_array[np.isfinite(normalized_array)]
        
        stats = {
            'method': method,
            'original_min': float(original_min),
            'original_max': float(original_max),
            'original_mean': float(np.mean(finite_values)),
            'original_std': float(np.std(finite_values)),
            'normalized_min': float(np.min(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'normalized_max': float(np.max(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'normalized_mean': float(np.mean(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'normalized_std': float(np.std(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'finite_ratio': float(np.sum(finite_mask) / surface_array.size),
            'zero_ratio': float(np.sum(surface_array == 0) / surface_array.size) if preserve_zeros else 0.0
        }
        
        processing_time = time.time() - start_time
        
        return NormalizationResult(
            normalized_surface=normalized_array,
            original_range=(original_min, original_max),
            normalization_stats=stats,
            processing_time=processing_time
        )
    
    def normalize_multiple_surfaces(self, surfaces: List[SurfaceResult],
                                   method: str = 'minmax',
                                   global_normalization: bool = False) -> List[NormalizationResult]:
        """
        Normalize multiple surfaces individually or using global min/max.
        
        Args:
            surfaces: List of SurfaceResult objects to normalize
            method: Normalization method
            global_normalization: Use global min/max across all surfaces (False = individual normalization)
            
        Returns:
            List of NormalizationResult objects
        
        Note: Individual normalization (global_normalization=False) is recommended for model comparison
        as each surface should be normalized based on its own value range for pattern analysis.
        """
        if not surfaces:
            return []
        
        self.logger.info(f"Normalizing {len(surfaces)} surfaces (global={global_normalization})")
        
        if global_normalization and method == 'minmax':
            # Calculate global min/max across all surfaces
            all_finite_values = []
            
            for surface in surfaces:
                # Ensure surface array is numeric
                surface_array = np.asarray(surface.surface_array, dtype=np.float64)
                finite_mask = np.isfinite(surface_array)
                if np.any(finite_mask):
                    all_finite_values.extend(surface_array[finite_mask].flatten())
            
            if not all_finite_values:
                raise ValueError("No finite values found across all surfaces")
            
            global_min = np.min(all_finite_values)
            global_max = np.max(all_finite_values)
            
            self.logger.info(f"Global normalization range: [{global_min:.6f}, {global_max:.6f}]")
            
            # Normalize each surface using global range
            results = []
            for surface in surfaces:
                normalized_array = self._minmax_normalize(
                    surface.surface_array, global_min, global_max, preserve_zeros=True
                )
                
                # Calculate statistics
                finite_mask = np.isfinite(surface.surface_array)
                finite_values = surface.surface_array[finite_mask] if np.any(finite_mask) else []
                normalized_finite = normalized_array[np.isfinite(normalized_array)]
                
                stats = {
                    'method': method,
                    'global_normalization': True,
                    'global_min': float(global_min),
                    'global_max': float(global_max),
                    'original_min': float(np.min(finite_values)) if len(finite_values) > 0 else 0.0,
                    'original_max': float(np.max(finite_values)) if len(finite_values) > 0 else 0.0,
                    'original_mean': float(np.mean(finite_values)) if len(finite_values) > 0 else 0.0,
                    'original_std': float(np.std(finite_values)) if len(finite_values) > 0 else 0.0,
                    'normalized_min': float(np.min(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
                    'normalized_max': float(np.max(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
                    'normalized_mean': float(np.mean(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
                    'normalized_std': float(np.std(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
                    'finite_ratio': float(np.sum(finite_mask) / surface.surface_array.size),
                    'zero_ratio': float(np.sum(surface.surface_array == 0) / surface.surface_array.size)
                }
                
                result = NormalizationResult(
                    normalized_surface=normalized_array,
                    original_range=(global_min, global_max),
                    normalization_stats=stats,
                    processing_time=0.0  # Batch processing time not tracked per surface
                )
                
                results.append(result)
            
            return results
        
        else:
            # Normalize each surface individually
            results = []
            for surface in surfaces:
                result = self.normalize_surface(surface.surface_array, method)
                results.append(result)
            
            return results
    
    def _minmax_normalize(self, array: np.ndarray, min_val: float, max_val: float,
                         preserve_zeros: bool = True) -> np.ndarray:
        """Apply Min-Max normalization"""
        
        if max_val == min_val:
            # Handle constant arrays
            return np.zeros_like(array, dtype=float)
        
        # Standard Min-Max normalization
        normalized = (array - min_val) / (max_val - min_val)
        
        # Preserve zeros if requested
        if preserve_zeros:
            zero_mask = (array == 0.0)
            normalized[zero_mask] = 0.0
        
        # Handle infinite and NaN values
        normalized = np.where(np.isfinite(normalized), normalized, 0.0)
        
        # Ensure values are in [0, 1] range
        normalized = np.clip(normalized, 0.0, 1.0)
        
        return normalized
    
    def _zscore_normalize(self, array: np.ndarray, finite_values: np.ndarray) -> np.ndarray:
        """Apply Z-score normalization"""
        
        mean_val = np.mean(finite_values)
        std_val = np.std(finite_values)
        
        if std_val == 0:
            return np.zeros_like(array, dtype=float)
        
        normalized = (array - mean_val) / std_val
        
        # Handle infinite and NaN values
        normalized = np.where(np.isfinite(normalized), normalized, 0.0)
        
        return normalized
    
    def _robust_normalize(self, array: np.ndarray, finite_values: np.ndarray) -> np.ndarray:
        """Apply robust normalization using percentiles"""
        
        q25 = np.percentile(finite_values, 25)
        q75 = np.percentile(finite_values, 75)
        iqr = q75 - q25
        
        if iqr == 0:
            return np.zeros_like(array, dtype=float)
        
        median_val = np.median(finite_values)
        normalized = (array - median_val) / iqr
        
        # Handle infinite and NaN values
        normalized = np.where(np.isfinite(normalized), normalized, 0.0)
        
        return normalized
    
    def create_normalized_surface_result(self, original_surface: SurfaceResult,
                                       normalization_result: NormalizationResult) -> SurfaceResult:
        """
        Create new SurfaceResult with normalized surface array.
        
        Args:
            original_surface: Original SurfaceResult object
            normalization_result: NormalizationResult from normalize_surface
            
        Returns:
            New SurfaceResult with normalized surface
        """
        
        # Copy metadata and add normalization info
        normalized_metadata = original_surface.metadata.copy()
        normalized_metadata['normalized'] = True
        normalized_metadata['normalization'] = normalization_result.normalization_stats
        
        # Update surface statistics
        normalized_finite = normalization_result.normalized_surface[
            np.isfinite(normalization_result.normalized_surface)
        ]
        
        normalized_metadata['surface_statistics'] = {
            'min': float(np.min(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'max': float(np.max(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'mean': float(np.mean(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'std': float(np.std(normalized_finite)) if len(normalized_finite) > 0 else 0.0,
            'finite_count': len(normalized_finite)
        }
        
        return SurfaceResult(
            surface_array=normalization_result.normalized_surface,
            grid_x=original_surface.grid_x,
            grid_y=original_surface.grid_y,
            bounds=original_surface.bounds,
            metadata=normalized_metadata,
            processing_time=original_surface.processing_time + normalization_result.processing_time
        )
    
    def save_normalized_surface(self, surface_result: SurfaceResult, 
                               output_path: str) -> None:
        """
        Save normalized surface as GeoTIFF raster.
        
        Args:
            surface_result: SurfaceResult with normalized surface
            output_path: Output file path for GeoTIFF
        """
        import rasterio
        from rasterio.transform import from_bounds
        
        bounds = surface_result.bounds
        surface_array = surface_result.surface_array
        height, width = surface_array.shape
        
        # Create geotransform
        transform = from_bounds(
            bounds['x_min'], bounds['y_min'],
            bounds['x_max'], bounds['y_max'],
            width, height
        )
        
        # Write GeoTIFF
        with rasterio.open(
            output_path,
            'w',
            driver='GTiff',
            height=height,
            width=width,
            count=1,
            dtype=np.float32,
            crs="EPSG:25830",
            transform=transform,
            compress='lzw'
        ) as dst:
            dst.write(surface_array.astype(np.float32), 1)
            
            # Add metadata tags
            metadata_tags = {}
            if 'normalization' in surface_result.metadata:
                norm_stats = surface_result.metadata['normalization']
                for key, value in norm_stats.items():
                    if isinstance(value, (int, float, str)):
                        metadata_tags[f"norm_{key}"] = str(value)
            
            if metadata_tags:
                dst.update_tags(**metadata_tags)
        
        self.logger.info(f"Saved normalized surface to {output_path}")
    
    def validate_normalization(self, normalized_surfaces: List[NormalizationResult],
                              tolerance: float = 1e-6) -> Dict[str, Any]:
        """
        Validate that normalization was applied correctly.
        
        Args:
            normalized_surfaces: List of normalized surfaces to validate
            tolerance: Tolerance for floating point comparisons
            
        Returns:
            Dictionary with validation results
        """
        validation_results = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'statistics': {}
        }
        
        for i, norm_result in enumerate(normalized_surfaces):
            surface = norm_result.normalized_surface
            finite_mask = np.isfinite(surface)
            
            if not np.any(finite_mask):
                validation_results['errors'].append(f"Surface {i}: No finite values")
                validation_results['valid'] = False
                continue
            
            finite_values = surface[finite_mask]
            min_val = np.min(finite_values)
            max_val = np.max(finite_values)
            
            # Check if values are in expected range for minmax normalization
            if norm_result.normalization_stats.get('method') == 'minmax':
                if min_val < -tolerance:
                    validation_results['errors'].append(
                        f"Surface {i}: Minimum value {min_val} below 0"
                    )
                    validation_results['valid'] = False
                
                if max_val > 1.0 + tolerance:
                    validation_results['errors'].append(
                        f"Surface {i}: Maximum value {max_val} above 1"
                    )
                    validation_results['valid'] = False
            
            # Check for unexpected NaN/Inf values
            nan_count = np.sum(np.isnan(surface))
            inf_count = np.sum(np.isinf(surface))
            
            if nan_count > 0:
                validation_results['warnings'].append(
                    f"Surface {i}: Contains {nan_count} NaN values"
                )
            
            if inf_count > 0:
                validation_results['warnings'].append(
                    f"Surface {i}: Contains {inf_count} infinite values"
                )
        
        # Calculate overall statistics
        if normalized_surfaces:
            all_ranges = [r.original_range for r in normalized_surfaces]
            validation_results['statistics'] = {
                'surface_count': len(normalized_surfaces),
                'global_min': min(r[0] for r in all_ranges),
                'global_max': max(r[1] for r in all_ranges),
                'range_span': max(r[1] - r[0] for r in all_ranges),
                'avg_processing_time': np.mean([r.processing_time for r in normalized_surfaces])
            }
        
        return validation_results
