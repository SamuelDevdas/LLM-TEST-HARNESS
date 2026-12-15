#!/usr/bin/env python3
"""Parse sft.log and plot loss (SVG, no deps) + print an ASCII summary."""
import re, sys, html

log = sys.argv[1] if len(sys.argv) > 1 else '/tmp/pi/msrf-build/sft.log'
out = sys.argv[2] if len(sys.argv) > 2 else '/tmp/pi/msrf-build/sft-loss.svg'

pts = []
for line in open(log):
    m = re.search(r'Step (\d+)/(\d+) \| Loss: ([\d.]+)', line)
    if m:
        pts.append((int(m.group(1)), float(m.group(3))))
if not pts:
    print('no points'); sys.exit(1)

steps = [p[0] for p in pts]
loss = [p[1] for p in pts]
n_total = 60

# ASCII sparkline
bars = ' ▁▂▃▄▅▆▇█'
lo, hi = min(loss), max(loss)
sp = ''.join(bars[int((v - lo) / (hi - lo) * (len(bars) - 1))] for v in loss)
print(f'loss sparkline ({len(pts)} steps): {sp}')
print('first', loss[0], '→ last', loss[-1], '| min', min(loss), 'at step', steps[loss.index(min(loss))], '| max', max(loss))
by_step = {s: v for s, v in pts}
for s in sorted(by_step):
    if s in (1, 2, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60) or s == steps[-1]:
        print(f'  step {s:2d}: loss {by_step[s]:.4f}')

# SVG
W, H = 860, 380
L, R, T, B = 60, 20, 40, 50
pw, ph = W - L - R, H - T - B
xmax = max(n_total, max(steps))
ymax = max(loss) * 1.08
ymin = 0.0

def X(s): return L + (s - 1) / max(1, xmax - 1) * pw
def Y(v): return T + ph - (v - ymin) / (ymax - ymin) * ph

svg = []
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="-apple-system,Helvetica,Arial" font-size="12">')
svg.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
svg.append(f'<text x="{L}" y="24" font-size="16" font-weight="600">MSRF SFT loss — Qwen3.5-4B LoRA (r16), completion-only, 269 traces</text>')
# grid + y ticks
for i in range(6):
    v = ymax * i / 5
    y = Y(v)
    svg.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" stroke="#e8e8e8"/>')
    svg.append(f'<text x="{L-8}" y="{y+4:.1f}" text-anchor="end" fill="#666">{v:.2f}</text>')
# x ticks
for s in range(0, xmax + 1, 10 if xmax > 30 else 5):
    if s < 1: continue
    x = X(s)
    svg.append(f'<line x1="{x:.1f}" y1="{T+ph}" x2="{x:.1f}" y2="{T+ph+5}" stroke="#aaa"/>')
    svg.append(f'<text x="{x:.1f}" y="{T+ph+20}" text-anchor="middle" fill="#666">{s}</text>')
svg.append(f'<text x="{W/2}" y="{H-10}" text-anchor="middle" fill="#444">optimizer step</text>')
# line
path = ' '.join(f'{"M" if i == 0 else "L"}{X(s):.1f},{Y(v):.1f}' for i, (s, v) in enumerate(pts))
svg.append(f'<path d="{path}" fill="none" stroke="#1f77b4" stroke-width="2"/>')
for s, v in pts:
    svg.append(f'<circle cx="{X(s):.1f}" cy="{Y(v):.1f}" r="3" fill="#1f77b4"/>')
# annotate last + min
s_last, v_last = pts[-1]
svg.append(f'<text x="{X(s_last)+8:.1f}" y="{Y(v_last)+4:.1f}" fill="#1f77b4">step {s_last}: {v_last:.3f}</text>')
i_min = loss.index(min(loss))
sm, vm = steps[i_min], loss[i_min]
svg.append(f'<text x="{X(sm):.1f}" y="{Y(vm)+18:.1f}" text-anchor="middle" fill="#2a7a2a">min {vm:.3f}</text>')
svg.append('</svg>')
open(out, 'w').write('\n'.join(svg))
print('wrote', out)
