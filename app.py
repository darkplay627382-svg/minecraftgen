import ctypes
import math
import random
from fastapi import FastAPI, Query

app = FastAPI()

lib = ctypes.CDLL("/usr/local/lib/libcubiomes.so")
MC_1_21 = 28

class Generator(ctypes.Structure):
    _fields_ = [("_data", ctypes.c_byte * 65536)]

lib.setupGenerator.argtypes = [ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_uint32]
lib.applySeed.argtypes = [ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_uint64]
lib.getBiomeAt.argtypes = [ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
lib.getBiomeAt.restype = ctypes.c_int

CACHE = {}

def get_gen(seed: int):
    if seed not in CACHE:
        if len(CACHE) > 8:
            CACHE.clear()
        g = Generator()
        lib.setupGenerator(ctypes.byref(g), MC_1_21, 0)
        lib.applySeed(ctypes.byref(g), 0, ctypes.c_uint64(seed & 0xFFFFFFFFFFFFFFFF))
        CACHE[seed] = g
    return CACHE[seed]

# ID биомов Cubiomes -> (поверхность, подпочва, дерево, шанс_дерева, базовая_высота)
BIOME_DATA = {
    0:   ("SA", "SA", None,  0,  48),  # ocean
    1:   ("G",  "DR", "OL",  6,  66),  # plains
    2:   ("SA", "SA", None,  0,  67),  # desert
    3:   ("S",  "S",  "SL",  8,  88),  # windswept_hills
    4:   ("G",  "DR", "OL",  22, 69),  # forest
    5:   ("PZ", "DR", "SL",  22, 70),  # taiga
    6:   ("G",  "DR", "OL",  14, 62),  # swamp
    7:   ("SA", "DR", None,  0,  57),  # river
    10:  ("SN", "DR", None,  0,  49),  # frozen_ocean
    11:  ("IC", "DR", None,  0,  58),  # frozen_river
    12:  ("SN", "DR", "SL",  6,  66),  # snowy_plains
    14:  ("MY", "DR", None,  0,  68),  # mushroom_fields
    16:  ("SA", "SA", None,  0,  63),  # beach
    21:  ("G",  "DR", "JL",  28, 71),  # jungle
    24:  ("GV", "SA", None,  0,  42),  # deep_ocean
    27:  ("G",  "DR", "BL",  22, 68),  # birch_forest
    29:  ("G",  "DR", "DL",  30, 69),  # dark_forest
    30:  ("SN", "DR", "SL",  18, 69),  # snowy_taiga
    32:  ("PZ", "DR", "SL",  24, 71),  # old_growth_pine_taiga
    35:  ("G",  "DR", "AL",  14, 68),  # savanna
    37:  ("RS", "TC", None,  0,  75),  # badlands
    38:  ("OT", "TC", "OL",  10, 78),  # wooded_badlands
    182: ("SN", "S",  None,  0, 102),  # jagged_peaks
    183: ("SN", "S",  None,  0,  98),  # frozen_peaks
    184: ("S",  "S",  None,  0,  95),  # stony_peaks
    185: ("G",  "DR", "CLG", 22, 74),  # cherry_grove
    186: ("G",  "DR", "ML",  22, 62),  # mangrove_swamp
}

def hash3(ix, iy, iz, seed):
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0x7FFFFFFF) / 1073741824.0 - 1.0

def noise3d(x, y, z, seed):
    x0, y0, z0 = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - x0, y - y0, z - z0
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    fz = fz * fz * (3 - 2 * fz)
    def l(a, b, t): return a + t * (b - a)
    x00 = l(hash3(x0, y0, z0, seed), hash3(x0 + 1, y0, z0, seed), fx)
    x10 = l(hash3(x0, y0 + 1, z0, seed), hash3(x0 + 1, y0 + 1, z0, seed), fx)
    x01 = l(hash3(x0, y0, z0 + 1, seed), hash3(x0 + 1, y0, z0 + 1, seed), fx)
    x11 = l(hash3(x0, y0 + 1, z0 + 1, seed), hash3(x0 + 1, y0 + 1, z0 + 1, seed), fx)
    return l(l(x00, x10, fy), l(x01, x11, fy), fz)

