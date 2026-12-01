#!/usr/bin/env python3
"""
Quick test script to verify municipality boundary visibility improvements.
"""

import logging
import sys
import os
from pathlib import Path

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from visualization import (
    VisualizationOrchestrator,
    ModelType
)

def setup_logging():
    """Configure logging."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger(__name__)

def main():
    """Test boundary visibility with updated styling."""
    logger = setup_logging()
    logger.info("Testing municipality boundary visibility improvements...")
    
    try:
        # Initialize orchestrator
        orchestrator = VisualizationOrchestrator(
            municipality="alcobendas",
            output_dir="results_Alcobendas"
        )
        
        # Load SCHAC2 model (smallest dataset for quick test)
        orchestrator.load_model_data(
            model_name="schac2",
            model_type=ModelType.SCHAC2,
            data_path="results_Alcobendas/schac2_population_nodes.csv"
        )
        
        # Generate single model visualization to test boundary
        output_path = orchestrator.create_single_model_visualization(
            model_name="schac2",
            output_path="results_Alcobendas/test_boundary_visibility.png",
            title="Alcobendas - Boundary Visibility Test",
            show_nodes=True,
            show_areas=True,
            show_labels=False,
            show_legend=True
        )
        
        logger.info(f"✅ Test visualization created: {output_path}")
        logger.info("🔍 Check the red boundary line - it should now be much more visible!")
        logger.info("   - Color: Bright red (#FF0000)")
        logger.info("   - Width: 4.0 pixels (doubled from 2.0)")
        logger.info("   - Z-order: 100 (on top of all other elements)")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
