# Image-preview executable qualification

Run from the root of this fresh consumer clone. Python uses only its standard
library; no image library is needed to generate or reference the TIFF pixels.

```sh
dub fetch imagery-d@0.5.0 --cache=local
python3 tests/qualify.py --fixtures-only
python3 tests/qualify.py \
  --candidate-repo /path/to/imageio-0.1.2-readiness \
  --dmd-floor /path/to/dmd-2.111.0/linux/bin64/dmd \
  --dmd-current /path/to/dmd-2.113.0/linux/bin64/dmd \
  --ldc /path/to/ldc-1.43.0/bin/ldc2
```

Cached exact release sources are reused when available. On a fresh machine,
DUB fetches the exact selections into each private consumer cache.
The script copies cached release sources into private per-consumer caches;
qualification builds occur inside this tree. `dub describe` verifies resolved
versions and registry-cache paths. There is no `dub add-local`, sibling edit,
DDox run or tracked recipe override.

The candidate is exported with `git archive` at exact commit
`9ba87c56fee4e2a0a16e4a205dea520e9c000032`, irrespective of its working tree.
Only ignored `.qualification/candidate/dub.json` and its selections override
imageio with that private snapshot. Imagery remains the registry 0.5.0 artifact.
Choose a fresh `--work-root .qualification/replay-name` for a new snapshot; mismatched existing snapshots are rejected.
The preview package retains ordinary version requirements.
The default theme application retains its existing development color path;
its incompatible API generation is built separately, not silently substituted.

The seven build/run cells are one released-0.1.1 DMD 2.113 debug baseline
(expected RGB failure) and six candidate cells: DMD 2.111.0, DMD 2.113.0 and
LDC 1.43.0, each debug and `checked-optimized`. The optimized build requests
`optimize`, `inline`, `debugInfo`; it does not request release-mode assertion
removal. Every candidate cell executes an assertion canary. These are actual
application executable builds, not provider-unittest runs.

Each candidate cell checks 340 oracle pixels (coarse ROI, fine ROI, finest
whole image), exact full-image/ROI equivalence, mask-aware statistics, metadata,
NIR/red validity including zero denominators, independent gamma-2 sqrt values,
five fine cancellation boundaries, old-owner preservation and 16 rejected inputs.
Decoder bytes are poisoned by the application before subsequent processing.
The test checks final exports after session publications are detached.

Generated TIFFs use independent stdlib `struct` encoding, a three-element
BitsPerSample array, multiple strips and a short last strip. NIR and masks
have the same explicitly declared grid/level/revision as RGB. Masks include
invalid nonzero RGB samples; valid zeros remain meaningful. No synthetic
calibration or fixture result is treated as a satellite scene or GUI review.

Detailed output, stdout/stderr build logs, fixture hashes, exports, dependency
paths and compiler versions live under ignored `.qualification/`. A compact
retained report is in [the evidence note](../docs/evidence/image-preview.md).

CI uses `--only-compiler "$DC"` for one released failure control plus debug and
checked-optimized candidate cells. Unique log names include the executable
name and a path digest, so versioned wrapper paths cannot overwrite one
another's logs. Every source module and entry point is hashed in the report.

The default theme build is checked by the existing application CI against its
explicit color-d development dependency. It is not counted as a preview pixel
oracle pass. A single executable linking both color API generations remains
outside this integration slice.

The final candidate also executes tests/review/subifd.py per debug/checked-optimized
cell. Five permanent controls enforce the separate-image-directory profile;
presence is independent of count0. Original independent F1 remains retained,
with source-bound author correction receipts and separate reviewer closure.
