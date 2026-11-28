import sys, os, math
import numpy as np
from PIL import Image, ImageChops
FPS = 30
PLAN = dict(
  s1=dict(push=(0.5, 4.0), brk=(4.0, 4.5), drop=4.5, whips=[5.0, 6.0, 7.5, 8.5, 9.5], pulses=[]),
  s2=dict(push=(0.55, 4.8125), brk=(4.8125, 5.25), drop=5.25, whips=[7.0, 8.75, 10.5], pulses=[]),
  s3=dict(push=None, brk=(4.25, 4.675), drop=4.675, whips=[], pulses=[0.425, 1.275, 2.125, 2.975, 3.825]))
def hblur(im, n):
    if n < 2: return im
    acc = np.zeros((im.height, im.width, 3), float); a = np.asarray(im, float)
    for k in range(n):
        acc += np.roll(a, int((k - n / 2) * 6), axis=1)
    return Image.fromarray((acc / n).astype(np.uint8))
def zoom(im, s):
    if s <= 1.0005: return im
    w, h = im.size; nw, nh = int(w / s), int(h / s)
    l, t = (w - nw) // 2, (h - nh) // 2
    return im.crop((l, t, l + nw, t + nh)).resize((w, h), Image.BILINEAR)
def frame(im, t, p):
    z = 1.0; br = 1.0; dx = 0; blur = 0; flash = 0.0
    if p['push'] and p['push'][0] <= t < p['push'][1]:
        z = 1 + 0.045 * ((t - p['push'][0]) / (p['push'][1] - p['push'][0])) ** 1.5
    if p['brk'][0] <= t < p['brk'][1]:
        br = 0.78; z = max(z, 1.05) if p['push'] else 1.03
    te = p['drop']
    if te <= t < te + 0.3:
        e = t - te; z = 1 + 0.06 * math.exp(-e / 0.11); flash = 0.35 * math.exp(-e / 0.06)
    for te in p['whips']:
        if te - 0.10 <= t < te:
            u = (t - (te - 0.10)) / 0.10; dx = -int(im.width * 0.14 * u * u); blur = int(3 + 12 * u)
        elif te <= t < te + 0.16:
            u = 1 - (t - te) / 0.16; dx = int(im.width * 0.14 * u * u); blur = int(2 + 12 * u)
        if te <= t < te + 0.3:
            z = max(z, 1 + 0.035 * math.exp(-(t - te) / 0.09))
    for te in p['pulses']:
        if te <= t < te + 0.3:
            z = max(z, 1 + 0.03 * math.exp(-(t - te) / 0.09)); flash = max(flash, 0.12 * math.exp(-(t - te) / 0.05))
    if z > 1: im = zoom(im, z)
    if dx: im = ImageChops.offset(im, dx, 0)
    if blur: im = hblur(im, blur)
    if br != 1.0 or flash:
        a = np.asarray(im, float) * br + 255 * flash
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return im
