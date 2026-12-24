using System;
using System.Collections.Generic;
using System.Linq;

namespace Civil3DMcp.Geo
{
    /// <summary>A 2D point / vector. This file has no Autodesk references, so it is unit-tested without Civil 3D.</summary>
    public readonly struct V2
    {
        public readonly double X, Y;
        public V2(double x, double y) { X = x; Y = y; }
        public static V2 operator +(V2 a, V2 b) => new V2(a.X + b.X, a.Y + b.Y);
        public static V2 operator -(V2 a, V2 b) => new V2(a.X - b.X, a.Y - b.Y);
        public static V2 operator -(V2 a) => new V2(-a.X, -a.Y);
        public static V2 operator *(V2 a, double s) => new V2(a.X * s, a.Y * s);
        public double Dot(V2 b) => X * b.X + Y * b.Y;
        public double Cross(V2 b) => X * b.Y - Y * b.X;
        public double Length => Math.Sqrt(X * X + Y * Y);
        public V2 Unit { get { var l = Length; return l < 1e-12 ? new V2(0, 0) : new V2(X / l, Y / l); } }
        public V2 Left => new V2(-Y, X);
        public V2 Rotate(double rad) => new V2(X * Math.Cos(rad) - Y * Math.Sin(rad), X * Math.Sin(rad) + Y * Math.Cos(rad));
        public double DistanceTo(V2 b) => (this - b).Length;
    }

    public static class Planar
    {
        /// <summary>Signed area (positive when counter-clockwise). Shifted to the first point, so large UTM
        /// coordinates keep their precision.</summary>
        public static double SignedArea(IReadOnlyList<V2> p)
        {
            if (p.Count < 3) return 0;
            var o = p[0];
            double s = 0;
            for (int i = 1; i < p.Count - 1; i++) s += (p[i] - o).Cross(p[i + 1] - o);
            return s / 2;
        }

        public static double Area(IReadOnlyList<V2> p) => Math.Abs(SignedArea(p));

        public static double Perimeter(IReadOnlyList<V2> p) =>
            Enumerable.Range(0, p.Count).Sum(i => p[i].DistanceTo(p[(i + 1) % p.Count]));

        public static V2 Centroid(IReadOnlyList<V2> p)
        {
            double a = SignedArea(p);
            if (Math.Abs(a) < 1e-12) return new V2(p.Average(q => q.X), p.Average(q => q.Y));
            var o = p[0];
            double cx = 0, cy = 0;
            for (int i = 0; i < p.Count; i++)
            {
                V2 u = p[i] - o, v = p[(i + 1) % p.Count] - o;
                double f = u.Cross(v);
                cx += (u.X + v.X) * f;
                cy += (u.Y + v.Y) * f;
            }
            return new V2(o.X + cx / (6 * a), o.Y + cy / (6 * a));
        }

        public static bool Contains(IReadOnlyList<V2> p, V2 q)
        {
            bool inside = false;
            for (int i = 0, j = p.Count - 1; i < p.Count; j = i++)
                if ((p[i].Y > q.Y) != (p[j].Y > q.Y) &&
                    q.X < (p[j].X - p[i].X) * (q.Y - p[i].Y) / (p[j].Y - p[i].Y) + p[i].X)
                    inside = !inside;
            return inside;
        }

        public static double DistanceToSegment(V2 q, V2 a, V2 b)
        {
            var d = b - a;
            double len2 = d.Dot(d);
            double t = len2 < 1e-18 ? 0 : Math.Max(0, Math.Min(1, (q - a).Dot(d) / len2));
            return q.DistanceTo(a + d * t);
        }

        /// <summary>Distance from q to a polyline (open unless closed).</summary>
        public static double DistanceToPath(V2 q, IReadOnlyList<V2> path, bool closed = false)
        {
            if (path.Count == 1) return q.DistanceTo(path[0]);
            double best = double.MaxValue;
            int n = closed ? path.Count : path.Count - 1;
            for (int i = 0; i < n; i++) best = Math.Min(best, DistanceToSegment(q, path[i], path[(i + 1) % path.Count]));
            return best;
        }

        /// <summary>Counter-clockwise copy without repeated or collinear points.</summary>
        public static List<V2> Clean(IEnumerable<V2> input, double tol = 1e-6)
        {
            var p = new List<V2>();
            foreach (var q in input)
                if (p.Count == 0 || p[p.Count - 1].DistanceTo(q) > tol) p.Add(q);
            while (p.Count > 1 && p[0].DistanceTo(p[p.Count - 1]) <= tol) p.RemoveAt(p.Count - 1);
            bool removed = true;
            while (removed && p.Count > 3)
            {
                removed = false;
                for (int i = 0; i < p.Count; i++)
                {
                    V2 a = p[(i + p.Count - 1) % p.Count], b = p[i], c = p[(i + 1) % p.Count];
                    var ac = c - a;
                    double off = ac.Length < tol ? 0 : Math.Abs(ac.Cross(b - a)) / ac.Length;
                    if (off <= tol) { p.RemoveAt(i); removed = true; break; }
                }
            }
            if (SignedArea(p) < 0) p.Reverse();
            return p;
        }

        public static bool IsConvex(IReadOnlyList<V2> p, double tol = 1e-6)
        {
            int sign = 0;
            for (int i = 0; i < p.Count; i++)
            {
                V2 a = p[i], b = p[(i + 1) % p.Count], c = p[(i + 2) % p.Count];
                var ab = b - a;
                if (ab.Length < tol) continue;
                double off = ab.Cross(c - b) / ab.Length;
                if (Math.Abs(off) <= tol) continue;
                int s = Math.Sign(off);
                if (sign == 0) sign = s;
                else if (s != sign) return false;
            }
            return true;
        }

