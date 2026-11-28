"""The Claim Totem of the Factions mod: its model, texture and icons.

    python tools/totem.py [preview folder]

Writes, next to this script's folder:
    Factions/Model/totem.obj        objects Body, Cloth, Upkeep_1, Upkeep_2, Upkeep_3 (+Y up, metres, front +Z,
                                    origin at floor level in the middle of the footprint)
    Factions/Model/totem.png        its texture, 32 texels a metre (the game's pixel look: no blur, shading drawn in)
    Factions/icons/claim_totem.png  the item's icon (256 px, drawn from the model at 32 px like the game's stations)
    Factions/icon.png               the mod's icon (the totem on a banded ground)
With a folder: also pictures of the model there, to judge it by.

The totem is 2 x 2 building cells (0.5 m) wide and 7 cells (1.75 m) high: a base of squared stones with a niche in
its front for the upkeep, and a carved post with chalked cuts. `Cloth` is the red band tied under its head (take it
off when the claim has lapsed); `Upkeep_1..3` are the goods in the niche (show more of them the fuller it is; all
three together are a full niche).

Needs Python 3 with numpy and Pillow.
"""
import colorsys
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "Factions")
T = 1 / 32.0                    # one texel in metres
TW = 128                        # the texture's width; its height is what the pictures need
OUTLINE = (24, 30, 22)          # the game's icon outline


def ramp(base, steps=7, value=(0.62, 1.22), hue=(0.035, -0.03), sat=(1.25, 0.8)):
    """A palette from dark to light round `base`: shadows cooler and stronger, lights warmer and paler."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255.0 for c in base))
    out = []
    for i in range(steps):
        t = i / (steps - 1)
        hh = (h + hue[0] + (hue[1] - hue[0]) * t) % 1.0
        ss = min(1.0, s * (sat[0] + (sat[1] - sat[0]) * t))
        vv = min(1.0, v * (value[0] + (value[1] - value[0]) * t))
        out.append(tuple(int(round(c * 255)) for c in colorsys.hsv_to_rgb(hh, ss, vv)))
    return out


STONE, WOOD, CHALK, CLOTH, PLANK, DARK, END = range(7)
PALETTES = [
    ramp((120, 114, 108)),      # STONE: the game's rock
    ramp((108, 76, 48)),        # WOOD: a peeled, weathered log
    ramp((204, 198, 180)),      # CHALK rubbed into the cuts
    ramp((168, 46, 38)),        # CLOTH: dyed red
    ramp((158, 132, 96)),       # PLANK: sawn wood (upkeep)
    ramp((58, 54, 58)),         # DARK: inside the niche
    ramp((150, 116, 74)),       # END: end grain
]


class Pic:
    """One face's picture: a palette and a tone per texel."""

    def __init__(self, w, h, mat=STONE, tone=3):
        self.w, self.h = w, h
        self.mat = np.full((h, w), mat, np.int32)
        self.tone = np.full((h, w), tone, np.int32)

    def rgb(self):
        out = np.zeros((self.h, self.w, 3), np.uint8)
        tone = np.clip(self.tone, 0, 6)
        for m, pal in enumerate(PALETTES):
            for t, c in enumerate(pal):
                out[(self.mat == m) & (tone == t)] = c
        return out

    def rim(self, lit=1, shade=1):
        """A lit edge top and left, a shaded one bottom and right."""
        self.tone[0, :] += lit
        self.tone[1:, 0] += lit
        self.tone[-1, :] -= shade
        self.tone[:-1, -1] -= shade
        return self


# ------------------------------------------------------------------------------------------------ the pictures

