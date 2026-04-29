import bpy
import enum
import typing

ADDON_CLASSES: list[typing.Any] = []


class OperationType(enum.StrEnum):
    NONE = 'NONE'
    UV_STRETCHING = 'UV_STRETCHING'
    UV_ISLANDS = 'UV_ISLANDS'
    UV_NORMALS = 'UV_NORMALS'
    UV_OVERLAP = 'UV_OVERLAP'


class StretchType(enum.StrEnum):
    ANGLES = 'ANGLES'
    AREA = 'AREA'
    EDGE_LENGTH = 'EDGE_LENGTH'


class VISUALUV_ObjectProperties(bpy.types.PropertyGroup):
    enabled : bpy.props.BoolProperty()
    auto_update : bpy.props.BoolProperty(
        default=True,
        update=lambda self, context: self.update_func(),
        description="Toggle the Auto-Update feature"
    )
    backface_culling : bpy.props.BoolProperty(
        description="Turn on to cull backfaces"
    )
    show_wire : bpy.props.BoolProperty(
        default=True,
        description="Display wireframe in Edit-Mode, with seams, selected vertices, edges, and faces",
        update=lambda self, context: self.update_func()
    )
    alpha : bpy.props.FloatProperty(
        default=0.75,
        max=1.0,
        min=0.0,
        description="Tweak the overlay's opacity"
    )
    recalculate : bpy.props.BoolProperty()
    overlap_recalculate : bpy.props.BoolProperty()
    show_3D : bpy.props.BoolProperty(
        default=True,
        description="Display the overlay in the 3D Viewport"
    )
    show_2D : bpy.props.BoolProperty(
        default=True,
        description="Display the overlay in the UV Editor"
    )
    overlay_layer : bpy.props.IntProperty(
        default=1,
        description="Move the overlay between background and foreground of the UV Editor",
        min=0,
        max=2
    )
    enable_position_change : bpy.props.BoolProperty(
        description="Enable for the overlay's position manipulation"
    )
    enable_color_change : bpy.props.BoolProperty(
        description="Enable for the overlay's color manipulation"
    )
    enable_explosion_view : bpy.props.BoolProperty(
        description="Enable for separating and offsetting the overlay by individual UV islands",
        update=lambda self, context: self.update_func()
    )
    checker_texture : bpy.props.BoolProperty(
        default=False,
        update=lambda self, context: self.update_func()
    )
    fill_texture : bpy.props.BoolProperty(
        default=True,
        description="Fill the whole UV square with the selected texture of an active object"
    )
    image : bpy.props.PointerProperty(name='Image', type=bpy.types.Image)

    texture_scale : bpy.props.FloatProperty(
        default=1.0,
        soft_max=2.0,
        min=0.01,
        description="Tweak the texture's scale"
    )
    texture_alpha : bpy.props.FloatProperty(
        default=1.0,
        max=1.0,
        min=0.0,
        description="Tweak the texture's opacity in the UV Editor"
    )
    max_division : bpy.props.FloatProperty(
        default=2.0,
        min=1.01,
        soft_max=5.0,
        description="Tweak the stretching sensitivity. Lower factor means higher sensitivity"
    )
    hue_shift : bpy.props.FloatProperty(
        default=0.0,
        max=1.0,
        min=0.0,
        description="Tweak the overlay's color hue"
    )
    hue_multiply : bpy.props.FloatProperty(
        default=1.0,
        min=1.0,
        description="Change the color variation of UV islands"
    )
    saturation : bpy.props.FloatProperty(
        default=1.0,
        max=1.0,
        min=0.0,
        description="Tweak the overlay's color saturation"
    )
    value : bpy.props.FloatProperty(
        default=0.8,
        max=1.0,
        min=0.0,
        description="Tweak the overlay's color value"
    )
    explosion_offset : bpy.props.FloatProperty(
        default=0.0,
        min=0.0,
        description="Tweak the offset of the explosion"
    )
    location_offset : bpy.props.FloatVectorProperty(
        subtype='XYZ',
        description="Tweak the overlay's position"
    )
    operation : bpy.props.EnumProperty(
        items=[
            (OperationType.NONE, "None", "", 1),
            (OperationType.UV_STRETCHING, "Stretching", "", 2),
            (OperationType.UV_ISLANDS, "Islands", "", 3),
            (OperationType.UV_NORMALS, "Normals", "", 4),
            (OperationType.UV_OVERLAP, "Overlap", "", 5)
        ],
        default=OperationType.NONE,
        update=lambda self, context: self.update_func()
    )
    stretch_type : bpy.props.EnumProperty(
        items=[
            (StretchType.ANGLES, "Angles", "Stretching between angles of the UV map and the original model", 1),
            (StretchType.AREA, "Area", "Stretching between the relative areas of the UV map and the original model", 2),
            (StretchType.EDGE_LENGTH, "Edge length", "Stretching between the relative edge lengths of the UV map and the original model", 3)
        ],
        default=StretchType.ANGLES,
        update=lambda self, context: self.update_func()
    )

    def update_func(self):
        value = getattr(self, 'operation') != OperationType.NONE or getattr(self, 'checker_texture')
        setattr(self, 'recalculate', value)
        setattr(self, 'enabled', value)


ADDON_CLASSES.append(VISUALUV_ObjectProperties)


class VISUALUV_WindowManagerProperties(bpy.types.PropertyGroup):
    select_overlap : bpy.props.BoolProperty(default=False)


ADDON_CLASSES.append(VISUALUV_WindowManagerProperties)


def register():
    for c in ADDON_CLASSES:
        bpy.utils.register_class(c)

    bpy.types.Object.visualuv = bpy.props.PointerProperty(type=VISUALUV_ObjectProperties)
    bpy.types.WindowManager.visualuv = bpy.props.PointerProperty(
        type=VISUALUV_WindowManagerProperties
    )


def unregister():
    del bpy.types.WindowManager.visualuv
    del bpy.types.Object.visualuv

    for c in ADDON_CLASSES:
        bpy.utils.unregister_class(c)
