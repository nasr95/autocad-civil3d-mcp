"""Urban Cad_Civil3D link: lets the MCP server work in this Blender.

Listens on 127.0.0.1 only, with a token this Windows user alone can read. The commands are the
ones in ``commands.py``. Running Python code sent by the assistant is off until the box
in the add-on's panel is ticked, and it is off again after Blender restarts.

Based on MCP for Blender 2.3.4 (MIT, (c) 2025 Siddharth Ahuja), rewritten for typed commands;
without its asset services, generators and usage data.
"""

import bpy

from . import commands, link

bl_info = {
    "name": "Urban Cad_Civil3D link",
    "author": "Mohamed Mahmoud Nasrallah",
    "version": (0, 0, 6),
    "blender": (4, 2, 0),
    "location": "3D View > Sidebar > CAD link",
    "description": "Lets Urban Cad_Civil3D MCP work in this Blender",
    "category": "3D View",
}

LISTENER = link.Listener(commands.run)


def _tick():
    if not LISTENER.running:
        return None
    LISTENER.drain()
    return 0.05


def start():
    LISTENER.start()
    if not bpy.app.background and not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, persistent=True)


def stop():
    LISTENER.stop()
    commands.STATE["code"] = False


class CADLINK_OT_toggle(bpy.types.Operator):
    bl_idname = "cadlink.toggle"
    bl_label = "Start or stop the link"
    bl_description = "Let the MCP server on this computer work in this Blender"

    def execute(self, context):
        if LISTENER.running:
            stop()
        else:
            try:
                start()
            except OSError as exc:
                self.report({"ERROR"}, str(exc))
                return {"CANCELLED"}
        return {"FINISHED"}


class CADLINK_OT_code(bpy.types.Operator):
    bl_idname = "cadlink.code"
    bl_label = "Allow or stop Python code"
    bl_description = (
        "Code can do anything Blender can, files included. Allow it only while you need it"
    )

    def execute(self, context):
        commands.STATE["code"] = not commands.STATE["code"]
        return {"FINISHED"}

    def invoke(self, context, event):
        if commands.STATE["code"]:
            return self.execute(context)
        return context.window_manager.invoke_confirm(self, event)


class CADLINK_PT_panel(bpy.types.Panel):
    bl_label = "CAD link"
    bl_idname = "CADLINK_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "CAD link"

    def draw(self, context):
        box = self.layout.column()
        if LISTENER.running:
            box.label(text=f"On, port {LISTENER.port}", icon="CHECKMARK")
            box.operator("cadlink.toggle", text="Stop", icon="PAUSE")
        else:
            box.label(text="Off", icon="X")
            box.operator("cadlink.toggle", text="Start", icon="PLAY")
        allowed = commands.STATE["code"]
        box.separator()
        box.label(text=f"Python code: {'allowed' if allowed else 'not allowed'}")
        box.operator("cadlink.code", text="Stop allowing" if allowed else "Allow Python code")
        if commands.STATE["last"]:
            box.separator()
            box.label(text=f"Last: {commands.STATE['last']}")


CLASSES = (CADLINK_OT_toggle, CADLINK_OT_code, CADLINK_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background:
        try:
            start()
        except OSError as exc:
            print(f"CAD link: {exc}")


def unregister():
    stop()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
