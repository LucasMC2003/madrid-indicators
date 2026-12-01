# Especificación Técnica Completa para Parser del Formato CAT

## Análisis del Formato de Fichero .CAT del Catastro

### 1. Especificaciones Generales del Fichero

- **Tipo de Fichero**: Texto de ancho fijo (Fixed-Width Text File)
- **Codificación**: latin1 (o ISO-8859-1), comúnmente utilizado en administraciones españolas
- **Longitud de Registro**: Cada línea del fichero tiene una longitud constante de 1000 caracteres
- **Estructura**: El fichero es jerárquico. Los datos se organizan en diferentes tipos de registro, identificados por un código numérico en los dos primeros caracteres de cada línea (line[0:2]). Un registro de nivel superior (ej. Finca - Tipo 11) es seguido por sus registros dependientes (ej. Construcciones - Tipo 14).

### 2. Esquema de Tipos de Registro y Campos Relevantes

Las posiciones son 0-indexadas, listas para ser usadas con slicing en Python (ej. line[start:end]).

#### Registro Tipo 01: Cabecera
- **Propósito**: Contiene metadatos del fichero. Aparece una sola vez, en la primera línea.
- **Identificador**: 01

| FieldName | Start | End | Length | Description |
|-----------|-------|-----|--------|-------------|
| record_type | 0 | 2 | 2 | Tipo de Registro ('01') |
| province_code | 3 | 5 | 2 | Código de la Provincia (ej. '28' para Madrid) |
| generation_date | 32 | 40 | 8 | Fecha de generación del fichero (YYYYMMDD) |

#### Registro Tipo 11: Finca (Parcela Catastral)
- **Propósito**: Define la parcela de terreno principal. Es el registro padre para todos los elementos construidos dentro de ella.
- **Identificador**: 11

| FieldName | Start | End | Length | Description |
|-----------|-------|-----|--------|-------------|
| record_type | 0 | 2 | 2 | Tipo de Registro ('11') |
| municipality_code | 23 | 26 | 3 | Código del Municipio (INE) |
| cadastral_ref | 40 | 60 | 20 | Referencia Catastral (Clave Principal) |
| address_type | 68 | 73 | 5 | Código del tipo de vía (CALLE, PLAZA...) |
| address_name | 73 | 98 | 25 | Nombre de la vía |
| address_number | 100 | 104 | 4 | Número de portal |
| postal_code | 134 | 139 | 5 | Código Postal |
| parcel_area_m2 | 222 | 232 | 10 | Superficie total de la parcela en m² |
| coord_x_utm | 277 | 286 | 9 | Coordenada X (UTM ETRS89) |
| coord_y_utm | 286 | 296 | 10 | Coordenada Y (UTM ETRS89) |
| epsg_code | 414 | 424 | 10 | Código EPSG del sistema de coordenadas |

#### Registro Tipo 13: Unidad Constructiva
- **Propósito**: Describe un edificio o construcción principal dentro de una Finca.
- **Identificador**: 13

| FieldName | Start | End | Length | Description |
|-----------|-------|-----|--------|-------------|
| record_type | 0 | 2 | 2 | Tipo de Registro ('13') |
| construction_year | 104 | 108 | 4 | Año de la construcción principal |

#### Registro Tipo 14: Construcción
- **Propósito**: Detalla cada elemento constructivo dentro de una Unidad Constructiva, especificando su uso. Este es el registro más importante para el modelo dasimétrico.
- **Identificador**: 14

| FieldName | Start | End | Length | Description |
|-----------|-------|-----|--------|-------------|
| record_type | 0 | 2 | 2 | Tipo de Registro ('14') |
| usage_code | 114 | 117 | 3 | Código de Destino/Uso (Clave para Dasimétrico) |
| floor_identifier | 108 | 112 | 4 | Planta del elemento (S2, S1, PB, 01, 02...) |
| area_m2 | 126 | 133 | 7 | Superficie en m² del elemento constructivo |

