# Diagrama de Clases - Healthcare Accessibility Engine

## Arquitectura General del Sistema

```mermaid
classDiagram
    %% ===========================================
    %% CAPA DE PROCESAMIENTO DE DATOS
    %% ===========================================
    
    class BaseProcessingModel {
        <<abstract>>
        +municipality: str
        +output_dir: str
        +config: Dict
        +process_municipality()*
        +validate_inputs()*
        +export_results()*
    }
    
    %% Modelos de Distribución de Población
    class DasymetricModel {
        +land_use_weights: Dict
        +cell_size: float
        +boundary_gdf: GeoDataFrame
        +process_municipality()
        +_load_cadastral_data()
        +_calculate_weights()
        +_redistribute_population()
        +_generate_surface()
    }
    
    class KMeansModel {
        +n_clusters: int
        +max_iterations: int
        +tolerance: float
        +k_selection_method: str
        +process_municipality()
        +_preprocess_data()
        +_determine_optimal_k()
        +_perform_clustering()
        +_generate_voronoi_regions()
    }
    
    class SCHAC2Model {
        +target_clusters: int
        +max_iterations: int
        +contiguity_weight: float
        +population_threshold: int
        +process_municipality()
        +_initialize_clusters()
        +_optimize_clustering()
        +_ensure_contiguity()
        +_post_process()
    }
    
    %% Componentes de Clustering
    class ClusteringCore {
        +centroids: ndarray
        +labels: ndarray
        +inertia: float
        +fit(X: ndarray)
        +predict(X: ndarray)
        +calculate_inertia()
    }
    
    class SpatialAnalysis {
        +spatial_weights: Dict
        +contiguity_matrix: ndarray
        +build_spatial_weights()
        +check_contiguity()
        +calculate_moran_i()
    }
    
    class VoronoiGenerator {
        +points: ndarray
        +boundary: Polygon
        +generate_regions()
        +clip_to_boundary()
        +calculate_statistics()
    }
    
    %% ===========================================
    %% MOTOR DE INDICADORES
    %% ===========================================
    
    class AccessibilityOrchestrator {
        +population_data: DataFrame
        +facilities_data: GeoDataFrame
        +cost_matrix: CostMatrix
        +calculate_accessibility()
        +export_results()
    }
    
    class TwoStepFCA {
        +catchment_size: float
        +decay_function: str
        +calculate_supply_ratio()
        +calculate_accessibility()
        +apply_distance_decay()
    }
    
    class EnhancedTwoStepFCA {
        +k_nearest: int
        +gaussian_bandwidth: float
        +facility_weights: Dict
        +calculate_weighted_capacity()
        +calculate_enhanced_accessibility()
    }
    
    class CostMatrix {
        +distance_matrix: ndarray
        +travel_times: ndarray
        +calculate_distances()
        +calculate_travel_times()
        +apply_impedance_function()
    }
    
    %% ===========================================
    %% FRAMEWORK DE EVALUACIÓN
    %% ===========================================
    
    class EvaluationOrchestrator {
        +surface_generator: SurfaceGenerator
        +metrics_calculator: MetricsCalculator
        +data_validator: DataValidator
        +run_evaluation()
        +generate_surfaces()
        +calculate_metrics()
        +export_results()
    }
    
    class SurfaceGenerator {
        +interpolation_method: str
        +grid_resolution: float
        +boundary_mask: ndarray
        +generate_continuous_surface()
        +apply_interpolation()
        +normalize_surface()
    }
    
    class MetricsCalculator {
        +mae_threshold: float
        +rmse_threshold: float
        +ssim_threshold: float
        +calculate_mae()
        +calculate_rmse()
        +calculate_ssim()
        +calculate_comprehensive_metrics()
    }
    
    class AdaptiveKDE {
        +bandwidth_method: str
        +kernel_type: str
        +adaptive_factor: float
        +fit(points: ndarray, weights: ndarray)
        +evaluate(grid_points: ndarray)
        +calculate_adaptive_bandwidth()
    }
    
    %% ===========================================
    %% EVALUACIÓN DE INDICADORES
    %% ===========================================
    
    class IndicatorEvaluationOrchestrator {
        +config: IndicatorEvaluationConfig
        +internal_evaluator: InternalConsistencyEvaluator
        +results_exporter: EvaluationResultsExporter
        +evaluate_accessibility_indicator()
        +load_indicator_data()
        +generate_surfaces()
        +run_evaluation()
    }
    
    class InternalConsistencyEvaluator {
        +accuracy_weight: float
        +ranking_weight: float
        +discriminatory_weight: float
        +accuracy_test: AccuracyTest
        +ranking_test: RankingStabilityTest
        +discriminatory_test: DiscriminatoryPowerTest
        +evaluate_complete()
        +calculate_overall_score()
    }
    
    class AccuracyTest {
        +calculate_mae()
        +calculate_rmse()
        +calculate_mape()
        +calculate_r_squared()
        +run_accuracy_evaluation()
    }
    
    class RankingStabilityTest {
        +calculate_spearman_correlation()
        +calculate_kendall_tau()
        +calculate_ranking_agreement()
        +calculate_quartile_agreement()
        +run_ranking_evaluation()
    }
    
    class DiscriminatoryPowerTest {
        +calculate_coefficient_variation()
        +calculate_gini_coefficient()
        +calculate_range_ratio()
        +calculate_percentile_spreads()
        +run_discriminatory_evaluation()
    }
    
    %% ===========================================
    %% FRAMEWORK DE VISUALIZACIÓN
    %% ===========================================
    
    class VisualizationOrchestrator {
        +municipality: str
        +output_dir: str
        +single_visualizer: SingleModelVisualizer
        +comparison_visualizer: ComparisonVisualizer
        +grid_visualizer: MultiModelGridVisualizer
        +load_model_data()
        +create_single_model_visualization()
        +create_comparison_visualization()
        +create_comprehensive_suite()
    }
    
    class BaseVisualizer {
        <<abstract>>
        +municipality: str
        +style_config: StyleConfig
        +spatial_utils: SpatialUtils
        +municipality_boundary: GeoDataFrame
        +create_visualization()*
        +save_visualization()
        +plot_municipality_boundary()
    }
    
    class SingleModelVisualizer {
        +model_data: Dict
        +create_visualization()
        +plot_population_nodes()
        +plot_population_areas()
        +add_legend()
    }
    
    class ComparisonVisualizer {
        +model_data_list: List
        +comparison_type: str
        +create_visualization()
        +create_overlay_comparison()
        +create_side_by_side_comparison()
    }
    
    class MultiModelGridVisualizer {
        +grid_layout: Tuple
        +model_data_dict: Dict
        +create_visualization()
        +create_grid_layout()
        +add_model_titles()
    }
    
    %% ===========================================
    %% VISUALIZACIÓN DE INDICADORES
    %% ===========================================
    
    class IndicatorVisualizationOrchestrator {
        +municipality: str
        +interpolation_engine: InterpolationEngine
        +surface_generator: SurfaceGenerator
        +visualizer: IndicatorVisualizer
        +load_indicator_data()
        +generate_indicator_surface()
        +create_indicator_visualization()
        +create_comparative_visualization()
    }
    
    class InterpolationEngine {
        +method: InterpolationMethod
        +grid_resolution: int
        +interpolate_idw()
        +interpolate_kriging()
        +interpolate_rbf()
        +interpolate_linear()
        +interpolate_cubic()
        +generate_grid()
    }
    
    class IndicatorSurfaceGenerator {
        +crs: str
        +boundary_clipping: bool
        +generate_surface()
        +clip_to_boundary()
        +generate_contours()
        +calculate_surface_statistics()
        +export_raster()
    }
    
    class IndicatorVisualizer {
        +color_schemes: Dict
        +create_surface_map()
        +create_comparative_map()
        +_plot_surface()
        +_add_colorbar()
        +_add_contours()
        +_add_statistics()
    }
    
    %% ===========================================
    %% UTILIDADES Y CONFIGURACIÓN
    %% ===========================================
    
    class StyleConfig {
        +base_style: Dict
        +model_color_schemes: Dict
        +municipality_boundary_color: str
        +setup_matplotlib_style()
        +get_model_colors()
        +get_color_scheme()
    }
    
    class SpatialUtils {
        +crs: str
        +create_points_from_dataframe()
        +create_voronoi_polygons()
        +calculate_spatial_statistics()
        +reproject_data()
    }
    
    class MunicipalityConfig {
        +municipalities: Dict
        +boundary_paths: Dict
        +get_municipality_info()
        +get_boundary_path()
        +validate_municipality_code()
    }
    
    class DataValidator {
        +required_columns: List
        +coordinate_columns: List
        +validate_dataframe()
        +check_coordinate_columns()
        +validate_geometry()
        +check_data_completeness()
    }
    
    %% ===========================================
    %% MODELOS DE DATOS
    %% ===========================================
    
    class Municipality {
        +code: str
        +name: str
        +population: int
        +area_km2: float
        +boundary_geometry: Polygon
        +get_info()
        +validate_code()
    }
    
    class PopulationNode {
        +node_id: str
        +coordinates: Tuple
        +population: int
        +area_km2: float
        +model_type: str
        +metadata: Dict
        +get_coordinates()
        +get_population_density()
    }
    
    %% ===========================================
    %% ENUMERACIONES Y CONFIGURACIONES
    %% ===========================================
    
    class ModelType {
        <<enumeration>>
        DASYMETRIC
        KMEANS
        SCHAC2
        GEOMETRIC_CENTROID
        POPULATION_WEIGHTED
    }
    
    class InterpolationMethod {
        <<enumeration>>
        IDW
        KRIGING
        RBF
        LINEAR
        CUBIC
        SPLINE
    }
    
    %% ===========================================
    %% RELACIONES DE HERENCIA
    %% ===========================================
    
    BaseProcessingModel <|-- DasymetricModel
    BaseProcessingModel <|-- KMeansModel
    BaseProcessingModel <|-- SCHAC2Model
    
    BaseVisualizer <|-- SingleModelVisualizer
    BaseVisualizer <|-- ComparisonVisualizer
    BaseVisualizer <|-- MultiModelGridVisualizer
    BaseVisualizer <|-- IndicatorVisualizer
    
    %% ===========================================
    %% RELACIONES DE COMPOSICIÓN
    %% ===========================================
    
    DasymetricModel *-- Municipality
    KMeansModel *-- ClusteringCore
    KMeansModel *-- VoronoiGenerator
    SCHAC2Model *-- SpatialAnalysis
    
    AccessibilityOrchestrator *-- TwoStepFCA
    AccessibilityOrchestrator *-- EnhancedTwoStepFCA
    AccessibilityOrchestrator *-- CostMatrix
    
    EvaluationOrchestrator *-- SurfaceGenerator
    EvaluationOrchestrator *-- MetricsCalculator
    EvaluationOrchestrator *-- AdaptiveKDE
    
    IndicatorEvaluationOrchestrator *-- InternalConsistencyEvaluator
    InternalConsistencyEvaluator *-- AccuracyTest
    InternalConsistencyEvaluator *-- RankingStabilityTest
    InternalConsistencyEvaluator *-- DiscriminatoryPowerTest
    
    VisualizationOrchestrator *-- SingleModelVisualizer
    VisualizationOrchestrator *-- ComparisonVisualizer
    VisualizationOrchestrator *-- MultiModelGridVisualizer
    
    IndicatorVisualizationOrchestrator *-- InterpolationEngine
    IndicatorVisualizationOrchestrator *-- IndicatorSurfaceGenerator
    IndicatorVisualizationOrchestrator *-- IndicatorVisualizer
    
    BaseVisualizer *-- StyleConfig
    BaseVisualizer *-- SpatialUtils
    
    %% ===========================================
    %% RELACIONES DE ASOCIACIÓN
    %% ===========================================
    
    DasymetricModel --> PopulationNode : creates
    KMeansModel --> PopulationNode : creates
    SCHAC2Model --> PopulationNode : creates
    
    AccessibilityOrchestrator --> PopulationNode : uses
    EvaluationOrchestrator --> PopulationNode : evaluates
    IndicatorEvaluationOrchestrator --> PopulationNode : analyzes
    
    VisualizationOrchestrator --> ModelType : uses
    IndicatorVisualizationOrchestrator --> InterpolationMethod : uses
    
    DataValidator --> Municipality : validates
    DataValidator --> PopulationNode : validates
```