def stone_side(seed, front=False):
    """A side of the base, 16 x 16: a cap slab over three courses of squared stones (4 texels a course)."""
    rng = np.random.default_rng(seed)
    p = Pic(16, 16, STONE, 3)
    p.tone[0:4] = 4                                         # the cap slab: one stone the whole width
    p.tone[0] = 5
    p.tone[3] = 2
    for course in range(3):
        y = 4 + course * 4
        x = 0
        widths = []
        while x < 16:
            w = int(rng.integers(4, 8))
            if 16 - (x + w) < 4:
                w = 16 - x
            widths.append(w)
            x += w
        if front and course < 2:
            widths = [4, 8, 4]                              # the jambs of the niche
        x = 0
        for i, w in enumerate(widths):
            tone = int(rng.choice([2, 3, 3, 4]))
            last = i == len(widths) - 1
            p.tone[y:y + 3, x:x + w] = tone
            p.tone[y, x:x + w] = tone + 1                   # lit top edge
            p.tone[y + 3, x:x + w] = 0                      # the joint under the course
            if not last and not (front and course < 2 and i == 0):
                p.tone[y:y + 4, x + w - 1] = 0              # the joint between two stones
                p.tone[y + 1:y + 3, x + w - 2] = tone - 1
            for _ in range(2):                              # a pit or two
                sx, sy = x + int(rng.integers(1, max(2, w - 2))), y + 1 + int(rng.integers(0, 2))
                p.tone[sy, sx] = tone - 1
            x += w
    p.tone[4] = np.minimum(p.tone[4], 2)                    # the slab's shadow on the course under it
    return p


def stone_top():
    """The top of the base: the cap slab, the post's shadow at its foot."""
    p = Pic(16, 16, STONE, 4).rim()
    p.tone[13, 4:14] = 2
    p.tone[4:14, 13] = 2
    for x, y in ((1, 6), (2, 12), (9, 1), (14, 3), (6, 14), (14, 10)):
        p.tone[y, x] = 3
    return p


def niche(w, h, deep):
    """An inner face of the niche. deep: the tone at the picture's 'deep' side, as (axis, back at the end?)."""
    p = Pic(w, h, DARK, 1)
    if deep is None:                                        # the back wall
        p.tone[:] = 0
        p.tone[-1] = 1
        for x, y in ((2, 2), (5, 4), (3, 6), (6, 1)):
            p.tone[y % h, x % w] = 1
        return p
    axis, back_last = deep
    n = w if axis == "x" else h
    for i in range(n):
        d = i if back_last else n - 1 - i                   # 0 at the mouth
        tone = 3 if d < 1 else 2 if d < 3 else 1
        if axis == "x":
            p.tone[:, i] = tone
        else:
            p.tone[i, :] = tone
    return p


def wood_side(w, h, seed, tone=3):
    """Peeled wood, the grain running up: streaks of a texel's width, a lit and a shaded edge."""
    rng = np.random.default_rng(seed)
    p = Pic(w, h, WOOD, tone)
    for x in range(w):
        y = 0
        while y < h:
            n = int(rng.integers(3, 9))
            p.tone[y:y + n, x] = tone + int(rng.choice([-1, 0, 0, 0, 1]))
            y += n
    return p.rim()


def chevron(p, y0):
    """A cut in the shape of a low gable across the face: dark, its lower lip catching the light."""
    for x in range(1, p.w - 1):
        y = y0 + int(abs(x - (p.w - 1) / 2)) // 2
        p.tone[y, x] = 0
        p.tone[y + 1, x] = 5


def segment(w, h, seed):
    p = wood_side(w, h, seed)
    chevron(p, 2)
    chevron(p, 7)
    return p


def head(seed):
    """The head's side, 12 x 12: a chalked line with a row of teeth under the top and over the foot, a groove."""
    p = wood_side(12, 12, seed)
    for x in range(12):
        shade = 5 if x < 11 else 3
        for y, teeth in ((1, 2), (10, 9)):
            p.mat[y, x], p.tone[y, x] = CHALK, shade
            if x % 4 in (1, 2):
                p.mat[teeth, x], p.tone[teeth, x] = CHALK, shade
    p.tone[5, 1:11] = 1                                     # the groove round the middle
    p.tone[6, 1:11] = 4
    return p


def neck(seed):
    p = wood_side(8, 2, seed, tone=2)
    p.tone[0] = 0                                           # under the block above
    return p


