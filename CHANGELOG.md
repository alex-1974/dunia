# Changelog

All notable changes to Dunia will be documented in this file.

## Unreleased

- Reject embedded SubIFD overviews using explicit provider presence metadata,
  including zero-count tags; retain independent real-overview/NextIFD controls.

- Preserve the default theme consumer; add the bounded Linux image preview as
  a separate DUB package because current theme/imagery color API
  generations are incompatible. Decoder candidate remains unpublished.

### Added

- Initial application repository scaffold.

- Add a bounded Linux CLI preview integration with explicit RGB/NIR/validity
  manifest, overview/ROI, independent native owners, masked statistics,
  spectral response, brightness/contrast/gamma and owned JSON export.
- Preserve completed coarse publication during serial fine-stage cancellation.
- Retain independent TIFF/pixel/metadata and compiler qualification evidence.
  Released imageio 0.1.1 still blocks this RGB regression; candidate evidence
  does not establish a deployed GUI or close imagery #145/#146/#187.
