"""The Factions mod's icon (the picture in the game's mod list and on its website), 256 px.

    python tools/mod_icon.py            writes Factions/icon.png
    python tools/mod_icon.py <folder>   also a sheet there, at 256 and 64 px, to judge it by

Made as the game's example mods have theirs (Tools/ModIcons/example_icons.py in the game project): one picture
drawn by hand on 32 px, scaled up by whole pixels, with a shadow on a ground of eight flat bands. The picture is
the claim totem on its own piece of land, a faction's flag on each side of it. No letters.

(The totem's model, texture and item icon are tools/totem.py's.)

Needs Python 3 with Pillow.
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Factions", "icon.png")
SIZE = 256
GROUND = ((112, 178, 206), (40, 92, 138))       # open sky: lighter than any of the example mods' grounds
EDGE = (30, 26, 36, 255)


def scaled(im, size):
    return im.resize((size, size), Image.NEAREST)


def ground(top, bottom):
    """A flat two-tone ground in 8 px steps (pixel look, no smooth gradient)."""
    im = Image.new("RGBA", (SIZE, SIZE))
    d = ImageDraw.Draw(im)
    bands = 8
    for i in range(bands):
        t = i / (bands - 1)
        c = tuple(round(top[k] + (bottom[k] - top[k]) * t) for k in range(3)) + (255,)
        d.rectangle([0, i * SIZE // bands, SIZE, (i + 1) * SIZE // bands], fill=c)
    return im


def shadow(im, alpha=110):
    """The picture as a dark shape, to put under it."""
    a = im.split()[3].point(lambda v: alpha if v > 40 else 0)
    s = Image.new("RGBA", im.size, (0, 0, 0, 0))
    s.putalpha(a)
    return s


def put(base, im, x, y, drop=6):
    base.alpha_composite(shadow(im), (x + drop, y + drop))
    base.alpha_composite(im, (x, y))


def outlined(im):
    """The picture with the dark outline round it (the four neighbours of every drawn pixel)."""
    mask = im.split()[3].point(lambda v: 255 if v else 0)
    near = mask.copy()
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        moved = Image.new("L", mask.size, 0)
        moved.paste(mask, (dx, dy))
        near = ImageChops.lighter(near, moved)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(EDGE, (0, 0), near)
    out.alpha_composite(im)
    return out


def land_art():
    """A piece of land: grass on top, earth under it."""
    s = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    grass, grass_light, grass_dark = (104, 164, 66, 255), (150, 204, 88, 255), (66, 122, 56, 255)
    earth, earth_dark = (126, 86, 54, 255), (88, 58, 44, 255)
    d.ellipse([1, 23, 30, 30], fill=earth_dark)
    d.ellipse([1, 22, 30, 29], fill=earth)
    d.ellipse([1, 21, 30, 27], fill=grass_dark)
    d.ellipse([1, 21, 30, 26], fill=grass)
    d.line([(9, 21), (22, 21)], fill=grass_light)
    d.line([(5, 22), (8, 22)], fill=grass_light)
    d.line([(23, 22), (26, 22)], fill=grass_light)
    for x, y in ((6, 25), (9, 24), (23, 25), (25, 24), (13, 27), (19, 27)):     # tufts
        d.point((x, y), fill=grass_dark)
    for x, y in ((9, 28), (16, 29), (21, 28)):                                  # stones in the earth
        d.point((x, y), fill=earth_dark)
    return outlined(s)


def flag(d, pole, top, foot, side, cloth, cloth_light, cloth_dark):
    """A pole with a swallow-tailed flag flying to `side` (1 right, -1 left)."""
    wood, wood_dark = (176, 132, 84, 255), (120, 84, 56, 255)
    d.line([(pole, top), (pole, foot)], fill=wood)
    d.line([(pole, top + 8), (pole, foot)], fill=wood_dark)
    for row, length in enumerate((5, 5, 4, 3, 4, 5, 5)):
        y = top + 1 + row
        colour = cloth_light if row < 2 else cloth if row < 5 else cloth_dark
        d.line([(pole + side, y), (pole + side * length, y)], fill=colour)
    d.point((pole, top - 1), fill=(244, 206, 96, 255))      # a knob on top


def totem_art():
    """The claim totem between two flags, seen from the front."""
    s = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    wood, wood_light, wood_dark, cut = (132, 92, 58, 255), (170, 124, 78, 255), (94, 62, 46, 255), (58, 38, 34, 255)
    chalk = (236, 228, 204, 255)
    red, red_light, red_dark = (204, 54, 44, 255), (240, 104, 80, 255), (146, 34, 40, 255)
    gold, gold_light, gold_dark = (240, 184, 60, 255), (255, 226, 130, 255), (192, 122, 40, 255)
    stone, stone_light, stone_dark, joint = (146, 142, 140, 255), (190, 188, 184, 255), (106, 102, 106, 255), (70, 66, 74, 255)
    niche, plank, plank_dark = (40, 36, 44, 255), (214, 180, 122, 255), (160, 122, 80, 255)

    flag(d, 3, 10, 24, 1, red, red_light, red_dark)
    flag(d, 28, 10, 24, -1, gold, gold_light, gold_dark)

    # The base: a cap slab over squared stones, the niche for the upkeep in its front.
    d.rectangle([10, 20, 21, 26], fill=stone)
    d.rectangle([10, 20, 21, 20], fill=stone_light)
    d.rectangle([10, 22, 21, 22], fill=stone_dark)          # the slab's shadow
    d.line([(21, 21), (21, 26)], fill=stone_dark)
    d.line([(10, 21), (10, 25)], fill=stone_light)
    d.rectangle([10, 26, 21, 26], fill=stone_dark)
    for x, y in ((12, 24), (19, 24), (11, 25), (20, 25)):
        d.point((x, y), fill=joint)
    d.rectangle([14, 22, 17, 25], fill=niche)
    d.rectangle([14, 24, 15, 25], fill=plank)               # what it is stocked with: planks and a stone
    d.rectangle([14, 25, 15, 25], fill=plank_dark)
    d.rectangle([16, 25, 17, 25], fill=stone_light)
    d.point((17, 24), fill=stone_light)

    # The post, with two cuts like low gables.
    d.rectangle([13, 11, 18, 19], fill=wood)
    d.line([(13, 11), (13, 19)], fill=wood_light)
    d.line([(18, 11), (18, 19)], fill=wood_dark)
    for y0 in (13, 16):
        for x in range(13, 19):
            y = y0 + (1 if x in (13, 18) else 0)
            d.point((x, y), fill=cut)
            d.point((x, y + 1), fill=wood_light)
    d.rectangle([13, 19, 18, 19], fill=wood_dark)

    # The head: a chalked line with teeth under it, a groove round the middle.
    d.rectangle([12, 2, 19, 8], fill=wood)
    d.rectangle([12, 2, 19, 2], fill=wood_light)
    d.line([(12, 3), (12, 8)], fill=wood_light)
    d.line([(19, 3), (19, 8)], fill=wood_dark)
    d.rectangle([12, 3, 19, 3], fill=chalk)
    for x in (13, 15, 16, 18):
        d.point((x, 4), fill=chalk)
    d.rectangle([13, 6, 18, 6], fill=cut)
    d.rectangle([13, 7, 18, 7], fill=wood_light)
    d.rectangle([12, 8, 19, 8], fill=wood_dark)

    # The cloth tied under the head, its two tails down the front.
    d.rectangle([12, 9, 19, 10], fill=red)
    d.rectangle([12, 9, 18, 9], fill=red_light)
    d.point((19, 10), fill=red_dark)
    d.rectangle([16, 11, 16, 14], fill=red)
    d.rectangle([17, 11, 17, 13], fill=red_dark)
    return outlined(s)


def mod_icon():
    im = ground(*GROUND)
    art = land_art()
    art.alpha_composite(totem_art())
    put(im, scaled(art, 224), 16, 16)
    return im.convert("RGB")


def sheet(im, folder):
    """The icon at its own size and at 64 px (as lists show it), on the website's dark page."""
    os.makedirs(folder, exist_ok=True)
    out = Image.new("RGB", (256 + 64 + 72, 256 + 48), (18, 22, 19))
    out.paste(im, (24, 24))
    out.paste(im.resize((64, 64), Image.LANCZOS), (256 + 48, 24))
    path = os.path.join(folder, "factions_mod_icon.png")
    out.save(path)
    return path


def main():
    im = mod_icon()
    im.save(OUT)
    print(OUT)
    if len(sys.argv) > 1:
        print(sheet(im, sys.argv[1]))


if __name__ == "__main__":
    main()