def end_grain(n, hole):
    """A block's top: end grain in rings, darker round the foot of what stands on it."""
    p = Pic(n, n, END, 3)
    c = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            r = int(max(abs(x - c), abs(y - c)))
            p.tone[y, x] = (2 if r % 2 else 3) - (1 if hole else 0)
    p.rim()
    if hole:
        a = (n - hole) // 2
        p.tone[a + hole, a:a + hole + 1] = 1
        p.tone[a:a + hole + 1, a + hole] = 1
    return p


def cloth(w, h, seed, tone=3):
    rng = np.random.default_rng(seed)
    p = Pic(w, h, CLOTH, tone)
    p.tone[0] = tone + 1
    p.tone[-1] = tone - 1
    if h > 2:                                               # a tail: a fold down it
        p.tone[:, -1] = tone - 1
        p.tone[0] = tone - 1                                # in the band's shadow
        p.tone[-1] = tone - 2
    else:
        for x in range(1, w, 3):
            p.tone[int(rng.integers(0, h)), x] -= 1
    return p


def flat(w, h, mat, tone):
    return Pic(w, h, mat, tone)


def lump(w, h, seed, mat=STONE, tone=5):
    rng = np.random.default_rng(seed)
    p = Pic(w, h, mat, tone).rim()
    p.tone[int(rng.integers(1, h)), int(rng.integers(1, w))] -= 1
    return p


