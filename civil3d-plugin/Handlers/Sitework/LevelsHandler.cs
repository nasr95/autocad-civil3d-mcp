using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Civil3DMcp.Geo;

namespace Civil3DMcp.Handlers
{
    /// <summary>Grading checks and levels: slopes, plot levels from the front street, and pad cut/fill.</summary>
    public static class LevelsHandler
    {
        const int MaxSamples = 40000;

        /// <summary>Cell centres inside a polygon on a square grid.</summary>
        static List<V2> Grid(IReadOnlyList<V2> poly, double step)
        {
            if (step <= 0) throw new ArgumentException("spacing must be positive.");
            double x0 = poly.Min(p => p.X), x1 = poly.Max(p => p.X), y0 = poly.Min(p => p.Y), y1 = poly.Max(p => p.Y);
            if ((x1 - x0) / step * ((y1 - y0) / step) > MaxSamples)
                throw new ArgumentException($"Too many samples; use a larger spacing than {step}.");
            var res = new List<V2>();
            for (double x = x0 + step / 2; x < x1; x += step)
                for (double y = y0 + step / 2; y < y1; y += step)
                {
                    var q = new V2(x, y);
                    if (Planar.Contains(poly, q)) res.Add(q);
                }
            if (res.Count == 0) res.Add(Planar.Centroid(poly));
            return res;
        }

        static List<V2> Outline(Ctx c, Args a, DBObject surface)
        {
            if (a.Has("boundary")) return Shapes.Polygon(c, c.Find(a.Str("boundary")), out _);
            var e = ((Entity)surface).GeometricExtents;
            return new List<V2>
            {
                new V2(e.MinPoint.X, e.MinPoint.Y), new V2(e.MaxPoint.X, e.MinPoint.Y),
                new V2(e.MaxPoint.X, e.MaxPoint.Y), new V2(e.MinPoint.X, e.MaxPoint.Y)
            };
        }

        [Tool("grading.check", ReadOnly = true)]
        public static object Check(Args a, Ctx c)
        {
            var surface = Shapes.Surface(c, a.NeedStr("surface"));
            var poly = Outline(c, a, surface);
            double step = a.Dbl("spacing", Math.Max(1, Math.Sqrt(Planar.Area(poly) / 2000)));
            double? max = a.Has("max_slope") ? a.Dbl("max_slope") : null, min = a.Has("min_slope") ? a.Dbl("min_slope") : null;
            var cells = new List<(V2 p, double z, double slope, double downhill)>();
            int outside = 0;
            double h = step / 2;
            foreach (var p in Grid(poly, step))
            {
                double? z = Shapes.Elevation(surface, p.X, p.Y),
                        xa = Shapes.Elevation(surface, p.X - h, p.Y), xb = Shapes.Elevation(surface, p.X + h, p.Y),
                        ya = Shapes.Elevation(surface, p.X, p.Y - h), yb = Shapes.Elevation(surface, p.X, p.Y + h);
                if (z == null || xa == null || xb == null || ya == null || yb == null) { outside++; continue; }
                double gx = (xb.Value - xa.Value) / step, gy = (yb.Value - ya.Value) / step;
                cells.Add((p, z.Value, 100 * Math.Sqrt(gx * gx + gy * gy),
                           (Math.Atan2(-gy, -gx) * 180 / Math.PI + 360) % 360));
            }
            if (cells.Count == 0) throw new InvalidOperationException("No samples fell on the surface inside that outline.");
            var over = max.HasValue ? cells.Where(x => x.slope > max.Value + 1e-9).ToList() : new();
            var under = min.HasValue ? cells.Where(x => x.slope < min.Value - 1e-9).ToList() : new();
            double cell = step * step;
            int limit = a.Int("limit", 15);
            object Show((V2 p, double z, double slope, double downhill) x) => new
            {
                x = Shapes.R(x.p.X), y = Shapes.R(x.p.Y), z = Shapes.R(x.z), slope_percent = Shapes.R(x.slope, 2),
                downhill_degrees_from_east = Shapes.R(x.downhill, 0)
            };
            var bands = new[] { 0.5, 1, 2, 5, 8.33, 15, 33.3 };
            return new
            {
                samples = cells.Count, outside_surface = outside, spacing = Shapes.R(step, 2),
                elevation_min = Shapes.R(cells.Min(x => x.z)), elevation_max = Shapes.R(cells.Max(x => x.z)),
                slope_min = Shapes.R(cells.Min(x => x.slope), 2), slope_avg = Shapes.R(cells.Average(x => x.slope), 2),
                slope_max = Shapes.R(cells.Max(x => x.slope), 2),
                area_by_slope_up_to = bands.Select((b, i) => new
                {
                    percent = b,
                    area = Shapes.R(cells.Count(x => x.slope <= b && (i == 0 || x.slope > bands[i - 1])) * cell, 1)
                }).ToList(),
                area_steeper_than_last = Shapes.R(cells.Count(x => x.slope > bands[^1]) * cell, 1),
                too_steep = max.HasValue ? new { limit_percent = max, count = over.Count, area = Shapes.R(over.Count * cell, 1),
                    worst = over.OrderByDescending(x => x.slope).Take(limit).Select(Show).ToList() } : null,
                too_flat = min.HasValue ? new { limit_percent = min, count = under.Count, area = Shapes.R(under.Count * cell, 1),
                    worst = under.OrderBy(x => x.slope).Take(limit).Select(Show).ToList() } : null
            };
        }

