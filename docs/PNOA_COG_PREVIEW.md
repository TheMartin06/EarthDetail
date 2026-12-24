# Local PNOA GeoTIFF / COG preview

EarthDetail can display a local PNOA GeoTIFF or Cloud Optimized GeoTIFF as a
georeferenced map background.

## Use it

In the Map viewer, select **Open local PNOA COG…** and choose a local
`.tif` or `.tiff` file. The optional dependencies are:

```powershell
pip install -e ".[pnoa-raster,desktop]"
```

The preview is rendered in a worker thread. EarthDetail reads a decimated
raster (at most 1,600 pixels along the longest side by default), applies a
2nd–98th percentile visual stretch and transforms the raster bounds from its
declared CRS to WGS84. It then places the PNG preview behind the independent
vector layers.

## Safety and data integrity

- The source file is opened read-only and never rewritten.
- The raster must declare a CRS; EarthDetail does not guess georeferencing.
- The preview is bounded to 2 GiB source file size and 4.2 megapixels.
- The generated preview is held in memory; no extra copy of the raster is created.
- The visual stretch is only for display. It is not radiometric calibration,
  an analytical product, or suitable for measurement.
- The preview does not grant redistribution rights. Retain the original CNIG
  metadata and follow the product-specific attribution and licence terms.

## Current limitations

This is a first raster-display milestone. It does not yet provide:
- Interactive full-resolution COG window reads while zooming.
- Raster tile pyramids, caching or overviews management.
- Band selection, alpha/nodata controls or histogram settings.
- Pixel inspection, measurement or raster analysis.
- Automatic PNOA COG acquisition from a discovered MTN25 sheet.

The full-resolution COG remains the authoritative source. The map shows a
decimated visual preview only.
