# Amplitude spectrum of one channel between the cursors.
# Change NAME to the channel you want.
NAME = "Thrust"
s = ch[NAME].between(C1, C2)
y = s.y - s.y.mean()
amp = np.abs(np.fft.rfft(y)) * 2 / len(y)
f = np.fft.rfftfreq(len(y), s.dt)
fig = figure(f"{NAME} spectrum, C1 to C2")
fig.plot(f, amp, name=NAME, x="Frequency (Hz)", y=f"Amplitude ({s.unit})")
top = f[1:][amp[1:].argmax()]
print(f"{NAME}: strongest line at {top:.1f} Hz, {len(y):,} samples, {1 / s.dt:g} Hz sampling")
