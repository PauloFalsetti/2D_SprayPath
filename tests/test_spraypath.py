"""Testes do núcleo do 2D SprayPath (rode com: python3 -m unittest discover -s tests)."""
import math
import os
import sys
import unittest
import warnings

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

from spraypath import (SprayFootprint, RasterParams, plan_raster, auto_margins, MachineParams,
                       plan_to_gcode, parse_gcode, deposition_map, uniformity)
from spraypath.geometry import Region
from spraypath.planner import _crosses, DIRECTIONS
from spraypath.session import Settings, compute

MODEL = {
    "format": "spraycoater-model", "version": 1,
    "points": [
        {"h": h, "Q": math.exp(4.2 - 0.0063 * h), "sigma_eff": 0.64 + 0.107 * h,
         "r": list(np.linspace(0, 6 * (0.64 + 0.107 * h), 300)),
         "phi": list(np.exp(-0.5 * (np.linspace(0, 6, 300)) ** 2))}
        for h in (20.0, 30.0, 40.0, 50.0)
    ],
    "coef": {"sigma_eff": [0.64, 0.107, 1.0], "lnQ": [4.2, -0.0063, 1.0]},
    "unit": "OD", "k": 0.05, "film_density": 1.8,
}


def params(fp, **kw):
    e, o = auto_margins(fp, kw.get("feed", 5000), 500)
    base = dict(cx=110, cy=110, width=50, length=20, step=fp.suggest_pitch(0.02), layers=4,
                feed=5000, edge_margin=e, overrun=o)
    base.update(kw)
    return RasterParams(**base)


class TestFootprint(unittest.TestCase):
    def test_width_gaussian(self):
        fp = SprayFootprint.from_width(5.0, Q=2.0)
        self.assertAlmostEqual(fp.Q, 2.0, places=2)
        self.assertAlmostEqual(fp.r90, 2.5, places=2)

    def test_model_scaling(self):
        fp = SprayFootprint.from_model_json(MODEL, 35.0)
        self.assertAlmostEqual(fp.Q, math.exp(4.2 - 0.0063 * 35), delta=0.01 * fp.Q)
        self.assertAlmostEqual(fp.sigma_eff, 0.64 + 0.107 * 35, delta=0.03)
        self.assertAlmostEqual(fp.thickness_um(0.09), 1.0)

    def test_model_extrapolation_warns(self):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            SprayFootprint.from_model_json(MODEL, 10.0)
        self.assertTrue(any("fora da faixa" in str(x.message) for x in w))

    def test_ripple_monotonic_and_suggest(self):
        fp = SprayFootprint.gaussian(2.0)
        self.assertLess(fp.ripple(3.0), fp.ripple(5.0))
        d = fp.suggest_pitch(0.02)
        self.assertLessEqual(fp.ripple(d), 0.0201)
        self.assertGreater(fp.ripple(d * 1.1), 0.02)


class TestPlanner(unittest.TestCase):
    def setUp(self):
        self.fp = SprayFootprint.from_width(5.0)

    def test_passes_follow_selected_directions(self):
        for d, ang in DIRECTIONS.items():
            pl = plan_raster(params(self.fp, directions=(d,), layers=1, spray_mode="per_pass"))
            c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            for s in pl.segments:
                if s.kind == "pass":
                    L = s.length
                    self.assertAlmostEqual(abs((s.x1 - s.x0) * sn - (s.y1 - s.y0) * c) / L, 0.0, places=6)

    def test_layers_cycle_directions(self):
        pl = plan_raster(params(self.fp, directions=("d2", "h", "v"), layers=5))
        self.assertEqual([li["orientation"] for li in pl.layer_info], ["d2", "h", "v", "d2", "h"])

    def test_no_spray_on_crossing_outside_passes(self):
        for mode in ("continuous", "manual"):
            pl = plan_raster(params(self.fp, layers=5, spray_mode=mode, test_line=True))
            for s in pl.segments:
                if s.spray and s.kind != "pass":
                    self.assertFalse(_crosses((s.x0, s.y0), (s.x1, s.y1), pl.target), s)

    def test_lines_cover_target_plus_margin(self):
        p = params(self.fp, directions=("h",), layers=1)
        pl = plan_raster(p)
        ys = sorted({s.y0 for s in pl.segments if s.kind == "pass"})
        self.assertLessEqual(ys[0], p.cy - p.length / 2 - p.edge_margin + 1e-9)
        self.assertGreaterEqual(ys[-1], p.cy + p.length / 2 + p.edge_margin - 1e-9)
        self.assertTrue(np.allclose(np.diff(ys), p.step))
        for s in pl.segments:
            if s.kind == "stepover":
                self.assertTrue(abs(s.x0 - p.cx) >= p.width / 2 + p.overrun - 1e-9)

    def test_interleave_phases(self):
        pl = plan_raster(params(self.fp, directions=("h",), layers=3, step=6.0))
        phases = sorted(li["phase_mm"] for li in pl.layer_info)
        self.assertTrue(np.allclose(np.diff(phases), 2.0))

    def test_bed_clipping_warns(self):
        pl = plan_raster(params(self.fp, cx=10, cy=10))
        self.assertTrue(pl.warnings)
        for s in pl.segments:
            self.assertGreaterEqual(min(s.x0, s.x1, s.y0, s.y1), 0.0)


