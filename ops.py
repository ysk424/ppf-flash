# SPDX-License-Identifier: MIT
"""The one button.

Run drives the whole pipeline. The stages it owns, in order:

1. read and validate the garment (garment.py)
2. read and validate the body
3. locate the solver and check the wire protocol version (server.py)
4. admissibility prep on a copy — open stitches, resolve self-intersections,
   clear the body (prep.py)
5. capture the deforming body (capture.py)
6. send the scene and run it (solve.py)
7. bring the cache back into Blender (solve.py)

Stages 1–5 run in `invoke`, because they are seconds of work and the scene has to
be read while the caller still holds it. Stages 6–7 are driven from `modal`, one
status round-trip per timer tick, so a GPU solve that takes minutes never freezes
Blender and Esc always works.
"""

from __future__ import annotations

import time

import bpy

from . import capture
from . import garment as garment_mod
from . import i18n
from . import panel as panel_mod
from . import prep, server, solve


def _problem(flash, short: str, detail: list[str]) -> None:
    flash.status = short
    flash.detail = "\n".join(detail)


def _stale_build_note() -> list[str]:
    """One line when the solver binary is older than its CUDA backend."""
    skew = server.build_skew()
    if skew is None:
        return []
    exe, dll = skew
    stamp = lambda p: time.strftime("%Y-%m-%d", time.localtime(p.stat().st_mtime))  # noqa: E731
    return [i18n.t(i18n.MSG_SOLVER_STALE_BUILD, exe=stamp(exe), dll=stamp(dll))]


