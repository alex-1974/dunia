# Dunia

Dunia is the working-title OpenStreetMap editor application for D.

The repository is the application and integration layer of the
`d-geospatial-workspace`. Reusable domain functionality remains in independent
libraries; Dunia owns editor policy, interaction, GUI/renderer integration and
cross-library orchestration.

## Current status

This branch contains a bounded, executable **CLI image-preview consumer**.
It reads an explicit manifest, selects an overview, reads an ROI, independently
owns native RGB/NIR/validity samples, computes masked statistics and a spectral
response, applies brightness/contrast/gamma, and exports completed coarse/fine
results. The application orchestrates serial progress and cancellation.

There is **no deployed GUI, renderer or viewport/cache integration** here.
The master baseline had an empty `source/app.d`; existing theme work on other
branches and all original Dunia/Dunia Vision trees are outside this change.

See [the preview guide](docs/image-preview.md),
[qualification evidence](docs/evidence/image-preview.md), and
[the executable tests](tests/README.md).

## Dependency policy

The preview uses public imagery-d 0.5.0, imageio-d, raster-d and transport-d APIs.
The tracked recipe uses version requirements only; it has no local path override.
The independently generated RGB TIFF regression fails with released imageio-d
0.1.1. Qualification uses a private snapshot of the unreleased 0.1.2 candidate;
this is not released-decoder acceptance or closure of imagery #145.

Linux build: `dub build --cache=local --compiler=dmd`.
Run: `./dunia /absolute/path/to/preview.json`.
Input limits and supported TIFF/manifest profiles are documented in the guide.

## Workspace

When checked out inside `d-geospatial-workspace`, canonical shared engineering
documents are exposed through the ignored `.workspace/` directory. See
`AGENTS.md`.