## Descripción de Componentes Principales

### 1. **Capa de Procesamiento de Datos**
- **BaseProcessingModel**: Clase abstracta base para todos los modelos de distribución de población
- **DasymetricModel**: Modelo de mapeo dasimétrico con redistribución basada en uso del suelo
- **KMeansModel**: Modelo de clustering K-means con selección automática de k y regiones Voronoi
- **SCHAC2Model**: Modelo de clustering jerárquico espacialmente contiguo optimizado

### 2. **Motor de Indicadores de Accesibilidad**
- **AccessibilityOrchestrator**: Coordinador principal para cálculos de accesibilidad
- **TwoStepFCA**: Implementación del método Two-Step Floating Catchment Area estándar
- **EnhancedTwoStepFCA**: Versión mejorada con pesos de capacidad y k-vecinos más cercanos
- **CostMatrix**: Calculadora de matrices de costo y tiempo de viaje

### 3. **Framework de Evaluación de Modelos**
- **EvaluationOrchestrator**: Coordinador para evaluación comparativa de modelos
- **SurfaceGenerator**: Generador de superficies continuas mediante interpolación
- **MetricsCalculator**: Calculadora de métricas de comparación (MAE, RMSE, SSIM)
- **AdaptiveKDE**: Estimación de densidad kernel adaptativa para modelos basados en nodos

