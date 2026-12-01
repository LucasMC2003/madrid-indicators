# CAT: Especificación de Procesamiento y Validación

Este documento describe cómo procesar ficheros CAT (tamaño fijo, 1000 caracteres por registro), normalizar identificadores y unirlos con geometrías de parcelas. Se basa en la especificación oficial que usted proporciona. Las posiciones indicadas son 1-based (inclusive).

## Tipos de registro (visión general)
- 01: Registro de cabecera (1 por fichero)
- 11: Registro de Finca (1 por parcela catastral)
- 13: Registro de Unidad Constructiva (por unidad constructiva en parcela)
- 14: Registro de Construcción (por construcción de cada unidad constructiva)
- 15: Registro de Inmueble (por bien inmueble en parcela)
- 16: Registro de reparto de elementos comunes (≥1 por elemento común con reparto especial)
- 17: Registro de cultivos (1 por subparcela de cultivo)
- 90: Registro de cola (1 por fichero)

---

## Tipo 01 — Registro de cabecera
- __Longitud__: 1000 caracteres (tamaño fijo)
- __Codificación__: confirmar (habitual: ISO-8859-1/Windows-1252). Recomendado leer en binario y decodificar en latin-1 para no fallar por acentos.
- __Estructura (posiciones 1-based)__:

| Campo | Inicio | Longitud | Fin | Formato | Descripción | Valor esperado |
|---|---:|---:|---:|---|---|---|
| Tipo de Registro | 1 | 2 | 2 | N | Tipo de registro | "01" |
| Tipo entidad generadora | 3 | 1 | 3 | X | Tipo entidad generadora | "G" (gerencia) |
| Código entidad generadora | 4 | 2 | 5 | N | Código Delegación MEH | 2 dígitos |
| (en blanco intencional) | 6 | 7 | 12 | X | Relleno en blanco | espacios |
| Nombre entidad generadora | 13 | 27 | 39 | X | Nombre de la entidad | texto |
| Fecha generación | 40 | 8 | 47 | N | AAAAMMDD | 8 dígitos |
| Hora generación | 48 | 6 | 53 | N | HHMMSS | 6 dígitos |
| Tipo de fichero | 54 | 4 | 57 | X | Literal de tipo | "CCAT" |
| Descripción contenido | 58 | 39 | 96 | X | Descripción | "DESCRIPCION DE BIENES (20-11-2009)" (confirmar) |
| (en blanco intencional) | 97 | 21 | 117 | X | Relleno en blanco | espacios |
| Ceros 1 | 118 | 3 | 120 | N | Ceros | "000" |
| Ceros 2 | 121 | 8 | 128 | N | Ceros | "00000000" |
| Ceros 3 | 129 | 8 | 136 | N | Ceros | "00000000" |
| Relleno final | 137 | 863 | 999 | X | Espacios | espacios |
| Longitud total | — | — | 1000 | — | Debe ser 1000 | — |

Notas:
- Las posiciones son inclusivas. Por ejemplo, 54–57 deben contener exactamente "CCAT".
- Los campos X deben venir en mayúsculas/espacios; normalizar recortando `rstrip()`.
- Los campos N deben ser únicamente dígitos.

### Reglas de validación (cabecera)
- __Longitud__: cada línea debe tener exactamente 1000 caracteres (o bytes si se lee en binario).
- __Tipo__: `line[1..2] == "01"`.
- __CCAT__: `line[54..57] == "CCAT"`.
- __Fecha/Hora__: `AAAAMMDD` y `HHMMSS` válidas (fecha real, hora 00–23/00–59/00–59).
- __Ceros__: posiciones 118–120, 121–128, 129–136 deben ser todo '0'.
- __Espacios__: tramos 6–12, 97–117 y 137–999 deben ser espacios.

### Helper de parsing (ejemplo mínimo)
```python
# posiciones 1-based → índices 0-based

def slice_1b(s: str, start: int, length: int) -> str:
    i = start - 1
    return s[i:i+length]

def parse_header(line: str) -> dict:
    assert len(line) == 1000, f"Longitud inválida: {len(line)}"
    return {
        "tipo": slice_1b(line, 1, 2),
        "entidad_tipo": slice_1b(line, 3, 1),
        "entidad_codigo": slice_1b(line, 4, 2),
        "entidad_nombre": slice_1b(line, 13, 27).rstrip(),
        "fecha": slice_1b(line, 40, 8),
        "hora": slice_1b(line, 48, 6),
        "tipo_fichero": slice_1b(line, 54, 4),
        "descripcion": slice_1b(line, 58, 39).rstrip(),
        "ceros1": slice_1b(line, 118, 3),
        "ceros2": slice_1b(line, 121, 8),
        "ceros3": slice_1b(line, 129, 8),
    }

# Validación clave
def validate_header(line: str) -> None:
    h = parse_header(line)
    assert h["tipo"] == "01"
    assert h["tipo_fichero"] == "CCAT"
    assert h["ceros1"].isdigit() and set(h["ceros1"]) == {"0"}
    assert h["ceros2"].isdigit() and set(h["ceros2"]) == {"0"}
    assert h["ceros3"].isdigit() and set(h["ceros3"]) == {"0"}
```

