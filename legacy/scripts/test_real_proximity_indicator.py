"""
Test script for Real Proximity Indicator

Validates the new k-NN proximity indicator implementation using real
pharmacy and school data from Raw-data directory.
"""

import sys
import logging
from pathlib import Path
import numpy as np
import geopandas as gpd
from shapely.geometry import Point
import matplotlib.pyplot as plt

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.evaluation.real_proximity_indicator import RealProximityIndicator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_poi_loading():
    """Test loading of real POI data"""
    logger.info("=== Testing POI Data Loading ===")
    
    # Initialize indicator
    indicator = RealProximityIndicator(k_neighbors=5)
    
    # Load real POI data
    poi_data = indicator.load_real_poi_data()
    
    print(f"✅ Loaded POI data:")
    print(f"   - Pharmacies: {len(poi_data['pharmacies'])} records")
    print(f"   - Schools: {len(poi_data['schools'])} records")
    print(f"   - Combined: {len(poi_data['combined'])} total POIs")
    
    # Show sample data
    print(f"\n📊 Sample pharmacy data:")
    print(poi_data['pharmacies'][['CODIGO', 'MUNICIPIO', 'UTM_X', 'UTM_Y']].head(3))
    
    print(f"\n📊 Sample school data:")
    print(poi_data['schools'][['ETIQUETA', 'MUNICIPIO', 'UTM_X', 'UTM_Y']].head(3))
    
    return indicator

def test_knn_model(indicator):
    """Test k-NN model building and queries"""
    logger.info("=== Testing k-NN Model ===")
    
    # Build k-NN model
    indicator.build_knn_model()
    
    # Test with sample points
    test_points = [
        Point(440000, 4475000),  # Madrid area
        Point(450000, 4480000),  # Madrid area
        Point(460000, 4485000)   # Madrid area
    ]
    
    # Calculate proximity
    result = indicator.calculate_proximity_for_points(test_points)
    
    print(f"✅ k-NN model test results:")
    print(f"   - k neighbors: {result.k_neighbors}")
    print(f"   - Processing time: {result.processing_time:.3f}s")
    print(f"   - Points processed: {len(result.indicator_values)}")
    
    print(f"\n📊 Proximity values (mean distance to {result.k_neighbors} nearest POIs):")
    for point_id, distance in result.indicator_values.items():
        print(f"   - {point_id}: {distance:.1f} meters")
    
    print(f"\n📊 Statistics:")
    for key, value in result.statistics.items():
        print(f"   - {key}: {value:.1f}")
    
    return result

def test_surface_generation(indicator):
    """Test ground truth surface generation"""
    logger.info("=== Testing Surface Generation ===")
    
    # Load municipality bounds (use Alcorcón as test case)
    muni_path = Path("Raw-data/muni2024/muni2024.shp")
    if not muni_path.exists():
        logger.warning("Municipality data not found, using synthetic bounds")
        # Create synthetic municipality bounds for testing
        municipality_bounds = Point(440000, 4475000).buffer(5000)  # 5km radius
    else:
        muni_gdf = gpd.read_file(muni_path)
        # Filter for Alcorcón (code 28007)
        alcorcon = muni_gdf[muni_gdf['CMUN'] == '28007']
        if len(alcorcon) > 0:
            municipality_bounds = alcorcon.geometry.iloc[0]
            print(f"✅ Using Alcorcón municipality bounds")
        else:
            municipality_bounds = Point(440000, 4475000).buffer(5000)
            print(f"⚠️ Alcorcón not found, using synthetic bounds")
    
    # Generate surface with coarse resolution for testing
    surface_result = indicator.generate_ground_truth_surface(
        municipality_bounds=municipality_bounds,
        resolution=500.0  # 500m resolution for faster testing
    )
    
    print(f"✅ Surface generation results:")
    print(f"   - Surface shape: {surface_result.surface.shape}")
    print(f"   - Resolution: {surface_result.resolution}m")
    print(f"   - Bounds: {surface_result.bounds}")
    print(f"   - CRS: {surface_result.crs}")
    
    print(f"\n📊 Surface statistics:")
    surface = surface_result.surface
    print(f"   - Min value: {np.nanmin(surface):.1f}")
    print(f"   - Max value: {np.nanmax(surface):.1f}")
    print(f"   - Mean value: {np.nanmean(surface):.1f}")
    print(f"   - Valid cells: {np.sum(~np.isnan(surface))}")
    
    print(f"\n📊 Metadata:")
    for key, value in surface_result.metadata.items():
        if isinstance(value, dict):
            print(f"   - {key}:")
            for subkey, subvalue in value.items():
                print(f"     - {subkey}: {subvalue}")
        else:
            print(f"   - {key}: {value}")
    
    return surface_result

def test_poi_summary(indicator):
    """Test POI summary functionality"""
    logger.info("=== Testing POI Summary ===")
    
    summary = indicator.get_poi_summary()
    
    print(f"✅ POI Summary:")
    for key, value in summary.items():
        print(f"   - {key}: {value}")

def main():
    """Main test function"""
    logger.info("🚀 Starting Real Proximity Indicator Tests")
    
    try:
        # Test 1: POI loading
        indicator = test_poi_loading()
        
        # Test 2: k-NN model
        proximity_result = test_knn_model(indicator)
        
        # Test 3: Surface generation
        surface_result = test_surface_generation(indicator)
        
        # Test 4: POI summary
        test_poi_summary(indicator)
        
        logger.info("✅ All tests completed successfully!")
        
        # Validation checks
        print(f"\n🔍 Validation Checks:")
        
        # Check 1: POI counts are reasonable
        poi_summary = indicator.get_poi_summary()
        if poi_summary['total_pois'] > 4000:
            print(f"✅ POI count validation: {poi_summary['total_pois']} POIs loaded")
        else:
            print(f"⚠️ POI count seems low: {poi_summary['total_pois']} POIs")
        
        # Check 2: Proximity values are reasonable (should be in hundreds/thousands of meters)
        mean_proximity = proximity_result.statistics['mean_proximity']
        if 100 < mean_proximity < 10000:
            print(f"✅ Proximity range validation: {mean_proximity:.1f}m average distance")
        else:
            print(f"⚠️ Proximity values seem unusual: {mean_proximity:.1f}m average")
        
        # Check 3: Surface has valid data
        valid_cells = np.sum(~np.isnan(surface_result.surface))
        total_cells = surface_result.surface.size
        coverage = (valid_cells / total_cells) * 100
        if coverage > 10:
            print(f"✅ Surface coverage validation: {coverage:.1f}% valid cells")
        else:
            print(f"⚠️ Low surface coverage: {coverage:.1f}% valid cells")
        
        print(f"\n🎯 Key Results:")
        print(f"   - Real POI data: {poi_summary['pharmacies']} pharmacies + {poi_summary['schools']} schools")
        print(f"   - k-NN configuration: k={poi_summary['k_neighbors']} neighbors")
        print(f"   - Average proximity: {mean_proximity:.1f} meters to nearest services")
        print(f"   - Surface resolution: {surface_result.resolution}m grid")
        print(f"   - Surface coverage: {coverage:.1f}% of municipality area")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
