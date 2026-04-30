import bpy
import typing

from . import props
from . import ops

ADDON_MODULES: list[typing.Any] = []


class VisualUVPanelMixin:
    is_2d_view: bool = False


class VisualUVRootPanelBase(bpy.types.Panel, VisualUVPanelMixin):
    def draw_ui(self, layout: bpy.types.UILayout, context: bpy.types.Context):
        if context.active_object is None or context.active_object.type != 'MESH':
            layout.label(text='No active MESH object')
            return
        for obj in context.selected_objects:
            if obj.type != 'MESH':
                layout.label(text='Some selected objects are not MESH objects')
                return
            if not obj.data.uv_layers.active:
                layout.label(text='Some selected objects do not have an active UV layer')
                return
        obj = context.active_object
        visualuv = obj.visualuv

        col = layout.column(align=True)
        row = col.row()
        row.scale_y = 1.5
        row.operator(ops.VISUALUV_OT_update.bl_idname, text='Refresh', icon='FILE_REFRESH')
        col.prop(visualuv, 'auto_update', text="Auto-Update", toggle=True)
        layout.separator(factor=0.1)

        # Texture overlay
        toggle_text = 'Hide Texture' if visualuv.checker_texture else 'Show Texture'
        toggle_icon = 'TEXTURE' if visualuv.checker_texture else 'MESH_PLANE'

        col = layout.column(align=True)
        row = col.row()
        row.scale_y = 1.2
        row.operator(ops.VISUALUV_OT_toggle_texture.bl_idname, text=toggle_text, icon=toggle_icon)
        box = col.box()
        box.enabled = visualuv.checker_texture

        box.template_ID(visualuv, 'image', open='image.open', new='image.new')
        subcol = box.column(align=True)
        subcol.row().prop(visualuv, 'texture_scale', text='Texture Scale', slider=True)
        if type(self).is_2d_view:
            subcol.row().prop(visualuv, 'texture_alpha', text='Texture Alpha', slider=True)
            subcol.row().prop(visualuv, 'fill_texture', text='Texture Fill')

        # Stretching overlay
        toggle_text = (
            'Enable Stretching'
            if visualuv.operation != props.OperationType.UV_STRETCHING
            else 'Disable Stretching'
        )
        toggle_icon = (
            'HIDE_OFF' if visualuv.operation == props.OperationType.UV_STRETCHING else 'HIDE_ON'
        )

        col = layout.column(align=True)
        row = col.row()
        row.scale_y = 1.2
        row.operator(
            ops.VISUALUV_OT_toggle_stretching.bl_idname, text=toggle_text, icon=toggle_icon
        )
        box = col.box()
        box.enabled = visualuv.operation == props.OperationType.UV_STRETCHING

        box.row().prop(visualuv, 'max_division', text='Stretch Factor', slider=True)
        box.column().prop(visualuv, 'stretch_type', expand=True)

        # UV Normals overlay
        toggle_text = (
            'Enable UV Normals'
            if visualuv.operation != props.OperationType.UV_NORMALS
            else 'Disable UV Normals'
        )
        toggle_icon = (
            'HIDE_OFF' if visualuv.operation == props.OperationType.UV_NORMALS else 'HIDE_ON'
        )

        col = layout.column(align=True)
        row = col.row()
        row.scale_y = 1.2
        row.operator(ops.VISUALUV_OT_toggle_normals.bl_idname, text=toggle_text, icon=toggle_icon)

        # UV Overlapping overlay
        toggle_text = (
            'Enable UV Overlapping'
            if visualuv.operation != props.OperationType.UV_OVERLAP
            else 'Disable UV Overlapping'
        )
        toggle_icon = (
            'HIDE_OFF' if visualuv.operation == props.OperationType.UV_OVERLAP else 'HIDE_ON'
        )

        col = layout.column(align=True)
        row = col.row()
        row.scale_y = 1.2
        row.operator(ops.VISUALUV_OT_toggle_overlap.bl_idname, text=toggle_text, icon=toggle_icon)

        # UV Islands overlay
        toggle_text = (
            'Enable Island Coloring'
            if visualuv.operation != props.OperationType.UV_ISLANDS
            else 'Disable Island Coloring'
        )
        toggle_icon = (
            'HIDE_OFF' if visualuv.operation == props.OperationType.UV_ISLANDS else 'HIDE_ON'
        )

        col = layout.column(align=True)
        row = col.row()
        row.scale_y = 1.2
        row.operator(ops.VISUALUV_OT_toggle_islands.bl_idname, text=toggle_text, icon=toggle_icon)
        box = col.box()
        box.enabled = visualuv.operation == props.OperationType.UV_ISLANDS
        box.prop(visualuv, 'hue_multiply', text='Color Variation')


