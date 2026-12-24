"""Estilo vóxel (cubitos): barato de renderizar, sin GPU y fácil de reproducir.

La cabeza y el cuerpo se "voxelizan" una vez desde los mismos SDF del perfil y se
tratan como cuerpos rígidos: al girar la cabeza giran los cubos. El render es un
trazado de rayos sobre la cuadrícula (numpy), con sombreado plano por cara.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from PIL import Image

from . import render as R
from .profile import hex_to_rgb
from .scene import HEAD_PIVOT, L, LAYERS, Pose, Scene
from .sdf import F, hash01

# Si un cubo está en varias capas, gana la de mayor prioridad.
PRIORITY = ["metal", "glasses", "brows", "eyes", "hair", "hood", "shirt", "skin"]

HEAD_BOUNDS = ((-0.62, -0.68, -0.62), (0.62, 0.80, 0.80))
BODY_BOUNDS = ((-1.00, -1.72, -0.62), (1.00, -0.30, 0.62))


@dataclass
class VoxelModel:
    lo: np.ndarray  # esquina mínima de la cuadrícula
    vox: float
    occ: np.ndarray  # bool (nx, ny, nz)
    rgb: np.ndarray  # float32 (nx, ny, nz, 3); válido en cubos de superficie
    nrm: np.ndarray  # float32 (nx, ny, nz, 3) normal suave (del gradiente de ocupación)


def voxelize(scene: Scene, pose: Pose, vox: float, part: str) -> VoxelModel:
    pose = replace(pose, yaw=0.0, pitch=0.0, roll=0.0)  # la rotación se aplica al renderizar
    b = scene.bind(pose, vox=vox)
    lo, hi = (np.array(v, F) for v in (HEAD_BOUNDS if part == "head" else BODY_BOUNDS))
    if part == "head":  # la cabeza se acomoda al ancho/alto del perfil
        lo = lo * np.array([scene.w, scene.hh, 1.0], F)
        hi = hi * np.array([scene.w, scene.hh, 1.0], F)
    n = np.ceil((hi - lo) / vox).astype(int)
    ax = [lo[i] + (np.arange(n[i], dtype=F) + 0.5) * F(vox) for i in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing="ij")
    p = (X.ravel(), Y.ravel(), Z.ravel())
    ls = b.layers(p, part)
    neg = np.stack([ls[L[k]] < 0 for k in PRIORITY], 0)
    occ = neg.any(0)
    ids = np.array([L[k] for k in PRIORITY], np.int16)[neg.argmax(0)]
    occ3 = occ.reshape(tuple(n))
    # color en TODOS los cubos ocupados: un rayo rasante puede caer en uno interior
    si = np.nonzero(occ)[0]
    rgb = np.zeros((occ.size, 3), F)
    if si.size:
        q = tuple(a[si] for a in p)
        col, _, _ = b.albedo(q, ids[si], None)
        # "textura" sutil: variación de brillo por cubo, determinista
        jit = np.array([hash01(int(i), 3) for i in si], F)
        col = col * (0.95 + 0.10 * jit)[:, None]
        rgb[si] = col
    return VoxelModel(lo, vox, occ3, rgb.reshape(tuple(n) + (3,)), _smooth_normals(occ3))


def _smooth_normals(occ: np.ndarray) -> np.ndarray:
    f = occ.astype(F)
    for ax in range(3):  # filtro [1 2 1]/4 dos veces por eje
        for _ in range(2):
            pad = np.pad(f, [(1, 1) if i == ax else (0, 0) for i in range(3)], mode="edge")
            sl = lambda a, b: tuple(slice(a, b) if i == ax else slice(None) for i in range(3))  # noqa: E731
            f = 0.25 * pad[sl(0, -2)] + 0.5 * pad[sl(1, -1)] + 0.25 * pad[sl(2, None)]
    g = np.stack(np.gradient(f), -1)
    n = -g
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    return n.astype(F)


def rot_matrix(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """Matriz mundo-desde-modelo para la cabeza (roll, luego pitch, luego yaw)."""
    import math

    ry, rp, rr = (math.radians(a) for a in (yaw, pitch, roll))
    Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]], F)
    Rx = np.array([[1, 0, 0], [0, math.cos(rp), -math.sin(rp)], [0, math.sin(rp), math.cos(rp)]], F)
    Rz = np.array([[math.cos(rr), -math.sin(rr), 0], [math.sin(rr), math.cos(rr), 0], [0, 0, 1]], F)
    return Ry @ Rx @ Rz


def raycast(m: VoxelModel, o, d, rot: np.ndarray | None, pivot, tmax_world=None):
    """Devuelve (t, hit, rgb, normal_mundo) para cada rayo."""
    N = d.shape[1]
    if rot is not None:
        pv = np.array(pivot, F)[:, None]
        om = rot.T @ (o - pv) + pv
        dm = rot.T @ d
    else:
        om, dm = o, d
    shape = np.array(m.occ.shape)
    hi = m.lo + shape * F(m.vox)
    inv = 1.0 / np.where(np.abs(dm) < 1e-8, 1e-8, dm)
    t0 = (m.lo[:, None] - om) * inv
    t1 = (hi[:, None] - om) * inv
    tn = np.minimum(t0, t1).max(0)
    tf = np.maximum(t0, t1).min(0)
    ok = tf > np.maximum(tn, 0)
    t = np.maximum(tn, 0) + 1e-4
    hit = np.zeros(N, bool)
    vidx = np.zeros((N, 3), np.int32)
    dt = F(0.25 * m.vox)
    act = np.nonzero(ok)[0]
    while act.size:
        pt = om[:, act] + dm[:, act] * t[act]
        idx = np.floor((pt - m.lo[:, None]) / F(m.vox)).astype(np.int32)
        idx = np.clip(idx, 0, (shape - 1)[:, None])
        h = m.occ[idx[0], idx[1], idx[2]]
        if h.any():
            hit[act[h]] = True
            vidx[act[h]] = idx[:, h].T
        t[act] += dt
        act = act[(~h) & (t[act] < tf[act])]
    hi_ = np.nonzero(hit)[0]
    rgb = np.zeros((N, 3), F)
    nrm = np.zeros((N, 3), F)
    if hi_.size:
        v = vidx[hi_]
        vlo = m.lo[None, :] + v * F(m.vox)
        a = (vlo.T - om[:, hi_]) * inv[:, hi_]
        b = (vlo.T + F(m.vox) - om[:, hi_]) * inv[:, hi_]
        tnear = np.minimum(a, b)
        axis = tnear.argmax(0)
        t[hi_] = np.maximum(tnear.max(0), np.maximum(tn[hi_], 0))
        nm = np.zeros((hi_.size, 3), F)
        nm[np.arange(hi_.size), axis] = -np.sign(dm[axis, hi_])
        sm = m.nrm[v[:, 0], v[:, 1], v[:, 2]]
        nm = 0.25 * nm + 0.75 * sm  # mezcla cara plana + normal suave: bloques sin ruido
        nm /= np.linalg.norm(nm, axis=1, keepdims=True) + 1e-6
        nrm[hi_] = nm @ rot.T if rot is not None else nm  # fila: (R n)^T = n^T R^T
        rgb[hi_] = m.rgb[v[:, 0], v[:, 1], v[:, 2]]
    t[~hit] = 1e3
    return t, hit, rgb, nrm


def render_voxel(
    scene: Scene,
    pose: Pose | None = None,
    size: tuple[int, int] = (512, 640),
    ss: int = 2,
    outline_px: float | None = None,
    models: dict | None = None,
) -> Image.Image:
    """Cuadro RGBA con fondo transparente. ``models`` permite reusar el cuerpo voxelizado."""
    pose = pose or Pose()
    vox = scene.prof["render"]["voxel_size"]
    if outline_px is None:
        outline_px = scene.prof["render"]["outline_width"]  # px del sprite
    models = models if models is not None else {}
    if "body" not in models:
        models["body"] = voxelize(scene, Pose(), vox, "body")
    head = voxelize(scene, pose, vox, "head")
    w, h = size
    W, H = w * ss, h * ss
    o, d = R._rays(W, H)
    rot = rot_matrix(pose.yaw, pose.pitch, pose.roll)
    t1, h1, c1, n1 = raycast(models["body"], o, d, None, HEAD_PIVOT)
    t2, h2, c2, n2 = raycast(head, o, d, rot, HEAD_PIVOT)
    use2 = h2 & (~h1 | (t2 < t1))
    hit = h1 | h2
    t = np.where(use2, t2, t1)
    base = np.where(use2[:, None], c2, c1)
    n = np.where(use2[:, None], n2, n1)
    # sombreado plano por cara (como los bloques de un juego)
    ndl = n @ R.LIGHT
    shade = 0.66 + 0.34 * R._ramp(ndl, -0.25, 0.75)
    col = base * shade[:, None]
    # tinte frío en la sombra
    tint = np.array([0.93, 0.95, 1.05], F)
    col = col * (1 + (1 - shade)[:, None] * (tint - 1))
    rgb = np.clip(col, 0, 1).reshape(H, W, 3)
    hit2 = hit.reshape(H, W)
    if outline_px > 0:
        ident = np.zeros(hit2.shape, np.int16)
        edge = R.outline_mask(hit2, ident, t.reshape(H, W), np.zeros((H, W, 3), F), max(1, round(outline_px * ss)), depth_thr=1e9, crease=-2)
        edge &= R._dilate(hit2, 1)
    else:
        edge = np.zeros_like(hit2)
    oc = np.array(hex_to_rgb(scene.prof["render"]["outline_color"]), F)
    rgb = np.where(edge[..., None], oc[None, None, :], rgb)
    alpha = (hit2 | edge).astype(F)
    img = np.concatenate([rgb * alpha[..., None], alpha[..., None]], -1)
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    if ss > 1:
        im = im.resize((w, h), Image.BOX)
    a = np.asarray(im).astype(np.float32)
    al = a[..., 3:4] / 255.0
    rgb_un = np.where(al > 1e-3, a[..., :3] / np.maximum(al, 1e-3), 0)
    out = np.concatenate([np.clip(rgb_un, 0, 255), a[..., 3:4]], -1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")
