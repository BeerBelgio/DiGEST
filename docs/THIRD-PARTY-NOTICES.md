# Third-party dependencies — source distribution

Inventory checked 30 November 2026 against the exact versions in `requirements.txt` at DiGEST 0.6.0. This is a package-level upstream declaration inventory, not a complete binary SBOM or a substitute for the actual licenses. No third-party Python distributions, native libraries or Python environment are supplied by this source distribution. Users install the dependencies independently; their original terms apply. No DiGEST license restriction overrides rights under upstream licenses.

| Package | Version | Upstream declared license | Version-specific source |
|---|---|---|---|
| lxml | 6.1.1 | BSD-3-Clause | [PyPI](https://pypi.org/project/lxml/6.1.1/) |
| shapely | 2.1.2 | BSD-3-Clause | [PyPI](https://pypi.org/project/shapely/2.1.2/) |
| CairoSVG | 2.8.2 | LGPL-3.0-or-later | [PyPI](https://pypi.org/project/CairoSVG/2.8.2/) |
| Pillow | 12.3.0 | MIT-CMU | [PyPI](https://pypi.org/project/Pillow/12.3.0/) |
| fonttools | 4.63.0 | MIT | [PyPI](https://pypi.org/project/fonttools/4.63.0/) |
| brotli | 1.2.0 | MIT | [PyPI](https://pypi.org/project/brotli/1.2.0/) |
| numpy | 2.3.5 | BSD (declared) | [PyPI](https://pypi.org/project/numpy/2.3.5/) |
| cairocffi | 1.7.1 | BSD (declared) | [PyPI](https://pypi.org/project/cairocffi/1.7.1/) |
| cssselect2 | 0.9.0 | BSD (declared) | [PyPI](https://pypi.org/project/cssselect2/0.9.0/) |
| defusedxml | 0.7.1 | PSF (declared) | [PyPI](https://pypi.org/project/defusedxml/0.7.1/) |
| tinycss2 | 1.5.1 | BSD (declared) | [PyPI](https://pypi.org/project/tinycss2/1.5.1/) |
| cffi | 2.0.0 | MIT | [PyPI](https://pypi.org/project/cffi/2.0.0/) |
| pycparser | 3.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/pycparser/3.0/) |
| webencodings | 0.5.1 | BSD (declared) | [PyPI](https://pypi.org/project/webencodings/0.5.1/) |

## Native dependencies and boundaries

- Shapely uses GEOS ([upstream](https://libgeos.org/)), LGPL (Shapely 2.1.2 identifies LGPL 2.1). CairoSVG is LGPL-3.0-or-later; Cairo itself is offered under LGPL 2.1 or MPL 1.1 ([upstream](https://www.cairographics.org/)). The native Cairo/raster setup is not qualified on the M5.
- lxml depends on libxml2 and libxslt, MIT according to [lxml 6.1 documentation](https://lxml.de/6.1/). Python is covered by its [upstream license](https://docs.python.org/3.13/license.html).
- NumPy binary builds may include external BLAS/LAPACK and compiler runtime libraries; see [NumPy packaging documentation](https://numpy.org/doc/2.1/building/redistributable_binaries.html). Pillow and other binary wheels may carry additional native code and notices. Exact wheel contents and platform-specific linked libraries are not verified here.
- A future bundled application, installer containing dependencies, or redistributed wheels requires a separate complete license/notice and corresponding-source/relinking review as applicable. This inventory is not clearance for that distribution model.
- The 14 versions are the historical observed environment, not a general platform lock or vulnerability certification. Optional QA tools (e.g. Playwright/Chromium) are not included here or distributed; review separately if bundled. No dependency upgrade is proposed here.

## Fonts

M PLUS Rounded 1c, SIL OFL 1.1. See the [original license](../runtime/resources/assets/fonts/m-plus-rounded-1c/OFL.txt), [manifest](../runtime/resources/assets/fonts/m-plus-rounded-1c/manifest.json) and [NOTICE](../NOTICE.md). No font files are included in this source distribution. The original upstream package version is not yet demonstrated; the internal pinned source and byte manifest are documented. P0-R1 verified the eight exact public resources and restored all seven fonts on M5; both SVG tests passed using the already qualified environment. P2A-R1 also installed the 14 pinned wheels in a new M5 environment, verified the public recovery recipe and passed 146 tests; P2B completed the native launcher/browser acceptance. The wheel hashes are retained in the private audit. Exact upstream font package version and native binary inventory remain open. OFL governs font files, not user artwork merely rendered using them.