        static List<Point3d> Vertices(Args a, Ctx c, out bool closed)
        {
            closed = false;
            if (a.Has("points")) return a.Pts("points");
            return Shapes.Path(c, c.Find(a.NeedStr("handle")), out closed, out _);
        }

        [Tool("grading.segments", ReadOnly = true)]
        public static object Segments(Args a, Ctx c)
        {
            var pts = Vertices(a, c, out var closed);
            if (pts.Count < 2) throw new ArgumentException("At least two points are needed.");
            double? max = a.Has("max_slope") ? a.Dbl("max_slope") : null, min = a.Has("min_slope") ? a.Dbl("min_slope") : null;
            var res = new List<object>();
            int n = closed ? pts.Count : pts.Count - 1, bad = 0;
            double station = 0;
            for (int i = 0; i < n; i++)
            {
                Point3d p = pts[i], q = pts[(i + 1) % pts.Count];
                double run = Shapes.V(p).DistanceTo(Shapes.V(q));
                double? slope = run > 1e-6 ? (q.Z - p.Z) / run * 100 : null;
                string flag = null;
                if (slope == null) flag = "zero length in plan";
                else if (max.HasValue && Math.Abs(slope.Value) > max.Value + 1e-9) flag = "too steep";
                else if (min.HasValue && Math.Abs(slope.Value) < min.Value - 1e-9) flag = "too flat";
                if (flag != null) bad++;
                res.Add(new
                {
                    segment = i + 1, station = Shapes.R(station), length = Shapes.R(run), z_start = Shapes.R(p.Z),
                    z_end = Shapes.R(q.Z), slope_percent = slope.HasValue ? Shapes.R(slope.Value, 3) : (double?)null, flag
                });
                station += run;
            }
            return new { segments = res.Count, flagged = bad, length = Shapes.R(station), list = res };
        }

        [Tool("grading.set_slope")]
        public static object SetSlope(Args a, Ctx c)
        {
            var id = c.Find(a.NeedStr("handle"));
            var o = c.Open(id, true);
            bool feature = Shapes.IsFeatureLine(o);
            if (!(o is Polyline3d || o is Line || feature))
                throw new ArgumentException("Needs a 3D polyline, line or feature line. A 2D polyline has one elevation: "
                                            + "make a 3D polyline (drafting.polyline3d) or feature line first.");
            var pts = Shapes.Path(c, id, out var closed, out _);
            if (closed) throw new ArgumentException("The line is closed; a single slope can't run around a loop.");
            bool reverse = a.Bool("reverse");
            if (reverse) pts.Reverse();
            var dist = new double[pts.Count];
            for (int i = 1; i < pts.Count; i++) dist[i] = dist[i - 1] + Shapes.V(pts[i - 1]).DistanceTo(Shapes.V(pts[i]));
            double total = dist[^1];
            if (total < 1e-6) throw new ArgumentException("The line has no length.");
            double z0 = a.Has("start_elevation") ? a.Dbl("start_elevation") : pts[0].Z;
            double slope;
            if (a.Has("slope")) slope = a.Dbl("slope") / 100;
            else if (a.Has("end_elevation")) slope = (a.Dbl("end_elevation") - z0) / total;
            else throw new ArgumentException("Give slope (percent, + rises) or end_elevation.");
            var z = dist.Select(d => z0 + slope * d).ToArray();
            if (reverse) { Array.Reverse(z); }
            if (o is Line ln)
            {
                ln.StartPoint = new Point3d(ln.StartPoint.X, ln.StartPoint.Y, z[0]);
                ln.EndPoint = new Point3d(ln.EndPoint.X, ln.EndPoint.Y, z[^1]);
            }
            else if (o is Polyline3d p3)
            {
                int i = 0;
                foreach (ObjectId vid in p3)
                {
                    var v = (PolylineVertex3d)c.Open(vid, true);
                    if (v.VertexType == Vertex3dType.ControlVertex) continue;
                    v.Position = new Point3d(v.Position.X, v.Position.Y, z[i++]);
                }
            }
            else
                for (int i = 0; i < z.Length; i++) Reflect.Call(o, "SetPointElevation", i, z[i]);
            var ends = reverse ? (z[^1], z[0]) : (z[0], z[^1]);
            return new
            {
                handle = Ctx.H(id), length = Shapes.R(total), slope_percent = Shapes.R(slope * 100, 4),
                start_elevation = Shapes.R(ends.Item1), end_elevation = Shapes.R(ends.Item2), vertices = z.Length
            };
        }