def log_end(n):
    p = Pic(n, n, END, 4)
    p.tone[0, :], p.tone[-1, :], p.tone[:, 0], p.tone[:, -1] = 1, 1, 1, 1      # bark
    p.mat[0, :], p.mat[-1, :], p.mat[:, 0], p.mat[:, -1] = WOOD, WOOD, WOOD, WOOD
    if n > 2:
        p.tone[n // 2, n // 2] = 2
    return p


def bark(w, h, seed):
    rng = np.random.default_rng(seed)
    p = Pic(w, h, WOOD, 2)
    for x in range(w):
        p.tone[:, x] = 2 + int(rng.choice([-1, 0, 0, 1]))
    p.tone[0] += 1
    return p


def planks(w, h, seed, along="x"):
    rng = np.random.default_rng(seed)
    p = Pic(w, h, PLANK, 4)
    for y in range(h):
        for x in range(w):
            if rng.random() < 0.15:
                p.tone[y, x] = 3
    p.tone[0] = 5
    if along == "x":
        p.tone[-1] = 2
    return p


# ------------------------------------------------------------------------------------------------ the model

class Model:
    """Flat faces in the .obj's space (right-handed, +Y up), counter-clockwise seen from outside, in texels."""

    def __init__(self):
        self.pics = []          # Pic
        self.where = []         # each picture's place in the texture (x, y), after pack()
        self.quads = []         # (object, 4 points, picture number, (u0, v0, u1, v1) inside the picture)
        self.boxes = []         # (lo, hi): what throws a shadow in the previews

    def quad(self, obj, points, pic, part=None):
        """points: bottom left, bottom right, top right, top left as seen from outside."""
        self.pics.append(pic)
        self.quads.append((obj, [tuple(float(c) for c in p) for p in points], len(self.pics) - 1,
                           part or (0, 0, pic.w, pic.h)))
        return len(self.pics) - 1

    def part(self, obj, points, number, part):
        self.quads.append((obj, [tuple(float(c) for c in p) for p in points], number, part))

    def box(self, obj, lo, hi, **faces):
        """faces: px, nx, pz, nz (sides), py (top), ny (bottom); a side left out is not built.
        `side=` stands for the four sides not given: a function of the side's number, or one picture."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        self.boxes.append((lo, hi))
        corners = {
            "pz": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "nz": [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
            "px": [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
            "nx": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
            "py": [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
            "ny": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        }
        side = faces.pop("side", None)
        for i, name in enumerate(("pz", "px", "nz", "nx")):
            if name not in faces and side is not None:
                faces[name] = side(i) if callable(side) else side
        for name, pic in faces.items():
            if pic is not None:
                self.quad(obj, corners[name], pic)

    def pack(self):
        """Lays the pictures out in rows, a texel of each picture's own edge round it (so nothing bleeds in)."""
        order = sorted(range(len(self.pics)), key=lambda i: (-self.pics[i].h, -self.pics[i].w))
        self.where = [None] * len(self.pics)
        x = y = row = 0
        for i in order:
            w, h = self.pics[i].w + 2, self.pics[i].h + 2
            if x + w > TW:
                x, y, row = 0, y + row, 0
            self.where[i] = (x + 1, y + 1)
            x, row = x + w, max(row, h)
        height = 1
        while height < y + row:
            height *= 2
        tex = np.zeros((height, TW, 3), np.uint8)
        tex[:] = PALETTES[DARK][0]
        for i, pic in enumerate(self.pics):
            px, py = self.where[i]
            tex[py - 1:py + pic.h + 1, px - 1:px + pic.w + 1] = np.pad(pic.rgb(), ((1, 1), (1, 1), (0, 0)), mode="edge")
        return tex

    def uvs(self, quad):
        """A face's corners in the texture, in texels, y down; in the order of its points."""
        _, _, number, (u0, v0, u1, v1) = quad
        x, y = self.where[number]
        return [(x + u0, y + v1), (x + u1, y + v1), (x + u1, y + v0), (x + u0, y + v0)]

    def write_obj(self, path, tex_h):
        lines = ["# Claim Totem (tools/totem.py). +Y up, front +Z, 1 unit = 1 m, 32 texels a metre."]
        names = []
        for q in self.quads:
            if q[0] not in names:
                names.append(q[0])
        vi = ni = 0
        for name in names:
            lines.append("o " + name)
            for q in self.quads:
                if q[0] != name:
                    continue
                pts = [np.array(p) * T for p in q[1]]
                for p in pts:
                    lines.append("v %.5f %.5f %.5f" % tuple(p))
                for u, v in self.uvs(q):
                    lines.append("vt %.5f %.5f" % (u / TW, 1 - v / tex_h))
                n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
                n = n / np.linalg.norm(n) + 0.0
                lines.append("vn %.4f %.4f %.4f" % tuple(n))
                ni += 1
                lines.append("f " + " ".join("%d/%d/%d" % (vi + k, vi + k, ni) for k in (1, 2, 3, 4)))
                vi += 4
        with open(path, "w", newline="\n") as f:
            f.write("\n".join(lines) + "\n")

    def same_plane(self):
        """Pairs of faces that lie in one plane, look the same way and overlap (they would flicker)."""
        found = []
        flats = []
        for obj, pts, _, _ in self.quads:
            p = np.array(pts)
            n = np.cross(p[1] - p[0], p[2] - p[0])
            axis = int(np.argmax(np.abs(n)))
            flats.append((obj, axis, np.sign(n[axis]), p[0][axis], p.min(0), p.max(0)))
        for i in range(len(flats)):
            for j in range(i + 1, len(flats)):
                a, b = flats[i], flats[j]
                if a[1] != b[1] or a[2] != b[2] or abs(a[3] - b[3]) > 1e-6:
                    continue
                others = [k for k in range(3) if k != a[1]]
                if all(min(a[5][k], b[5][k]) - max(a[4][k], b[4][k]) > 1e-6 for k in others):
                    found.append((a[0], b[0], "xyz"[a[1]], a[3]))
        return found

    def size(self, obj=None):
        p = np.array([c for q in self.quads if obj is None or q[0] == obj for c in q[1]]) * T
        return p.min(0), p.max(0)


def build():
    m = Model()
    B = "Body"

    # The base: squared stones, 2 x 2 cells and 2 cells high, flush with its cells on every side.
    front = stone_side(11, front=True)
    number = None
    # The front is its picture with the niche's mouth left out: x -4..4, y 4..12.
    for fx0, fy0, fx1, fy1 in ((0, 0, 16, 4), (0, 4, 4, 12), (12, 4, 16, 12), (0, 12, 16, 16)):
        pts = [(-8 + fx0, 16 - fy1, 8), (-8 + fx1, 16 - fy1, 8), (-8 + fx1, 16 - fy0, 8), (-8 + fx0, 16 - fy0, 8)]
        if number is None:
            number = m.quad(B, pts, front, (fx0, fy0, fx1, fy1))
        else:
            m.part(B, pts, number, (fx0, fy0, fx1, fy1))
    m.box(B, (-8, 0, -8), (8, 16, 8), px=stone_side(12), nz=stone_side(13), nx=stone_side(14),
          py=stone_top(), ny=flat(16, 16, STONE, 1))
    # The niche, 8 x 8 texels and 6 deep, seen from inside.
    m.quad(B, [(-4, 4, 2), (4, 4, 2), (4, 12, 2), (-4, 12, 2)], niche(8, 8, None))                    # back
    m.quad(B, [(-4, 4, 8), (-4, 4, 2), (-4, 12, 2), (-4, 12, 8)], niche(6, 8, ("x", True)))           # left wall
    m.quad(B, [(4, 4, 2), (4, 4, 8), (4, 12, 8), (4, 12, 2)], niche(6, 8, ("x", False)))              # right wall
    m.quad(B, [(-4, 4, 8), (4, 4, 8), (4, 4, 2), (-4, 4, 2)], niche(8, 6, ("y", False)))              # floor
    m.quad(B, [(-4, 12, 2), (4, 12, 2), (4, 12, 8), (-4, 12, 8)], flat(8, 6, DARK, 0))                # ceiling

    # The post: three carved blocks, the top one the head, a narrow neck between each.
    m.box(B, (-5, 16, -5), (5, 28, 5), side=lambda i: segment(10, 12, 20 + i), py=end_grain(10, 8))
    m.box(B, (-4, 28, -4), (4, 30, 4), side=lambda i: neck(30 + i))
    m.box(B, (-5, 30, -5), (5, 42, 5), side=lambda i: segment(10, 12, 40 + i), py=end_grain(10, 8),
          ny=flat(10, 10, WOOD, 0))
    m.box(B, (-4, 42, -4), (4, 44, 4), side=lambda i: neck(50 + i))
    m.box(B, (-6, 44, -6), (6, 56, 6), side=lambda i: head(60 + i), py=end_grain(12, 0), ny=flat(12, 12, WOOD, 0))

    # The cloth: a band tied round the neck under the head, a knot and two tails down the front.
    C = "Cloth"
    m.box(C, (-5.5, 42, -5.5), (5.5, 44, 5.5), side=lambda i: cloth(11, 2, 80 + i), ny=flat(11, 11, CLOTH, 0))
    m.box(C, (1, 42, 5.5), (4, 44, 6.5), pz=cloth(3, 2, 85, 4), px=flat(1, 2, CLOTH, 2), nx=flat(1, 2, CLOTH, 4),
          ny=flat(3, 1, CLOTH, 1))
    m.box(C, (1, 34, 5), (3, 42, 5.5), pz=cloth(2, 8, 86), px=flat(1, 8, CLOTH, 1), nx=flat(1, 8, CLOTH, 3),
          ny=flat(2, 1, CLOTH, 0))
    m.box(C, (3, 36, 5), (5, 42, 5.5), pz=cloth(2, 6, 87, 2), px=flat(1, 6, CLOTH, 0), ny=flat(2, 1, CLOTH, 0))

    # The upkeep in the niche: stones, then logs, then planks.
    m.box("Upkeep_1", (-3, 4, 3), (0, 7, 7), side=lambda i: lump(3 if i % 2 == 0 else 4, 3, 90 + i),
          py=lump(3, 4, 94, tone=5))
    m.box("Upkeep_2", (1, 4, 3), (3, 6, 7), pz=log_end(2), px=bark(4, 2, 95), nx=bark(4, 2, 96), py=bark(2, 4, 97))
    m.box("Upkeep_2", (1, 6, 3), (3, 8, 7), pz=log_end(2), px=bark(4, 2, 98), nx=bark(4, 2, 99), py=bark(2, 4, 100))
    m.box("Upkeep_3", (-3, 7, 3), (0, 9, 7), pz=planks(3, 2, 101), px=planks(4, 2, 102), nx=planks(4, 2, 103),
          py=planks(3, 4, 104, along="z"))
    m.box("Upkeep_3", (1, 8, 3), (3, 10, 7), pz=log_end(2), px=bark(4, 2, 105), nx=bark(4, 2, 106), py=bark(2, 4, 107))
    return m


# ------------------------------------------------------------------------------------------------ pictures of it

LIGHT = np.array([-0.45, 0.8, 0.55]) / np.linalg.norm([-0.45, 0.8, 0.55])


def camera(az, el, target, distance=None):
    """Looks at `target` from `az` degrees round from the front (+Z) towards +X and `el` degrees up."""
    a, e = np.radians(az), np.radians(el)
    back = np.array([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)])
    fwd = -back
    right = np.cross(fwd, (0, 1, 0))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    pos = np.array(target, float) + back * (distance or 10.0)
    return pos, fwd, right, up


