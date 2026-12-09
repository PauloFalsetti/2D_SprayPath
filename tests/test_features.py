"""Testes dos recursos da v15: polígonos, ângulos livres, espiral, grade, zonas, PWM, otimização etc."""
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

from spraypath import SprayFootprint, parse_gcode, deposition_map, uniformity, MachineParams, plan_to_gcode
from spraypath.geometry import Region
from spraypath.planner import RasterParams, plan_raster, grid_offsets, direction_angle, parse_directions, auto_margins
from spraypath.session import Settings, compute, parse_zones, build_plan, make_footprint
from spraypath.speedplan import plan_run, time_at, total_time, junction_speed
from spraypath import config, i18n
from spraypath.i18n import T


class TestGeometryPolygon(unittest.TestCase):
    def setUp(self):
        self.tri = Region.polygon([(0, 0), (10, 0), (0, 10)])

    def test_basic(self):
        self.assertAlmostEqual(self.tri.area(), 50.0)
        self.assertTrue(self.tri.contains(2, 2))
        self.assertFalse(self.tri.contains(8, 8))
        lo, hi = self.tri.extent(1, 0)
        self.assertEqual((lo, hi), (0.0, 10.0))
        cx, cy = self.tri.centroid
        self.assertAlmostEqual(cx, 10 / 3)

    def test_chord_and_crossing(self):
        t0, t1 = self.tri.chord((-5, 5), (1, 0))
        self.assertAlmostEqual(t0, 5.0, places=4)
        self.assertAlmostEqual(t1, 10.0, places=4)
        self.assertTrue(self.tri.crosses_segment((-5, 2), (20, 2)))
        self.assertFalse(self.tri.crosses_segment((-5, 12), (20, 12)))

    def test_grown_and_collapse(self):
        g = self.tri.grown(2.0)
        self.assertGreater(g.area(), self.tri.area())
        for x, y in self.tri.pts:
            self.assertTrue(g.contains(x, y))
        r_in = 50.0 / ((10 + 10 + 10 * math.sqrt(2)) / 2)            # raio inscrito do triângulo
        self.assertAlmostEqual(self.tri.grown(-1.0).area(), 50.0 * ((r_in - 1) / r_in) ** 2, places=4)
        self.assertTrue(self.tri.grown(-5).collapsed)

    def test_planning_on_polygon(self):
        fp = SprayFootprint.from_width(5.0)
        poly = Region.polygon([(100, 100), (130, 100), (140, 120), (115, 135), (95, 118)])
        e, o = auto_margins(fp, 5000, 500)
        p = RasterParams(cx=poly.cx, cy=poly.cy, width=poly.width, length=poly.length, shape="polygon", pts=poly.pts,
                         step=2.25, layers=3, edge_margin=e, overrun=o, directions=("h", "v", "d1"))
        pl = plan_raster(p)
        x0, y0, x1, y1 = pl.bbox
        pad = fp.r_max + 2
        dm = deposition_map(parse_gcode(plan_to_gcode(pl, MachineParams())), fp,
                            extent=(x0 - pad, y0 - pad, x1 + pad, y1 + pad))
        self.assertLess(uniformity(dm.roi_region(pl.region))["cv"], 0.01)


class TestShapesIO(unittest.TestCase):
    def test_formats(self):
        from spraypath.shapes_io import load_shape
        d = tempfile.mkdtemp()
        files = {
            "a.csv": "0,0\n30,0\n30,20\n0,20\n",
            "a.svg": '<svg><path d="M 0 0 L 40 0 L 40 20 L 0 20 Z"/></svg>',
            "a.dxf": "0\nSECTION\n2\nENTITIES\n0\nCIRCLE\n10\n5\n20\n5\n40\n10\n0\nENDSEC\n0\nEOF\n",
        }
        for name, text in files.items():
            with open(os.path.join(d, name), "w") as f:
                f.write(text)
        pts, w = load_shape(os.path.join(d, "a.csv"))
        reg = Region.polygon(pts)
        self.assertAlmostEqual(reg.width, 30)
        self.assertAlmostEqual(reg.cx, 0.0)
        self.assertAlmostEqual(Region.polygon(load_shape(os.path.join(d, "a.svg"))[0]).width, 40)
        self.assertAlmostEqual(Region.polygon(load_shape(os.path.join(d, "a.dxf"))[0]).width, 20, places=1)

    def test_concave_warns(self):
        from spraypath.shapes_io import load_shape
        d = tempfile.mkdtemp()
        path = os.path.join(d, "c.csv")
        with open(path, "w") as f:
            f.write("0,0\n10,0\n10,10\n5,3\n0,10\n")
        pts, warns = load_shape(path)
        self.assertTrue(warns)


