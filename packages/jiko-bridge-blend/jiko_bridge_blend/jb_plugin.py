import bpy

from .jb_commands import (
    JbAssetExporter,
    JbAssetImporter,
    JbAssetInstance,
    JbAssetPreview,
    JbAssetSelect,
    JbAssetSolo,
)
from .jb_settings import JbSettings, register_settings, unregister_settings
from .jb_shortcuts import register_shortcuts, unregister_shortcuts


class JB_PT_Commands(bpy.types.Panel):  # pylint: disable=invalid-name
    """Main panel for Jiko Bridge commands."""

    bl_label = "Jiko Bridge"
    bl_idname = "JB_PT_MAIN"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Jiko Bridge"

    def draw(self, context: bpy.types.Context):
        """Draw the main panel."""
        layout = self.layout

        if not layout:
            return

        col = layout.column(align=True)
        col.operator("jiko_bridge.import_asset", text="Import Asset", icon="IMPORT")
        col.operator("jiko_bridge.export_asset", text="Export Asset", icon="EXPORT")
        col.operator("jiko_bridge.solo", text="Solo Asset", icon="ZOOM_SELECTED")

        col.separator()

        col.operator("jiko_bridge.instance_asset", text="Instance Asset", icon="DUPLICATE")
        col.operator("jiko_bridge.select_asset", text="Select in Bridge", icon="VIEWZOOM")
        col.operator("jiko_bridge.preview_asset", text="Preview", icon="IMAGE_DATA")

        col.separator()

        settings = JbSettings(context).scene_settings
        if settings is not None:
            box = col.box()
            box.label(text="Settings", icon="PREFERENCES")
            box.prop(settings, "import_with_materials", text="Import with materials")
            box.prop(settings, "override", text="Override dependencies")
            box.prop(settings, "export_format", text="Export Format")


class JB_MT_PIE_AssetActions(bpy.types.Menu):  # pylint: disable=invalid-name
    """Circular pie menu for asset import/export."""

    bl_idname = "JB_MT_PIE_MAIN"
    bl_label = "Jiko Bridge"

    def draw(self, _context: bpy.types.Context):
        """Draw the pie menu."""
        layout = self.layout
        if not layout:
            return

        pie = layout.menu_pie()
        pie.operator("jiko_bridge.import_asset", text="Import Asset", icon="IMPORT")
        pie.operator("jiko_bridge.export_asset", text="Export Asset", icon="EXPORT")
        pie.operator("jiko_bridge.solo", text="Solo Asset", icon="ZOOM_SELECTED")
        pie.operator("jiko_bridge.instance_asset", text="Instance Asset", icon="DUPLICATE")
        pie.operator("jiko_bridge.select_asset", text="Select in Bridge", icon="VIEWZOOM")
        pie.operator("jiko_bridge.preview_asset", text="Preview", icon="IMAGE_DATA")


class JB_OT_AssetImport(bpy.types.Operator):  # pylint: disable=invalid-name
    """Import asset from Jiko Bridge."""

    bl_idname = "jiko_bridge.import_asset"
    bl_label = "Import Asset"
    bl_description = "Import active asset from Jiko Bridge"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        """Show a confirmation dialog before importing."""
        importer = JbAssetImporter(context)
        msg = importer.import_message()
        return context.window_manager.invoke_confirm(self, event, message=msg)

    def execute(self, context):
        """Import the active asset."""
        importer = JbAssetImporter(context)
        importer.import_assets()
        return {"FINISHED"}


class JB_OT_AssetInstance(bpy.types.Operator):  # pylint: disable=invalid-name
    """Instance the active asset from Jiko Bridge."""

    bl_idname = "jiko_bridge.instance_asset"
    bl_label = "Instance Asset"
    bl_description = (
        "Instance the active asset at the root, inside a container, or over an instance"
    )
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        """Show a confirmation dialog before instancing."""
        instance = JbAssetInstance(context)
        msg = instance.instance_message()
        return context.window_manager.invoke_confirm(self, event, message=msg)

    def execute(self, context):
        """Instance the active asset."""
        JbAssetInstance(context).instance_asset()
        return {"FINISHED"}


class JB_OT_AssetSelect(bpy.types.Operator):  # pylint: disable=invalid-name
    """Select the assets of the scene selection in Jiko Bridge."""

    bl_idname = "jiko_bridge.select_asset"
    bl_label = "Select in Bridge"
    bl_description = "Select the assets of the selected objects in Jiko Bridge"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        """Select the assets in Jiko Bridge."""
        JbAssetSelect(context).select_asset()
        return {"FINISHED"}


class JB_OT_AssetExport(bpy.types.Operator):  # pylint: disable=invalid-name
    """Export asset to Jiko Bridge."""

    bl_idname = "jiko_bridge.export_asset"
    bl_label = "Export Asset"
    bl_description = "Export selected objects as a new asset or update existing"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        """Show a confirmation dialog before exporting."""
        exporter = JbAssetExporter(context)
        msg = exporter.export_message()
        return context.window_manager.invoke_confirm(self, event, message=msg)

    def execute(self, context):
        """Export the selected objects."""
        exporter = JbAssetExporter(context)
        exporter.export_asset()
        return {"FINISHED"}


class JB_OT_Solo(bpy.types.Operator):  # pylint: disable=invalid-name
    """Solo selected asset."""

    bl_idname = "jiko_bridge.solo"
    bl_label = "Solo Asset"
    bl_description = "Isolate selected asset collections"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        """Solo the selected asset."""
        JbAssetSolo(context).solo()
        return {"FINISHED"}


class JB_OT_AssetPreview(bpy.types.Operator):  # pylint: disable=invalid-name
    """Store the viewport capture as the preview of the selected asset."""

    bl_idname = "jiko_bridge.preview_asset"
    bl_label = "Preview"
    bl_description = "Store the current view as the preview of the selected asset"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        """Show a confirmation dialog before capturing."""
        preview = JbAssetPreview(context)
        return context.window_manager.invoke_confirm(self, event, message=preview.preview_message())

    def execute(self, context):
        """Capture the current view for the selected asset."""
        JbAssetPreview(context).preview_asset()
        return {"FINISHED"}


operator_classes = [
    JB_PT_Commands,
    JB_OT_Solo,
    JB_OT_AssetExport,
    JB_OT_AssetSelect,
    JB_OT_AssetPreview,
    JB_OT_AssetInstance,
    JB_OT_AssetImport,
    JB_MT_PIE_AssetActions,
]


def register():
    """Register addon classes."""
    for cls in operator_classes:
        bpy.utils.register_class(cls)

    register_shortcuts()
    register_settings()


def unregister():
    """Unregister addon classes."""
    for cls in reversed(operator_classes):
        bpy.utils.unregister_class(cls)

    unregister_shortcuts()
    unregister_settings()
