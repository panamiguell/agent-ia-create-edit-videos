"""Primitivas de campos de distancia con signo (SDF) en numpy puro.

Un punto es una tupla ``(x, y, z)`` de arrays float32 de la misma forma.
Convención de ejes: x a la derecha, y arriba, z hacia la cámara.
"""
from __future__ import annotations

import math

import numpy as np

F = np.float32


def sub(p, c):
    return p[0] - F(c[0]), p[1] - F(c[1]), p[2] - F(c[2])


def length3(x, y, z):
    return np.sqrt(x * x + y * y + z * z)


def smin(a, b, k):
    """Unión suave (polinómica)."""
    k = F(k)
    h = np.clip(F(0.5) + F(0.5) * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (F(1) - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sphere(p, c, r):
    x, y, z = sub(p, c)
    return length3(x, y, z) - F(r)


def ellipsoid(p, c, r):
    """Elipsoide con radios r=(rx, ry, rz). Aproximación estándar (Quilez)."""
    x, y, z = sub(p, c)
    rx, ry, rz = (F(v) for v in r)
    k0 = length3(x / rx, y / ry, z / rz)
    k1 = length3(x / (rx * rx), y / (ry * ry), z / (rz * rz))
    return k0 * (k0 - F(1)) / np.maximum(k1, F(1e-6))


def capsule(p, a, b, r0, r1=None):
    """Cápsula (o cono redondeado si r1 != r0) del punto a al b."""
    r1 = r0 if r1 is None else r1
    ax, ay, az = a
    bx, by, bz = b
    bax, bay, baz = bx - ax, by - ay, bz - az
    px, py, pz = p[0] - F(ax), p[1] - F(ay), p[2] - F(az)
    denom = F(bax * bax + bay * bay + baz * baz) + F(1e-9)
    h = np.clip((px * F(bax) + py * F(bay) + pz * F(baz)) / denom, 0, 1)
    dx, dy, dz = px - h * F(bax), py - h * F(bay), pz - h * F(baz)
    return length3(dx, dy, dz) - (F(r0) + (F(r1) - F(r0)) * h)


def torus(p, c, R, r, axis="y"):
    x, y, z = sub(p, c)
    if axis == "x":
        x, y = y, x
    elif axis == "z":
        y, z = z, y
    q = np.sqrt(x * x + z * z) - F(R)
    return np.sqrt(q * q + y * y) - F(r)


def box(p, c, half, rounding=0.0):
    x, y, z = sub(p, c)
    qx = np.abs(x) - F(half[0] - rounding)
    qy = np.abs(y) - F(half[1] - rounding)
    qz = np.abs(z) - F(half[2] - rounding)
    out = length3(np.maximum(qx, 0), np.maximum(qy, 0), np.maximum(qz, 0))
    inner = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0)
    return out + inner - F(rounding)


def rounded_rect_ring(p, c, half, corner, thick, depth):
    """Aro 2D (marco de lente) extruido en z. Sirve para gafas."""
    x, y, z = sub(p, c)
    qx = np.abs(x) - F(half[0] - corner)
    qy = np.abs(y) - F(half[1] - corner)
    d2 = (
        np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2)
        + np.minimum(np.maximum(qx, qy), 0)
        - F(corner)
    )
    ring = np.abs(d2) - F(thick)
    qz = np.abs(z) - F(depth)
    return np.maximum(ring, qz)


# ---------------------------------------------------------------- rotaciones
def rot_x(p, deg):
    a = math.radians(deg)
    c, s = F(math.cos(a)), F(math.sin(a))
    return p[0], c * p[1] - s * p[2], s * p[1] + c * p[2]


def rot_y(p, deg):
    a = math.radians(deg)
    c, s = F(math.cos(a)), F(math.sin(a))
    return c * p[0] + s * p[2], p[1], -s * p[0] + c * p[2]


def rot_z(p, deg):
    a = math.radians(deg)
    c, s = F(math.cos(a)), F(math.sin(a))
    return c * p[0] - s * p[1], s * p[0] + c * p[1], p[2]


def hash01(i: int, salt: int = 0) -> float:
    """Pseudo-aleatorio determinista en [0, 1) sin depender de numpy.random."""
    x = (i * 374761393 + salt * 668265263) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    x ^= x >> 16
    return (x & 0xFFFFFF) / float(0x1000000)
