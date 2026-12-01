#!/usr/bin/env python3
"""
Debug del Marco Evaluativo - Análisis Detallado del Flujo

Analiza paso a paso el proceso de evaluación para identificar problemas
que puedan estar generando métricas artificialmente favorables.
"""

import logging
import pandas as pd
import numpy as np
import sys
from pathlib import Path
import matplotlib.pyplot as plt

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.indicator_engine.evaluation.evaluation_orchestrator import (
    ModelEvaluationFramework, 
    create_evaluation_config
)

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger(__name__)

def analyze_ground_truth_generation():
    """Analizar la generación de superficie de referencia (ground truth)"""
    logger.info("=== ANÁLISIS DE GENERACIÓN DE GROUND TRUTH ===")
    
    # Cargar datos dasymetric originales
    dasymetric_data = pd.read_csv('results_Alcorcón/dasymetric_nodes.csv')
    logger.info(f"Datos dasymetric cargados: {len(dasymetric_data)} nodos")
    
    # Estadísticas de población
    pop_stats = {
        'total_population': dasymetric_data['population'].sum(),
        'min_pop': dasymetric_data['population'].min(),
        'max_pop': dasymetric_data['population'].max(),
        'mean_pop': dasymetric_data['population'].mean(),
        'std_pop': dasymetric_data['population'].std(),
        'zero_pop_nodes': (dasymetric_data['population'] == 0).sum(),
        'populated_nodes': (dasymetric_data['population'] > 0).sum()
    }
    
    logger.info("Estadísticas de población en datos dasymetric:")
    for key, value in pop_stats.items():
        logger.info(f"  {key}: {value}")
    
    # Analizar distribución espacial
    spatial_stats = {
        'x_range': [dasymetric_data['nucleus_x'].min(), dasymetric_data['nucleus_x'].max()],
        'y_range': [dasymetric_data['nucleus_y'].min(), dasymetric_data['nucleus_y'].max()],
        'x_span': dasymetric_data['nucleus_x'].max() - dasymetric_data['nucleus_x'].min(),
        'y_span': dasymetric_data['nucleus_y'].max() - dasymetric_data['nucleus_y'].min()
    }
    
    logger.info("Estadísticas espaciales:")
    for key, value in spatial_stats.items():
        logger.info(f"  {key}: {value}")
    
    return pop_stats, spatial_stats

def analyze_model_surfaces():
    """Analizar las superficies generadas por los modelos"""
    logger.info("=== ANÁLISIS DE SUPERFICIES DE MODELOS ===")
    
    # Cargar datos K-means
    kmeans_data = pd.read_csv('results_Alcorcón/kmeans_clusters.csv')
    logger.info(f"Datos K-means: {len(kmeans_data)} nodos")
    
    # Cargar datos SCHAC2
    schac2_data = pd.read_csv('results_Alcorcón/schac2_population_nodes.csv')
    logger.info(f"Datos SCHAC2: {len(schac2_data)} nodos")
    
    # Comparar distribuciones de población
    models_analysis = {
        'kmeans': {
            'total_nodes': len(kmeans_data),
            'total_population': kmeans_data['population'].sum(),
            'pop_range': [kmeans_data['population'].min(), kmeans_data['population'].max()],
            'pop_mean': kmeans_data['population'].mean(),
            'pop_std': kmeans_data['population'].std(),
            'spatial_extent': {
                'x_range': [kmeans_data['nucleus_x'].min(), kmeans_data['nucleus_x'].max()],
                'y_range': [kmeans_data['nucleus_y'].min(), kmeans_data['nucleus_y'].max()]
            }
        },
        'schac2': {
            'total_nodes': len(schac2_data),
            'total_population': schac2_data['population'].sum(),
            'pop_range': [schac2_data['population'].min(), schac2_data['population'].max()],
            'pop_mean': schac2_data['population'].mean(),
            'pop_std': schac2_data['population'].std(),
            'spatial_extent': {
                'x_range': [schac2_data['centroid_x'].min(), schac2_data['centroid_x'].max()],
                'y_range': [schac2_data['centroid_y'].min(), schac2_data['centroid_y'].max()]
            }
        }
    }
    
    for model_name, stats in models_analysis.items():
        logger.info(f"\n{model_name.upper()} - Estadísticas:")
        logger.info(f"  Nodos: {stats['total_nodes']}")
        logger.info(f"  Población total: {stats['total_population']}")
        logger.info(f"  Rango población: {stats['pop_range']}")
        logger.info(f"  Media población: {stats['pop_mean']:.2f}")
        logger.info(f"  Desv. estándar: {stats['pop_std']:.2f}")
        logger.info(f"  Extensión X: {stats['spatial_extent']['x_range']}")
        logger.info(f"  Extensión Y: {stats['spatial_extent']['y_range']}")
    
    return models_analysis

