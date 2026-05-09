import bpy
import gpu
import mathutils
import mathutils.geometry
import gpu_extras
import gpu_extras.batch
import bpy_extras.mesh_utils

import os
import uuid
import typing

from . import props
from . import shaders
from . import overlay

if typing.TYPE_CHECKING:
    from bpy.stub_internal import rna_enums


ADDON_CLASSES: list[typing.Any] = []

FILE_DIRECTORY = os.path.dirname(os.path.realpath(__file__))
IMG_NAME = "__visualuv_checkers.png"

OVERLAY_HANDLERS: dict[uuid.UUID, typing.Any] = dict()
MODAL_HANDLERS: dict[bpy.types.Object, typing.Any] = dict()


def get_checker_image():
    if bpy.data.images.find(IMG_NAME) == -1:
        return bpy.data.images.load(filepath=os.path.join(FILE_DIRECTORY, IMG_NAME))
    return bpy.data.images[IMG_NAME]


def check_image_remove():
    idx = bpy.data.images.find(IMG_NAME)
    if idx != -1 and not MODAL_HANDLERS:
        img = bpy.data.images[idx]
        bpy.data.images.remove(img)


class VisualUVOperatorMixin:

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        if not context.selected_objects:
            return False
        for obj in context.selected_objects:
            if obj.type != 'MESH':
                return False
            if not obj.data.uv_layers.active:
                return False
        return True


class VISUALUV_OT_update(bpy.types.Operator, VisualUVOperatorMixin):
    bl_idname = "visualuv.update"
    bl_label = "Recalculate"
    bl_description = "Refresh the VisualUV overlay"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context: bpy.types.Context) -> set["rna_enums.OperatorReturnItems"]:
        for obj in context.selected_objects:
            visualuv = obj.visualuv
            if visualuv.enabled:
                visualuv.recalculate = True
                if visualuv.operation == props.OperationType.UV_OVERLAP:
                    context.window_manager.visualuv.select_overlap = True
                if not MODAL_HANDLERS.get(obj):
                    obj.data.update()
                    bpy.ops.visualuv.overlay('INVOKE_DEFAULT')
        return {'FINISHED'}


ADDON_CLASSES.append(VISUALUV_OT_update)


class VISUALUV_OT_toggle_texture(bpy.types.Operator, VisualUVOperatorMixin):
    bl_idname = "visualuv.toggle_texture"
    bl_label = "Toggle Texture overlay"
    bl_description = "Enable/Disable Texture overlay"

    def execute(self, context: bpy.types.Context) -> set["rna_enums.OperatorReturnItems"]:
        obj = context.object
        visualuv = obj.visualuv
        if not visualuv.enabled:
            visualuv.checker_texture = True
            obj.data.update()
            bpy.ops.visualuv.overlay('INVOKE_DEFAULT')
        elif visualuv.operation != props.OperationType.NONE:
            visualuv.checker_texture = not visualuv.checker_texture
        else:
            visualuv.checker_texture = False
        return {'FINISHED'}


ADDON_CLASSES.append(VISUALUV_OT_toggle_texture)


class TogglableOperationOperatorMixin(VisualUVOperatorMixin):

    def toggle_operation(self, context: bpy.types.Context, operation: props.OperationType) -> None:
        active_obj = context.object
        for obj in context.selected_objects:
            visualuv = obj.visualuv
            if not obj.data.uv_layers.active:
                continue
            context.view_layer.objects.active = obj
            if not visualuv.enabled:
                visualuv.operation = operation
                obj.data.update()
                bpy.ops.visualuv.overlay('INVOKE_DEFAULT')
            elif visualuv.operation != operation:
                visualuv.operation = operation
            else:
                visualuv.operation = props.OperationType.NONE
        context.view_layer.objects.active = active_obj


class VISUALUV_OT_toggle_stretching(bpy.types.Operator, TogglableOperationOperatorMixin):
    bl_idname = "visualuv.toggle_stretching"
    bl_label = "Toggle UV Stretching overlay"
    bl_description = "Enable/Disable UV Stretching overlay"

    def execute(self, context: bpy.types.Context) -> set["rna_enums.OperatorReturnItems"]:
        self.toggle_operation(context, props.OperationType.UV_STRETCHING)
        return {'FINISHED'}


ADDON_CLASSES.append(VISUALUV_OT_toggle_stretching)


class VISUALUV_OT_toggle_islands(bpy.types.Operator, TogglableOperationOperatorMixin):
    bl_idname = "visualuv.toggle_islands"
    bl_label = "Toggle Colored UV Islands overlay"
    bl_description = "Enable/Disable Colored UV Islands overlay"

    def execute(self, context: bpy.types.Context) -> set["rna_enums.OperatorReturnItems"]:
        self.toggle_operation(context, props.OperationType.UV_ISLANDS)
        return {'FINISHED'}


ADDON_CLASSES.append(VISUALUV_OT_toggle_islands)