#### Registro Tipo 15: Inmueble
- **Propósito**: Define la unidad fiscal/legal (apartamento, local, garaje).
- **Identificador**: 15

| FieldName | Start | End | Length | Description |
|-----------|-------|-----|--------|-------------|
| record_type | 0 | 2 | 2 | Tipo de Registro ('15') |
| cadastral_ref | 40 | 60 | 20 | Referencia Catastral completa del inmueble |
| area_m2 | 240 | 247 | 7 | Superficie construida del inmueble en m² |

#### Registro Tipo 17: Cultivos (Rústica)
- **Propósito**: Describe las subparcelas de cultivo en fincas rústicas. Menos relevante para análisis urbanos.
- **Identificador**: 17

| FieldName | Start | End | Length | Description |
|-----------|-------|-----|--------|-------------|
| record_type | 0 | 2 | 2 | Tipo de Registro ('17') |
| crop_type | 65 | 67 | 2 | Código del tipo de cultivo (ej. 'OL' para Olivar) |
| area_hectares | 80 | 94 | 14 | Superficie del cultivo (Formato Hectáreas.Áreas.Centiáreas) |

### 3. Lógica de Procesamiento para un Parser

Un parser para este formato debe seguir la lógica jerárquica del fichero:

1. **Inicializar**: Leer la línea de cabecera (Tipo 01) para obtener metadatos.
2. **Iterar Líneas**: Procesar el fichero línea por línea.
3. **Bucle Principal**:
   - Cuando se encuentre un registro Tipo 11 (Finca), extraer su cadastral_ref y almacenarla temporalmente. Inicializar una lista para los usos de sus construcciones.
   - Continuar leyendo las siguientes líneas. Si son de Tipo 14 (Construcción), extraer su usage_code y area_m2 y añadirlos a la lista de la finca actual.
   - Los registros de Tipo 13, 15 y 17 se pueden procesar de forma similar o ignorar si no son necesarios para el análisis.
4. **Finalizar Bloque**: Cuando se encuentre el siguiente registro Tipo 11 (o el final del fichero), el bloque de la finca anterior se considera completo. En este punto, se debe consolidar la información (ej. determinar el uso principal de la finca) y asociarla a la cadastral_ref guardada.
5. **Repetir**: Continuar el proceso hasta el final del fichero.
6. **Salida**: El resultado final del parser debe ser una estructura de datos (ej. un DataFrame de Pandas) con la Referencia Catastral como clave y los atributos extraídos (especialmente los Códigos de Uso) como valores, lista para ser unida con los datos del Shapefile.

### 4. Codificación de Usos de Bienes Inmuebles

| CÓDIGO | USO | GRUPO SEGÚN ART. 2.7 LEY DEL CATASTRO INMOBILIARIO |
|--------|-----|---------------------------------------------------|
| A | Almacén - Estacionamiento | |
| V | Residencial | |
| I | Industrial | |
| O | Oficinas | |
| C | Comercial | |
| K | Deportivo | |
| T | Espectáculos | |
| G | Ocio y Hostelería | |
| Y | Sanidad y Beneficencia | |
| E | Cultural | |
| R | Religioso | |
| M | Obras de urbanización y jardinería, suelos sin edificar | |
| P | Edificio singular | |
| B | Almacén agrario | |
| J | Industrial agrario | |
| Z | Agrario | |

### 5. Consideraciones Técnicas

- **Encoding**: Usar `encoding='latin1'` al abrir los archivos CAT
- **Longitud de línea**: Verificar que cada línea tenga exactamente 1000 caracteres
- **Campos vacíos**: Los campos pueden contener espacios en blanco; usar `.strip()` para limpiar
- **Validación**: Verificar que los códigos de municipio coincidan con los datos de población
- **Coordenadas**: Las coordenadas pueden estar vacías en algunos registros; implementar validación
- **Jerarquía**: Mantener la relación jerárquica entre registros Tipo 11 y sus dependientes