def debug_surface_generation_process():
    """Debug del proceso de generación de superficies"""
    logger.info("=== DEBUG DEL PROCESO DE GENERACIÓN DE SUPERFICIES ===")
    
    # Crear configuración de evaluación
    config = create_evaluation_config(
        municipality_name="Alcorcón_Debug",
        results_directory="results_Alcorcón",
        output_directory="evaluation_results/Alcorcón_Debug",
        output_resolution=200.0,
        k_neighbors=3,
        calculate_ssim=True
    )
    
    logger.info(f"Configuración de evaluación: {config}")
    
    # Inicializar framework
    framework = ModelEvaluationFramework(config)
    
    # Analizar componentes individuales
    logger.info("\n--- Componentes del Framework ---")
    logger.info(f"Ground truth generator: {type(framework.ground_truth_generator)}")
    logger.info(f"Grid surface generator: {type(framework.grid_surface_generator)}")
    logger.info(f"Node surface generator: {type(framework.node_surface_generator)}")
    logger.info(f"Surface normalizer: {type(framework.surface_normalizer)}")
    logger.info(f"Metrics calculator: {type(framework.metrics_calculator)}")
    
    return framework, config

def analyze_proximity_calculation():
    """Analizar el cálculo de proximidad para ground truth"""
    logger.info("=== ANÁLISIS DEL CÁLCULO DE PROXIMIDAD ===")
    
    # El ground truth se genera usando:
    # 1. Datos dasymetric como base
    # 2. Cálculo de proximidad a POIs (farmacias y colegios)
    # 3. Interpolación espacial
    # 4. Inversión: F*(x) = 1 - F'_ground_truth(x)
    
    logger.info("Proceso de generación de ground truth:")
    logger.info("1. Carga datos dasymetric poblados")
    logger.info("2. Genera POIs sintéticos (farmacias y colegios)")
    logger.info("3. Calcula proximidad usando k-NN (k=3)")
    logger.info("4. Interpola espacialmente usando IDW")
    logger.info("5. Normaliza a [0,1]")
    logger.info("6. Aplica inversión: 1 - superficie_normalizada")
    
    logger.warning("PROBLEMA POTENCIAL #1:")
    logger.warning("La inversión (1 - superficie) puede estar creando una superficie")
    logger.warning("de referencia que no representa adecuadamente la distribución real")
    
    logger.warning("PROBLEMA POTENCIAL #2:")
    logger.warning("Los POIs sintéticos pueden no ser representativos de la realidad")
    
    return None

def analyze_normalization_process():
    """Analizar el proceso de normalización"""
    logger.info("=== ANÁLISIS DEL PROCESO DE NORMALIZACIÓN ===")
    
    logger.info("Proceso de normalización:")
    logger.info("1. Todas las superficies se normalizan globalmente")
    logger.info("2. Se usa normalización Min-Max: (x - min) / (max - min)")
    logger.info("3. Se aplica a ground truth y modelos por igual")
    
    logger.warning("PROBLEMA POTENCIAL #3:")
    logger.warning("La normalización global puede estar eliminando diferencias")
    logger.warning("importantes entre modelos, haciendo que parezcan más similares")
    
    logger.warning("PROBLEMA POTENCIAL #4:")
    logger.warning("Si las superficies tienen rangos muy diferentes, la normalización")
    logger.warning("puede comprimir artificialmente las diferencias")
    
    return None

def analyze_metrics_calculation():
    """Analizar el cálculo de métricas"""
    logger.info("=== ANÁLISIS DEL CÁLCULO DE MÉTRICAS ===")
    
    logger.info("Métricas calculadas:")
    logger.info("1. MAE (Mean Absolute Error)")
    logger.info("2. RMSE (Root Mean Square Error)")
    logger.info("3. SSIM (Structural Similarity Index)")
    
    logger.warning("PROBLEMA POTENCIAL #5:")
    logger.warning("MAE y RMSE muy bajos (0.001) sugieren que las superficies")
    logger.warning("normalizadas son casi idénticas, lo cual es sospechoso")
    
    logger.warning("PROBLEMA POTENCIAL #6:")
    logger.warning("SSIM muy bajo (0.001-0.004) indica poca similitud estructural,")
    logger.warning("lo que contradice los MAE/RMSE bajos")
    
    logger.warning("PROBLEMA POTENCIAL #7:")
    logger.warning("Puede haber problemas en el manejo de valores NaN/Inf")
    logger.warning("o en la alineación de grillas entre superficies")
    
    return None

