import { parseMapHashFragment, replaceMapHashFragment, type EditorHostAdapter } from "./host-adapter";
import type { ViewportCoordinates } from "../types";

export const osmIdAdapter: EditorHostAdapter = {
  id: "osm-id",
  displayName: "OpenStreetMap / iD",
  readOnly: true,

  matchesUrl(url: URL): boolean {
    return url.protocol === "https:" && url.hostname === "www.openstreetmap.org";
  },

  parseViewport(url: URL): ViewportCoordinates | null {
    return parseMapHashFragment(url.hash);
  },

  buildCenterHash(currentUrl: URL, lat: number, lon: number, zoom = 19): string {
    return replaceMapHashFragment(currentUrl.hash, lat, lon, zoom);
  }
};