### Observaciones operativas
- Leer el fichero en modo binario y decodificar con `latin-1` evita fallos de detección de charset. Ejemplo: `open(path, 'rb').read(1000).decode('latin-1')`.
- Mantener las validaciones estrictas para detectar desviaciones de formato.

---

## Tipo 11 — Registro de Finca
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura principal (resumen por bloques)
- [1,2] N: Tipo de registro => "11".
- [3,4] N: Ceros intencionales (4).
- [7,13] X: En blanco (13).
- [20,3] N: Ceros intencionales (3).
- [23,1] X: En blanco (1).

#### Identificación de la parcela catastral
- [24,2] N: Código Delegación MEH.
- [26,3] N: Código Municipio (DGC).
- [29,2] X: En blanco, excepto bienes de características especiales (valor "BI").
- [31,14] X: Parcela catastral (clave de unión con shapefile `REFCAT`).
- [45,6] X: En blanco.

#### Domicilio tributario / Localización
- [51,2] N: Provincia (INE).
- [53,25] X: Nombre provincia.
- [78,3] N: Código municipio (DGC).
- [81,3] N: Código municipio (INE, sin dígito control).
- [84,40] X: Nombre del municipio.
- [124,30] X: Entidad menor (si existe).
- [154,5] N: Código vía (DGC).
- [159,5] X: Tipo/sigla vía.
- [164,25] X: Nombre vía.
- [189,4] N: Nº policía 1.
- [193,1] X: Letra 1 (duplicado).
- [194,4] N: Nº policía 2.
- [198,1] X: Letra 2 (duplicado).
- [199,5] N: Kilómetro (tres enteros y dos decimales, sin separador).
- [204,4] X: Bloque.
- [208,8] X: En blanco.
- [216,25] X: Dirección no estructurada.
- [241,5] N: Código postal.
- [246,2] X: En blanco.
- [248,3] N: Municipio origen (DGC) por agregación.
- [251,2] N: Zona de concentración.
- [253,3] N: Polígono rústico.
- [256,5] N: Parcela.
- [261,5] N: Paraje (DGC).
- [266,30] X: Nombre del paraje.

#### Datos físicos
- [296,10] N: Superficie parcela (m²).
- [306,7] N: Sup. construida total.
- [313,7] N: Sup. construida sobre rasante.
- [320,7] N: Sup. construida bajo rasante.
- [327,7] N: Sup. cubierta.
- [334,9] N: Coordenada X (2 decimales implícitos, sin separador).
- [343,10] N: Coordenada Y (2 decimales implícitos, sin separador).

#### Reservados / en blanco (extracto)
- Ceros: [353,4], [357,2], [368,8], [376,4], [382,8], [390,3], [393,4], [410,3], [414,11], [425,11], [436,11], [447,11], [458,11], [469,7], [476,7], [483,7], [490,4], [494,4], [498,8], [506,4], [510,8], [518,4], [523,8], [531,4], [535,3], [538,11], [549,11], [560,11], [571,11].
- Blancos: [359,3], [362,1], [363,1], [364,4], [380,2], [397,13], [413,1], [522,1], [582,20], [602,65].

#### Información geográfica
- [667,10] X: Huso/SRS (EPSG). Valores posibles: EPSG:32628, 23029, 23030, 23031, 25829, 25830, 25831.

#### Final
- [677,323] X: Relleno a espacios.

### Reglas de validación (Finca)
- __Longitud__: 1000 chars exactos por registro.
- __Tipo__: [1..2] == "11".
- __Ceros/Blancos__: Cumplir tramos anteriores. Los campos N deben ser dígitos, X espacios/texto en mayúsculas.
- __Clave parcela__: [31..44] no vacía tras `rstrip()`. Normalizar a mayúsculas, sin espacios.
- __Numéricos__: Provincia INE (2), CP (5), superficies y coordenadas solo dígitos. Coordenadas interpretables con 2 decimales implícitos.
- __SRS__: Si informado, debe pertenecer al conjunto permitido.

### Clave de unión con shapefile
- Usar `Parcela catastral` de [31,14] como clave canónica (`refcat_parcela`).
- En `cadastral_loader`, mantener detección de estilo (U/R) y preferencia de fichero CAT correspondiente. Para R, documentar y validar la equivalencia de clave con el `REFCAT` del shapefile según el municipio. 
- Normalización: `strip()`, `upper()`. Validar unicidad antes de unir.

### Notas operativas
- Coordenadas con 2 decimales implícitos: convertir a float como `valor/100.0` si se requiere cálculo.
- Transformar a `EPSG:25830` si el SRS difiere, usando el `CoordinateTransformer` del proyecto.

---