class OverlayExtraSettingsPanelBase(bpy.types.Panel, VisualUVPanelMixin):
    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return context.active_object is not None and context.active_object.type == 'MESH'

    def draw(self, context: bpy.types.Context) -> None:
        visualuv = context.active_object.visualuv
        layout = self.layout
        is_2d_view = type(self).is_2d_view

        # controls for enabling additional features
        col = layout.column()
        col.prop(visualuv, 'alpha', text='Overlay Opacity', slider=True)
        if is_2d_view:
            col.prop(visualuv, 'overlay_layer', text='Layer', icon='NODE_COMPOSITING')
        col.prop(visualuv, 'show_3D', text='Render 3D Viewport', icon='VIEW3D')
        col.prop(visualuv, 'show_2D', text='Render UV Editor', icon='UV')
        if not is_2d_view:
            col.prop(visualuv, 'show_wire', text='Wireframe', icon='SHADING_WIRE')
            col.prop(visualuv, 'backface_culling', text='Backface Culling', icon='AXIS_SIDE')
        layout.separator(factor=0.1)

        # change color box
        col = layout.column(align=True)
        col.prop(visualuv, 'enable_color_change', text='Color Change', icon='BRUSH_DATA')
        box = col.box()
        box.enabled = visualuv.enable_color_change
        subcol = box.column(align=True)
        subcol.prop(visualuv, 'hue_shift', text='Hue Shift', slider=True)
        subcol.prop(visualuv, 'saturation', text='Saturation', slider=True)
        subcol.prop(visualuv, 'value', text='Value', slider=True)
        layout.separator(factor=0.1)

        if is_2d_view:
            return

        # overlay position box
        col = layout.column(align=True)
        col.prop(visualuv, 'enable_position_change', text='Position Change', icon='OBJECT_ORIGIN')
        box = col.box()
        box.enabled = visualuv.enable_position_change
        box.prop(visualuv, "location_offset", text="")

        # explosion view box
        col = layout.column(align=True)
        col.prop(
            visualuv,
            'enable_explosion_view',
            text='Explosion View',
            icon='MOD_EXPLODE',
            toggle=True,
        )
        box = col.box()
        box.enabled = visualuv.enable_explosion_view
        box.prop(visualuv, 'explosion_offset', text='Explosion Offset', slider=False)


class VisualUVPanel3D(VisualUVRootPanelBase):
    bl_label = "VisualUV Overlays"
    bl_idname = "VISUALUV_PT_uv_tool_menu3d"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'VisualUV'

    def draw(self, context: bpy.types.Context):
        layout = self.layout
        self.draw_ui(layout, context)


ADDON_MODULES.append(VisualUVPanel3D)


class OverlayExtraSettingsPanel3D(OverlayExtraSettingsPanelBase):
    bl_label = "Overlay Extra Settings"
    bl_idname = "VISUALUV_PT_extra_settings3d"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'VisualUV'
    bl_parent_id = VisualUVPanel3D.bl_idname


ADDON_MODULES.append(OverlayExtraSettingsPanel3D)


class VisualUVPanel2D(VisualUVRootPanelBase):
    bl_label = "VisualUV Overlays"
    bl_idname = "VISUALUV_PT_uv_tool_menu2d"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'VisualUV'

    is_2d_view = True

    def draw(self, context: bpy.types.Context):
        layout = self.layout
        self.draw_ui(layout, context)


ADDON_MODULES.append(VisualUVPanel2D)


class OverlayExtraSettingsPanel2D(OverlayExtraSettingsPanelBase):
    bl_label = "Overlay Extra Settings"
    bl_idname = "VISUALUV_PT_extra_settings2d"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'VisualUV'
    bl_parent_id = VisualUVPanel2D.bl_idname

    is_2d_view = True


ADDON_MODULES.append(OverlayExtraSettingsPanel2D)


def register():
    for c in ADDON_MODULES:
        bpy.utils.register_class(c)


def unregister():
    for c in ADDON_MODULES:
        bpy.utils.unregister_class(c)
