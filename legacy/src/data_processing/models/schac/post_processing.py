#!/usr/bin/env python3
"""
SCHAC Post-Processing Module

Implements post-merge refinement strategies to handle island clusters and
improve clustering quality. Provides both Option A and Option B refinement
approaches as specified in the SCHAC algorithm.
"""

import numpy as np
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
from enum import Enum
import logging

from .initialization import MicroCluster

logger = logging.getLogger(__name__)

class RefinementStrategy(Enum):
    """Enumeration of available refinement strategies"""
    OPTION_A = "option_a"  # Size-based absorption
    OPTION_B = "option_b"  # Population and area threshold-based absorption
    BOTH = "both"          # Apply both strategies sequentially

@dataclass
class RefinementResult:
    """
    Results from post-processing refinement
    
    Attributes:
        refined_clusters: Final list of refined clusters
        absorption_log: List of absorption operations performed
        n_absorptions: Number of clusters absorbed
        strategy_used: Refinement strategy applied
        processing_time: Time taken for refinement
        quality_improvement: Metrics showing improvement
    """
    refined_clusters: List[MicroCluster]
    absorption_log: List[Dict]
    n_absorptions: int
    strategy_used: str
    processing_time: float
    quality_improvement: Dict

class PostProcessor:
    """
    Handles post-processing refinement of SCHAC clustering results
    """
    
    def __init__(self, 
                 size_ratio_threshold: float = 10.0,
                 min_population_threshold: float = 5.0,
                 min_area_threshold: float = 20000.0,  # 2 hectares in m²
                 residential_land_use: str = "Residential"):
        """
        Initialize post-processor
        
        Args:
            size_ratio_threshold: Ratio X for Option A (neighbor_area / cluster_area > X)
            min_population_threshold: Minimum population threshold for Option B
            min_area_threshold: Minimum area threshold for Option B (square meters)
            residential_land_use: Land use category considered residential
        """
        self.size_ratio_threshold = size_ratio_threshold
        self.min_population_threshold = min_population_threshold
        self.min_area_threshold = min_area_threshold
        self.residential_land_use = residential_land_use
    
    def refine_clusters(self, 
                       clusters: List[MicroCluster],
                       contiguity_map: Dict[int, Set[int]],
                       strategy: RefinementStrategy = RefinementStrategy.OPTION_B) -> RefinementResult:
        """
        Apply post-processing refinement to clusters
        
        Args:
            clusters: List of clusters to refine
            contiguity_map: Spatial contiguity relationships
            strategy: Refinement strategy to apply
            
        Returns:
            RefinementResult with refined clusters and metadata
        """
        import time
        start_time = time.time()
        
        logger.info(f"Starting post-processing refinement with strategy: {strategy.value}")
        logger.info(f"Initial clusters: {len(clusters)}")
        
        # Create working copies
        working_clusters = clusters.copy()
        working_contiguity = contiguity_map.copy()
        absorption_log = []
        
        if strategy == RefinementStrategy.OPTION_A:
            working_clusters, log_a = self._apply_option_a(
                working_clusters, working_contiguity
            )
            absorption_log.extend(log_a)
            
        elif strategy == RefinementStrategy.OPTION_B:
            working_clusters, log_b = self._apply_option_b(
                working_clusters, working_contiguity
            )
            absorption_log.extend(log_b)
            
        elif strategy == RefinementStrategy.BOTH:
            # Apply Option A first, then Option B
            working_clusters, log_a = self._apply_option_a(
                working_clusters, working_contiguity
            )
            absorption_log.extend(log_a)
            
            # Update contiguity map after Option A
            working_contiguity = self._rebuild_contiguity_map(working_clusters)
            
            working_clusters, log_b = self._apply_option_b(
                working_clusters, working_contiguity
            )
            absorption_log.extend(log_b)
        
        processing_time = time.time() - start_time
        n_absorptions = len(absorption_log)
        
        # Calculate quality improvement metrics
        quality_improvement = self._calculate_quality_improvement(
            clusters, working_clusters
        )
        
        logger.info(f"Refinement completed in {processing_time:.2f} seconds")
        logger.info(f"Performed {n_absorptions} absorptions")
        logger.info(f"Final clusters: {len(working_clusters)}")
        
        return RefinementResult(
            refined_clusters=working_clusters,
            absorption_log=absorption_log,
            n_absorptions=n_absorptions,
            strategy_used=strategy.value,
            processing_time=processing_time,
            quality_improvement=quality_improvement
        )
    
    def _apply_option_a(self, 
                       clusters: List[MicroCluster],
                       contiguity_map: Dict[int, Set[int]]) -> Tuple[List[MicroCluster], List[Dict]]:
        """
        Apply Option A refinement: Size-based absorption
        
        Mathematical formulation:
        C_i is merged with C_j if: |N(C_i)| = 1 and Area(C_j)/Area(C_i) > X
        
        Args:
            clusters: List of clusters
            contiguity_map: Contiguity relationships
            
        Returns:
            Tuple of (refined_clusters, absorption_log)
        """
        logger.info("Applying Option A refinement (size-based absorption)")
        
        cluster_lookup = {cluster.cluster_id: cluster for cluster in clusters}
        absorption_log = []
        absorbed_ids = set()
        
        # Find clusters with single neighbors that are significantly smaller
        for cluster in clusters:
            if cluster.cluster_id in absorbed_ids:
                continue
                
            neighbors = contiguity_map.get(cluster.cluster_id, set())
            
            # Check if cluster has exactly one neighbor
            if len(neighbors) == 1:
                neighbor_id = next(iter(neighbors))
                
                if neighbor_id in cluster_lookup and neighbor_id not in absorbed_ids:
                    neighbor = cluster_lookup[neighbor_id]
                    
                    # Check size ratio condition
                    if neighbor.area > 0 and cluster.area > 0:
                        size_ratio = neighbor.area / cluster.area
                        
                        if size_ratio > self.size_ratio_threshold:
                            # Absorb cluster into neighbor
                            merged_cluster = self._absorb_cluster(cluster, neighbor)
                            
                            # Update lookup
                            cluster_lookup[neighbor_id] = merged_cluster
                            absorbed_ids.add(cluster.cluster_id)
                            
                            # Log absorption
                            absorption_log.append({
                                'type': 'option_a',
                                'absorbed_cluster_id': cluster.cluster_id,
                                'absorbing_cluster_id': neighbor_id,
                                'size_ratio': size_ratio,
                                'absorbed_population': cluster.population,
                                'absorbed_area_km2': cluster.area / 1_000_000
                            })
                            
                            logger.debug(f"Option A: Absorbed cluster {cluster.cluster_id} "
                                       f"into {neighbor_id} (ratio: {size_ratio:.1f})")
        
        # Create final cluster list
        refined_clusters = [
            cluster for cluster in cluster_lookup.values()
            if cluster.cluster_id not in absorbed_ids
        ]
        
        logger.info(f"Option A completed: {len(absorption_log)} absorptions")
        return refined_clusters, absorption_log
    
    def _apply_option_b(self, 
                       clusters: List[MicroCluster],
                       contiguity_map: Dict[int, Set[int]]) -> Tuple[List[MicroCluster], List[Dict]]:
        """
        Apply Option B refinement: Population and area threshold-based absorption
        
        Mathematical formulation:
        C_i is flagged if: Pop(C_i) < P_min OR Area(C_i) < A_min
        If flagged, merge with: C_largest = argmax_{C_j ∈ N(C_i) ∧ LandUse(C_j) = "Residential"} Area(C_j)
        
        Args:
            clusters: List of clusters
            contiguity_map: Contiguity relationships
            
        Returns:
            Tuple of (refined_clusters, absorption_log)
        """
        logger.info("Applying Option B refinement (threshold-based absorption)")
        
        cluster_lookup = {cluster.cluster_id: cluster for cluster in clusters}
        absorption_log = []
        absorbed_ids = set()
        
        # Find clusters that should be flagged for absorption
        for cluster in clusters:
            if cluster.cluster_id in absorbed_ids:
                continue
            
            # Check flagging conditions
            is_flagged = (
                cluster.population < self.min_population_threshold or
                cluster.area < self.min_area_threshold
            )
            
            if is_flagged:
                neighbors = contiguity_map.get(cluster.cluster_id, set())
                
                # Find largest residential neighbor
                largest_residential_neighbor = None
                largest_area = 0
                
                for neighbor_id in neighbors:
                    if neighbor_id in cluster_lookup and neighbor_id not in absorbed_ids:
                        neighbor = cluster_lookup[neighbor_id]
                        
                        # Check if neighbor is residential
                        if neighbor.land_use == self.residential_land_use:
                            if neighbor.area > largest_area:
                                largest_area = neighbor.area
                                largest_residential_neighbor = neighbor
                
                # If no residential neighbor found, use largest neighbor of any type
                if largest_residential_neighbor is None:
                    for neighbor_id in neighbors:
                        if neighbor_id in cluster_lookup and neighbor_id not in absorbed_ids:
                            neighbor = cluster_lookup[neighbor_id]
                            if neighbor.area > largest_area:
                                largest_area = neighbor.area
                                largest_residential_neighbor = neighbor
                
                # Perform absorption if suitable neighbor found
                if largest_residential_neighbor is not None:
                    merged_cluster = self._absorb_cluster(cluster, largest_residential_neighbor)
                    
                    # Update lookup
                    cluster_lookup[largest_residential_neighbor.cluster_id] = merged_cluster
                    absorbed_ids.add(cluster.cluster_id)
                    
                    # Log absorption
                    absorption_log.append({
                        'type': 'option_b',
                        'absorbed_cluster_id': cluster.cluster_id,
                        'absorbing_cluster_id': largest_residential_neighbor.cluster_id,
                        'flagged_reason': self._get_flagging_reason(cluster),
                        'absorbed_population': cluster.population,
                        'absorbed_area_km2': cluster.area / 1_000_000,
                        'absorbing_land_use': largest_residential_neighbor.land_use
                    })
                    
                    logger.debug(f"Option B: Absorbed cluster {cluster.cluster_id} "
                               f"into {largest_residential_neighbor.cluster_id} "
                               f"(reason: {self._get_flagging_reason(cluster)})")
        
        # Create final cluster list
        refined_clusters = [
            cluster for cluster in cluster_lookup.values()
            if cluster.cluster_id not in absorbed_ids
        ]
        
        logger.info(f"Option B completed: {len(absorption_log)} absorptions")
        return refined_clusters, absorption_log
    
    def _absorb_cluster(self, 
                       absorbed_cluster: MicroCluster, 
                       absorbing_cluster: MicroCluster) -> MicroCluster:
        """
        Absorb one cluster into another
        
        Args:
            absorbed_cluster: Cluster to be absorbed
            absorbing_cluster: Cluster that absorbs the other
            
        Returns:
            New merged cluster with absorbing_cluster's ID
        """
        # Combine populations
        total_population = absorbed_cluster.population + absorbing_cluster.population
        
        # Calculate population-weighted centroid
        if total_population > 0:
            x1, y1 = absorbed_cluster.centroid
            x2, y2 = absorbing_cluster.centroid
            
            new_x = (absorbed_cluster.population * x1 + absorbing_cluster.population * x2) / total_population
            new_y = (absorbed_cluster.population * y1 + absorbing_cluster.population * y2) / total_population
            new_centroid = (new_x, new_y)
        else:
            new_centroid = absorbing_cluster.centroid
        
        # Merge geometries
        try:
            from shapely.ops import unary_union
            merged_geometry = unary_union([absorbed_cluster.geometry, absorbing_cluster.geometry])
            if hasattr(merged_geometry, 'geoms'):
                # Handle MultiPolygon - take largest
                largest_polygon = max(merged_geometry.geoms, key=lambda p: p.area)
                merged_geometry = largest_polygon
        except Exception as e:
            logger.warning(f"Geometry merge failed: {e}")
            merged_geometry = absorbing_cluster.geometry
        
        # Calculate new area
        new_area = merged_geometry.area
        
        # Keep absorbing cluster's land use and ID
        new_land_use = absorbing_cluster.land_use
        
        # Combine original cell IDs
        new_original_cell_ids = absorbed_cluster.original_cell_ids.union(
            absorbing_cluster.original_cell_ids
        )
        
        # Combine neighbors (excluding the absorbed cluster)
        new_neighbors = absorbed_cluster.neighbors.union(absorbing_cluster.neighbors)
        new_neighbors.discard(absorbed_cluster.cluster_id)
        new_neighbors.discard(absorbing_cluster.cluster_id)
        
        return MicroCluster(
            cluster_id=absorbing_cluster.cluster_id,  # Keep absorbing cluster's ID
            population=total_population,
            centroid=new_centroid,
            geometry=merged_geometry,
            land_use=new_land_use,
            area=new_area,
            original_cell_ids=new_original_cell_ids,
            neighbors=new_neighbors
        )
    
    def _get_flagging_reason(self, cluster: MicroCluster) -> str:
        """
        Get the reason why a cluster was flagged for absorption
        
        Args:
            cluster: Cluster to check
            
        Returns:
            String describing flagging reason
        """
        reasons = []
        
        if cluster.population < self.min_population_threshold:
            reasons.append(f"low_population({cluster.population:.1f}<{self.min_population_threshold})")
        
        if cluster.area < self.min_area_threshold:
            area_ha = cluster.area / 10000  # Convert to hectares
            min_area_ha = self.min_area_threshold / 10000
            reasons.append(f"small_area({area_ha:.2f}ha<{min_area_ha:.2f}ha)")
        
        return ",".join(reasons)
    
    def _rebuild_contiguity_map(self, clusters: List[MicroCluster]) -> Dict[int, Set[int]]:
        """
        Rebuild contiguity map after cluster changes
        
        Args:
            clusters: Current list of clusters
            
        Returns:
            Updated contiguity map
        """
        # For simplicity, use existing neighbor information
        # In a full implementation, we would recalculate spatial relationships
        contiguity_map = {}
        cluster_ids = {cluster.cluster_id for cluster in clusters}
        
        for cluster in clusters:
            # Filter neighbors to only include existing clusters
            valid_neighbors = cluster.neighbors.intersection(cluster_ids)
            contiguity_map[cluster.cluster_id] = valid_neighbors
        
        return contiguity_map
    
    def _calculate_quality_improvement(self, 
                                     original_clusters: List[MicroCluster],
                                     refined_clusters: List[MicroCluster]) -> Dict:
        """
        Calculate quality improvement metrics from refinement
        
        Args:
            original_clusters: Clusters before refinement
            refined_clusters: Clusters after refinement
            
        Returns:
            Dictionary of quality improvement metrics
        """
        original_count = len(original_clusters)
        refined_count = len(refined_clusters)
        
        # Population statistics
        original_populations = [c.population for c in original_clusters]
        refined_populations = [c.population for c in refined_clusters]
        
        # Area statistics  
        original_areas = [c.area for c in original_clusters]
        refined_areas = [c.area for c in refined_clusters]
        
        improvement = {
            'cluster_count_reduction': original_count - refined_count,
            'cluster_count_reduction_pct': ((original_count - refined_count) / original_count * 100) if original_count > 0 else 0,
            'population_conservation': {
                'original_total': sum(original_populations),
                'refined_total': sum(refined_populations),
                'conservation_rate': sum(refined_populations) / sum(original_populations) if sum(original_populations) > 0 else 1.0
            },
            'area_conservation': {
                'original_total_km2': sum(original_areas) / 1_000_000,
                'refined_total_km2': sum(refined_areas) / 1_000_000,
                'conservation_rate': sum(refined_areas) / sum(original_areas) if sum(original_areas) > 0 else 1.0
            },
            'cluster_size_improvement': {
                'original_min_population': min(original_populations) if original_populations else 0,
                'refined_min_population': min(refined_populations) if refined_populations else 0,
                'original_min_area_ha': min(original_areas) / 10000 if original_areas else 0,
                'refined_min_area_ha': min(refined_areas) / 10000 if refined_areas else 0
            }
        }
        
        return improvement
    
    def validate_refinement(self, result: RefinementResult) -> Dict[str, bool]:
        """
        Validate refinement results
        
        Args:
            result: RefinementResult to validate
            
        Returns:
            Dictionary of validation checks
        """
        validations = {}
        
        # Check if we have clusters
        validations['has_clusters'] = len(result.refined_clusters) > 0
        
        # Check population conservation
        if 'population_conservation' in result.quality_improvement:
            conservation_rate = result.quality_improvement['population_conservation']['conservation_rate']
            validations['population_conserved'] = abs(conservation_rate - 1.0) < 0.01  # Within 1%
        else:
            validations['population_conserved'] = True
        
        # Check if all clusters have positive populations
        validations['positive_populations'] = all(
            cluster.population > 0 for cluster in result.refined_clusters
        )
        
        # Check if cluster IDs are unique
        cluster_ids = [cluster.cluster_id for cluster in result.refined_clusters]
        validations['unique_cluster_ids'] = len(cluster_ids) == len(set(cluster_ids))
        
        # Check if refinement reduced cluster count
        validations['cluster_count_reduced'] = result.n_absorptions > 0
        
        # Overall validation
        validations['overall_valid'] = all(validations.values())
        
        return validations
