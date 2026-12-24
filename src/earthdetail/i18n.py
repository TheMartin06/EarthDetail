"""Small Spanish-first desktop UI vocabulary.

Data formats, file names, source identifiers and technical standards remain in
their canonical form; this module translates user-facing interface text only.
"""
from __future__ import annotations

LANGUAGE = "es"

_TRANSLATIONS = {
    "GeoJSON QA": "Revisión GeoJSON",
    "Project zones": "Zonas del proyecto",
    "Source catalogue": "Catálogo de fuentes",
    "OSM discovery": "Consulta de OpenStreetMap",
    "Map viewer": "Visor del mapa",
    "Candidate review": "Revisión de propuestas",
    "Source comparison": "Comparación de fuentes",
    "Choose a GeoJSON file for local, read-only validation.": "Selecciona un archivo GeoJSON para validarlo localmente, sin modificarlo.",
    "Choose GeoJSON…": "Seleccionar GeoJSON…",
    "Validate selected file": "Validar archivo seleccionado",
    "Save report…": "Guardar informe…",
    "Check for updates": "Buscar actualizaciones",
    "Read-only Overpass query for a saved project zone. This checks OSM content only; it does not establish completeness or check PNOA / Catastro coverage.": "Consulta de solo lectura a OpenStreetMap para una zona guardada. Comprueba únicamente los datos de OSM: no determina si el mapa está completo ni comprueba la cobertura de PNOA o Catastro.",
    "Query selected zone": "Consultar zona seleccionada",
    "Querying the public Overpass service…": "Consultando el servicio público Overpass…",
    "Add a project zone first.": "Primero tienes que crear una zona del proyecto.",
    "OSM discovery": "Consulta de OpenStreetMap",
    "Save OSM snapshot?": "¿Guardar copia de OpenStreetMap?",
    "Save this raw read-only response and its provenance manifest in the local project?": "¿Quieres guardar la respuesta original, sin modificar, junto con su manifiesto de procedencia en el proyecto local?",
    "Could not save snapshot": "No se pudo guardar la copia",
    "No data was saved. You can retry later.": "No se ha guardado ningún dato. Puedes volver a intentarlo más tarde.",
    "Zones are cumulative project records. Adding or updating one never deletes other zones. Bounds use WGS84: west, south, east, north.": "Las zonas se guardan de forma acumulativa: añadir o actualizar una no elimina las demás. Los límites geográficos usan WGS84: oeste, sur, este y norte.",
    "Name": "Nombre",
    "Status": "Estado",
    "Updated": "Actualizado",
    "Source A": "Fuente A",
    "Source B": "Fuente B",
    "Buildings": "Edificios",
    "Roads": "Carreteras",
    "Paths": "Caminos y senderos",
    "Water features": "Elementos de agua",
    "Add GeoJSON layer…": "Añadir capa GeoJSON…",
    "Add OSM snapshot layer…": "Añadir copia de OSM…",
    "Load PNOA WMS background…": "Cargar fondo PNOA (WMS)…",
    "Open local PNOA COG…": "Abrir ortofoto PNOA local (COG)…",
    "Zoom to data": "Encuadrar datos",
    "Clear map": "Limpiar mapa",
    "Prepare Overture GeoParquet layer…": "Preparar capa GeoParquet de Overture…",
    "Save PNOA image + georeference…": "Guardar imagen PNOA y georreferencia…",
    "Remove selected layer": "Eliminar capa seleccionada",
    "Reload selected layer": "Recargar capa seleccionada",
    "Move up": "Subir",
    "Move down": "Bajar",
    "Elements": "Elementos",
    "Zone": "Zona",
    "not supplied": "no indicado",
    "This is an inventory snapshot, not a completeness or accuracy score. Nothing has been uploaded to OSM.": "Esto es una fotografía del contenido disponible, no una puntuación de integridad o precisión. No se ha subido ni modificado nada en OpenStreetMap.",
}


def tr(text: str) -> str:
    """Translate a known interface string to Spanish; preserve unknown text."""
    return _TRANSLATIONS.get(text, text)
