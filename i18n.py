# SPDX-License-Identifier: MIT
"""Japanese for the strings ppf-flash writes itself.

Blender already translates the words it owns — Cloth, Body, Frames, Run come out
as クロス・ボディ・フレーム・実行 without help. What it cannot translate is the
text this extension invents, and a status line the user cannot read is the same
failure as a panel they cannot face: the tool stops being usable at the moment it
is supposed to be reassuring.

Two rules keep this file honest:

* **Every user-facing sentence is a constant here.** No f-string of prose
  anywhere else in the extension. Numbers arrive as `{placeholders}`, so the
  Japanese sentence can put them wherever Japanese wants them.
* **Only our own message ids are registered.** `bpy.app.translations` is a global
  catalogue: registering a word Blender also uses would change that word
  everywhere in Blender. So nothing here is a bare common noun.
"""

from __future__ import annotations

import bpy
from bpy.app.translations import pgettext_iface

# --- garment: faults ------------------------------------------------------

MSG_NO_GARMENT = "no garment picked"
MSG_PICK_GARMENT = "pick the garment collection"
MSG_NO_MESHES = "the garment collection holds no meshes"
MSG_GARMENT_IS_HANDOFF = (
    "'{name}' is the ZOZO hand-off copy — welded cloth with a body copied in "
    "beside it. Pick '{source}' instead: ppf-flash does the hand-off itself."
)
MSG_GARMENT_IS_HANDOFF_NO_SOURCE = (
    "'{name}' is a ZOZO hand-off copy, not a garment. Pick the clothes collection "
    "it was made from."
)
MSG_PANEL_MISSING = (
    "panel '{name}' is in the sewing state but not in the scene as a mesh — "
    "it was renamed or removed after sewing"
)
MSG_NO_KITSUKE = (
    "no completed Kitsuke step — press GRAVITY in Yohsai before simulating"
)
MSG_NO_SEAMS = "the sewing state carries no seams — press GRAVITY in Yohsai again"
MSG_ODD_SEAMS = (
    "the seam list holds {count} indices, which is not a whole number of pairs — "
    "the sewing state is damaged"
)
MSG_SEAMS_OUT_OF_RANGE = (
    "{count} seam pair(s) point outside this garment's {total} vertices — "
    "the sewing state belongs to a different garment"
)
MSG_SELF_PAIRS = (
    "{count} seam pair(s) join a vertex to itself — the sewing state is damaged"
)

# --- garment: facts -------------------------------------------------------

MSG_MARKED_MESHES = "no Yohsai sewing state — treated as marked meshes"
MSG_PINCH_POINTS = (
    "{count} of {total} seams sit over {mm} mm apart — pinch points, "
    "welded during prep"
)
MSG_GARMENT_LINE = "{panels} panel(s), {verts} verts"
MSG_GARMENT_SEAMS = ", {seams} seams"
MSG_GARMENT_KITSUKE = "  ·  kitsuke r{revision}"
MSG_WIDEST_SEAM = "widest seam {mm} mm"

# --- body -----------------------------------------------------------------

MSG_PICK_BODY = "pick the collider mesh"
MSG_NO_BODY = "no body picked"
MSG_NOT_A_MESH = "'{name}' is not a mesh"
MSG_BODY_VERTS = "body: {verts} verts"
MSG_BODY_ANIMATED = "body is animated"
MSG_BODY_ANIMATED_OVER = "body is animated over {start}–{end}"
MSG_BODY_STATIC = "body does not move"
MSG_START_BEFORE_ANIMATION = (
    "frame {frame} is before the body's animation starts ({start}) — the body is "
    "at its rest pose there, which is not the pose the garment was fitted on"
)

# --- solver ---------------------------------------------------------------

