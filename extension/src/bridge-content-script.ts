import { BRIDGE_CHANNEL, BRIDGE_PROTOCOL_VERSION, isAllowedEarthDetailOrigin, isValidTransferMessage } from "./protocol";
import type { ChromeGlobalLike, RuntimeRequest, RuntimeResponse } from "./types";

declare const chrome: ChromeGlobalLike;

window.addEventListener("message", event => {
  if (event.source !== window) return;
  if (!isAllowedEarthDetailOrigin(event.origin)) return;
  if (!isValidTransferMessage(event.data)) return;

  const request: RuntimeRequest = {
    kind: "STORE_PROPOSAL_BATCH",
    origin: event.origin,
    message: event.data
  };

  chrome.runtime.sendMessage(request, (response: RuntimeResponse) => {
    window.postMessage(
      {
        channel: BRIDGE_CHANNEL,
        version: BRIDGE_PROTOCOL_VERSION,
        type: "TRANSFER_ACK",
        ok: Boolean(response?.ok),
        approvedCount: response?.batch?.approvedCount ?? 0,
        error: response?.error
      },
      window.location.origin
    );
  });
});