        /// <summary>Street/kerb lines the plots face, as 3D paths.</summary>
        internal static List<List<Point3d>> Fronts(Ctx c, Args a)
        {
            var res = c.FindMany(a.Strs("front_lines")).Select(id => Shapes.Path(c, id, out _, out _)).ToList();
            if (res.Count == 0) throw new ArgumentException("front_lines (the kerb or street lines the plots face) is needed.");
            return res;
        }

        static (double dist, double z) Nearest(List<List<Point3d>> lines, V2 q)
        {
            double best = double.MaxValue, z = 0;
            foreach (var line in lines)
                for (int i = 0; i + 1 < line.Count; i++)
                {
                    V2 a = Shapes.V(line[i]), d = Shapes.V(line[i + 1]) - a;
                    double len2 = d.Dot(d), t = len2 < 1e-18 ? 0 : Math.Max(0, Math.Min(1, (q - a).Dot(d) / len2));
                    double dist = q.DistanceTo(a + d * t);
                    if (dist < best) { best = dist; z = line[i].Z + (line[i + 1].Z - line[i].Z) * t; }
                }
            return (best, z);
        }

        /// <summary>Which edges of a plot face a street: those whose midpoint is as close as the closest one (+ tol),
        /// so a corner plot gets both of its street sides.</summary>
        internal static List<int> FrontEdges(IReadOnlyList<V2> poly, List<List<Point3d>> lines, double tol)
        {
            var d = Enumerable.Range(0, poly.Count)
                .Select(i => Nearest(lines, (poly[i] + poly[(i + 1) % poly.Count]) * 0.5).dist).ToList();
            double min = d.Min();
            return Enumerable.Range(0, poly.Count).Where(i => d[i] <= min + tol).ToList();
        }

        internal static string Label(Ctx c, ObjectId id, IReadOnlyList<V2> poly, int index) =>
            SubdivisionHandler.NumberOf(c, id) ?? $"#{index + 1}";

        [Tool("grading.plot_levels", ReadOnly = true)]
        public static object PlotLevels(Args a, Ctx c)
        {
            var ids = Shapes.Selection(c, a, "plots");
            var lines = Fronts(c, a);
            var surface = a.Has("surface") ? Shapes.Surface(c, a.Str("surface")) : null;
            double above = a.Dbl("above_kerb", 0.15), round = a.Dbl("round_to", 0.05), ffl = a.Dbl("ffl_above_fgl", 0.30),
                   step = a.Dbl("spacing", 0.5), tol = a.Dbl("tolerance", 0.5);
            var res = new List<object>();
            var warnings = new List<string>();
            for (int k = 0; k < ids.Count; k++)
            {
                var poly = Shapes.Polygon(c, ids[k], out _);
                var name = Label(c, ids[k], poly, k);
                var z = new List<double>();
                double length = 0;
                foreach (int i in FrontEdges(poly, lines, tol))
                {
                    V2 p = poly[i], q = poly[(i + 1) % poly.Count];
                    double len = p.DistanceTo(q);
                    length += len;
                    int n = Math.Max(1, (int)Math.Ceiling(len / Math.Max(0.05, step)));
                    for (int s = 0; s <= n; s++)
                    {
                        var at = p + (q - p) * ((double)s / n);
                        if (surface != null) { var e = Shapes.Elevation(surface, at.X, at.Y); if (e.HasValue) z.Add(e.Value); }
                        else z.Add(Nearest(lines, at).z);
                    }
                }
                var centre = Planar.Centroid(poly);
                bool none = z.Count == 0 || (surface == null && z.All(v => Math.Abs(v) < 1e-9));
                if (none) warnings.Add($"{name}: no kerb elevations (2D street line or outside the surface); levels left blank.");
                double? max = none ? null : z.Max(), minZ = none ? null : z.Min();
                double? fgl = none ? null : Planar.RoundUp(max.Value + above, round);
                res.Add(new
                {
                    plot = name, handle = Ctx.H(ids[k]), front_length = Shapes.R(length, 2),
                    kerb_max = max.HasValue ? Shapes.R(max.Value) : (double?)null,
                    kerb_min = minZ.HasValue ? Shapes.R(minZ.Value) : (double?)null,
                    fgl, ffl = fgl.HasValue ? Shapes.R(fgl.Value + ffl) : (double?)null,
                    x = Shapes.R(centre.X), y = Shapes.R(centre.Y)
                });
            }
            return new
            {
                rule = $"FGL = highest front kerb + {above} rounded up to {round}; FFL = FGL + {ffl}",
                source = surface != null ? "surface elevations along the front edge" : "street line elevations",
                plots = res, warnings
            };
        }

