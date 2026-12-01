#!/usr/bin/env python3
"""
Convert Fuenlabrada K-means data to SCHAC2 format for accessibility analysis
"""

import pandas as pd
import geopandas as gpd
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def convert_fuenlabrada_data():
    """Convert Fuenlabrada K-means clusters to SCHAC2 format"""
    logger.info("Converting Fuenlabrada K-means data to SCHAC2 format...")
    
    # Load K-means data
    kmeans_path = Path("results_Fuenlabrada/kmeans_clusters.csv")
    kmeans_df = pd.read_csv(kmeans_path)
    
    logger.info(f"Loaded {len(kmeans_df)} K-means clusters")
    
    # Convert to SCHAC2 format
    schac2_df = pd.DataFrame({
        'node_id': range(1, len(kmeans_df) + 1),
        'original_node_id': kmeans_df['point_id'] + 1,
        'centroid_x': kmeans_df['x'],
        'centroid_y': kmeans_df['y'],
        'population': kmeans_df['population'],
        'area_km2': kmeans_df['area_km2'],
        'population_density_per_km2': kmeans_df['population_density'],
        'land_use': kmeans_df['terrain'],
        'n_constituent_cells': 1,  # Each K-means point represents 1 cell
        'n_neighbors': 0,  # Will be calculated later if needed
        'priority_score': kmeans_df['population'] * 32,  # Simple priority calculation
        'municipality': 'Fuenlabrada',
        'municipality_code': '28058',
        'nucleus_x': kmeans_df['x'],
        'nucleus_y': kmeans_df['y']
    })
    
    # Save as SCHAC2 format
    output_path = Path("results_Fuenlabrada/schac2_population_nodes.csv")
    schac2_df.to_csv(output_path, index=False)
    
    logger.info(f"✅ Converted and saved SCHAC2 format: {output_path}")
    logger.info(f"Total nodes: {len(schac2_df)}")
    logger.info(f"Total population: {schac2_df['population'].sum():,}")
    
    return output_path

if __name__ == "__main__":
    convert_fuenlabrada_data()
