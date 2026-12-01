"""
Batch Processor

Processes multiple municipalities in batch mode with parallel processing,
progress tracking, and comprehensive reporting.
"""

import sys
import pandas as pd
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
import logging
import time
import json
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from .data_loader import MunicipalityDataLoader, MunicipalityData
from .municipality_processor import MunicipalityProcessor, ProcessingConfig, ProcessingResult

@dataclass
class BatchConfig:
    """Configuration for batch processing"""
    # Data sources
    raw_data_dir: Path
    population_csv_path: Path
    output_base_dir: Path
    
    # Processing settings
    processing_config: ProcessingConfig
    
    # Batch settings
    max_workers: int = 4
    municipality_filter: Optional[List[str]] = None  # Process only specific municipalities
    population_threshold: Optional[int] = None  # Process only municipalities above population threshold
    skip_existing: bool = True  # Skip municipalities that already have output directories
    
    # Logging and reporting
    log_level: str = "INFO"
    save_progress: bool = True
    progress_file: Optional[Path] = None

@dataclass
class BatchResult:
    """Result of batch processing"""
    total_municipalities: int
    processed_municipalities: int
    successful_municipalities: int
    failed_municipalities: int
    skipped_municipalities: int
    
    total_processing_time: float
    average_processing_time: float
    
    municipality_results: List[ProcessingResult]
    error_summary: Dict[str, List[str]]
    
    # Performance statistics
    total_dasymetric_nodes: int = 0
    total_kmeans_clusters: int = 0
    total_schac_clusters: int = 0
    total_schac2_clusters: int = 0
    
    def get_success_rate(self) -> float:
        """Get overall success rate"""
        if self.processed_municipalities == 0:
            return 0.0
        return self.successful_municipalities / self.processed_municipalities

