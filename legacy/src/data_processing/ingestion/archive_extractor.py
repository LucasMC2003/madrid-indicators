"""
Archive Extractor

Handles extraction of compressed files (ZIP, CAT.gz, multi-part archives) 
for the Madrid Community geospatial data processing engine.
"""

import gzip
import logging
import shutil
import zipfile
from pathlib import Path
from typing import List, Optional, Union, Dict, Any
import tempfile
import os


logger = logging.getLogger(__name__)


class ArchiveExtractor:
    """Generic extractor for various archive formats used in Madrid Community data."""
    
    def __init__(self, temp_dir: Optional[Union[str, Path]] = None):
        """Initialize the archive extractor.
        
        Args:
            temp_dir: Directory for temporary extraction (default: system temp)
        """
        self.temp_dir = Path(temp_dir) if temp_dir else Path(tempfile.gettempdir())
        self.extracted_files: Dict[str, List[Path]] = {}
        
    def extract_zip_archive(
        self, 
        zip_path: Union[str, Path], 
        extract_to: Optional[Union[str, Path]] = None
    ) -> List[Path]:
        """Extract a ZIP archive.
        
        Args:
            zip_path: Path to the ZIP file
            extract_to: Directory to extract to (default: temp directory)
            
        Returns:
            List of extracted file paths
            
        Raises:
            FileNotFoundError: If ZIP file doesn't exist
            zipfile.BadZipFile: If ZIP file is corrupted
        """
        zip_path = Path(zip_path)
        
        if not zip_path.exists():
            raise FileNotFoundError(f"ZIP file not found: {zip_path}")
            
        if extract_to is None:
            extract_to = self.temp_dir / f"extracted_{zip_path.stem}"
        else:
            extract_to = Path(extract_to)
            
        extract_to.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Extracting ZIP archive: {zip_path}")
        
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_to)
                
            # Get list of extracted files
            extracted_files = list(extract_to.rglob('*'))
            extracted_files = [f for f in extracted_files if f.is_file()]
            
            # Store extraction info
            self.extracted_files[str(zip_path)] = extracted_files
            
            logger.info(f"Extracted {len(extracted_files)} files from {zip_path.name}")
            return extracted_files
            
        except zipfile.BadZipFile as e:
            logger.error(f"Corrupted ZIP file: {zip_path}")
            raise
        except Exception as e:
            logger.error(f"Error extracting ZIP file {zip_path}: {str(e)}")
            raise
            
    def extract_multipart_zip(
        self, 
        base_path: Union[str, Path], 
        extract_to: Optional[Union[str, Path]] = None
    ) -> List[Path]:
        """Extract multi-part ZIP archive (e.g., .zip, .z01, .z02, .z03).
        
        Args:
            base_path: Path to the base ZIP file or directory containing parts
            extract_to: Directory to extract to (default: temp directory)
            
        Returns:
            List of extracted file paths
        """
        base_path = Path(base_path)
        
        # Find all parts of the multi-part archive
        if base_path.is_dir():
            # Look for ZIP files in directory
            zip_files = list(base_path.glob("*.zip"))
            if not zip_files:
                raise FileNotFoundError(f"No ZIP files found in {base_path}")
            main_zip = zip_files[0]
        else:
            main_zip = base_path
            
        # Look for additional parts (.z01, .z02, etc.)
        base_name = main_zip.stem
        parent_dir = main_zip.parent
        
        parts = [main_zip]
        part_num = 1
        while True:
            part_file = parent_dir / f"{base_name}.z{part_num:02d}"
            if part_file.exists():
                parts.append(part_file)
                part_num += 1
            else:
                break
                
        if len(parts) > 1:
            logger.info(f"Found multi-part archive with {len(parts)} parts")
            
            # For multi-part archives, we need to combine them first
            if extract_to is None:
                extract_to = self.temp_dir / f"extracted_{base_name}"
            else:
                extract_to = Path(extract_to)
                
            # Try to extract directly (some tools can handle multi-part)
            try:
                return self.extract_zip_archive(main_zip, extract_to)
            except zipfile.BadZipFile:
                logger.warning("Direct extraction failed, attempting manual combination")
                # Manual combination would require external tools like 7zip
                raise NotImplementedError(
                    "Multi-part ZIP combination requires external tools. "
                    "Please extract manually or use 7zip."
                )
        else:
            # Single ZIP file
            return self.extract_zip_archive(main_zip, extract_to)
            
    def extract_gzip_file(
        self, 
        gz_path: Union[str, Path], 
        extract_to: Optional[Union[str, Path]] = None
    ) -> Path:
        """Extract a GZIP file.
        
        Args:
            gz_path: Path to the .gz file
            extract_to: Path for extracted file (default: same dir, no .gz extension)
            
        Returns:
            Path to extracted file
        """
        gz_path = Path(gz_path)
        
        if not gz_path.exists():
            raise FileNotFoundError(f"GZIP file not found: {gz_path}")
            
        if extract_to is None:
            # Remove .gz extension for output file
            if gz_path.suffix == '.gz':
                extract_to = gz_path.with_suffix('')
            else:
                extract_to = gz_path.parent / f"{gz_path.stem}_extracted"
        else:
            extract_to = Path(extract_to)
            
        logger.info(f"Extracting GZIP file: {gz_path}")
        
        try:
            with gzip.open(gz_path, 'rb') as gz_file:
                with open(extract_to, 'wb') as out_file:
                    shutil.copyfileobj(gz_file, out_file)
                    
            logger.info(f"Extracted GZIP file to: {extract_to}")
            return extract_to
            
        except Exception as e:
            logger.error(f"Error extracting GZIP file {gz_path}: {str(e)}")
            raise
            
    def extract_cadastral_files(
        self, 
        cadastral_dir: Union[str, Path], 
        extract_to: Optional[Union[str, Path]] = None
    ) -> List[Path]:
        """Extract all CAT.gz files from cadastral directory.
        
        Args:
            cadastral_dir: Directory containing CAT.gz files
            extract_to: Directory to extract to (default: temp directory)
            
        Returns:
            List of extracted CAT file paths
        """
        cadastral_dir = Path(cadastral_dir)
        
        if not cadastral_dir.exists():
            raise FileNotFoundError(f"Cadastral directory not found: {cadastral_dir}")
            
        # Find all CAT.gz files
        cat_files = list(cadastral_dir.glob("*.CAT.gz"))
        if not cat_files:
            raise FileNotFoundError(f"No CAT.gz files found in {cadastral_dir}")
            
        if extract_to is None:
            extract_to = self.temp_dir / "cadastral_extracted"
        else:
            extract_to = Path(extract_to)
            
        extract_to.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Extracting {len(cat_files)} CAT.gz files")
        
        extracted_files = []
        for cat_file in cat_files:
            try:
                # Extract to specific subdirectory
                output_file = extract_to / cat_file.stem  # Remove .gz extension
                extracted_file = self.extract_gzip_file(cat_file, output_file)
                extracted_files.append(extracted_file)
                
            except Exception as e:
                logger.error(f"Failed to extract {cat_file}: {str(e)}")
                continue
                
        # Store extraction info
        self.extracted_files[str(cadastral_dir)] = extracted_files
        
        logger.info(f"Successfully extracted {len(extracted_files)} CAT files")
        return extracted_files
        
    def get_extracted_files(self, archive_path: str) -> List[Path]:
        """Get list of files extracted from a specific archive."""
        return self.extracted_files.get(archive_path, [])
        
    def cleanup_extracted_files(self, archive_path: Optional[str] = None) -> None:
        """Clean up extracted files.
        
        Args:
            archive_path: Specific archive to clean up (default: all)
        """
        if archive_path:
            files_to_clean = self.extracted_files.get(archive_path, [])
            for file_path in files_to_clean:
                try:
                    if file_path.exists():
                        if file_path.is_file():
                            file_path.unlink()
                        elif file_path.is_dir():
                            shutil.rmtree(file_path)
                except Exception as e:
                    logger.warning(f"Failed to clean up {file_path}: {str(e)}")
                    
            # Remove from tracking
            if archive_path in self.extracted_files:
                del self.extracted_files[archive_path]
                
        else:
            # Clean up all extracted files
            for archive_path in list(self.extracted_files.keys()):
                self.cleanup_extracted_files(archive_path)
                
        logger.info("Cleanup completed")
        
    def get_extraction_summary(self) -> Dict[str, Any]:
        """Get summary of all extractions performed."""
        summary = {
            "total_archives": len(self.extracted_files),
            "total_files": sum(len(files) for files in self.extracted_files.values()),
            "archives": {}
        }
        
        for archive_path, files in self.extracted_files.items():
            summary["archives"][archive_path] = {
                "files_count": len(files),
                "files": [str(f) for f in files]
            }
            
        return summary