## Tipo 13 — Registro de Unidad Constructiva
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura principal (resumen por bloques)
- [1,2] N: Tipo de registro => "13".
- [3,4] N: Ceros intencionales (4).
- [7,13] X: En blanco (13).
- [20,3] N: Ceros intencionales (3).
- [23,1] X: En blanco (1).

### Identificación del elemento
- [24,2] N: Código de Delegación del MEH.
- [26,3] N: Código del Municipio (DGC).
- [29,2] X: Clase de la Unidad Constructiva. Valores posibles: "UR" (Urbana), "RU" (Rústica), "BI" (Bien de características especiales).
- [31,14] X: Parcela catastral (clave de relación con Tipo 11).
- [45,4] X: Código de la Unidad Constructiva (identificador dentro de la parcela).
- [49,2] X: En blanco.

### Domicilio Tributario / Localización de la Unidad Constructiva
- [51,2] N: Código de Provincia (INE).
- [53,25] X: Nombre de la provincia.
- [78,3] N: Código del municipio (DGC).
- [81,3] N: Código del municipio (INE, sin dígito de control).
- [84,40] X: Nombre del municipio.
- [124,30] X: Nombre de la entidad menor (si existe).
- [154,5] N: Código de vía pública (DGC).
- [159,5] X: Tipo/sigla de vía.
- [164,25] X: Nombre de la vía pública.
- [189,4] N: Primer número de policía.
- [193,1] X: Primera letra (carácter de duplicado).
- [194,4] N: Segundo número de policía.
- [198,1] X: Segunda letra (carácter de duplicado).
- [199,5] N: Kilómetro (tres enteros y dos decimales, sin separador; p.ej. 00123 => 1,23 km).
- [204,12] X: En blanco.
- [216,25] X: Texto de dirección no estructurada.
- [241,55] X: En blanco.

### Datos físicos
- [296,4] N: Año de la construcción (AAAA).
- [300,1] X: Indicador de exactitud del año ('E'=Exacto, '+'=Posterior, '-'=Anterior, 'C'=Calculado/Estimado).
- [301,7] N: Superficie de suelo ocupada por la UC en m² (si la UC simboliza un edificio o es la UC matriz de divisiones instrumentales).
- [308,5] N: Longitud de fachada (en centímetros).

### Campos reservados o en blanco (extracto)
- Ceros: [3,4], [20,3], [313,5], [330,3], [339,8], [347,4], [353,8], [361,3], [364,4], [381,3], [399,11].
- Blancos: [7,13], [23,1], [49,2], [204,12], [318,3], [321,5], [326,1], [327,1], [328,1], [329,1], [333,1], [334,1], [335,4], [351,2], [368,13], [384,15], [410,4].

### Final
- [414,586] X: Relleno a espacios.

### Reglas de validación (Unidad Constructiva)
- __Longitud__: 1000 caracteres exactos por registro.
- __Tipo__: [1..2] == "13".
- __Clase UC__: [29,2] en {UR, RU, BI}. Normalizar a mayúsculas y `strip()`.
- __Numéricos__: Campos N deben ser exclusivamente dígitos con la longitud indicada.
  - Año [296,4] => 4 dígitos.
  - Superficie suelo [301,7] => hasta 7 dígitos; interpretar como m² enteros.
  - Longitud fachada [308,5] => centímetros; convertir a metros si procede dividiendo por 100.
  - Kilómetro [199,5] => 3 enteros y 2 decimales implícitos (valor/100.0).
- __Ceros/Blancos__: Cumplir los tramos indicados (lista parcial representativa). Los tramos X deben ser espacios si no se informa texto.

### Claves de relación y unión
- __Relación con Tipo 11 (Parcela)__: usar `Parcela catastral` [31,14] para enlazar con la parcela (Tipo 11).
- __Identificador único de UC dentro de la parcela__: combinar `Parcela catastral` [31,14] + `Código UC` [45,4].
  - Clave compuesta recomendada: `uc_key = refcat_parcela (14) + '-' + uc_codigo (4)`.
  - Asegurar unicidad de (refcat_parcela, uc_codigo) por fichero.
- __Normalización__: `strip()` y `upper()` en claves de texto; verificar no vacías.

### Notas operativas
 - Mantener slicing 1-based con longitudes exactas como en Tipo 11.
 - El indicador de exactitud [300,1] debe restringirse al conjunto {'E','+','-','C'}; tratar otros valores como inválidos.
 - Kilómetro [199,5] y longitudes/áreas se interpretan sin separadores decimales; convertir según reglas antes de cálculos.

---

## Tipo 14 — Registro de Construcción
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura principal (resumen por bloques)
- [1,2] N: Tipo de registro => "14".
- [3,4] N: Ceros intencionales (4).
- [7,13] X: En blanco (13).
- [20,3] N: Ceros intencionales (3).
- [23,1] X: En blanco (1).

