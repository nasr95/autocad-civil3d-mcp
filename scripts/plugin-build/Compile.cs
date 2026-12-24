// Compiles the plugin with the Roslyn compiler that ships with AutoCAD, so no .NET SDK is needed.
// Written in C# 5 on purpose: build.ps1 compiles this file with the csc.exe that is part of Windows.
// Compile.dll <response file>, one "key=value" per line: acad, out, define, ref (file), src (file), version.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.Loader;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Emit;
using Microsoft.CodeAnalysis.Text;

public static class Program
{
    static string acad;

    public static int Main(string[] args)
    {
        var opts = File.ReadAllLines(args[0]).Where(l => l.Contains("="))
            .Select(l => new KeyValuePair<string, string>(l.Substring(0, l.IndexOf('=')), l.Substring(l.IndexOf('=') + 1))).ToList();
        acad = opts.First(o => o.Key == "acad").Value;
        AssemblyLoadContext.Default.Resolving += delegate(AssemblyLoadContext c, AssemblyName n)
        {
            var f = Path.Combine(acad, n.Name + ".dll");
            return File.Exists(f) ? c.LoadFromAssemblyPath(f) : null;
        };
        return Run(opts);
    }

    static int Run(List<KeyValuePair<string, string>> opts)
    {
        Func<string, string[]> all = k => opts.Where(o => o.Key == k).Select(o => o.Value).ToArray();
        var parse = new CSharpParseOptions(LanguageVersion.Preview, DocumentationMode.None, SourceCodeKind.Regular, all("define"));
        var root = all("root")[0];
        var trees = all("src").Select(f =>
        {
            using (var s = File.OpenRead(f))
                return CSharpSyntaxTree.ParseText(SourceText.From(s, Encoding.UTF8, SourceHashAlgorithm.Sha256), parse,
                    "/_/" + f.Substring(root.Length).TrimStart('\\', '/').Replace('\\', '/'));
        }).ToList();
        var refs = all("ref").Select(f => (MetadataReference)MetadataReference.CreateFromFile(f)).ToList();
        var options = new CSharpCompilationOptions(all("exe").Length > 0 ? OutputKind.ConsoleApplication : OutputKind.DynamicallyLinkedLibrary)
            .WithOptimizationLevel(OptimizationLevel.Release).WithPlatform(Platform.X64).WithDeterministic(true)
            .WithNullableContextOptions(NullableContextOptions.Disable).WithAllowUnsafe(false);
        var output = all("out")[0];
        var comp = CSharpCompilation.Create(Path.GetFileNameWithoutExtension(output), trees, refs, options);
        EmitResult r;
        using (var ms = new MemoryStream())
        using (var res = comp.CreateDefaultWin32Resources(true, false, null, null))
        {
            r = comp.Emit(ms, null, null, res);
            if (r.Success) File.WriteAllBytes(output, ms.ToArray());
        }
        var errors = r.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
        foreach (var d in errors) Console.WriteLine(d.ToString());
        Console.WriteLine(r.Success ? "OK " + output : "FAILED with " + errors.Count + " errors");
        return r.Success ? 0 : 1;
    }
}
