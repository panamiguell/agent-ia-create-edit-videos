"""Pruebas rápidas (sin GPU, sin red): ``python -m unittest discover avatar/tests``."""
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from avatar import animate
from avatar.photo import suggest_profile
from avatar.profile import DEFAULTS, load_profile
from avatar.scene import Pose, Scene
from avatar.voxel import render_voxel


def small(prof, style="voxel"):
    prof = dict(prof)
    prof["render"] = dict(prof["render"], style=style)
    return Scene(prof)


class ProfileTests(unittest.TestCase):
    def test_miguel_loads(self):
        p = load_profile("miguel")
        self.assertEqual(p["name"], "miguel")
        self.assertEqual(p["ears"]["earring"], "left")

    def test_unknown_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.yaml"
            f.write_text("head: {anchura: 1}\n")
            with self.assertRaises(ValueError):
                load_profile(f)

    def test_bad_color_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.yaml"
            f.write_text("skin: {tone: rojo}\n")
            with self.assertRaises(ValueError):
                load_profile(f)

    def test_defaults_only_profile_renders(self):
        scene = Scene(DEFAULTS)
        im = render_voxel(scene, Pose(), (120, 150), ss=1)
        self.assertEqual(im.size, (120, 150))


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.scene = small(load_profile("miguel"))

    def test_voxel_has_transparent_background_and_body(self):
        a = np.asarray(render_voxel(self.scene, Pose(), (150, 180), ss=1))[..., 3]
        self.assertEqual(a[0, 0], 0)
        self.assertGreater((a > 0).mean(), 0.25)

    def test_mouth_changes_pixels(self):
        m = {}
        a = np.asarray(render_voxel(self.scene, Pose(mouth_open=0.0), (150, 180), 1, models=m)).astype(int)
        b = np.asarray(render_voxel(self.scene, Pose(mouth_open=1.0), (150, 180), 1, models=m)).astype(int)
        self.assertGreater(np.abs(a - b).sum(), 1000)

    def test_deterministic(self):
        a = render_voxel(self.scene, Pose(yaw=10), (100, 120), 1)
        b = render_voxel(self.scene, Pose(yaw=10), (100, 120), 1)
        self.assertEqual(a.tobytes(), b.tobytes())

    def test_smooth_style_renders(self):
        sc = small(load_profile("miguel"), "smooth")
        from avatar.render import render

        im = render(sc, Pose(), (100, 120), ss=1)
        self.assertGreater(np.asarray(im)[..., 3].mean(), 20)


class AnimateTests(unittest.TestCase):
    def test_envelope_and_plan(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.wav"
            sr = 16000
            t = np.arange(sr * 2) / sr
            sig = (np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 2 * t) > 0) * 12000).astype(np.int16)
            with wave.open(str(f), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes(sig.tobytes())
            env = animate.read_envelope(f, 30)
        self.assertAlmostEqual(len(env), 60, delta=1)
        plan = animate.plan_frames(env, 30)
        self.assertEqual(plan, animate.plan_frames(env, 30))  # determinista
        self.assertIn("rest", {p["viseme"] for p in plan})
        self.assertTrue({"ah", "oh", "ee", "small"} & {p["viseme"] for p in plan})


class OverlayTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "falta ffmpeg")
    def test_overlay_on_synthetic_video(self):
        from avatar.overlay import colocar, overlay_avatar

        self.assertEqual(colocar("abajo-derecha", 1080, 1920, 300, 400, 24, 0), (756, 1520))
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in.mp4", Path(d) / "out.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x223355:s=216x384:r=10:d=2",
                 "-f", "lavfi", "-i", "sine=frequency=220:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-shortest", str(src)], check=True)
            prof = load_profile("miguel")
            prof["name"] = "test-overlay"
            overlay_avatar(src, dst, prof, size=(108, 128), ss=1, verbose=False)
            self.assertTrue(dst.exists() and dst.stat().st_size > 1000)
            frame = Path(d) / "f.png"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(dst), "-frames:v", "1", str(frame)], check=True)
            px = Image.open(frame).convert("RGB")
            self.assertNotEqual(px.getpixel((170, 340)), px.getpixel((5, 5)))  # el avatar tapa el fondo
        shutil.rmtree(Path(animate.CACHE_DIR) / next(
            (p.name for p in Path(animate.CACHE_DIR).glob("test-overlay-*")), "x"), ignore_errors=True)


class PhotoTests(unittest.TestCase):
    def test_suggest_profile_colors(self):
        img = Image.new("RGB", (400, 400), (230, 230, 230))
        img.paste((190, 140, 110), (120, 120, 280, 320))  # "cara"
        img.paste((20, 18, 18), (120, 80, 280, 124))  # "pelo"
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.png"
            img.save(f)
            prof = suggest_profile(f, "prueba", (120, 120, 160, 200))
        self.assertEqual(prof["name"], "prueba")
        self.assertTrue(prof["skin"]["tone"].startswith("#"))
        self.assertLess(int(prof["hair"]["color"][1:3], 16), 90)


if __name__ == "__main__":
    unittest.main()
