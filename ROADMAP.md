# Dunia Roadmap

## Current state

Dunia is newly admitted as the OpenStreetMap editor application/integration
repository.

The first milestone is consumer validation rather than GUI construction.

## M0 — Repository admission

Goals:

- establish the application boundary;
- adopt the workspace engineering contract;
- keep reusable library responsibilities outside Dunia;
- establish the normal branch workflow.

Status: **complete**.

## M1 — First real theme/style consumer

Validate one editor selection/accent semantic family against the public
`color-d` API.

Required evidence:

- light, dark and high-contrast built-in variants;
- normal, hover, pressed and disabled states;
- OKLCH derivation and explicit Ray Trace gamut mapping;
- encoded-sRGB output tokens;
- WCAG contrast and perceptual-separation validation;
- CTFE construction for built-in themes;
- the same construction function at runtime for a user accent;
- at least one rejected insufficient-contrast fixture;
- at least one out-of-gamut seed that is explicitly mapped;
- runtime selection among precomputed candidates for different backgrounds;
- DMD and LDC consumer builds;
- compile-time/runtime agreement within underlying numerical contracts;
- API-friction findings recorded back to `color-d`.

This milestone does not select a GUI toolkit or renderer.

Status: **complete**.

Evidence: `docs/research/color-d-theme-consumer.md`.
## Bounded image-preview application contribution — imagery #145/#146

The initial bounded consumer was built on master `69d1b35` and is now integrated
with develop as a separate preview package. The default theme
consumer remains intact. Its development color API is incompatible with the
released imagery/color generation, so combined-executable integration remains
future work rather than a falsely passing dependency override.

Implemented: a Linux CLI manifest -> overview/ROI -> independent native owners
-> masked RGB statistics -> explicit aligned NIR/red spectral response ->
brightness/contrast/gamma -> owned JSON export pipeline. The application owns
serial coarse/fine publication, progress and deterministic cancellation.

Qualification and remaining acceptance are recorded in
[docs/evidence/image-preview.md](docs/evidence/image-preview.md).
The RGB case requires the privately qualified imageio 0.1.2 candidate; the
released 0.1.1 failure remains a blocker. No GUI is selected or deployed.

Remaining: qualify the released decoder correction; integrate and validate
metadata/owners in a real Dunia viewport/cache; obtain the source/grid/revision
bound, manually reviewed multi-tool scenes required by imagery #187. Synthetic
TIFFs are numerical/application evidence, not human scene review.
