using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.Civil.DatabaseServices;
using Civil3DMcp.Geo;
using DbObject = Autodesk.AutoCAD.DatabaseServices.DBObject;

namespace Civil3DMcp.Handlers
{
    /// <summary>Setting-out points from drawing objects: coordinates, levels, station/offset and cut/fill,
    /// listed, written as a CSV for the total station, or added as COGO points.</summary>
    public static class StakeoutHandler
    {
        sealed class Mark
        {
            public int Number;
            public double X, Y;
            public double? Z, Ground, CutFill, Station, Offset;
            public string Desc;
        }

        static IEnumerable<(Point3d p, Vector3d? tangent)> FromObject(Ctx c, ObjectId id, double interval)
        {
            var o = c.Open(id);
            if (o is DBPoint dp) { yield return (dp.Position, null); yield break; }
            if (o is BlockReference br) { yield return (br.Position, null); yield break; }
            if (o is Circle ci) { yield return (ci.Center, null); yield break; }
            if (o is CogoPoint cg) { yield return (cg.Location, null); yield break; }
            if (o is Curve curve && o is not Autodesk.Civil.DatabaseServices.Alignment && !Shapes.IsFeatureLine(o))
            {
                double total = curve.GetDistanceAtParameter(curve.EndParam);
                var at = new List<double>();
                if (o is Polyline pl)
                    for (int i = 0; i < pl.NumberOfVertices; i++) at.Add(pl.GetDistanceAtParameter(i));
                else if (o is Polyline3d p3)
                {
                    int count = 0;
                    foreach (ObjectId vid in p3) if (((PolylineVertex3d)c.Open(vid)).VertexType != Vertex3dType.ControlVertex) count++;
                    for (int i = 0; i < count; i++) at.Add(curve.GetDistanceAtParameter(i));
                }
                else { at.Add(0); if (o is Arc) at.Add(total / 2); at.Add(total); }
                if (interval > 0)
                {
                    if (total / interval > 5000) throw new ArgumentException("interval is too small for this line.");
                    for (double d = interval; d < total - 1e-6; d += interval) at.Add(d);
                }
                at.Sort();
                double last = double.MinValue;
                foreach (var d in at)
                {
                    if (d - last < 1e-4) continue;
                    last = d;
                    var p = curve.GetPointAtDist(Math.Min(d, total));
                    Vector3d? tan = null;
                    try { tan = curve.GetFirstDerivative(curve.GetClosestPointTo(p, false)); } catch { }
                    yield return (p, tan);
                }
                yield break;
            }
            var pts = Shapes.Path(c, id, out _, out _);
            for (int i = 0; i < pts.Count; i++)
            {
                var t = i + 1 < pts.Count ? pts[i + 1] - pts[i] : pts[i] - pts[i - 1];
                yield return (pts[i], t);
                if (interval <= 0 || i + 1 >= pts.Count) continue;
                double len = pts[i].DistanceTo(pts[i + 1]);
                for (double d = interval; d < len - 1e-6; d += interval) yield return (pts[i] + (pts[i + 1] - pts[i]) * (d / len), t);
            }
        }

        static (double station, double offset) Along(Ctx c, DbObject baseline, double x, double y)
        {
            if (baseline is Autodesk.Civil.DatabaseServices.Alignment al)
            {
                double s = 0, o = 0;
                al.StationOffset(x, y, ref s, ref o);
                return (s, o);
            }
            if (baseline is Curve curve)
            {
                var p = new Point3d(x, y, 0);
                var q = curve.GetClosestPointTo(p, Vector3d.ZAxis, false);
                var t = curve.GetFirstDerivative(curve.GetClosestPointTo(q, false));
                double side = (x - q.X) * t.Y - (y - q.Y) * t.X;       // positive on the right of the line
                double dist = new V2(x, y).DistanceTo(Shapes.V(q));
                return (curve.GetDistAtPoint(curve.GetClosestPointTo(q, false)), side >= 0 ? dist : -dist);
            }
            throw new ArgumentException("baseline must be an alignment, line, arc or polyline.");
        }

