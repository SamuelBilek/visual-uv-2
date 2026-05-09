# VisualUV
# Copyright (C) 2023 Samuel Bílek

# This program is free software: you can redistribute it and/or modify it under the terms of the GNU
# General Public License as published by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.

# You should have received a copy of the GNU General Public License along with this program. If not, see
# <https://www.gnu.org/licenses/>.


import bpy
from . import utils
from . import props
from . import ops
from . import panel
from . import geometry
from . import overlay


def register():
    props.register()
    ops.register()
    panel.register()

    bpy.app.handlers.depsgraph_update_post.append(geometry._on_depsgraph_update)
    bpy.types.SpaceView3D.draw_handler_add(overlay.draw_function, (), 'WINDOW', 'POST_VIEW')


def unregister():
    bpy.types.SpaceView3D.draw_handler_remove(overlay.draw_function, 'WINDOW')
    if geometry._on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(geometry._on_depsgraph_update)

    panel.unregister()
    ops.unregister()
    props.unregister()