def get_smoothed_height(g, wx, wz, seed):
    total_h = 0.0
    for dz in (-4, 0, 4):
        for dx in (-4, 0, 4):
            bid = lib.getBiomeAt(ctypes.byref(g), 1, wx + dx, 64, wz + dz)
            total_h += BIOME_DATA.get(bid, ("G", "DR", "OL", 8, 67))[4]
    base_h = total_h / 9.0
    hills = noise3d(wx * 0.02, 0, wz * 0.02, seed) * 6.0 + noise3d(wx * 0.06, 0, wz * 0.06, seed + 555) * 2.0
    return max(40, min(115, round(base_h + hills)))

@app.get("/")
@app.get("/ping")
def ping():
    return {"ok": 1}

@app.get("/chunk")
def get_chunk(seed: int = Query(884215), cx: int = Query(0), cz: int = Query(0), z0: int = Query(0), z1: int = Query(3)):
    g = get_gen(seed)
    wx0, wz0 = cx * 16, cz * 16
    segments = []
    rng = random.Random(seed ^ (cx * 341873128712 + cz * 132897987541))

    for lz in range(16):
        for lx in range(16):
            wx = wx0 + lx
            wz = wz0 + lz
            h = get_smoothed_height(g, wx, wz, seed)
            biome_id = lib.getBiomeAt(ctypes.byref(g), 1, wx, h, wz)
            surf, sub, tree_log, tree_chance, _ = BIOME_DATA.get(biome_id, ("G", "DR", "OL", 8, 67))

            if h < 62:
                surf = "CL" if biome_id in (6, 7) else "GV"
                sub = "DR" if surf == "CL" else "SA"

            do_tree = (h >= 65 and tree_log and surf in ("G", "PZ") and rng.randint(1, 1000) <= tree_chance)
            th = rng.randint(4, 6) if do_tree else 0

            if not (z0 <= lz <= z1):
                continue

            col = ["A"] * 184
            col[0] = "B"
            for y in range(-63, 0):
                col[y + 64] = "D"
            for y in range(0, h - 3):
                col[y + 64] = "S"
            for y in range(h - 3, h):
                col[y + 64] = sub
            col[h + 64] = surf

            if h < 62:
                for y in range(h + 1, 63):
                    col[y + 64] = "W"
                if biome_id in (10, 11):
                    col[62 + 64] = "IC"

            grot = noise3d(wx * 0.018, 0, wz * 0.018, seed + 9127)
            if grot > 0.14:
                dome = round((grot - 0.14) * 26)
                cf = max(-62, -34 - round(dome * 0.7))
                cc = min(-6, -34 + dome)
                for y in range(cf, cc + 1):
                    col[y + 64] = "A"
                if cf <= -55:
                    for y in range(-62, -54):
                        col[y + 64] = "L"

            sp1 = abs(noise3d(wx * 0.015, 10, wz * 0.015, seed + 3491))
            if sp1 < 0.14:
                cy = round(38 + noise3d(wx * 0.008, 50, wz * 0.008, seed + 15731) * 32)
                r = round(5 * (1 - (sp1 / 0.145) ** 2))
                if r >= 1:
                    sb = max(-20, cy - r)
                    st = min(h + 2 if h >= 69 else h - 5, cy + r)
                    if h >= 69 and st >= h - 2:
                        st = h + 2
                    for y in range(sb, st + 1):
                        if -63 <= y <= 118:
                            col[y + 64] = "A"

            if do_tree and col[h + 64] in ("G", "PZ"):
                leaf = tree_log[:-1] + "V" if len(tree_log) == 2 else tree_log[:-2] + "LV"
                for ty in range(1, th + 1):
                    if h + ty < 118:
                        col[h + ty + 64] = tree_log
                if h + th + 1 < 118:
                    col[h + th + 1 + 64] = leaf

            cur = col[0]
            start_y = -64
            for idx in range(1, 184):
                if col[idx] != cur:
                    if cur != "A":
                        segments.append([wx, wz, start_y, idx - 65, cur])
                    cur = col[idx]
                    start_y = idx - 64
            if cur != "A":
                segments.append([wx, wz, start_y, 119, cur])

    return {"cx": cx, "cz": cz, "z0": z0, "z1": z1, "segs": segments}

