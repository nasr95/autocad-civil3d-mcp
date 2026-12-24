using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Civil3DMcp.Geo;

namespace Civil3DMcp.Handlers
{
    /// <summary>Reading drawing objects as points, shared by the grading, stakeout and subdivision tools.</summary>
    internal static class Shapes
    {
        public static V2 V(Point3d p) => new V2(p.X, p.Y);
        public static double R(double v, int digits = 3) => Math.Round(v, digits);

        /// <summary>Vertices of a line, polyline (2D or 3D), arc or feature line. Arcs are followed with chords
        /// that stay within 1 cm (in drawing units 0.01) of the curve.</summary>
        public static List<Point3d> Path(Ctx c, ObjectId id, out bool closed, out bool hadArcs)
        {
            closed = false;
            hadArcs = false;
            var o = c.Open(id);
            if (o is Polyline pl)
            {
                closed = pl.Closed;
                var list = new List<Point3d>();
                int n = pl.NumberOfVertices, segs = closed ? n : n - 1;
                for (int i = 0; i < n; i++)
                {
                    list.Add(pl.GetPoint3dAt(i));
                    double bulge = i < segs ? pl.GetBulgeAt(i) : 0;
                    if (Math.Abs(bulge) < 1e-9) continue;
                    hadArcs = true;
                    var arc = pl.GetArcSegmentAt(i);
                    double sweep = 4 * Math.Atan(Math.Abs(bulge));
                    double step = arc.Radius > 0.01 ? 2 * Math.Acos(Math.Max(-1, 1 - 0.01 / arc.Radius)) : sweep;
                    int parts = Math.Max(2, (int)Math.Ceiling(sweep / Math.Max(step, 1e-3)));
                    for (int k = 1; k < parts; k++) list.Add(pl.GetPointAtParameter(i + (double)k / parts));
                }
                return list;
            }
            if (o is Polyline3d p3)
            {
                closed = p3.Closed;
                var list = new List<Point3d>();
                foreach (ObjectId vid in p3)
                {
                    var v = (PolylineVertex3d)c.Open(vid);
                    if (v.VertexType != Vertex3dType.ControlVertex) list.Add(v.Position);
                }
                return list;
            }
            if (o is Line ln) return new List<Point3d> { ln.StartPoint, ln.EndPoint };
            if (o is Arc a)
            {
                hadArcs = true;
                double len = a.Length;
                int parts = Math.Max(2, (int)Math.Ceiling(len / Math.Max(0.1, Math.Sqrt(0.08 * a.Radius))));
                return Enumerable.Range(0, parts + 1).Select(k => a.GetPointAtDist(len * k / parts)).ToList();
            }
            if (IsFeatureLine(o))
                return ((Point3dCollection)Reflect.Call(o, "GetPoints", "AllPoints")).Cast<Point3d>().ToList();
            throw new ArgumentException($"Object {Ctx.H(id)} is a {o.GetType().Name}; a line, arc, polyline or feature line is needed.");
        }

        public static bool IsFeatureLine(DBObject o) => o.GetType().Name == "FeatureLine";

        /// <summary>A closed outline as a counter-clockwise polygon.</summary>
        public static List<V2> Polygon(Ctx c, ObjectId id, out bool hadArcs)
        {
            var pts = Path(c, id, out var closed, out hadArcs);
            if (!closed && !(pts.Count > 3 && pts[0].DistanceTo(pts[pts.Count - 1]) < 1e-3))
                throw new ArgumentException($"Object {Ctx.H(id)} is not closed. Close the polyline first.");
            var poly = Planar.Clean(pts.Select(V), 1e-4);
            if (poly.Count < 3 || Planar.Area(poly) < 1e-6)
                throw new ArgumentException($"Object {Ctx.H(id)} has no area.");
            return poly;
        }

        /// <summary>Handles from `handles`, or every closed polyline on `layer` in model space.</summary>
        public static List<ObjectId> Selection(Ctx c, Args a, string handles = "parcels", string layer = "layer_in")
        {
            if (a.Has(handles)) return c.FindMany(a.Strs(handles));
            if (!a.Has(layer)) throw new ArgumentException($"Give {handles} (handles) or {layer} (a layer name).");
            var res = new List<ObjectId>();
            foreach (ObjectId id in c.ModelSpace(false))
            {
                var o = c.Open(id);
                if (o is Polyline pl && pl.Closed && string.Equals(pl.Layer, a.Str(layer), StringComparison.OrdinalIgnoreCase))
                    res.Add(id);
            }
            if (res.Count == 0) throw new ArgumentException($"No closed polylines on layer '{a.Str(layer)}'.");
            return res;
        }

        /// <summary>Elevation of a surface at a point, or null outside it.</summary>
        public static double? Elevation(DBObject surface, double x, double y)
        {
            try { return ((Autodesk.Civil.DatabaseServices.Surface)surface).FindElevationAtXY(x, y); }
            catch { return null; }
        }

        public static DBObject Surface(Ctx c, string nameOrHandle)
        {
            var o = c.Open(nameOrHandle);
            if (o is not Autodesk.Civil.DatabaseServices.Surface)
                throw new ArgumentException($"'{nameOrHandle}' is a {o.GetType().Name}, not a surface.");
            return o;
        }

        public static void EnsureLayer(Ctx c, string name, int? aci = null)
        {
            var lt = c.Open<LayerTable>(c.Db.LayerTableId);
            if (lt.Has(name)) return;
            c.EnsureLayer(name);
            if (aci.HasValue)
                c.Open<LayerTableRecord>(lt[name], true).Color =
                    Autodesk.AutoCAD.Colors.Color.FromColorIndex(Autodesk.AutoCAD.Colors.ColorMethod.ByAci, (short)aci.Value);
        }

        public static ObjectId AddPolygon(Ctx c, IReadOnlyList<V2> poly, string layer)
        {
            var pl = new Polyline();
            for (int i = 0; i < poly.Count; i++) pl.AddVertexAt(i, new Point2d(poly[i].X, poly[i].Y), 0, 0, 0);
            pl.Closed = true;
            var id = c.Add(pl);
            pl.Layer = layer;
            return id;
        }

        public static ObjectId AddText(Ctx c, V2 at, string text, double height, string layer, double rotation = 0)
        {
            var t = new MText
            {
                Location = new Point3d(at.X, at.Y, 0),
                TextHeight = height,
                Attachment = AttachmentPoint.MiddleCenter,
                Contents = text,
                Rotation = rotation
            };
            var id = c.Add(t);
            t.Layer = layer;
            return id;
        }

        /// <summary>Drawing units per metre (INSUNITS), 1 when the drawing doesn't say.</summary>
        public static double UnitsPerMetre(Ctx c, out string unit)
        {
            switch (c.Db.Insunits)
            {
                case UnitsValue.Millimeters: unit = "mm"; return 1000;
                case UnitsValue.Centimeters: unit = "cm"; return 100;
                case UnitsValue.Meters: unit = "m"; return 1;
                default: unit = $"{c.Db.Insunits} (treated as metres)"; return 1;
            }
        }
    }
}
