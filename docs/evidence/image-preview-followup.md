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


## Final develop integration

The existing theme entry point, module and root dependency recipe are preserved
byte-for-byte against develop9f0a6c1. Preview is a separate application package
under preview/, invoked with dub build --root=preview. Released imagery0.5.0
requires color0.4.0 decoder APIs absent from current color develop; the existing
theme needs newer gamut APIs absent from released color0.4.0. DUB path selections
also span configurations, so a separate package/lockfile is necessary. A single
combined executable/GUI remains future integration work.

Final preview sources pass seven cells with prepared imageio head b9b9229:
six candidate runs over DMD2.111.0/DMD2.113.0/LDC1.43.0 in debug and checked
optimization, plus the expected released0.1.1 RGB failure control. Each candidate
checks340 oracle pixels,16 rejected inputs,five cancellation checkpoints,
whole/ROI identity and enabled assertions. All current module/test hashes match
the retained report. Unique compiler/path-derived log names avoid the earlier
wrapper-label collision; older collision logs are not final receipts.

An isolated workspace layout additionally builds the actual root theme and
preview package recipes with DMD2.113.0/LDC1.43.0: all eight stages pass, including
both no-argument theme executions. That root discovery smoke is not substantive
unit coverage. Its color snapshot is exactly195cc41. Raw command logs and recipe/
module hashes are retained under develop-integration/. Failed earlier combined
API/configuration attempts remain local diagnostics and are not acceptance.

The author replay of all26 retained independent cases passes against the final
preview executable. The reusable replay checker now hashes actual package
sources/executable and fails on any expected-exit mismatch; the original partial
reader files/results remain unchanged. No new independent final review is
implied by that author replay. Hosted checks evaluate the committed source next.

Imageio0.1.2 remains prepared and unmerged by the maintainer's explicit decision.
This preview contribution is reviewable; it does not complete the released
Dependency or deployed viewport/cache acceptance of imagery#145, nor manual
multi-tool scene acceptance#187. No release or publication is performed.


## Independent F1 and correction

The final independent review of a11e795 found one P2: a valid embedded3x2
SubIFD overview with zero NextIFD crossed the declared separate-file profile.
It reproduced with GDAL confirmation; no wrong-pixel or memory-safety effect
was shown. Original report,48 additional bounded invocations and26-case replay
are retained under final-independent-review/. Other recorded malformed-tag and
filesystem observations keep their explicitly limited status.

Imageio source9ba87c56fee4e2a0a16e4a205dea520e9c000032 now exposes raw SubIFD
presence and first declared count for classic/BigTIFF, independently of zero
count or malformed type. It performs no child traversal. The application rejects
that presence, and an older provider lacking the fact cannot publish an
otherwise successful frame. Decoder policy stays in imageio; no application
TIFF parser or new trust boundary was introduced.

The corrected application passes all seven preview cells with exact9ba87c56.
Each candidate additionally passes five permanent F1 controls: absent-tag
positive, valid real overview, self-link, present-zero-count and independent
NextIFD-only negative. The real fixture and differential controls are retained
under tests/fixtures/subifd; old a11e795 fails the real-overview assertion.
All26 earlier independent cases pass again in an author replay. Current source/
runner identities match the retained subifd-correction/report.json; earlier
standalone/integration reports remain historical. Final independent closure
and hosted acceptance are evaluated on the resulting committed head.
