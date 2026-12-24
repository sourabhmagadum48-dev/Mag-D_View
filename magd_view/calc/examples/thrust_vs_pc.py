# Thrust against chamber pressure between the cursors, and a smoothed thrust channel.
# Works on the sample file HF-SAMPLE.tdms; change the channel names for your own tests.
th, pc = ch["Thrust"], ch["Pc chamber"]       # channels: .t .y .dt .t0 .unit .name
t, F, P = align(th.between(C1, C2), pc.between(C1, C2))   # same time base

k, F0 = np.polyfit(P, F, 1)                   # straight-line fit
fig = figure("Thrust vs chamber pressure, C1 to C2")
fig.scatter(P, F, name="samples", x="Pc (bar)", y="Thrust (kN)")
fig.plot(P, k * P + F0, name=f"fit: {k:.3f} kN/bar")
print(f"Thrust per bar of Pc: {k:.3f} kN/bar")

n = max(1, int(0.005 / th.dt))                # 5 ms moving mean
smooth = np.convolve(th.y, np.ones(n) / n, mode="same")
add_channel("Thrust smooth", smooth, like=th)
