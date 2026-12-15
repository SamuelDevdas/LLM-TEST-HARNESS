#!/usr/bin/env python3
"""Visual grading for V1/V2: render the model's HTML with agent-browser, screenshot it, check pixels.
Run via the process tool (agent-browser needs a writable home).

usage: visual_grade.py <tag>   (reads /tmp/pi/msrf-build/vis-resp-<tag>.json)
"""
import json, os, re, subprocess, sys
from PIL import Image

TAG = sys.argv[1] if len(sys.argv) > 1 else 'base'
BASE = '/tmp/pi/msrf-build'
tasks = json.load(open(f'{BASE}/visual_tasks.json'))
resp = json.load(open(f'{BASE}/vis-resp-{TAG}.json'))
outdir = f'{BASE}/viz/{TAG}'
os.makedirs(outdir, exist_ok=True)

def code_block(text):
    m = re.search(r'```(?:html|svg)?\s*\n([\s\S]*?)```', text or '')
    return m.group(1).strip() if m else (text or '').strip()

def wrap(html):
    if '<html' in html.lower():
        return html
    if '<svg' in html.lower():
        return f'<html><body style="margin:0;background:#fff">{html}</body></html>'
    return f'<html><body style="margin:0;background:#fff">{html}</body></html>'

def shot(html_path, png_path):
    subprocess.run(['agent-browser', 'open', 'file://' + html_path], check=False, capture_output=True, timeout=120)
    subprocess.run(['agent-browser', 'screenshot', png_path], check=False, capture_output=True, timeout=120)

def close_enough(c, exp, tol=60):
    return all(abs(a - b) <= tol for a, b in zip(c[:3], exp))

def grade(task, output):
    html = wrap(code_block(output))
    hp = os.path.join(outdir, f"{task['id']}.html")
    png = os.path.join(outdir, f"{task['id']}.png")
    open(hp, 'w').write(html)
    shot(hp, png)
    if not os.path.exists(png):
        return {'pass': False, 'reason': 'no screenshot'}
    im = Image.open(png).convert('RGB')
    w, h = im.size
    if task['kind'] == 'visual_square':
        center = im.getpixel((w // 2, h // 2))
        corner = im.getpixel((5, 5))
        ok = close_enough(center, (224, 32, 32), 70) and close_enough(corner, (255, 255, 255), 25)
        return {'pass': ok, 'reason': f'size={w}x{h} center={center} corner={corner}'}
    if task['kind'] == 'visual_bars':
        pts = {'bar1': (60, 160, (31, 119, 180)), 'bar2': (140, 140, (44, 160, 44)),
               'bar3': (220, 120, (214, 39, 40))}
        got = {}
        ok = True
        for k, (x, y, exp) in pts.items():
            c = im.getpixel((x, y))
            got[k] = c
            ok = ok and close_enough(c, exp, 80)
        bg = im.getpixel((10, 10))
        ok = ok and close_enough(bg, (255, 255, 255), 25)
        return {'pass': ok, 'reason': f'size={w}x{h} {got} bg={bg}'}
    return {'pass': False, 'reason': 'unknown kind'}

res = {}
for t in tasks:
    r = grade(t, resp.get(t['id'], ''))
    res[t['id']] = r
    print(f"{t['id']} {'PASS' if r['pass'] else 'FAIL'}  {r['reason']}", flush=True)
json.dump(res, open(f'{BASE}/vis-grade-{TAG}.json', 'w'), indent=1)
print('wrote', f'{BASE}/vis-grade-{TAG}.json')
