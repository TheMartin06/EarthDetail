# Source discovery model

EarthDetail represents a **specific product** separately from a broad source-family catalogue entry. A product record can carry its provider, data themes, access method and URL, licence and attribution, edition/update date, CRS, coverage, resolution/scale, estimated size and notes.

## Capability states

- `catalogue_only`: known from documentation/catalogue; no live service check has confirmed it.
- `discovered`: a live endpoint or product record was successfully inspected.
- `preview_available`: a bounded visual preview is available (for example WMS/WMTS).
- `download_available`: a separate dataset-download operation has been verified.
- `acquired`: a dataset has actually been saved locally.

These states are deliberately not interchangeable. In particular, WMS/WMTS GetMap returns a rendered image for display; it does not by itself establish that the underlying source dataset is downloadable.

Unknown licence, coverage, resolution, edition or size must remain explicitly unknown rather than being guessed. A public endpoint does not automatically grant redistribution rights.

The model is provider-neutral. Provider adapters should translate service-specific metadata into these records; desktop widgets should consume the records rather than parse provider responses themselves.
