import L from "leaflet";
import type { Wgs84Bounds, WorkspaceLayer } from "../core/types";

export function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]!);
}

function buildFeaturePopupHtml(feature: GeoJSON.Feature, layer: WorkspaceLayer): string {
  const props = feature.properties ?? {};
  const title = String(props.label ?? props.name ?? props.class ?? props.building ?? feature.id ?? "Entidad");
  const entries = Object.entries(props)
    .filter(([k]) => !k.startsWith("_"))
    .slice(0, 6)
    .map(([k, v]) => `<div><span class="popup-key">${escapeHtml(k)}:</span> ${escapeHtml(String(v))}</div>`)
    .join("");
  const shaShort = layer.provenance.sha256 ? layer.provenance.sha256.slice(0, 12) + "…" : "N/A";
  const precision = layer.provenance.quality.positionalAccuracy ?? layer.provenance.quality.spatialResolution ?? "No verificada";
  return [
    `<div class="popup-card">`,
    `<strong>${escapeHtml(title)}</strong>`,
    `<div class="popup-meta">${escapeHtml(layer.name)} · ${escapeHtml(layer.provenance.evidenceClass)}</div>`,
    entries,
    `<div class="popup-prov">Fuente: ${escapeHtml(layer.provenance.provider)}<br/>Licencia: ${escapeHtml(layer.provenance.licence)}<br/>Precisión: ${escapeHtml(precision)}<br/>SHA-256: <code>${escapeHtml(shaShort)}</code></div>`,
    `</div>`
  ].join("");
}

export class MapWorkspace {
  readonly map: L.Map;
  private readonly renderedLayers = new Map<string, L.Layer>();
  private aoiRectangle: L.Rectangle | null = null;
  private comparisonOverlay: L.LayerGroup | null = null;

  constructor(containerId: string, initialCenter: [number, number] = [40.29745, -6.30005], initialZoom = 16) {
    this.map = L.map(containerId, { zoomControl: true, preferCanvas: true }).setView(initialCenter, initialZoom);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(this.map);
  }

  setActiveZoneBounds(bounds: Wgs84Bounds | null, zoneLabel = "Zona activa"): void {
    this.aoiRectangle?.remove();
    this.aoiRectangle = null;
    if (!bounds) return;
    const [west, south, east, north] = bounds;
    this.aoiRectangle = L.rectangle([[south, west], [north, east]], {
      color: "#f2c14e",
      weight: 2,
      dashArray: "6 4",
      fill: false,
      interactive: false
    }).addTo(this.map);
    this.aoiRectangle.bindTooltip(escapeHtml(zoneLabel), { sticky: true });
  }

  fitBounds(bounds: Wgs84Bounds): void {
    const [west, south, east, north] = bounds;
    this.map.fitBounds([[south, west], [north, east]], { padding: [24, 24] });
  }

  syncLayers(layers: WorkspaceLayer[]): void {
    const keepIds = new Set(layers.map(l => l.id));
    for (const [id, leafletLayer] of this.renderedLayers.entries()) {
      if (!keepIds.has(id)) {
        leafletLayer.remove();
        this.renderedLayers.delete(id);
      }
    }

    const ordered = [...layers].sort((a, b) => b.order - a.order);
    for (const layer of ordered) {
      const previous = this.renderedLayers.get(layer.id);
      previous?.remove();
      this.renderedLayers.delete(layer.id);
      if (!layer.visible) continue;

      if (layer.wmsConfig) {
        const wms = L.tileLayer.wms(layer.wmsConfig.endpoint, {
          layers: layer.wmsConfig.layers,
          format: layer.wmsConfig.format,
          transparent: layer.wmsConfig.transparent,
          version: layer.wmsConfig.version,
          opacity: layer.opacity,
          attribution: layer.wmsConfig.attribution
        });
        wms.addTo(this.map);
        this.renderedLayers.set(layer.id, wms);
      } else if (layer.data) {
        const color = layer.color;
        const opacity = Math.max(0.05, Math.min(1, layer.opacity));
        const vector = L.geoJSON(layer.data, {
          style: {
            color,
            weight: 2,
            opacity,
            fillColor: color,
            fillOpacity: Math.min(0.45, opacity * 0.35)
          },
          pointToLayer: (_feature, latlng) => L.circleMarker(latlng, {
            radius: 6,
            color,
            opacity,
            fillColor: color,
            fillOpacity: Math.min(0.9, opacity * 0.85)
          }),
          onEachFeature: (feature, target) => {
            target.bindPopup(buildFeaturePopupHtml(feature, layer), { maxWidth: 320 });
          }
        });
        vector.addTo(this.map);
        this.renderedLayers.set(layer.id, vector);
      }
    }
  }

  zoomToLayer(layerId: string): boolean {
    const rendered = this.renderedLayers.get(layerId);
    if (!rendered || !("getBounds" in rendered) || typeof (rendered as L.GeoJSON).getBounds !== "function") {
      return false;
    }
    const bounds = (rendered as L.GeoJSON).getBounds();
    if (!bounds.isValid()) return false;
    this.map.fitBounds(bounds.pad(0.15));
    return true;
  }

  setComparisonOverlay(
    sourceOnly: GeoJSON.FeatureCollection,
    targetOnly: GeoJSON.FeatureCollection,
    matched: GeoJSON.FeatureCollection,
    ambiguous: GeoJSON.FeatureCollection
  ): void {
    this.clearComparisonOverlay();
    const group = L.layerGroup();
    const addSub = (fc: GeoJSON.FeatureCollection, color: string, fillOpacity: number, tag: string) => {
      L.geoJSON(fc, {
        style: { color, weight: 2.2, fillColor: color, fillOpacity },
        pointToLayer: (_feature, latlng) => L.circleMarker(latlng, {
          radius: 6, color, fillColor: color, fillOpacity: Math.min(1, fillOpacity + 0.45)
        }),
        onEachFeature: (feature, target) => {
          const id = String(feature.id ?? feature.properties?.label ?? feature.properties?.name ?? "Entidad");
          target.bindPopup(`<strong>${escapeHtml(tag)}</strong><br/>${escapeHtml(id)}`);
        }
      }).addTo(group);
    };
    addSub(matched, "#55d6a0", 0.14, "Coincidencia");
    addSub(sourceOnly, "#f08a72", 0.32, "Solo capa A");
    addSub(targetOnly, "#70a9ff", 0.32, "Solo capa B");
    addSub(ambiguous, "#f2c14e", 0.4, "Coincidencia ambigua (revisar)");
    group.addTo(this.map);
    this.comparisonOverlay = group;
  }

  clearComparisonOverlay(): void {
    this.comparisonOverlay?.remove();
    this.comparisonOverlay = null;
  }
}
