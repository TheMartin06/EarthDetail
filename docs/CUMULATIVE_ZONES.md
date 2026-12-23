# Cumulative geographic zones

## Core rule

A selected area is a unit of work, not a separate world and not a replacement
for previously completed work. EarthDetail keeps a project-wide registry of
zones and their processing state. Adding or updating one zone must preserve
all other zone records.

## Zone states

- planned: area defined, no source acquisition confirmed.
- acquired: one or more source datasets acquired and recorded.
- analysed: analysis has produced findings.
- reviewed: findings have passed human review.
- exported: an approved export has been produced.

These states describe EarthDetail's workflow only. They do not mean that
OpenStreetMap has been changed or that BeamNG.Earth has loaded the export.

## Overlapping areas

The registry tracks bounds and progress; it is not yet a geometric conflation
engine. Future ingestion and export stages must detect intersecting or adjacent
zones, compare features at zone boundaries, use stable source identifiers where
available, avoid duplicate output features and preserve provenance.

A candidate that disagrees with OSM is a review finding, not an instruction to
replace the OSM feature. Existing mapped content remains the baseline unless a
human explicitly approves a correction in a separately controlled workflow.

## OSM and BeamNG separation

EarthDetail's local registry and derived datasets do not write to OSM. Any OSM
contribution must remain a separate, human-reviewed process and follow the
community's import/editing requirements. BeamNG-targeted details that are not
appropriate for OSM remain in EarthDetail's own data layer.

BeamNG.Earth integration is also separate: an export is not considered installed
or visible in the simulator until a compatible integration path is implemented
and tested.

## Current implementation

The earthdetail.zones.ZoneRegistry module stores zone records in a versioned
JSON file. It supports safe atomic writes, validation and upserting one zone
without discarding the others. It is an initial progress registry, not yet a
spatial database, map UI or automatic feature-merging system.
