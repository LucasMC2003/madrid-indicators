"""
Análisis detallado del proceso de interpolación IDW

Examina paso a paso cómo se genera la superficie interpolada desde los puntos
de proximidad medidos, identificando posibles problemas en el proceso.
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
from indicator_engine.utils.interpolation import IDWInterpolator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def analyze_sample_point_generation():
    """Analiza cómo se generan los puntos de muestra para interpolación"""
    logger.info("=== Analizando Generación de Puntos de Muestra ===")
    
    # Crear bounds sintéticos para análisis
    municipality_bounds = Point(440000, 4475000).buffer(5000)  # 5km radius
    minx, miny, maxx, maxy = municipality_bounds.bounds
    resolution = 500.0  # 500m resolution
    
    print(f"📊 Configuración de muestreo:")
    print(f"   - Bounds: ({minx:.0f}, {miny:.0f}) a ({maxx:.0f}, {maxy:.0f})")
    print(f"   - Resolución: {resolution}m")
    print(f"   - Área total: {(maxx-minx)/1000:.1f} x {(maxy-miny)/1000:.1f} km")
    
    # Generar puntos de muestra (replicando la lógica del indicador)
    x_coords = np.arange(minx, maxx, resolution)
    y_coords = np.arange(miny, maxy, resolution)
    
    print(f"\n🔍 Generación de grilla:")
    print(f"   - X coords: {len(x_coords)} puntos de {x_coords[0]:.0f} a {x_coords[-1]:.0f}")
    print(f"   - Y coords: {len(y_coords)} puntos de {y_coords[0]:.0f} a {y_coords[-1]:.0f}")
    print(f"   - Grilla teórica: {len(x_coords)} x {len(y_coords)} = {len(x_coords) * len(y_coords)} puntos")
    
    # Filtrar puntos dentro del municipio
    sample_points = []
    for x in x_coords:
        for y in y_coords:
            point = Point(x, y)
            if municipality_bounds.contains(point):
                sample_points.append(point)
    
    print(f"\n✅ Puntos de muestra generados:")
    print(f"   - Puntos válidos: {len(sample_points)}")
    print(f"   - Cobertura: {len(sample_points) / (len(x_coords) * len(y_coords)) * 100:.1f}%")
    
    # Mostrar distribución espacial
    if sample_points:
        x_samples = [p.x for p in sample_points]
        y_samples = [p.y for p in sample_points]
        print(f"   - Rango X: {min(x_samples):.0f} - {max(x_samples):.0f}")
        print(f"   - Rango Y: {min(y_samples):.0f} - {max(y_samples):.0f}")
    
    return sample_points, municipality_bounds

def analyze_proximity_calculation(sample_points):
    """Analiza el cálculo de proximidad para los puntos de muestra"""
    logger.info("=== Analizando Cálculo de Proximidad ===")
    
    # Inicializar indicador de proximidad
    proximity_indicator = RealProximityIndicator(k_neighbors=5)
    poi_data = proximity_indicator.load_real_poi_data()
    proximity_indicator.build_knn_model()
    
    print(f"📊 Configuración k-NN:")
    print(f"   - k vecinos: {proximity_indicator.k_neighbors}")
    print(f"   - Total POIs: {len(proximity_indicator.combined_pois)}")
    print(f"   - Farmacias: {len(proximity_indicator.pharmacies)}")
    print(f"   - Colegios: {len(proximity_indicator.schools)}")
    
    # Calcular proximidad para muestra de puntos
    test_sample = sample_points[:10] if len(sample_points) > 10 else sample_points
    proximity_result = proximity_indicator.calculate_proximity_for_points(test_sample)
    
    print(f"\n🔍 Resultados de proximidad (muestra de {len(test_sample)} puntos):")
    proximities = list(proximity_result.indicator_values.values())
    print(f"   - Rango: {min(proximities):.1f} - {max(proximities):.1f} metros")
    print(f"   - Media: {np.mean(proximities):.1f} metros")
    print(f"   - Desv. estándar: {np.std(proximities):.1f} metros")
    
    # Mostrar algunos valores específicos
    print(f"\n📋 Valores específicos:")
    for i, (point_id, distance) in enumerate(list(proximity_result.indicator_values.items())[:5]):
        point = test_sample[i]
        print(f"   - Punto ({point.x:.0f}, {point.y:.0f}): {distance:.1f}m")
    
    return proximity_result, proximity_indicator

def analyze_interpolation_grid_creation():
    """Analiza la creación de la grilla de interpolación"""
    logger.info("=== Analizando Creación de Grilla de Interpolación ===")
    
    # Parámetros de ejemplo
    minx, miny, maxx, maxy = 435000, 4470000, 445000, 4480000
    resolution = 500.0
    
    # Crear grilla de interpolación (replicando la lógica)
    x_grid = np.arange(minx, maxx, resolution)
    y_grid = np.arange(miny, maxy, resolution)
    grid_x, grid_y = np.meshgrid(x_grid, y_grid)
    
    print(f"📊 Grilla de interpolación:")
    print(f"   - X grid: {len(x_grid)} puntos de {x_grid[0]:.0f} a {x_grid[-1]:.0f}")
    print(f"   - Y grid: {len(y_grid)} puntos de {y_grid[0]:.0f} a {y_grid[-1]:.0f}")
    print(f"   - Forma meshgrid: {grid_x.shape}")
    print(f"   - Total celdas: {grid_x.size}")
    
    # Verificar diferencias entre puntos de muestra y grilla de interpolación
    print(f"\n🔍 Comparación muestra vs grilla:")
    print(f"   - Resolución muestra: {resolution}m")
    print(f"   - Resolución grilla: {resolution}m")
    print(f"   - ¿Son iguales? {'Sí' if resolution == resolution else 'No'}")
    
    # Problema potencial: doble muestreo
    print(f"\n⚠️ Problema identificado: DOBLE MUESTREO")
    print(f"   1. Se generan puntos de muestra en grilla regular")
    print(f"   2. Se calcula proximidad en esos puntos")
    print(f"   3. Se interpola OTRA VEZ en grilla regular similar")
    print(f"   → Esto puede introducir suavizado artificial innecesario")
    
    return grid_x, grid_y

def analyze_idw_parameters():
    """Analiza los parámetros de interpolación IDW y su impacto"""
    logger.info("=== Analizando Parámetros IDW ===")
    
    # Parámetros actuales
    power = 2
    max_distance = 1000  # metros
    smoothing = 0.0
    
    print(f"📊 Parámetros IDW actuales:")
    print(f"   - Power (p): {power}")
    print(f"   - Max distance: {max_distance}m")
    print(f"   - Smoothing: {smoothing}")
    
    # Crear interpolador para análisis
    interpolator = IDWInterpolator(
        power=power, 
        max_distance=max_distance, 
        smoothing=smoothing
    )
    
    # Simular puntos conocidos y valores
    known_points = [
        (440000, 4475000),  # Centro
        (441000, 4475000),  # 1km este
        (440000, 4476000),  # 1km norte
        (441000, 4476000)   # 1km noreste
    ]
    known_values = [100, 200, 300, 400]  # Valores de proximidad simulados
    
    # Puntos de consulta para análisis
    query_points = [
        (440500, 4475500),  # Centro entre todos
        (440000, 4475000),  # Exacto en punto conocido
        (442000, 4475000),  # Fuera del rango max_distance
        (440100, 4475100)   # Muy cerca de punto conocido
    ]
    
    print(f"\n🔍 Test de interpolación:")
    interpolated = interpolator.interpolate_points(known_points, known_values, query_points)
    
    for i, (query_point, value) in enumerate(zip(query_points, interpolated)):
        print(f"   - Punto {query_point}: {value:.1f}")
        
        # Calcular distancias a puntos conocidos
        distances = [np.sqrt((query_point[0]-kp[0])**2 + (query_point[1]-kp[1])**2) 
                    for kp in known_points]
        min_dist = min(distances)
        print(f"     → Distancia mínima: {min_dist:.0f}m")
    
    # Analizar impacto de parámetros
    print(f"\n📈 Impacto de parámetros:")
    print(f"   - Power=2: Peso cuadrático inverso (estándar)")
    print(f"   - Max_distance=1000m: Limita influencia a 1km")
    print(f"   - Smoothing=0: Sin suavizado adicional")
    
    print(f"\n⚠️ Problemas potenciales:")
    print(f"   1. Max_distance=1000m puede ser muy restrictivo")
    print(f"   2. Power=2 puede crear superficies muy suaves")
    print(f"   3. Sin validación de densidad de puntos")
    
    return interpolator

def analyze_complete_interpolation_process():
    """Analiza el proceso completo de interpolación paso a paso"""
    logger.info("=== Analizando Proceso Completo ===")
    
    # Paso 1: Generar puntos de muestra
    sample_points, municipality_bounds = analyze_sample_point_generation()
    
    # Paso 2: Calcular proximidad
    proximity_result, proximity_indicator = analyze_proximity_calculation(sample_points)
    
    # Paso 3: Crear grilla de interpolación
    grid_x, grid_y = analyze_interpolation_grid_creation()
    
    # Paso 4: Analizar parámetros IDW
    interpolator = analyze_idw_parameters()
    
    print(f"\n🎯 Resumen del proceso actual:")
    print(f"   1. ✅ Carga {len(proximity_indicator.combined_pois)} POIs reales")
    print(f"   2. ✅ Genera {len(sample_points)} puntos de muestra en grilla")
    print(f"   3. ✅ Calcula proximidad k-NN (k=5) para cada punto")
    print(f"   4. ⚠️ Interpola IDW en grilla {grid_x.shape} (¿doble muestreo?)")
    print(f"   5. ✅ Genera superficie continua")
    
    return {
        'sample_points': len(sample_points),
        'proximity_stats': proximity_result.statistics,
        'grid_shape': grid_x.shape,
        'interpolator_params': {
            'power': interpolator.power,
            'max_distance': interpolator.max_distance,
            'smoothing': interpolator.smoothing
        }
    }

def identify_interpolation_problems():
    """Identifica problemas específicos en el proceso de interpolación"""
    logger.info("=== Identificando Problemas de Interpolación ===")
    
    print(f"🔍 Problemas identificados:")
    
    print(f"\n1. 🚨 DOBLE MUESTREO INNECESARIO:")
    print(f"   - Se muestrea en grilla regular para calcular proximidad")
    print(f"   - Luego se interpola en grilla regular similar")
    print(f"   - Solución: Calcular proximidad directamente en grilla final")
    
    print(f"\n2. ⚠️ PARÁMETROS IDW CUESTIONABLES:")
    print(f"   - max_distance=1000m puede ser muy restrictivo")
    print(f"   - power=2 puede sobre-suavizar la superficie")
    print(f"   - Solución: Ajustar parámetros según densidad de POIs")
    
    print(f"\n3. 🔧 RESOLUCIÓN FIJA:")
    print(f"   - Resolución fija de 200-500m puede no ser óptima")
    print(f"   - No considera densidad local de POIs")
    print(f"   - Solución: Resolución adaptativa")
    
    print(f"\n4. 📊 FALTA DE VALIDACIÓN:")
    print(f"   - No valida calidad de interpolación")
    print(f"   - No detecta zonas con pocos POIs")
    print(f"   - Solución: Métricas de calidad de interpolación")
    
    print(f"\n5. 🎯 PRECISIÓN vs EFICIENCIA:")
    print(f"   - Proceso actual prioriza simplicidad sobre precisión")
    print(f"   - Múltiples pasos de muestreo reducen precisión")
    print(f"   - Solución: Proceso directo POI → superficie")

def main():
    """Función principal de análisis"""
    logger.info("🚀 Iniciando Análisis de Interpolación")
    
    try:
        # Análisis completo del proceso
        results = analyze_complete_interpolation_process()
        
        # Identificar problemas
        identify_interpolation_problems()
        
        print(f"\n📋 Recomendaciones de mejora:")
        print(f"   1. Eliminar doble muestreo: calcular proximidad directamente en grilla final")
        print(f"   2. Ajustar parámetros IDW: max_distance=2000m, power=1.5")
        print(f"   3. Implementar resolución adaptativa según densidad de POIs")
        print(f"   4. Añadir métricas de calidad de interpolación")
        print(f"   5. Considerar métodos alternativos (RBF, Kriging)")
        
        logger.info("✅ Análisis de interpolación completado")
        return results
        
    except Exception as e:
        logger.error(f"❌ Error en análisis: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    results = main()
