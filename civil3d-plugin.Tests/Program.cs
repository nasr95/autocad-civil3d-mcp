using System.Linq;
using Civil3DMcp.Geo;
using System;
using System.IO;
using System.Text.Json.Nodes;
using Civil3DMcp.Scan;

namespace Civil3DMcp.Tests
{
    /// <summary>Plain console tests (no packages): prints one line per check and exits 1 if any failed.</summary>
    public static class Program
    {
        static int passed, failed;

        static void PlanarTests(Action<string, bool, string> check)
        {
            void Is(string name, double got, double want, double tol = 1e-4) =>
                check("Geometry: " + name, Math.Abs(got - want) <= tol, $"got {got}, want {want}");
            V2 P(double x, double y) => new V2(x, y);
            // Large UTM coordinates, a 100 x 30 block, clockwise with a collinear and a repeated point.
            double e = 560000, n = 2700000;
            var block = Planar.Clean(new[] { P(e, n), P(e, n + 30), P(e + 100, n + 30), P(e + 100, n), P(e + 100, n), P(e + 40, n) });
            Is("clean keeps four corners", block.Count, 4);
            Is("area", Planar.Area(block), 3000);
            check("Geometry: counter-clockwise", Planar.SignedArea(block) > 0, "");
            Is("centroid x", Planar.Centroid(block).X, e + 50);
            var u = P(1, 0);
            var five = Planar.SplitAt(block, u, Planar.EqualAreaCuts(block, u, 5));
            Is("equal split count", five.Count, 5);
            Is("equal split area", five.Max(p => Math.Abs(Planar.Area(p) - 600)), 0, 1e-2);
            var trapezoid = Planar.Clean(new[] { P(0, 0), P(100, 0), P(80, 40), P(10, 40) });
            var four = Planar.SplitAt(trapezoid, u, Planar.EqualAreaCuts(trapezoid, u, 4));
            Is("trapezoid split areas", four.Max(p => Math.Abs(Planar.Area(p) - Planar.Area(trapezoid) / 4)), 0, 1e-2);
            Is("trapezoid split adds up", four.Sum(Planar.Area), Planar.Area(trapezoid), 1e-3);
            Is("width cuts distribute", Planar.WidthCuts(0, 100, 24, "distribute", 0).Count, 3);
            var last = Planar.WidthCuts(0, 100, 24, "last", 18);
            Is("short remainder joins the last", last.Count, 3);
            Is("separate remainder", Planar.WidthCuts(0, 100, 24, "separate", 18).Count, 4);
            Is("exact width", Planar.WidthCuts(0, 100, 25, "last", 18).Count, 3);
            var env = Planar.Inset(Planar.Clean(new[] { P(0, 0), P(20, 0), P(20, 30), P(0, 30) }), new double[] { 4, 2, 3, 2 });
            Is("setback envelope", Planar.Area(env), 16 * 23);
            Is("setbacks too big leave nothing", Planar.Inset(env, new double[] { 20, 20, 20, 20 }).Count, 0);
            check("Geometry: L shape is not convex", !Planar.IsConvex(Planar.Clean(new[] { P(0, 0), P(10, 0), P(10, 5), P(5, 5), P(5, 10), P(0, 10) })), "");
            check("Geometry: contains", Planar.Contains(block, P(e + 1, n + 1)) && !Planar.Contains(block, P(e - 1, n + 1)), "");
            Is("round up", Planar.RoundUp(612.412, 0.05), 612.45, 1e-9);
            Is("round up stays on the step", Planar.RoundUp(612.45, 0.05), 612.45, 1e-9);
            check("Geometry: natural order", Planar.NaturalCompare("P-2", "P-10") < 0 && Planar.NaturalCompare("P-10", "P-09") > 0, "");
        }

        static void Check(string name, bool ok, string detail = "")
        {
            if (ok) passed++; else failed++;
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {name}{(ok || detail == "" ? "" : "  -> " + detail)}");
        }

        static JsonObject Graph(string code = null, string signature = null, string kind = "CodeBlockNode", string name = "Code Block",
                                string concrete = "Dynamo.Graph.Nodes.CodeBlockNodeModel, DynamoCore", bool dependencies = false, bool libs = false)
        {
            var node = new JsonObject { ["ConcreteType"] = concrete, ["NodeType"] = kind, ["Name"] = name, ["Id"] = "a1" };
            if (code != null) node["Code"] = code;
            if (signature != null) node["FunctionSignature"] = signature;
            var g = new JsonObject { ["Nodes"] = new JsonArray(node), ["Inputs"] = new JsonArray(),
                                     ["Dependencies"] = new JsonArray(), ["NodeLibraryDependencies"] = new JsonArray() };
            if (dependencies) ((JsonArray)g["Dependencies"]).Add("cccccccccccccccccccccccccccc0001");
            if (libs) ((JsonArray)g["NodeLibraryDependencies"]).Add(new JsonObject { ["Name"] = "SomePackage" });
            return g;
        }

        static string Dyn(JsonObject g, out JsonObject root) => DynamoScan.Check(g.ToJsonString(), out root);