### Identificación del elemento
- [24,2] N: Código de Delegación del MEH.
- [26,3] N: Código del Municipio (DGC).
- [29,2] X: En blanco.
- [31,14] X: Parcela catastral (clave de relación con Tipo 11).
- [45,4] N: Número de orden del elemento de construcción (identificador dentro de la UC).
- [49,2] X: En blanco.

### Información adicional
- [51,4] X: Número de orden del bien inmueble fiscal (Número del Cargo). No se consigna para elementos comunes.
- [55,4] X: Código de la Unidad Constructiva a la que está asociado el local (relación con Tipo 13).

### Domicilio tributario del elemento
- [59,4] X: Bloque.
- [63,2] X: Escalera.
- [65,3] X: Planta.
- [68,3] X: Puerta.

### Datos físicos
- [71,3] X: Código de Destino (codificación DGC).
- [74,1] X: Indicador de reforma/rehabilitación. Valores: 'R', 'O', 'E', 'I' o blanco.
- [75,4] N: Año de reforma (AAAA) si existe.
- [79,4] N: Año de antigüedad efectiva en Catastro (AAAA).
- [83,1] X: Indicador de local interior ('S'/'N').
- [84,7] N: Superficie total del local (m²).
- [91,7] N: Superficie de porches y terrazas (m²), informativo.
- [98,7] N: Superficie imputable al local en otras plantas (m²), informativo.

### Datos económicos
- [105,5] X: Tipología constructiva (Normas Técnicas de Valoración).
- [112,3] X: Código de modalidad de reparto (solo para elementos comunes). Composición:
  - 1er carácter: 'T' = a todos, 'A' = a alguno.
  - 2º carácter: 'L' = a locales, 'C' = a cargos.
  - 3er carácter: '1' = iguales, '2' = por superficie, '3' = por coef. de propiedad, '4' = por coef. específicos.

### Campos reservados o en blanco (extracto)
- Ceros (N): [3,4], [20,3], [116,3], [124,8], [132,4], [138,8], [146,3], [149,4], [166,3], [169,7], [176,11], [197,7], [204,7], [211,7], [247,4].
- Blancos (X): [7,13], [23,1], [29,2], [49,2], [110,1], [111,1], [115,1], [119,1], [120,4], [136,2], [153,13], [187,10], [218,14], [232,15].

### Final
- [251,749] X: Relleno a espacios.

### Reglas de validación (Construcción)
- __Longitud__: 1000 caracteres exactos por registro.
- __Tipo__: [1..2] == "14".
- __Numéricos__: Campos N deben ser dígitos según longitud.
  - Años [75,4] y [79,4] => 4 dígitos.
  - Superficies [84,7], [91,7], [98,7] => enteros en m² (0 permitido si aplica).
  - Nº de orden del elemento [45,4] => 4 dígitos.
- __Indicadores__:
  - Reforma [74,1] ∈ {'R','O','E','I',' '} (espacio).
  - Local interior [83,1] ∈ {'S','N'}.
  - Modalidad de reparto [112,3] (si no está en blanco) debe cumplir patrón: (T|A)(L|C)([1-4]).
- __Ceros/Blancos__: Cumplir los tramos indicados (lista parcial representativa). Los tramos X deben ser espacios si no se informa texto.

### Claves de relación y unión
- __Relación con Tipo 13 (Unidad Constructiva)__: `Parcela [31,14]` + `Código UC [55,4]`.
- __Identificador único del elemento de construcción__: `refcat_parcela [31,14] + uc_codigo [55,4] + elem_orden [45,4]`.
- __Relación con Tipo 15 (Inmueble)__: `Número del Cargo [51,4]` cuando aplique (no informado para elementos comunes).
- __Normalización__: aplicar `strip()` y `upper()` en campos X de clave; verificar longitudes y no vacíos.

### Notas operativas
 - Mantener slicing 1-based con longitudes exactas.
 - Superficies en m² enteros; sin separador decimal.
 - Si [112,3] informado, el elemento es común y puede existir reparto a locales/cargos según proporción indicada.

---

## Tipo 15 — Registro de Bien Inmueble
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura principal (resumen por bloques)
- [1,2] N: Tipo de registro => "15".
- [3,4] N: Ceros intencionales (4).
- [7,13] X: En blanco (13).
- [20,3] N: Ceros intencionales (3).
- [23,1] X: En blanco (1).

### Identificación del bien inmueble
- [24,2] N: Código de Delegación del MEH.
- [26,3] N: Código del Municipio (DGC).
- [29,2] X: Clase del Bien Inmueble. Valores posibles: "UR", "RU", "BI".
- [31,14] X: Referencia catastral (Parcela catastral).
- [45,4] N: Número secuencial del bien inmueble (Número de Cargo).
- [49,1] X: Primer carácter de control.
- [50,1] X: Segundo carácter de control.

### Identificadores adicionales
- [51,8] N: Número fijo del Bien Inmueble (asignado por la Gerencia del Catastro).
- [59,15] X: Identificador del Bien Inmueble asignado por el Ayuntamiento.
- [74,19] X: Número de finca registral (Registro 5, Sección 2, Finca 6, Subfinca 6).

