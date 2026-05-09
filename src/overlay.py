import bpy
import mathutils
import gpu
import gpu_extras
import gpu_extras.batch
from . import utils
from . import props
from . import shaders

BATCHES_TEXTURE: dict[str, gpu.types.GPUBatch] = {}
BATCHES_2D: dict[str, gpu.types.GPUBatch] = {}
BATCHES_3D: dict[str, gpu.types.GPUBatch] = {}

BATCHES_WIREFRAME_FACE: dict[str, gpu.types.GPUBatch] = {}
BATCHES_WIREFRAME_VERTEX: dict[str, gpu.types.GPUBatch] = {}
BATCHES_WIREFRAME_VERTEX_LINES: dict[str, gpu.types.GPUBatch] = {}
BATCHES_WIREFRAME_EDGE: dict[str, gpu.types.GPUBatch] = {}
BATCHES_WIREFRAME_SEAM: dict[str, gpu.types.GPUBatch] = {}


def prepare_shader_batches(
    obj: bpy.types.Object,
    fill_texture: bool,
    uvs: list[mathutils.Vector],
    uv_colors: list[mathutils.Vector],
    verts: list[mathutils.Vector],
    normals: list[mathutils.Vector],
    inputs: list[mathutils.Vector],
    vert_directions: list[mathutils.Vector],
    tex_coords: list[mathutils.Vector],
    wireframe_coords: list[mathutils.Vector],
    wireframe_normals: list[mathutils.Vector],
    wireframe_directions: list[mathutils.Vector],
    wireframe_vertex_colors: list[mathutils.Vector],
    wireframe_edge_colors: list[mathutils.Vector],
    wireframe_seam_colors: list[mathutils.Vector],
    wireframe_face_colors: list[mathutils.Vector],
) -> None:
    uv_vertices = uvs if not fill_texture else utils.PLANE_VERTICES

    # batch UV Editor

    BATCHES_TEXTURE[obj.name] = gpu_extras.batch.batch_for_shader(
        shaders.SHADER_TEXTURE_2D, 'TRIS', {"position": uv_vertices}
    )

    BATCHES_2D[obj.name] = gpu_extras.batch.batch_for_shader(
        shaders.SHADER_2D, 'TRIS', {"position": uvs, "input": uv_colors}
    )

    # prepare mesh buffers
    mesh_buffer_size = len(verts)

    verts_format = gpu.types.GPUVertFormat()
    verts_format.attr_add(id="position", comp_type='F32', len=3, fetch_mode='FLOAT')
    verts_vbo = gpu.types.GPUVertBuf(verts_format, mesh_buffer_size)
    verts_vbo.attr_fill("position", verts)

    normals_format = gpu.types.GPUVertFormat()
    normals_format.attr_add(id="normal", comp_type='F32', len=3, fetch_mode='FLOAT')
    normals_vbo = gpu.types.GPUVertBuf(normals_format, mesh_buffer_size)
    normals_vbo.attr_fill("normal", normals)

    inputs_format = gpu.types.GPUVertFormat()
    inputs_format.attr_add(id="input", comp_type='F32', len=2, fetch_mode='FLOAT')
    inputs_vbo = gpu.types.GPUVertBuf(inputs_format, mesh_buffer_size)
    inputs_vbo.attr_fill("input", inputs)

    directions_format = gpu.types.GPUVertFormat()
    directions_format.attr_add(id="direction", comp_type='F32', len=3, fetch_mode='FLOAT')
    directions_vbo = gpu.types.GPUVertBuf(directions_format, mesh_buffer_size)
    directions_vbo.attr_fill("direction", vert_directions)

    uvs_format = gpu.types.GPUVertFormat()
    uvs_format.attr_add(id="uv", comp_type='F32', len=3, fetch_mode='FLOAT')
    uvs_vbo = gpu.types.GPUVertBuf(uvs_format, mesh_buffer_size)
    uvs_vbo.attr_fill("uv", tex_coords)

    batch_3d = gpu.types.GPUBatch(type='TRIS', buf=verts_vbo)
    batch_3d.vertbuf_add(normals_vbo)
    batch_3d.vertbuf_add(inputs_vbo)
    batch_3d.vertbuf_add(directions_vbo)
    batch_3d.vertbuf_add(uvs_vbo)
    BATCHES_3D[obj.name] = batch_3d

    # prepare wireframe buffers
    wireframe_buffer_size = len(wireframe_coords)

    wireframe_color_format = gpu.types.GPUVertFormat()
    wireframe_color_format.attr_add(id="color", comp_type='F32', len=4, fetch_mode='FLOAT')
    wireframe_vertex_colors_vbo = gpu.types.GPUVertBuf(
        wireframe_color_format, wireframe_buffer_size
    )
    wireframe_vertex_colors_vbo.attr_fill("color", wireframe_vertex_colors)

    wireframe_edge_colors_vbo = gpu.types.GPUVertBuf(wireframe_color_format, wireframe_buffer_size)
    wireframe_edge_colors_vbo.attr_fill("color", wireframe_edge_colors)

    wireframe_seam_colors_vbo = gpu.types.GPUVertBuf(wireframe_color_format, wireframe_buffer_size)
    wireframe_seam_colors_vbo.attr_fill("color", wireframe_seam_colors)

    wireframe_coords_format = gpu.types.GPUVertFormat()
    wireframe_coords_format.attr_add(id="position", comp_type='F32', len=3, fetch_mode='FLOAT')
    wireframe_coords_vbo = gpu.types.GPUVertBuf(wireframe_coords_format, wireframe_buffer_size)
    wireframe_coords_vbo.attr_fill("position", wireframe_coords)

    wireframe_normals_format = gpu.types.GPUVertFormat()
    wireframe_normals_format.attr_add(id="normal", comp_type='F32', len=3, fetch_mode='FLOAT')
    wireframe_normals_vbo = gpu.types.GPUVertBuf(wireframe_normals_format, wireframe_buffer_size)
    wireframe_normals_vbo.attr_fill("normal", wireframe_normals)

    wireframe_directions_format = gpu.types.GPUVertFormat()
    wireframe_directions_format.attr_add(id="direction", comp_type='F32', len=3, fetch_mode='FLOAT')
    wireframe_directions_vbo = gpu.types.GPUVertBuf(
        wireframe_directions_format, wireframe_buffer_size
    )
    wireframe_directions_vbo.attr_fill("direction", wireframe_directions)

    wireframe_face_color_format = gpu.types.GPUVertFormat()
    wireframe_face_color_format.attr_add(id="color", comp_type='F32', len=4, fetch_mode='FLOAT')
    wireframe_face_colors_colors_vbo = gpu.types.GPUVertBuf(
        wireframe_face_color_format, mesh_buffer_size
    )
    wireframe_face_colors_colors_vbo.attr_fill("color", wireframe_face_colors)

    # batch wireframe faces
    batch_wireframe_face = gpu.types.GPUBatch(type='TRIS', buf=verts_vbo)
    batch_wireframe_face.vertbuf_add(normals_vbo)
    batch_wireframe_face.vertbuf_add(directions_vbo)
    batch_wireframe_face.vertbuf_add(wireframe_face_colors_colors_vbo)
    BATCHES_WIREFRAME_FACE[obj.name] = batch_wireframe_face

    # batch wireframe vertices
    batch_wireframe_vertex = gpu.types.GPUBatch(type='POINTS', buf=wireframe_coords_vbo)
    batch_wireframe_vertex.vertbuf_add(wireframe_normals_vbo)
    batch_wireframe_vertex.vertbuf_add(wireframe_directions_vbo)
    batch_wireframe_vertex.vertbuf_add(wireframe_vertex_colors_vbo)
    BATCHES_WIREFRAME_VERTEX[obj.name] = batch_wireframe_vertex

    batch_wireframe_vertex_lines = gpu.types.GPUBatch(type='LINES', buf=wireframe_coords_vbo)
    batch_wireframe_vertex_lines.vertbuf_add(wireframe_normals_vbo)
    batch_wireframe_vertex_lines.vertbuf_add(wireframe_directions_vbo)
    batch_wireframe_vertex_lines.vertbuf_add(wireframe_vertex_colors_vbo)
    BATCHES_WIREFRAME_VERTEX_LINES[obj.name] = batch_wireframe_vertex_lines

    # batch wireframe edges
    batch_wireframe_edge = gpu.types.GPUBatch(type='LINES', buf=wireframe_coords_vbo)
    batch_wireframe_edge.vertbuf_add(wireframe_normals_vbo)
    batch_wireframe_edge.vertbuf_add(wireframe_directions_vbo)
    batch_wireframe_edge.vertbuf_add(wireframe_edge_colors_vbo)
    BATCHES_WIREFRAME_EDGE[obj.name] = batch_wireframe_edge

    # batch wireframe seams
    batch_wireframe_seam = gpu.types.GPUBatch(type='LINES', buf=wireframe_coords_vbo)
    batch_wireframe_seam.vertbuf_add(wireframe_normals_vbo)
    batch_wireframe_seam.vertbuf_add(wireframe_directions_vbo)
    batch_wireframe_seam.vertbuf_add(wireframe_seam_colors_vbo)
    BATCHES_WIREFRAME_SEAM[obj.name] = batch_wireframe_seam


