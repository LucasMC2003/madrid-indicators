#!/usr/bin/env python3
"""
Robust Spatial Matching Utilities for Dasymetric Modeling

Provides improved spatial matching between parcels and census sections
to maximize population redistribution coverage.
"""

import pandas as pd
import geopandas as gpd
import numpy as np
from typing import Dict, List, Tuple, Optional
from shapely.geometry import Point, Polygon
from shapely.ops import nearest_points

class RobustSpatialMatcher:
    """Robust spatial matching for parcel-section assignment"""
    
    def __init__(self, buffer_distance: float = 100.0):
        """
        Initialize spatial matcher
        
        Args:
            buffer_distance: Buffer distance in meters for edge case handling
        """
        self.buffer_distance = buffer_distance
        
    def match_parcels_to_sections(self, 
                                parcels_gdf: gpd.GeoDataFrame,
                                sections_gdf: gpd.GeoDataFrame,
                                population_data: pd.DataFrame) -> gpd.GeoDataFrame:
        """
        Match parcels to census sections using multiple strategies
        
        Returns parcels with assigned section information
        """
        print(f"   - Matching {len(parcels_gdf)} parcels to {len(sections_gdf)} census sections...")
        
        # Prepare result dataframe
        matched_parcels = parcels_gdf.copy()
        matched_parcels['section_id'] = None
        matched_parcels['section_population'] = 0.0
        matched_parcels['match_method'] = None
        
        # Strategy 1: Direct centroid containment
        matched_count_1 = self._match_by_centroid_containment(
            matched_parcels, sections_gdf, population_data
        )
        
        # Strategy 2: Buffered containment for edge cases
        unmatched_mask = matched_parcels['section_id'].isna()
        if unmatched_mask.sum() > 0:
            matched_count_2 = self._match_by_buffered_containment(
                matched_parcels[unmatched_mask], sections_gdf, population_data, matched_parcels
            )
        else:
            matched_count_2 = 0
            
        # Strategy 3: Nearest section assignment for remaining parcels
        unmatched_mask = matched_parcels['section_id'].isna()
        if unmatched_mask.sum() > 0:
            matched_count_3 = self._match_by_nearest_section(
                matched_parcels[unmatched_mask], sections_gdf, population_data, matched_parcels
            )
        else:
            matched_count_3 = 0
        
        total_matched = (matched_parcels['section_id'].notna()).sum()
        match_rate = (total_matched / len(matched_parcels)) * 100
        
        print(f"   - Matching results:")
        print(f"     Strategy 1 (Centroid): {matched_count_1} parcels")
        print(f"     Strategy 2 (Buffered): {matched_count_2} parcels") 
        print(f"     Strategy 3 (Nearest): {matched_count_3} parcels")
        print(f"     Total matched: {total_matched}/{len(matched_parcels)} ({match_rate:.1f}%)")
        
        return matched_parcels
    
    def _match_by_centroid_containment(self, 
                                     parcels_gdf: gpd.GeoDataFrame,
                                     sections_gdf: gpd.GeoDataFrame,
                                     population_data: pd.DataFrame) -> int:
        """Match parcels using centroid containment"""
        
        matched_count = 0
        
        for idx, parcel in parcels_gdf.iterrows():
            if pd.notna(parcel.get('section_id')):
                continue
                
            parcel_centroid = parcel.geometry.centroid
            
            for _, section in sections_gdf.iterrows():
                if section.geometry.contains(parcel_centroid):
                    section_id = self._get_section_identifier(section)
                    section_pop = self._get_section_population(section_id, population_data)
                    
                    parcels_gdf.loc[idx, 'section_id'] = section_id
                    parcels_gdf.loc[idx, 'section_population'] = section_pop
                    parcels_gdf.loc[idx, 'match_method'] = 'centroid'
                    matched_count += 1
                    break
        
        return matched_count
    
    def _match_by_buffered_containment(self, 
                                     unmatched_parcels: gpd.GeoDataFrame,
                                     sections_gdf: gpd.GeoDataFrame,
                                     population_data: pd.DataFrame,
                                     all_parcels: gpd.GeoDataFrame) -> int:
        """Match parcels using buffered section boundaries"""
        
        matched_count = 0
        
        # Create buffered sections
        buffered_sections = sections_gdf.copy()
        buffered_sections.geometry = sections_gdf.geometry.buffer(self.buffer_distance)
        
        for idx, parcel in unmatched_parcels.iterrows():
            parcel_centroid = parcel.geometry.centroid
            
            for _, section in buffered_sections.iterrows():
                if section.geometry.contains(parcel_centroid):
                    section_id = self._get_section_identifier(sections_gdf.loc[section.name])
                    section_pop = self._get_section_population(section_id, population_data)
                    
                    all_parcels.loc[idx, 'section_id'] = section_id
                    all_parcels.loc[idx, 'section_population'] = section_pop
                    all_parcels.loc[idx, 'match_method'] = 'buffered'
                    matched_count += 1
                    break
        
        return matched_count
    
    def _match_by_nearest_section(self, 
                                unmatched_parcels: gpd.GeoDataFrame,
                                sections_gdf: gpd.GeoDataFrame,
                                population_data: pd.DataFrame,
                                all_parcels: gpd.GeoDataFrame) -> int:
        """Match remaining parcels to nearest census section"""
        
        matched_count = 0
        
        for idx, parcel in unmatched_parcels.iterrows():
            parcel_centroid = parcel.geometry.centroid
            
            # Find nearest section
            min_distance = float('inf')
            nearest_section = None
            
            for _, section in sections_gdf.iterrows():
                distance = parcel_centroid.distance(section.geometry)
                if distance < min_distance:
                    min_distance = distance
                    nearest_section = section
            
            if nearest_section is not None:
                section_id = self._get_section_identifier(nearest_section)
                section_pop = self._get_section_population(section_id, population_data)
                
                all_parcels.loc[idx, 'section_id'] = section_id
                all_parcels.loc[idx, 'section_population'] = section_pop
                all_parcels.loc[idx, 'match_method'] = 'nearest'
                matched_count += 1
        
        return matched_count
    
    def _get_section_identifier(self, section_row) -> str:
        """Extract section identifier from section row"""
        
        if 'CDSECCION' in section_row:
            return str(section_row['CDSECCION'])
        elif 'CDDISTRITO' in section_row:
            return str(section_row['CDDISTRITO'])
        elif 'CUSEC' in section_row:
            return str(section_row['CUSEC'])
        elif 'CSEC' in section_row:
            return str(section_row['CSEC'])
        else:
            return str(section_row.name)  # Use index as fallback
    
    def _get_section_population(self, section_id: str, population_data: pd.DataFrame) -> float:
        """Get population for a section ID with municipality-level fallback"""
        
        if population_data.empty:
            return 0.0
        
        # Try different column names for section matching
        for col in ['Section_Code', 'CDSECCION', 'CDDISTRITO', 'Full_Section_Code']:
            if col in population_data.columns:
                try:
                    matching_rows = population_data[population_data[col].astype(str) == section_id]
                    if not matching_rows.empty:
                        return float(matching_rows.iloc[0]['Population_Clean'])
                except:
                    continue
        
        # Municipality-level fallback: distribute total population evenly
        if 'Population_Clean' in population_data.columns:
            total_population = population_data['Population_Clean'].sum()
            # Return total population - will be distributed proportionally by weights
            return float(total_population)
        
        return 0.0
    
    def analyze_matching_quality(self, matched_parcels: gpd.GeoDataFrame) -> Dict:
        """Analyze the quality of spatial matching"""
        
        total_parcels = len(matched_parcels)
        matched_parcels_count = (matched_parcels['section_id'].notna()).sum()
        
        method_counts = matched_parcels['match_method'].value_counts().to_dict()
        
        total_population = matched_parcels['section_population'].sum()
        parcels_with_population = (matched_parcels['section_population'] > 0).sum()
        
        analysis = {
            'total_parcels': total_parcels,
            'matched_parcels': matched_parcels_count,
            'match_rate': (matched_parcels_count / total_parcels) * 100,
            'method_distribution': method_counts,
            'total_assigned_population': total_population,
            'parcels_with_population': parcels_with_population,
            'population_coverage': (parcels_with_population / total_parcels) * 100
        }
        
        return analysis

def test_spatial_matcher():
    """Test the robust spatial matcher"""
    print("=== Testing Robust Spatial Matcher ===")
    
    matcher = RobustSpatialMatcher(buffer_distance=100.0)
    
    print("✅ Robust Spatial Matcher initialized")
    print("Features:")
    print("  - Multi-strategy parcel-section matching")
    print("  - Centroid containment + buffered boundaries + nearest neighbor")
    print("  - Comprehensive coverage analysis")
    print("  - Fallback population assignment")

if __name__ == "__main__":
    test_spatial_matcher()