### Domicilio Tributario/Localización del bien inmueble
- [93,2] N: Código de Provincia (INE).
- [95,25] X: Nombre de la provincia.
- [120,3] N: Código del municipio (DGC).
- [123,3] N: Código del municipio (INE, sin dígito de control).
- [126,40] X: Nombre del municipio.
- [166,30] X: Nombre de la entidad menor (si existe).
- [196,5] N: Código de vía pública (DGC).
- [201,5] X: Tipo de vía o sigla pública.
- [206,25] X: Nombre de la vía pública.
- [231,4] N: Primer número de policía.
- [235,1] X: Primera letra (carácter de duplicado).
- [236,4] N: Segundo número de policía.
- [240,1] X: Segunda letra (carácter de duplicado).
- [241,5] N: Kilómetro (tres enteros y dos decimales, sin separador; ej. 00123 => 1,23 km).
- [246,4] X: Bloque.
- [250,2] X: Escalera.
- [252,3] X: Planta.
- [255,3] X: Puerta.
- [258,25] X: Texto de dirección no estructurada.
- [283,5] N: Código postal.
- [288,2] N: Distrito municipal (si existe).
- [290,3] N: Código del municipio origen por agregación (DGC).
- [293,2] N: Zona de concentración.
- [295,3] N: Polígono rústico.
- [298,5] N: Parcela.
- [303,5] N: Paraje (DGC).
- [308,30] X: Nombre del paraje.

### Información adicional
- [368,4] X: Número de orden del inmueble en la escritura de división horizontal.
- [372,4] N: Año de antigüedad del bien inmueble (AAAA).

### Datos económicos del bien inmueble
- [428,1] X: Clave de grupo (BICE) o de uso (bienes urbanos), según cuadros 1 y 2 del anexo.
- [442,10] N: Superficie de elementos constructivos asociados al cargo (m²).
- [452,10] N: Superficie de elementos de suelo asociados al cargo (m²).
- [462,9] N: Coeficiente de propiedad en división horizontal (tres enteros y seis decimales, sin separador; valor/1e6).

### Campos reservados o en blanco (extracto)
- Ceros (N): [3,4], [20,3], [338,12], [351,12], [363,4], [376,4], [380,12], [392,12], [404,12], [416,12], [429,12], [471,12], [484,4], [488,12], [500,4], [504,4], [508,2], [514,8], [522,4], [528,8], [536,3], [539,4], [556,3], [613,12], [625,12], [637,12], [649,4], [653,4], [657,5].
- Blancos (X): [7,13], [23,1], [350,1], [367,1], [441,1], [483,1], [510,4], [526,2], [543,13], [559,31], [590,8], [598,15], [662,1], [663,89], [752,1].

### Final
- [753,247] X: Relleno a espacios.

### Reglas de validación (Bien Inmueble)
- __Longitud__: 1000 caracteres exactos por registro.
- __Tipo__: [1..2] == "15".
- __Clase__: [29,2] en {UR, RU, BI}. Normalizar a mayúsculas y `strip()`.
- __Numéricos__: Campos N deben ser exclusivamente dígitos con la longitud indicada.
  - Años [372,4] => 4 dígitos.
  - Superficies [442,10], [452,10] => enteros en m².
  - Coef. propiedad [462,9] => 3 enteros + 6 decimales implícitos (valor/1e6).
  - Kilómetro [241,5] => 3 enteros + 2 decimales implícitos (valor/100).
  - Nº Cargo [45,4] y Nº Fijo [51,8] => dígitos.
- __Ceros/Blancos__: Cumplir los tramos indicados (lista parcial representativa). X en blanco cuando no se informe texto.

### Claves de relación y unión
- __Clave única de bien inmueble__: `refcat_parcela [31,14] + cargo [45,4]`.
- __Relación con Tipo 14 (Construcción)__: unir por `refcat [31,14]` + `Número del Cargo [51,4]` (en Tipo 14) ↔ `cargo [45,4]` (en Tipo 15). Aplicable cuando el elemento no es común.
- __Relación con Tipo 11 (Parcela)__: `refcat_parcela [31,14]`.
- __Relación con Tipo 13 (UC)__: transitiva vía Tipo 14 (14:[55,4] UC). No hay vínculo directo en 15.
- __Normalización__: `strip()` y `upper()` para X; validar longitudes y presencia.

### Notas operativas
- El campo de uso/grupo [428,1] es clave para identificar residenciales frente a otros usos.
- Las superficies están en m² enteros; el coeficiente de propiedad y kilómetro usan decimales implícitos.
- Mantener slicing 1-based con longitudes exactas.

---
{{ ... }}

---

## Tipo 16 — Registro de Reparto de Elementos Comunes
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura principal (resumen por bloques)
- [1,2] N: Tipo de registro => "16".
- [3,4] N: Ceros intencionales (4).
- [7,13] X: En blanco (13).
- [20,3] N: Ceros intencionales (3).
- [23,1] X: En blanco (1).

