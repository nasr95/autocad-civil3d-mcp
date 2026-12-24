using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Autodesk.AutoCAD.ApplicationServices;

namespace Civil3DMcp.Handlers
{
    /// <summary>
    /// Opening, creating and switching drawings. These run without a drawing, so they work while Civil 3D sits on
    /// the Start page. Nothing here closes or saves a drawing.
    /// </summary>
    public static class AppHandler
    {
        static readonly string[] Drawings = { ".dwg", ".dwt", ".dws" };

        static DocumentCollection Docs => Application.DocumentManager;

        static object Describe(Document d, bool alreadyOpen = false) => new
        {
            name = Path.GetFileName(d.Name),
            path = d.Name,
            read_only = d.IsReadOnly,
            active = d == Docs.MdiActiveDocument,
            already_open = alreadyOpen,
            drawing_id = DocIds.Of(d)
        };

        static void NotBusy()
        {
            var d = Docs.MdiActiveDocument;
            string cmd = null;
            try { cmd = d?.CommandInProgress; } catch { }
            if (!string.IsNullOrEmpty(cmd))
                throw new InvalidOperationException(
                    $"Civil 3D is busy: the {cmd} command is running. Finish it or press Esc, then try again.");
        }

        static string CheckedPath(string path, params string[] extensions)
        {
            if (string.IsNullOrWhiteSpace(path) || !Path.IsPathFullyQualified(path))
                throw new ArgumentException("Give the full path of the file, e.g. D:\\Projects\\plan.dwg.");
            var full = Path.GetFullPath(path);
            if (!extensions.Contains(Path.GetExtension(full).ToLowerInvariant()))
                throw new ArgumentException($"The file must be {string.Join(", ", extensions)}.");
            if (!File.Exists(full)) throw new ArgumentException($"File not found: {full}");
            return full;
        }

        [Tool("doc.list", ReadOnly = true, NoDocument = true)]
        public static object List(Args a)
        {
            var list = new List<object>();
            foreach (Document d in Docs) list.Add(Describe(d));
            return new { open = list, count = list.Count, start_page = Docs.MdiActiveDocument == null };
        }

        [Tool("doc.open", NoDocument = true, NoPreview = "opens a file")]
        public static object Open(Args a)
        {
            var path = CheckedPath(a.NeedStr("path"), Drawings);
            NotBusy();
            foreach (Document d in Docs)
                if (string.Equals(d.Name, path, StringComparison.OrdinalIgnoreCase))
                {
                    Docs.MdiActiveDocument = d;
                    return Describe(d, true);
                }
            var doc = DocumentCollectionExtension.Open(Docs, path, a.Bool("read_only"));
            Docs.MdiActiveDocument = doc;
            return Describe(doc);
        }

        [Tool("doc.new", NoDocument = true, NoPreview = "creates a drawing")]
        public static object New(Args a)
        {
            NotBusy();
            string template = a.Has("template") ? CheckedPath(a.Str("template"), ".dwt") : FindTemplate();
            var doc = DocumentCollectionExtension.Add(Docs, template ?? "acadiso.dwt");
            Docs.MdiActiveDocument = doc;
            return new { template = template ?? "acadiso.dwt", drawing = Describe(doc) };
        }

        [Tool("doc.activate", NoDocument = true, NoPreview = "switches drawings")]
        public static object Activate(Args a)
        {
            var want = a.NeedStr("name");
            NotBusy();
            var matches = Docs.Cast<Document>().Where(d =>
                string.Equals(d.Name, want, StringComparison.OrdinalIgnoreCase) ||
                string.Equals(Path.GetFileName(d.Name), want, StringComparison.OrdinalIgnoreCase)).ToList();
            if (matches.Count != 1)
                throw new ArgumentException(matches.Count == 0
                    ? $"'{want}' is not open. Use doc.open with its full path."
                    : $"Several open drawings are called '{want}'; give the full path.");
            Docs.MdiActiveDocument = matches[0];
            return Describe(matches[0]);
        }

        /// <summary>The Civil 3D metric NCS template of this user, or null.</summary>
        static string FindTemplate()
        {
            try
            {
                var root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Autodesk");
                return Directory.GetDirectories(root, "C3D *").OrderByDescending(d => d)
                    .SelectMany(d => Directory.GetFiles(d, "*Civil 3D (Metric)*.dwt", SearchOption.AllDirectories))
                    .FirstOrDefault();
            }
            catch { return null; }
        }
    }
}
