using System;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Civil3DMcp
{
    /// <summary>Notes how this Civil 3D was started (program and switches, no drawing paths), so the MCP server can
    /// start it the same way when it is closed.</summary>
    internal static class LaunchRecord
    {
        static readonly string[] Switches = { "/ld", "/p", "/product", "/language" };

        public static void Write()
        {
            try
            {
                var all = Environment.GetCommandLineArgs().Skip(1).ToList();
                var kept = new System.Collections.Generic.List<string>();
                for (int i = 0; i + 1 < all.Count; i++)
                    if (Switches.Contains(all[i].ToLowerInvariant())) { kept.Add(all[i]); kept.Add(all[++i]); }
                var folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Civil3DMcp");
                Directory.CreateDirectory(folder);
                File.WriteAllText(Path.Combine(folder, "launch.json"),
                    JsonSerializer.Serialize(new { exe = Environment.ProcessPath, args = kept }));
            }
            catch { }
        }
    }
}