        [Tool("grading.label_levels")]
        public static object LabelLevels(Args a, Ctx c)
        {
            var layer = a.Str("layer", "GRADE-LEVELS");
            Shapes.EnsureLayer(c, layer, 2);
            double u = Shapes.UnitsPerMetre(c, out _), h = a.Dbl("text_height", 0.8 * u);
            var made = new List<string>();
            foreach (var n in a.Arr("levels"))
            {
                var o = n as JsonObject ?? throw new ArgumentException("levels must be a list of {x, y, fgl, ffl}.");
                string Num(string key) => o[key] == null ? "-" : Conv.NodeToDouble(o[key]).ToString("0.00", System.Globalization.CultureInfo.InvariantCulture);
                var at = new V2(Conv.NodeToDouble(o["x"]), Conv.NodeToDouble(o["y"]));
                made.Add(Ctx.H(Shapes.AddText(c, at, $"FGL={Num("fgl")}\\PFFL={Num("ffl")}", h, layer)));
            }
            if (made.Count == 0) throw new ArgumentException("levels is empty.");
            return new { labels = made.Count, layer, handles = made };
        }

        [Tool("grading.pad_volume", ReadOnly = true)]
        public static object PadVolume(Args a, Ctx c)
        {
            var ids = Shapes.Selection(c, a, "plots");
            var surface = Shapes.Surface(c, a.NeedStr("surface"));
            var levels = a.Dbls("elevations");
            if (levels.Count != 0 && levels.Count != ids.Count)
                throw new ArgumentException($"elevations has {levels.Count} values for {ids.Count} plots.");
            if (levels.Count == 0 && a.Has("elevation")) levels = Enumerable.Repeat(a.Dbl("elevation"), ids.Count).ToList();
            double step = a.Dbl("spacing", 1), shrink = a.Dbl("shrink", 1);
            if (shrink <= 0) throw new ArgumentException("shrink must be positive (1 = none, 0.9 = 10% loss when compacting).");
            var res = new List<object>();
            double totalCut = 0, totalFill = 0;
            for (int k = 0; k < ids.Count; k++)
            {
                var poly = Shapes.Polygon(c, ids[k], out _);
                var name = Label(c, ids[k], poly, k);
                var grid = Grid(poly, step);
                var eg = grid.Select(p => Shapes.Elevation(surface, p.X, p.Y)).Where(z => z.HasValue).Select(z => z.Value).ToList();
                double area = Planar.Area(poly);
                if (eg.Count == 0) { res.Add(new { plot = name, area = Shapes.R(area, 1), note = "outside the surface" }); continue; }
                double cell = area / grid.Count;      // the samples together stand for exactly the plot's area
                (double cut, double fill) At(double pad) =>
                    (eg.Sum(z => Math.Max(0, z - pad)) * cell, eg.Sum(z => Math.Max(0, pad - z)) * cell);
                double lo = eg.Min(), hi = eg.Max();
                for (int i = 0; i < 60; i++)
                {
                    double mid = (lo + hi) / 2;
                    var v = At(mid);
                    if (v.cut * shrink > v.fill) lo = mid; else hi = mid;
                }
                double? level = levels.Count > 0 ? levels[k] : null;
                var volumes = At(level ?? lo);
                totalCut += volumes.cut; totalFill += volumes.fill;
                res.Add(new
                {
                    plot = name, handle = Ctx.H(ids[k]), area = Shapes.R(area, 1),
                    pad = Shapes.R(level ?? lo), pad_source = level.HasValue ? "given" : "balanced",
                    balance_elevation = Shapes.R(lo), eg_min = Shapes.R(eg.Min()), eg_max = Shapes.R(eg.Max()),
                    cut = Shapes.R(volumes.cut, 1), fill = Shapes.R(volumes.fill, 1), net_cut = Shapes.R(volumes.cut - volumes.fill, 1),
                    partly_outside_surface = eg.Count < grid.Count ? (bool?)true : null
                });
            }
            Shapes.UnitsPerMetre(c, out var unit);
            return new
            {
                method = $"grid samples every {step}; approximate, compare with a volume surface for payment quantities",
                units = unit + "³", total_cut = Shapes.R(totalCut, 1), total_fill = Shapes.R(totalFill, 1),
                total_net_cut = Shapes.R(totalCut - totalFill, 1), plots = res
            };
        }
    }
}