class TestNewFeatures(unittest.TestCase):
    def setUp(self):
        self.fp = SprayFootprint.from_width(5.0)

    def test_centered_return_hits_midpoints(self):
        step = 4.0
        pl = plan_raster(params(self.fp, directions=("h",), layers=1, step=step, centered_return=True,
                                spray_mode="per_pass"))
        ys = [s.y0 for s in pl.segments if s.kind == "pass"]
        n = len(ys)
        half = (n + 1) // 2
        out, back = ys[:half], ys[half:]
        self.assertTrue(np.allclose(np.diff(out), 2 * step))           # ida em 2Δ
        self.assertTrue(np.allclose(np.diff(back), -2 * step))         # volta em 2Δ ...
        for yb in back:                                                  # ... exatamente no centro
            self.assertTrue(any(abs(yb - (a + step)) < 1e-9 for a in out))
        self.assertEqual(sorted(ys), sorted(set(ys)))
        # a mesma coleção de linhas do zigue-zague normal
        ref = plan_raster(params(self.fp, directions=("h",), layers=1, step=step, spray_mode="per_pass"))
        self.assertTrue(np.allclose(sorted(ys), sorted(s.y0 for s in ref.segments if s.kind == "pass")))

    def test_centered_return_alternates_direction(self):
        pl = plan_raster(params(self.fp, directions=("h",), layers=1, centered_return=True,
                                spray_mode="per_pass"))
        dirs = [s.x1 > s.x0 for s in pl.segments if s.kind == "pass"]
        self.assertTrue(all(a != b for a, b in zip(dirs, dirs[1:])))

    def test_ellipse_passes_stay_within_grown_region(self):
        for shape, w, l in (("ellipse", 40, 40), ("ellipse", 60, 30)):
            p = params(self.fp, shape=shape, width=w, length=l, directions=("h", "v", "d1", "d2"))
            pl = plan_raster(p)
            grown = pl.region.grown(p.overrun)
            for s in pl.segments:
                if s.kind == "pass":
                    self.assertTrue(grown.contains(s.x0, s.y0, tol=1e-6) and grown.contains(s.x1, s.y1, tol=1e-6))
            for s in pl.segments:
                if s.spray and s.kind != "pass":
                    self.assertFalse(pl.region.crosses_segment((s.x0, s.y0), (s.x1, s.y1)), s)

    def test_geometry(self):
        e = Region("ellipse", 10, 5, 8, 4)
        self.assertAlmostEqual(e.support(1, 0), 4.0)
        self.assertAlmostEqual(e.support(0, 1), 2.0)
        t0, t1 = e.chord((0, 5), (1, 0))
        self.assertAlmostEqual(t0, 6.0)
        self.assertAlmostEqual(t1, 14.0)
        self.assertTrue(e.crosses_segment((0, 5), (20, 5)))
        self.assertFalse(e.crosses_segment((0, 8), (20, 8)))
        r = Region("rect", 0, 0, 10, 10)
        self.assertFalse(r.crosses_segment((-10, 5), (10, 5)))          # sobre a borda
        self.assertTrue(r.crosses_segment((-10, 0), (10, 0)))

    def test_area_modes(self):
        s = Settings(sub_shape="rectangle", sub_w=50, sub_h=20, area_mode="offset", off_x=3, off_y=-2)
        a = s.area_region()
        self.assertEqual((a.width, a.length, a.cx, a.cy), (56, 16, 110, 110))
        s = Settings(sub_shape="circle", sub_w=40, area_mode="offset", off_x=2, off_y=99)
        a = s.area_region()
        self.assertEqual((a.kind, a.width, a.length), ("ellipse", 44, 44))
        s = Settings(sub_shape="ellipse", sub_w=40, sub_h=20, sub_cx=100, sub_cy=90, area_mode="typed",
                     area_w=30, area_h=12, area_dx=1, area_dy=-1)
        a = s.area_region()
        self.assertEqual((a.kind, a.width, a.length, a.cx, a.cy), ("ellipse", 30, 12, 101, 89))
        with self.assertRaises(ValueError):
            Settings(sub_w=10, sub_h=10, off_x=-6, off_y=-6).area_region()

    def test_compute_end_to_end(self):
        for kw in (dict(), dict(sub_shape="circle", sub_w=30, off_x=2, directions=("h", "v", "d1", "d2")),
                   dict(sub_shape="ellipse", sub_w=40, sub_h=20, centered_return=True, directions=("d1",))):
            r = compute(Settings(**kw))
            self.assertLess(r["u_area"]["cv"], 0.02, kw)
            self.assertLess(r["u_sub"]["cv"], 0.02, kw)
            self.assertTrue(any(l.startswith("G1 X") for l in r["gcode"]))