def draw(faces, cam, w, h, focal=None, scale=None, centre=(0.0, 0.0)):
    """A z-buffer picture. faces: (4 points in metres, 4 texture places in texels, texture array).
    focal: a camera with perspective (pixels); scale: without (pixels a metre). Nearest texels, one tone a face."""
    pos, fwd, right, up = cam
    colour = np.zeros((h, w, 3), np.float32)
    depth = np.full((h, w), 1e9, np.float32)
    hit = np.zeros((h, w), bool)
    for pts, uv, tex in faces:
        pts = np.array(pts, float)
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        length = np.linalg.norm(n)
        if length < 1e-12:
            continue
        n /= length
        if np.dot(n, (pts[0] - pos) if focal else fwd) >= 0:
            continue
        tone = 0.6 + 0.4 * max(0.0, float(np.dot(n, LIGHT)))
        v = pts - pos
        xc, yc, zc = v @ right, v @ up, v @ fwd
        if focal:
            sx, sy, iw = w / 2 + focal * xc / zc, h / 2 - focal * yc / zc, 1 / zc
        else:
            sx, sy, iw = w / 2 + scale * (xc - centre[0]), h / 2 - scale * (yc - centre[1]), np.ones(4)
        uv = np.array(uv, float)
        ulo, vlo = uv.min(0)
        uhi, vhi = uv.max(0) - 1e-3
        for tri in ((0, 1, 2), (0, 2, 3)):
            a, b, c = tri
            area = (sx[b] - sx[a]) * (sy[c] - sy[a]) - (sx[c] - sx[a]) * (sy[b] - sy[a])
            if abs(area) < 1e-9:
                continue
            x0, x1 = max(0, int(np.floor(sx[list(tri)].min()))), min(w - 1, int(np.ceil(sx[list(tri)].max())))
            y0, y1 = max(0, int(np.floor(sy[list(tri)].min()))), min(h - 1, int(np.ceil(sy[list(tri)].max())))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            wa = ((sx[b] - gx) * (sy[c] - gy) - (sx[c] - gx) * (sy[b] - gy)) / area
            wb = ((sx[c] - gx) * (sy[a] - gy) - (sx[a] - gx) * (sy[c] - gy)) / area
            wc = 1 - wa - wb
            inside = (wa >= -1e-6) & (wb >= -1e-6) & (wc >= -1e-6)
            q = wa * iw[a] + wb * iw[b] + wc * iw[c]
            z = 1 / q if focal else wa * zc[a] + wb * zc[b] + wc * zc[c]
            view = depth[y0:y1 + 1, x0:x1 + 1]
            inside &= z < view
            if not inside.any():
                continue
            u = (wa * uv[a, 0] * iw[a] + wb * uv[b, 0] * iw[b] + wc * uv[c, 0] * iw[c]) / q
            t = (wa * uv[a, 1] * iw[a] + wb * uv[b, 1] * iw[b] + wc * uv[c, 1] * iw[c]) / q
            ui = np.clip(u, ulo, uhi).astype(int)[inside]
            ti = np.clip(t, vlo, vhi).astype(int)[inside]
            view[inside] = z[inside]
            colour[y0:y1 + 1, x0:x1 + 1][inside] = tex[ti, ui] * tone
            hit[y0:y1 + 1, x0:x1 + 1][inside] = True
    return colour, hit