        /// <summary>Keeps the part of the polygon where n·p ≤ limit (Sutherland–Hodgman).</summary>
        public static List<V2> ClipHalfPlane(IReadOnlyList<V2> p, V2 n, double limit)
        {
            var res = new List<V2>();
            for (int i = 0; i < p.Count; i++)
            {
                V2 a = p[i], b = p[(i + 1) % p.Count];
                double da = n.Dot(a) - limit, db = n.Dot(b) - limit;
                if (da <= 0) res.Add(a);
                if ((da < 0 && db > 0) || (da > 0 && db < 0)) res.Add(a + (b - a) * (da / (da - db)));
            }
            return res;
        }

        public static List<V2> Strip(IReadOnlyList<V2> p, V2 u, double from, double to) =>
            Clean(ClipHalfPlane(ClipHalfPlane(p, u, to), -u, -from), 1e-5);

        public static (double min, double max) Extent(IReadOnlyList<V2> p, V2 u) => (p.Min(u.Dot), p.Max(u.Dot));

        /// <summary>The position t along u where the part of the polygon with u·p ≤ t has the wanted area.</summary>
        public static double CutForArea(IReadOnlyList<V2> p, V2 u, double area)
        {
            var (lo, hi) = Extent(p, u);
            for (int i = 0; i < 80 && hi - lo > 1e-7; i++)
            {
                double mid = (lo + hi) / 2;
                if (Area(ClipHalfPlane(p, u, mid)) < area) lo = mid;
                else hi = mid;
            }
            return (lo + hi) / 2;
        }

        /// <summary>Cut positions that give n parcels of equal area.</summary>
        public static List<double> EqualAreaCuts(IReadOnlyList<V2> p, V2 u, int n)
        {
            double a = Area(p);
            return Enumerable.Range(1, Math.Max(0, n - 1)).Select(i => CutForArea(p, u, a * i / n)).ToList();
        }

        /// <summary>Cut positions from frontStart to frontEnd (positions along u) for parcels of a given width.
        /// remainder: "distribute" (equal widths, nearest count), "last" (a short remainder joins the last
        /// parcel), "separate" (the remainder is always its own parcel).</summary>
        public static List<double> WidthCuts(double frontStart, double frontEnd, double width, string remainder, double minLast)
        {
            double len = frontEnd - frontStart;
            if (width <= 0 || len <= 0) throw new ArgumentException("width and frontage length must be positive.");
            var cuts = new List<double>();
            if (remainder == "distribute")
            {
                int n = Math.Max(1, (int)Math.Round(len / width));
                for (int i = 1; i < n; i++) cuts.Add(frontStart + len * i / n);
                return cuts;
            }
            int full = (int)Math.Floor(len / width + 1e-9);
            double rest = len - full * width;
            for (int i = 1; i <= full; i++) cuts.Add(frontStart + width * i);
            if (cuts.Count > 0 && (rest < 1e-6 || (remainder != "separate" && rest < minLast))) cuts.RemoveAt(cuts.Count - 1);
            return cuts;
        }

        public static List<List<V2>> SplitAt(IReadOnlyList<V2> p, V2 u, IEnumerable<double> cuts)
        {
            var (lo, hi) = Extent(p, u);
            var marks = new List<double> { lo - 1 };
            marks.AddRange(cuts.Where(t => t > lo && t < hi).OrderBy(t => t));
            marks.Add(hi + 1);
            return Enumerable.Range(0, marks.Count - 1)
                             .Select(i => Strip(p, u, marks[i], marks[i + 1]))
                             .Where(q => q.Count >= 3 && Area(q) > 1e-6).ToList();
        }

        /// <summary>Building envelope of a convex polygon: each edge i (p[i]→p[i+1], counter-clockwise) is moved
        /// inward by distance[i].</summary>
        public static List<V2> Inset(IReadOnlyList<V2> p, IReadOnlyList<double> distance)
        {
            var res = p.ToList();
            for (int i = 0; i < p.Count && res.Count >= 3; i++)
            {
                V2 a = p[i], b = p[(i + 1) % p.Count];
                var outward = -(b - a).Unit.Left;
                res = ClipHalfPlane(res, outward, outward.Dot(a) - distance[i]);
            }
            return res.Count >= 3 ? Clean(res, 1e-5) : new List<V2>();
        }

        /// <summary>Round up to a step, e.g. RoundUp(612.412, 0.05) = 612.45. A value already on the step stays.</summary>
        public static double RoundUp(double value, double step) =>
            step <= 0 ? value : Math.Round(Math.Ceiling(value / step - 1e-6) * step, 6);

        /// <summary>Natural order: P-2 comes before P-10.</summary>
        public static int NaturalCompare(string a, string b)
        {
            a ??= ""; b ??= "";
            int i = 0, j = 0;
            while (i < a.Length && j < b.Length)
            {
                if (char.IsDigit(a[i]) && char.IsDigit(b[j]))
                {
                    int i0 = i, j0 = j;
                    while (i < a.Length && char.IsDigit(a[i])) i++;
                    while (j < b.Length && char.IsDigit(b[j])) j++;
                    string x = a.Substring(i0, i - i0).TrimStart('0'), y = b.Substring(j0, j - j0).TrimStart('0');
                    int c = x.Length != y.Length ? x.Length - y.Length : string.CompareOrdinal(x, y);
                    if (c != 0) return Math.Sign(c);
                }
                else
                {
                    int c = char.ToUpperInvariant(a[i]) - char.ToUpperInvariant(b[j]);
                    if (c != 0) return Math.Sign(c);
                    i++; j++;
                }
            }
            return Math.Sign((a.Length - i) - (b.Length - j));
        }
    }
}
