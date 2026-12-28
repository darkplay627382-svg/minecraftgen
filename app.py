import ctypes
import math
import random
from fastapi import FastAPI, Query

app = FastAPI()

lib = ctypes.CDLL("/usr/local/lib/libcubiomes.so")
MC_1_21 = 28

class Generator(ctypes.Structure):
    _fields_ = [("_data", ctypes.c_byte * 65536)]

class Pos(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("z", ctypes.c_int)]

lib.setupGenerator.argtypes = [ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_uint32]
lib.applySeed.argtypes = [ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_uint64]
lib.getBiomeAt.argtypes = [ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
lib.getBiomeAt.restype = ctypes.c_int
lib.getStructurePos.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_int, ctypes.c_int, ctypes.POINTER(Pos)]
lib.getStructurePos.restype = ctypes.c_int
lib.isViableStructurePos.argtypes = [ctypes.c_int, ctypes.POINTER(Generator), ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
lib.isViableStructurePos.restype = ctypes.c_int

CACHE = {}
STRUCT_CACHE = {}

def get_gen(seed: int):
    if seed not in CACHE:
        if len(CACHE) > 6:
            CACHE.clear()
            STRUCT_CACHE.clear()
        g = Generator()
        lib.setupGenerator(ctypes.byref(g), MC_1_21, 0)
        lib.applySeed(ctypes.byref(g), 0, ctypes.c_uint64(seed & 0xFFFFFFFFFFFFFFFF))
        CACHE[seed] = g
        STRUCT_CACHE[seed] = find_vanilla_structures(g, seed)
    return CACHE[seed], STRUCT_CACHE[seed]

def find_vanilla_structures(g, seed: int):
    found = []
    u_seed = ctypes.c_uint64(seed & 0xFFFFFFFFFFFFFFFF)
    for stype in (1, 2, 3, 4, 5, 17):
        for reg_z in (-1, 0):
            for reg_x in (-1, 0):
                pos = Pos()
                if lib.getStructurePos(stype, MC_1_21, u_seed, reg_x, reg_z, ctypes.byref(pos)):
                    if -120 <= pos.x <= 120 and -120 <= pos.z <= 120:
                        if lib.isViableStructurePos(stype, ctypes.byref(g), pos.x, pos.z, 0):
                            found.append((stype, pos.x, pos.z))
    return found

BIOME_DATA = {
    0:   ("SA", "SA", None,  0,  48, 30),
    1:   ("G",  "DR", "OAK", 4,  66, 140),
    2:   ("SA", "SA", None,  0,  67, 15),
    3:   ("S",  "S",  "SPR", 6,  86, 40),
    4:   ("G",  "DR", "OAK", 18, 69, 120),
    5:   ("PZ", "DR", "SPR", 18, 70, 90),
    6:   ("G",  "DR", "SWP", 10, 62, 130),
    7:   ("SA", "DR", None,  0,  57, 40),
    10:  ("SN", "DR", None,  0,  49, 0),
    11:  ("IC", "DR", None,  0,  58, 0),
    12:  ("SN", "DR", "SPR", 3,  66, 0),
    14:  ("MY", "DR", None,  0,  68, 20),
    16:  ("SA", "SA", None,  0,  63, 0),
    21:  ("G",  "DR", "JNG", 22, 71, 220),
    24:  ("GV", "SA", None,  0,  42, 20),
    27:  ("G",  "DR", "BIR", 18, 68, 120),
    29:  ("G",  "DR", "DRK", 22, 69, 90),
    30:  ("SN", "DR", "SPR", 14, 69, 0),
    32:  ("PZ", "DR", "SPR", 20, 71, 80),
    35:  ("G",  "DR", "ACA", 9,  68, 150),
    37:  ("RS", "TC", None,  0,  75, 10),
    38:  ("OT", "TC", "OAK", 7,  78, 20),
    182: ("SN", "S",  None,  0,  98, 0),
    183: ("SN", "S",  None,  0,  95, 0),
    184: ("S",  "S",  None,  0,  92, 0),
    185: ("G",  "DR", "CHR", 16, 73, 180),
    186: ("G",  "DR", "MNG", 18, 62, 120),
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
    def l(a, b, t):
        return a + t * (b - a)
    x00 = l(hash3(x0, y0, z0, seed), hash3(x0 + 1, y0, z0, seed), fx)
    x10 = l(hash3(x0, y0 + 1, z0, seed), hash3(x0 + 1, y0 + 1, z0, seed), fx)
    x01 = l(hash3(x0, y0, z0 + 1, seed), hash3(x0 + 1, y0, z0 + 1, seed), fx)
    x11 = l(hash3(x0, y0 + 1, z0 + 1, seed), hash3(x0 + 1, y0 + 1, z0 + 1, seed), fx)
    return l(l(x00, x10, fy), l(x01, x11, fy), fz)
def sample_anchor_height(g, ax, az):
    total = 0.0
    for dz in (-12, -6, 0, 6, 12):
        for dx in (-12, -6, 0, 6, 12):
            bid = lib.getBiomeAt(ctypes.byref(g), 1, ax + dx, 64, az + dz)
            total += BIOME_DATA.get(bid, ("G", "DR", "OAK", 6, 67, 100))[4]
    return total / 25.0

def set_cell(grid, lx, y, lz, code, only_air=False):
    if 0 <= lx < 16 and 0 <= lz < 16 and -64 <= y <= 119:
        if not only_air or grid[lz][lx][y + 64] == "A":
            grid[lz][lx][y + 64] = code

def place_tree(grid, lx, lz, h, ttype, rng):
    if ttype in ("OAK", "BIR", "SWP"):
        log = "BL" if ttype == "BIR" else "OL"
        leaf = "BV" if ttype == "BIR" else "OV"
        th = rng.randint(4, 6)
        for dy in range(th - 2, th + 2):
            rad = 2 if dy <= th - 1 else 1
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if rad == 2 and abs(dx) == 2 and abs(dz) == 2 and (dy == th - 1 or rng.random() < 0.5):
                        continue
                    set_cell(grid, lx + dx, h + dy, lz + dz, leaf, only_air=True)
        for dy in range(1, th + 1):
            set_cell(grid, lx, h + dy, lz, log)
    elif ttype == "SPR":
        th = rng.randint(6, 9)
        for dy in range(2, th + 2):
            rad = 2 if dy in (3, 4, 6) else (1 if dy < th + 1 else 0)
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if abs(dx) + abs(dz) <= rad + 1 and not (rad == 2 and abs(dx) == 2 and abs(dz) == 2):
                        set_cell(grid, lx + dx, h + dy, lz + dz, "SV", only_air=True)
        for dy in range(1, th + 1):
            set_cell(grid, lx, h + dy, lz, "SL")
    elif ttype == "ACA":
        th = rng.randint(5, 6)
        for dy in range(1, th):
            set_cell(grid, lx, h + dy, lz, "AL")
        ox, oz = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        set_cell(grid, lx + ox, h + th, lz + oz, "AL")
        for dz in range(-2, 3):
            for dx in range(-2, 3):
                if abs(dx) + abs(dz) <= 3:
                    set_cell(grid, lx + ox + dx, h + th + 1, lz + oz + dz, "AV", only_air=True)
        for dz in range(-1, 2):
            for dx in range(-1, 2):
                set_cell(grid, lx + ox + dx, h + th + 2, lz + oz + dz, "AV", only_air=True)
    elif ttype == "CHR":
        th = rng.randint(5, 7)
        for dy in range(1, th + 1):
            set_cell(grid, lx, h + dy, lz, "CLG")
        for dy in range(th - 1, th + 3):
            rad = 2 if dy <= th + 1 else 1
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if abs(dx) + abs(dz) <= rad + 1:
                        set_cell(grid, lx + dx, h + dy, lz + dz, "CLV", only_air=True)
    elif ttype == "DRK":
        th = rng.randint(6, 8)
        for dy in range(th - 1, th + 2):
            rad = 3 if dy <= th else 2
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if abs(dx) + abs(dz) <= rad + 1:
                        set_cell(grid, lx + dx, h + dy, lz + dz, "DV", only_air=True)
        for dy in range(1, th + 1):
            for dz in (0, 1):
                for dx in (0, 1):
                    set_cell(grid, lx + dx, h + dy, lz + dz, "DL")
    elif ttype in ("JNG", "MNG"):
        log = "ML" if ttype == "MNG" else "JL"
        leaf = "MV" if ttype == "MNG" else "JV"
        th = rng.randint(6, 10)
        for dy in range(th - 1, th + 2):
            rad = 2 if dy <= th else 1
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    if abs(dx) + abs(dz) <= rad + 1:
                        set_cell(grid, lx + dx, h + dy, lz + dz, leaf, only_air=True)
        for dy in range(1, th + 1):
            set_cell(grid, lx, h + dy, lz, log)
def place_structures_in_chunk(grid, surf_h, wx0, wz0, structures):
    for stype, sx, sz in structures:
        if not (wx0 - 8 <= sx <= wx0 + 23 and wz0 - 8 <= sz <= wz0 + 23):
            continue
        cx_l, cz_l = sx - wx0, sz - wz0
        if not (0 <= cx_l < 16 and 0 <= cz_l < 16):
            continue
        bh = surf_h[cz_l][cx_l]
        if stype == 17:
            for dz in range(-3, 4):
                for dx in range(-3, 4):
                    lx, lz = cx_l + dx, cz_l + dz
                    if 0 <= lx < 16 and 0 <= lz < 16:
                        h = surf_h[lz][lx]
                        set_cell(grid, lx, h, lz, "MG" if (dx + dz) % 3 == 0 else "NR")
            for dx in range(-1, 3):
                for dy in range(1, 6):
                    if dx in (-1, 2) or dy in (1, 5):
                        set_cell(grid, cx_l + dx, bh + dy, cz_l, "COB" if (dx + dy) % 3 == 0 else "OB")
                    else:
                        set_cell(grid, cx_l + dx, bh + dy, cz_l, "A")
            set_cell(grid, cx_l + 3, bh + 1, cz_l, "GB")
            set_cell(grid, cx_l - 2, bh + 1, cz_l, "CH")
        elif stype == 5:
            for dz in range(-2, 3):
                for dx in range(-2, 3):
                    set_cell(grid, cx_l + dx, bh, cz_l + dz, "CB")
                    for dy in range(1, 4):
                        if abs(dx) == 2 or abs(dz) == 2:
                            if dx == 0 and dz == -2 and dy in (1, 2):
                                set_cell(grid, cx_l + dx, bh + dy, cz_l + dz, "A")
                            elif abs(dx) == 2 and abs(dz) == 2:
                                set_cell(grid, cx_l + dx, bh + dy, cz_l + dz, "OL")
                            else:
                                set_cell(grid, cx_l + dx, bh + dy, cz_l + dz, "PLK")
                        else:
                            set_cell(grid, cx_l + dx, bh + dy, cz_l + dz, "A")
                    set_cell(grid, cx_l + dx, bh + 4, cz_l + dz, "PLK")
            set_cell(grid, cx_l + 1, bh + 1, cz_l + 1, "CH")
            set_cell(grid, cx_l - 1, bh + 1, cz_l + 1, "CRF")
        elif stype == 1:
            for step_y in range(0, 6):
                rad = 6 - step_y
                for dz in range(-rad, rad + 1):
                    for dx in range(-rad, rad + 1):
                        is_edge = abs(dx) == rad or abs(dz) == rad
                        set_cell(grid, cx_l + dx, bh + step_y, cz_l + dz, "SND" if is_edge else "A")
            set_cell(grid, cx_l, bh, cz_l, "OT")
            set_cell(grid, cx_l + 1, bh + 1, cz_l, "CH")

def build_chunk_grid(g, structures, cx, cz, seed):
    wx0, wz0 = cx * 16, cz * 16
    anchors = [[sample_anchor_height(g, wx0 + gx * 4, wz0 + gz * 4) for gx in range(5)] for gz in range(5)]
    grid = [[None for _ in range(16)] for _ in range(16)]
    surf_h = [[64 for _ in range(16)] for _ in range(16)]
    rng = random.Random(seed ^ (cx * 341873128712 + cz * 132897987541))
    tree_spots = []

    for lz in range(16):
        gz = lz // 4
        fz = (lz % 4) / 4.0
        for lx in range(16):
            gx = lx // 4
            fx = (lx % 4) / 4.0
            wx = wx0 + lx
            wz = wz0 + lz
            h00, h10 = anchors[gz][gx], anchors[gz][gx + 1]
            h01, h11 = anchors[gz + 1][gx], anchors[gz + 1][gx + 1]
            base_h = (h00 * (1 - fx) + h10 * fx) * (1 - fz) + (h01 * (1 - fx) + h11 * fx) * fz
            hills = noise3d(wx * 0.018, 0, wz * 0.018, seed) * 6.5 + noise3d(wx * 0.05, 0, wz * 0.05, seed + 555) * 1.8
            h = max(40, min(114, round(base_h + hills)))
            surf_h[lz][lx] = h

            biome_id = lib.getBiomeAt(ctypes.byref(g), 1, wx, h, wz)
            surf, sub, tree_type, tree_chance, _, flora_chance = BIOME_DATA.get(biome_id, ("G", "DR", "OAK", 6, 67, 100))

            if 62 <= h <= 64 and surf == "G":
                surf, sub = "SA", "SA"
            elif h < 62:
                surf = "CL" if biome_id in (6, 7) else "GV"
                sub = "DR" if surf == "CL" else "SA"

            col = ["A"] * 184
            col[0] = "B"
            for y in range(-63, 0):
                col[y + 64] = "D"
            for y in range(0, h - 3):
                col[y + 64] = "S"

            for y in range(-60, h - 4):
                vn = noise3d(wx * 0.09, y * 0.09, wz * 0.09, seed + 444)
                if y >= 0:
                    if vn > 0.58: col[y + 64] = "GR"
                    elif vn < -0.58: col[y + 64] = "DI"
                    elif 0.28 < vn < 0.36: col[y + 64] = "AN"
                elif vn > 0.55:
                    col[y + 64] = "TU"

                r_ore = hash3(wx, y, wz, seed + 777)
                if r_ore > 0.962:
                    if y < -16 and r_ore > 0.991: col[y + 64] = "DDO"
                    elif y < 0 and r_ore > 0.985: col[y + 64] = "DGO" if y < -10 else "DRO"
                    elif -20 <= y <= 20 and r_ore > 0.986: col[y + 64] = "LO"
                    elif 0 <= y <= 52 and r_ore > 0.981: col[y + 64] = "IO"
                    elif 15 <= y <= 65 and r_ore > 0.980: col[y + 64] = "CU"
                    elif y > 10 and r_ore > 0.974: col[y + 64] = "CO"

            for y in range(h - 3, h):
                col[y + 64] = sub
            col[h + 64] = surf

            if h < 62:
                for y in range(h + 1, 63):
                    col[y + 64] = "W"
                if biome_id in (10, 11):
                    col[62 + 64] = "IC"
                elif h + 1 < 62 and rng.randint(1, 1000) <= flora_chance:
                    col[h + 1 + 64] = "SGR"
            else:
                if surf == "SA" and biome_id == 2 and rng.randint(1, 1000) <= 12:
                    for cy in range(1, rng.randint(2, 3) + 1):
                        if h + cy < 118:
                            col[h + cy + 64] = "CAC"
                elif surf in ("G", "PZ") and h + 1 < 118 and rng.randint(1, 1000) <= flora_chance:
                    fl_roll = rng.randint(1, 100)
                    if fl_roll <= 72: col[h + 1 + 64] = "SGR"
                    elif fl_roll <= 86: col[h + 1 + 64] = "DAN"
                    elif fl_roll <= 98: col[h + 1 + 64] = "POP"
                    else: col[h + 1 + 64] = "PMP"

            grot = noise3d(wx * 0.018, 0, wz * 0.018, seed + 9127)
            if grot > 0.15:
                dome = round((grot - 0.15) * 24)
                cf = max(-62, -34 - round(dome * 0.7))
                cc = min(-6, -34 + dome)
                for y in range(cf, cc + 1):
                    col[y + 64] = "A"
                if cf <= -55:
                    for y in range(-62, -54):
                        col[y + 64] = "L"

            sp1 = abs(noise3d(wx * 0.015, 10, wz * 0.015, seed + 3491))
            if sp1 < 0.13:
                cy = round(38 + noise3d(wx * 0.008, 50, wz * 0.008, seed + 15731) * 30)
                r = round(4.5 * (1 - (sp1 / 0.135) ** 2))
                if r >= 1:
                    sb = max(-20, cy - r)
                    st = min(h - 4, cy + r)
                    for y in range(sb, st + 1):
                        if -63 <= y <= 118:
                            col[y + 64] = "A"

            grid[lz][lx] = col
            if 3 <= lx <= 12 and 3 <= lz <= 12 and h >= 65 and tree_type and surf in ("G", "PZ"):
                if rng.randint(1, 1000) <= tree_chance:
                    tree_spots.append((lx, lz, h, tree_type))

    for lx, lz, h, ttype in tree_spots:
        place_tree(grid, lx, lz, h, ttype, rng)

    place_structures_in_chunk(grid, surf_h, wx0, wz0, structures)
    return grid

@app.get("/")
@app.get("/ping")
def ping():
    return {"ok": 1}

@app.get("/chunk")
def get_chunk(seed: int = Query(884215), cx: int = Query(0), cz: int = Query(0), z0: int = Query(0), z1: int = Query(3)):
    g, structures = get_gen(seed)
    grid = build_chunk_grid(g, structures, cx, cz, seed)
    wx0, wz0 = cx * 16, cz * 16
    segments = []
    for lz in range(z0, z1 + 1):
        for lx in range(16):
            wx, wz = wx0 + lx, wz0 + lz
            col = grid[lz][lx]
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