MSG_EMPTY_RANGE = "the frame range is empty"
MSG_SOLVER_NOT_FOUND = "the solver was not found"
MSG_SOLVER_LOOKED_IN = "ppf-cts-server was not found. Looked in:"
MSG_SOLVER_WONT_START = "the solver would not start"
MSG_SOLVER_STALE_BUILD = (
    "the solver executable is older than its CUDA backend ({exe} vs {dll}). If the "
    "solve dies in its first step, that is why: rebuild with `cargo build --release` "
    "in the solver repository."
)
MSG_VERSION_MISMATCH = (
    "this solver speaks protocol v{their_protocol} / schema v{their_schema}, "
    "ppf-flash speaks protocol v{our_protocol} / schema v{our_schema}"
)

# --- prep -----------------------------------------------------------------

MSG_PREP_NO_BODY_SURFACE = "'{name}' has no surface to measure against"
MSG_PREP_NO_GAP = (
    "a sewn pair could not be opened: {mm} mm where the solver needs {want} mm. "
    "The two panels are pinned on opposite sides of the body."
)
MSG_PREP_DONE = "prepared a copy: {verts} verts, {faces} faces, {seams} stitches"
MSG_PREP_GAP = "narrowest stitch opening {mm} mm"
MSG_PREP_WELDED = "{count} pinch point(s) welded shut"
MSG_PREP_SMOOTHING = "unfolding took {used} of {cap} smoothing passes"
MSG_PREP_SMOOTHING_TIMEOUT = (
    "unfolding gave up after {seconds} s ({used} of {cap} passes) — the garment "
    "starts too far inside the body on this frame"
)
MSG_PREP_PASS = "unfolding the garment: pass {used}, {verts} vertices"
MSG_PREP_STILL_FOLDED = (
    "{verts} vertices are still inside a fold — the solver may refuse the scene"
)
MSG_PREP_CLEAR = "no folds left"
MSG_PREP_PUSHED_OUT = "{count} vertices pushed out of the body"
MSG_PREP_PATTERN_UV = "cloth grain taken from the pattern coordinates"
MSG_PREP_NO_PATTERN = (
    "no pattern coordinates — the cloth is simulated without a grain direction"
)

# --- body capture ---------------------------------------------------------

MSG_CAPTURE_NO_MESH = "'{name}' produced no mesh at frame {frame}"
MSG_CAPTURE_TOPOLOGY_CHANGED = (
    "'{name}' changed from {was} to {now} vertices at frame {frame} — a collider "
    "has to keep the same vertices for the whole range"
)
MSG_CAPTURE_DONE = (
    "captured {frames} frames of the body: {verts} verts, {millions} M positions, "
    "{seconds} s"
)
MSG_CAPTURE_PROGRESS = "capturing the body: frame {done} of {total}"

# --- sending, solving, coming back ----------------------------------------

MSG_SOLVE_NO_READY = "the solver started but never reported itself ready"
MSG_SOLVE_SENDING = "sending the scene to the solver"
MSG_SOLVE_BUILDING = "the solver is checking the scene"
MSG_SOLVE_RUNNING = "simulating"
MSG_SOLVE_TIMEOUT = "gave up waiting: {label}"
MSG_SOLVE_REFUSED = (
    "the solver refused the scene. Its own words are under Details — the usual "
    "cause is cloth that is still folded through itself."
)
MSG_SOLVE_FAILED = "the solve stopped before it finished"
MSG_SOLVE_NO_FRAMES = "the solve produced no frames in {root}"
MSG_SOLVE_DONE = "'{name}' simulated: {frames} frames in {seconds} s"
MSG_SOLVE_STOPPED_FOLDED = "the cloth folded through itself"
MSG_SOLVE_PARTIAL = (
    "'{name}': {frames} frames kept — the solve stopped at frame {frame} because "
    "{reason}"
)
MSG_SOLVE_CACHE = "cache: {path}"
MSG_SOLVE_PROGRESS = "{label} — frame {frame}"
MSG_SOLVE_CANCELLED = "stopped at your request"

# --- Run: what happened ---------------------------------------------------

