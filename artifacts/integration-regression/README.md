# Numerical consistency regression

The first model integration reached the native completion screen, but the
verifier correctly refused to score because its historical native/Python
cross-check disagreed. No 0 or 1 reward was assigned to that run.

The cause was a replica bug: native w9g uses Math.floor through alias E,
not nearest rounding. Fixed in grade.py with an explicit 0.99999994 vs 1.0
boundary regression. The canonical model-trial directory contains a fresh
run performed after the fix. The image here is observational evidence only;
it is not a substitute for verifier state or a model-trial reward.