class TestHomogeneity(unittest.TestCase):
    def test_new_plan_is_homogeneous(self):
        fp = SprayFootprint.from_model_json(MODEL, 20.0)
        for mode in ("continuous", "per_pass"):
            p = params(fp, spray_mode=mode)
            pl = plan_raster(p)
            mv = parse_gcode(plan_to_gcode(pl, MachineParams()))
            dm = deposition_map(mv, fp, accel=500)
            u = uniformity(dm.roi(pl.target))
            self.assertLess(u["cv"], 0.01)
            # dose média = camadas · Q / (v·Δ)
            expected = p.layers * fp.dose_per_layer(p.feed / 60, p.step)
            self.assertAlmostEqual(u["mean"], expected, delta=0.02 * expected)

    def test_diagonal_and_ellipse_are_homogeneous(self):
        fp = SprayFootprint.from_width(5.0)
        cases = (dict(directions=("d1",), layers=2), dict(directions=("d2",), layers=2),
                 dict(directions=("h", "v", "d1", "d2")),
                 dict(shape="ellipse", width=40, length=40, directions=("h", "v", "d1", "d2")),
                 dict(shape="ellipse", width=60, length=30, directions=("d2",), layers=3),
                 dict(directions=("h",), centered_return=True, layers=2))
        for kw in cases:
            pl = plan_raster(params(fp, **kw))
            x0, y0, x1, y1 = pl.bbox
            pad = fp.r_max + 2
            dm = deposition_map(parse_gcode(plan_to_gcode(pl, MachineParams())), fp,
                                extent=(x0 - pad, y0 - pad, x1 + pad, y1 + pad))
            self.assertLess(uniformity(dm.roi_region(pl.region))["cv"], 0.01, kw)

    def test_interleave_beats_plain_raster(self):
        fp = SprayFootprint.from_width(5.0)
        cv = {}
        for il in (False, True):
            pl = plan_raster(params(fp, step=6.0, layers=4, interleave=il))
            dm = deposition_map(parse_gcode(plan_to_gcode(pl, MachineParams())), fp)
            cv[il] = uniformity(dm.roi(pl.target))["cv"]
        self.assertLess(cv[True], cv[False] / 5)


class TestParser(unittest.TestCase):
    def test_parser_basics(self):
        g = "G90\nG92 X0 Y0 Z0\nM106 S255\nG4 P500\nG1 X10 Y0 F600\nM107\nG1 X10 Y10\nM106 S0\nG91\nG1 X5"
        mv = parse_gcode(g)
        self.assertEqual(mv[0].dwell, 0.5)
        self.assertTrue(mv[0].spray and mv[1].spray)
        self.assertFalse(mv[2].spray)
        self.assertEqual((mv[3].x0, mv[3].x1), (10.0, 15.0))

    def test_constant_speed_dose(self):
        fp = SprayFootprint.gaussian(1.0, Q=1.0)
        mv = parse_gcode("M106\nG1 X100 Y0 F600")      # 10 mm/s
        dm = deposition_map(mv, fp, accel=float("inf"))
        x, prof = dm.profile("x", 0.0)
        mid = prof[(x > 40) & (x < 60)].mean()
        self.assertAlmostEqual(mid, 1.0 / (math.sqrt(2 * math.pi) * 1.0 * 10.0), delta=0.002)


if __name__ == "__main__":
    unittest.main()