class VISUALUV_OT_toggle_normals(bpy.types.Operator, TogglableOperationOperatorMixin):
    bl_idname = "visualuv.toggle_normals"
    bl_label = "Toggle Flipped UV Normals overlay"
    bl_description = "Enable/Disable UV Normals overlay. Useful for visualizing flipped UVs"

    def execute(self, context: bpy.types.Context) -> set["rna_enums.OperatorReturnItems"]:
        self.toggle_operation(context, props.OperationType.UV_NORMALS)
        return {'FINISHED'}


ADDON_CLASSES.append(VISUALUV_OT_toggle_normals)


class VISUALUV_OT_toggle_overlap(bpy.types.Operator, TogglableOperationOperatorMixin):
    bl_idname = "visualuv.toggle_overlap"
    bl_label = "Toggle Overlapping UVs overlay"
    bl_description = (
        "Enable/Disable Overlapping UVs overlay. This operator requires manual refreshing"
    )

    def execute(self, context: bpy.types.Context) -> set["rna_enums.OperatorReturnItems"]:
        for obj in context.selected_objects:
            visualuv = obj.visualuv
            if visualuv.operation != props.OperationType.UV_OVERLAP and obj.mode == 'EDIT':
                context.window_manager.visualuv.select_overlap = True
        self.toggle_operation(context, props.OperationType.UV_OVERLAP)
        return {'FINISHED'}


ADDON_CLASSES.append(VISUALUV_OT_toggle_overlap)


