#!/usr/bin/env python3
"""
Zona Sur Unified Analysis
Creates unified SCHAC2 dataset for Leganés, Alcorcón, and Fuenlabrada municipalities
and performs accessibility analysis on the combined region.
"""

import logging
import pandas as pd
import geopandas as gpd
import numpy as np
import json
from pathlib import Path
import time
import sys

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / 'src'))

from indicator_engine.accessibility.accessibility_orchestrator import AccessibilityOrchestrator

def setup_logging():
    """Configure logging for the unified analysis."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('zona_sur_unified.log')
        ]
    )
    return logging.getLogger(__name__)

def load_municipality_schac2_data(municipality_name, results_path):
    """Load SCHAC2 data for a municipality."""
    logger = logging.getLogger(__name__)
    
    if municipality_name.lower() == "leganés":
        # Leganés has the standard format
        csv_path = Path(results_path) / "leganes_schac2_population_nodes.csv"
        if csv_path.exists():
            data = pd.read_csv(csv_path)
            data['municipality'] = 'Leganés'
            data['municipality_code'] = '28074'
            return data
    
    elif municipality_name.lower() == "alcorcón":
        # Alcorcón has the standard format
        csv_path = Path(results_path) / "schac2_population_nodes.csv"
        if csv_path.exists():
            data = pd.read_csv(csv_path)
            data['municipality'] = 'Alcorcón'
            data['municipality_code'] = '28007'
            return data
    
    elif municipality_name.lower() == "fuenlabrada":
        # Fuenlabrada needs to be reconstructed from summary or use dasymetric as fallback
        csv_path = Path(results_path) / "schac2_population_nodes.csv"
        if csv_path.exists():
            data = pd.read_csv(csv_path)
            data['municipality'] = 'Fuenlabrada'
            data['municipality_code'] = '28058'
            return data
        else:
            # Use dasymetric data as fallback for Fuenlabrada
            logger.warning(f"SCHAC2 data not found for {municipality_name}, using dasymetric data as fallback")
            dasy_path = Path(results_path) / "dasymetric_nodes.csv"
            if dasy_path.exists():
                data = pd.read_csv(dasy_path)
                # Sample data to create SCHAC2-like clusters (every 50th node for efficiency)
                sampled_data = data[data['population'] > 0].iloc[::50].copy()
                sampled_data['municipality'] = 'Fuenlabrada'
                sampled_data['municipality_code'] = '28058'
                # Rename columns to match SCHAC2 format
                if 'nucleus_x' in sampled_data.columns:
                    sampled_data['centroid_x'] = sampled_data['nucleus_x']
                    sampled_data['centroid_y'] = sampled_data['nucleus_y']
                return sampled_data
    
    raise FileNotFoundError(f"No SCHAC2 data found for {municipality_name} in {results_path}")

def create_unified_schac2_dataset():
    """Create unified SCHAC2 dataset for the three municipalities."""
    logger = logging.getLogger(__name__)
    logger.info("=== Creating Unified SCHAC2 Dataset for Zona Sur ===")
    
    municipalities = [
        ("Leganés", "leganes_results"),
        ("Alcorcón", "results_Alcorcón"),
        ("Fuenlabrada", "results_Fuenlabrada")
    ]
    
    unified_data = []
    node_id_offset = 0
    
    for municipality, results_path in municipalities:
        logger.info(f"Loading data for {municipality}...")
        
        try:
            muni_data = load_municipality_schac2_data(municipality, results_path)
            
            # Adjust node IDs to avoid conflicts
            muni_data['original_node_id'] = muni_data['node_id']
            muni_data['node_id'] = muni_data['node_id'] + node_id_offset
            node_id_offset += len(muni_data)
            
            # Ensure required columns exist
            required_cols = ['node_id', 'centroid_x', 'centroid_y', 'population']
            for col in required_cols:
                if col not in muni_data.columns:
                    if col == 'centroid_x' and 'nucleus_x' in muni_data.columns:
                        muni_data['centroid_x'] = muni_data['nucleus_x']
                    elif col == 'centroid_y' and 'nucleus_y' in muni_data.columns:
                        muni_data['centroid_y'] = muni_data['nucleus_y']
                    else:
                        logger.error(f"Missing required column {col} in {municipality} data")
                        continue
            
            unified_data.append(muni_data)
            logger.info(f"✅ Loaded {len(muni_data)} nodes from {municipality}")
            
        except Exception as e:
            logger.error(f"Failed to load data for {municipality}: {e}")
            continue
    
    if not unified_data:
        raise ValueError("No municipality data could be loaded")
    
    # Combine all data
    combined_df = pd.concat(unified_data, ignore_index=True)
    
    # Standardize columns
    standard_columns = [
        'node_id', 'original_node_id', 'centroid_x', 'centroid_y', 
        'population', 'municipality', 'municipality_code'
    ]
    
    # Add missing columns with defaults
    for col in standard_columns:
        if col not in combined_df.columns:
            if col == 'area_km2':
                combined_df[col] = 0.01  # Default small area
            elif col == 'land_use':
                combined_df[col] = 'V'  # Default residential
            else:
                combined_df[col] = 0
    
    # Filter out zero population nodes
    combined_df = combined_df[combined_df['population'] > 0]
    
    logger.info(f"✅ Created unified dataset with {len(combined_df)} total nodes")
    logger.info(f"Total population: {int(combined_df['population'].sum()):,}")
    
    # Municipality breakdown
    for municipality in combined_df['municipality'].unique():
        muni_subset = combined_df[combined_df['municipality'] == municipality]
        logger.info(f"  {municipality}: {len(muni_subset)} nodes, {int(muni_subset['population'].sum()):,} people")
    
    return combined_df

def save_unified_dataset(unified_df, output_dir="results_zona_sur"):
    """Save unified dataset to files."""
    logger = logging.getLogger(__name__)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Save CSV
    csv_path = output_path / "zona_sur_schac2_unified.csv"
    unified_df.to_csv(csv_path, index=False)
    logger.info(f"✅ Saved unified CSV: {csv_path}")
    
    # Save GeoJSON
    if 'centroid_x' in unified_df.columns and 'centroid_y' in unified_df.columns:
        gdf = gpd.GeoDataFrame(
            unified_df,
            geometry=gpd.points_from_xy(unified_df['centroid_x'], unified_df['centroid_y']),
            crs='EPSG:25830'
        )
        
        geojson_path = output_path / "zona_sur_schac2_unified.geojson"
        gdf.to_file(geojson_path, driver='GeoJSON')
        logger.info(f"✅ Saved unified GeoJSON: {geojson_path}")
    
    # Save summary
    summary = {
        'region': 'Zona Sur Madrid',
        'municipalities': ['Leganés', 'Alcorcón', 'Fuenlabrada'],
        'total_nodes': len(unified_df),
        'total_population': int(unified_df['population'].sum()),
        'municipality_breakdown': {}
    }
    
    for municipality in unified_df['municipality'].unique():
        muni_subset = unified_df[unified_df['municipality'] == municipality]
        summary['municipality_breakdown'][municipality] = {
            'nodes': len(muni_subset),
            'population': int(muni_subset['population'].sum()),
            'population_percentage': float(muni_subset['population'].sum() / unified_df['population'].sum() * 100)
        }
    
    summary_path = output_path / "zona_sur_unified_summary.json"
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    logger.info(f"✅ Saved summary: {summary_path}")
    
    return {
        'csv_path': str(csv_path),
        'geojson_path': str(geojson_path),
        'summary_path': str(summary_path)
    }

def run_accessibility_analysis(unified_csv_path, output_dir="results_zona_sur"):
    """Run accessibility analysis on the unified dataset."""
    logger = logging.getLogger(__name__)
    logger.info("=== Running Accessibility Analysis for Zona Sur ===")
    
    # Initialize accessibility orchestrator with larger catchment for regional analysis
    orchestrator = AccessibilityOrchestrator(
        raw_data_path="Raw-data",
        output_directory=output_dir,
        catchment_threshold=7500.0,  # Larger catchment for regional analysis
        distance_method="euclidean"
    )
    
    # Load unified data
    unified_data = pd.read_csv(unified_csv_path)
    
    # Prepare data for accessibility analysis
    unified_data['nucleus_x'] = unified_data['centroid_x']
    unified_data['nucleus_y'] = unified_data['centroid_y']
    
    # Load healthcare facilities for all three municipalities
    healthcare_data = orchestrator.data_loader.load_all_healthcare_data(
        municipalities=['Leganés', 'Alcorcón', 'Fuenlabrada'],
        include_health_centers=False  # Focus on hospitals for regional analysis
    )
    
    all_facilities = healthcare_data['hospitals']
    logger.info(f"Loaded {len(all_facilities)} healthcare facilities for regional analysis")
    
    # Calculate cost matrix for the unified region
    logger.info("Calculating cost matrix for unified region...")
    cost_matrix = orchestrator.cost_calculator.calculate_cost_matrix(
        demand_data=unified_data,
        supply_facilities=all_facilities,
        demand_id_col="node_id",
        demand_coords_cols=("nucleus_x", "nucleus_y")
    )
    
    # Run 2SFCA analysis
    logger.info("Running 2SFCA analysis...")
    accessibility_result = orchestrator.fca_model.run_2sfca_analysis(
        supply_facilities=all_facilities,
        demand_data=unified_data,
        cost_matrix=cost_matrix,
        population_col="population"
    )
    
    # Export results
    output_files = orchestrator.export_results(
        accessibility_result=accessibility_result,
        demand_data=unified_data,
        municipality="zona_sur",
        model_type="schac2_unified"
    )
    
    logger.info("✅ Accessibility analysis completed for Zona Sur")
    return accessibility_result, output_files

def main():
    """Main execution function."""
    logger = setup_logging()
    logger.info("=== Starting Zona Sur Unified Analysis ===")
    
    start_time = time.time()
    
    try:
        # Step 1: Create unified SCHAC2 dataset
        logger.info("Step 1: Creating unified SCHAC2 dataset...")
        unified_df = create_unified_schac2_dataset()
        
        # Step 2: Save unified dataset
        logger.info("Step 2: Saving unified dataset...")
        file_paths = save_unified_dataset(unified_df)
        
        # Step 3: Run accessibility analysis
        logger.info("Step 3: Running accessibility analysis...")
        accessibility_result, output_files = run_accessibility_analysis(file_paths['csv_path'])
        
        total_time = time.time() - start_time
        
        # Final summary
        logger.info("\n" + "="*60)
        logger.info("ZONA SUR UNIFIED ANALYSIS COMPLETE")
        logger.info("="*60)
        logger.info(f"Total processing time: {total_time:.2f} seconds")
        logger.info(f"Unified dataset: {len(unified_df)} nodes")
        logger.info(f"Total population: {int(unified_df['population'].sum()):,}")
        logger.info(f"Healthcare facilities: {accessibility_result.total_supply_points}")
        logger.info(f"Accessibility analysis: {accessibility_result.total_demand_points} demand points")
        
        logger.info("\nGenerated files:")
        for file_type, file_path in file_paths.items():
            logger.info(f"  {file_type}: {file_path}")
        
        for file_type, file_path in output_files.items():
            logger.info(f"  accessibility_{file_type}: {file_path}")
        
        logger.info("\n✅ Zona Sur unified analysis completed successfully!")
        
    except Exception as e:
        logger.error(f"Error in unified analysis: {e}")
        raise

if __name__ == "__main__":
    main()