### Identificación del elemento a repartir
- [24,2] N: Código de Delegación del MEH.
- [26,3] N: Código del Municipio (DGC).
- [29,2] X: En blanco.
- [31,14] X: Parcela catastral.
- [45,4] N: Nº de orden del elemento común (construcción o cultivo) cuyo valor se reparte.
- [49,2] X: Calificación catastral de la subparcela a repartir (para subparcelas abstractas).

### Información del segmento
- [51,4] N: Nº de orden del registro de repartos (1 por defecto; usar 2, 3, ... cuando haya más destinatarios que quepan en un registro).

### Bloque repetitivo (15 veces)
Tramo [55..939]: 15 bloques de 59 posiciones cada uno (10 de datos + 49 de relleno) => 885 posiciones.

Para cada reparto (bloque i=1..15):
- Sub-bloque de datos (10 pos):
  - [cargo_o_local,4] N: Número del cargo o de la construcción/local destinatario del reparto.
  - [porcentaje,6] N: Porcentaje de reparto para modalidades AL4/AC4 (tres enteros y tres decimales; valor/1000).
- Sub-bloque de relleno (49 pos):
  - [4] X: En blanco.
  - [8] N: Ceros.
  - [4] N: Ceros.
  - [2] X: En blanco.
  - [8] N: Ceros.
  - [3] N: Ceros.
  - [4] N: Ceros.
  - [13] X: En blanco.
  - [3] N: Ceros.

### Final
- [940,60] X: Relleno a espacios.

### Reglas de validación (Reparto de Elementos Comunes)
- __Longitud__: 1000 caracteres exactos por registro.
- __Tipo__: [1..2] == "16".
- __Identificación__: `Parcela [31,14]` + `Elemento común [45,4]` obligatorios.
- __Segmento__: [51,4] ∈ {"0001","0002",...} sin huecos para un mismo elemento.
- __Bloques de reparto__:
  - `cargo_o_local` [4] debe ser dígitos (0001..9999).
  - `porcentaje` [6] debe ser dígitos. Interpretación: valor/1000.
  - Para modalidades AL4/AC4 (definidas en Tipo 14 [112,3]): los porcentajes informados deben sumar 100.000 (100000) considerando todos los registros de reparto del mismo elemento (suma por `refcat+elem[45,4]`).
  - Para AL1/AL2/AL3 y AC1/AC2/AC3: el porcentaje debe ser "000000"; el reparto se deriva de superficies o coeficientes.
- __Ceros/Blancos__: Cumplir tramos de reserva del sub-bloque de relleno. [29,2] y [7,13], [23,1] en blanco.
- __Coherencia con el elemento__:
  - Si el elemento común es una construcción (Tipo 14): destinatarios ALx hacen referencia a locales (Tipo 14, orden [45,4]); destinatarios ACx hacen referencia a cargos (Tipo 15, [45,4]).
  - Si el elemento común es de cultivo/subparcela (Tipo 17): [49,2] debe coincidir con la calificación catastral de la subparcela abstracta correspondiente. El número de orden [45,4] debe corresponder al registro en Tipo 17. (A confirmar con especificación oficial de Tipo 17.)

### Claves de relación y unión
- __Elemento común__: `refcat_parcela [31,14] + elem_orden [45,4]` (+ calificación [49,2] si aplica a subparcelas abstractas).
- __Reparto destinatario__:
  - Modalidad ALx: `local_orden [4]` refiere a Tipo 14 `[45,4]` dentro del mismo `refcat`.
  - Modalidad ACx: `cargo [4]` refiere a Tipo 15 `[45,4]` dentro del mismo `refcat`.
- __Identificador único de línea de reparto__ (sugerido): `refcat + elem_orden + segmento [51,4] + destinatario [4]`.

### Notas operativas
- Cada registro soporta 15 destinatarios; si hay más, crear registros adicionales del mismo elemento e incrementar [51,4].
- Para AL4/AC4, distribuir y validar que la suma de porcentajes sea 100.000 en el total de registros del elemento.
- Mantener slicing 1-based con longitudes exactas. Normalizar X con `strip()`/`upper()` para comparaciones de claves.

---
## Tipo 90 — Registro de cola
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura (posiciones 1-based)
- [1,2] N: Tipo de registro => "90".
- [3,7] N: Número total de registros del tipo 41 (Expediente).
- [10,7] N: Número total de registros del tipo 11 (Finca).
- [17,7] N: Número total de registros del tipo 12 (Suelo).
- [24,7] N: Número total de registros del tipo 13 (Unidad Constructiva).
- [31,7] N: Número total de registros del tipo 14 (Construcción).
- [38,7] N: Número total de registros del tipo 15 (Bien Inmueble).
- [45,7] N: Número total de registros del tipo 16 (Reparto Elementos Comunes).
- [52,7] N: Número total de registros del tipo 17 (Cultivo).
- [59,7] N: Número total de registros del tipo 46 (Titularidad).
- [66,7] N: Número total de registros del tipo 47 (Comunidad de Bienes).
- [73,7] N: Número total de registros del tipo 48 (Representante).
- [80,7] N: Número total de registros del tipo 49 (Situaciones iniciales).
- [87,7] N: Número total de registros del tipo 62 (Notificación).
- [94,906] X: Relleno con espacios.

