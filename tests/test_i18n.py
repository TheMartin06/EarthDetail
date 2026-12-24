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