### 4. **Framework de Evaluación de Indicadores**
- **IndicatorEvaluationOrchestrator**: Coordinador para evaluación de consistencia interna
- **InternalConsistencyEvaluator**: Evaluador principal con tres dimensiones de análisis
- **AccuracyTest**: Pruebas de precisión (MAE, RMSE, MAPE, R²)
- **RankingStabilityTest**: Pruebas de estabilidad de ranking (Spearman, Kendall)
- **DiscriminatoryPowerTest**: Pruebas de poder discriminatorio (CV, Gini, rangos)

### 5. **Framework de Visualización**
- **VisualizationOrchestrator**: Coordinador principal para visualizaciones de modelos
- **BaseVisualizer**: Clase abstracta base con funcionalidad común de visualización
- **SingleModelVisualizer**: Visualizaciones de modelos individuales
- **ComparisonVisualizer**: Visualizaciones comparativas entre modelos
- **MultiModelGridVisualizer**: Visualizaciones en rejilla de múltiples modelos

### 6. **Framework de Visualización de Indicadores**
- **IndicatorVisualizationOrchestrator**: Coordinador para visualizaciones de superficies de indicadores
- **InterpolationEngine**: Motor de interpolación espacial con múltiples métodos
- **IndicatorSurfaceGenerator**: Generador de superficies georreferenciadas
- **IndicatorVisualizer**: Visualizador de mapas de gradientes de color para indicadores