def faces_of(model, tex, show=None):
    return [(np.array(q[1]) * T, model.uvs(q), tex) for q in model.quads if show is None or q[0] in show]


def icon(model, tex, size=32, az=32, el=26, show=None):
    """The item's icon as the game's stations have theirs: drawn from the model on a grid of `size`, each pixel the
    colour most of it shows, the icons' dark outline, scaled up by whole pixels to 256."""
    sub = 6
    cam = camera(az, el, (0, 0, 0))
    faces = faces_of(model, tex, show)
    pts = np.concatenate([f[0] for f in faces])
    xs, ys = pts @ cam[2], pts @ cam[3]
    scale = (size - 0.5) * sub / max(xs.max() - xs.min(), ys.max() - ys.min())
    img, hit = draw(faces, cam, size * sub, size * sub, scale=scale,
                    centre=((xs.max() + xs.min()) / 2, (ys.max() + ys.min()) / 2))
    img = np.clip(img, 0, 255).astype(np.int64)
    packed = img[..., 0] << 16 | img[..., 1] << 8 | img[..., 2]
    cell = np.zeros((size + 2, size + 2, 4), np.uint8)
    for y in range(size):
        for x in range(size):
            block = hit[y * sub:(y + 1) * sub, x * sub:(x + 1) * sub]
            if block.sum() < sub * sub * 0.4:
                continue
            values, counts = np.unique(packed[y * sub:(y + 1) * sub, x * sub:(x + 1) * sub][block], return_counts=True)
            c = int(values[np.argmax(counts)])
            cell[y + 1, x + 1] = (c >> 16 & 255, c >> 8 & 255, c & 255, 255)
    mask = cell[..., 3] > 0
    near = np.zeros_like(mask)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        near |= np.roll(mask, (dy, dx), axis=(0, 1))
    cell[near & ~mask] = OUTLINE + (255,)
    rows, cols = np.flatnonzero(cell[..., 3].any(1)), np.flatnonzero(cell[..., 3].any(0))
    cell = cell[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    factor = max(1, min((256 - 40) // cell.shape[1], (256 - 40) // cell.shape[0]))
    big = Image.fromarray(cell, "RGBA").resize((cell.shape[1] * factor, cell.shape[0] * factor), Image.NEAREST)
    out = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    out.paste(big, ((256 - big.width) // 2, (256 - big.height) // 2))
    return out


def mod_icon(item):
    """The mod's icon: the totem with a shadow on a ground of eight flat bands (as the game's example mods have)."""
    ground = Image.new("RGBA", (256, 256))
    top, bottom = (104, 118, 62), (38, 54, 34)
    for i in range(8):
        c = tuple(round(top[k] + (bottom[k] - top[k]) * i / 7) for k in range(3)) + (255,)
        ground.paste(c, (0, i * 32, 256, i * 32 + 32))
    big = item.resize((240, 240), Image.NEAREST)
    shadow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    shadow.putalpha(big.split()[3].point(lambda v: 110 if v > 40 else 0))
    ground.alpha_composite(shadow, (14, 14))
    ground.alpha_composite(big, (8, 8))
    return ground.convert("RGB")


def grass(model, half=64, shown=None):
    """A square of ground for the previews, 32 texels a metre, with the totem's shadow on it."""
    rng = np.random.default_rng(3)
    pal = np.array(ramp((92, 124, 60), 5), np.float32)
    n = half * 2
    tex = pal[rng.choice([1, 2, 2, 2, 3], size=(n, n))]
    c = (np.arange(n) - half + 0.5)
    ox, oz = np.meshgrid(c, c)                              # texel middles; row = z, column = x
    origin = np.stack([ox, np.full_like(ox, 0.01), oz], -1)
    shade = np.zeros((n, n), bool)
    for lo, hi in model.boxes if shown is None else shown:
        t0 = (np.array(lo, float) - origin) / LIGHT
        t1 = (np.array(hi, float) - origin) / LIGHT
        near, far = np.minimum(t0, t1).max(-1), np.maximum(t0, t1).min(-1)
        shade |= (near < far) & (far > 0)
    tex[shade] *= 0.68
    pts = np.array([(-half, 0, half), (half, 0, half), (half, 0, -half), (-half, 0, -half)], float) * T
    return [(pts, [(0, n), (n, n), (n, 0), (0, 0)], tex)]


def shot(model, tex, cam, w, h, focal, show=None, sky=(150, 184, 214)):
    ss = 2
    faces = [(p, uv, tex.astype(np.float32)) for p, uv, tex in faces_of(model, tex, show)] + grass(model)
    img, hit = draw(faces, cam, w * ss, h * ss, focal=focal * ss)
    img[~hit] = sky
    img = np.clip(img, 0, 255).reshape(h, ss, w, ss, 3).mean((1, 3))
    return Image.fromarray(img.astype(np.uint8), "RGB")


def previews(model, tex, item, folder):
    os.makedirs(folder, exist_ok=True)
    everything = None
    lapsed = ["Body"]
    middle = (0, 0.82, 0)
    # From the front and a little to the side, close.
    shot(model, tex, camera(32, 14, middle, 3.4), 720, 960, 1500).save(os.path.join(folder, "totem_front_3-4.png"))
    shot(model, tex, camera(212, 14, middle, 3.4), 720, 960, 1500).save(os.path.join(folder, "totem_back_3-4.png"))
    shot(model, tex, camera(32, 14, middle, 3.4), 720, 960, 1500, lapsed).save(os.path.join(folder, "totem_lapsed_body_only.png"))
    # As a player standing 2.5 m from it sees it (eyes at 1.6 m, 60 degrees up and down).
    eye = np.array([1.1, 1.6, 2.25])
    look = np.array([0, 0.85, 0]) - eye
    d = np.linalg.norm(look)
    el = np.degrees(np.arcsin(-look[1] / d))
    az = np.degrees(np.arctan2(eye[0], eye[2]))
    shot(model, tex, camera(az, el, (0, 0.85, 0), d), 1280, 720, 360 / np.tan(np.radians(30))).save(
        os.path.join(folder, "totem_at_2.5m.png"))
    # And from 8 m: does it still read?
    shot(model, tex, camera(25, 8, (0, 0.9, 0), 8.0), 1280, 720, 360 / np.tan(np.radians(30))).save(
        os.path.join(folder, "totem_at_8m.png"))
    # The texture and the icons, large.
    t = Image.fromarray(tex, "RGB")
    sheet = Image.new("RGB", (t.width * 4 + 256 * 2 + 48, max(t.height * 4, 256) + 32), (70, 74, 82))
    sheet.paste(t.resize((t.width * 4, t.height * 4), Image.NEAREST), (16, 16))
    sheet.paste(item, (t.width * 4 + 32, 16), item)
    sheet.paste(mod_icon(item), (t.width * 4 + 32 + 256, 16))
    sheet.save(os.path.join(folder, "totem_texture_and_icons.png"))


def main():
    model = build()
    tex = model.pack()
    os.makedirs(os.path.join(OUT, "Model"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "icons"), exist_ok=True)
    Image.fromarray(tex, "RGB").save(os.path.join(OUT, "Model", "totem.png"))
    model.write_obj(os.path.join(OUT, "Model", "totem.obj"), tex.shape[0])
    item = icon(model, tex)
    item.save(os.path.join(OUT, "icons", "claim_totem.png"))
    mod_icon(item).save(os.path.join(OUT, "icon.png"))

    lo, hi = model.size()
    print("texture %d x %d, %d faces" % (TW, tex.shape[0], len(model.quads)))
    print("size %.4f x %.4f x %.4f m (x, y, z), from %s to %s" % (*(hi - lo), lo.round(4), hi.round(4)))
    names = []
    for q in model.quads:
        if q[0] not in names:
            names.append(q[0])
            a, b = model.size(q[0])
            print("  %-9s %s .. %s" % (q[0], a.round(4), b.round(4)))
    flicker = model.same_plane()
    print("faces in one plane:", flicker or "none")
    if len(sys.argv) > 1:
        previews(model, tex, item, sys.argv[1])
        print("previews in", sys.argv[1])


if __name__ == "__main__":
    main()
