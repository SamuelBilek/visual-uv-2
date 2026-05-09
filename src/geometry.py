import bpy
import mathutils
import bpy_extras.mesh_utils
from . import utils
from . import props


def get_angles(
    vert1: mathutils.Vector, vert2: mathutils.Vector, vert3: mathutils.Vector
) -> tuple[float, float, float]:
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


def recalculate_poly_islands(
    obj: bpy.types.Object,
    mesh: bpy.types.Mesh,
    island_colors: dict[int, mathutils.Vector],
    directions: dict[int, mathutils.Vector],
) -> None:
    obj_props = obj.visualuv
    islands = bpy_extras.mesh_utils.mesh_linked_uv_islands(mesh)
    color_value = utils.HSV_MIN_HUE
    island_count = len(islands)
    if not island_count:
        return
    step = utils.HSV_MAX_HUE / island_count
    object_location = mathutils.Vector(obj.location)
    for island in islands:
        island_center = mathutils.Vector()
        color_value += step
        for polygon_index in island:
            island_center += mathutils.Vector(mesh.polygons[polygon_index].center)
            island_colors[polygon_index] = mathutils.Vector((color_value, 0.0))
        island_center = island_center / len(island)
        if not obj_props.enable_explosion_view:
            continue
        direction = island_center - object_location
        if direction == utils.ZERO_VECTOR_3D:
            direction = mathutils.Vector((0.0, 0.0, 1.0))
        else:
            direction = direction.normalized()
        for polygon_index in island:
            directions[polygon_index] = direction


def label_overlapped(mesh: bpy.types.Mesh, overlapped_polygons: dict[int, bool]) -> None:
    overlapped_polygons.clear()
    for polygon in mesh.polygons:
        is_selected = True
        select_attr = mesh.attributes[".uv_select_vert"]
        for loop_index in polygon.loop_indices:
            if not select_attr.data[loop_index].value:
                is_selected = False
        if is_selected:
            overlapped_polygons[polygon.index] = True


def calc_uv_island_colors(
    triangle: bpy.types.MeshLoopTriangle, island_colors: dict[int, mathutils.Vector]
) -> list[mathutils.Vector]:
    color = island_colors[triangle.polygon_index]
    return 3 * [color]


def recalculate_uv_normals(uv_coords: list[mathutils.Vector]) -> list[mathutils.Vector]:
    color = utils.COLOR_BLUE if mathutils.geometry.normal(uv_coords).z >= 0.0 else utils.COLOR_RED
    return 3 * [mathutils.Vector((color, 0.0))]


def recalculate_uv_overlap(
    triangle: bpy.types.MeshLoopTriangle, overlapped_polygons: dict[int, bool]
) -> list[mathutils.Vector]:
    if overlapped_polygons.get(triangle.polygon_index):
        return 3 * [mathutils.Vector((utils.COLOR_BLUE, 0.0))]
    return 3 * [mathutils.Vector((utils.COLOR_NEGATIVE, 0.0))]


def recalculate_area_stretching(
    triangle: bpy.types.MeshLoopTriangle,
    triangle_coords: list[mathutils.Vector],
    uv_coords: list[mathutils.Vector],
    areas: dict[int, mathutils.Vector],
) -> list[mathutils.Vector]:
    triangle_directions = [
        (v1 - v0) for v0, v1 in zip(triangle_coords, triangle_coords[1:] + triangle_coords[0:1])
    ]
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

    area_input = areas.get(triangle.polygon_index, None)
    if area_input is not None:
        area_input.x += triangle_area
        area_input.y += uv_area
    else:
        area_input = mathutils.Vector((triangle_area, uv_area))
        areas[triangle.polygon_index] = area_input
    return 3 * [area_input]


