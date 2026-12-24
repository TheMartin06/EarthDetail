# PNOA WMS background cache

The Map viewer can request an explicitly selected layer from the official IGN
PNOA WMS. This is a bounded display request, not a bulk orthophoto download or
a substitute for the full-resolution PNOA products.

After loading the background, use **Save PNOA image + georeference…** to store:

- the returned PNG image unchanged;
- a PGW world file mapping pixel centres to the requested WGS84 extent;
- a JSON provenance manifest with endpoint, advertised layer, extent,
  dimensions, attribution, terms reminder and SHA-256.

The three files are written together and existing files are never overwritten.
The PNG remains an image tile/cache, not a vector layer or a full source
orthophoto. The image is not resampled beyond the WMS server response and
contains only the requested extent and dimensions.

The current implementation uses the IGN PNOA maximum-current WMS endpoint.
The user selects a layer advertised by GetCapabilities; the app does not
hardcode a guessed layer identifier. The cache manifest records the current
service terms as requiring review rather than granting redistribution rights.
Check the applicable IGN/PNOA licence and attribution before sharing or
reusing cached imagery outside the application.

For source-grade orthophoto acquisition and long-term archival, a future
connector should discover official download products/tiles and preserve their
original files and licence metadata. WMS cache output is not presented as that
product.