### 7. **Utilidades y Configuración**
- **StyleConfig**: Configuración de estilos y esquemas de colores
- **SpatialUtils**: Utilidades para operaciones espaciales
- **MunicipalityConfig**: Configuración de municipios y límites administrativos
- **DataValidator**: Validador de integridad y completitud de datos

## Patrones de Diseño Implementados

1. **Abstract Factory Pattern**: `BaseProcessingModel` para diferentes tipos de modelos
2. **Strategy Pattern**: `InterpolationEngine` con múltiples métodos de interpolación
3. **Orchestrator Pattern**: Coordinadores centrales para workflows complejos
4. **Template Method Pattern**: `BaseVisualizer` con métodos específicos en subclases
5. **Builder Pattern**: `SurfaceGenerator` para construcción de superficies complejas
6. **Facade Pattern**: Orchestradores como interfaces simplificadas para subsistemas complejos

## Flujos de Datos Principales

1. **Procesamiento de Población**: `Raw Data → BaseProcessingModel → PopulationNode`
2. **Cálculo de Accesibilidad**: `PopulationNode → AccessibilityOrchestrator → Accessibility Indicators`
3. **Evaluación de Modelos**: `Multiple Models → EvaluationOrchestrator → Comparison Metrics`
4. **Evaluación de Indicadores**: `Indicators → IndicatorEvaluationOrchestrator → Quality Assessment`
5. **Visualización**: `Models/Indicators → Visualization Orchestrators → Visual Outputs`

Este diagrama representa la arquitectura completa del sistema de análisis de accesibilidad sanitaria, mostrando las relaciones entre todos los componentes principales y sus responsabilidades específicas.
