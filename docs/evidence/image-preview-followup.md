# Consumer follow-up and integration boundaries

The original independent reader was interrupted by a usage limit before a
final narrative review. Its retained frozen source/commands and 26 executed
cases are partial evidence, not independent final approval. Three discrepancies
were recorded: signed NIR was accepted by the older imageio candidate; a valid
translated ROI origin was rechecked against an input-origin bound; linked IFDs
were accepted despite the documented one-IFD profile.

The corrected imageio provider rejects signed SampleFormat. The application
now translates the already validated typed grid without reapplying a manifest
origin cap, and explicitly rejects nonzero next-IFD links. An author replay of
all 26 independent cases after those corrections matches every expected exit
and the retained scalar/geometry/old-output assertions. The reader's original
results remain unchanged; this replay is labeled author-run.

The seven-cell author qualification was repeated with imageio source
caccd095f1d395b4495030fddddda609fbbde2d1: released0.1.1 still fails as expected,
all three compiler endpoints in debug/checked-optimized pass 340 oracle pixels,
16 rejected inputs, five cancellation checkpoints and enabled assertion probes.
The machine report records exact source/test hashes. Later application routing
integration into current develop receives a separate run; this report does not
silently transfer the older standalone result to the merged application.

The private qualification runner accepts an exact provider ref and an isolated
work root. It refuses to reuse a vendor snapshot with a missing/mismatched
commit marker, and generates correct relative source paths for nested work
roots. Its first two attempted nested-root runs exposed harness path/DUB
limitations; those are not counted as provider or application passes.

The repository already has a theme consumer on develop. Image preview is being
added alongside that existing no-argument flow, preserving its dependencies
and behavior. The decoder remains an unreleased candidate by the maintainer's
explicit decision. No GUI deployment, embedded GeoTIFF interpretation, viewport
cache acceptance or manual multi-tool scene review is claimed.
