# Dataset manifests

EarthDetail uses a sidecar JSON manifest to record where a dataset came from and how it was handled. A manifest is provenance metadata, not a licence determination or permission to redistribute/import the dataset.

## Required fields

- `dataset_id`: stable local identifier.
- `provider` and `product`: exact publisher and product/layer name.
- `licence`: exact licence label or `unknown`; never infer a licence from public accessibility.
- `acquired_on`: acquisition date in ISO `YYYY-MM-DD` format.
- `sha256`: lowercase SHA-256 digest of the exact source file.

Optional fields include source URL, attribution, source CRS, coverage description and ordered processing steps.

## Example

```json
{
  "dataset_id": "pnoa-azabal-ortho-example",
  "provider": "Instituto Geográfico Nacional",
  "product": "PNOA orthophoto (exact product identifier to be confirmed)",
  "source_url": null,
  "licence": "unknown",
  "attribution": null,
  "acquired_on": "2026-12-23",
  "source_crs": "unknown",
  "coverage": "Azabal pilot; exact tile coverage not yet verified",
  "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "processing": []
}
```

The example is illustrative and does not describe an acquired real dataset. Replace placeholder values before recording a real source.

## Integrity and handling

Use `earthdetail.manifest.sha256_file(path)` to hash large files in chunks. Keep raw source files unchanged. Derived outputs should receive their own manifest and list the processing steps. Store private or licensed source data locally; do not commit it to this repository. A checksum proves file identity, not authenticity, accuracy, ownership or licensing.

## Review gate

Before a dataset is used for an OSM-related proposal, separately verify the exact product terms, attribution, import suitability, local community process and source date. Keep game-only content and unsupported inferences in EarthDetail's private review/export layer.