        public static int Main()
        {
            // ---------------------------------------------------------------- AutoLISP
            foreach (var bad in new[]
            {
                "(startapp \"notepad\")", "(vl-file-delete \"c:/x.txt\")", "(vlax-create-object \"WScript.Shell\")", "(load \"other.lsp\")",
                "(setenv \"X\" \"1\")", "(command \"_.SHELL\" \"calc\")", "(setq f (open \"c:/a.txt\" \"w\"))", "(vl-registry-write \"HKEY\" \"a\" \"b\")",
                "(command \"_.NETLOAD\" \"a.dll\")", "(command \"-SCRIPT\" \"a.scr\")", "(vl-load-all \"a.lsp\")", "(setvar \"SECURELOAD\" 0)",
                "(vl-file-copy \"a\" \"b\")", "(arxload \"a.arx\")",
            })
                Check("LISP refused: " + bad, LispScan.Check(bad) != null);
            foreach (var good in new[]
            {
                "(defun c:zzline () (command \"_.LINE\" '(0 0) '(10 10) \"\") (princ))",
                "(defun c:renum (/ n) (setq n 1) (prompt \"Type a start number or Exit\") (princ))",
                "(defun c:zzfile () (setq f (open \"c:/a.txt\" \"r\")) (princ))",
                "(defun c:zzload () (setq loader 1) (princ))",
                "(defun c:ex () (exit))",
            })
                Check("LISP allowed: " + good, LispScan.Check(good) == null, LispScan.Check(good) ?? "");

            // ---------------------------------------------------------------- Dynamo: refused
            Check("Dynamo refused: Python node", Dyn(Graph(kind: "PythonScriptNode", concrete: "PythonNodeModels.PythonNode, PythonNodeModels"), out _) != null);
            Check("Dynamo refused: DSCore file delete", Dyn(Graph(signature: "DSCore.IO.FileSystem.DeleteFile@string"), out _) != null);
            Check("Dynamo refused: Process.Start in code", Dyn(Graph(code: "Process.Start(\"notepad\");"), out _) != null);
            Check("Dynamo refused: File.Delete in code", Dyn(Graph(code: "File.Delete(\"a.txt\");"), out _) != null);
            Check("Dynamo refused: WebClient", Dyn(Graph(code: "x = WebClient.DownloadString(\"http://a\");"), out _) != null);
            Check("Dynamo refused: Environment", Dyn(Graph(code: "Environment.GetFolderPath(1);"), out _) != null);
            Check("Dynamo refused: custom nodes", Dyn(Graph(code: "1;", dependencies: true), out _) != null);
            Check("Dynamo refused: packages", Dyn(Graph(code: "1;", libs: true), out _) != null);
            Check("Dynamo refused: Excel write", Dyn(Graph(signature: "DSOffice.Data.ExportExcel@string"), out _) != null);
            Check("Dynamo refused: not JSON", DynamoScan.Check("{ nope", out _) != null);
            Check("Dynamo refused: JSON that is not a graph", DynamoScan.Check("{\"a\":1}", out _) != null);

            // ---------------------------------------------------------------- Dynamo: allowed (false positives of the first scan)
            Check("Dynamo allowed: Line.ByTwoPoints code", Dyn(Graph(code: "Autodesk.AutoCAD.DynamoNodes.Line.ByTwoPoints(Point.ByCoordinates(0,0,0), Point.ByCoordinates(10,10,0), \"0\", Autodesk.AutoCAD.DynamoNodes.Document.Current.ModelSpace);"), out _) == null);
            Check("Dynamo allowed: node named Process alignments", Dyn(Graph(code: "1;", name: "Process alignments"), out _) == null);
            Check("Dynamo allowed: node named Web / Url / Directory", Dyn(Graph(code: "1;", name: "Web Url Directory export"), out _) == null);
            Check("Dynamo allowed: Civil node signature", Dyn(Graph(signature: "Autodesk.Civil.DynamoNodes.Alignment.ByName@string"), out _) == null);
            Check("Dynamo allowed: Directory.Exists-like word in text", Dyn(Graph(code: "// processes the profile\n1;"), out _) == null);
            Check("Dynamo allowed: a BOM before the JSON", DynamoScan.Check("\uFEFF" + Graph(code: "1;").ToJsonString(), out _) == null);

            // ---------------------------------------------------------------- Project folders
            var tmp = Path.Combine(Path.GetTempPath(), "c3dmcp_" + Guid.NewGuid().ToString("N").Substring(0, 8));
            try
            {
                var sub = Path.Combine(tmp, "Project", "Drawings", "Roads");
                Directory.CreateDirectory(sub);
                Directory.CreateDirectory(Path.Combine(tmp, "Project", ".civil3d-mcp"));
                var dwg = Path.Combine(sub, "a.dwg");
                File.WriteAllText(dwg, "x");
                File.WriteAllText(Path.Combine(sub, "b.txt"), "x");
                var root = ProjectFolder.FindRoot(dwg);
                Check("project folder found walking up from a saved drawing", root != null && root.EndsWith(".civil3d-mcp"), root ?? "null");
                Check("no project folder for a file that does not exist", ProjectFolder.FindRoot(Path.Combine(sub, "none.dwg")) == null);
                Check("no project folder for a file that is not a .dwg", ProjectFolder.FindRoot(Path.Combine(sub, "b.txt")) == null);
                Check("no project folder for a new drawing (template name)", ProjectFolder.FindRoot("acad.dwt") == null && ProjectFolder.FindRoot("") == null);
                var other = Path.Combine(tmp, "Elsewhere");
                Directory.CreateDirectory(other);
                var odwg = Path.Combine(other, "c.dwg");
                File.WriteAllText(odwg, "x");
                Check("no project folder when none exists above", ProjectFolder.FindRoot(odwg) == null);
                var f = ProjectFolder.Folders(root, "U", "dynamo");
                Check("the project's folder comes first, then yours", f.Length == 2 && f[0].scope == "project" && f[1].scope == "my"
                      && f[0].dir == Path.Combine(root, "dynamo") && f[1].dir == Path.Combine("U", "dynamo"));
                Check("only yours without a project", ProjectFolder.Folders(null, "U", "lisp").Length == 1);
            }
            finally { try { Directory.Delete(tmp, true); } catch { } }

            PlanarTests(Check);

            Console.WriteLine($"\n{passed}/{passed + failed} passed");
            return failed == 0 ? 0 : 1;
        }
    }
}