def recalculate_edge_length_stretching(
    triangle: bpy.types.MeshLoopTriangle,
    triangle_coords: list[mathutils.Vector],
    uv_coords: list[mathutils.Vector],
    edges: dict[int, mathutils.Vector],
) -> list[mathutils.Vector]:
    triangle_vec = mathutils.Vector(
        (v1 - v0).length
        for v0, v1 in zip(triangle_coords, triangle_coords[1:] + triangle_coords[0:1])
    ).normalized()
    uv_vec = mathutils.Vector(
        (v1 - v0).length for v0, v1 in zip(uv_coords, uv_coords[1:] + uv_coords[0:1])
    ).normalized()

    length_input = edges.get(triangle.polygon_index, None)
    if length_input is None:
        length_input = mathutils.Vector((0.0, 1.0))
    for length, uv_length in zip(triangle_vec, uv_vec):
        if length == 0.0 or uv_length == 0.0:
            division = 0.0
        else:
            division = length / uv_length if length > uv_length else uv_length / length
        length_input.x = (length_input.x + division) / 2.0
    edges[triangle.polygon_index] = length_input
    return 3 * [length_input]


def recalculate_angle_stretching(
    triangle: bpy.types.MeshLoopTriangle,
    triangle_coords: list[mathutils.Vector],
    uv_coords: list[mathutils.Vector],
    angles: dict[tuple[int, int], mathutils.Vector],
) -> list[mathutils.Vector]:
    tri_angles = get_angles(*triangle_coords)
    uv_angles = get_angles(*uv_coords)

    output = []
    for i, vert_index in enumerate(triangle.vertices):
        tri_angle = tri_angles[i]
        uv_angle = uv_angles[i]
        key = (vert_index, triangle.polygon_index)
        angle_input = angles.get(key, None)
        if angle_input is not None:
            angle_input.x += tri_angle
            angle_input.y += uv_angle
        else:
            angle_input = mathutils.Vector((tri_angle, uv_angle))
            angles[key] = angle_input
        output.append(angle_input)
    return output


def recalculate_stretching(
    obj: bpy.types.Object,
    triangle: bpy.types.MeshLoopTriangle,
    triangle_coords: list[mathutils.Vector],
    uv_coords: list[mathutils.Vector],
    angles: dict[tuple[int, int], mathutils.Vector],
    areas: dict[int, mathutils.Vector],
    edges: dict[int, mathutils.Vector],
) -> list[mathutils.Vector]:
    obj_props = obj.visualuv
    if obj_props.stretch_type == props.StretchType.ANGLES:
        return recalculate_angle_stretching(triangle, triangle_coords, uv_coords, angles)
    elif obj_props.stretch_type == props.StretchType.AREA:
        return recalculate_area_stretching(triangle, triangle_coords, uv_coords, areas)
    else:
        return recalculate_edge_length_stretching(triangle, triangle_coords, uv_coords, edges)


def recalc_triangle_input(
    obj: bpy.types.Object,
    mesh: bpy.types.Mesh,
    triangle: bpy.types.MeshLoopTriangle,
    triangle_coords: list[mathutils.Vector],
    uv_coords: list[mathutils.Vector],
    island_colors: dict[int, mathutils.Vector],
    directions: dict[int, mathutils.Vector],
    angles: dict[tuple[int, int], mathutils.Vector],
    areas: dict[int, mathutils.Vector],
    edges: dict[int, mathutils.Vector],
    overlapped_polygons: dict[int, bool],
) -> list[mathutils.Vector]:
    obj_props = obj.visualuv

    if obj_props.operation == props.OperationType.UV_ISLANDS:
        return calc_uv_island_colors(triangle, island_colors)
    elif obj_props.operation == props.OperationType.UV_STRETCHING:
        return recalculate_stretching(
            obj, triangle, triangle_coords, uv_coords, angles, areas, edges
        )
    elif obj_props.operation == props.OperationType.UV_NORMALS:
        return recalculate_uv_normals(uv_coords)
    elif obj_props.operation == props.OperationType.UV_OVERLAP and obj.mode == 'EDIT':
        return recalculate_uv_overlap(triangle, overlapped_polygons)
    return 3 * [mathutils.Vector((utils.COLOR_NEGATIVE, utils.EMPTY))]


@bpy.app.handlers.persistent
def _on_depsgraph_update(scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph) -> None:
    for update in depsgraph.updates:
        if not isinstance(update.id, bpy.types.Mesh):
            continue
        if not update.is_updated_geometry:
            # Attribute changes always imply a geometry update; skip other updates
            continue
        mesh: bpy.types.Mesh = update.id.original
        print(f"Mesh '{mesh.name}' geometry updated.")
