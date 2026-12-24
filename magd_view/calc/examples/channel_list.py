# Lists every channel the script can use, with its unit, rate and length.
for c in ch:
    print(f"{c.name:30s} {c.unit:8s} {1 / c.dt:>10g} Hz  {c.n:>10,} samples  from {c.t0:g} s")
print(f"C1 = {C1:g} s, C2 = {C2:g} s, view = {VIEW[0]:g} to {VIEW[1]:g} s")
