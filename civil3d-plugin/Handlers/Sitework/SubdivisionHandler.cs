using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Civil3DMcp.Geo;

namespace Civil3DMcp.Handlers
{
    /// <summary>
    /// Land subdivision on plain AutoCAD polylines: split a block into parcels, report areas, sides and corner
    /// coordinates, draw the tables and dimensions, and draw building envelopes from setbacks. Each parcel carries
    /// its number as XData, so later tools know it.
    /// </summary>
    public static class SubdivisionHandler
    {
        const string App = "C3DMCP_PARCEL";
        static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

        internal static string NumberOf(Ctx c, ObjectId id)
        {
            try
            {
                using var data = c.Open(id).GetXDataForApplication(App);
                return data?.AsArray().FirstOrDefault(v => v.TypeCode == (int)DxfCode.ExtendedDataAsciiString).Value as string;
            }
            catch { return null; }
        }

        static void SetNumber(Ctx c, ObjectId id, string number)
        {
            var apps = c.Open<RegAppTable>(c.Db.RegAppTableId);
            if (!apps.Has(App))
            {
                apps.UpgradeOpen();
                var rec = new RegAppTableRecord { Name = App };
                apps.Add(rec);
                c.Tr.AddNewlyCreatedDBObject(rec, true);
            }
            using var data = new ResultBuffer(new TypedValue((int)DxfCode.ExtendedDataRegAppName, App),
                                              new TypedValue((int)DxfCode.ExtendedDataAsciiString, number));
            c.Open(id, true).XData = data;
        }

        static V2 NearestEdgeDirection(IReadOnlyList<V2> poly, V2 near, out V2 start, out V2 end)
        {
            int best = Enumerable.Range(0, poly.Count)
                .OrderBy(i => Planar.DistanceToSegment(near, poly[i], poly[(i + 1) % poly.Count])).First();
            start = poly[best]; end = poly[(best + 1) % poly.Count];
            return (end - start).Unit;
        }

        [Tool("subdivision.split")]
        public static object Split(Args a, Ctx c)
        {
            var blockId = c.Find(a.NeedStr("block"));
            var block = Shapes.Polygon(c, blockId, out var arcs);
            var fp = a.Pt("front_point");
            var front = new V2(fp.X, fp.Y);
            var u = NearestEdgeDirection(block, front, out var s0, out var s1);
            // Number left→right (or bottom→top) along the frontage unless reversed.
            if (u.X < -1e-9 || (Math.Abs(u.X) <= 1e-9 && u.Y < 0)) { u = -u; (s0, s1) = (s1, s0); }
            if (a.Bool("reverse")) { u = -u; (s0, s1) = (s1, s0); }
            var inward = u.Left;
            if (inward.Dot(Planar.Centroid(block) - s0) < 0) inward = -inward;
            var cutU = u.Rotate(a.Deg("angle", 0));

            var mode = a.Str("by", a.Has("count") ? "count" : a.Has("width") ? "width" : "area").ToLowerInvariant();
            var remainder = a.Str("remainder", "distribute").ToLowerInvariant();
            if (remainder != "distribute" && remainder != "last" && remainder != "separate")
                throw new ArgumentException("remainder is distribute, last or separate.");
            int rows = a.Int("rows", 1);
            if (rows != 1 && rows != 2) throw new ArgumentException("rows is 1 or 2.");

            var strips = new List<List<V2>> { block };
            if (rows == 2)
            {
                double frontPos = inward.Dot(s0);
                double split = a.Has("depth") ? frontPos + a.Dbl("depth") : Planar.CutForArea(block, inward, Planar.Area(block) / 2);
                var (lo, hi) = Planar.Extent(block, inward);
                if (split <= lo || split >= hi) throw new ArgumentException("depth is outside the block.");
                strips = Planar.SplitAt(block, inward, new[] { split });
            }

