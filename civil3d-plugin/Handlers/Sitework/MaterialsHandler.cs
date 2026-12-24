using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Autodesk.AutoCAD.DatabaseServices;

namespace Civil3DMcp.Handlers
{
    /// <summary>
    /// A small editable library of paving and landscape materials (a JSON file of the user's), applied to the plan
    /// as hatches (areas) or layers (lines), and measured back as quantities. It holds no prices. Thickness and
    /// density are only filled where the name states them; unknown values stay blank.
    /// </summary>
    public static class MaterialsHandler
    {
        public sealed class Material
        {
            public string code { get; set; }
            public string name_en { get; set; }
            public string name_ar { get; set; }
            public string kind { get; set; } = "area";
            public int color { get; set; } = 7;
            public string pattern { get; set; } = "SOLID";
            public double scale { get; set; } = 1;          // hatch scale in a drawing in metres
            public double? thickness_m { get; set; }
            public double? density_t_m3 { get; set; }
        }

        const string Prefix = "MAT-";

        static string Library => Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Civil3DMcp", "materials.json");

        static Material M(string code, string en, string ar, int color, string pattern, double scale, double? t = null, string kind = "area") =>
            new() { code = code, name_en = en, name_ar = ar, color = color, pattern = pattern, scale = scale, thickness_m = t, kind = kind };

        static List<Material> Defaults() => new()
        {
            M("INT60", "Interlock pavers 60 mm", "بلاط إنترلوك 6 سم", 30, "NET", 0.06, 0.06),
            M("INT80", "Interlock pavers 80 mm", "بلاط إنترلوك 8 سم", 32, "NET", 0.06, 0.08),
            M("GRANITE", "Granite paving", "جرانيت أرضيات", 9, "NET", 0.19),
            M("CONC", "Concrete paving", "خرسانة أرضيات", 8, "AR-CONC", 0.001),
            M("ASPHALT", "Asphalt", "أسفلت", 250, "SOLID", 1),
            M("BASE", "Aggregate base course", "طبقة أساس حبيبي", 42, "GRAVEL", 0.05),
            M("SUBBASE", "Granular subbase", "طبقة تحت الأساس", 44, "GRAVEL", 0.08),
            M("SAND", "Bedding sand", "رمل فرشة", 51, "AR-SAND", 0.001),
            M("GRAVEL", "Loose gravel", "حصى", 45, "GRAVEL", 0.03),
            M("SOIL", "Planting soil", "تربة زراعية", 34, "AR-SAND", 0.002),
            M("GRASS", "Turf grass", "نجيل", 3, "GRASS", 0.02),
            M("PLANT", "Planting bed", "أحواض زراعة", 104, "CROSS", 0.05),
            M("RUBBER", "Rubber play surface", "أرضيات مطاطية للعب", 14, "DOTS", 0.2),
            M("WATER", "Water", "مسطح مائي", 150, "SOLID", 1),
            M("CURB", "Curb stone", "بردورة", 1, "SOLID", 1, null, "linear"),
            M("EDGE", "Edge restraint", "حافة تحديد", 6, "SOLID", 1, null, "linear")
        };

        static List<Material> Load()
        {
            if (!File.Exists(Library)) return Defaults();
            return JsonSerializer.Deserialize<List<Material>>(File.ReadAllText(Library)) ?? Defaults();
        }

        static Material Get(List<Material> all, string code) =>
            all.FirstOrDefault(m => string.Equals(m.code, code, StringComparison.OrdinalIgnoreCase))
            ?? throw new ArgumentException($"No material '{code}'. Codes: {string.Join(", ", all.Select(m => m.code))}.");

        [Tool("material.list", ReadOnly = true, NoDocument = true)]
        public static object List(Args a) => new { file = File.Exists(Library) ? Library : "(built-in list, not saved yet)", materials = Load() };

        [Tool("material.set", NoDocument = true, NoPreview = "writes the material library file")]
        public static object Set(Args a)
        {
            var all = Load();
            var code = a.NeedStr("code").Trim().ToUpperInvariant();
            if (code.Length == 0 || code.Any(ch => !(char.IsLetterOrDigit(ch) || ch == '-' || ch == '_')))
                throw new ArgumentException("code uses letters, digits, - and _ only.");
            var m = all.FirstOrDefault(x => x.code.Equals(code, StringComparison.OrdinalIgnoreCase));
            if (a.Bool("remove"))
            {
                if (m == null) throw new ArgumentException($"No material '{code}'.");
                all.Remove(m);
            }
            else
            {
                if (m == null) all.Add(m = new Material { code = code });
                m.name_en = a.Str("name_en", m.name_en ?? code);
                m.name_ar = a.Str("name_ar", m.name_ar);
                m.kind = a.Str("kind", m.kind).ToLowerInvariant();
                if (m.kind != "area" && m.kind != "linear") throw new ArgumentException("kind is area or linear.");
                m.color = a.Int("color", m.color);
                if (m.color < 1 || m.color > 255) throw new ArgumentException("color is an AutoCAD index 1-255.");
                m.pattern = a.Str("pattern", m.pattern);
                m.scale = a.Dbl("scale", m.scale);
                if (a.Has("thickness_m")) m.thickness_m = a.Dbl("thickness_m") > 0 ? a.Dbl("thickness_m") : null;
                if (a.Has("density_t_m3")) m.density_t_m3 = a.Dbl("density_t_m3") > 0 ? a.Dbl("density_t_m3") : null;
            }
            Directory.CreateDirectory(Path.GetDirectoryName(Library));
            var options = new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
            File.WriteAllText(Library, JsonSerializer.Serialize(all, options));
            return new { saved = Library, materials = all.Count };
        }

