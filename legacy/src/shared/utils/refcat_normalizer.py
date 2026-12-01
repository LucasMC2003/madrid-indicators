#!/usr/bin/env python3
"""
REFCAT Normalization and Matching Utilities

Provides functions to normalize and match REFCAT codes between CAT files and PARCELA shapefiles
to improve join success rates in dasymetric modeling.
"""

import re
from typing import Dict, List, Tuple, Set, Optional
from difflib import SequenceMatcher
import pandas as pd

class RefcatNormalizer:
    """Handles REFCAT normalization and fuzzy matching between CAT and PARCELA data"""
    
    def __init__(self):
        self.cat_refcats = set()
        self.parcela_refcats = set()
        self.normalization_cache = {}
        
    def normalize_refcat(self, refcat: str) -> str:
        """Normalize a REFCAT code for better matching"""
        if refcat in self.normalization_cache:
            return self.normalization_cache[refcat]
        
        # Convert to string and clean
        normalized = str(refcat).strip().upper()
        
        # Remove common separators
        normalized = re.sub(r'[-_\s]', '', normalized)
        
        # Store in cache
        self.normalization_cache[refcat] = normalized
        return normalized
    
    def extract_coordinate_components(self, refcat: str) -> Tuple[Optional[str], Optional[str]]:
        """Extract coordinate-like components from REFCAT"""
        # Look for patterns like VK4896, VK4858 (coordinate grid references)
        coord_match = re.search(r'([A-Z]{2})(\d{4})', refcat)
        if coord_match:
            return coord_match.group(1), coord_match.group(2)
        return None, None
    
    def extract_numeric_components(self, refcat: str) -> List[str]:
        """Extract all numeric components from REFCAT"""
        return re.findall(r'\d+', refcat)
    
    def extract_alpha_components(self, refcat: str) -> List[str]:
        """Extract all alphabetic components from REFCAT"""
        return re.findall(r'[A-Z]+', refcat)
    
    def similarity_score(self, refcat1: str, refcat2: str) -> float:
        """Calculate similarity score between two REFCAT codes"""
        return SequenceMatcher(None, refcat1, refcat2).ratio()
    
    def find_best_matches(self, cat_refcats: List[str], parcela_refcats: List[str], 
                         threshold: float = 0.6) -> Dict[str, str]:
        """Find best matches between CAT and PARCELA REFCATs using multiple strategies"""
        
        matches = {}
        
        # Store for reference
        self.cat_refcats = set(cat_refcats)
        self.parcela_refcats = set(parcela_refcats)
        
        print(f"Finding matches between {len(cat_refcats)} CAT and {len(parcela_refcats)} PARCELA REFCATs...")
        
        # Strategy 1: Direct normalized matching
        direct_matches = self._direct_normalized_matching(cat_refcats, parcela_refcats)
        matches.update(direct_matches)
        print(f"Strategy 1 - Direct normalized: {len(direct_matches)} matches")
        
        # Strategy 2: Coordinate component matching
        remaining_cat = [r for r in cat_refcats if r not in matches]
        coord_matches = self._coordinate_component_matching(remaining_cat, parcela_refcats)
        matches.update(coord_matches)
        print(f"Strategy 2 - Coordinate components: {len(coord_matches)} matches")
        
        # Strategy 3: Fuzzy similarity matching
        remaining_cat = [r for r in cat_refcats if r not in matches]
        fuzzy_matches = self._fuzzy_similarity_matching(remaining_cat, parcela_refcats, threshold)
        matches.update(fuzzy_matches)
        print(f"Strategy 3 - Fuzzy similarity: {len(fuzzy_matches)} matches")
        
        # Strategy 4: Partial component matching
        remaining_cat = [r for r in cat_refcats if r not in matches]
        component_matches = self._component_based_matching(remaining_cat, parcela_refcats)
        matches.update(component_matches)
        print(f"Strategy 4 - Component matching: {len(component_matches)} matches")
        
        print(f"Total matches found: {len(matches)} ({len(matches)/len(cat_refcats)*100:.1f}%)")
        
        return matches
    
    def _direct_normalized_matching(self, cat_refcats: List[str], parcela_refcats: List[str]) -> Dict[str, str]:
        """Strategy 1: Direct matching after normalization"""
        matches = {}
        
        # Normalize all PARCELA REFCATs
        parcela_normalized = {self.normalize_refcat(r): r for r in parcela_refcats}
        
        for cat_ref in cat_refcats:
            cat_norm = self.normalize_refcat(cat_ref)
            if cat_norm in parcela_normalized:
                matches[cat_ref] = parcela_normalized[cat_norm]
        
        return matches
    
    def _coordinate_component_matching(self, cat_refcats: List[str], parcela_refcats: List[str]) -> Dict[str, str]:
        """Strategy 2: Match based on coordinate grid components (e.g., VK4896)"""
        matches = {}
        
        # Build coordinate component index for PARCELA
        parcela_coord_index = {}
        for parcela_ref in parcela_refcats:
            grid, coord = self.extract_coordinate_components(parcela_ref)
            if grid and coord:
                key = f"{grid}{coord}"
                if key not in parcela_coord_index:
                    parcela_coord_index[key] = []
                parcela_coord_index[key].append(parcela_ref)
        
        # Match CAT REFCATs by coordinate components
        for cat_ref in cat_refcats:
            grid, coord = self.extract_coordinate_components(cat_ref)
            if grid and coord:
                key = f"{grid}{coord}"
                if key in parcela_coord_index:
                    # Take the first match (could be improved with additional criteria)
                    matches[cat_ref] = parcela_coord_index[key][0]
        
        return matches
    
    def _fuzzy_similarity_matching(self, cat_refcats: List[str], parcela_refcats: List[str], 
                                  threshold: float) -> Dict[str, str]:
        """Strategy 3: Fuzzy string matching with similarity threshold"""
        matches = {}
        
        for cat_ref in cat_refcats:
            best_match = None
            best_score = 0.0
            
            for parcela_ref in parcela_refcats:
                score = self.similarity_score(cat_ref, parcela_ref)
                if score > best_score and score >= threshold:
                    best_score = score
                    best_match = parcela_ref
            
            if best_match:
                matches[cat_ref] = best_match
        
        return matches
    
    def _component_based_matching(self, cat_refcats: List[str], parcela_refcats: List[str]) -> Dict[str, str]:
        """Strategy 4: Match based on shared numeric/alphabetic components"""
        matches = {}
        
        # Build component index for PARCELA
        parcela_component_index = {}
        for parcela_ref in parcela_refcats:
            numeric_parts = self.extract_numeric_components(parcela_ref)
            alpha_parts = self.extract_alpha_components(parcela_ref)
            
            # Create composite key from components
            key = ''.join(sorted(numeric_parts + alpha_parts))
            if key not in parcela_component_index:
                parcela_component_index[key] = []
            parcela_component_index[key].append(parcela_ref)
        
        # Match CAT REFCATs by component similarity
        for cat_ref in cat_refcats:
            numeric_parts = self.extract_numeric_components(cat_ref)
            alpha_parts = self.extract_alpha_components(cat_ref)
            
            key = ''.join(sorted(numeric_parts + alpha_parts))
            if key in parcela_component_index:
                matches[cat_ref] = parcela_component_index[key][0]
        
        return matches
    
    def create_mapping_dataframe(self, matches: Dict[str, str]) -> pd.DataFrame:
        """Create a DataFrame with the REFCAT mapping for analysis"""
        mapping_data = []
        for cat_ref, parcela_ref in matches.items():
            mapping_data.append({
                'cat_refcat': cat_ref,
                'parcela_refcat': parcela_ref,
                'similarity_score': self.similarity_score(cat_ref, parcela_ref),
                'cat_coords': self.extract_coordinate_components(cat_ref),
                'parcela_coords': self.extract_coordinate_components(parcela_ref)
            })
        
        return pd.DataFrame(mapping_data)
    
    def analyze_match_quality(self, matches: Dict[str, str]) -> Dict[str, float]:
        """Analyze the quality of matches found"""
        if not matches:
            return {'avg_similarity': 0.0, 'high_quality_matches': 0.0}
        
        similarities = [self.similarity_score(cat_ref, parcela_ref) 
                       for cat_ref, parcela_ref in matches.items()]
        
        avg_similarity = sum(similarities) / len(similarities)
        high_quality_matches = sum(1 for s in similarities if s >= 0.8) / len(similarities)
        
        return {
            'avg_similarity': avg_similarity,
            'high_quality_matches': high_quality_matches,
            'total_matches': len(matches)
        }

def test_refcat_normalizer():
    """Test the REFCAT normalizer with sample data"""
    
    # Sample data from diagnosis
    cat_samples = [
        '9055506VK4896S', '9055540VK4885S', '28006A01900043', 
        '28006A01000297', '28006A00900022'
    ]
    
    parcela_samples = [
        '17308X2VK5813B', '6082804VK4858S', '78655Q4VK4876N',
        '5983102VK4858S', '5376701VK4857N'
    ]
    
    normalizer = RefcatNormalizer()
    matches = normalizer.find_best_matches(cat_samples, parcela_samples, threshold=0.3)
    
    print("\nTest Results:")
    for cat_ref, parcela_ref in matches.items():
        score = normalizer.similarity_score(cat_ref, parcela_ref)
        print(f"  {cat_ref} -> {parcela_ref} (similarity: {score:.3f})")
    
    quality = normalizer.analyze_match_quality(matches)
    print(f"\nMatch Quality: {quality}")

if __name__ == "__main__":
    test_refcat_normalizer()
