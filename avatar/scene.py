"""Escena 3D del avatar: arma los campos de distancia a partir de un perfil.

Capas (cada una es un SDF; el color/material se decide por la capa más cercana):
skin, eyes, hair, brows, shirt, teeth, tongue, metal (aro), glasses.
Coordenadas de cabeza en unidades "altura de cabeza ~ 1".
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import sdf
from .profile import hex_to_rgb
from .sdf import F, box, capsule, ellipsoid, smax, smin, sphere, sub, torus

LAYERS = ["skin", "eyes", "hair", "brows", "shirt", "teeth", "tongue", "metal", "glasses", "hood"]
L = {name: i for i, name in enumerate(LAYERS)}
HEAD_PIVOT = (0.0, -0.45, -0.03)
PRINT_TOP = -1.0  # y de la fila superior del estampado
# Estampados originales (pixel-art). X = color del estampado.
PRINTS = {
    "robot": [  # un bot de datos sonriente
        "...X...",
        "...X...",
        ".XXXXX.",
        "XXoXoXX",
        ".XXXXX.",
        ".XoooX.",
        ".XXXXX.",
    ],
    "bars": [  # gráfico de barras
        ".......",
        ".....X.",
        ".....X.",
        "..X..X.",
        "..X.XX.",
        "X.X.XX.",
        "XXXXXXX",
    ],
}


@dataclass
class Pose:
    yaw: float = 0.0  # grados, + = gira a su izquierda (hacia la derecha de la imagen)
    pitch: float = 0.0  # + = mira arriba
    roll: float = 0.0
    mouth_open: float = 0.0  # 0..1
    mouth_wide: float = 0.0  # -1 (redondeada "o") .. +1 (ancha "i")
    smile: float | None = None  # None = usar mouth.default_smile
    blink: float = 0.0  # 0 abiertos .. 1 cerrados
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    brow: float = 0.0  # -1 fruncidas .. +1 levantadas


def _shade_ramp(t, a, b):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Scene:
    def __init__(self, prof: dict):
        self.prof = prof
        P = prof
        h = P["head"]
        self.w, self.hh, self.dd = h["width"], h["height"], h["depth"]
        self.col = {
            "skin": np.array(hex_to_rgb(P["skin"]["tone"]), F),
            "shadow": np.array(hex_to_rgb(P["skin"]["shadow_tint"]), F),
            "iris": np.array(hex_to_rgb(P["eyes"]["iris_color"]), F),
            "hair": np.array(hex_to_rgb(P["hair"]["color"]), F),
            "brow": np.array(hex_to_rgb(P["brows"]["color"]), F),
            "shirt": np.array(hex_to_rgb(P["body"]["shirt_color"]), F),
            "lip": np.array(hex_to_rgb(P["mouth"]["lip_color"]), F),
            "teeth": np.array(hex_to_rgb(P["mouth"]["teeth"]), F),
            "stubble": np.array(hex_to_rgb(P["facial_hair"]["color"]), F),
            "glasses": np.array(hex_to_rgb(P["glasses"]["color"]), F),
            "print": np.array(hex_to_rgb(P["body"]["print_color"]), F),
        }
        self._build_static()

    # ------------------------------------------------------------ geometría
    def _base_head(self, q):
        w, hh, dd = self.w, self.hh, self.dd
        ch = self.prof["head"]["chin"]
        jw = self.prof["head"]["jaw_width"]
        ck = self.prof["head"]["cheeks"]
        skull = ellipsoid(q, (0, 0.05, 0), (0.46 * w, 0.50 * hh, 0.47 * dd))
        jaw = ellipsoid(q, (0, -0.22 - 0.03 * ch, 0.05 * dd), (0.415 * w * jw, 0.28 + 0.04 * ch, 0.41 * dd))
        d = smin(skull, jaw, 0.20)
        qx = (np.abs(q[0]), q[1], q[2])
        cheek = sphere(qx, (0.29 * w, -0.14, 0.18 * dd), 0.18 * ck)
        d = smin(d, cheek, 0.12)
        chin = ellipsoid(q, (0, -0.45 - 0.05 * ch, 0.16 * dd), (0.20 * jw * w, 0.08, 0.13))
        return smin(d, chin, 0.08)

    def surf_z(self, x: float, y: float, base_only: bool = True) -> float:
        """z de la superficie de la cabeza en (x, y), por marcha de rayo."""
        t = np.array([2.0], F)
        X, Y = np.full(1, x, F), np.full(1, y, F)
        for _ in range(60):
            d = self._base_head((X, Y, t))
            t = t - d * F(0.9)
            if abs(float(d[0])) < 1e-4:
                break
        return float(t[0])

    def _build_static(self):
        P = self.prof
        w, hh, dd = self.w, self.hh, self.dd
        e, m, n = P["eyes"], P["mouth"], P["nose"]
        self.ex = 0.185 * w * e["spacing"]
        self.ey = 0.07 + 0.05 * e["height"]
        self.er = 0.085 * e["size"]
        self.ezc = self.surf_z(self.ex, self.ey) - 0.042
        self.my = -0.275 + 0.06 * m["height"]
        self.mzs = self.surf_z(0, self.my)
        self.mw = 0.15 * m["width"] * w
        # nariz
        ns = n["size"]
        self.tip_y = self.ey - 0.17
        zt = self.surf_z(0, self.tip_y) + 0.062 * ns * n["length"]
        self.tip = (0.0, self.tip_y, zt)
        self.nose_top = (0.0, self.ey + 0.02, self.surf_z(0, self.ey + 0.02) - 0.005)
        self.nose_w = n["width"]
        # cejas
        b = P["brows"]
        by = self.ey + 0.15 + 0.04 * b["height"]
        tilt = math.tan(math.radians(b["tilt"]))
        bx_in, bx_out = self.ex * 0.35, self.ex * (1.0 + 0.55 * b["length"])
        pts = []
        for fx, dy in ((bx_in, 0.0), ((bx_in + bx_out) / 2, 0.022), (bx_out, 0.0)):
            y = by + dy + tilt * (fx - bx_in)
            pts.append((fx, y, self.surf_z(fx, y) + 0.004))
        self.brow_pts = pts
        # pelo: mechones deterministas
        self._build_hair()

    def _build_hair(self):
        P = self.prof["hair"]
        self.hair_tufts = []
        if P["style"] != "short_messy":
            return
        seed = self.prof["seed"]
        w, hh, dd = self.w, self.hh, self.dd
        n = int(P["tufts"])
        rx, ry, rz = 0.46 * w + 0.03, 0.50 * hh + 0.035, 0.47 * dd + 0.03
        c = (0.0, 0.05, -0.015)
        for i in range(n):
            u = sdf.hash01(i, seed * 7 + 1) * 2 - 1
            v = sdf.hash01(i, seed * 7 + 2) * 1.6 - 0.55  # sesgo hacia el frente
            r2 = u * u + v * v
            if r2 > 0.9:
                u, v, r2 = u * 0.7, v * 0.7, (u * 0.7) ** 2 + (v * 0.7) ** 2
            x, z = u * rx * 0.85, v * rz * 0.85
            y = c[1] + ry * math.sqrt(max(0.05, 1 - (x / rx) ** 2 - ((z - c[2]) / rz) ** 2))
            lean_x = (sdf.hash01(i, seed * 7 + 3) - 0.35) * 0.9
            lean_z = 0.25 + 0.7 * max(v, 0) + (sdf.hash01(i, seed * 7 + 4) - 0.5) * 0.5
            vec = np.array([lean_x, 1.0, lean_z])
            vec = vec / np.linalg.norm(vec)
            length = (0.045 + 0.06 * sdf.hash01(i, seed * 7 + 5)) * P["height"]
            base = (x, y - 0.04, z)
            tip = tuple(np.array(base) + vec * length)
            self.hair_tufts.append((base, tip, 0.085 - 0.02 * sdf.hash01(i, 9), 0.034))

    # ------------------------------------------------------------ evaluación
    def bind(self, pose: Pose, vox: float | None = None) -> "BoundScene":
        return BoundScene(self, pose, vox)


class BoundScene:
    """Escena con una pose concreta fijada."""

    def __init__(self, scene: Scene, pose: Pose, vox: float | None = None):
        self.s = scene
        self.pose = pose
        self.vox = vox  # tamaño de vóxel; None = modo suave (con boca tallada y párpados)
        P = scene.prof
        self.smile = P["mouth"]["default_smile"] if pose.smile is None else pose.smile
        self.oh = 0.007 + 0.072 * pose.mouth_open
        self.mw = scene.mw * (1.0 + 0.22 * pose.mouth_wide) * (1.0 - 0.1 * pose.mouth_open)
        self.curve = 0.55 * self.smile
        self.mc = (0.0, scene.my, scene.mzs + 0.005)
        # apertura de párpados
        eo = P["eyes"]["openness"]
        self.open_eff = eo * (1.0 - pose.blink)
        self.smile_squint = 0.16 * max(self.smile - 0.3, 0.0)

    # --- transformación al marco de la cabeza
    def head_local(self, p):
        q = sub(p, HEAD_PIVOT)
        q = sdf.rot_y(q, -self.pose.yaw)
        q = sdf.rot_x(q, -self.pose.pitch)
        q = sdf.rot_z(q, -self.pose.roll)
        return sub(q, (-HEAD_PIVOT[0], -HEAD_PIVOT[1], -HEAD_PIVOT[2]))

    def _mouth_q(self, hl):
        q = sub(hl, self.mc)
        return q[0], q[1] - F(self.curve) * q[0] * q[0] * F(4.0), q[2]

    def cavity(self, hl):
        q = self._mouth_q(hl)
        return ellipsoid(q, (0, 0, 0), (self.mw, self.oh, 0.11))

    def _eye_local(self, hl, side):
        s = self.s
        q = sub(hl, (side * s.ex, s.ey, s.ezc))
        tilt = s.prof["eyes"]["tilt"]
        return sdf.rot_z(q, -side * tilt)

    def _lids(self, hl):
        s = self.s
        out = None
        er = s.er
        for side in (-1, 1):
            e = self._eye_local(hl, side)
            xn = np.minimum(np.abs(e[0]) / F(er), 1.0)
            arc = F(1.0) - xn * xn
            up_y = F(er * (-0.12 + 0.78 * self.open_eff)) * arc
            lo_y = F(er * (-0.62 + 0.70 * self.pose.blink + self.smile_squint * 1.2)) * arc
            sph_u = sdf.length3(*e) - F(er * 1.07)
            sph_l = sdf.length3(*e) - F(er * 1.05)
            up = np.maximum(sph_u, (up_y - e[1]) * F(0.8))
            lo = np.maximum(sph_l, (e[1] - lo_y) * F(0.8))
            lid = np.minimum(up, lo)
            out = lid if out is None else np.minimum(out, lid)
        return out

    def skin_head(self, hl):
        s = self.s
        d = s._base_head(hl)
        # nariz
        ns = s.prof["nose"]["size"]
        ax = (np.abs(hl[0]), hl[1], hl[2])
        bridge = capsule(hl, s.nose_top, s.tip, 0.030 * ns, 0.052 * ns)
        tip = sphere(hl, s.tip, 0.058 * ns)
        wings = sphere(ax, (0.052 * s.nose_w * ns, s.tip_y + 0.012, s.tip[2] - 0.04), 0.038 * ns)
        nose = smin(smin(bridge, tip, 0.03), wings, 0.03)
        d = smin(d, nose, 0.06)
        # orejas
        es = s.prof["ears"]["size"]
        ear = ellipsoid(ax, (0.472 * s.w, 0.0, -0.045), (0.05 * es, 0.12 * es, 0.08 * es))
        d = smin(d, ear, 0.04)
        if self.vox is None:
            d = smax(d, -self.cavity(hl), 0.012)  # boca (corte)
            d = smin(d, self._lids(hl), 0.045)  # párpados
        return d

    def layers(self, p, part: str = "all"):
        """Distancias por capa. part: 'all' | 'head' | 'body' (para vóxeles rígidos)."""
        s = self.s
        P = s.prof
        hl = self.head_local(p)
        out: list = [None] * len(LAYERS)
        far = np.full_like(p[0], 9.0)
        # piel + cuello
        neck = capsule(p, (0, -0.38, -0.03), (0, -0.85, -0.045), 0.19 * P["body"]["neck"])
        if part == "head":
            out[L["skin"]] = self.skin_head(hl)
        elif part == "body":
            out[L["skin"]] = neck
        else:
            out[L["skin"]] = smin(self.skin_head(hl), neck, 0.10)
        # ojos
        ax = (np.abs(hl[0]), hl[1], hl[2])
        out[L["eyes"]] = sphere(ax, (s.ex, s.ey, s.ezc), s.er)
        # pelo
        out[L["hair"]] = self._hair(hl)
        # cejas
        pts = list(s.brow_pts)
        bt = P["brows"]["thickness"]
        bd = self.pose.brow * 0.035
        rad = [0.022 * bt, 0.020 * bt, 0.011 * bt]
        pts = [(x, y + bd, z) for (x, y, z) in pts]
        b1 = capsule(ax, pts[0], pts[1], rad[0], rad[1])
        b2 = capsule(ax, pts[1], pts[2], rad[1], rad[2])
        out[L["brows"]] = smin(b1, b2, 0.015)
        # camisa
        out[L["shirt"]] = self._shirt(p)
        # dientes y lengua
        q = self._mouth_q(hl)
        out[L["teeth"]] = box(
            q, (0, self.oh * 0.62 - 0.010, -0.040), (self.mw * 0.78, 0.016, 0.012), 0.008
        )
        out[L["tongue"]] = ellipsoid(
            q, (0, -self.oh * 0.55, -0.070), (self.mw * 0.55, max(self.oh * 0.55, 0.004), 0.05)
        )
        # aro de la oreja
        ear = P["ears"]["earring"]
        if ear == "none":
            out[L["metal"]] = np.full_like(p[0], 9.0)
        else:
            tq = sdf.rot_y(hl, -40.0)
            sides = {"left": [1], "right": [-1], "both": [-1, 1]}[ear]
            ds = []
            for side in sides:
                c = (side * 0.468 * s.w, -0.085, -0.045)
                tqq = sdf.rot_y(sub(hl, c), -side * 40.0)
                ds.append(torus(tqq, (0, 0, 0), 0.034, 0.0065, axis="x"))
            out[L["metal"]] = ds[0] if len(ds) == 1 else np.minimum(*ds)
        out[L["glasses"]] = self._glasses(hl, ax) if P["glasses"]["enabled"] else np.full_like(p[0], 9.0)
        out[L["hood"]] = self._hood(p)
        if self.vox is not None:  # vóxel: boca y párpados se pintan; lo fino se engrosa
            out[L["teeth"]] = far
            out[L["tongue"]] = far
            pad = F(0.5 * self.vox)
            for k in ("brows", "metal", "glasses"):
                out[L[k]] = out[L[k]] - pad
        if part == "head":
            for k in ("shirt", "hood"):
                out[L[k]] = far
        elif part == "body":
            for k in ("eyes", "hair", "brows", "metal", "glasses"):
                out[L[k]] = far
        return out

    def dist(self, p):
        ls = self.layers(p)
        d = ls[0]
        for x in ls[1:]:
            d = np.minimum(d, x)
        return d

    # --- componentes
    def _hair(self, hl):
        s = self.s
        H = s.prof["hair"]
        if H["style"] == "bald":
            return np.full_like(hl[0], 9.0)
        t = 0.045 * H["height"] if H["style"] == "short_messy" else 0.012
        rx, ry, rz = 0.46 * s.w + t, 0.50 * s.hh + t, 0.47 * s.dd + t
        cap = ellipsoid(hl, (0, 0.05, -0.015), (rx, ry, rz))
        # línea del cabello: más alta al frente, baja atrás
        hairline = np.clip(F(0.345) - F(0.95) * (F(0.24) - hl[2]), F(-0.16), F(0.345))
        cap = smax(cap, (hairline - hl[1]) * F(0.9), 0.04)
        d = cap
        if H["style"] == "short_messy":
            for base, tip, r, rt in s.hair_tufts:
                d = smin(d, capsule(hl, base, tip, r, rt), 0.06)
            sb = H["sideburns"]
            ax = (np.abs(hl[0]), hl[1], hl[2])
            burn = capsule(ax, (0.425 * s.w, 0.10, 0.06), (0.418 * s.w, -0.075, 0.115), 0.030 * sb, 0.022 * sb)
            d = smin(d, burn, 0.03)
        return d

    def _shirt(self, p):
        P = self.s.prof["body"]
        sw = P["shoulder_width"]
        torso = ellipsoid(p, (0, -1.18, -0.05), (0.60 * sw, 0.52, 0.34))
        sh = F(1.0) * sphere((np.abs(p[0]), p[1], p[2]), (0.50 * sw, -0.93, -0.04), 0.20)
        d = smin(torso, sh, 0.18)
        return d

    def _hood(self, p):
        """Capucha / cuello de la prenda (capa aparte para que se vea el borde)."""
        P = self.s.prof["body"]
        nk = P["neck"]
        if P["shirt_style"] == "hoodie":
            ring = torus(p, (0, -0.79, -0.05), 0.225 * nk, 0.075, axis="y")
            hood = ellipsoid(p, (0, -0.80, -0.20), (0.31 * nk, 0.13, 0.14))
            cord = capsule((np.abs(p[0]), p[1], p[2]), (0.075, -0.80, 0.21), (0.085, -0.98, 0.29), 0.014)
            return np.minimum(smin(ring, hood, 0.08), cord)
        return torus(p, (0, -0.83, -0.04), 0.20 * nk, 0.04, axis="y")

    def _glasses(self, hl, ax):
        s = self.s
        G = s.prof["glasses"]
        zf = s.surf_z(s.ex * 1.05, s.ey) + 0.062
        half = (0.118 * G["width"], 0.098 * G["height"])
        lens_c = (s.ex * 1.05, s.ey - 0.005, zf)
        ring = sdf.rounded_rect_ring(ax, lens_c, half, 0.05, 0.0085, 0.010)
        inner = s.ex * 1.05 - half[0]
        bridge = capsule(ax, (inner, s.ey + 0.04, zf), (0.0, s.ey + 0.04, zf + 0.012), 0.0085)
        outer = s.ex * 1.05 + half[0]
        arm = capsule(ax, (outer, s.ey + 0.045, zf - 0.005), (0.452 * s.w, s.ey + 0.03, -0.05), 0.0085)
        return np.minimum(np.minimum(ring, bridge), arm)

    def _print_mask(self, p):
        """Dibujo de pixel-art en el pecho de la prenda (None si no hay)."""
        B = self.s.prof["body"]
        art = PRINTS.get(B["print"])
        if art is None:
            return None
        cell = 0.042
        h, w = len(art), len(art[0])
        u = np.floor(p[0] / cell + w / 2.0).astype(int)
        v = np.floor((PRINT_TOP - p[1]) / cell).astype(int)
        ok = (u >= 0) & (u < w) & (v >= 0) & (v < h) & (p[2] > 0.05)
        bits = np.array([[ch == "X" for ch in row] for row in art], bool)
        out = np.zeros(p[0].shape, bool)
        out[ok] = bits[v[ok], u[ok]]
        return out

    # ------------------------------------------------------------ materiales
    def albedo(self, p, ids, nrm):
        """Color base (N,3) y brillo especular (N,) + emisivo (N,) para cada punto."""
        s = self.s
        N = p[0].shape[0]
        col = np.zeros((N, 3), F)
        spec = np.zeros(N, F)
        emis = np.zeros(N, F)
        hl = self.head_local(p)

        m = ids == L["skin"]
        if m.any():
            hp = tuple(a[m] for a in hl)
            c = np.tile(s.col["skin"], (int(m.sum()), 1))
            # rubor en mejillas
            bl = s.prof["skin"]["blush"]
            cheek = np.exp(-(((np.abs(hp[0]) - 0.27 * s.w) ** 2 + (hp[1] + 0.12) ** 2 + (hp[2] - 0.3) ** 2) / 0.02))
            c = c + (np.array([0.80, 0.38, 0.36], F) - c) * (F(bl) * cheek)[:, None] * F(0.45)
            # barba incipiente: mandíbula, mentón y bigote
            st = s.prof["facial_hair"]["stubble"]
            if st > 0:
                # sombra de barba: zona baja de la cara, suave y siguiendo la mandíbula
                jaw = _shade_ramp(-(hp[1] + 0.20), 0.0, 0.16)
                jaw *= _shade_ramp(0.43 * s.w - np.abs(hp[0]), 0.0, 0.12)
                jaw *= _shade_ramp(hp[2], -0.15, 0.12)
                mus = np.exp(-(((hp[1] - (s.my + 0.07)) / 0.035) ** 2 + (hp[0] / (0.17 * s.w)) ** 4))
                mask = np.clip(jaw + 0.7 * mus, 0, 1)
                c = c + (np.array(s.col["stubble"]) * 1.6 + 0.08 - c) * (F(st * 0.40) * mask)[:, None]
            if self.vox:  # nariz de bloques: sombra bajo la punta y luz en la punta
                nx, ny, nz = hp[0], hp[1] - s.tip[1], hp[2] - s.tip[2]
                under = (np.abs(nx) < 0.075) & (ny < 0.0) & (ny > -0.05) & (nz > -0.07)
                tipl = (np.abs(nx) < 0.03) & (ny > 0.0) & (ny < 0.045) & (nz > -0.03)
                c[under] *= 0.78
                c[tipl] = np.minimum(c[tipl] * 1.10, 1.0)
            # línea de párpados cerrados
            if self.pose.blink > 0.5:
                for side in (-1, 1):
                    e = self._eye_local(hp, side)
                    xn = np.minimum(np.abs(e[0]) / F(s.er), 1.0)
                    seam = F(s.er * (0.5 * (-0.12 + 0.78 * self.open_eff - 0.62 + 0.70 * self.pose.blink))) * (1 - xn * xn)
                    on = (np.abs(e[1] - seam) < 0.011) & (np.abs(e[0]) < s.er * 1.05) & (e[2] > 0.0)
                    c[on] = np.array([0.16, 0.09, 0.08], F)
            # labios y interior de la boca
            dc = self.cavity(hp)
            qx_, qy_, qz_ = self._mouth_q(hp)
            vox = self.vox
            oh_eff = max(self.oh, 0.55 * vox) if vox else self.oh
            ax_ = np.maximum(np.abs(qx_) - F(self.mw), 0)
            half = F(oh_eff) * np.sqrt(np.clip(1 - (np.abs(qx_) / F(self.mw)) ** 2, 0, 1))
            d2 = np.sqrt(ax_ * ax_ + np.maximum(np.abs(qy_) - half, 0) ** 2)
            lip_t = (0.9 * vox, 1.2 * vox) if vox else (0.021, 0.034)
            thick = np.where(qy_ < 0, F(lip_t[1]), F(lip_t[0]))
            near = qz_ > -0.10
            inside = (d2 <= 1e-6) & near if vox else (dc <= 0.0035)
            lip = _shade_ramp(thick - d2, 0.0, 0.006 if not vox else 0.0001) * (~inside) * near
            c = c + (s.col["lip"] - c) * lip[:, None]
            depth = np.clip(-hp[2] + self.mc[2], 0, 0.1) * 6
            inner_col = np.array([0.20, 0.05, 0.07], F)
            c[inside] = inner_col * (1 - 0.6 * depth[inside, None])
            if vox and self.pose.mouth_open > 0.3:  # dientes superiores
                teeth = inside & (qy_ > half - F(0.9 * vox)) & (np.abs(qx_) < self.mw * 0.8)
                c[teeth] = s.col["teeth"]
            col[m] = c
        m = ids == L["eyes"]
        if m.any():
            hp = tuple(a[m] for a in hl)
            ax = np.sign(hp[0] + 1e-9)
            e = sub((np.abs(hp[0]), hp[1], hp[2]), (s.ex, s.ey, s.ezc))
            e = sdf.rot_z(e, -s.prof["eyes"]["tilt"])
            nn = np.stack(e, 1) / (np.linalg.norm(np.stack(e, 1), axis=1, keepdims=True) + 1e-9)
            g = np.array([self.pose.gaze_x + (0.08 if self.vox else 0.0), self.pose.gaze_y, 1.0])
            g = g / np.linalg.norm(g)
            tx, ty = nn[:, 0] - g[0], nn[:, 1] - g[1]
            r = np.sqrt(tx * tx + ty * ty)
            ri = 0.46 * s.prof["eyes"]["iris_size"]
            c = np.tile(np.array([0.96, 0.94, 0.92], F), (int(m.sum()), 1))
            c *= (1 - 0.22 * _shade_ramp(nn[:, 1], 0.2, 0.9))[:, None]
            iris = r < ri
            irc = s.col["iris"][None, :] * (0.85 + 0.6 * np.clip(-ty / ri, -1, 1) * 0.5 + 0.2)[:, None]
            irc = np.where((r > ri * 0.80)[:, None], s.col["iris"][None, :] * 0.55, irc)
            cover = np.zeros(r.shape, bool)
            c[iris] = irc[iris]
            c[r < ri * 0.40] = (0.03, 0.02, 0.02)
            if self.vox:  # parpado pintado: arriba/abajo de la abertura queda piel
                er = s.er
                xn = np.minimum(np.abs(e[0]) / F(er), 1.0)
                arc = 1 - xn * xn
                up_y = er * (-0.12 + 0.78 * self.open_eff) * arc
                lo_y = er * (-0.62 + 0.70 * self.pose.blink + self.smile_squint * 1.2) * arc
                cover = (e[1] > up_y) | (e[1] < lo_y)
                lid_col = s.col["skin"] * 0.82
                c[cover] = lid_col
                if self.pose.blink > 0.5:
                    seam = np.abs(e[1] - 0.5 * (up_y + lo_y)) < 0.45 * self.vox
                    c[seam] = (0.14, 0.08, 0.07)
            hi = (np.sqrt((tx - 0.17) ** 2 + (ty - 0.20) ** 2) < (0.14 if self.vox else 0.085)) & ~cover
            col[m] = c
            e_arr = np.zeros(int(m.sum()), F)
            e_arr[hi] = 1.0
            col[m] = np.where(hi[:, None], 1.0, c)
            emis[m] = e_arr
        m = ids == L["hair"]
        if m.any():
            hp = tuple(a[m] for a in hl)
            c = np.tile(s.col["hair"], (int(m.sum()), 1))
            c = c * (0.85 + 0.55 * np.clip(hp[1] + 0.2, 0, 1))[:, None]
            col[m] = c
            spec[m] = 0.08
        m = ids == L["brows"]
        if m.any():
            col[m] = s.col["brow"]
        m = ids == L["shirt"]
        if m.any():
            c = np.tile(s.col["shirt"], (int(m.sum()), 1))
            mask = self._print_mask(tuple(a[m] for a in p))
            if mask is not None:
                c[mask] = s.col["print"]
            col[m] = c
        m = ids == L["hood"]
        if m.any():
            hp = tuple(a[m] for a in hl)
            col[m] = s.col["shirt"] * 0.80
            cord = (np.abs(p[0][m]) > 0.06) & (p[1][m] < -0.84)
            col[np.nonzero(m)[0][cord]] = (0.93, 0.93, 0.9)
        m = ids == L["teeth"]
        if m.any():
            col[m] = s.col["teeth"]
        m = ids == L["tongue"]
        if m.any():
            col[m] = (0.80, 0.34, 0.38)
        m = ids == L["metal"]
        if m.any():
            col[m] = (0.78, 0.80, 0.84)
            spec[m] = 1.0
        m = ids == L["glasses"]
        if m.any():
            col[m] = s.col["glasses"]
            spec[m] = 0.6
        return col, spec, emis