        [Tool("material.apply")]
        public static object Apply(Args a, Ctx c)
        {
            var m = Get(Load(), a.NeedStr("code"));
            var targets = c.FindMany(a.Strs("boundaries"));
            if (targets.Count == 0) throw new ArgumentException("boundaries (handles of outlines, or lines for linear materials) is needed.");
            var layer = Prefix + m.code;
            Shapes.EnsureLayer(c, layer, m.color);
            var made = new List<string>();
            var warnings = new List<string>();
            double upm = Shapes.UnitsPerMetre(c, out var unit);
            foreach (var id in targets)
            {
                if (m.kind == "linear")
                {
                    var e = c.Open(id, true) as Entity;
                    if (e is not Curve) { warnings.Add($"{Ctx.H(id)} is not a line; skipped."); continue; }
                    e.Layer = layer;
                    made.Add(Ctx.H(id));
                    continue;
                }
                var h = new Hatch();
                var hid = c.Add(h);
                h.Layer = layer;
                var scale = a.Dbl("scale", m.scale * upm);
                h.SetHatchPattern(HatchPatternType.PreDefined, m.pattern);
                if (!m.pattern.Equals("SOLID", StringComparison.OrdinalIgnoreCase))
                {
                    h.PatternScale = scale;
                    h.PatternAngle = a.Deg("angle", 0);
                    h.SetHatchPattern(HatchPatternType.PreDefined, m.pattern);
                }
                try
                {
                    h.Associative = true;
                    h.AppendLoop(HatchLoopTypes.Outermost, new ObjectIdCollection { id });
                    h.EvaluateHatch(true);
                    made.Add(Ctx.H(hid));
                }
                catch (Exception ex)
                {
                    h.Erase();
                    warnings.Add($"{Ctx.H(id)}: not hatched ({ex.Message}). Is the outline closed, and the pattern scale sensible?");
                }
            }
            return new { material = m.code, layer, applied = made.Count, handles = made, units = unit, warnings };
        }

        [Tool("material.takeoff", ReadOnly = true)]
        public static object Takeoff(Args a, Ctx c)
        {
            var all = Load();
            var only = a.Strs("codes");
            var thickness = a.Obj("thickness_m");
            double upm = Shapes.UnitsPerMetre(c, out var unit);
            var qty = new SortedDictionary<string, (double area, double length, int count)>(StringComparer.OrdinalIgnoreCase);
            var warnings = new List<string>();
            foreach (ObjectId id in c.ModelSpace(false))
            {
                if (c.Open(id) is not Entity e || !e.Layer.StartsWith(Prefix, StringComparison.OrdinalIgnoreCase)) continue;
                var code = e.Layer.Substring(Prefix.Length).ToUpperInvariant();
                if (only.Count > 0 && !only.Any(x => x.Equals(code, StringComparison.OrdinalIgnoreCase))) continue;
                var m = all.FirstOrDefault(x => x.code.Equals(code, StringComparison.OrdinalIgnoreCase));
                bool linear = m?.kind == "linear";
                qty.TryGetValue(code, out var q);
                try
                {
                    if (!linear && e is Hatch h) q = (q.area + h.Area / (upm * upm), q.length, q.count + 1);
                    else if (linear && e is Curve curve)
                        q = (q.area, q.length + curve.GetDistanceAtParameter(curve.EndParam) / upm, q.count + 1);
                    else continue;
                }
                catch (Exception ex) { warnings.Add($"{Ctx.H(id)} on {e.Layer} not measured: {ex.Message}"); continue; }
                qty[code] = q;
            }
            var rows = qty.Select(kv =>
            {
                var m = all.FirstOrDefault(x => x.code.Equals(kv.Key, StringComparison.OrdinalIgnoreCase));
                bool linear = m?.kind == "linear";
                double? t = thickness?[kv.Key] != null ? Conv.NodeToDouble(thickness[kv.Key]) : m?.thickness_m;
                double? volume = !linear && t.HasValue ? kv.Value.area * t.Value : null;
                return new
                {
                    code = kv.Key, name_en = m?.name_en, name_ar = m?.name_ar, objects = kv.Value.count,
                    area_m2 = linear ? (double?)null : Shapes.R(kv.Value.area, 2),
                    length_m = linear ? Shapes.R(kv.Value.length, 2) : (double?)null,
                    thickness_m = linear ? null : t,
                    volume_m3 = volume.HasValue ? Shapes.R(volume.Value, 3) : (double?)null,
                    weight_t = volume.HasValue && m?.density_t_m3 != null ? Shapes.R(volume.Value * m.density_t_m3.Value, 2) : (double?)null
                };
            }).ToList();
            return new
            {
                drawing_units = unit, materials = rows, warnings,
                note = rows.Count == 0 ? "No MAT- layers with hatches or lines. Use material.apply first." : "null = not known (show as -). Overlapping hatches are counted twice."
            };
        }
    }
}
