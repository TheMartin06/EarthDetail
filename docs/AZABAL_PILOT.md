# Azabal pilot — data acquisition checklist

Pilot area: Azabal, Casar de Palomero, Cáceres, Extremadura, Spain. Approximate centre: 40.2975 N, -6.3000 W. These coordinates are a search centre only; define and record a proper boundary before analysis.

## Sources to assess (not yet downloaded)

- PNOA orthophoto: product, date, resolution, licence and coverage tile.
- PNOA LiDAR: verify exact LAZ tiles cover the pilot polygon; record point density and classification.
- BTN25 / BTN: relevant transport, hydrography and settlement layers.
- Catastro INSPIRE: buildings, parcels and addresses; verify terms for each product.
- SIGPAC: agricultural parcels and land-use attributes; verify access and licence.
- OSM: buildings, roads, tracks, paths, waterways, landuse and address tags.
- Overture: buildings, transportation, places and divisions; record release date and snapshot provenance.

## First comparisons

1. Missing or materially different building footprints.
2. Building height evidence from LiDAR and cadastral attributes.
3. Rural tracks and paths, connectivity and surface evidence.
4. Watercourses and drainage features.
5. Land-use / agricultural boundaries.
6. Road surface and width evidence.

## Acceptance criteria

- Every input has a provenance manifest and verified licence.
- All datasets use explicit CRS metadata and recorded transformations.
- No inferred feature is labelled ground truth.
- Findings trace back to source features and evidence.
- The first report is read-only and reproducible.
