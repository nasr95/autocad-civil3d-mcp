#nullable enable
using System.Text.Json;
using System.Text.Json.Nodes;
using Nodal.AcadMcp.Addin.Tools;
using Nodal.AcadMcp.Contracts;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Application;

namespace Nodal.AcadMcp.Addin
{
    // The parts of the original add-in that this plugin replaces, reduced to what the tool sources read.

    /// <summary>The Nodal tools are served by the Civil 3D MCP listener; there is no second bridge.</summary>
    internal static class HttpBridge
    {
        internal static int Port => Civil3DMcp.PluginEntry.Port;
    }

    internal static class AcadMcpApp
    {
        private static readonly List<string> Failures = new();
        internal static IReadOnlyList<string> LoadFailures => Failures;

        internal static void Guard(string what, Action step)
        {
            try { step(); }
            catch (Exception ex) { Failures.Add($"{what}: {ex.GetType().Name}: {ex.Message}"); }
        }
    }

    /// <summary>
    /// Runs the tools of Nodal.AcadMcp (ed-fos/autocad-mcp, Apache-2.0) behind this plugin's own listener, token,
    /// drawing lock, edit permission and audit log. Requests name them "nodal.&lt;tool&gt;".
    /// </summary>
    internal static class NodalHost
    {
        internal const string Prefix = "nodal.";

        /// <summary>Tools that run whatever code or command text they are given. The plugin's own code.execute,
        /// lisp.run and doc.run_command check what they run; these don't, so they are off unless the user sets
        /// CIVIL3D_MCP_UNGUARDED=1 for AutoCAD itself (an MCP client can't set it).</summary>
        private static readonly HashSet<string> Unguarded = new(StringComparer.OrdinalIgnoreCase)
            { "run_csharp", "run_lisp", "send_command" };

        /// <summary>Tools used to get AutoCAD unstuck. The checks below need the main thread, which a dialog or a
        /// waiting command holds, and these only ever cancel, so they go straight through.</summary>
        private static readonly HashSet<string> Rescue = new(StringComparer.OrdinalIgnoreCase)
            { "dismiss_dialog", "cancel_command" };

        internal static int Count => Router.List().Count;

        internal static void Init()
        {
            AcadMcpApp.Guard("main thread", MainThread.Start);
            AcadMcpApp.Guard("dialog watch", () => DialogWatch.Remember(AcApp.MainWindow?.Handle ?? 0));
            AcadMcpApp.Guard("tool registry", ToolRegistry.RegisterAll);
        }

        internal static void Stop() => MainThread.Stop();

        internal static bool Owns(string? tool) => tool != null && tool.StartsWith(Prefix, StringComparison.OrdinalIgnoreCase);

        /// <summary>Called on a listener thread: the Nodal tools go to the main thread by themselves.</summary>
        internal static JsonObject Execute(string tool, JsonObject args, JsonObject? expectDoc, bool dryRun)
        {
            var name = tool.Substring(Prefix.Length);
            if (name.Equals("_catalog", StringComparison.OrdinalIgnoreCase)) return Catalog();
            var desc = Router.List().FirstOrDefault(d => d.Name.Equals(name, StringComparison.OrdinalIgnoreCase));
            if (desc is null) return Fail($"Unknown tool '{tool}'.");
            if (dryRun) return Fail($"{tool} can't be previewed. Nothing was changed.");
            if (Unguarded.Contains(name) && Environment.GetEnvironmentVariable("CIVIL3D_MCP_UNGUARDED") != "1")
                return Fail($"Blocked for safety: {name} runs unchecked code, so it is off. Use code_execute, lisp_run or "
                            + "doc_run_command. The user can turn it on by setting CIVIL3D_MCP_UNGUARDED=1 for AutoCAD.");

            bool rescue = Rescue.Contains(name);
            if (rescue && DialogWatch.Blocking() is { Title: Civil3DMcp.EditPermission.Caption })
                return Fail("Editing not allowed: the open dialog is the question whether Claude may edit this drawing. "
                            + "Only the user can answer it.");
            if (!rescue)
            {
                var refusal = Civil3DMcp.MainThread.Run(() => Preflight(tool, desc.Mutating, expectDoc));
                if (refusal != null) return refusal;
            }

            var envelope = Router.Invoke(name, JsonSerializer.SerializeToElement(args)).GetAwaiter().GetResult();
            var reply = new JsonObject { ["ok"] = envelope.Ok };
            if (envelope.Ok) reply["result"] = JsonSerializer.SerializeToNode(envelope.Result);
            else
            {
                var e = envelope.Error!;
                reply["error"] = $"{e.Code}: {e.Message}" + (string.IsNullOrWhiteSpace(e.Detail) ? "" : " " + e.Detail);
            }
            if (rescue) return reply;
            try { return Civil3DMcp.MainThread.Run(() => Finish(tool, desc.Mutating, args, reply)); }
            catch (InvalidOperationException) { return reply; }      // a dialog the tool opened: its own reply still counts
        }

        private static JsonObject? Preflight(string tool, bool mutating, JsonObject? expectDoc)
        {
            var doc = AcApp.DocumentManager.MdiActiveDocument;
            if (doc == null) return mutating ? Fail("No drawing is open in AutoCAD.") : null;
            var refusal = Civil3DMcp.DocIds.Check(doc, expectDoc);
            if (refusal == null && mutating)
            {
                string active = doc.CommandInProgress;
                refusal = !string.IsNullOrEmpty(active)
                    ? $"Civil 3D is busy: the {active} command is running. Nothing was changed. Finish it or press Esc, "
                      + "or cancel it with acad_cancel_command, then try again."
                    : Civil3DMcp.EditPermission.Check(doc, tool);
            }
            if (refusal == null) return null;
            var reply = Fail(refusal);
            reply["doc"] = Civil3DMcp.DocIds.Meta(doc);
            if (mutating) Civil3DMcp.Audit.Tool(doc, tool, new JsonObject(), reply);
            return reply;
        }

        private static JsonObject Finish(string tool, bool mutating, JsonObject args, JsonObject reply)
        {
            var doc = AcApp.DocumentManager.MdiActiveDocument;
            if (doc == null) return reply;
            reply["doc"] = Civil3DMcp.DocIds.Meta(doc);
            if (mutating) Civil3DMcp.Audit.Tool(doc, tool, args, reply);
            return reply;
        }

        /// <summary>Every tool with its description and schema: the source of civil3d/nodal_tools.json.</summary>
        internal static JsonObject Catalog()
        {
            var list = new JsonArray();
            foreach (var d in Router.List())
                list.Add(new JsonObject
                {
                    ["name"] = d.Name, ["description"] = d.Description, ["mutating"] = d.Mutating, ["undo"] = d.Undo,
                    ["schema"] = d.InputSchema is { } s ? JsonNode.Parse(s.GetRawText()) : null,
                });
            return new JsonObject
            {
                ["ok"] = true,
                ["result"] = new JsonObject
                {
                    ["tools"] = list,
                    ["load_failures"] = new JsonArray(AcadMcpApp.LoadFailures.Select(f => (JsonNode?)JsonValue.Create(f)).ToArray()),
                },
            };
        }

        private static JsonObject Fail(string message) => new() { ["ok"] = false, ["error"] = message };
    }
}