            var parcels = new List<List<V2>>();
            foreach (var strip in strips)
            {
                double area = Planar.Area(strip);
                List<double> cuts;
                var dir = cutU;
                if (mode == "count")
                {
                    int n = a.Int("count");
                    if (n < 1 || n > 500) throw new ArgumentException("count must be between 1 and 500.");
                    if (a.Str("equal", "area") == "width")
                        cuts = Planar.WidthCuts(dir.Dot(s0), dir.Dot(s1), (dir.Dot(s1) - dir.Dot(s0)) / n, "distribute", 0);
                    else cuts = Planar.EqualAreaCuts(strip, dir, n);
                }
                else if (mode == "width")
                {
                    double w = a.Dbl("width");
                    if (w <= 0 || (dir.Dot(s1) - dir.Dot(s0)) / w > 500) throw new ArgumentException("width must be positive and not tiny.");
                    cuts = Planar.WidthCuts(dir.Dot(s0), dir.Dot(s1), w, remainder, a.Dbl("min_width", w * 0.75));
                }
                else if (mode == "area")
                {
                    double each = a.Dbl("area");
                    if (each <= 0 || area / each > 500) throw new ArgumentException("area must be positive and not tiny.");
                    int full = (int)Math.Floor(area / each + 1e-6);
                    if (remainder == "distribute") cuts = Planar.EqualAreaCuts(strip, dir, Math.Max(1, (int)Math.Round(area / each)));
                    else
                    {
                        double rest = area - full * each;
                        int exact = full;
                        if (exact > 0 && (rest < 0.01 || remainder == "last")) exact--;     // the last one takes the rest
                        cuts = Enumerable.Range(1, exact).Select(i => Planar.CutForArea(strip, dir, each * i)).ToList();
                    }
                }
                else throw new ArgumentException("by is count, width or area.");
                parcels.AddRange(Planar.SplitAt(strip, dir, cuts));
            }

            var warnings = new List<string>();
            var (left, right) = Planar.Extent(block, u);
            if (s0.DistanceTo(s1) < 0.5 * (right - left))
                warnings.Add($"The street side picked by front_point is only {s0.DistanceTo(s1):0.00} long; parcels are cut square to it. "
                             + "If the street side is curved or broken, check the direction of the side lines.");
            if (!Planar.IsConvex(block))
                warnings.Add("The block is not convex: check each parcel by eye, a cut may join separate pieces.");
            if (arcs) warnings.Add("Curved sides were followed with short chords (within 0.01 of the curve).");
            double total = parcels.Sum(Planar.Area), blockArea = Planar.Area(block);
            if (Math.Abs(total - blockArea) > Math.Max(0.05, blockArea * 1e-6))
                warnings.Add($"Parcel areas add up to {total:0.00}, the block is {blockArea:0.00}. Do not use this result without checking.");

            var layer = a.Str("layer", "PARCELS");
            Shapes.EnsureLayer(c, layer, 3);
            var textLayer = a.Str("text_layer", layer + "-TEXT");
            bool label = a.Bool("label", true);
            if (label) Shapes.EnsureLayer(c, textLayer, 7);
            double upm = Shapes.UnitsPerMetre(c, out var unit), height = a.Dbl("text_height", 1.5 * upm);
            var prefix = a.Str("prefix", "P-");
            int number = a.Int("start_number", 1);
            var res = new List<object>();
            foreach (var p in parcels)
            {
                var name = prefix + number++.ToString("00", Inv);
                var id = Shapes.AddPolygon(c, p, layer);
                SetNumber(c, id, name);
                if (label)
                    Shapes.AddText(c, Planar.Centroid(p), $"{name}\\P{Planar.Area(p).ToString("0.00", Inv)} m2", height, textLayer);
                var (lo, hi) = Planar.Extent(p, u);
                res.Add(new { number = name, handle = Ctx.H(id), area = Shapes.R(Planar.Area(p), 2), width_along_front = Shapes.R(hi - lo, 2), corners = p.Count });
            }
            return new { parcels = res, count = res.Count, block_area = Shapes.R(blockArea, 2), parcel_area_total = Shapes.R(total, 2), layer, units = unit, warnings };
        }

        sealed class Parcel
        {
            public ObjectId Id;
            public string Number;
            public List<V2> Poly;
        }

        static List<Parcel> Parcels(Ctx c, Args a)
        {
            var res = Shapes.Selection(c, a).Select((id, i) => new Parcel
            {
                Id = id, Number = NumberOf(c, id), Poly = Shapes.Polygon(c, id, out _)
            }).ToList();
            // Parcels without a stored number are numbered north to south, then west to east.
            int next = 1;
            foreach (var p in res.Where(p => p.Number == null)
                                 .OrderByDescending(p => Math.Round(Planar.Centroid(p.Poly).Y, 0))
                                 .ThenBy(p => Planar.Centroid(p.Poly).X))
                p.Number = "#" + next++;
            res.Sort((x, y) => Planar.NaturalCompare(x.Number, y.Number));
            return res;
        }