def identify_key_issues():
    """Identificar los problemas clave del marco evaluativo"""
    logger.info("=== PROBLEMAS IDENTIFICADOS EN EL MARCO EVALUATIVO ===")
    
    issues = [
        {
            'id': 1,
            'category': 'Ground Truth Generation',
            'problem': 'Inversión artificial de superficie de proximidad',
            'description': 'La inversión (1 - superficie) puede crear una referencia no realista',
            'impact': 'Alto - Afecta toda la evaluación',
            'solution': 'Usar distribución de población real como referencia'
        },
        {
            'id': 2,
            'category': 'POI Data',
            'problem': 'POIs sintéticos no representativos',
            'description': 'Los POIs generados automáticamente pueden no reflejar la realidad',
            'impact': 'Alto - Afecta la calidad del ground truth',
            'solution': 'Usar datos reales de POIs o validar los sintéticos'
        },
        {
            'id': 3,
            'category': 'Normalization',
            'problem': 'Normalización global excesiva',
            'description': 'La normalización Min-Max puede eliminar diferencias importantes',
            'impact': 'Medio - Comprime diferencias entre modelos',
            'solution': 'Considerar normalización por percentiles o Z-score'
        },
        {
            'id': 4,
            'category': 'Surface Alignment',
            'problem': 'Posible desalineación de grillas',
            'description': 'Las superficies pueden no estar perfectamente alineadas',
            'impact': 'Medio - Introduce errores en comparación',
            'solution': 'Verificar alineación exacta de coordenadas'
        },
        {
            'id': 5,
            'category': 'Metrics Calculation',
            'problem': 'Inconsistencia entre MAE/RMSE y SSIM',
            'description': 'MAE/RMSE muy bajos pero SSIM también muy bajo',
            'impact': 'Alto - Indica problema fundamental en cálculo',
            'solution': 'Revisar implementación de métricas y manejo de NaN'
        },
        {
            'id': 6,
            'category': 'Data Scale',
            'problem': 'Diferencias extremas en resolución de datos',
            'description': 'SCHAC2 (220 nodos) vs K-means (4531 nodos)',
            'impact': 'Alto - Comparación no equitativa',
            'solution': 'Normalizar resolución o usar métricas adaptativas'
        }
    ]
    
    logger.info(f"\nSe identificaron {len(issues)} problemas principales:")
    
    for issue in issues:
        logger.info(f"\n--- PROBLEMA #{issue['id']}: {issue['category']} ---")
        logger.info(f"Problema: {issue['problem']}")
        logger.info(f"Descripción: {issue['description']}")
        logger.info(f"Impacto: {issue['impact']}")
        logger.info(f"Solución: {issue['solution']}")
    
    return issues

def main():
    """Función principal de debug"""
    logger.info("=== INICIO DEL DEBUG DEL MARCO EVALUATIVO ===")
    
    try:
        # Analizar cada componente
        pop_stats, spatial_stats = analyze_ground_truth_generation()
        models_analysis = analyze_model_surfaces()
        framework, config = debug_surface_generation_process()
        
        # Analizar procesos específicos
        analyze_proximity_calculation()
        analyze_normalization_process()
        analyze_metrics_calculation()
        
        # Identificar problemas clave
        issues = identify_key_issues()
        
        logger.info("\n=== RESUMEN DEL ANÁLISIS ===")
        logger.info("El marco evaluativo presenta varios problemas que pueden estar")
        logger.info("generando métricas artificialmente favorables:")
        logger.info("1. Ground truth basado en inversión de proximidad (no realista)")
        logger.info("2. POIs sintéticos que pueden no ser representativos")
        logger.info("3. Normalización que comprime diferencias entre modelos")
        logger.info("4. Inconsistencias en el cálculo de métricas")
        logger.info("5. Comparación no equitativa entre modelos de diferente resolución")
        
        logger.info("\n=== RECOMENDACIONES ===")
        logger.info("1. Usar distribución de población real como ground truth")
        logger.info("2. Validar o reemplazar POIs sintéticos con datos reales")
        logger.info("3. Revisar proceso de normalización")
        logger.info("4. Verificar implementación de métricas")
        logger.info("5. Considerar métricas adaptativas para diferentes resoluciones")
        
        logger.info("\n=== DEBUG COMPLETADO ===")
        
    except Exception as e:
        logger.error(f"Error en debug: {e}")
        raise

if __name__ == "__main__":
    main()