class TestDirections(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(direction_angle("d2"), 135.0)
        self.assertEqual(direction_angle("30"), 30.0)
        self.assertEqual(direction_angle("200"), 20.0)
        self.assertEqual(parse_directions("30, 60;h"), ("30", "60", "h"))
        with self.assertRaises(ValueError):
            parse_directions("abc")

    def test_arbitrary_angle_homogeneous(self):
        r = compute(Settings(directions=("30", "120", "75"), layers=3))
        self.assertLess(r["u_area"]["cv"], 0.01)
        ang = math.radians(30)
        first = [s for s in r["plan"].segments if s.kind == "pass"][0]
        self.assertAlmostEqual(math.atan2(first.y1 - first.y0, first.x1 - first.x0) % math.pi, ang, places=6)


class TestContourPatterns(unittest.TestCase):
    def test_spiral_with_compensation(self):
        base = dict(sub_shape="circle", sub_w=40, pattern="spiral", layers=2, speed=1500)
        plain = compute(Settings(**base))
        comp = compute(Settings(flow_comp=True, **base))
        self.assertLess(comp["u_area"]["cv"], plain["u_area"]["cv"])
        self.assertLess(comp["u_area"]["cv"], 0.05)

    def test_concentric_runs_and_stays_in_bed(self):
        r = compute(Settings(sub_shape="ellipse", sub_w=60, sub_h=30, pattern="concentric", layers=2, speed=1500))
        for s in r["plan"].segments:
            self.assertTrue(0 <= min(s.x0, s.x1) and max(s.x0, s.x1) <= 220)
        self.assertLess(r["u_area"]["cv"], 0.5)

    def test_spiral_on_polygon(self):
        poly = Region.polygon([(0, 0), (30, 0), (36, 18), (15, 30), (-5, 15)])
        pts = tuple((x - poly.cx, y - poly.cy) for x, y in poly.pts)
        r = compute(Settings(sub_shape="polygon", sub_poly=pts, pattern="spiral", layers=2, speed=1500,
                             flow_comp=True))
        self.assertLess(r["u_area"]["cv"], 0.15)

    def test_spiral_speed_warning(self):
        r = compute(Settings(sub_shape="circle", sub_w=40, pattern="spiral", speed=6000))
        self.assertTrue(any("cannot follow curves" in m for l, m in r["checks"]))


class TestGridZonesMachine(unittest.TestCase):
    def test_grid_offsets_serpentine(self):
        o = grid_offsets(3, 2, 10, 5)
        self.assertEqual(len(o), 6)
        self.assertEqual([x for x, _ in o], [-10, 0, 10, 10, 0, -10])
        self.assertEqual([y for _, y in o], [-2.5] * 3 + [2.5] * 3)

    def test_multi_sample(self):
        r = compute(Settings(grid_nx=2, grid_ny=2, grid_px=80, grid_py=50, layers=2))
        self.assertEqual(len(r["areas"]), 4)
        self.assertEqual(len(r["plan"].layer_info), 8)
        for u in r["u_areas"]:
            self.assertLess(u["cv"], 0.01)
        self.assertTrue(any(s.startswith("; --- Amostra 4/4") for s in r["gcode"]))

    def test_zones_switch_spray_off(self):
        s = Settings(zones_text="rect 100 95 112 125")
        r = compute(s)
        zone = s.zones()[0][0]
        pl = r["plan"]
        self.assertTrue(any(not sg.spray for sg in pl.segments if sg.kind == "pass"))
        for sg in pl.segments:
            if sg.spray:
                self.assertFalse(zone.crosses_segment((sg.x0, sg.y0), (sg.x1, sg.y1)))
        inside = r["dm"].D[zone.contains(*np.meshgrid(r["dm"].x, r["dm"].y), tol=-3.0)]
        self.assertLess(inside.max(), 0.05 * r["u_area"]["mean"])

    def test_parse_zones_errors(self):
        z = parse_zones("# c\ncircle 50 50 10 h=12\nellipse 1 2 3 4")
        self.assertEqual(len(z), 2)
        self.assertEqual(z[0][1], 12.0)
        with self.assertRaises(ValueError):
            parse_zones("blob 1 2")

    def test_machine_offsets_and_bed_off(self):
        s = Settings(nozzle_off_x=5.0, nozzle_off_y=-3.0, bed_temp=0, start_gcode="M117 hello\n", end_gcode="G4 P1")
        r = compute(s)
        g = r["gcode"]
        self.assertFalse(any(l.startswith("M140") or l.startswith("M190") for l in g))
        self.assertIn("M117 hello", g)
        self.assertLess(g.index("G4 P1"), g.index("M84 ; motores off"))
        # a simulação aplica o offset de volta: a dose continua centrada na área
        self.assertLess(r["u_area"]["cv"], 0.01)

    def test_pwm_parsing(self):
        mv = parse_gcode("M106 S128\nG1 X10 F600\nM106 S255\nG1 X20\nM107\nG1 X30\nM106 S0\nG1 X40")
        self.assertAlmostEqual(mv[0].flow, 128 / 255)
        self.assertTrue(mv[0].spray and mv[1].spray and not mv[2].spray and not mv[3].spray)
        self.assertEqual(mv[1].flow, 1.0)

    def test_compensation_fixes_short_overrun(self):
        a = compute(Settings(auto_margin=False))
        b = compute(Settings(auto_margin=False, flow_comp=True))
        self.assertLess(b["u_area"]["cv"], a["u_area"]["cv"] / 2)
        self.assertTrue(any(l.startswith("M106 S") and "S255" not in l for l in b["gcode"]))


class TestPreflight(unittest.TestCase):
    def test_errors(self):
        r = compute(Settings(z_height=5, z_safe=5, sub_t=6))
        self.assertTrue(any(l == "error" and "hit the substrate" in m for l, m in r["checks"]))
        r = compute(Settings(sub_cx=20, sub_cy=20, nozzle_off_x=40))
        self.assertTrue(any(l == "error" and "travel range" in m for l, m in r["checks"]))
        r = compute(Settings(zones_text="rect 100 95 112 125 h=30"))
        self.assertTrue(any(l == "error" and "collision" in m for l, m in r["checks"]))

    def test_clean_default(self):
        r = compute(Settings())
        self.assertFalse([c for c in r["checks"] if c[0] in ("error", "warning")])


class TestSpeedPlan(unittest.TestCase):
    def test_single_segment_trapezoid(self):
        (v0, v1), = plan_run([(0, 0), (100, 0)], [50.0], 500.0)
        self.assertEqual((v0, v1), (0.0, 0.0))
        t = total_time(100.0, 0.0, 0.0, 50.0, 500.0)
        self.assertAlmostEqual(t, 95 / 50 + 2 * 0.1, places=6)     # cruzeiro + 2 rampas de 0,1 s

    def test_reversal_stops_and_straight_continues(self):
        self.assertEqual(junction_speed((1, 0), (-1, 0), 10, 10, 50.0, 500.0), 0.0)
        self.assertEqual(junction_speed((1, 0), (1, 0), 10, 10, 50.0, 500.0), 50.0)
        mid = plan_run([(0, 0), (50, 0), (100, 0)], [50.0, 50.0], 500.0)
        self.assertAlmostEqual(mid[0][1], 50.0)

    def test_time_monotonic(self):
        s = np.linspace(0, 30, 50)
        t = time_at(s, 30.0, 0.0, 0.0, 40.0, 400.0)
        self.assertTrue(np.all(np.diff(t) >= 0))


class TestTools(unittest.TestCase):
    def test_optimize(self):
        from spraypath.optimize import optimize
        s = Settings(layers=2)
        res = optimize(s, target_dose_value=0.03, max_layers=3)
        self.assertTrue(res)
        c = res[0]
        self.assertLess(abs(c.dose_error), 0.05)
        self.assertLess(c.cv, 0.02)
        self.assertEqual(res, sorted(res, key=lambda x: x.score))
        none = optimize(s, target_dose_value=0.03, max_layers=3, max_time_min=0.001)
        self.assertEqual(none, [])
        with self.assertRaises(ValueError):
            optimize(s, target_um=1.0)       # sem modelo calibrado não há espessura

    def test_calibration_recovers_gaussian(self):
        from spraypath.calibration import fit_line_profile
        y = np.linspace(-9, 9, 91)
        prof = 0.1 + 2.0 / (1.5 * math.sqrt(2 * math.pi)) * np.exp(-y ** 2 / (2 * 1.5 ** 2))
        prof += np.random.default_rng(3).normal(0, 0.003, y.size)
        f = fit_line_profile(y, prof, 3000)
        self.assertAlmostEqual(f["sigma"], 1.5, delta=0.05)
        self.assertAlmostEqual(f["Q"], 2.0 * 50.0, delta=3.0)
        fp, _ = make_footprint(Settings(cal_sigma=f["sigma"], cal_Q=f["Q"]))
        self.assertAlmostEqual(fp.sigma_eff, 1.5, delta=0.1)

    def test_compare_and_load(self):
        from spraypath.compare import compare, load_measurement
        r = compute(Settings())
        dm = r["dm"]
        d = tempfile.mkdtemp()
        path = os.path.join(d, "m.csv")
        V = dm.D[::5, ::5]
        np.savetxt(path, V, delimiter=",")
        ext = (dm.x[0], dm.y[0], dm.x[-1], dm.y[-1])
        meas = load_measurement(path, ext)
        c = compare(dm, meas, r["area"])
        self.assertLess(c["metrics"]["rmse"], 0.02)
        # formato x,y,valor
        X, Y = np.meshgrid(dm.x[::10], dm.y[::10])
        np.savetxt(os.path.join(d, "xyz.csv"), np.c_[X.ravel(), Y.ravel(), dm.D[::10, ::10].ravel()], delimiter=",")
        c2 = compare(dm, load_measurement(os.path.join(d, "xyz.csv")), r["area"])
        self.assertLess(c2["metrics"]["rmse"], 0.05)
        with self.assertRaises(ValueError):
            load_measurement(path, None)

    def test_animation_frames_accumulate(self):
        from spraypath.animation import build_frames
        r = compute(Settings(layers=2))
        dm = r["dm"]
        a = build_frames(r["moves"], r["fp"], 500, (dm.x[0], dm.y[0], dm.x[-1], dm.y[-1]), n_frames=6)
        totals = [D.sum() for _, D in a["frames"]]
        self.assertEqual(len(totals), 6)
        self.assertTrue(all(b >= a_ - 1e-9 for a_, b in zip(totals, totals[1:])))
        self.assertGreater(totals[-1], 0)


class TestConfigAndI18n(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("SPRAYPATH_HOME")
        os.environ["SPRAYPATH_HOME"] = tempfile.mkdtemp()

    def tearDown(self):
        if self.old is None:
            os.environ.pop("SPRAYPATH_HOME", None)
        else:
            os.environ["SPRAYPATH_HOME"] = self.old
        i18n.set_language("en")

    def test_session_machines_recent_language(self):
        self.assertIsNone(config.load_last())
        config.save_last({"STEP": "3"})
        self.assertEqual(config.load_last()["STEP"], "3")
        config.save_machine("Minha impressora", {"BED_X": "300"})
        self.assertEqual(config.list_machines(), ["Minha impressora"])
        self.assertEqual(config.load_machine("Minha impressora")["BED_X"], "300")
        config.delete_machine("Minha impressora")
        self.assertEqual(config.list_machines(), [])
        p = os.path.join(os.environ["SPRAYPATH_HOME"], "p.json")
        open(p, "w").write("{}")
        config.add_recent(p)
        self.assertEqual(config.recent_presets(), [os.path.abspath(p)])
        config.set_language("pt")
        self.assertEqual(config.get_language(), "pt")

    def test_translation(self):
        i18n.set_language("pt")
        self.assertEqual(T("Generate G-code"), "Gerar G-code")
        self.assertIn("colisão", T("Obstacle 1 (height 30 mm) is crossed by 4 move(s) at nozzle height 10 mm: "
                                   "collision."))
        i18n.set_language("en")
        self.assertEqual(T("Generate G-code"), "Generate G-code")
        self.assertIn("no room", T("Sem espaço na mesa para a linha de teste abaixo do raster.").lower().replace(
            "no room on the bed", "no room"))
        self.assertTrue(T("gaussiana, largura (2·r90) = 5 mm").startswith("Gaussian, width"))

    def test_all_ui_strings_translated(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
        import extract_i18n
        from spraypath.i18n_pt import PT
        internal = {"continuous", "d1", "d2", "h", "manual", "offset", "per_pass", "rectangle", "typed", "v",
                    "x0", "x1", "y0", "y1", "zigzag"}
        missing = [s for s in extract_i18n.collect() if s not in PT and s not in internal]
        self.assertEqual(missing, [])


@unittest.skipUnless(os.environ.get("DISPLAY") or sys.platform in ("win32", "darwin"), "sem display")
class TestGUI(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("SPRAYPATH_HOME")
        os.environ["SPRAYPATH_HOME"] = tempfile.mkdtemp()

    def tearDown(self):
        if self.old is None:
            os.environ.pop("SPRAYPATH_HOME", None)
        else:
            os.environ["SPRAYPATH_HOME"] = self.old
        i18n.set_language("en")

    def test_selftest(self):
        from spraypath.gui import run_selftest
        out = os.path.join(os.environ["SPRAYPATH_HOME"], "st.log")
        self.assertEqual(run_selftest(out), 0, open(out).read())

    def test_portuguese_ui_builds_and_presets_roundtrip(self):
        import tkinter as tk
        from spraypath.gui import App
        i18n.set_language("pt")
        root = tk.Tk()
        try:
            app = App(root, restore=False)
            app.set_values(SUB_SHAPE="circle", SUB_W=30, PATTERN="spiral", DIR_D1=True, ANGLES="30")
            app.update_preview(quiet=True, sync=True)
            self.assertEqual(app.last["area"].kind, "ellipse")
            state = app.collect_state()
            self.assertEqual(state["SUB_SHAPE"], "circle")           # valor interno, não o rótulo traduzido
            i18n.set_language("en")
            root2 = tk.Tk()
            try:
                app2 = App(root2, restore=False)
                app2.apply_state(state, update=False)
                self.assertEqual(app2.val("SUB_SHAPE"), "circle")
                self.assertEqual(app2.read_settings().pattern, "spiral")
                self.assertIn("30", app2.read_settings().directions)
                # preset antigo (v14) com padrão "cross"
                app2.apply_state({"PATTERN": "x", "AREA_X": "40", "STEP": "3"}, update=False)
                s = app2.read_settings()
                self.assertEqual((s.directions, s.area_mode, s.step), (("h",), "typed", 3.0))
            finally:
                root2.destroy()
        finally:
            root.destroy()

    def test_threaded_update_shows_latest(self):
        import tkinter as tk
        import time
        from spraypath.gui import App
        root = tk.Tk()
        try:
            app = App(root, restore=False)
            app.vars["STEP"].set("3")
            app.update_preview(quiet=True)
            app.vars["STEP"].set("2")
            app.update_preview(quiet=True)
            t = time.time()
            while (app._job is not None or app._pending) and time.time() - t < 60:
                root.update()
                time.sleep(0.02)
            root.update()
            self.assertEqual(app.last["settings"].step, 2.0)
        finally:
            root.destroy()


class TestExamplePresets(unittest.TestCase):
    """Todos os exemplos do manual (examples/*.json) carregam, calculam e passam no preflight."""

    def test_examples_load_and_are_clean(self):
        import glob
        import json
        import tkinter as tk
        from spraypath.gui import App
        from spraypath.preflight import ERROR
        root_dir = os.path.join(os.path.dirname(__file__), "..", "examples")
        files = sorted(glob.glob(os.path.join(root_dir, "*.json")))
        self.assertGreaterEqual(len(files), 12)
        i18n.set_language("pt")
        root = tk.Tk()
        try:
            app = App(root, restore=False)
            defaults = app.collect_state()
            for f in files:
                with self.subTest(os.path.basename(f)):
                    app.apply_state(defaults, update=False)
                    data = json.load(open(f, encoding="utf-8"))
                    app.apply_state(data, update=False)
                    app.update_preview(quiet=True, sync=True)
                    r = app.last
                    self.assertTrue(r, "plano não calculado")
                    self.assertFalse([c for c in r["checks"] if c[0] == ERROR], r["checks"])
                    self.assertLess(r["u_area"]["cv"], 0.05)
        finally:
            root.destroy()
            i18n.set_language("en")


if __name__ == "__main__":
    unittest.main()