        /// <summary>Corner numbers shared by neighbouring parcels; each parcel's corners run clockwise starting at
        /// its north-westernmost one.</summary>
        static (List<V2> corners, List<List<int>> rings) Corners(List<Parcel> parcels)
        {
            var corners = new List<V2>();
            var index = new Dictionary<(long, long), int>();
            var rings = new List<List<int>>();
            foreach (var p in parcels)
            {
                var ring = Enumerable.Reverse(p.Poly).ToList();
                int first = Enumerable.Range(0, ring.Count).OrderByDescending(i => ring[i].Y - ring[i].X).First();
                ring = ring.Skip(first).Concat(ring.Take(first)).ToList();
                var nums = new List<int>();
                foreach (var q in ring)
                {
                    long x = (long)Math.Round(q.X * 100), y = (long)Math.Round(q.Y * 100);
                    int found = -1;
                    for (long dx = -1; dx <= 1 && found < 0; dx++)
                        for (long dy = -1; dy <= 1 && found < 0; dy++)
                            if (index.TryGetValue((x + dx, y + dy), out var k) && corners[k].DistanceTo(q) < 0.005) found = k;
                    if (found < 0) { found = corners.Count; corners.Add(q); index[(x, y)] = found; }
                    nums.Add(found + 1);
                }
                rings.Add(nums);
            }
            return (corners, rings);
        }

        static double Overlap(IReadOnlyList<V2> a, IReadOnlyList<V2> b)
        {
            Region Make(IReadOnlyList<V2> p)
            {
                using var pl = new Polyline();
                for (int i = 0; i < p.Count; i++) pl.AddVertexAt(i, new Point2d(p[i].X - a[0].X, p[i].Y - a[0].Y), 0, 0, 0);
                pl.Closed = true;
                using var one = new DBObjectCollection { pl };
                return (Region)Region.CreateFromCurves(one)[0];
            }
            using var ra = Make(a);
            using var rb = Make(b);
            ra.BooleanOperation(BooleanOperationType.BoolIntersect, rb);
            return ra.IsNull ? 0 : ra.Area;
        }

        [Tool("subdivision.report", ReadOnly = true)]
        public static object Report(Args a, Ctx c)
        {
            var parcels = Parcels(c, a);
            var (corners, rings) = Corners(parcels);
            var warnings = new List<string>();
            double overlapTotal = 0;
            var overlaps = new List<object>();
            for (int i = 0; i < parcels.Count; i++)
                for (int j = i + 1; j < parcels.Count; j++)
                {
                    var (x, y) = (parcels[i].Poly, parcels[j].Poly);
                    if (x.Max(p => p.X) <= y.Min(p => p.X) || y.Max(p => p.X) <= x.Min(p => p.X) ||
                        x.Max(p => p.Y) <= y.Min(p => p.Y) || y.Max(p => p.Y) <= x.Min(p => p.Y)) continue;
                    double area;
                    try { area = Overlap(x, y); }
                    catch (Exception ex)
                    {
                        warnings.Add($"Overlap of {parcels[i].Number} and {parcels[j].Number} not checked: {ex.Message}");
                        continue;
                    }
                    if (area > 0.05) { overlapTotal += area; overlaps.Add(new { a = parcels[i].Number, b = parcels[j].Number, area = Shapes.R(area, 2) }); }
                }
            double total = parcels.Sum(p => Planar.Area(p.Poly));
            object blockCheck = null;
            if (a.Has("block"))
            {
                double block = Planar.Area(Shapes.Polygon(c, c.Find(a.Str("block")), out _));
                blockCheck = new { block_area = Shapes.R(block, 2), uncovered_or_outside = Shapes.R(block - total + overlapTotal, 2) };
            }
            return new
            {
                count = parcels.Count, total_area = Shapes.R(total, 2), overlaps, block = blockCheck,
                parcels = parcels.Select((p, i) => new
                {
                    number = p.Number, handle = Ctx.H(p.Id), area = Shapes.R(Planar.Area(p.Poly), 2),
                    perimeter = Shapes.R(Planar.Perimeter(p.Poly), 2),
                    sides = rings[i].Select((n, k) => new
                    {
                        from = n, to = rings[i][(k + 1) % rings[i].Count],
                        length = Shapes.R(corners[n - 1].DistanceTo(corners[rings[i][(k + 1) % rings[i].Count] - 1]), 2)
                    }).ToList()
                }).ToList(),
                corners = corners.Select((q, i) => new { no = i + 1, e = Shapes.R(q.X), n = Shapes.R(q.Y) }).ToList(),
                warnings
            };
        }

