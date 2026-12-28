import { parseMapHashFragment, replaceMapHashFragment, type EditorHostAdapter } from "./host-adapter";
import type { ViewportCoordinates } from "../types";

export const rapidAdapter: EditorHostAdapter = {
  id: "rapid",
  displayName: "Rapid Editor",
  readOnly: true,

  matchesUrl(url: URL): boolean {
    return url.protocol === "https:" && (url.hostname === "rapideditor.org" || url.hostname === "www.rapideditor.org");
  },

  parseViewport(url: URL): ViewportCoordinates | null {
    return parseMapHashFragment(url.hash);
  },

  buildCenterHash(currentUrl: URL, lat: number, lon: number, zoom = 19): string {
    return replaceMapHashFragment(currentUrl.hash, lat, lon, zoom);
  }
};

export function detectEditorHost(urlString: string, adapters: EditorHostAdapter[] = []): EditorHostAdapter | null {
  try {
    const parsed = new URL(urlString);
    return adapters.find(adapter => adapter.matchesUrl(parsed)) ?? null;
  } catch {
    return null;
  }
}
