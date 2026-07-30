# SPDX-License-Identifier: MIT
"""The panel. Four controls and Run — that is the specification, not an aspiration.

Cloth · Body · Start frame · End frame · Run, plus a status line that is allowed
to say something useful. Anything whose answer is the same every time is not
configuration and does not appear here (SCOPE.md, fixed-answer rule).

The status shown under the button is computed live, so a garment that is not
ready says so before the button is pressed rather than after.
"""

from __future__ import annotations

import blf
import bpy

from . import garment as garment_mod
from . import i18n

# Validation is cheap but not free, and draw() runs often. The cache is keyed on
# the things that change when the garment is re-sewn.
_cache: dict = {}


def invalidate() -> None:
    _cache.clear()


def _garment_for(
    collection: bpy.types.Collection | None, body: bpy.types.Object | None = None
):
    if collection is None:
        return garment_mod.read(None)
    key = (
        collection.name,
        int(collection.get(garment_mod.KEY_REVISION, 0)),
        str(collection.get(garment_mod.KEY_EPOCH, "")),
        len(collection.all_objects),
        body.name if body else "",
    )
    if key not in _cache:
        _cache.clear()
        _cache[key] = garment_mod.read(collection, body=body)
    return _cache[key]


def _wrap(text: str, width_px: float) -> list[str]:
    """Break a line so it fits the sidebar instead of being cut off.

    Blender's `label` does not wrap, and a status line that ends in an ellipsis
    hides exactly the part worth reading. Text is measured rather than counted
    because a Japanese character is roughly twice the width of an ASCII one, so
    a character budget would be wrong in one language or the other.
    """
    if width_px <= 0:
        return [text]
    try:
        points = bpy.context.preferences.ui_styles[0].widget.points
        blf.size(0, points * bpy.context.preferences.system.ui_scale)
        measure = lambda s: blf.dimensions(0, s)[0]  # noqa: E731
        if measure(text) <= width_px:
            return [text]
    except Exception:
        return [text]

    lines: list[str] = []
    current = ""
    for char in text:
        candidate = current + char
        if current and measure(candidate) > width_px:
            # Prefer breaking at a space, but only near the end of the line, so
            # an early space does not leave half a line empty.
            cut = current.rfind(" ")
            if cut > len(current) * 0.6:
                lines.append(current[:cut])
                current = current[cut + 1 :] + char
            else:
                lines.append(current)
                # A break landing on a space must not start the next line with it.
                current = "" if char == " " else char
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


class VIEW3D_PT_ppf_flash(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ppf-flash"
    bl_label = "ppf-flash"

    def draw(self, context):
        layout = self.layout
        flash = context.scene.ppf_flash

        col = layout.column()
        col.use_property_split = True
        col.use_property_decorate = False
        col.prop(flash, "cloth")
        col.prop(flash, "body")

        row = layout.row(align=True)
        row.prop(flash, "frame_start", text="Frames")
        row.prop(flash, "frame_end", text="")

        layout.separator()
        layout.operator("ppf_flash.run", text="Run", icon="PLAY")

        self._draw_status(context, layout, flash)

    def _draw_status(self, context, layout, flash):
        box = layout.box()
        col = box.column(align=True)
        # The panel margin, the box padding and the icon column all eat into the
        # region, and every one of them scales with the interface scale.
        scale = context.preferences.system.ui_scale
        # 68 is not a guess dressed as a constant: it is what the panel margin,
        # the box inset and the label's own padding actually take, narrowed until
        # Blender stopped truncating. Erring wide costs a truncated sentence;
        # erring narrow costs one early line break, so it errs narrow.
        width = (context.region.width if context.region else 0) - 68 * scale
        icon_width = 22 * scale

        def say(text: str, icon: str = "NONE") -> None:
            indent = icon_width if icon != "NONE" else 0
            for index, part in enumerate(_wrap(text, width - indent)):
                if icon == "NONE":
                    col.label(text=part)
                else:
                    col.label(text=part, icon=icon if index == 0 else "BLANK1")

        garment = _garment_for(flash.cloth, flash.body)
        for line in garment_mod.summary(garment):
            say(line, "ERROR" if line in garment.problems else "NONE")

        body = flash.body
        if body is None:
            say(i18n.t(i18n.MSG_PICK_BODY), "ERROR")
        else:
            say(i18n.t(i18n.MSG_BODY_VERTS, verts=len(body.data.vertices)))
            span = garment_mod.frame_range(body)
            if garment_mod.is_animated(body):
                if span:
                    text = i18n.t(
                        i18n.MSG_BODY_ANIMATED_OVER, start=span[0], end=span[1]
                    )
                else:
                    text = i18n.t(i18n.MSG_BODY_ANIMATED)
                say(text)
                # A start frame before the animation begins is not an error, but
                # the body sits at its rest pose there — a different pose from the
                # one the garment was fitted on, and the drape starts from that.
                if span and flash.frame_start < span[0]:
                    say(
                        i18n.t(
                            i18n.MSG_START_BEFORE_ANIMATION,
                            frame=flash.frame_start,
                            start=span[0],
                        ),
                        "ERROR",
                    )
            else:
                say(i18n.t(i18n.MSG_BODY_STATIC))

        if flash.status:
            col.separator()
            say(flash.status)
        if flash.detail:
            box.operator(
                "ppf_flash.detail",
                text=i18n.t(i18n.MSG_DETAILS_BUTTON),
                icon="TEXT",
            )


classes = (VIEW3D_PT_ppf_flash,)