        /// <summary>A TrueType text style, because the usual SHX fonts can't draw Arabic.</summary>
        static ObjectId ArabicStyle(Ctx c)
        {
            const string name = "C3DMCP-ARABIC";
            var styles = c.Open<TextStyleTable>(c.Db.TextStyleTableId);
            if (styles.Has(name)) return styles[name];
            styles.UpgradeOpen();
            var rec = new TextStyleTableRecord
            {
                Name = name,
                Font = new Autodesk.AutoCAD.GraphicsInterface.FontDescriptor("Arial", false, false, 178, 34)
            };
            var id = styles.Add(rec);
            c.Tr.AddNewlyCreatedDBObject(rec, true);
            return id;
        }

        [Tool("subdivision.tables")]
        public static object Tables(Args a, Ctx c)
        {
            var parcels = Parcels(c, a);
            var (corners, rings) = Corners(parcels);
            var kind = a.Str("kind", "both").ToLowerInvariant();
            if (kind != "areas" && kind != "coordinates" && kind != "both")
                throw new ArgumentException("kind is areas, coordinates or both.");
            bool ar = a.Str("lang", "ar").ToLowerInvariant() == "ar";
            double upm = Shapes.UnitsPerMetre(c, out _), height = a.Dbl("text_height", 1.0 * upm);
            var layer = a.Str("layer", "PARCEL-TABLES");
            Shapes.EnsureLayer(c, layer, 7);
            var textStyle = a.Has("text_style") ? c.TextStyleId(a.Str("text_style")) : ar ? ArabicStyle(c) : ObjectId.Null;
            var at = a.Pt("position");
            var made = new List<object>();

            void Make(string title, string[] head, List<string[]> rows)
            {
                // Arabic tables read right to left, so the first column goes on the right.
                if (ar) { head = head.Reverse().ToArray(); rows = rows.Select(r => r.Reverse().ToArray()).ToList(); }
                var t = new Table { TableStyle = c.Db.Tablestyle, Position = at };
                t.SetSize(rows.Count + 2, head.Length);
                t.SetRowHeight(height * 2);
                t.SetColumnWidth(height * 11);
                void Put(int r, int k, string text)
                {
                    var cell = t.Cells[r, k];
                    cell.TextString = text;
                    cell.TextHeight = height;
                    cell.Alignment = CellAlignment.MiddleCenter;
                    if (!textStyle.IsNull) cell.TextStyleId = textStyle;
                }
                Put(0, 0, title);
                for (int k = 0; k < head.Length; k++) Put(1, k, head[k]);
                for (int r = 0; r < rows.Count; r++)
                    for (int k = 0; k < head.Length; k++) Put(r + 2, k, rows[r][k]);
                var id = c.Add(t);
                t.Layer = layer;
                t.GenerateLayout();
                made.Add(new { handle = Ctx.H(id), title, rows = rows.Count });
                at = new Point3d(at.X + t.Width + height * 3, at.Y, at.Z);
            }

            string F(double v, string f = "0.00") => v.ToString(f, Inv);
            if (kind != "coordinates")
            {
                var rows = parcels.Select(p => new[] { p.Number, F(Planar.Area(p.Poly)), F(Planar.Perimeter(p.Poly)) }).ToList();
                rows.Add(new[] { ar ? "الإجمالي" : "Total", F(parcels.Sum(p => Planar.Area(p.Poly))), "-" });
                Make(a.Str("title", ar ? "جدول مساحات القطع" : "Parcel areas"),
                     ar ? new[] { "رقم القطعة", "المساحة (م²)", "المحيط (م)" } : new[] { "Parcel", "Area (m2)", "Perimeter (m)" }, rows);
            }
            if (kind != "areas")
            {
                var rows = new List<string[]>();
                for (int i = 0; i < parcels.Count; i++)
                    for (int k = 0; k < rings[i].Count; k++)
                    {
                        var q = corners[rings[i][k] - 1];
                        var next = corners[rings[i][(k + 1) % rings[i].Count] - 1];
                        rows.Add(new[] { k == 0 ? parcels[i].Number : "", rings[i][k].ToString(Inv), F(q.X, "0.000"), F(q.Y, "0.000"), F(q.DistanceTo(next)) });
                    }
                if (rows.Count > 600) throw new ArgumentException($"{rows.Count} rows is too many for one table; pass fewer parcels at a time.");
                Make(ar ? "جدول إحداثيات الأركان وأطوال الأضلاع" : "Corner coordinates and side lengths",
                     ar ? new[] { "القطعة", "النقطة", "شرقيات E", "شماليات N", "طول الضلع (م)" } : new[] { "Parcel", "Point", "Easting", "Northing", "Side (m)" }, rows);
                // Corner numbers on the plan, matching the table.
                if (a.Bool("number_corners", true))
                    for (int i = 0; i < corners.Count; i++)
                        Shapes.AddText(c, corners[i] + new V2(height * 0.6, height * 0.6), (i + 1).ToString(Inv), height * 0.7, layer);
            }
            return new { tables = made, layer };
        }

