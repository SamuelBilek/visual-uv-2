import bpy
import gpu
import mathutils
import mathutils.geometry
import gpu_extras
import gpu_extras.batch
from bpy_extras import mesh_utils

import os
import uuid
import typing

from . import props
from . import shaders

if typing.TYPE_CHECKING:
    from bpy.stub_internal import rna_enums


ADDON_CLASSES: list[typing.Any] = []


COLOR_BLUE = 2.0 / 3.0
COLOR_RED = 1.0
COLOR_NEGATIVE = -1.0
HSV_HUE_MULTIPLY_DEFAULT = 1.0
HSV_HUE_SHIFT_DEFAULT = 0.0
HSV_SATURATION_DEFAULT = 1.0
HSV_VALUE_DEFAULT = 0.8
HSV_MIN_HUE = 0.0
HSV_MAX_HUE = 1.0

VERTEX_OFFSET = 0.0035
WIREFRAME_OFFSET_FACE = 0.005
WIREFRAME_OFFSET = 0.007
POSITION_OFFSET_DEFAULT = 0.0
EXPLOSION_OFFSET_DEFAULT = 0.0
ZERO_VECTOR_3D = mathutils.Vector()
ZERO_VECTOR_4D = mathutils.Vector((0.0, 0.0, 0.0, 0.0))

PLANE_VERTICES = ((0, 1), (1, 1), (0, 0), (0, 0), (1, 1), (1, 0))

ENABLED = 1
DISABLED = 0

EMPTY = 0.0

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


def create_overlay_3d(draw_function: typing.Callable[..., typing.Any]) -> None:
    key_handler_3d = uuid.uuid4()
    OVERLAY_HANDLERS[key_handler_3d] = bpy.types.SpaceView3D.draw_handler_add(
        draw_function, (key_handler_3d,), 'WINDOW', 'POST_VIEW'
    )


def create_overlay_2d(draw_function: typing.Callable[..., typing.Any]):
    key_handler_2d = uuid.uuid4()
    OVERLAY_HANDLERS[key_handler_2d] = bpy.types.SpaceImageEditor.draw_handler_add(
        draw_function, (key_handler_2d,), 'WINDOW', 'POST_VIEW'
    )


def remove_overlay_3d(handler_key: uuid.UUID) -> None:
    handler = OVERLAY_HANDLERS.pop(handler_key, None)
    if handler:
        bpy.types.SpaceView3D.draw_handler_remove(handler, 'WINDOW')


