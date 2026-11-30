# Native verifier reverse engineering

Target: Y8 Rubik's Cube 3D, FreePDA, Unity 2017.4.32f1, IL2CPP asm.js.
The original compressed build is retained under `environment/vendor/original`.
The original data archive contains `Il2CppData/Metadata/global-metadata.dat`
(metadata version 24). It gives the following native method mapping:

| Managed method | Metadata method index | Code-registration pointer | asm.js function |
|---|---:|---:|---|
| CubeRubik.TestWin | 11840 | 3133 | Ncf |
| CubeRubik.TestWinOne | 11839 | 1757 | Ocf |
| CubeRubik.Construct | 11838 | 1756 | Gcf |
| Controll.UpdateCels | 11782 | 2752 | Mcf |
| Controll.rotateAroundRight | 11779 | 372 | Rcf |
| Controll.rotateAroundUp | 11780 | 373 | Scf |
| Controll.rotateAroundForward | 11781 | 374 | Tcf |
| Creator.Start | 11814 | 2769 | ydf |
| Creator.Update | 11831 | 2783 | Qdf |
| Controll.Update | 11776 | 2751 | Qcf |

The memory initializer has GLOBAL_BASE=8. Code registration is at byte address
768368; its first pair is `(12871, 402048)`, the method-pointer count and array.
Native indirect function tables are signature-specific: the same pointer number
must be interpreted with the correct signature, not by picking an arbitrary table.

`TestWin` is the logical AND of six calls to `TestWinOne`, for the six color tags.
The tag references are at Int32 indices 381671, 381672, 380940, 380941, 380938,
and 380939. `A6g` enumerates tagged objects, `u6g` obtains their Transform and
`qkh` obtains position. Each group contains size² stickers.

`TestWinOne` tracks three axes separately. It floors float32(position * 8) with
Unity FloorToInt, starts the previous coordinate at -1, and considers a group
solved if at least one axis remains constant. Native helper `w9g` delegates to `E=global.Math.floor`; boundary residuals
(such as 0.99999994 versus 1.0) must not be rounded to the nearest integer.
The negative sentinel behavior
is preserved exactly in `tests/grade.py`; this is not a generic cube solver.
The verifier independently recomputes the criterion and cross-checks the native
result for stable snapshots. Empty groups are rejected, although the native
method itself would accept an empty enumeration.

`Mcf` performs the actual win transition: while state=1 (playing), native
TestWin=true changes state to 2 (complete). State 3 means scrambling. The
state static fields are reached via `HEAP32[374083]`, class+80. Controller+28
is cube size and controller+52 is the rotation-in-progress flag. These offsets
are pinned to the supplied asset hashes; other builds must be re-analyzed.

## Instrumentation patches

`scripts/prepare_assets.py` validates every original SHA-256 before patching.
It removes the `use asm` directive to permit ordinary-JavaScript observation
helpers; the native algorithms remain intact. This changes JIT behavior/timing
and is explicitly an environment adaptation, not a claim of byte-identical execution.
The patch captures native instance references, records cube constructions and
actual native turns, and exports a protected snapshot helper. The snapshot
helper reads transforms; it does not assign sticker positions or win flags.

Only random calls inside the native scramble coroutine `cdf` are redirected to
a seeded 32-bit LCG (seed 20261130, multiplier 1664525, increment 1013904223).
Range boundaries and the game's 36-turn default scramble are preserved. A new
cube resets the seed. The exact chosen turns are archived in evidence, enabling
inspection independently of rendering speed. This is a fixed-seed benchmark,
not a statistically representative estimate over random scrambles. All candidates
see the same seed; multi-seed evaluation should use held-out seeds.

The only additional mutation helper performs an ordinary native quarter-turn.
It is reachable solely inside the protected browser. Its private Unix-socket
Oracle entrypoint is disabled unless the operator explicitly starts an Oracle
container. The model-facing MCP schema never exposes this helper, JavaScript,
DOM, game state or a browser debug port. Oracle evidence is tagged and rejected
by the production verifier.

The HTML wrapper removes the footer/fullscreen control to keep coordinates
fixed. Native game UI and attribution remain. All gameplay assets are local;
no external advertisement SDK is required by this particular entrypoint.
External navigation/requests/popups are blocked. The old Unity audio decoder
can produce exactly `Unable to decode audio data`; that is recorded as a warning.
Other page errors and browser crashes invalidate evidence.


## Deliberately blocked non-core requests

The native player also attempts Unity cloud configuration/analytics requests
(`config.uca.cloud.unity3d.com`, `cdp.cloud.unity3d.com`) and optional legacy
sound downloads (`testrubikbuild.ucoz.ru/fireloud.wav` and
`testrubikbuild.ucoz.ru/Well_Done_CCBY3.ogg`). The offline route policy rejects
these requests; they are not required by rendering, controls, scrambling or
completion. Their URLs are retained in each trial's blocked_requests evidence.

The benchmark is visual GUI only; audio fidelity is deliberately omitted.
Legacy failed sound decoding is captured as a known warning. These are not
silently described as locally cached assets. The canonical successful trial
has zero fatal runtime errors and reaches completion with these requests
blocked. No public network access was enabled to make the trial succeed.