class VISUALUV_OT_overlay(bpy.types.Operator):
    bl_idname = "visualuv.overlay"
    bl_label = "VisualUV overlay operator"
    bl_description = "Draw VisualUV overlay"
    bl_options = {'REGISTER', 'INTERNAL'}

    def clear_properties(self):
        self.directions = dict()
        self.areas = dict()
        self.angles = dict()
        self.total_lengths = dict()
        self.island_colors = dict()

        self.verts = []
        self.normals = []
        self.uvs = []
        self.vert_directions = []
        self.triangle_inputs = []
        self.uv_colors = []
        self.tex_coords = []

        self.wireframe_coords = []
        self.wireframe_normals = []
        self.wireframe_directions = []

        self.wireframe_vertex_colors = []
        self.wireframe_edge_colors = []
        self.wireframe_face_colors = []
        self.wireframe_seam_colors = []

    def recalculate_info(self, context: bpy.types.Context, obj: bpy.types.Object) -> None:
        visited_edges = dict()
        self.clear_properties()

        if context.window_manager.visualuv.select_overlap and obj.mode == 'EDIT':
            context.window_manager.visualuv.select_overlap = False
            if not bpy.context.tool_settings.use_uv_select_sync:
                bpy.ops.uv.select_overlap()
                for selected_obj in context.selected_objects:
                    selected_obj.visualuv.overlap_recalculate = True

        obj.update_from_editmode()
        depsgraph = context.evaluated_depsgraph_get()
        # this new object might differ from the original, but we only need it for the mesh
        obj = obj.evaluated_get(depsgraph)
        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        # we need the object for its properties, let's revert to the original
        obj = self.invoked_obj
        visualuv = obj.visualuv
        visualuv.recalculate = False
        uv_map_name = mesh.uv_layers.active.name
        active_uv_map = mesh.attributes[uv_map_name].data
        theme_colors = context.preferences.themes["Default"].view_3d

        if visualuv.overlap_recalculate:
            self.label_overlapped(mesh)
            visualuv.overlap_recalculate = False

        if visualuv.operation == props.OperationType.UV_ISLANDS or visualuv.enable_explosion_view:
            self.recalculate_poly_islands(mesh)

        mesh.calc_loop_triangles()

        current_verts = 3 * [ZERO_VECTOR_3D]
        current_normals = 3 * [ZERO_VECTOR_3D]
        current_vert_directions = 3 * [ZERO_VECTOR_3D]
        current_uv_coords = 3 * [ZERO_VECTOR_3D]

        current_wireframe_face_colors = 3 * [ZERO_VECTOR_4D]
        current_wireframe_coords = 6 * [ZERO_VECTOR_3D]
        current_wireframe_normals = 6 * [ZERO_VECTOR_3D]
        current_wireframe_directions = 6 * [ZERO_VECTOR_3D]
        current_wireframe_seam_colors = 6 * [ZERO_VECTOR_4D]
        current_wireframe_edge_colors = 6 * [ZERO_VECTOR_4D]
        current_wireframe_vertex_colors = 6 * [ZERO_VECTOR_4D]

        color_vertex_select = (*theme_colors.vertex_select, 1.0)
        color_vertex = (*theme_colors.vertex, 1.0)
        color_face_selected = theme_colors.face_select
        color_transparent = ZERO_VECTOR_4D
        color_edge_seam = (*theme_colors.seam, 1.0)
        color_edge_select = (*theme_colors.edge_select, 1.0)
        color_edge = (*theme_colors.wire_edit, 1.0)

        for _, triangle in enumerate(mesh.loop_triangles):
            polygon = mesh.polygons[triangle.polygon_index]
            if polygon.hide:
                continue

            if visualuv.enable_explosion_view:
                direction = self.directions[polygon.index][:]
            else:
                direction = ZERO_VECTOR_3D

            for i, loop_index in enumerate(triangle.loops):

                vertex = mesh.vertices[triangle.vertices[i]]
                current_verts[i] = vertex.co
                current_normals[i] = vertex.normal
                current_vert_directions[i] = direction
                # we must keep a copy of UV coordinates, Blender generaly does not keep UV references
                current_uv_coords[i] = mathutils.Vector((*(active_uv_map[loop_index].vector), 0.0))

                current_wireframe_face_colors[i] = (
                    color_face_selected if polygon.select else color_transparent
                )

                if visualuv.show_wire and obj.mode == 'EDIT':

                    # calculate wireframe
                    loop = mesh.loops[loop_index]
                    edge = mesh.edges[loop.edge_index]
                    if not visited_edges.get(loop.edge_index):
                        visited_edges[loop.edge_index] = True
                        for j, vert_index in enumerate(edge.vertices):
                            vertex = mesh.vertices[vert_index]
                            array_index = (i * 2) + j
                            current_wireframe_coords[array_index] = vertex.co
                            current_wireframe_normals[array_index] = vertex.normal
                            current_wireframe_directions[array_index] = direction

                            current_wireframe_vertex_colors[array_index] = (
                                color_vertex_select if vertex.select else color_vertex
                            )
                            current_wireframe_seam_colors[array_index] = (
                                color_edge_seam if edge.use_seam else color_transparent
                            )
                            current_wireframe_edge_colors[array_index] = (
                                color_edge_select if edge.select else color_edge
                            )

            self.wireframe_vertex_colors.extend(current_wireframe_vertex_colors)
            self.wireframe_edge_colors.extend(current_wireframe_edge_colors)
            self.wireframe_seam_colors.extend(current_wireframe_seam_colors)
            self.wireframe_face_colors.extend(current_wireframe_face_colors)

            self.wireframe_coords.extend(current_wireframe_coords)
            self.wireframe_normals.extend(current_wireframe_normals)
            self.wireframe_directions.extend(current_wireframe_directions)

            self.verts.extend(current_verts)
            self.normals.extend(current_normals)
            self.vert_directions.extend(current_vert_directions)

            # get info for the 3D Vieport shader
            current_triangle_input = self.recalc_triangle_input(
                obj, mesh, triangle, current_verts, current_uv_coords
            )

            self.triangle_inputs.extend(current_triangle_input)
            self.tex_coords.extend(current_uv_coords)

            if polygon.select or bpy.context.tool_settings.use_uv_select_sync:
                self.uv_colors.extend(current_triangle_input)
                self.uvs.extend(current_uv_coords)

        overlay.prepare_shader_batches(
            obj,
            visualuv.fill_texture,
            self.verts,
            self.normals,
            self.vert_directions,
            self.triangle_inputs,
            self.tex_coords,
            self.uv_colors,
            self.uvs,
            self.wireframe_coords,
            self.wireframe_normals,
            self.wireframe_directions,
            self.wireframe_vertex_colors,
            self.wireframe_edge_colors,
            self.wireframe_seam_colors,
            self.wireframe_face_colors,
        )

    def modal(
        self, context: bpy.types.Context, event: bpy.types.Event
    ) -> set["rna_enums.OperatorReturnItems"]:
        try:
            obj = self.invoked_obj
            visualuv = obj.visualuv
            if not visualuv.enabled:
                MODAL_HANDLERS.pop(obj, None)
                check_image_remove()
                return {'FINISHED'}
        except ReferenceError:
            MODAL_HANDLERS.pop(obj, None)
            check_image_remove()
            return {'FINISHED'}

        for area in bpy.context.screen.areas:
            if area.type == 'IMAGE_EDITOR' or area.type == 'VIEW_3D':
                area.tag_redraw()

        self.check_image_exists()
        if (
            visualuv.auto_update
            and event.value in ('RELEASE', 'CLICK')
            and event.value_prev not in ('RELEASE', 'CLICK')
        ):
            visualuv.recalculate = True
            return {'PASS_THROUGH'}

        if visualuv.recalculate:
            self.recalculate_info(context, obj)
        return {'PASS_THROUGH'}

    def invoke(
        self, context: bpy.types.Context, event: bpy.types.Event
    ) -> set["rna_enums.OperatorReturnItems"]:
        self.invoked_obj = context.object
        obj = self.invoked_obj
        self.check_image_exists()
        self.recalculate_info(context, obj)
        create_overlay_3d(self.draw_overlay)
        create_overlay_2d(self.draw_overlay_uv)
        MODAL_HANDLERS[obj] = self
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def check_image_exists(self):
        visualuv = self.invoked_obj.visualuv
        if not visualuv.image:
            visualuv.image = get_checker_image()


ADDON_CLASSES.append(VISUALUV_OT_overlay)


def register():
    for c in ADDON_CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in ADDON_CLASSES:
        bpy.utils.unregister_class(c)