        static List<Mark> Collect(Ctx c, Args a, out List<string> warnings)
        {
            warnings = new List<string>();
            var surface = a.Has("surface") ? Shapes.Surface(c, a.Str("surface")) : null;
            var ground = a.Has("ground_surface") ? Shapes.Surface(c, a.Str("ground_surface")) : null;
            var baseline = a.Has("baseline") ? c.Open(a.Str("baseline")) : null;
            double interval = a.Dbl("interval", 0), offset = a.Dbl("offset", 0);
            var res = new List<Mark>();
            var seen = new HashSet<(long, long)>();
            int number = a.Int("start_number", 1), missing = 0;
            var ids = c.FindMany(a.Strs("handles"));
            var raw = new List<(Point3d p, Vector3d? t, string desc)>();
            foreach (var id in ids)
            {
                var o = c.Open(id);
                string desc = a.Str("description") ?? SubdivisionHandler.NumberOf(c, id) ?? (o is Autodesk.AutoCAD.DatabaseServices.Entity e ? e.Layer : "");
                raw.AddRange(FromObject(c, id, interval).Select(x => (x.p, x.tangent, desc)));
            }
            raw.AddRange(a.Pts("points").Select(p => (p, (Vector3d?)null, a.Str("description", "PT"))));
            if (raw.Count == 0) throw new ArgumentException("Give handles of objects, or points.");
            foreach (var (p0, t, desc) in raw)
            {
                var p = p0;
                if (Math.Abs(offset) > 1e-9)
                {
                    if (t == null || new V2(t.Value.X, t.Value.Y).Length < 1e-9) { if (warnings.Count == 0) warnings.Add("Points without a direction were not offset."); }
                    else
                    {
                        var u = new V2(t.Value.X, t.Value.Y).Unit;
                        p = new Point3d(p.X + u.Y * offset, p.Y - u.X * offset, p.Z);
                    }
                }
                if (!seen.Add(((long)Math.Round(p.X * 1000), (long)Math.Round(p.Y * 1000)))) continue;
                var m = new Mark { Number = number++, X = p.X, Y = p.Y, Desc = desc };
                if (surface != null) { m.Z = Shapes.Elevation(surface, p.X, p.Y); if (m.Z == null) missing++; }
                else if (Math.Abs(p.Z) > 1e-9) m.Z = p.Z;
                if (ground != null)
                {
                    m.Ground = Shapes.Elevation(ground, p.X, p.Y);
                    if (m.Z.HasValue && m.Ground.HasValue) m.CutFill = m.Z.Value - m.Ground.Value;
                }
                if (baseline != null)
                    try { (m.Station, m.Offset) = Along(c, baseline, p.X, p.Y); }
                    catch (ArgumentException) { throw; }
                    catch { }
                res.Add(m);
            }
            if (missing > 0) warnings.Add($"{missing} point(s) fall outside the surface; their level is blank.");
            return res;
        }

        static string N(double? v) => v.HasValue ? v.Value.ToString("0.000", CultureInfo.InvariantCulture) : null;

        static object Row(Mark m) => new
        {
            no = m.Number, e = Shapes.R(m.X), n = Shapes.R(m.Y),
            z = m.Z.HasValue ? Shapes.R(m.Z.Value) : (double?)null,
            ground = m.Ground.HasValue ? Shapes.R(m.Ground.Value) : (double?)null,
            fill_plus_cut_minus = m.CutFill.HasValue ? Shapes.R(m.CutFill.Value) : (double?)null,
            station = m.Station.HasValue ? Shapes.R(m.Station.Value) : (double?)null,
            offset = m.Offset.HasValue ? Shapes.R(m.Offset.Value) : (double?)null,
            desc = m.Desc
        };

