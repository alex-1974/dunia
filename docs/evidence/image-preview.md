> Historical initial standalone qualification at the provider/source revisions below. Current develop integration is recorded in [the follow-up](image-preview-followup.md).

# Image-preview consumer qualification — 2026-12-08

Scope: the independent `dunia-image-pipeline` clone, branch
`codex/image-display-consumer`, clean master base `69d1b35`.
The baseline `source/app.d` was empty. This contribution is an executable Linux
CLI application slice; there is no deployed GUI, renderer or viewport/cache.
Nine ignored `.workspace/` files are hardlinks to the canonical workspace
documents. No canonical file or original Dunia/Dunia Vision source was edited.
Some canonical topology/status prose still describes imageio as research-only.
This task explicitly authorizes the actual released artifacts and the bounded
candidate qualification; that observed status discrepancy is recorded here
without changing canonical hardlinks or broadening the library boundaries.

## Released decoder check

The root version-only recipe builds against registry imagery-d 0.5.0 and
imageio-d 0.1.1. The actual RGB manifest invocation fails before publication:

```text
coarse-before-read
TIFF decode failed: unsupportedLayout
```

The released DMD 2.113 debug consumer baseline expects exit 1 and no export.
The root DMD 2.113 checked-optimized build also succeeds, and its manifest run
reproduces this same released failure. This failure is retained, not hidden by
a globally registered package or a tracked local dependency path.

## Candidate consumer checks

The only private provider override is imageio-d at
`526cdf850cbb5ab744e1a3bb857753543004837e`, exported into this consumer with
`git archive`. This was the unreleased 0.1.2 readiness candidate in
[imageio PR #27](https://github.com/alex-1974/imageio-d/pull/27) supplied for this
task. A `0.1.2` version in its private recipe is not a published-release claim.
Imagery is the fetched registry 0.5.0 artifact, not the development worktree.

| Compiler | Debug | Checked optimized |
| --- | --- | --- |
| DMD 2.111.0 floor | PASS | PASS |
| DMD 2.113.0 current | PASS | PASS |
| LDC 1.43.0 / DMD 2.113.0 / LLVM 22.1.8 | PASS | PASS |

Host: Ubuntu 26.10, Linux 6.17.0-22-generic, x86_64. DUB 1.40.0.
Each cell is `dub build --cache=local --compiler=<exact binary>
--build=<debug|checked-optimized> --force`, followed by the executable manifest
tests. Optimized configuration requests `optimize`, `inline`, `debugInfo`;
DMD maps these to `-O -inline -g`. No `releaseMode`, global fast-math, removed
bounds checks or disabled assertions are requested. Every candidate cell runs
an assertion canary; no dependency unittests or DDox are invoked.

The runner isolates both package-source copies and `DUB_HOME` compiler cache
inside ignored `.qualification/`. `dub describe` records every resolved
package version/path and rejects unexpected overrides. Resolved released
versions: imagery 0.5.0, raster 0.5.5, color 0.4.0, error 0.4.2, transport
0.2.1, compression 0.3.0, containers 0.3.1, mir-algorithm 3.22.5, mir-core
1.7.4 and silly 1.1.1. The released baseline also selects imageio 0.1.1.

Each candidate cell verifies:

- 340 independent oracle pixels: coarse ROI 30, fine ROI 63, whole image 247;
- exact finest whole-image versus odd-origin ROI presentation values;
- stored-byte masked RGB min/max/mean/counts, with invalid nonzero samples;
- explicit matching RGB/NIR role/unit/grid/revision and spatial metadata;
- valid numeric zero, invalid mask pixels, and invalid zero spectral denominator;
- independent gamma-2 sqrt oracle after float32 brightness/contrast staging;
- five fine cancellation checkpoints preserving the full coarse export;
- retained old coarse owner before/after fine work and export after detaching
  session publications;
- 16 rejected inputs: unit, alpha, role, grid, revision, ROI, overflow, source
  budget, gamma, contrast, level extent/order, ROI budget, missing role,
  nonbinary mask and file-size budget;
- enabled runtime assertions in optimized as well as debug executables.

Presentation maximum absolute error is 0 for all cells, tolerance `1e-7`
(approximately two float32 ULPs at normalized value 1, allowing arithmetic
rounding and JSON transport). Spectral maximum absolute error is
`2.220446049250313e-16`, tolerance `5e-16` against the independent integer-ratio
formula, accounting for input division by 255 before the library formula.
Masks, counts, extrema, ROI geometry and whole/ROI equality are exact; mean
tolerance is `1e-13` in stored-byte units. These are small synthetic numerical
gates, not broad real-scene accuracy or performance claims.

The independently written TIFFs use a three-entry BitsPerSample field,
multiple strips and a short final strip. Input dimensions are 19×13 and 10×7.
The finest ROI is `(3,1,9,7)`; its handoff is affine
`[500006,2,0,5199998,0,-2]`, extent
`[500006,5199984,500024,5199998]`, center `[500007,5199997]`.
Coarse outward rounding is independently checked. This geospatial descriptor
comes from the explicit manifest, not an embedded GeoTIFF interpretation.

Reproduce with [tests/README.md](../../tests/README.md).
The retained [machine summary](image-preview-summary.json) includes fixture
hashes, source/test hashes and cell metrics. Full logs, exact resolved paths,
TIFFs, manifests and JSON exports remain in `.qualification/` in this clone.

## Remaining issue acceptance

| Issue | Contribution here | Still unresolved |
| --- | --- | --- |
| [imagery #145](https://github.com/alex-1974/imagery-d/issues/145) | Application ROI descriptor with extent, CRS, affine/GSD, roles, units, provenance, explicit absent alpha/external validity; independent native owned handoff | Released imageio RGB correction and regression against that released dependency; actual deployed Dunia viewport/cache handoff. This manifest-only TIFF profile does not qualify embedded GeoTIFF metadata. Candidate PASS cannot close #145. |
| [imagery #146](https://github.com/alex-1974/imagery-d/issues/146) | One executable application request joins overview/ROI, native ownership, masked statistics, aligned RGB/NIR spectral response, brightness/contrast/gamma, independently owned export, progress and serial cancellation | Integrate this bounded, unpushed CLI contribution into the intended application and qualify the released decoder plus actual satellite/orthophoto products. GUI deployment and production viewport/cache behavior are unverified. No issue closure is asserted. |
| [imagery #187](https://github.com/alex-1974/imagery-d/issues/187) | No manual/tool-scene acceptance contribution claimed | Current source/grid/revision-bound manually reviewed path/shore/water/building geometry, shared actual tool use, false candidates, continuity/orientation, reuse and realistic scene runtime/memory remain outside this task; no completed reference set was supplied here. |

There is no new imagery scheduler, reusable pixel algorithm or public library
API in this tree. The existing public APIs were sufficient; no proposed
library adapter is needed for this bounded profile. Broader decoder formats,
colour-managed presentation and embedded-metadata integration remain separate
work. The [guide](../image-preview.md) states exact limits and failure behavior.

Only an unsigned local branch commit is requested. There is no push, PR, merge,
main/master modification, tag or release from this contribution.
