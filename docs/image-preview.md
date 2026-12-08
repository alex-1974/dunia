# CLI image preview

`dunia-preview <preview.json>` is a concrete Linux application integration slice for
[imagery #146](https://github.com/alex-1974/imagery-d/issues/146), contributing
the descriptor/ownership side of
[#145](https://github.com/alex-1974/imagery-d/issues/145).
It has no GUI or deployed editor viewport. The CLI writes progress checkpoints
to stderr and a final receipt to stdout. Exit 0 means a complete or explicitly
cancelled run; inspect `status`. Validation/decoder failures exit 1; usage exits 2.

Generate the independent example data with:

```sh
python3 tests/qualify.py --fixtures-only
dub build --root=preview --cache=local --compiler=dmd
./preview/dunia-preview .qualification/fixtures/preview.json
```

With imageio 0.1.1 this example deliberately fails at the RGB decoder boundary.
Use the private candidate qualification procedure in [the tests guide](../tests/README.md)
to exercise the completed pipeline. Do not change the tracked dependency to a
local path or register the candidate globally.

## Manifest and interpretation

The generator retains a complete `dunia-preview-1` example at
`.qualification/fixtures/preview.json`. File paths and `output_directory` are
relative to the manifest. Required facts are explicit:

| Field | Accepted meaning |
| --- | --- |
| `source`, `revision` | Nonempty product/validity identity; caller must change revision when samples, masks or interpretation change |
| `roles` | Exactly `["red","green","blue","nearInfrared"]` |
| `rgb_unit`, `nir_unit` | Both `unit-reflectance` |
| `sample_encoding` | `u8-divided-by-255`: a caller-declared quantization of reflectance |
| `presentation` | `numeric-channels`; no transfer or colour-management claim |
| `alpha` | `absent`; alpha-bearing inputs need another qualified adapter |
| `nodata` | `external-binary-mask`; 0 invalid, 255 valid, applied to all four bands |
| `crs`, `spatial_unit`, `pixel_interpretation` | Explicit CRS identifier, `m`, `PixelIsArea`; no CRS lookup or conversion |
| `levels` | 1–8 entries ordered finest to coarsest over the same declared extent |
| Each level | `width`, `height`, `rgb`, `nir`, `mask`, grid/revision identities and pixel-corner `affine` |
| Alignment | `nir_grid` and `mask_grid` equal `grid`; their revisions equal level `revision` |
| `roi` | `[x,y,width,height]` in the finest grid |
| `coarse_target` | Whole-image sample target, not ROI output size |
| `brightness`, `contrast`, `gamma` | Explicit finite parameters; gamma in (0,16] |
| `cancel_at` | Optional deterministic fine-stage cancellation checkpoint |

This schema is a bounded application input format, not a general image catalog
or a replacement library trust model. The producer is responsible for truthful
band calibration, alignment and provenance. Byte values alone cannot establish
reflectance. Ordinary photographic sRGB data must not be relabelled as
reflectance. There is no implicit RGB/NIR or channel-to-alpha interpretation.

Supported levels are separate, uncompressed strip TIFF files, chunky u8 RGB
(photometric 2, exactly three samples) and grayscale NIR/mask (photometric 1,
one sample). TIFF level dimensions must match the manifest. Embedded GeoTIFF
spatial or GDAL NoData tags are rejected in this profile rather than overwritten.
Both linked NextIFDs and any SubIFDs tag (including zero-count or malformed
presence) are rejected using provider metadata; the application does not parse
a second TIFF directory itself. A provider without that presence fact cannot
publish a successful frame. Only north-up nonsingular metre affines are admitted; all levels must share the
same pixel-corner extent. Files with embedded overviews, alpha, tiled/compressed
data, u16/float input, rotation or other units are outside this slice.

## Pipeline and publication

1. `trySelectOverviewLevel` validates the pyramid and chooses the coarse level.
   The application maps the finest ROI outward with integer floor/ceiling;
   all products are bounded by the validated dimensions.
2. `planRegion` validates layout and budgets before `openTiffRegion` reads the
   selected ROI. `materializeUbyte` independently owns the native pixels with
   the decoder's validated stride facts. Decoder bytes are poisoned before
   the handoff returns; subsequent pixel references still pass.
3. `tryRgbHistogram256` calculates mask-aware min/max/mean and counts in stored
   u8 units. Invalid numeric values are excluded, not confused with valid zero.
4. Synchronous `Source` adapters borrow retained native owners and normalize
   declared reflectance by 255. `spectralRegions` validates common units,
   roles, level, grid and spatial facts for `(NIR-red)/(NIR+red)`. Invalid pixels
   and zero denominators produce invalid results, exported as JSON null.
5. `tryBrightnessContrastOwned` applies the explicit RGB selection and binary
   validity; `tryLevelsOwned` applies gamma. Both return independent float32
   owners. Invalid pixel numbers remain present with validity zero. The mask
   controls edit coverage; it is not alpha. Consumers must honor validity.
6. Only a completed candidate replaces `PreviewSession.current`. A retained
   copy of coarse is compared before/after fine processing. Owners are also
   detached from session state before export. Completed coarse/current records
   are exported as portable JSON with planar row-major RGB float32 values,
   validity and spectral response. No renderer-ready colour-space claim follows.

Checkpoints are `before-read`, `after-read`, `after-statistics`,
`after-presentation`, `before-publish`, then `published`, prefixed by `coarse-`
or `fine-`. Cancellation is admitted at the five fine checkpoints. It discards
the local fine candidate while preserving completed coarse and old owners.
There are no worker threads, background scheduler, mid-decoder interrupts or
library cancellation claims. The stderr events are immediate; file export occurs
after the serial run returns. Each JSON file uses a same-directory temporary
file and rename; the three files together are not a transactional bundle.
Exceptions exit without exporting a new bundle. Existing completed files are
not cleared at the start; use separate output directories for separate runs.

## Metadata and resource contract

Each frame carries source/revision, level/grid/revision, input paths, band
roles/units/encoding, validity provenance, CRS, translated ROI pixel-corner
affine, extent, first pixel center and GSD. All spatial facts come from the
explicit manifest. The test ROI `(3,1,9,7)` produces affine
`[500006,2,0,5199998,0,-2]`, extent
`[500006,5199984,500024,5199998]` and first center `[500007,5199997]`.
This is not a GeoTIFF decoder metadata qualification or CRS transformation.

Application bounds: 64 KiB manifest, 2 MiB per TIFF, 262144 source pixels per
level, dimensions <=4096, 16384 pixels per requested ROI, eight levels, and
196608 bytes per three-channel float result. Native RGB/NIR/mask owners need
at most 81920 bytes per frame. Spectral output is at most
`16384 * SpectralValue.sizeof`; its worker tiles have edge 32. Two completed
frames, the candidate, intermediate float raster, parser/storage overhead and
JSON serialization also consume memory. The payload budget is not a peak RSS
claim. Each input read operation is limited to 8192 source calls/32 MiB
cumulative requested bytes. Overflow-safe validation precedes application
products and ROI arithmetic.

The Linux executable establishes 768 MiB address-space and 30 CPU-second hard
limits before parsing. These contain upstream parser allocations/loops that
the public decoder API does not expose as a scratch/metadata budget. Failure
to establish limits fails the invocation. No bounded peak allocator, OOM
recovery, hostile-input parser proof or performance claim is made. The
qualification runner applies a 40-second wall timeout per invocation.

The consumer introduces no `@trusted` code, malloc, pointer-based pixel import,
generic image algorithms or new imagery APIs. Library ownership Results are
kept in named locals; no application composite-Result projection is needed.
Scalar callbacks retain a provider object with lease fields and borrow only
within a call. No borrowed view is retained across decoder/session lifetime.