        [Tool("stakeout.points", ReadOnly = true)]
        public static object List(Args a, Ctx c)
        {
            var marks = Collect(c, a, out var warnings);
            int limit = a.Int("limit", 300);
            return new { count = marks.Count, shown = Math.Min(limit, marks.Count), points = marks.Take(limit).Select(Row).ToList(), warnings };
        }

        [Tool("stakeout.export", NoPreview = "writes a CSV file")]
        public static object Export(Args a, Ctx c)
        {
            var path = a.NeedStr("path");
            if (!Path.IsPathFullyQualified(path) || !(path.EndsWith(".csv", StringComparison.OrdinalIgnoreCase) || path.EndsWith(".txt", StringComparison.OrdinalIgnoreCase)))
                throw new ArgumentException("path must be a full path ending in .csv or .txt.");
            if (File.Exists(path) && !a.Bool("overwrite"))
                throw new ArgumentException($"{path} already exists. Pass overwrite=true or another name.");
            var format = a.Str("format", "PNEZD").ToUpperInvariant();
            if (format != "PNEZD" && format != "PENZD") throw new ArgumentException("format is PNEZD or PENZD.");
            var marks = Collect(c, a, out var warnings);
            var blank = a.Str("blank", "-");
            bool station = marks.Any(m => m.Station.HasValue), cut = marks.Any(m => m.CutFill.HasValue);
            var sb = new StringBuilder();
            if (a.Bool("header", true))
                sb.Append(format == "PNEZD" ? "P,N,E,Z,D" : "P,E,N,Z,D")
                  .Append(station ? ",Station,Offset" : "").Append(cut ? ",Ground,Fill(+)Cut(-)" : "").Append("\r\n");
            string Cell(string s) => s == null ? blank : s.Contains(',') || s.Contains('"') ? "\"" + s.Replace("\"", "\"\"") + "\"" : s;
            foreach (var m in marks)
            {
                sb.Append(m.Number).Append(',')
                  .Append(format == "PNEZD" ? $"{N(m.Y)},{N(m.X)}" : $"{N(m.X)},{N(m.Y)}")
                  .Append(',').Append(Cell(N(m.Z))).Append(',').Append(Cell(m.Desc ?? ""));
                if (station) sb.Append(',').Append(Cell(N(m.Station))).Append(',').Append(Cell(N(m.Offset)));
                if (cut) sb.Append(',').Append(Cell(N(m.Ground))).Append(',').Append(Cell(N(m.CutFill)));
                sb.Append("\r\n");
            }
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            // A plain file for instruments; a UTF-8 mark only when there is Arabic text, so Excel reads it right.
            File.WriteAllText(path, sb.ToString(), new UTF8Encoding(sb.ToString().Any(ch => ch > 127)));
            return new { path, points = marks.Count, format, warnings };
        }

        [Tool("stakeout.cogo")]
        public static object Cogo(Args a, Ctx c)
        {
            var marks = Collect(c, a, out var warnings);
            var points = Reflect.Get(c.Civ, "CogoPoints");
            var layer = a.Str("layer");
            var made = new List<object>();
            foreach (var m in marks)
            {
                var id = (ObjectId)Reflect.Call(points, "Add", new Point3d(m.X, m.Y, m.Z ?? 0), m.Desc ?? "", true);
                var cp = c.Open(id, true);
                if (a.Has("start_number")) try { Reflect.Set(cp, "PointNumber", (uint)m.Number); } catch { warnings.Add($"Number {m.Number} is taken; Civil 3D chose another."); }
                if (layer != null) { c.EnsureLayer(layer); ((Autodesk.AutoCAD.DatabaseServices.Entity)cp).Layer = layer; }
                made.Add(new { handle = Ctx.H(id), number = Conv.Plain(Reflect.Get(cp, "PointNumber")), without_level = m.Z.HasValue ? (bool?)null : true });
            }
            return new { created = made.Count, points = made.Take(100).ToList(), warnings };
        }
    }
}
