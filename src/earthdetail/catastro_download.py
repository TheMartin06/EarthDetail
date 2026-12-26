"""Bounded, provenance-preserving raw acquisition from Catastro INSPIRE WFS."""
from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
import math
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from earthdetail.area import BoundingBox
from earthdetail.catastro import WFS_ENDPOINTS, _local_name
from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest

MAX_AREA_M2 = 4_000_000
MAX_FEATURES = 5_000
MAX_RESPONSE_BYTES = 100 * 1024 * 1024
THEME_TYPENAMES = {
    "parcels": ("CP.CADASTRALPARCEL", "parcels"),
    "buildings": ("BU.BUILDING", "buildings"),
    "addresses": ("AD.ADDRESS", "addresses"),
}
LICENSE = "CC BY 4.0 DG Catastro; retain attribution and review the current service licence."



def _projected_bbox(bounds: BoundingBox, epsg: int) -> tuple[float, float, float, float]:
    try:
        from pyproj import Transformer
    except ImportError as exc:
        raise RuntimeError(
            "Catastro acquisition requires pyproj. Install EarthDetail with: pip install -e '.[catastro]'"
        ) from exc
    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    # Projected parallels and meridians are generally curved. Transforming
    # only the four corners can clip projected edges and omit boundary features.
    # Densify all four WGS84 edges before calculating the enclosing rectangle.
    segments = 16
    edge_points = []
    for index in range(segments + 1):
        fraction = index / segments
        longitude = bounds.west + (bounds.east - bounds.west) * fraction
        latitude = bounds.south + (bounds.north - bounds.south) * fraction
        edge_points.extend((
            (longitude, bounds.south),
            (longitude, bounds.north),
            (bounds.west, latitude),
            (bounds.east, latitude),
        ))
    projected = [
        transformer.transform(longitude, latitude)
        for longitude, latitude in edge_points
    ]
    if any(
        not math.isfinite(coordinate)
        for point in projected
        for coordinate in point
    ):
        raise ValueError(
            f"Could not project the complete AOI into EPSG:{epsg}; "
            "the projected coordinates contain non-finite values."
        )
    xs = [point[0] for point in projected]
    ys = [point[1] for point in projected]
    return min(xs), min(ys), max(xs), max(ys)