### Reglas de validación
- Longitud: 1000 caracteres exactos por registro.
- Tipo: [1..2] == "90".
- Numéricos: cada contador en [3..93] debe ser dígitos (7 posiciones, ceros a la izquierda si procede).
- Coherencia: cada contador debe igualar el número real de registros de su tipo encontrado en el fichero.
- Unicidad: debe existir exactamente un registro 90 por fichero.
- Relleno: [94..999] todo espacios.
- Tolerancia: si un tipo no aparece en el fichero, su contador debe ser "0000000".

### Helper de parsing/validación (ejemplo)
```python
def slice_1b(s: str, start: int, length: int) -> str:
    i = start - 1
    return s[i:i+length]

def parse_trailer(line: str) -> dict:
    assert len(line) == 1000, f"Longitud inválida: {len(line)}"
    return {
        "tipo": slice_1b(line, 1, 2),
        "t41": int(slice_1b(line, 3, 7)),
        "t11": int(slice_1b(line, 10, 7)),
        "t12": int(slice_1b(line, 17, 7)),
        "t13": int(slice_1b(line, 24, 7)),
        "t14": int(slice_1b(line, 31, 7)),
        "t15": int(slice_1b(line, 38, 7)),
        "t16": int(slice_1b(line, 45, 7)),
        "t17": int(slice_1b(line, 52, 7)),
        "t46": int(slice_1b(line, 59, 7)),
        "t47": int(slice_1b(line, 66, 7)),
        "t48": int(slice_1b(line, 73, 7)),
        "t49": int(slice_1b(line, 80, 7)),
        "t62": int(slice_1b(line, 87, 7)),
        "relleno": slice_1b(line, 94, 906),
    }

def validate_trailer(line: str, counters: dict) -> None:
    t = parse_trailer(line)
    assert t["tipo"] == "90"
    assert set(t["relleno"]) <= {" "}
    for k, field in [("41","t41"),("11","t11"),("12","t12"),("13","t13"),("14","t14"),
                     ("15","t15"),("16","t16"),("17","t17"),("46","t46"),("47","t47"),
                     ("48","t48"),("49","t49"),("62","t62")]:
        assert t[field] == counters.get(k, 0), \
            f"Descuadre tipo {k}: trailer={t[field]} conteo={counters.get(k,0)}"


## Tipo 17 — Registro de Cultivos
- Longitud: 1000 caracteres (tamaño fijo)
- Posiciones 1-based (inclusive). Formatos: N=dígitos, X=texto/espacios.

### Estructura principal (resumen por bloques)
- [1,2] N: Tipo de registro => "17".
- [3,4] N: Campo intencionadamente con ceros.
- [7,13] X: Campo intencionadamente en blanco.
- [20,3] N: Campo intencionadamente con ceros.
- [23,1] X: Campo intencionadamente en blanco.

### Identificación de la subparcela
- [24,2] N: Código de Delegación del MEH.
- [26,3] N: Código del Municipio (DGC).
- [29,2] X: Naturaleza del suelo del cultivo (UR: urbana, RU: rústica).
- [31,14] X: Referencia Catastral (Parcela catastral).
- [45,4] X: Código de la subparcela.
- [49,2] X: Campo intencionadamente en blanco.

### Información adicional
- [51,4] N: Número de orden del bien inmueble fiscal (Número de Cargo) al que se imputa el valor. No se consigna para elementos comunes.

### Datos físicos y económicos
- [55,1] X: Tipo de subparcela (T: terreno, A: abstracta, D: dominio público).
- [56,10] N: Superficie de la subparcela en m² (centiáreas).
- [66,2] X: Calificación catastral/clase de cultivo.
- [68,40] X: Denominación de la clase de cultivo.
- [108,2] N: Intensidad productiva.
- [127,3] X: Código de modalidad de reparto (solo para elementos comunes). Composición:
  - 1er carácter: A todos o a alguno (T/A).
  - 2º carácter: A cargos (C).
  - 3er carácter: Proporción (1: iguales, 2: por superficie, 3: por coef. de propiedad, 4: por coef. específicos).

### Campos reservados o en blanco
- [110,1] X: Campo intencionadamente en blanco.
- [111,4] N: Campo intencionadamente con ceros.
- [115,12] N: Campo intencionadamente con ceros.
- [130,4] X: Campo intencionadamente con ceros.
- [134,8] N: Campo intencionadamente con ceros.
- [142,4] N: Campo intencionadamente con ceros.
- [146,2] X: Campo intencionadamente en blanco.
- [148,8] N: Campo intencionadamente con ceros.
- [156,3] N: Campo intencionadamente con ceros.
- [159,4] N: Campo intencionadamente con ceros.
- [163,13] X: Campo intencionadamente en blanco.
- [176,3] N: Campo intencionadamente con ceros.
- [179,12] N: Campo intencionadamente con ceros.

### Final
- [191,809] X: Relleno a espacios.

### Reglas de validación (Cultivo)
- Longitud: 1000 caracteres exactos por registro.
- Tipo: [1..2] == "17".
- Numéricos/Blancos/Ceros:
  - Campos N deben ser únicamente dígitos (ceros a la izquierda si procede).
  - Tramos X marcados "en blanco" deben ser espacios.
  - Tramos marcados "con ceros" deben ser todo '0' (aunque el formato sea X, se exige relleno con '0').
- Naturaleza [29,2] ∈ {UR, RU}.
- Tipo de subparcela [55,1] ∈ {T, A, D}.
- Intensidad productiva [108,2] => dígitos (0–99).
- Modalidad de reparto [127,3] si informada debe cumplir patrón: (T|A)C[1-4].
- Coherencia "Cargo vs Reparto": si [127,3] está informada (elemento común), entonces [51,4] debe venir como "0000".
- Claves no vacías tras normalización: `refcat_parcela` [31,14] y `subparcela_codigo` [45,4].

### Claves de relación y unión
- Relación con Tipo 11 (Parcela): `refcat_parcela [31,14]`.
- Identificador único de subparcela de cultivo dentro de la parcela: `refcat_parcela [31,14] + '-' + subparcela_codigo [45,4]`.
- Relación con Tipo 15 (Bien Inmueble): `cargo [51,4]` cuando aplique (no para elementos comunes).
- Relación con Tipo 16 (Reparto): cuando [127,3] informada, elemento común identificado por `refcat_parcela [31,14] + subparcela_codigo [45,4]`.
- Normalización: usar `strip()` y `upper()` en campos X de clave.

### Helper de parsing/validación (ejemplo)
```python
def slice_1b(s: str, start: int, length: int) -> str:
    i = start - 1
    return s[i:i+length]

