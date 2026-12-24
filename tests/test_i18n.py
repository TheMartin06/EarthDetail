from earthdetail.i18n import tr
from earthdetail.osm import format_osm_error


def test_main_navigation_is_translated_to_spanish():
    assert tr("GeoJSON QA") == "Revisión GeoJSON"
    assert tr("Map viewer") == "Visor del mapa"
    assert tr("Candidate review") == "Revisión de propuestas"
    assert tr("Source comparison") == "Comparación de fuentes"


def test_unknown_technical_terms_are_preserved():
    assert tr("EPSG:25829") == "EPSG:25829"
    assert tr("OpenStreetMap") == "OpenStreetMap"


def test_overpass_502_is_explained_without_retry_loop():
    message = format_osm_error("Overpass returned HTTP 502; retry later, do not loop.")
    assert "HTTP 502" in message
    assert "temporalmente saturado" in message
    assert "No se ha guardado ningún dato" in message
    assert "no pulses repetidamente" in message


def test_overpass_rate_limit_is_explained():
    message = format_osm_error("Overpass returned HTTP 429; retry later.")
    assert "HTTP 429" in message
    assert "Espera" in message



def test_source_and_review_explanations_are_translated():
    from earthdetail.i18n import tr

    assert "no demuestra" in tr(
        "Source catalogue plus explicit live capability checks. A successful service "
        "inspection does not prove coverage in a project zone or mean data has been downloaded."
    )
    assert "cola de revisión humana" in tr(
        "Individual features from the last successful comparison. Select one to add "
        "it to the human review queue; this does not accept or export it."
    )


def test_map_controls_are_translated():
    from earthdetail.i18n import tr

    assert tr("Open local PNOA COG…") == "Abrir ortofoto PNOA local (COG)…"
    assert tr("Selected layer opacity:") == "Opacidad de la capa seleccionada:"



def test_map_workspace_intro_is_in_spanish():
    assert "Espacio de trabajo cartográfico" in tr(
        "Multi-source map workspace · add several local WGS84 datasets, toggle each layer "
        "independently and keep the original files unchanged."
    )



def test_zone_inventory_interface_vocabulary_is_spanish():
    assert tr("Zone inventory") == "Inventario por zona"
    assert tr("Generate inventory") == "Generar inventario"
    assert tr("Data folder:") == "Carpeta de datos:"
    assert tr("Create or select a zone first.") == "Primero crea o selecciona una zona."