def remove_overlay_2d(handler_key: uuid.UUID) -> None:
    handler = OVERLAY_HANDLERS.pop(handler_key, None)
    if handler:
        bpy.types.SpaceImageEditor.draw_handler_remove(handler, 'WINDOW')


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

    def recalculate_poly_islands(self, mesh: bpy.types.Mesh) -> None:
        obj = self.invoked_obj
        visualuv = obj.visualuv
        islands = mesh_utils.mesh_linked_uv_islands(mesh)
        color_value = HSV_MIN_HUE
        island_count = len(islands)
        if not island_count:
            return
        step = HSV_MAX_HUE / island_count
        object_location = mathutils.Vector(obj.location)
        for island in islands:
            island_center = mathutils.Vector()
            color_value += step
            for polygon_index in island:
                island_center += mathutils.Vector(mesh.polygons[polygon_index].center)
                self.island_colors[polygon_index] = mathutils.Vector((color_value, 0.0))
            island_center = island_center / len(island)
            if not visualuv.enable_explosion_view:
                continue
            direction = island_center - object_location
            if direction == mathutils.Vector():
                direction = mathutils.Vector((0.0, 0.0, 1.0))
            else:
                direction = direction.normalized()
            for polygon_index in island:
                self.directions[polygon_index] = direction

    def label_overlapped(self, mesh: bpy.types.Mesh) -> None:
        self.overlapped_polygons = dict()
        for polygon in mesh.polygons:
            is_selected = True
            uv_layer_name = mesh.uv_layers.active.name
            select_attr = mesh.attributes[".uv_select_vert"]
            for loop_index in polygon.loop_indices:
                if not select_attr.data[loop_index].value:
                    is_selected = False
            if is_selected:
                self.overlapped_polygons[polygon.index] = True

    def calc_uv_island_colors(self, triangle: bpy.types.MeshLoopTriangle) -> list[mathutils.Vector]:
        color = self.island_colors[triangle.polygon_index]
        return 3 * [color]

    def recalculate_uv_normals(self, uv_coords: list[mathutils.Vector]) -> list[mathutils.Vector]:
        color = COLOR_BLUE if mathutils.geometry.normal(uv_coords).z >= 0.0 else COLOR_RED
        return 3 * [mathutils.Vector((color, 0.0))]

    def recalculate_uv_overlap(
        self, triangle: bpy.types.MeshLoopTriangle
    ) -> list[mathutils.Vector]:
        if hasattr(self, 'overlapped_polygons') and self.overlapped_polygons.get(
            triangle.polygon_index
        ):
            return 3 * [mathutils.Vector((COLOR_BLUE, 0.0))]
        return 3 * [mathutils.Vector((COLOR_NEGATIVE, 0.0))]

    def recalculate_stretching(
        self,
        triangle: bpy.types.MeshLoopTriangle,
        triangle_coords: list[mathutils.Vector],
        uv_coords: list[mathutils.Vector],
    ) -> list[mathutils.Vector]:
        visualuv = self.invoked_obj.visualuv
        if visualuv.stretch_type == props.StretchType.ANGLES:
            return self.recalculate_angle_stretching(triangle, triangle_coords, uv_coords)
        elif visualuv.stretch_type == props.StretchType.AREA:
            return self.recalculate_area_stretching(triangle, triangle_coords, uv_coords)
        else:
            return self.recalculate_edge_length_stretching(triangle, triangle_coords, uv_coords)

    def recalculate_area_stretching(
        self,
        triangle: bpy.types.MeshLoopTriangle,
        triangle_coords: list[mathutils.Vector],
        uv_coords: list[mathutils.Vector],
    ) -> list[mathutils.Vector]:
        triangle_directions = [
            (v1 - v0) for v0, v1 in zip(triangle_coords, triangle_coords[1:] + triangle_coords[0:1])
        ]
        triangle_directions_normalized = [v.normalized() for v in triangle_directions]
        triangle_sides = mathutils.Vector(v.length for v in triangle_directions).normalized()
        uv_directions = [(v1 - v0) for v0, v1 in zip(uv_coords, uv_coords[1:] + uv_coords[0:1])]
        uv_directions_normalized = [v.normalized() for v in uv_directions]
        uv_sides = mathutils.Vector(v.length for v in uv_directions).normalized()

        normalized_uv_coords = []
        normalized_triangle_coords = []
        uv_co = mathutils.Vector()
        tri_co = mathutils.Vector()
        for i, _ in enumerate(triangle.vertices):
            uv_co += uv_sides[i] * uv_directions_normalized[i]
            tri_co += triangle_sides[i] * uv_directions_normalized[i]
            normalized_uv_coords.append(uv_co.copy())
            normalized_triangle_coords.append(tri_co.copy())

        triangle_area = mathutils.geometry.area_tri(*normalized_triangle_coords)
        uv_area = mathutils.geometry.area_tri(*normalized_uv_coords)
        key = triangle.polygon_index

        if self.areas.get(key):
            area_input = self.areas.get(key)
            area_input.x += triangle_area
            area_input.y += uv_area
        else:
            area_input = mathutils.Vector((triangle_area, uv_area))
            self.areas[key] = area_input
        return 3 * [area_input]

    def recalculate_edge_length_stretching(
        self,
        triangle: bpy.types.MeshLoopTriangle,
        triangle_coords: list[mathutils.Vector],
        uv_coords: list[mathutils.Vector],
    ) -> list[mathutils.Vector]:
        triangle_vec = mathutils.Vector(
            (v1 - v0).length
            for v0, v1 in zip(triangle_coords, triangle_coords[1:] + triangle_coords[0:1])
        ).normalized()
        uv_vec = mathutils.Vector(
            (v1 - v0).length for v0, v1 in zip(uv_coords, uv_coords[1:] + uv_coords[0:1])
        ).normalized()

        key = triangle.polygon_index
        length_input = self.total_lengths.get(key)
        if not length_input:
            length_input = mathutils.Vector((0.0, 1.0))
        for length, uv_length in zip(triangle_vec, uv_vec):
            if length == 0.0 or uv_length == 0.0:
                division = 0.0
            else:
                division = length / uv_length if length > uv_length else uv_length / length
            length_input.x = (length_input.x + division) / 2.0
        self.total_lengths[key] = length_input
        return 3 * [length_input]

    def recalculate_angle_stretching(
        self,
        triangle: bpy.types.MeshLoopTriangle,
        triangle_coords: list[mathutils.Vector],
        uv_coords: list[mathutils.Vector],
    ) -> list[mathutils.Vector]:
        tri_angles = self.get_angles(*triangle_coords)
        uv_angles = self.get_angles(*uv_coords)

        output = []
        for i, vert_index in enumerate(triangle.vertices):
            tri_angle = tri_angles[i]
            uv_angle = uv_angles[i]
            key = (vert_index, triangle.polygon_index)
            if self.angles.get(key):
                angle_input = self.angles.get(key)
                angle_input.x += tri_angle
                angle_input.y += uv_angle
            else:
                angle_input = mathutils.Vector((tri_angle, uv_angle))
                self.angles[key] = angle_input
            output.append(angle_input)
        return output

    def get_angles(self, vert1: mathutils.Vector, vert2: mathutils.Vector, vert3: mathutils.Vector):
        edge1 = vert2 - vert1
        edge2 = vert3 - vert1
        angle1 = 0.0 if edge1.length == 0.0 or edge2.length == 0.0 else edge1.angle(edge2)

        edge1 = vert3 - vert2
        edge2 = vert1 - vert2
        angle2 = 0.0 if edge1.length == 0.0 or edge2.length == 0.0 else edge1.angle(edge2)

        edge1 = vert1 - vert3
        edge2 = vert2 - vert3
        angle3 = 0.0 if edge1.length == 0.0 or edge2.length == 0.0 else edge1.angle(edge2)

        return angle1, angle2, angle3

    def recalc_triangle_input(
        self,
        obj: bpy.types.Object,
        mesh: bpy.types.Mesh,
        triangle: bpy.types.MeshLoopTriangle,
        triangle_coords: list[mathutils.Vector],
        uv_coords: list[mathutils.Vector],
    ) -> list[mathutils.Vector]:
        visualuv = obj.visualuv

        if visualuv.operation == props.OperationType.UV_ISLANDS:
            return self.calc_uv_island_colors(triangle)
        elif visualuv.operation == props.OperationType.UV_STRETCHING:
            return self.recalculate_stretching(triangle, triangle_coords, uv_coords)
        elif visualuv.operation == props.OperationType.UV_NORMALS:
            return self.recalculate_uv_normals(uv_coords)
        elif (
            visualuv.operation == props.OperationType.UV_OVERLAP and self.invoked_obj.mode == 'EDIT'
        ):
            return self.recalculate_uv_overlap(triangle)
        return 3 * [mathutils.Vector((COLOR_NEGATIVE, EMPTY))]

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
        self.input = []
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

        verts = 3 * [ZERO_VECTOR_3D]
        normals = 3 * [ZERO_VECTOR_3D]
        vert_directions = 3 * [ZERO_VECTOR_3D]
        uv_coords = 3 * [ZERO_VECTOR_3D]

        wireframe_face_colors = 3 * [ZERO_VECTOR_4D]
        wireframe_coords = 6 * [ZERO_VECTOR_3D]
        wireframe_normals = 6 * [ZERO_VECTOR_3D]
        wireframe_directions = 6 * [ZERO_VECTOR_3D]
        wireframe_seam_colors = 6 * [ZERO_VECTOR_4D]
        wireframe_edge_colors = 6 * [ZERO_VECTOR_4D]
        wireframe_vertex_colors = 6 * [ZERO_VECTOR_4D]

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
                verts[i] = vertex.co
                normals[i] = vertex.normal
                vert_directions[i] = direction
                # we must keep a copy of UV coordinates, Blender generaly does not keep UV references
                uv_coords[i] = mathutils.Vector((*(active_uv_map[loop_index].vector), 0.0))

                wireframe_face_colors[i] = (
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
                            wireframe_coords[array_index] = vertex.co
                            wireframe_normals[array_index] = vertex.normal
                            wireframe_directions[array_index] = direction

                            wireframe_vertex_colors[array_index] = (
                                color_vertex_select if vertex.select else color_vertex
                            )
                            wireframe_seam_colors[array_index] = (
                                color_edge_seam if edge.use_seam else color_transparent
                            )
                            wireframe_edge_colors[array_index] = (
                                color_edge_select if edge.select else color_edge
                            )

            self.wireframe_vertex_colors.extend(wireframe_vertex_colors)
            self.wireframe_edge_colors.extend(wireframe_edge_colors)
            self.wireframe_seam_colors.extend(wireframe_seam_colors)
            self.wireframe_face_colors.extend(wireframe_face_colors)

            self.wireframe_coords.extend(wireframe_coords)
            self.wireframe_normals.extend(wireframe_normals)
            self.wireframe_directions.extend(wireframe_directions)

            self.verts.extend(verts)
            self.normals.extend(normals)
            self.vert_directions.extend(vert_directions)

            # get info for the 3D Vieport shader
            triangle_input = self.recalc_triangle_input(obj, mesh, triangle, verts, uv_coords)

            self.input.extend(triangle_input)
            self.tex_coords.extend(uv_coords)

            if polygon.select or bpy.context.tool_settings.use_uv_select_sync:
                self.uv_colors.extend(triangle_input)
                self.uvs.extend(uv_coords)

        self.prepare_shader_batches(obj)

    def prepare_shader_batches(self, obj: bpy.types.Object) -> None:
        visualuv = obj.visualuv
        uv_vertices = self.uvs if not visualuv.fill_texture else PLANE_VERTICES

        # batch UV Editor

        self.batch_texture = gpu_extras.batch.batch_for_shader(
            shaders.SHADER_TEXTURE_2D, 'TRIS', {"position": uv_vertices}
        )

        self.batch_2d = gpu_extras.batch.batch_for_shader(
            shaders.SHADER_2D, 'TRIS', {"position": self.uvs, "input": self.uv_colors}
        )

        # prepare mesh buffers
        mesh_buffer_size = len(self.verts)

        verts_format = gpu.types.GPUVertFormat()
        verts_format.attr_add(id="position", comp_type='F32', len=3, fetch_mode='FLOAT')
        verts_vbo = gpu.types.GPUVertBuf(verts_format, mesh_buffer_size)
        verts_vbo.attr_fill("position", self.verts)

        normals_format = gpu.types.GPUVertFormat()
        normals_format.attr_add(id="normal", comp_type='F32', len=3, fetch_mode='FLOAT')
        normals_vbo = gpu.types.GPUVertBuf(normals_format, mesh_buffer_size)
        normals_vbo.attr_fill("normal", self.normals)

        inputs_format = gpu.types.GPUVertFormat()
        inputs_format.attr_add(id="input", comp_type='F32', len=2, fetch_mode='FLOAT')
        inputs_vbo = gpu.types.GPUVertBuf(inputs_format, mesh_buffer_size)
        inputs_vbo.attr_fill("input", self.input)

        directions_format = gpu.types.GPUVertFormat()
        directions_format.attr_add(id="direction", comp_type='F32', len=3, fetch_mode='FLOAT')
        directions_vbo = gpu.types.GPUVertBuf(directions_format, mesh_buffer_size)
        directions_vbo.attr_fill("direction", self.vert_directions)

        uvs_format = gpu.types.GPUVertFormat()
        uvs_format.attr_add(id="uv", comp_type='F32', len=3, fetch_mode='FLOAT')
        uvs_vbo = gpu.types.GPUVertBuf(uvs_format, mesh_buffer_size)
        uvs_vbo.attr_fill("uv", self.tex_coords)

        self.batch_3d = gpu.types.GPUBatch(type='TRIS', buf=verts_vbo)
        self.batch_3d.vertbuf_add(normals_vbo)
        self.batch_3d.vertbuf_add(inputs_vbo)
        self.batch_3d.vertbuf_add(directions_vbo)
        self.batch_3d.vertbuf_add(uvs_vbo)

        # prepare wireframe buffers
        wireframe_buffer_size = len(self.wireframe_coords)

        wireframe_color_format = gpu.types.GPUVertFormat()
        wireframe_color_format.attr_add(id="color", comp_type='F32', len=4, fetch_mode='FLOAT')
        wireframe_vertex_colors_vbo = gpu.types.GPUVertBuf(
            wireframe_color_format, wireframe_buffer_size
        )
        wireframe_vertex_colors_vbo.attr_fill("color", self.wireframe_vertex_colors)

        wireframe_edge_colors_vbo = gpu.types.GPUVertBuf(
            wireframe_color_format, wireframe_buffer_size
        )
        wireframe_edge_colors_vbo.attr_fill("color", self.wireframe_edge_colors)

        wireframe_seam_colors_vbo = gpu.types.GPUVertBuf(
            wireframe_color_format, wireframe_buffer_size
        )
        wireframe_seam_colors_vbo.attr_fill("color", self.wireframe_seam_colors)

        wireframe_coords_format = gpu.types.GPUVertFormat()
        wireframe_coords_format.attr_add(id="position", comp_type='F32', len=3, fetch_mode='FLOAT')
        wireframe_coords_vbo = gpu.types.GPUVertBuf(wireframe_coords_format, wireframe_buffer_size)
        wireframe_coords_vbo.attr_fill("position", self.wireframe_coords)

        wireframe_normals_format = gpu.types.GPUVertFormat()
        wireframe_normals_format.attr_add(id="normal", comp_type='F32', len=3, fetch_mode='FLOAT')
        wireframe_normals_vbo = gpu.types.GPUVertBuf(
            wireframe_normals_format, wireframe_buffer_size
        )
        wireframe_normals_vbo.attr_fill("normal", self.wireframe_normals)

        wireframe_directions_format = gpu.types.GPUVertFormat()
        wireframe_directions_format.attr_add(
            id="direction", comp_type='F32', len=3, fetch_mode='FLOAT'
        )
        wireframe_directions_vbo = gpu.types.GPUVertBuf(
            wireframe_directions_format, wireframe_buffer_size
        )
        wireframe_directions_vbo.attr_fill("direction", self.wireframe_directions)

        wireframe_face_color_format = gpu.types.GPUVertFormat()
        wireframe_face_color_format.attr_add(id="color", comp_type='F32', len=4, fetch_mode='FLOAT')
        wireframe_face_colors_colors_vbo = gpu.types.GPUVertBuf(
            wireframe_face_color_format, mesh_buffer_size
        )
        wireframe_face_colors_colors_vbo.attr_fill("color", self.wireframe_face_colors)

        # batch wireframe faces
        self.batch_wireframe_face = gpu.types.GPUBatch(type='TRIS', buf=verts_vbo)
        self.batch_wireframe_face.vertbuf_add(normals_vbo)
        self.batch_wireframe_face.vertbuf_add(directions_vbo)
        self.batch_wireframe_face.vertbuf_add(wireframe_face_colors_colors_vbo)

        # batch wireframe vertices
        self.batch_wireframe_vertex = gpu.types.GPUBatch(type='POINTS', buf=wireframe_coords_vbo)
        self.batch_wireframe_vertex.vertbuf_add(wireframe_normals_vbo)
        self.batch_wireframe_vertex.vertbuf_add(wireframe_directions_vbo)
        self.batch_wireframe_vertex.vertbuf_add(wireframe_vertex_colors_vbo)

        self.batch_wireframe_vertex_lines = gpu.types.GPUBatch(
            type='LINES', buf=wireframe_coords_vbo
        )
        self.batch_wireframe_vertex_lines.vertbuf_add(wireframe_normals_vbo)
        self.batch_wireframe_vertex_lines.vertbuf_add(wireframe_directions_vbo)
        self.batch_wireframe_vertex_lines.vertbuf_add(wireframe_vertex_colors_vbo)

        # batch wireframe edges
        self.batch_wireframe_edge = gpu.types.GPUBatch(type='LINES', buf=wireframe_coords_vbo)
        self.batch_wireframe_edge.vertbuf_add(wireframe_normals_vbo)
        self.batch_wireframe_edge.vertbuf_add(wireframe_directions_vbo)
        self.batch_wireframe_edge.vertbuf_add(wireframe_edge_colors_vbo)

        # batch wireframe seams
        self.batch_wireframe_seam = gpu.types.GPUBatch(type='LINES', buf=wireframe_coords_vbo)
        self.batch_wireframe_seam.vertbuf_add(wireframe_normals_vbo)
        self.batch_wireframe_seam.vertbuf_add(wireframe_directions_vbo)
        self.batch_wireframe_seam.vertbuf_add(wireframe_seam_colors_vbo)

    def draw_overlay_uv(self, handler_key: uuid.UUID) -> None:
        context = bpy.context
        try:
            obj = self.invoked_obj
            visualuv = obj.visualuv
            if not visualuv.enabled:
                remove_overlay_2d(handler_key)
                return
        except ReferenceError:
            remove_overlay_2d(handler_key)
            return

        if context.space_data.mode != 'UV':
            return
        if not visualuv.show_2D:
            return
        if not obj.select_get():
            return
        if obj.mode != 'EDIT':
            return

        texture = gpu.texture.from_image(visualuv.image)
        # Prepare texture shader for drawing
        # Create float buffer with padding => final size has to be multiple of vec4
        args = (visualuv.texture_scale, visualuv.texture_alpha, visualuv.overlay_layer, EMPTY)

        buf_tex2d = gpu.types.Buffer('FLOAT', len(args), args)
        ubo_tex2d = gpu.types.GPUUniformBuf(buf_tex2d)
        shaders.SHADER_TEXTURE_2D.uniform_block("ubo_tex2d", ubo_tex2d)
        shaders.SHADER_TEXTURE_2D.uniform_sampler("image", texture)

        if visualuv.checker_texture and obj is bpy.context.object:
            gpu.state.depth_test_set('LESS_EQUAL')
            gpu.state.blend_set('ALPHA')
            self.batch_texture.draw(shaders.SHADER_TEXTURE_2D)

        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')

        if visualuv.checker_texture and visualuv.operation == props.OperationType.NONE:
            return

        # Prepare 2D shader for drawing
        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.blend_set('ALPHA')

        hue_multiply = (
            visualuv.hue_multiply
            if visualuv.operation == props.OperationType.UV_ISLANDS
            else HSV_HUE_MULTIPLY_DEFAULT
        )
        hue_shift = visualuv.hue_shift if visualuv.enable_color_change else HSV_HUE_SHIFT_DEFAULT
        saturation = visualuv.saturation if visualuv.enable_color_change else HSV_SATURATION_DEFAULT
        value = visualuv.value if visualuv.enable_color_change else HSV_VALUE_DEFAULT
        max_division = (
            visualuv.max_division
            if visualuv.operation == props.OperationType.UV_STRETCHING
            else EMPTY
        )

        # Create float buffer with padding => final size has to be multiple of vec4
        args = (
            hue_shift,
            hue_multiply,
            saturation,
            value,
            visualuv.alpha,
            visualuv.overlay_layer,
            max_division,
            EMPTY,
            EMPTY,
            EMPTY,
            EMPTY,
            EMPTY,
        )

        buf_color = gpu.types.Buffer('FLOAT', len(args), args)
        ubo_color = gpu.types.GPUUniformBuf(buf_color)
        shaders.SHADER_2D.uniform_block("ubo_color", ubo_color)
        self.batch_2d.draw(shaders.SHADER_2D)

        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')

    def draw_overlay(self, handler_key: uuid.UUID) -> None:
        try:
            obj = self.invoked_obj
            visualuv = obj.visualuv
            if not visualuv.enabled:
                remove_overlay_3d(handler_key)
                return
        except ReferenceError:
            remove_overlay_3d(handler_key)
            return

        if not visualuv.show_3D:
            return
        if visualuv.backface_culling:
            gpu.state.face_culling_set('BACK')
        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.blend_set('NONE')

        texture = gpu.texture.from_image(visualuv.image)
        # Prepare 3D shader for drawing
        shaders.SHADER_3D.uniform_float(
            "viewProjectionMatrix", bpy.context.region_data.perspective_matrix
        )
        shaders.SHADER_3D.uniform_float("worldMatrix", obj.matrix_world)

        hue_multiply = (
            visualuv.hue_multiply
            if visualuv.operation == props.OperationType.UV_ISLANDS
            else HSV_HUE_MULTIPLY_DEFAULT
        )
        hue_shift = visualuv.hue_shift if visualuv.enable_color_change else HSV_HUE_SHIFT_DEFAULT
        saturation = visualuv.saturation if visualuv.enable_color_change else HSV_SATURATION_DEFAULT
        value = visualuv.value if visualuv.enable_color_change else HSV_VALUE_DEFAULT
        alpha = visualuv.alpha

        scale_factor = visualuv.texture_scale
        tex_enabled = ENABLED if visualuv.checker_texture else DISABLED
        tex_only = (
            ENABLED
            if visualuv.checker_texture and visualuv.operation == props.OperationType.NONE
            else DISABLED
        )

        x_offset = (
            visualuv.location_offset.x
            if visualuv.enable_position_change
            else POSITION_OFFSET_DEFAULT
        )
        y_offset = (
            visualuv.location_offset.y
            if visualuv.enable_position_change
            else POSITION_OFFSET_DEFAULT
        )
        z_offset = (
            visualuv.location_offset.z
            if visualuv.enable_position_change
            else POSITION_OFFSET_DEFAULT
        )
        explosion_offset = (
            visualuv.explosion_offset
            if visualuv.enable_explosion_view
            else EXPLOSION_OFFSET_DEFAULT
        )

        max_division = (
            visualuv.max_division
            if visualuv.operation == props.OperationType.UV_STRETCHING
            else EMPTY
        )

        # Create float buffer with padding => final size has to be multiple of vec4
        args = (
            hue_shift,
            hue_multiply,
            saturation,
            value,
            alpha,
            scale_factor,
            tex_enabled,
            tex_only,
            VERTEX_OFFSET,
            x_offset,
            y_offset,
            z_offset,
            explosion_offset,
            max_division,
            EMPTY,
            EMPTY,
        )

        buf_3d = gpu.types.Buffer('FLOAT', len(args), args)
        ubo_3d = gpu.types.GPUUniformBuf(buf_3d)
        shaders.SHADER_3D.uniform_block("ubo_3d", ubo_3d)
        shaders.SHADER_3D.uniform_sampler("image", texture)
        self.batch_3d.draw(shaders.SHADER_3D)

        # # Prepare wireframe shader for drawing
        if obj.mode == 'EDIT' and visualuv.show_wire:
            gpu.state.depth_test_set('LESS_EQUAL')
            gpu.state.blend_set('ALPHA')

            shaders.SHADER_WIREFRAME.uniform_float(
                "viewProjectionMatrix", bpy.context.region_data.perspective_matrix
            )
            shaders.SHADER_WIREFRAME.uniform_float("worldMatrix", obj.matrix_world)

            # Create float buffer with padding => final size has to be multiple of vec4
            wireframe_args = (
                x_offset,
                y_offset,
                z_offset,
                explosion_offset,
                WIREFRAME_OFFSET,
                EMPTY,
                EMPTY,
                EMPTY,
            )

            buf_wire = gpu.types.Buffer('FLOAT', len(wireframe_args), wireframe_args)
            ubo_wire = gpu.types.GPUUniformBuf(buf_wire)
            shaders.SHADER_WIREFRAME.uniform_block("ubo_wire", ubo_wire)

            gpu.state.line_width_set(6)
            self.batch_wireframe_seam.draw(shaders.SHADER_WIREFRAME)
            gpu.state.line_width_set(4)

            # Create float buffer with padding => final size has to be multiple of vec4
            # Face wireframe has different offset than the rest
            wireframe_args = (
                x_offset,
                y_offset,
                z_offset,
                explosion_offset,
                WIREFRAME_OFFSET_FACE,
                EMPTY,
                EMPTY,
                EMPTY,
            )

            buf_wire = gpu.types.Buffer('FLOAT', len(wireframe_args), wireframe_args)
            ubo_wire = gpu.types.GPUUniformBuf(buf_wire)
            shaders.SHADER_WIREFRAME.uniform_block("ubo_wire", ubo_wire)

            self.batch_wireframe_face.draw(shaders.SHADER_WIREFRAME)
            gpu.state.line_width_set(1)

            #  wireframe edges are visibile all the time if wirefrime is enabled
            self.batch_wireframe_edge.draw(shaders.SHADER_WIREFRAME)

            # draws wireframe vertices only if vertex selection mode is enabled
            vertex_select_mode = bpy.context.tool_settings.mesh_select_mode[0]
            if vertex_select_mode:
                gpu.state.point_size_set(4)
                self.batch_wireframe_vertex.draw(shaders.SHADER_WIREFRAME)
                self.batch_wireframe_vertex_lines.draw(shaders.SHADER_WIREFRAME)

        gpu.state.point_size_set(1)
        gpu.state.line_width_set(1)
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')

        if visualuv.backface_culling:
            gpu.state.face_culling_set('NONE')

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
