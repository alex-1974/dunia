# Dunia

Dunia is the working-title OpenStreetMap editor application for D.

The repository is the application and integration layer of the
`d-geospatial-workspace`. Reusable domain functionality remains in independent
libraries; Dunia owns editor policy, interaction, GUI/renderer integration and
cross-library orchestration.

## Current status

The application is at its first consumer-validation slice.

The initial technical goal is deliberately narrow: validate `color-d` from a
real editor theme/style consumer before either the Dunia theme model or
`color-d` v0.1 is frozen.

No GUI toolkit, renderer architecture, OSM editing model, plugin system or
configuration format is selected by the initial scaffold.

## Dependency policy

Dependencies are admitted only when required by a concrete implementation
slice. The first slice uses `color-d` only.

## Workspace

When checked out inside `d-geospatial-workspace`, canonical shared engineering
documents are exposed through the ignored `.workspace/` directory. See
`AGENTS.md`.

## Bounded image-preview consumer

A separate Linux preview package exercises overview/ROI selection,
independently owned RGB/NIR/validity, masked statistics, spectral response,
brightness/contrast/gamma, serial progress/cancellation and JSON export.
Run `dub build --root=preview --cache=local` then
`./preview/dunia-preview /absolute/path/to/preview.json`.

The default application package preserves the existing theme consumer and its
explicit color-d development dependency. Preview uses the released imagery-d
0.5.0/color-d0.4.0 API generation. DUB path selections also span configurations, so preview has its own
package and lockfile. The two dependency generations are currently
incompatible in one executable; no unified GUI/viewport integration is claimed.
The RGB TIFF path requires the privately qualified imageio0.1.2 candidate;
released0.1.1 is retained as a failing decoder baseline. The maintainer has
explicitly deferred publication of that candidate.

See [the preview guide](docs/image-preview.md),
[qualification evidence](docs/evidence/image-preview-followup.md) and
[the executable tests](tests/README.md).