def _redraw() -> None:
    """Push the status line to the screen. A modal run that does not redraw is
    indistinguishable from a frozen one."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


class PPF_FLASH_OT_run(bpy.types.Operator):
    """Simulate the garment on the body"""

    bl_idname = "ppf_flash.run"
    bl_label = "Run"
    bl_options = {"REGISTER"}

    _timer = None
    _session = None
    _preamble: tuple = ()

    def invoke(self, context, event):
        scene = context.scene
        flash = scene.ppf_flash
        panel_mod.invalidate()

        # 1. the garment, read with the body excluded from it
        garment = garment_mod.read(flash.cloth, body=flash.body)
        if garment.problems:
            _problem(flash, garment.problems[0], garment.problems)
            self.report({"ERROR"}, garment.problems[0])
            return {"CANCELLED"}

        # 2. the body
        body = flash.body
        if body is None:
            _problem(flash, i18n.t(i18n.MSG_NO_BODY), [i18n.t(i18n.MSG_PICK_BODY)])
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}
        if body.type != "MESH":
            _problem(flash, i18n.t(i18n.MSG_NOT_A_MESH, name=body.name), [])
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}

        frames = max(0, flash.frame_end - flash.frame_start + 1)
        if frames == 0:
            _problem(flash, i18n.t(i18n.MSG_EMPTY_RANGE), [])
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}

        # 3. the solver
        path = server.binary_path()
        if path is None:
            tried = [str(p) for p in server.candidates()]
            _problem(
                flash,
                i18n.t(i18n.MSG_SOLVER_NOT_FOUND),
                [i18n.t(i18n.MSG_SOLVER_LOOKED_IN), *tried],
            )
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}

        version = server.version(path)
        if version is None:
            _problem(flash, i18n.t(i18n.MSG_SOLVER_WONT_START), [str(path)])
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}
        if not version.compatible:
            _problem(flash, version.complaint(), [version.raw, str(path)])
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}

        # 4. admissibility prep, on our own copy, against the body as it is posed
        # on the frame the solve starts from.
        def unfolding(used, verts):
            flash.status = i18n.t(i18n.MSG_PREP_PASS, used=used, verts=verts)
            _redraw()

        prepared = prep.run(
            context, garment, body, frame=flash.frame_start, on_pass=unfolding
        )
        if not prepared.ok:
            _problem(
                flash,
                prepared.problems[0] if prepared.problems else "prep failed",
                prep.summary(prepared),
            )
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}

        # 5. capture the body's motion. Never asked about, always reported.
        window = context.window_manager
        window.progress_begin(0, frames)

        def tick(done, total):
            window.progress_update(done)
            flash.status = i18n.t(i18n.MSG_CAPTURE_PROGRESS, done=done, total=total)

        try:
            captured = capture.run(
                context, body, flash.frame_start, flash.frame_end, on_progress=tick
            )
        finally:
            window.progress_end()

        if not captured.ok:
            _problem(
                flash,
                captured.problems[0] if captured.problems else "capture failed",
                capture.summary(captured),
            )
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}
        # 6-7. send it, run it, bring the cloth back — stepped from the modal
        # handler below, so Blender stays usable while the GPU works.
        scene = context.scene
        session = solve.Session(
            flash.cloth,
            prepared.cloth,
            body,
            captured,
            flash.frame_start,
            frames,
            scene.render.fps / scene.render.fps_base,
        )
        self._session = session
        self._preamble = self._describe(flash, garment, body, prepared, captured, frames, version, path)

        if not session.start():
            self._land(context, flash)
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}

        flash.status = session.label
        window = context.window_manager
        self._timer = window.event_timer_add(solve.POLL_SECONDS, window=context.window)
        window.modal_handler_add(self)
        _redraw()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        flash = context.scene.ppf_flash
        if event.type in {"ESC"}:
            self._session.cancel()
            self._session.result.problems.append(i18n.t(i18n.MSG_SOLVE_CANCELLED))
            self._land(context, flash)
            self.report({"WARNING"}, flash.status)
            self._stop_timer(context)
            return {"CANCELLED"}

        if event.type != "TIMER":
            return {"PASS_THROUGH"}

        stage = self._session.step()
        if stage == solve.STAGE_RUNNING and self._session.total_frames:
            flash.status = i18n.t(
                i18n.MSG_SOLVE_PROGRESS,
                label=self._session.label,
                frame=self._session.frame,
            )
        else:
            flash.status = self._session.label
        _redraw()

        if stage in (solve.STAGE_DONE, solve.STAGE_FAILED):
            self._stop_timer(context)
            self._land(context, flash)
            if stage == solve.STAGE_DONE:
                solved = self._session.result
                self.report({"WARNING" if solved.partial else "INFO"}, flash.status)
                return {"FINISHED"}
            self.report({"ERROR"}, flash.status)
            return {"CANCELLED"}
        return {"PASS_THROUGH"}

    def _stop_timer(self, context):
        if self._timer is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None

    def _land(self, context, flash) -> None:
        """Write the outcome into the panel, verdicts and solver text included."""
        solved = self._session.result
        detail = list(self._preamble)
        detail.extend(solve.summary(solved))
        if solved.solver_text:
            detail.extend(["", i18n.t(i18n.MSG_DETAIL_SOLVER_SAID), *solved.solver_text])
        flash.detail = "\n".join(detail)
        if solved.result is not None:
            # The headline lives in one place, so a partial result never gets
            # announced as a complete one.
            flash.status = solve.summary(solved)[0]
        else:
            flash.status = (
                solved.problems[0] if solved.problems else i18n.t(i18n.MSG_SOLVE_FAILED)
            )
        _redraw()

    def _describe(
        self, flash, garment, body, prepared, captured, frames, version, path
    ) -> list[str]:
        body_line = (
            i18n.MSG_DETAIL_BODY_ANIMATED
            if garment_mod.is_animated(body)
            else i18n.MSG_DETAIL_BODY_STATIC
        )
        detail = [
            i18n.t(
                i18n.MSG_DETAIL_GARMENT,
                name=flash.cloth.name,
                panels=len(garment.parts),
                verts=garment.total_verts,
                seams=len(garment.seams),
                source=garment.source,
            ),
            i18n.t(
                i18n.MSG_DETAIL_WIDEST, mm=f"{garment.max_seam_distance * 1000:.2f}"
            ),
            i18n.t(body_line, name=body.name, verts=len(body.data.vertices)),
            i18n.t(
                i18n.MSG_DETAIL_FRAMES,
                start=flash.frame_start,
                end=flash.frame_end,
                count=frames,
            ),
            i18n.t(i18n.MSG_DETAIL_SOLVER, raw=version.raw),
            f"        {path}",
            *_stale_build_note(),
            "",
            *prep.summary(prepared),
            *capture.summary(captured),
            "",
        ]
        return detail


class PPF_FLASH_OT_detail(bpy.types.Operator):
    """Show the exact text behind the status line"""

    bl_idname = "ppf_flash.detail"
    bl_label = "Details"
    bl_options = {"REGISTER"}

    def execute(self, context):
        text = context.scene.ppf_flash.detail or i18n.t(i18n.MSG_NOTHING_RECORDED)
        lines = text.splitlines()

        def draw(self_, _context):
            col = self_.layout.column(align=True)
            for line in lines:
                col.label(text=line if line else " ")

        context.window_manager.popup_menu(draw, title="ppf-flash", icon="INFO")
        return {"FINISHED"}


classes = (PPF_FLASH_OT_run, PPF_FLASH_OT_detail)
