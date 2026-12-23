"""Render estilo caricatura (cel shading + contorno) por sphere tracing en numpy.

Sin GPU ni librerías 3D de terceros: solo numpy + Pillow. Devuelve RGBA con fondo
transparente. ``ss`` es el supermuestreo (2 = bordes suaves, 1 = borrador rápido).
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from .scene import BoundScene, Pose, Scene
from .sdf import F

CAM_DIST = 9.0
FOCAL = 9.0  # mayor = más "ortográfica"
LIGHT = np.array([-0.40, 0.45, 0.80], F)
LIGHT /= np.linalg.norm(LIGHT)
OUTLINE = np.array([0.13, 0.07, 0.07], F)

# Marco de la imagen en unidades de escena: centro y alto visible.
FRAME_CENTER = (0.0, -0.30)
FRAME_HEIGHT = 2.05
BOX_MIN = np.array([-1.0, -1.7, -0.8], F)
BOX_MAX = np.array([1.0, 0.85, 0.8], F)


def _rays(w: int, h: int):
    aspect = w / h
    ys = (0.5 - (np.arange(h, dtype=F) + 0.5) / h) * F(FRAME_HEIGHT) + F(FRAME_CENTER[1])
    xs = ((np.arange(w, dtype=F) + 0.5) / w - 0.5) * F(FRAME_HEIGHT * aspect) + F(FRAME_CENTER[0])
    X, Y = np.meshgrid(xs, ys)
    o = np.stack([X.ravel(), Y.ravel(), np.full(X.size, CAM_DIST, F)], 0)
    # Casi ortográfico: los rayos divergen apenas.
    d = np.stack([(X.ravel() - 0) / F(FOCAL * 8), (Y.ravel() - FRAME_CENTER[1]) / F(FOCAL * 8), np.full(X.size, -1.0, F)], 0)
    d /= np.linalg.norm(d, axis=0, keepdims=True)
    return o, d


def _box_hit(o, d):
    inv = 1.0 / np.where(np.abs(d) < 1e-8, 1e-8, d)
    t0 = (BOX_MIN[:, None] - o) * inv
    t1 = (BOX_MAX[:, None] - o) * inv
    tn = np.minimum(t0, t1).max(0)
    tf = np.maximum(t0, t1).min(0)
    return np.maximum(tn, 0), tf, tf > np.maximum(tn, 0)


def _march(b: BoundScene, o, d, tn, tf, idx, steps=64):
    t = tn.copy()
    hit = np.zeros(t.shape, bool)
    act = idx
    for _ in range(steps):
        if act.size == 0:
            break
        pt = tuple((o[i, act] + d[i, act] * t[act]) for i in range(3))
        ds = b.dist(pt)
        t[act] = t[act] + ds * F(0.85)
        done_hit = ds < F(0.0015)
        hit[act[done_hit]] = True
        keep = (~done_hit) & (t[act] < tf[act])
        act = act[keep]
    return t, hit


def _normals(b: BoundScene, p, eps=0.003):
    e = F(eps)
    k = [(1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)]
    n = np.zeros((p[0].shape[0], 3), F)
    for sx, sy, sz in k:
        q = (p[0] + F(sx) * e, p[1] + F(sy) * e, p[2] + F(sz) * e)
        d = b.dist(q)
        n += np.stack([F(sx) * d, F(sy) * d, F(sz) * d], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    return n


def _ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def render_buffers(scene: Scene, pose: Pose, w: int, h: int, rows: tuple[int, int] | None = None):
    """Marcha de rayos + sombreado. Devuelve (rgb float32 HxWx3, hit bool HxW, ids, depth, normales)."""
    b = scene.bind(pose)
    o, d = _rays(w, h)
    tn, tf, ok = _box_hit(o, d)
    if rows is not None:  # solo una franja de filas (para parches rápidos)
        r = np.arange(w * h) // w
        ok &= (r >= rows[0]) & (r < rows[1])
    idx = np.nonzero(ok)[0]
    t, hit = _march(b, o, d, tn, tf, idx)
    hi = np.nonzero(hit)[0]
    rgb = np.zeros((w * h, 3), F)
    ids_full = np.full(w * h, -1, np.int16)
    depth = np.full(w * h, 1e3, F)
    nrm_full = np.zeros((w * h, 3), F)
    if hi.size:
        p = tuple((o[i, hi] + d[i, hi] * t[hi]) for i in range(3))
        ls = b.layers(p)
        stack = np.stack(ls, 0)
        ids = stack.argmin(0).astype(np.int16)
        n = _normals(b, p)
        base, spec, emis = b.albedo(p, ids, n)
        ndl = n @ LIGHT
        # 3 bandas de luz con transiciones cortas
        lit = _ramp(ndl, 0.30, 0.34)
        mid = _ramp(ndl, -0.12, -0.08)
        tint = scene.col["shadow"]
        shadow_col = base * (0.45 + 0.55 * tint)[None, :] * 1.15
        # mezcla explícita: sombra -> medio -> luz
        col = shadow_col * (1 - mid)[:, None] + (base * 0.88 + shadow_col * 0.12) * mid[:, None]
        col = col * (1 - lit)[:, None] + base * 1.04 * lit[:, None]
        # brillo especular tipo caricatura (pelo, metal, gafas)
        v = np.array([0, 0, 1], F)
        hvec = LIGHT + v
        hvec /= np.linalg.norm(hvec)
        sp = _ramp(n @ hvec, 0.93, 0.95) * spec
        col = col + (1.0 - col) * (0.55 * sp)[:, None]
        # luz de contorno fría
        rim = _ramp(1 - n[:, 2], 0.72, 0.80) * np.clip(ndl + 0.5, 0, 1) * 0.12
        col = col + np.array([0.5, 0.7, 1.0], F)[None, :] * rim[:, None]
        col = np.where(emis[:, None] > 0.5, base, col)
        rgb[hi] = np.clip(col, 0, 1)
        ids_full[hi] = ids
        depth[hi] = t[hi]
        nrm_full[hi] = n
    return (
        rgb.reshape(h, w, 3),
        hit.reshape(h, w),
        ids_full.reshape(h, w),
        depth.reshape(h, w),
        nrm_full.reshape(h, w, 3),
    )


def _dilate(m: np.ndarray, r: int) -> np.ndarray:
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] |= out[:-1]
        o[:-1] |= out[1:]
        o[:, 1:] |= out[:, :-1]
        o[:, :-1] |= out[:, 1:]
        out = o
    return out


def outline_mask(hit, ids, depth, nrm, width_px: int, depth_thr=0.06, crease=0.55):
    edge = np.zeros(hit.shape, bool)

    def cmp(a_slice, b_slice):
        ha, hb = hit[a_slice], hit[b_slice]
        e = ha != hb
        both = ha & hb
        e |= both & (ids[a_slice] != ids[b_slice])
        e |= both & (np.abs(depth[a_slice] - depth[b_slice]) > depth_thr)
        e |= both & ((nrm[a_slice] * nrm[b_slice]).sum(-1) < crease)
        return e

    ev = cmp((slice(1, None), slice(None)), (slice(None, -1), slice(None)))
    eh = cmp((slice(None), slice(1, None)), (slice(None), slice(None, -1)))
    edge[1:] |= ev
    edge[:-1] |= ev
    edge[:, 1:] |= eh
    edge[:, :-1] |= eh
    return _dilate(edge, max(0, width_px - 1))


def render(
    scene: Scene,
    pose: Pose | None = None,
    size: tuple[int, int] = (512, 640),
    ss: int = 2,
    outline_px: float = 2.0,
) -> Image.Image:
    """Renderiza un cuadro RGBA (fondo transparente)."""
    pose = pose or Pose()
    w, h = size
    W, H = w * ss, h * ss
    rgb, hit, ids, depth, nrm = render_buffers(scene, pose, W, H)
    edge = outline_mask(hit, ids, depth, nrm, max(1, round(outline_px * ss * 0.6)))
    edge &= _dilate(hit, 1)
    rgb = np.where(edge[..., None], OUTLINE[None, None, :], rgb)
    alpha = (hit | edge).astype(F)
    img = np.concatenate([rgb * alpha[..., None], alpha[..., None]], -1)  # premultiplicado
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    if ss > 1:
        im = im.resize((w, h), Image.BOX)
    a = np.asarray(im).astype(np.float32)
    al = a[..., 3:4] / 255.0
    rgb_un = np.where(al > 1e-3, a[..., :3] / np.maximum(al, 1e-3), 0)
    out = np.concatenate([np.clip(rgb_un, 0, 255), a[..., 3:4]], -1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")