MSG_CHECKS_PASSED = (
    "the input is fine — the hand-off to the solver is not built yet ({frames} frames)"
)
MSG_DETAIL_GARMENT = (
    "garment: {name} — {panels} panel(s), {verts} verts, {seams} seams ({source})"
)
MSG_DETAIL_WIDEST = "widest seam: {mm} mm"
MSG_DETAIL_BODY_ANIMATED = "body: {name} — {verts} verts, animated"
MSG_DETAIL_BODY_STATIC = "body: {name} — {verts} verts, does not move"
MSG_DETAIL_FRAMES = "frames: {start}–{end} ({count})"
MSG_DETAIL_CAPTURE = "capture: {millions} M vertex positions"
MSG_DETAIL_SOLVER = "solver: {raw}"
MSG_READY_TO_SEND = (
    "'{name}' and {frames} captured frames are ready — sending is not built yet"
)
MSG_DETAIL_SOLVER_SAID = "the solver's own words:"
MSG_DETAIL_IMPLEMENTED = (
    "Written: read the garment, check it, check the solver version, prep on a copy, "
    "capture the body."
)
MSG_DETAIL_MISSING = (
    "Missing on the ppf-flash side: sending and running, cache import. The solver "
    "itself is finished and is used as shipped."
)
MSG_NOTHING_RECORDED = "nothing recorded yet"

# --- panel chrome and tooltips -------------------------------------------

MSG_DETAILS_BUTTON = "Details"
TIP_CLOTH = (
    "The finished garment. A Yohsai clothes collection, or any collection of meshes"
)
TIP_BODY = (
    "The collider. Usually rigged and animated — captured automatically, "
    "never asked about"
)
TIP_RUN = "Simulate the garment on the body"
TIP_DETAIL = "Show the exact text behind the status line"