def draw_overlay_uv(obj: bpy.types.Object) -> None:
    context = bpy.context
    obj_props = obj.visualuv

    if context.space_data.mode != 'UV':
        return
    if not obj_props.show_2D:
        return
    if not obj.select_get():
        return
    if obj.mode != 'EDIT':
        return

    batch_texture = BATCHES_TEXTURE.get(obj.name)
    if batch_texture is not None and obj_props.checker_texture and obj_props.image is not None:
        texture = gpu.texture.from_image(obj_props.image)
        # Prepare texture shader for drawing
        # Create float buffer with padding => final size has to be multiple of vec4
        args = (
            obj_props.texture_scale,
            obj_props.texture_alpha,
            obj_props.overlay_layer,
            utils.EMPTY,
        )

        buf_tex2d = gpu.types.Buffer('FLOAT', len(args), args)
        ubo_tex2d = gpu.types.GPUUniformBuf(buf_tex2d)
        shaders.SHADER_TEXTURE_2D.uniform_block("ubo_tex2d", ubo_tex2d)
        shaders.SHADER_TEXTURE_2D.uniform_sampler("image", texture)

        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.blend_set('ALPHA')
        batch_texture.draw(shaders.SHADER_TEXTURE_2D)

        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')

    if obj_props.checker_texture and obj_props.operation == props.OperationType.NONE:
        return

    batch_2d = BATCHES_2D.get(obj.name)
    if batch_2d is None:
        return

    # Prepare 2D shader for drawing
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.blend_set('ALPHA')

    hue_multiply = (
        obj_props.hue_multiply
        if obj_props.operation == props.OperationType.UV_ISLANDS
        else utils.HSV_HUE_MULTIPLY_DEFAULT
    )
    hue_shift = (
        obj_props.hue_shift if obj_props.enable_color_change else utils.HSV_HUE_SHIFT_DEFAULT
    )
    saturation = (
        obj_props.saturation if obj_props.enable_color_change else utils.HSV_SATURATION_DEFAULT
    )
    value = obj_props.value if obj_props.enable_color_change else utils.HSV_VALUE_DEFAULT
    max_division = (
        obj_props.max_division
        if obj_props.operation == props.OperationType.UV_STRETCHING
        else utils.EMPTY
    )

    # Create float buffer with padding => final size has to be multiple of vec4
    args = (
        hue_shift,
        hue_multiply,
        saturation,
        value,
        obj_props.alpha,
        obj_props.overlay_layer,
        max_division,
        utils.EMPTY,
        utils.EMPTY,
        utils.EMPTY,
        utils.EMPTY,
        utils.EMPTY,
    )

    buf_color = gpu.types.Buffer('FLOAT', len(args), args)
    ubo_color = gpu.types.GPUUniformBuf(buf_color)
    shaders.SHADER_2D.uniform_block("ubo_color", ubo_color)
    batch_2d.draw(shaders.SHADER_2D)

    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')