def download_catastro_gml(
    theme: str,
    bounds: BoundingBox,
    destination: str | Path,
    *,
    zone_id: str,
    epsg: int,
    timeout: int = 45,
) -> tuple[Path, Path, int, str]:
    """Download a single WFS BBOX as raw GML; never overwrites existing data."""
    if theme not in THEME_TYPENAMES:
        raise ValueError(f"Unsupported Catastro theme: {theme}")
    if not isinstance(bounds, BoundingBox):
        raise TypeError("bounds must be a BoundingBox")
    if epsg not in {25829, 25830, 25831}:
        raise ValueError("Catastro projected CRS must be EPSG:25829, 25830 or 25831.")
    if not isinstance(zone_id, str) or not zone_id.strip():
        raise ValueError("zone_id must be a non-empty string")
    if not 1 <= timeout <= 120:
        raise ValueError("timeout must be between 1 and 120 seconds.")

    target = Path(destination)
    if target.suffix.lower() not in {".gml", ".xml"}:
        raise ValueError("Raw Catastro response must be saved as .gml or .xml.")
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing source data: {target}")
    manifest_path = target.with_name(target.stem + ".manifest.json")
    if manifest_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing provenance manifest: {manifest_path}")
    expected_epsg = 25800 + int(((bounds.west + bounds.east) / 2 + 180) // 6) + 1
    if epsg != expected_epsg:
        raise ValueError(
            f"EPSG:{epsg} does not match the AOI centre's UTM zone (EPSG:{expected_epsg})."
        )

    bbox = _projected_bbox(bounds, epsg)
    width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    if width <= 0 or height <= 0 or width * height > MAX_AREA_M2:
        raise ValueError("Catastro WFS AOI exceeds the 4 km² service limit after projection.")

    typename, label = THEME_TYPENAMES[theme]
    endpoint = WFS_ENDPOINTS[theme]
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typenames": typename,
        "count": str(MAX_FEATURES),
        "srsname": f"EPSG::{epsg}",
        "bbox": ",".join(f"{value:.3f}" for value in bbox),
    }
    request_url = endpoint + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(request_url, headers={
        "User-Agent": "EarthDetail/0.4 (bounded public INSPIRE download)",
        "Accept": "application/gml+xml,application/xml,text/xml",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Catastro WFS returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not download Catastro WFS data: {exc}") from exc
    if len(payload) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Catastro WFS response exceeded the 100 MiB safety limit.")
    # Parse only UTF-8 XML. Checking raw bytes alone is insufficient because
    # UTF-16/UTF-32 encodings can hide DTD declarations from an ASCII byte scan.
    try:
        xml_text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RuntimeError("Catastro WFS XML must use UTF-8 encoding.") from exc
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml_text, flags=re.IGNORECASE):
        raise RuntimeError("Catastro WFS response contains a prohibited DTD/entity declaration.")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise RuntimeError("Catastro WFS returned invalid GML/XML.") from exc
    if _local_name(root.tag) not in {"FeatureCollection", "FeatureCollectionType"}:
        message = next((e.text.strip() for e in root.iter()
            if _local_name(e.tag) in {"ExceptionText", "ServiceException"} and e.text and e.text.strip()), "")
        raise RuntimeError("Catastro WFS did not return a GML FeatureCollection" + (f": {message}" if message else "."))
    feature_count = sum(
        1 for element in root.iter()
        if _local_name(element.tag) in {"member", "featureMember"}
    )
    if feature_count > MAX_FEATURES:
        raise RuntimeError(f"Catastro WFS returned more than {MAX_FEATURES} features.")
    if feature_count == 0:
        raise RuntimeError("Catastro WFS returned no feature members for this area.")

    target.parent.mkdir(parents=True, exist_ok=True)
    # Use a unique, exclusively-created temporary file in the destination
    # directory. A predictable name plus exists()/write_bytes() would leave a
    # symlink/TOCTOU window and could collide with another acquisition.
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".download", dir=target.parent
    )
    temporary = Path(temporary_name)
    created_target = False
    try:
        with os.fdopen(fd, "wb") as temporary_file:
            temporary_file.write(payload)
        # Exclusive creation closes the check-then-replace race: if another
        # process creates the destination after the initial exists() check,
        # never replace or truncate that concurrent file.
        with target.open("xb") as output:
            created_target = True
            with temporary.open("rb") as source_file:
                shutil.copyfileobj(source_file, output)
    except Exception:
        if created_target:
            target.unlink(missing_ok=True)
        temporary.unlink(missing_ok=True)
        raise
    temporary.unlink(missing_ok=True)

    digest = sha256_file(target)
    manifest = DatasetManifest(
        dataset_id=f"catastro-{zone_id}-{label}-{date.today().isoformat()}",
        provider="Dirección General del Catastro (España)",
        product=f"INSPIRE {theme} WFS BBOX extract",
        source_url=request_url,
        licence=LICENSE,
        attribution="© Dirección General del Catastro, España",
        acquired_on=date.today(),
        zone_id=zone_id,
        source_crs=f"EPSG:{epsg}",
        coverage=(
            "Original WGS84 bounds west,south,east,north: "
            + ",".join(str(v) for v in (bounds.west, bounds.south, bounds.east, bounds.north))
            + "; projected BBOX: " + ",".join(f"{v:.3f}" for v in bbox)
        ),
        sha256=digest,
        processing=(
            "WFS 2.0.0 GetFeature request using BBOX filtering",
            f"Feature type: {typename}",
            f"Requested output CRS: EPSG:{epsg}",
            f"Requested feature cap: {MAX_FEATURES}",
            "Raw GML response preserved without geometry conversion or simplification",
            "The service may return fewer features if its data coverage is incomplete",
        ),
    )
    try:
        write_manifest(manifest, manifest_path)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target, manifest_path, feature_count, digest
