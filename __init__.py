# SPDX-License-Identifier: MIT
"""ppf-flash — a finished garment and an animated body, in one press.

Registration and the four properties the panel edits. Nothing here knows
anything about Yohsai's internals; the garment arrives as published Blender data
(INPUT.md).
"""

from __future__ import annotations

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, IntProperty, PointerProperty, StringProperty

from . import garment as garment_mod
from . import i18n, ops, panel


def _mesh_only(_self, obj):
    return obj.type == "MESH"


class PPFFlashSettings(bpy.types.PropertyGroup):
    cloth: PointerProperty(
        type=bpy.types.Collection,
        name="Cloth",
        description=i18n.TIP_CLOTH,
    )
    body: PointerProperty(
        type=bpy.types.Object,
        name="Body",
        description=i18n.TIP_BODY,
        poll=_mesh_only,
    )
    frame_start: IntProperty(name="Start Frame", default=1, min=0)
    frame_end: IntProperty(name="End Frame", default=250, min=0)

    # Not controls: what the last press had to say, and whether this file has
    # been looked at yet.
    status: StringProperty(name="Status", default="")
    detail: StringProperty(name="Detail", default="")
    seeded: BoolProperty(default=False)


def seed(scene: bpy.types.Scene) -> None:
    """Fill the four controls in so the usual case needs no picking at all.

    The frame range comes from the scene, the garment and body from the data.
    Anything the user has already chosen is left alone.
    """
    flash = getattr(scene, "ppf_flash", None)
    if flash is None:
        return
    if flash.cloth is None:
        flash.cloth = garment_mod.find_cloth(scene)
    if flash.body is None:
        flash.body = garment_mod.find_body(scene, flash.cloth)
    if not flash.seeded:
        flash.frame_start = scene.frame_start
        flash.frame_end = scene.frame_end
        flash.seeded = True


@persistent
def _on_load(_dummy):
    panel.invalidate()
    for scene in bpy.data.scenes:
        seed(scene)


def _seed_current_file():
    """One shot, for the file that is already open when the extension is enabled."""
    _on_load(None)
    return None


classes = (PPFFlashSettings, *ops.classes, *panel.classes)


def register():
    i18n.register()
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ppf_flash = PointerProperty(type=PPFFlashSettings)
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)
    bpy.app.timers.register(_seed_current_file, first_interval=0.0)


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    if bpy.app.timers.is_registered(_seed_current_file):
        bpy.app.timers.unregister(_seed_current_file)
    del bpy.types.Scene.ppf_flash
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    i18n.unregister()
    panel.invalidate()