JA = {
    MSG_NO_GARMENT: "服が選ばれていません",
    MSG_PICK_GARMENT: "服のコレクションを選んでください",
    MSG_NO_MESHES: "この服コレクションにメッシュがありません",
    MSG_GARMENT_IS_HANDOFF: "『{name}』は ZOZO 引き渡し用のコピーです"
    "（溶接済みの布とボディの複製が入っています）。『{source}』を選んでください。"
    "引き渡し処理は ppf-flash が自分で行います",
    MSG_GARMENT_IS_HANDOFF_NO_SOURCE: "『{name}』は ZOZO 引き渡し用のコピーで、"
    "服そのものではありません。元の服コレクションを選んでください",
    MSG_PANEL_MISSING: "パネル『{name}』が縫製データにありますが、"
    "シーンにメッシュとして見つかりません。縫製後に名前が変わったか削除されています",
    MSG_NO_KITSUKE: "Kitsuke がまだ完了していません。"
    "シミュレーションの前に Yohsai で GRAVITY を押してください",
    MSG_NO_SEAMS: "縫製データに縫い目がありません。"
    "Yohsai で GRAVITY をもう一度押してください",
    MSG_ODD_SEAMS: "縫い目リストの要素が {count} 個で、ペアになりません。"
    "縫製データが壊れています",
    MSG_SEAMS_OUT_OF_RANGE: "{count} 組の縫い目が、この服の {total} 頂点の外を"
    "指しています。別の服の縫製データです",
    MSG_SELF_PAIRS: "{count} 組の縫い目が同じ頂点どうしを結んでいます。"
    "縫製データが壊れています",
    MSG_MARKED_MESHES: "Yohsai の縫製データなし。マーク済みメッシュとして扱います",
    MSG_PINCH_POINTS: "{count}/{total} 本の縫い目が {mm} mm 以上開いています。"
    "ピンチポイントなので prep で溶接します",
    MSG_GARMENT_LINE: "{panels} パネル / {verts} 頂点",
    MSG_GARMENT_SEAMS: " / 縫い目 {seams}",
    MSG_GARMENT_KITSUKE: " / kitsuke r{revision}",
    MSG_WIDEST_SEAM: "最も開いた縫い目 {mm} mm",
    MSG_PICK_BODY: "当たり判定になるボディを選んでください",
    MSG_NO_BODY: "ボディが選ばれていません",
    MSG_NOT_A_MESH: "『{name}』はメッシュではありません",
    MSG_BODY_VERTS: "ボディ {verts} 頂点",
    MSG_BODY_ANIMATED: "ボディはアニメーションしています",
    MSG_BODY_ANIMATED_OVER: "ボディは {start}–{end} でアニメーションしています",
    MSG_BODY_STATIC: "ボディは動きません",
    MSG_START_BEFORE_ANIMATION: "フレーム {frame} はボディのアニメーション開始"
    "（{start}）より前です。ここではボディが素の姿勢で、服を合わせた姿勢とは違います",
    MSG_EMPTY_RANGE: "フレーム範囲が空です",
    MSG_SOLVER_NOT_FOUND: "solver が見つかりません",
    MSG_SOLVER_LOOKED_IN: "ppf-cts-server が見つかりません。探した場所:",
    MSG_SOLVER_WONT_START: "solver を起動できません",
    MSG_SOLVER_STALE_BUILD: "solver の実行ファイルが CUDA バックエンドより古いです"
    "（{exe} と {dll}）。1 ステップ目で落ちる場合はこれが原因です。"
    "solver のリポジトリで `cargo build --release` を実行してください",
    MSG_VERSION_MISMATCH: "この solver はプロトコル v{their_protocol} / "
    "スキーマ v{their_schema}、ppf-flash はプロトコル v{our_protocol} / "
    "スキーマ v{our_schema} です",
    MSG_PREP_NO_BODY_SURFACE: "『{name}』に測れる面がありません",
    MSG_PREP_NO_GAP: "縫い目を開けませんでした: {mm} mm（ソルバーは {want} mm 必要）。"
    "2 枚のパネルがボディの反対側で固定されています",
    MSG_PREP_DONE: "コピーを作成: {verts} 頂点 / {faces} 面 / 縫い目 {seams}",
    MSG_PREP_GAP: "最も狭い縫い目の開き {mm} mm",
    MSG_PREP_WELDED: "ピンチポイント {count} 箇所を溶接",
    MSG_PREP_SMOOTHING: "折れの解消に {used}/{cap} パス使用",
    MSG_PREP_SMOOTHING_TIMEOUT: "折れの解消を {seconds} 秒で打ち切りました"
    "（{used}/{cap} パス）。このフレームでは服がボディの内側に入り込みすぎています",
    MSG_PREP_PASS: "服の折れを解消中: {used} パス目 / {verts} 頂点",
    MSG_PREP_STILL_FOLDED: "{verts} 頂点がまだ折れの中にあります。"
    "ソルバーがシーンを拒否する可能性があります",
    MSG_PREP_CLEAR: "折れは残っていません",
    MSG_PREP_PUSHED_OUT: "{count} 頂点をボディの外へ押し出しました",
    MSG_PREP_PATTERN_UV: "布の目はパターン座標から取得しました",
    MSG_PREP_NO_PATTERN: "パターン座標なし。布の目の方向なしでシミュレーションします",
    MSG_CHECKS_PASSED: "入力は問題ありません。"
    "ソルバーへの受け渡しがまだ未実装です（{frames} フレーム）",
    MSG_DETAIL_GARMENT: "服: {name} — {panels} パネル / {verts} 頂点 / "
    "縫い目 {seams}（{source}）",
    MSG_DETAIL_WIDEST: "最も開いた縫い目: {mm} mm",
    MSG_DETAIL_BODY_ANIMATED: "ボディ: {name} — {verts} 頂点、アニメーションあり",
    MSG_DETAIL_BODY_STATIC: "ボディ: {name} — {verts} 頂点、動かない",
    MSG_DETAIL_FRAMES: "フレーム: {start}–{end}（{count}）",
    MSG_DETAIL_CAPTURE: "キャプチャ: {millions} M 頂点位置",
    MSG_DETAIL_SOLVER: "solver: {raw}",
    MSG_CAPTURE_NO_MESH: "『{name}』はフレーム {frame} でメッシュを返しませんでした",
    MSG_CAPTURE_TOPOLOGY_CHANGED: "『{name}』の頂点数がフレーム {frame} で "
    "{was} から {now} に変わりました。"
    "コライダーは範囲全体で同じ頂点でなければなりません",
    MSG_CAPTURE_DONE: "ボディを {frames} フレーム分キャプチャ: {verts} 頂点 / "
    "{millions} M 位置 / {seconds} 秒",
    MSG_CAPTURE_PROGRESS: "ボディをキャプチャ中: {done}/{total} フレーム",
    MSG_SOLVE_NO_READY: "solver は起動しましたが、準備完了を報告しませんでした",
    MSG_SOLVE_SENDING: "シーンを solver に送信中",
    MSG_SOLVE_BUILDING: "solver がシーンを検査中",
    MSG_SOLVE_RUNNING: "シミュレーション中",
    MSG_SOLVE_TIMEOUT: "待機を打ち切りました: {label}",
    MSG_SOLVE_REFUSED: "solver がシーンを拒否しました。"
    "原文は［詳細］にあります。よくある原因は、布がまだ自分自身を貫通していることです",
    MSG_SOLVE_FAILED: "シミュレーションが完走せずに停止しました",
    MSG_SOLVE_NO_FRAMES: "{root} にフレームが出力されませんでした",
    MSG_SOLVE_DONE: "『{name}』をシミュレーション: {frames} フレーム / {seconds} 秒",
    MSG_SOLVE_STOPPED_FOLDED: "布が自分自身を貫通したため",
    MSG_SOLVE_PARTIAL: "『{name}』: {frames} フレームを取り込みました。"
    "{reason}フレーム {frame} で停止しました",
    MSG_SOLVE_CACHE: "キャッシュ: {path}",
    MSG_SOLVE_PROGRESS: "{label} — フレーム {frame}",
    MSG_SOLVE_CANCELLED: "中止しました",
    MSG_READY_TO_SEND: "『{name}』とキャプチャ済み {frames} フレームは準備できました。"
    "送信がまだ未実装です",
    MSG_DETAIL_SOLVER_SAID: "solver の原文:",
    MSG_DETAIL_IMPLEMENTED: "実装済み: 服の読み込み・検証・solver バージョン確認・"
    "コピー上の prep・ボディキャプチャ",
    MSG_DETAIL_MISSING: "未実装は ppf-flash 側だけ: 送信と実行・キャッシュ取り込み"
    "（ソルバー本体は完成済みで、そのまま使います）",
    MSG_NOTHING_RECORDED: "まだ記録がありません",
    MSG_DETAILS_BUTTON: "詳細",
    TIP_CLOTH: "仕上がった服。Yohsai の服コレクション、"
    "またはメッシュが入った任意のコレクション",
    TIP_BODY: "当たり判定になるボディ。通常はリグ入りでアニメーションしており、"
    "自動でキャプチャされます。確認は求めません",
    TIP_RUN: "服をボディの上でシミュレーションする",
    TIP_DETAIL: "状態表示の元になった正確なテキストを表示する",
}

translations = {"ja_JP": {("*", msgid): text for msgid, text in JA.items()}}


def t(msgid: str, **values) -> str:
    """One message, translated if Blender is in a language we cover.

    A bad placeholder in a translation must not take the panel down with it, so a
    formatting failure falls back to the English original rather than raising
    inside `draw()`.
    """
    text = pgettext_iface(msgid)
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError):
        return msgid.format(**values)


def register() -> None:
    bpy.app.translations.register(__package__, translations)


def unregister() -> None:
    bpy.app.translations.unregister(__package__)