def draw_overlay_3d(obj: bpy.types.Object) -> None:
    obj_props = obj.visualuv

    if not obj_props.show_3D:
        return

    if not obj_props.checker_texture and obj_props.operation == props.OperationType.NONE:
        return

    batch_3d = BATCHES_3D.get(obj.name)
    if batch_3d is None:
        return

    if obj_props.backface_culling:
        gpu.state.face_culling_set('BACK')
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.blend_set('NONE')

    texture = gpu.texture.from_image(obj_props.image)
    # Prepare 3D shader for drawing
    shaders.SHADER_3D.uniform_float(
        "viewProjectionMatrix", bpy.context.region_data.perspective_matrix
    )
    shaders.SHADER_3D.uniform_float("worldMatrix", obj.matrix_world)

    hue_multiply = (
        obj_props.hue_multiply
        if obj_props.operation == props.OperationType.UV_ISLANDS
        else utils.HSV_HUE_MULTIPLY_DEFAULT
    )
    hue_shift = (
        obj_props.hue_shift if obj_props.enable_color_change else utils.HSV_HUE_SHIFT_DEFAULT
    )
    saturation = (
        obj_props.saturation if obj_props.enable_color_change else utils.HSV_SATURATION_DEFAULT
    )
    value = obj_props.value if obj_props.enable_color_change else utils.HSV_VALUE_DEFAULT
    alpha = obj_props.alpha

    scale_factor = obj_props.texture_scale
    tex_enabled = utils.ENABLED if obj_props.checker_texture else utils.DISABLED
    tex_only = (
        utils.ENABLED
        if obj_props.checker_texture and obj_props.operation == props.OperationType.NONE
        else utils.DISABLED
    )

    x_offset = (
        obj_props.location_offset.x
        if obj_props.enable_position_change
        else utils.POSITION_OFFSET_DEFAULT
    )
    y_offset = (
        obj_props.location_offset.y
        if obj_props.enable_position_change
        else utils.POSITION_OFFSET_DEFAULT
    )
    z_offset = (
        obj_props.location_offset.z
        if obj_props.enable_position_change
        else utils.POSITION_OFFSET_DEFAULT
    )
    explosion_offset = (
        obj_props.explosion_offset
        if obj_props.enable_explosion_view
        else utils.EXPLOSION_OFFSET_DEFAULT
    )

    max_division = (
        obj_props.max_division
        if obj_props.operation == props.OperationType.UV_STRETCHING
        else utils.EMPTY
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
        utils.VERTEX_OFFSET,
        x_offset,
        y_offset,
        z_offset,
        explosion_offset,
        max_division,
        utils.EMPTY,
        utils.EMPTY,
    )

    buf_3d = gpu.types.Buffer('FLOAT', len(args), args)
    ubo_3d = gpu.types.GPUUniformBuf(buf_3d)
    shaders.SHADER_3D.uniform_block("ubo_3d", ubo_3d)
    shaders.SHADER_3D.uniform_sampler("image", texture)
    batch_3d.draw(shaders.SHADER_3D)

    # # Prepare wireframe shader for drawing
    if obj.mode == 'EDIT' and obj_props.show_wire:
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
            utils.WIREFRAME_OFFSET,
            utils.EMPTY,
            utils.EMPTY,
            utils.EMPTY,
        )

        buf_wire = gpu.types.Buffer('FLOAT', len(wireframe_args), wireframe_args)
        ubo_wire = gpu.types.GPUUniformBuf(buf_wire)
        shaders.SHADER_WIREFRAME.uniform_block("ubo_wire", ubo_wire)

        gpu.state.line_width_set(6)
        batch_wireframe_seam = BATCHES_WIREFRAME_SEAM.get(obj.name)
        if batch_wireframe_seam is not None:
            batch_wireframe_seam.draw(shaders.SHADER_WIREFRAME)
        gpu.state.line_width_set(4)

        # Create float buffer with padding => final size has to be multiple of vec4
        # Face wireframe has different offset than the rest
        wireframe_args = (
            x_offset,
            y_offset,
            z_offset,
            explosion_offset,
            utils.WIREFRAME_OFFSET_FACE,
            utils.EMPTY,
            utils.EMPTY,
            utils.EMPTY,
        )

        buf_wire = gpu.types.Buffer('FLOAT', len(wireframe_args), wireframe_args)
        ubo_wire = gpu.types.GPUUniformBuf(buf_wire)
        shaders.SHADER_WIREFRAME.uniform_block("ubo_wire", ubo_wire)

        batch_wireframe_face = BATCHES_WIREFRAME_FACE.get(obj.name)
        if batch_wireframe_face is not None:
            batch_wireframe_face.draw(shaders.SHADER_WIREFRAME)
        gpu.state.line_width_set(1)

        #  wireframe edges are visibile all the time if wirefrime is enabled
        batch_wireframe_edge = BATCHES_WIREFRAME_EDGE.get(obj.name)
        if batch_wireframe_edge is not None:
            batch_wireframe_edge.draw(shaders.SHADER_WIREFRAME)

        # draws wireframe vertices only if vertex selection mode is enabled
        vertex_select_mode = bpy.context.tool_settings.mesh_select_mode[0]
        if vertex_select_mode:
            batch_wireframe_vertex = BATCHES_WIREFRAME_VERTEX.get(obj.name)
            if batch_wireframe_vertex is not None:
                batch_wireframe_vertex.draw(shaders.SHADER_WIREFRAME)
            batch_wireframe_vertex_lines = BATCHES_WIREFRAME_VERTEX_LINES.get(obj.name)
            if batch_wireframe_vertex_lines is not None:
                batch_wireframe_vertex_lines.draw(shaders.SHADER_WIREFRAME)

    gpu.state.point_size_set(1)
    gpu.state.line_width_set(1)
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')

    if obj_props.backface_culling:
        gpu.state.face_culling_set('NONE')


def draw_function() -> None:
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            draw_overlay_3d(obj)
            draw_overlay_uv(obj)