def parse_cultivo(line: str) -> dict:
    assert len(line) == 1000, f"Longitud inválida: {len(line)}"
    return {
        "tipo": slice_1b(line, 1, 2),
        "delegacion": slice_1b(line, 24, 2),
        "municipio": slice_1b(line, 26, 3),
        "naturaleza": slice_1b(line, 29, 2).strip().upper(),
        "refcat_parcela": slice_1b(line, 31, 14).strip().upper(),
        "subparcela_codigo": slice_1b(line, 45, 4).strip().upper(),
        "cargo": slice_1b(line, 51, 4),
        "tipo_subparcela": slice_1b(line, 55, 1).strip().upper(),
        "superficie_m2": int(slice_1b(line, 56, 10)),
        "clase": slice_1b(line, 66, 2).strip().upper(),
        "clase_desc": slice_1b(line, 68, 40).rstrip().upper(),
        "intensidad": int(slice_1b(line, 108, 2)),
        "reparto": slice_1b(line, 127, 3).strip().upper(),
        "relleno": slice_1b(line, 191, 809),
    }

def validate_cultivo(line: str) -> None:
    c = parse_cultivo(line)
    assert c["tipo"] == "17"
    assert c["naturaleza"] in {"UR", "RU"}
    assert c["tipo_subparcela"] in {"T", "A", "D"}
    assert c["refcat_parcela"] and c["subparcela_codigo"]
    # Reparto: o vacío o patrón válido
    if c["reparto"]:
        import re
        assert re.fullmatch(r"(T|A)C[1-4]", c["reparto"]), f"Modalidad de reparto inválida: {c['reparto']}"
        # Elemento común => cargo no debe informarse
        assert c["cargo"] == "0000", f"Cargo debe ser 0000 cuando hay reparto: {c['cargo']}"
    # Relleno final todo espacios
    assert set(c["relleno"]) <= {" "}
```

---

## Cuadro 2: Codificación de Usos de Bienes Inmuebles

Códigos de uso para el campo [428,1] en registros Tipo 15 (Bien Inmueble):

- **A**: Almacén-Estacionamiento
- **V**: Residencial
- **I**: Industrial
- **O**: Oficinas
- **C**: Comercial
- **K**: Deportivo
- **T**: Espectáculos
- **G**: Ocio y Hostelería
- **Y**: Sanidad y Beneficencia
- **E**: Cultural
- **R**: Religioso
- **M**: Obras de urbanización y jardinería, suelos sin edificar
- **P**: Edificio singular
- **B**: Almacén agrario
- **J**: Industrial agrario
- **Z**: Agrario

---

Integración con el motor:
- El parser vivirá en `src/data_processing/ingestion/cat_parser.py`.
- `cadastral_loader.parse_cat_file()` delegará la lectura/validación y devolverá un DataFrame de atributos por clave catastral normalizada.
