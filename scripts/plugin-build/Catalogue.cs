// Writes civil3d/nodal_tools.json: loads the built plugin without AutoCAD, registers its Nodal tools and lists them.
// Catalogue.dll <Civil3DMcp.dll> <output.json> <folder;folder...>   (run by catalogue.ps1)
using System;using System.IO;using System.Reflection;using System.Runtime.Loader;
static class P{static int Main(string[] a){
 AssemblyLoadContext.Default.Resolving+=(c,n)=>{foreach(var d in a[2].Split(';')){var f=Path.Combine(d,n.Name+".dll");if(File.Exists(f))return c.LoadFromAssemblyPath(f);}return null;};
 var asm=AssemblyLoadContext.Default.LoadFromAssemblyPath(a[0]);
 var reg=asm.GetType("Nodal.AcadMcp.Addin.Tools.ToolRegistry")??asm.GetType("Nodal.AcadMcp.Addin.ToolRegistry");
 try{reg.GetMethod("RegisterAll",BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic).Invoke(null,null);}catch(TargetInvocationException e){Console.Error.WriteLine(e.InnerException);}
 var j=asm.GetType("Nodal.AcadMcp.Addin.NodalHost").GetMethod("Catalog",BindingFlags.Static|BindingFlags.NonPublic).Invoke(null,null);
 File.WriteAllText(a[1],j.ToString());return 0;}}