class BatchProcessor:
    """Processes multiple municipalities in batch mode"""
    
    def __init__(self, config: BatchConfig):
        """
        Initialize batch processor
        
        Args:
            config: Batch processing configuration
        """
        self.config = config
        self.logger = self._setup_logging()
        
        # Initialize data loader
        self.data_loader = MunicipalityDataLoader(
            self.config.raw_data_dir,
            self.config.population_csv_path
        )
        
        # Create output directory
        self.config.output_base_dir.mkdir(parents=True, exist_ok=True)
        
        # Progress tracking
        self.progress_file = (self.config.progress_file or 
                            self.config.output_base_dir / 'batch_progress.json')
        self.completed_municipalities = self._load_progress()
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging for batch processing"""
        logger = logging.getLogger(__name__)
        logger.setLevel(getattr(logging, self.config.log_level.upper()))
        
        # Create file handler
        log_file = self.config.output_base_dir / 'batch_processing.log'
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        
        # Create console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, self.config.log_level.upper()))
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # Add handlers
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger
    
    def _load_progress(self) -> set:
        """Load progress from previous runs"""
        if self.progress_file.exists():
            try:
                with open(self.progress_file, 'r') as f:
                    progress_data = json.load(f)
                return set(progress_data.get('completed_municipalities', []))
            except Exception as e:
                self.logger.warning(f"Could not load progress file: {e}")
        return set()
    
    def _save_progress(self, completed_municipality: str):
        """Save progress to file"""
        if self.config.save_progress:
            self.completed_municipalities.add(completed_municipality)
            progress_data = {
                'last_updated': datetime.now().isoformat(),
                'completed_municipalities': list(self.completed_municipalities)
            }
            
            try:
                with open(self.progress_file, 'w') as f:
                    json.dump(progress_data, f, indent=2)
            except Exception as e:
                self.logger.warning(f"Could not save progress: {e}")
    
    def get_municipalities_to_process(self) -> List[MunicipalityData]:
        """Get list of municipalities to process based on filters"""
        all_municipalities = self.data_loader.load_all_municipalities()
        
        municipalities_to_process = []
        
        for muni_data in all_municipalities:
            # Apply municipality filter
            if (self.config.municipality_filter and 
                muni_data.municipality_code not in self.config.municipality_filter):
                continue
            
            # Apply population threshold
            if (self.config.population_threshold and 
                muni_data.population < self.config.population_threshold):
                continue
            
            # Check if already processed
            if (self.config.skip_existing and 
                muni_data.municipality_code in self.completed_municipalities):
                self.logger.info(f"Skipping {muni_data.municipality_name} (already processed)")
                continue
            
            # Check if output directory exists
            if self.config.skip_existing:
                expected_output_dir = (self.config.output_base_dir / 
                                     f"{muni_data.municipality_code}_{muni_data.municipality_name.replace(' ', '_').replace(',', '')}")
                if expected_output_dir.exists():
                    self.logger.info(f"Skipping {muni_data.municipality_name} (output directory exists)")
                    continue
            
            municipalities_to_process.append(muni_data)
        
        return municipalities_to_process
    
    def process_single_municipality(self, municipality_data: MunicipalityData) -> ProcessingResult:
        """Process a single municipality (for use in parallel processing)"""
        try:
            # Create processor with updated output directory
            processor_config = ProcessingConfig(
                output_base_dir=self.config.output_base_dir,
                create_subdirectories=self.config.processing_config.create_subdirectories,
                run_dasymetric=self.config.processing_config.run_dasymetric,
                run_kmeans=self.config.processing_config.run_kmeans,
                run_schac=self.config.processing_config.run_schac,
                run_schac2=self.config.processing_config.run_schac2,
                dasymetric_cell_size=self.config.processing_config.dasymetric_cell_size,
                dasymetric_crs=self.config.processing_config.dasymetric_crs,
                kmeans_k_range=self.config.processing_config.kmeans_k_range,
                kmeans_method=self.config.processing_config.kmeans_method,
                kmeans_generate_voronoi=self.config.processing_config.kmeans_generate_voronoi,
                schac_min_clusters=self.config.processing_config.schac_min_clusters,
                schac_max_clusters=self.config.processing_config.schac_max_clusters,
                schac_population_weight=self.config.processing_config.schac_population_weight,
                schac2_top_n_priority=self.config.processing_config.schac2_top_n_priority,
                schac2_population_threshold_pct=self.config.processing_config.schac2_population_threshold_pct,
                schac2_min_clusters=self.config.processing_config.schac2_min_clusters,
                schac2_max_clusters=self.config.processing_config.schac2_max_clusters,
                max_processing_time_minutes=self.config.processing_config.max_processing_time_minutes,
                enable_detailed_logging=False  # Reduce logging in parallel mode
            )
            
            processor = MunicipalityProcessor(processor_config)
            return processor.process_municipality(municipality_data)
            
        except Exception as e:
            return ProcessingResult(
                municipality_code=municipality_data.municipality_code,
                municipality_name=municipality_data.municipality_name,
                population=municipality_data.population,
                success=False,
                processing_time=0.0,
                error_message=str(e)
            )
    
    def run_batch_processing(self) -> BatchResult:
        """Run batch processing for all selected municipalities"""
        start_time = time.time()
        
        # Get municipalities to process
        municipalities = self.get_municipalities_to_process()
        
        self.logger.info(f"Starting batch processing for {len(municipalities)} municipalities")
        self.logger.info(f"Using {self.config.max_workers} parallel workers")
        
        # Initialize result tracking
        results = []
        error_summary = {}
        skipped_count = len(self.data_loader.get_available_municipalities()) - len(municipalities)
        
        # Process municipalities in parallel
        if self.config.max_workers > 1:
            with ProcessPoolExecutor(max_workers=self.config.max_workers) as executor:
                # Submit all tasks
                future_to_municipality = {
                    executor.submit(self.process_single_municipality, muni_data): muni_data
                    for muni_data in municipalities
                }
                
                # Process completed tasks
                for future in as_completed(future_to_municipality):
                    municipality_data = future_to_municipality[future]
                    
                    try:
                        result = future.result()
                        results.append(result)
                        
                        # Save progress
                        self._save_progress(result.municipality_code)
                        
                        # Log progress
                        status = "✅ SUCCESS" if result.success else "❌ FAILED"
                        self.logger.info(f"{status} - {result.municipality_name} "
                                       f"({len(results)}/{len(municipalities)}) "
                                       f"- {result.processing_time:.1f}s")
                        
                        if not result.success and result.error_message:
                            error_type = result.error_message.split(':')[0]
                            if error_type not in error_summary:
                                error_summary[error_type] = []
                            error_summary[error_type].append(result.municipality_name)
                        
                    except Exception as e:
                        self.logger.error(f"Failed to process {municipality_data.municipality_name}: {e}")
                        results.append(ProcessingResult(
                            municipality_code=municipality_data.municipality_code,
                            municipality_name=municipality_data.municipality_name,
                            population=municipality_data.population,
                            success=False,
                            processing_time=0.0,
                            error_message=str(e)
                        ))
        else:
            # Sequential processing
            for i, municipality_data in enumerate(municipalities, 1):
                self.logger.info(f"Processing {municipality_data.municipality_name} "
                               f"({i}/{len(municipalities)})")
                
                result = self.process_single_municipality(municipality_data)
                results.append(result)
                
                # Save progress
                self._save_progress(result.municipality_code)
                
                # Log result
                status = "✅ SUCCESS" if result.success else "❌ FAILED"
                self.logger.info(f"{status} - {result.municipality_name} - {result.processing_time:.1f}s")
        
        # Calculate statistics
        total_processing_time = time.time() - start_time
        successful_results = [r for r in results if r.success]
        failed_results = [r for r in results if not r.success]
        
        # Create batch result
        batch_result = BatchResult(
            total_municipalities=len(self.data_loader.get_available_municipalities()),
            processed_municipalities=len(results),
            successful_municipalities=len(successful_results),
            failed_municipalities=len(failed_results),
            skipped_municipalities=skipped_count,
            total_processing_time=total_processing_time,
            average_processing_time=sum(r.processing_time for r in results) / len(results) if results else 0,
            municipality_results=results,
            error_summary=error_summary,
            total_dasymetric_nodes=sum(r.dasymetric_nodes_count for r in successful_results),
            total_kmeans_clusters=sum(r.kmeans_optimal_k for r in successful_results if r.kmeans_success),
            total_schac_clusters=sum(r.schac_final_clusters for r in successful_results if r.schac_success),
            total_schac2_clusters=sum(r.schac2_final_clusters for r in successful_results if r.schac2_success)
        )
        
        # Save batch summary
        self._save_batch_summary(batch_result)
        
        # Log final summary
        self.logger.info(f"🎉 Batch processing completed!")
        self.logger.info(f"📊 Results: {batch_result.successful_municipalities}/{batch_result.processed_municipalities} successful "
                        f"({batch_result.get_success_rate():.1%} success rate)")
        self.logger.info(f"⏱️  Total time: {total_processing_time:.1f}s "
                        f"(avg: {batch_result.average_processing_time:.1f}s per municipality)")
        
        return batch_result
    
    def _save_batch_summary(self, batch_result: BatchResult):
        """Save batch processing summary"""
        summary_path = self.config.output_base_dir / 'batch_summary.json'
        
        summary_data = {
            'batch_info': {
                'timestamp': datetime.now().isoformat(),
                'total_municipalities': batch_result.total_municipalities,
                'processed_municipalities': batch_result.processed_municipalities,
                'successful_municipalities': batch_result.successful_municipalities,
                'failed_municipalities': batch_result.failed_municipalities,
                'skipped_municipalities': batch_result.skipped_municipalities,
                'success_rate': batch_result.get_success_rate(),
                'total_processing_time': batch_result.total_processing_time,
                'average_processing_time': batch_result.average_processing_time
            },
            'aggregate_statistics': {
                'total_dasymetric_nodes': batch_result.total_dasymetric_nodes,
                'total_kmeans_clusters': batch_result.total_kmeans_clusters,
                'total_schac_clusters': batch_result.total_schac_clusters,
                'total_schac2_clusters': batch_result.total_schac2_clusters
            },
            'error_summary': batch_result.error_summary,
            'municipality_results': [
                {
                    'municipality_code': r.municipality_code,
                    'municipality_name': r.municipality_name,
                    'population': r.population,
                    'success': r.success,
                    'processing_time': r.processing_time,
                    'error_message': r.error_message,
                    'dasymetric_success': r.dasymetric_success,
                    'dasymetric_nodes_count': r.dasymetric_nodes_count,
                    'kmeans_success': r.kmeans_success,
                    'kmeans_optimal_k': r.kmeans_optimal_k,
                    'schac_success': r.schac_success,
                    'schac_final_clusters': r.schac_final_clusters,
                    'schac2_success': r.schac2_success,
                    'schac2_final_clusters': r.schac2_final_clusters,
                    'schac2_reduction_ratio': r.schac2_reduction_ratio
                }
                for r in batch_result.municipality_results
            ]
        }
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary_data, f, indent=2, ensure_ascii=False)
        
        # Also save CSV summary for easy analysis
        csv_path = self.config.output_base_dir / 'batch_results.csv'
        results_df = pd.DataFrame([
            {
                'municipality_code': r.municipality_code,
                'municipality_name': r.municipality_name,
                'population': r.population,
                'success': r.success,
                'processing_time': r.processing_time,
                'dasymetric_success': r.dasymetric_success,
                'dasymetric_nodes': r.dasymetric_nodes_count,
                'kmeans_success': r.kmeans_success,
                'kmeans_k': r.kmeans_optimal_k,
                'schac_success': r.schac_success,
                'schac_clusters': r.schac_final_clusters,
                'schac2_success': r.schac2_success,
                'schac2_clusters': r.schac2_final_clusters,
                'schac2_reduction': r.schac2_reduction_ratio,
                'error_message': r.error_message
            }
            for r in batch_result.municipality_results
        ])
        results_df.to_csv(csv_path, index=False)
