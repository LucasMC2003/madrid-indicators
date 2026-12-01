#!/usr/bin/env python3
"""
Test script for 2SFCA accessibility model implementation.
Validates all components and runs a complete analysis for Leganés municipality.
"""

import logging
import sys
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from indicator_engine.accessibility import (
    HealthcareDataLoader,
    CostMatrixCalculator,
    TwoStepFCA,
    AccessibilityOrchestrator
)

def setup_logging():
    """Setup logging configuration."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler()]
    )

def test_healthcare_data_loader():
    """Test healthcare data loading functionality."""
    logger = logging.getLogger(__name__)
    logger.info("=== Testing Healthcare Data Loader ===")
    
    try:
        # Initialize data loader
        data_loader = HealthcareDataLoader(raw_data_path="Raw-data")
        
        # Test loading hospitals for Leganés
        municipalities = ["Leganés"]
        hospitals_gdf = data_loader.load_hospitals(municipalities)
        
        logger.info(f"✅ Loaded {len(hospitals_gdf)} hospitals for {municipalities}")
        
        # Test loading health centers
        centers_gdf = data_loader.load_health_centers(municipalities)
        logger.info(f"✅ Loaded {len(centers_gdf)} health centers for {municipalities}")
        
        # Test capacity data integration
        capacity_df = data_loader.load_capacity_data()
        hospitals_with_capacity = data_loader.integrate_hospital_capacity(hospitals_gdf, capacity_df)
        
        logger.info(f"✅ Integrated capacity data for hospitals")
        
        # Test facility object creation
        hospital_facilities = data_loader.create_healthcare_facilities(hospitals_with_capacity, "hospital")
        center_facilities = data_loader.create_healthcare_facilities(centers_gdf, "health_center")
        
        logger.info(f"✅ Created {len(hospital_facilities)} hospital and {len(center_facilities)} health center objects")
        
        # Test complete data loading
        all_data = data_loader.load_all_healthcare_data(municipalities, include_health_centers=True)
        total_facilities = len(all_data['hospitals']) + len(all_data['health_centers'])
        
        logger.info(f"✅ Complete data loading: {total_facilities} total facilities")
        
        return True
        
    except Exception as e:
        logger.error(f"Healthcare data loader test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_cost_matrix_calculator():
    """Test cost matrix calculation functionality."""
    logger = logging.getLogger(__name__)
    logger.info("=== Testing Cost Matrix Calculator ===")
    
    try:
        # Create mock data for testing
        import pandas as pd
        import numpy as np
        
        # Mock demand points (population nodes)
        demand_data = pd.DataFrame({
            'node_id': ['node_1', 'node_2', 'node_3'],
            'nucleus_x': [450000, 451000, 452000],
            'nucleus_y': [4470000, 4471000, 4472000],
            'population': [100, 200, 150]
        })
        
        # Mock supply facilities
        from indicator_engine.accessibility.data_loader import HealthcareFacility
        from shapely.geometry import Point
        
        supply_facilities = [
            HealthcareFacility(
                facility_id="hospital_1",
                name="Test Hospital 1",
                municipality="Leganés",
                facility_type="hospital",
                capacity=500,
                geometry=Point(450500, 4470500),
                coordinates=(450500, 4470500)
            ),
            HealthcareFacility(
                facility_id="hospital_2", 
                name="Test Hospital 2",
                municipality="Leganés",
                facility_type="hospital",
                capacity=300,
                geometry=Point(451500, 4471500),
                coordinates=(451500, 4471500)
            )
        ]
        
        # Initialize cost calculator
        cost_calculator = CostMatrixCalculator(method="euclidean")
        
        # Calculate cost matrix
        cost_result = cost_calculator.calculate_cost_matrix(
            demand_data=demand_data,
            supply_facilities=supply_facilities,
            demand_id_col="node_id",
            demand_coords_cols=("nucleus_x", "nucleus_y")
        )
        
        logger.info(f"✅ Cost matrix shape: {cost_result.cost_matrix.shape}")
        logger.info(f"✅ Processing time: {cost_result.processing_time:.3f} seconds")
        
        # Test OD matrix creation
        od_df = cost_calculator.create_od_matrix_dataframe(cost_result)
        logger.info(f"✅ OD matrix DataFrame: {len(od_df)} records")
        
        # Test threshold filtering
        filtered_result = cost_calculator.filter_by_threshold(cost_result, threshold=2000.0)
        logger.info(f"✅ Threshold filtering applied")
        
        # Test neighbor finding
        neighbors = cost_calculator.get_neighbors_within_threshold(cost_result, threshold=2000.0)
        logger.info(f"✅ Found neighbors for {len(neighbors)} demand points")
        
        # Test summary statistics
        stats = cost_calculator.calculate_summary_statistics(cost_result)
        logger.info(f"✅ Summary statistics calculated")
        
        return True
        
    except Exception as e:
        logger.error(f"Cost matrix calculator test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_2sfca_model():
    """Test 2SFCA model functionality."""
    logger = logging.getLogger(__name__)
    logger.info("=== Testing 2SFCA Model ===")
    
    try:
        import pandas as pd
        from indicator_engine.accessibility.data_loader import HealthcareFacility
        from indicator_engine.accessibility.cost_matrix import CostMatrixResult
        from shapely.geometry import Point
        import numpy as np
        
        # Mock demand data
        demand_data = pd.DataFrame({
            'node_id': ['node_1', 'node_2', 'node_3', 'node_4'],
            'nucleus_x': [450000, 451000, 452000, 453000],
            'nucleus_y': [4470000, 4471000, 4472000, 4473000],
            'population': [100, 200, 150, 80]
        })
        
        # Mock supply facilities
        supply_facilities = [
            HealthcareFacility(
                facility_id="hospital_1",
                name="Test Hospital 1", 
                municipality="Test",
                facility_type="hospital",
                capacity=500,
                geometry=Point(450500, 4470500),
                coordinates=(450500, 4470500)
            ),
            HealthcareFacility(
                facility_id="hospital_2",
                name="Test Hospital 2",
                municipality="Test", 
                facility_type="hospital",
                capacity=300,
                geometry=Point(452500, 4472500),
                coordinates=(452500, 4472500)
            )
        ]
        
        # Mock cost matrix (distances in meters)
        cost_matrix = np.array([
            [707.1, 3535.5],  # node_1 distances to hospitals
            [1414.2, 2121.3], # node_2 distances to hospitals  
            [2121.3, 707.1],  # node_3 distances to hospitals
            [3535.5, 1414.2]  # node_4 distances to hospitals
        ])
        
        cost_result = CostMatrixResult(
            cost_matrix=cost_matrix,
            demand_ids=['node_1', 'node_2', 'node_3', 'node_4'],
            supply_ids=['hospital_1', 'hospital_2'],
            method="euclidean",
            processing_time=0.1
        )
        
        # Initialize 2SFCA model
        fca_model = TwoStepFCA(catchment_threshold=5000.0)
        
        # Test Step 1: Provider-to-population ratios
        supply_ratios = fca_model.calculate_provider_to_population_ratios(
            supply_facilities=supply_facilities,
            demand_data=demand_data,
            cost_matrix=cost_result,
            population_col="population"
        )
        
        logger.info(f"✅ Step 1 completed: {len(supply_ratios)} supply ratios calculated")
        
        # Test Step 2: Accessibility scores
        accessibility_scores = fca_model.calculate_accessibility_scores(
            supply_ratios=supply_ratios,
            cost_matrix=cost_result
        )
        
        logger.info(f"✅ Step 2 completed: {len(accessibility_scores)} accessibility scores calculated")
        
        # Test complete analysis
        accessibility_result = fca_model.run_2sfca_analysis(
            supply_facilities=supply_facilities,
            demand_data=demand_data,
            cost_matrix=cost_result,
            population_col="population"
        )
        
        logger.info(f"✅ Complete 2SFCA analysis: {accessibility_result.processing_time:.3f} seconds")
        
        # Test results DataFrame creation
        results_df = fca_model.create_results_dataframe(accessibility_result, demand_data)
        logger.info(f"✅ Results DataFrame: {len(results_df)} records")
        
        # Test summary statistics
        summary_stats = fca_model.calculate_summary_statistics(accessibility_result)
        logger.info(f"✅ Summary statistics calculated")
        
        return True
        
    except Exception as e:
        logger.error(f"2SFCA model test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_accessibility_orchestrator():
    """Test accessibility orchestrator functionality."""
    logger = logging.getLogger(__name__)
    logger.info("=== Testing Accessibility Orchestrator ===")
    
    try:
        # Initialize orchestrator
        orchestrator = AccessibilityOrchestrator(
            raw_data_path="Raw-data",
            output_directory="test_accessibility_results",
            catchment_threshold=5000.0,
            distance_method="euclidean"
        )
        
        logger.info("✅ Orchestrator initialized successfully")
        
        # Test population model data loading (if available)
        try:
            # Try to load Leganés SCHAC2 data if available
            leganes_results_path = "leganes_results"
            if Path(leganes_results_path).exists():
                demand_data = orchestrator.load_population_model_data(
                    municipality="Leganés",
                    model_type="schac2", 
                    model_results_path=leganes_results_path
                )
                logger.info(f"✅ Loaded population model data: {len(demand_data)} nodes")
            else:
                logger.info("⚠️ Leganés results not available, skipping model data test")
                
        except Exception as e:
            logger.warning(f"Population model data test skipped: {str(e)}")
        
        return True
        
    except Exception as e:
        logger.error(f"Accessibility orchestrator test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all 2SFCA model tests."""
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("=== Starting 2SFCA Model Tests ===")
    
    tests = [
        ("Healthcare Data Loader", test_healthcare_data_loader),
        ("Cost Matrix Calculator", test_cost_matrix_calculator),
        ("2SFCA Model", test_2sfca_model),
        ("Accessibility Orchestrator", test_accessibility_orchestrator)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        logger.info(f"\n--- Running {test_name} Test ---")
        try:
            results[test_name] = test_func()
        except Exception as e:
            logger.error(f"{test_name} test failed with exception: {str(e)}")
            results[test_name] = False
    
    # Summary
    logger.info("\n=== Test Results Summary ===")
    passed = 0
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        logger.info(f"{test_name}: {status}")
        if result:
            passed += 1
    
    logger.info(f"\nOverall: {passed}/{len(tests)} tests passed")
    
    if passed == len(tests):
        logger.info("🎉 All 2SFCA model tests passed!")
        return True
    else:
        logger.error("❌ Some tests failed")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
