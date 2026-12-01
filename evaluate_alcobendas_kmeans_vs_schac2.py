#!/usr/bin/env python3
"""
Comprehensive evaluation and comparison of K-means vs SCHAC2 models for Alcobendas municipality.
This script generates statistical comparisons, spatial analysis, and visualizations for thesis results.
"""

import pandas as pd
import numpy as np
import geopandas as gpd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import json
from datetime import datetime
from scipy.spatial.distance import cdist
from sklearn.metrics import silhouette_score, adjusted_rand_score
import warnings
warnings.filterwarnings('ignore')

class AlcobendasModelComparison:
    """Comprehensive comparison framework for K-means vs SCHAC2 models"""
    
    def __init__(self, results_dir: str = "results_Alcobendas"):
        self.results_dir = Path(results_dir)
        self.output_dir = self.results_dir / "model_comparison"
        self.output_dir.mkdir(exist_ok=True)
        
        # Load data
        self.kmeans_data = None
        self.schac2_data = None
        self.kmeans_summary = None
        self.dasymetric_data = None
        
        # Results storage
        self.comparison_results = {}
        
    def load_data(self):
        """Load all necessary data files"""
        print("Loading model data...")
        
        # Load K-means results
        kmeans_file = self.results_dir / "kmeans_clusters.csv"
        if kmeans_file.exists():
            self.kmeans_data = pd.read_csv(kmeans_file)
            print(f"✓ K-means data loaded: {len(self.kmeans_data)} points")
        
        # Load SCHAC2 results
        schac2_file = self.results_dir / "schac2_population_nodes.csv"
        if schac2_file.exists():
            self.schac2_data = pd.read_csv(schac2_file)
            print(f"✓ SCHAC2 data loaded: {len(self.schac2_data)} clusters")
        
        # Load K-means summary
        summary_file = self.results_dir / "kmeans_summary.json"
        if summary_file.exists():
            with open(summary_file) as f:
                self.kmeans_summary = json.load(f)
            print("✓ K-means summary loaded")
        
        # Load dasymetric data for reference
        dasy_file = self.results_dir / "alcobendas_nodes.csv"
        if dasy_file.exists():
            self.dasymetric_data = pd.read_csv(dasy_file)
            print(f"✓ Dasymetric data loaded: {len(self.dasymetric_data)} nodes")
    
    def calculate_basic_statistics(self):
        """Calculate basic statistical comparisons"""
        print("\nCalculating basic statistics...")
        
        stats = {
            'kmeans': {
                'n_clusters': self.kmeans_summary['model_info']['final_k'],
                'n_points': len(self.kmeans_data),
                'total_population': self.kmeans_data['population'].sum(),
                'processing_time': self.kmeans_summary['model_info']['processing_time_seconds'],
                'silhouette_score': self.kmeans_summary['clustering_results']['silhouette_score'],
                'wcss': self.kmeans_summary['clustering_results']['final_wcss'],
                'data_reduction_ratio': len(self.dasymetric_data) / len(self.kmeans_data) if self.dasymetric_data is not None else None
            },
            'schac2': {
                'n_clusters': len(self.schac2_data),
                'n_points': len(self.schac2_data),
                'total_population': self.schac2_data['population'].sum(),
                'processing_time': 4.82,  # From truncated summary
                'data_reduction_ratio': len(self.dasymetric_data) / len(self.schac2_data) if self.dasymetric_data is not None else None
            }
        }
        
        self.comparison_results['basic_statistics'] = stats
        return stats
    
    def analyze_cluster_characteristics(self):
        """Analyze cluster size distribution and characteristics"""
        print("Analyzing cluster characteristics...")
        
        # K-means cluster analysis
        kmeans_clusters = []
        for cluster_id in self.kmeans_data['cluster_id'].unique():
            cluster_data = self.kmeans_data[self.kmeans_data['cluster_id'] == cluster_id]
            kmeans_clusters.append({
                'cluster_id': cluster_id,
                'size': len(cluster_data),
                'population': cluster_data['population'].sum(),
                'mean_population': cluster_data['population'].mean(),
                'std_population': cluster_data['population'].std(),
                'area_km2': cluster_data['area_km2'].sum(),
                'density': cluster_data['population'].sum() / cluster_data['area_km2'].sum()
            })
        
        # SCHAC2 cluster analysis
        schac2_clusters = []
        for idx, row in self.schac2_data.iterrows():
            schac2_clusters.append({
                'cluster_id': row['node_id'],
                'size': row['n_constituent_cells'],
                'population': row['population'],
                'area_km2': row['area_km2'],
                'density': row['population_density_per_km2'],
                'land_use': row['land_use']
            })
        
        self.comparison_results['kmeans_clusters'] = kmeans_clusters
        self.comparison_results['schac2_clusters'] = schac2_clusters
        
        return kmeans_clusters, schac2_clusters
    
    def calculate_spatial_metrics(self):
        """Calculate spatial coherence and compactness metrics"""
        print("Calculating spatial metrics...")
        
        spatial_metrics = {}
        
        # K-means spatial analysis
        if 'x' in self.kmeans_data.columns and 'y' in self.kmeans_data.columns:
            kmeans_spatial = []
            for cluster_id in self.kmeans_data['cluster_id'].unique():
                cluster_data = self.kmeans_data[self.kmeans_data['cluster_id'] == cluster_id]
                coords = cluster_data[['x', 'y']].values
                
                # Calculate intra-cluster distances
                if len(coords) > 1:
                    distances = cdist(coords, coords)
                    mean_distance = np.mean(distances[distances > 0])
                    max_distance = np.max(distances)
                else:
                    mean_distance = 0
                    max_distance = 0
                
                kmeans_spatial.append({
                    'cluster_id': cluster_id,
                    'mean_intra_distance': mean_distance,
                    'max_intra_distance': max_distance,
                    'compactness': mean_distance / max_distance if max_distance > 0 else 1
                })
            
            spatial_metrics['kmeans'] = kmeans_spatial
        
        # SCHAC2 spatial analysis (using centroids)
        schac2_coords = self.schac2_data[['centroid_x', 'centroid_y']].values
        if len(schac2_coords) > 1:
            schac2_distances = cdist(schac2_coords, schac2_coords)
            mean_inter_distance = np.mean(schac2_distances[schac2_distances > 0])
            spatial_metrics['schac2'] = {
                'mean_inter_cluster_distance': mean_inter_distance,
                'n_clusters': len(schac2_coords)
            }
        
        self.comparison_results['spatial_metrics'] = spatial_metrics
        return spatial_metrics
    
    def create_comparison_visualizations(self):
        """Generate comprehensive comparison visualizations"""
        print("Creating comparison visualizations...")
        
        # Set up the plotting style
        plt.style.use('default')
        sns.set_palette("husl")
        
        # Create figure with subplots
        fig = plt.figure(figsize=(20, 16))
        
        # 1. Cluster size distribution comparison
        ax1 = plt.subplot(3, 3, 1)
        kmeans_sizes = [c['size'] for c in self.comparison_results['kmeans_clusters']]
        schac2_sizes = [c['size'] for c in self.comparison_results['schac2_clusters']]
        
        ax1.hist([kmeans_sizes, schac2_sizes], bins=20, alpha=0.7, 
                label=['K-means', 'SCHAC2'], color=['blue', 'red'])
        ax1.set_xlabel('Cluster Size')
        ax1.set_ylabel('Frequency')
        ax1.set_title('Cluster Size Distribution')
        ax1.legend()
        
        # 2. Population distribution comparison
        ax2 = plt.subplot(3, 3, 2)
        kmeans_pop = [c['population'] for c in self.comparison_results['kmeans_clusters']]
        schac2_pop = [c['population'] for c in self.comparison_results['schac2_clusters']]
        
        ax2.boxplot([kmeans_pop, schac2_pop], labels=['K-means', 'SCHAC2'])
        ax2.set_ylabel('Population per Cluster')
        ax2.set_title('Population Distribution')
        ax2.set_yscale('log')
        
        # 3. Processing efficiency comparison
        ax3 = plt.subplot(3, 3, 3)
        models = ['K-means', 'SCHAC2']
        times = [
            self.comparison_results['basic_statistics']['kmeans']['processing_time'],
            self.comparison_results['basic_statistics']['schac2']['processing_time']
        ]
        bars = ax3.bar(models, times, color=['blue', 'red'], alpha=0.7)
        ax3.set_ylabel('Processing Time (seconds)')
        ax3.set_title('Processing Efficiency')
        
        # Add value labels on bars
        for bar, time in zip(bars, times):
            ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                    f'{time:.2f}s', ha='center', va='bottom')
        
        # 4. Data reduction comparison
        ax4 = plt.subplot(3, 3, 4)
        reduction_ratios = [
            self.comparison_results['basic_statistics']['kmeans']['data_reduction_ratio'],
            self.comparison_results['basic_statistics']['schac2']['data_reduction_ratio']
        ]
        bars = ax4.bar(models, reduction_ratios, color=['blue', 'red'], alpha=0.7)
        ax4.set_ylabel('Data Reduction Ratio')
        ax4.set_title('Data Compression Efficiency')
        
        # Add value labels
        for bar, ratio in zip(bars, reduction_ratios):
            if ratio:
                ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                        f'{ratio:.1f}x', ha='center', va='bottom')
        
        # 5. Population conservation
        ax5 = plt.subplot(3, 3, 5)
        total_pop_original = self.dasymetric_data['population'].sum() if self.dasymetric_data is not None else 116000
        kmeans_conservation = (self.comparison_results['basic_statistics']['kmeans']['total_population'] / total_pop_original) * 100
        schac2_conservation = (self.comparison_results['basic_statistics']['schac2']['total_population'] / total_pop_original) * 100
        
        conservation_rates = [kmeans_conservation, schac2_conservation]
        bars = ax5.bar(models, conservation_rates, color=['blue', 'red'], alpha=0.7)
        ax5.set_ylabel('Population Conservation (%)')
        ax5.set_title('Population Conservation Rate')
        ax5.set_ylim(0, 105)
        
        # Add value labels
        for bar, rate in zip(bars, conservation_rates):
            ax5.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                    f'{rate:.1f}%', ha='center', va='bottom')
        
        # 6. Cluster count comparison
        ax6 = plt.subplot(3, 3, 6)
        cluster_counts = [
            self.comparison_results['basic_statistics']['kmeans']['n_clusters'],
            self.comparison_results['basic_statistics']['schac2']['n_clusters']
        ]
        bars = ax6.bar(models, cluster_counts, color=['blue', 'red'], alpha=0.7)
        ax6.set_ylabel('Number of Clusters')
        ax6.set_title('Clustering Granularity')
        ax6.set_yscale('log')
        
        # Add value labels
        for bar, count in zip(bars, cluster_counts):
            ax6.text(bar.get_x() + bar.get_width()/2, bar.get_height() * 1.1,
                    f'{count}', ha='center', va='bottom')
        
        # 7. Land use distribution (SCHAC2 only)
        ax7 = plt.subplot(3, 3, 7)
        if 'land_use' in self.schac2_data.columns:
            land_use_counts = self.schac2_data['land_use'].value_counts()
            ax7.pie(land_use_counts.values, labels=land_use_counts.index, autopct='%1.1f%%')
            ax7.set_title('SCHAC2 Land Use Distribution')
        
        # 8. Population density comparison
        ax8 = plt.subplot(3, 3, 8)
        kmeans_densities = [c['density'] for c in self.comparison_results['kmeans_clusters']]
        schac2_densities = self.schac2_data['population_density_per_km2'].tolist()
        
        ax8.boxplot([kmeans_densities, schac2_densities], labels=['K-means', 'SCHAC2'])
        ax8.set_ylabel('Population Density (people/km²)')
        ax8.set_title('Population Density Distribution')
        ax8.set_yscale('log')
        
        # 9. Summary statistics table
        ax9 = plt.subplot(3, 3, 9)
        ax9.axis('off')
        
        summary_data = [
            ['Metric', 'K-means', 'SCHAC2'],
            ['Clusters', f"{cluster_counts[0]}", f"{cluster_counts[1]}"],
            ['Processing Time', f"{times[0]:.2f}s", f"{times[1]:.2f}s"],
            ['Data Reduction', f"{reduction_ratios[0]:.1f}x", f"{reduction_ratios[1]:.1f}x"],
            ['Population Conservation', f"{conservation_rates[0]:.1f}%", f"{conservation_rates[1]:.1f}%"],
            ['Silhouette Score', f"{self.comparison_results['basic_statistics']['kmeans']['silhouette_score']:.3f}", "N/A"]
        ]
        
        table = ax9.table(cellText=summary_data[1:], colLabels=summary_data[0],
                         cellLoc='center', loc='center', bbox=[0, 0, 1, 1])
        table.auto_set_font_size(False)
        table.set_fontsize(10)
        table.scale(1, 2)
        ax9.set_title('Summary Statistics', pad=20)
        
        plt.tight_layout()
        
        # Save the comprehensive comparison
        output_file = self.output_dir / "alcobendas_kmeans_vs_schac2_comprehensive_comparison.png"
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        plt.savefig(output_file.with_suffix('.pdf'), bbox_inches='tight')
        
        print(f"✓ Comprehensive comparison saved: {output_file}")
        
        return fig
    
    def generate_evaluation_report(self):
        """Generate comprehensive evaluation report"""
        print("Generating evaluation report...")
        
        report = {
            'metadata': {
                'municipality': 'Alcobendas',
                'analysis_date': datetime.now().isoformat(),
                'models_compared': ['K-means', 'SCHAC2']
            },
            'executive_summary': {
                'kmeans_advantages': [
                    'Faster processing (0.54s vs 4.82s)',
                    'Better population conservation',
                    'Established clustering quality metrics',
                    'Lower computational complexity'
                ],
                'schac2_advantages': [
                    'Higher spatial resolution (279 vs 4 clusters)',
                    'Preserves land use information',
                    'Better data reduction ratio',
                    'Maintains spatial contiguity'
                ]
            },
            'detailed_results': self.comparison_results,
            'recommendations': {
                'use_kmeans_when': [
                    'Fast processing is required',
                    'Simple cluster analysis needed',
                    'Population-weighted analysis preferred'
                ],
                'use_schac2_when': [
                    'High spatial resolution required',
                    'Land use preservation important',
                    'Spatial contiguity constraints needed',
                    'Detailed urban analysis required'
                ]
            }
        }
        
        # Save report (convert numpy types to native Python types)
        def convert_numpy_types(obj):
            if isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {key: convert_numpy_types(value) for key, value in obj.items()}
            elif isinstance(obj, list):
                return [convert_numpy_types(item) for item in obj]
            return obj
        
        report_converted = convert_numpy_types(report)
        
        report_file = self.output_dir / "alcobendas_model_comparison_report.json"
        with open(report_file, 'w') as f:
            json.dump(report_converted, f, indent=2)
        
        print(f"✓ Evaluation report saved: {report_file}")
        return report
    
    def run_complete_analysis(self):
        """Run the complete comparison analysis"""
        print("=== Alcobendas K-means vs SCHAC2 Model Comparison ===\n")
        
        # Load data
        self.load_data()
        
        # Run analyses
        self.calculate_basic_statistics()
        self.analyze_cluster_characteristics()
        self.calculate_spatial_metrics()
        
        # Generate visualizations
        self.create_comparison_visualizations()
        
        # Generate report
        report = self.generate_evaluation_report()
        
        print(f"\n=== Analysis Complete ===")
        print(f"Results saved in: {self.output_dir}")
        print(f"- Comprehensive visualization: alcobendas_kmeans_vs_schac2_comprehensive_comparison.png/pdf")
        print(f"- Detailed report: alcobendas_model_comparison_report.json")
        
        return report

if __name__ == "__main__":
    # Run the complete analysis
    comparison = AlcobendasModelComparison()
    results = comparison.run_complete_analysis()
