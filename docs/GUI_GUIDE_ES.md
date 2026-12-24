# Guía de EarthDetail — versión en español

EarthDetail es una herramienta local para reunir, comparar y revisar información geográfica antes de preparar datos para BeamNG.Earth. No modifica OpenStreetMap ni los repositorios de BeamNG.Earth.

## Las pestañas

### 1. Revisión GeoJSON
Abre un archivo `.geojson` y comprueba su estructura y geometrías. Permite guardar un informe. Es una revisión local: no corrige ni modifica automáticamente el archivo original.

### 2. Zonas del proyecto
Define las áreas geográficas que quieres estudiar, por ejemplo Azabal. Las zonas se guardan de forma acumulativa; añadir una nueva no elimina las anteriores. Las coordenadas de los límites se expresan en WGS84 (longitud/latitud).

### 3. Catálogo de fuentes
Muestra fuentes de datos que pueden ser útiles, su temática y el estado real de integración. Que una fuente aparezca en el catálogo no significa que EarthDetail ya pueda descargar todos sus datos.

### 4. Consulta de OpenStreetMap
Realiza una consulta de solo lectura al servicio público Overpass para una zona guardada. Resume edificios, carreteras, caminos y elementos de agua. No mide la integridad del mapa ni comprueba la cobertura de PNOA o Catastro. Si Overpass devuelve un error 502/503/504, normalmente es una incidencia temporal del servicio. No se guarda nada si falla; espera antes de reintentar.

### 5. Visor del mapa
Permite visualizar capas vectoriales locales y fondos de ortofotografía. Las capas pueden mostrarse de forma independiente. La vista previa COG es reducida para visualización; el archivo original permanece intacto y es el que conserva el detalle completo. La vista previa no sirve para mediciones.

### 6. Revisión de propuestas
Es una cola de revisión humana. Puedes aceptar o rechazar propuestas, consultar su procedencia e historial y exportar únicamente las aceptadas. Aceptar una propuesta dentro de EarthDetail no significa subirla a OpenStreetMap.

### 7. Comparación de fuentes
Compara dos conjuntos de datos para identificar coincidencias exactas, posibles coincidencias y elementos que aparecen solo en una fuente. Las coincidencias aproximadas requieren revisión humana: no deben tratarse como errores confirmados.

### 8. Ayuda
Resume los flujos principales y el significado de las funciones.

## Conceptos que aparecen en la aplicación

- **OSM:** OpenStreetMap, base de datos geográfica colaborativa.
- **Overpass:** servicio de consulta para leer datos de OpenStreetMap.
- **PNOA:** Plan Nacional de Ortofotografía Aérea de España.
- **Catastro INSPIRE:** servicios geográficos públicos del Catastro; las capas y condiciones dependen del producto.
- **Overture Maps:** conjunto de datos geoespaciales abierto con publicaciones periódicas.
- **GeoJSON:** formato de intercambio para puntos, líneas y polígonos.
- **GeoParquet:** formato geoespacial columnar; se conserva como dato original y puede convertirse a una capa derivada.
- **COG:** Cloud Optimized GeoTIFF, un GeoTIFF preparado para acceso eficiente por ventanas.
- **WMS:** servicio que entrega imágenes cartográficas renderizadas.
- **WFS:** servicio para consultar entidades vectoriales.
- **CRS / EPSG:** sistema de referencia espacial. No se debe asignar uno por intuición: una capa con CRS incorrecto puede aparecer desplazada.
- **WGS84:** sistema geográfico usado para las zonas del proyecto, en longitud y latitud.
- **Manifiesto de procedencia:** registro de origen, fecha, licencia, atribución y hash del archivo.
- **SHA-256:** huella digital para comprobar que un archivo no ha cambiado.

## Qué significan los estados de una fuente

- **Catálogo:** conocemos el producto, pero no hay conector de consulta implementado.
- **Descubierto:** se ha podido consultar información sobre el servicio o producto.
- **Vista previa disponible:** se puede mostrar una muestra o imagen.
- **Descarga disponible:** hay un flujo de adquisición implementado.
- **Adquirido:** el archivo original se ha guardado y se ha registrado su procedencia.

## Reglas importantes

1. Los originales se conservan; las conversiones se guardan como derivados separados.
2. Una capa de IA o inferida no equivale a un objeto confirmado.
3. No se suben cambios a OpenStreetMap automáticamente.
4. Las licencias y atribuciones se deben respetar por fuente y producto.
5. El visor y las comparaciones ayudan a revisar; no sustituyen la verificación humana.
6. EarthDetail es independiente de BeamNG.Earth y no altera su instalación.