        [Tool("subdivision.dimensions")]
        public static object Dimensions(Args a, Ctx c)
        {
            var parcels = Parcels(c, a);
            double upm = Shapes.UnitsPerMetre(c, out _), height = a.Dbl("text_height", 0.8 * upm),
                   gap = a.Dbl("offset", height * 0.9);
            var layer = a.Str("layer", "PARCEL-DIMS");
            Shapes.EnsureLayer(c, layer, 4);
            var format = "0." + new string('0', Math.Max(0, Math.Min(4, a.Int("decimals", 2))));
            var done = new HashSet<(long, long)>();
            int count = 0;
            foreach (var p in parcels)
                for (int i = 0; i < p.Poly.Count; i++)
                {
                    V2 s = p.Poly[i], e = p.Poly[(i + 1) % p.Poly.Count];
                    var mid = (s + e) * 0.5;
                    if (!done.Add(((long)Math.Round(mid.X * 20), (long)Math.Round(mid.Y * 20)))) continue;
                    var dir = (e - s).Unit;
                    var inward = dir.Left;                       // parcels are counter-clockwise
                    double rot = Math.Atan2(dir.Y, dir.X);
                    if (rot > Math.PI / 2 + 1e-9 || rot <= -Math.PI / 2 + 1e-9) rot += Math.PI;
                    Shapes.AddText(c, mid + inward * gap, s.DistanceTo(e).ToString(format, Inv), height, layer, rot);
                    count++;
                }
            return new { dimensions = count, layer };
        }

        [Tool("subdivision.setbacks")]
        public static object Setbacks(Args a, Ctx c)
        {
            var parcels = Parcels(c, a);
            var streets = LevelsHandler.Fronts(c, a);
            double front = a.Dbl("front"), side = a.Dbl("side"), rear = a.Dbl("rear"), tol = a.Dbl("tolerance", 0.5);
            if (front < 0 || side < 0 || rear < 0) throw new ArgumentException("Setbacks can't be negative.");
            var layer = a.Str("layer", "SETBACKS");
            bool draw = a.Bool("draw", true);
            if (draw) Shapes.EnsureLayer(c, layer, 1);
            var res = new List<object>();
            var warnings = new List<string>();
            foreach (var p in parcels)
            {
                var poly = p.Poly;
                var fronts = LevelsHandler.FrontEdges(poly, streets, tol);
                V2 Outward(int i) => -(poly[(i + 1) % poly.Count] - poly[i]).Unit.Left;
                // On a corner plot the rear is the side opposite the front on the first street line given.
                var firstStreet = new List<List<Point3d>> { streets[0] };
                int main = LevelsHandler.FrontEdges(poly, firstStreet, tol).Where(fronts.Contains).DefaultIfEmpty(fronts[0]).First();
                if (fronts.Count > 1)
                    warnings.Add($"{p.Number} faces {fronts.Count} street sides: front setback on each, rear opposite the side on the first street line.");
                var distances = Enumerable.Range(0, poly.Count).Select(i =>
                    fronts.Contains(i) ? front : Outward(i).Dot(Outward(main)) < -0.7 ? rear : side).ToList();
                if (!Planar.IsConvex(poly)) warnings.Add($"{p.Number} is not convex; check its envelope.");
                var envelope = Planar.Inset(poly, distances);
                double area = Planar.Area(poly), built = envelope.Count < 3 ? 0 : Planar.Area(envelope);
                string handle = null;
                if (built <= 0) warnings.Add($"{p.Number}: the setbacks leave no buildable area.");
                else if (draw) handle = Ctx.H(Shapes.AddPolygon(c, envelope, layer));
                res.Add(new
                {
                    parcel = p.Number, envelope = handle, parcel_area = Shapes.R(area, 2), buildable_area = Shapes.R(built, 2),
                    coverage_percent = Shapes.R(100 * built / area, 1), front_sides = fronts.Count
                });
            }
            return new { setbacks = new { front, side, rear }, parcels = res, warnings };
        }
    }
}
