# INDEX inventory / candidate oracle — PRIVATE
Archive comment: 5370845e082addc2fbe49a68eeeaa431e4b0cc31 (0.22.0). 0.22.1 release notes verified via GitHub connector: 20 tool versions/defaults unchanged; 188/188 and owner PASS are reported INDEX evidence, not port tests.
| ID | Tool | Version | Catalogue backend | SHA-256 of HTML |
|---|---|---|---|---|
| IDX-001 | Linking Nodes | v2.1 | Canvas 2D | `df91959885bed03d4e593dba7eaa998673ac70134932614b94bec1934c4efcf3` |
| IDX-002 | Cassini Flow | v1.7 | Canvas 2D | `4f598439b97db800672d6d172552f62f0beb070354c717f17c7381200dd6baa2` |
| IDX-003 | Caustic Stitch | v1.9 | Canvas 2D | `e6ba3aca40e02384fe665fa38e1e1a210fb135880d044b409d2e4bee313d3396` |
| IDX-004 | Cellular Field | v1.5 | WebGL | `bd0e52e384df1edd2a266be4cde15367170a00322fcaee92187aa7b0e4157da1` |
| IDX-005 | Nodal Morph | v1.9 | WebGL | `717b27e13ac7aea932301f4e690858b3fdf6c8a2e5a080870dc345ec2b2b9a15` |
| IDX-006 | FormCutter | v1.4 | Canvas 2D | `91cfd82fc488e7399f0c90ddef33d150a5483116a0413571833e05e8eb1961f3` |
| IDX-007 | Fractured Mask | v1.7 | Canvas 2D | `44cbcc0208bc5fbbcc4475c2af85df3ce0f3ab4bfa8d9daa0f529a40b4ee17ae` |
| IDX-008 | Scatter Front | v1.7 | Canvas 2D | `293b47f87d9cfca6071eb7dc0f3e4eea7f93db8fbab161b34638107ca3ce8fe4` |
| IDX-009 | Topographic | v1.4 | Canvas 2D | `9ca8c84d55bb9fe824c96501df0c7812d51e492fa4f7e757963cd4e30bb23d32` |
| IDX-010 | Topographic Mask | v1.11 | Canvas 2D | `3e1180aba7cb7c3dbe81b11d7de9aa513f6a99a2f290bb92e5cf4278715a96b7` |
| IDX-011 | FormShift | v1.8 | Canvas 2D | `63db872eb77a7ef937a2921a996cbc3d5caa7e84bd845a93f8744253d839be0e` |
| IDX-012 | Kinda Flower | v1.0 | Canvas 2D | `1bf1796ab829b404f7f71bfac646cce3010902f6f428c0fd5024b78d44ac6ee1` |
| IDX-013 | Syn Division | v1.0 | Canvas 2D | `0f922ae0e30b415fc1b99a0f559ee72c2a1684631a4eb70a7650576f35a2f869` |
| IDX-014 | DNA Filament | v1.0 | Canvas 2D | `6e2e1e017075bdb0062837b41a8c4d8dad17594918a3ed7278dfa55cc887f592` |
| IDX-015 | Scan Accumulator | v1.0 | Canvas 2D | `6df0fa9600e01f6ae4c95b111214aab729fa22d9537a89adbe8920b24feab81a` |
| IDX-016 | Orbital Geometry | v1.0 | Canvas 2D | `894fa95af98dd0b5f346d5b410a87b73388631066ebe9b423f536d2af1dee856` |
| IDX-017 | Lava Lamp | v1.0 | Canvas 2D | `08423e3852d11a2e309306b042f47a6e304abb42af44e4e11112f1d0d9fcced6` |
| IDX-018 | Electrostatic Field | v1.0 | Canvas 2D | `01aa0a0d6cb38d5c509b28ba32ce257f333f079ab72ef5750b78ffec06df12fc` |
| IDX-019 | Homer's Hair | v1.0 | Canvas 2D | `d0d9524178c43fab50a4d1847ac65451429fff1e94ab8e522783e4d078d39b07` |
| IDX-020 | Sticky Plants | v1.0 | Canvas 2D | `34aaeb19f3e9012802e7829b925b15e3c5e04f6e817734010f63ff878bc8a91a` |

## Selected probes (not ports)
- IDX-020 Sticky Plants v1.0: Canvas2D, deterministic hash from explicit seed, growth 0–100, 2–72 branches, maximum tree depth 5 (up to 5 children at each nonterminal node); clears frame and reconstructs geometry. No persistent botanical memory; candidate for stateless growth mapping and arbitrary seek. Probe defaults, seed, branch count, growth, resize, color opacity, worst-case performance.
- IDX-004 Cellular Field v1.5: requires **WebGL1** in canonical manifest, not WebGL2. `updateDriftPhase` carries temporal state, so do not classify as pure time function. Known CF-001 Safari Intel issue remains open per 0.22.1 release. Catalogue parameter `edge` differs from canonical numeric key `membrane` (`edge` is a color); derive controls from INDEX_TOOL, not editorial catalogue. Probe WebGL1 isolated output first, then WebGL2 host compositing, orientation, context loss, stepped time and seek/reconstruction, no silent fallback. Native runtime NOT_RUN.
- IDX-015 Scan Accumulator v1.0: Canvas2D, three persistent accumulators plus source/output canvas, 256 age bins, previous phase/trigger, resize explicitly resets buffers. Replay requires ordered steps, parameters and timing; restoring pixels alone is insufficient. Test reset, resize, alpha, deterministic replay, independent instances, bounded buffer budget and restore including hidden state. Native runtime NOT_RUN.

INDEX_TOOL v1 generator contract and indexResize/indexDraw entrypoints are stable; no native checkpoint API established. Do not load arbitrary HTML dynamically or grant scripts access to host credentials/storage. Plan isolated local allowlisted modules, explicit message bridge, no network, no same-origin script access; actual host sandbox and rights review are gates. Keep exact original HTML oracle outside the new distribution, do not import INDEX UI/runtime wholesale. Native WebGL2 FX remains provisional and out of scope. INDEX LICENSE.md original code PolyForm Noncommercial 1.0.0, original docs/creative material CC BY-NC 4.0; THIRD_PARTY_NOTICES.md documents conceptual inspiration, not independent legal certification. Sticky Plants references PLAYGRND, Cellular Field references Fluid, Scan Accumulator references Glitch Scanner (no license identified for reference; documented independent implementation). Preserve provenance; no INDEX assets, code, font files or private Garden preset redistributed here. Distribution requires owner authorization and actual rights audit.
