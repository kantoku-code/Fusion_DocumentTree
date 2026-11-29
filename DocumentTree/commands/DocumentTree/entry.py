import json
import os
import threading
import time
import traceback

import adsk.core

from ... import config
from ...lib import fusionAddInUtils as futil
from .DataFileContainer import DataFileContainer
from . import Exporter as ExporterModule
from . import TreeStore

app = adsk.core.Application.get()
ui = app.userInterface

# TODO ********************* Change these names *********************
CMD_ID = f"{config.COMPANY_NAME}_{config.ADDIN_NAME}_DocumentTree"
CMD_NAME = config.CMD_NAME
CMD_Description = config.CMD_Description
PALETTE_NAME = config.PALETTE_NAME
IS_PROMOTED = True

# Using "global" variables by referencing values from /config.py
PALETTE_ID = config.sample_palette_id

# Specify the full path to the local html. You can also use a web URL
# such as 'https://www.autodesk.com/'
PALETTE_URL = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "resources", "html", "index.html"
)

# The path function builds a valid OS path. This fixes it to be a valid local URL.
PALETTE_URL = PALETTE_URL.replace("\\", "/")

# Set a default docking behavior for the palette
PALETTE_DOCKING = adsk.core.PaletteDockingStates.PaletteDockStateRight

# TODO *** Define the location where the command button will be created. ***
# This is done by specifying the workspace, the tab, and the panel, and the
# command it will be inserted beside. Not providing the command to position it
# will insert it at the end.
WORKSPACE_ID = config.WORKSPACE_ID
TAB_ID = config.TAB_ID
TAB_NAME = config.TAB_NAME
PANEL_ID = config.PANEL_ID
PANEL_NAME = config.PANEL_NAME
PANEL_AFTER = config.PANEL_AFTER

COMMAND_BESIDE_ID = ""


# Resource location for command icons, here we assume a sub folder in this directory named "resources".
ICON_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "")

# Local list of event handlers used to maintain a reference so
# they are not released and garbage collected.
local_handlers = []

_dataContainer: DataFileContainer = None
_myCustomEventId = "MyCustomEventId"
_customEvent: adsk.core.CustomEvent = None
_customEventHandler: adsk.core.CustomEventHandler = None
palette_handlers = []

# 段階的ロード用
LOAD_STEP_BUDGET = 0.03
LOAD_STEP_RETRY_COUNT = 20      # loadStep発火失敗時の再試行回数
LOAD_STEP_RETRY_INTERVAL = 0.1  # 再試行間隔(秒)
_loadId = 0             # ロードの世代番号 (古いロードのstepは無視する)
_isLoading = False
_loadActiveId = None    # ロード中/最後にロードしたアクティブDataFile.id
_loadTreeDone = False   # ツリー構造の読み込みが完了したか (以降はバージョン確認のみ)

# エクスポート用
EXPORT_STEP_BUDGET = 0.03
_exportId = 0                   # エクスポートの世代番号
_exporter: ExporterModule.Exporter = None      # 実行中のエクスポート

# サムネイル非同期取得用
THUMB_POLL_INTERVAL = 0.2
THUMB_TIMEOUT = 60
_thumbFutures = {}  # {fileKey: DataObjectFuture}
_thumbGeneration = 0
_thumbStopEvent: threading.Event = None
_thumbThread: threading.Thread = None
_thumbStartTime = 0


# Executed when add-in is run.
def start() -> None:
    """
    アドイン開始時の処理 (コマンド・ボタン・CustomEventの登録)
    """
    # コマンドの定義を作成する。
    cmd_def = ui.commandDefinitions.addButtonDefinition(
        CMD_ID, CMD_NAME, CMD_Description, ICON_FOLDER
    )

    # コマンド作成イベントのイベントハンドラを定義します。
    # このハンドラは、ボタンがクリックされたときに呼び出されます。
    futil.add_handler(cmd_def.commandCreated, command_created)

    # ******** ユーザーがコマンドを実行できるように、UIにボタンを追加します。 ********
    # ボタンが作成される対象のワークスペースを取得します。
    workspace = ui.workspaces.itemById(WORKSPACE_ID)

    toolbar_tab = workspace.toolbarTabs.itemById(TAB_ID)
    if toolbar_tab is None:
        toolbar_tab = workspace.toolbarTabs.add(TAB_ID, TAB_NAME)

    # ボタンが作成されるパネルを取得します。
    panel = workspace.toolbarPanels.itemById(PANEL_ID)
    if panel is None:
        panel = toolbar_tab.toolbarPanels.add(PANEL_ID, PANEL_NAME, PANEL_AFTER, False)

    # 指定された既存のコマンドの後に、UI のボタンコマンド制御を作成します。
    control = panel.controls.addCommand(cmd_def, COMMAND_BESIDE_ID, False)

    # コマンドをメインツールバーに昇格させるかどうかを指定します。
    control.isPromoted = IS_PROMOTED

    # CustomEventの登録
    global _myCustomEventId, _customEvent, _customEventHandler
    try:
        futil.app.unregisterCustomEvent(_myCustomEventId)
    except Exception:
        pass
    _customEvent = futil.app.registerCustomEvent(_myCustomEventId)
    _customEventHandler = MyCustomEventHandle()
    _customEvent.add(_customEventHandler)


# Executed when add-in is stopped.
def stop() -> None:
    """
    アドイン停止時の処理 (ロード停止、UI要素・CustomEventの解除)
    """
    # ロード停止
    global _loadId, _isLoading
    _loadId += 1
    _isLoading = False
    _cancel_export()

    # Get the various UI elements for this command
    workspace = ui.workspaces.itemById(WORKSPACE_ID)
    panel = workspace.toolbarPanels.itemById(PANEL_ID)
    command_control = panel.controls.itemById(CMD_ID)
    command_definition = ui.commandDefinitions.itemById(CMD_ID)
    palette = ui.palettes.itemById(PALETTE_ID)

    # Delete the button command control
    if command_control:
        command_control.deleteMe()

    # Delete the command definition
    if command_definition:
        command_definition.deleteMe()

    # Delete the Palette
    if palette:
        palette.deleteMe()

    # サムネイルのポーリング停止 (CustomEvent解除前にスレッド終了を待つ)
    _stop_thumbnail_polling(wait=True)

    # Unregister CustomEvent
    global _myCustomEventId
    futil.app.unregisterCustomEvent(_myCustomEventId)

    global _customEventHandler
    _customEventHandler = None

    global palette_handlers
    palette_handlers = []


def command_created(args: adsk.core.CommandCreatedEventArgs) -> None:
    """
    コマンド作成イベントハンドラ (execute/destroyハンドラを登録する)

    :param args: コマンド作成イベントの引数
    """
    futil.log(f"{CMD_NAME}: Command created event.")

    futil.add_handler(
        args.command.execute, command_execute, local_handlers=local_handlers
    )
    futil.add_handler(
        args.command.destroy, command_destroy, local_handlers=local_handlers
    )


def command_execute(args: adsk.core.CommandEventArgs) -> None:
    """
    コマンド実行イベントハンドラ (パレットの表示・作成)

    :param args: コマンドイベントの引数
    """
    # General logging for debug.
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")

    palettes = ui.palettes
    palette = palettes.itemById(PALETTE_ID)

    # 既存パレットは再利用する (表示するだけ)
    if palette and palette.isValid:
        palette.isVisible = True

        # アクティブファイルが前回のロードと異なる場合のみ読み込む
        activeId = _get_active_file_id()
        if activeId != _loadActiveId:
            _fire_start_load(False)
        return

    # 実行中のロードを止める (新しいパレットのhtmlLoadedで改めて開始する)
    _cancel_load()

    palette = palettes.add(
        id=PALETTE_ID,
        name=PALETTE_NAME,
        htmlFileURL=PALETTE_URL,
        isVisible=True,
        showCloseButton=True,
        isResizable=True,
        width=400,
        height=300,
        useNewWebBrowser=True,
    )
    palette.isVisible = True

    # 新しいパレット用のハンドラ (ロードはhtmlLoadedで開始する)
    global palette_handlers
    palette_handlers = []
    futil.add_handler(palette.closed, palette_closed, local_handlers=palette_handlers)
    futil.add_handler(palette.navigatingURL, palette_navigating, local_handlers=palette_handlers)
    futil.add_handler(palette.incomingFromHTML, palette_incoming, local_handlers=palette_handlers)

    if palette.dockingState == adsk.core.PaletteDockingStates.PaletteDockStateFloating:
        palette.dockingState = PALETTE_DOCKING


def palette_closed(args: adsk.core.UserInterfaceGeneralEventArgs) -> None:
    """
    パレットclosedイベントハンドラ

    :param args: UI一般イベントの引数
    """
    # 閉じる = 非表示のため、ハンドラは保持する
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")


def palette_navigating(args: adsk.core.NavigationEventArgs) -> None:
    """
    パレットnavigatingURLイベントハンドラ

    :param args: ナビゲーションイベントの引数
    """
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")


def palette_incoming(html_args: adsk.core.HTMLEventArgs) -> None:
    """
    HTMLからのメッセージ受信イベントハンドラ (actionごとに処理を振り分ける)

    :param html_args: HTMLイベントの引数
    """
    futil.log(f"{CMD_NAME}: {html_args.firingEvent.name}")

    try:
        action = html_args.action
        html_args.returnData = ""

        if action == "htmlLoaded":
            futil.log(f"{CMD_NAME}: htmlLoaded received.")
            # 起動時 設定を返し、ロードはCustomEventで非同期に開始する
            html_args.returnData = json.dumps({"settings": TreeStore.loadSettings()})
            _fire_start_load(True)

        elif action == "reload":
            # 再読み込み
            _fire_start_load(True)

        elif action == "open_active":
            # オープン時
            # キャッシュ表示のノードは古いバージョンを開かないよう最新版を取得する
            datafile = _resolve_data_file(html_args.data, latest=True)
            if not datafile:
                return

            execOpenDataFiles([datafile])

        elif action == "getTooltip":
            # ツールチップ取得 (オンデマンド)
            id, fileId = _parse_node_ref(html_args.data)
            html_args.returnData = _get_container().getTooltip(id, fileId)

        elif action == "saveSettings":
            TreeStore.saveSettings(json.loads(html_args.data))

        elif action == "export":
            # エクスポート (保存ダイアログはCustomEvent側で表示する)
            obj = json.loads(html_args.data or "{}")
            fmt = obj.get("format") if isinstance(obj, dict) else None
            eventArgs = {"action": "startExport", "format": fmt}
            if not app.fireCustomEvent(_myCustomEventId, json.dumps(eventArgs)):
                _send_export_status("error", config.MESSAGES["ExportError"].format("Failed to fire startExport event."))

    except Exception:
        futil.log("Failed:\n{}".format(traceback.format_exc()))


def _parse_node_ref(data: str) -> tuple[int | None, str | None]:
    """
    {"id": int, "fileId": str|null} の解析

    :return: (id, fileId)
    """
    obj = json.loads(data)
    if not isinstance(obj, dict):
        return None, None

    id = obj.get("id")
    try:
        id = int(id)
    except Exception:
        id = None

    fileId = obj.get("fileId")
    if not isinstance(fileId, str) or not fileId:
        fileId = None

    return id, fileId


def _resolve_data_file(data: str, latest: bool = False) -> adsk.core.DataFile:
    """
    ノード参照のJSON文字列からDataFileを解決する

    :param data: {"id": int, "fileId": str|null} のJSON文字列
    :param latest: Trueの場合、最新バージョンを取得する
    :return: 解決したDataFile
    """
    id, fileId = _parse_node_ref(data)
    return _get_container().resolveDataFile(id, fileId, latest)


def _get_container() -> DataFileContainer:
    """
    DataFileContainerを取得する (未生成なら作成)
    """
    global _dataContainer
    if _dataContainer is None:
        _dataContainer = DataFileContainer()
    return _dataContainer


def _get_palette() -> adsk.core.Palette:
    """
    パレットを取得する (存在しない/無効な場合はNone)
    """
    palette = ui.palettes.itemById(PALETTE_ID)
    if not palette or not palette.isValid:
        return None
    return palette


def _get_active_file_id() -> str | None:
    """
    アクティブドキュメントのDataFile.id (未保存などで無い場合はNone)
    """
    try:
        doc = app.activeDocument
        if not doc:
            return None
        dataFile = doc.dataFile
        if not dataFile:
            return None
        return dataFile.id
    except Exception:
        return None


def _send_to_palette(palette: adsk.core.Palette, action: str, data: dict) -> None:
    """
    パレットへ情報をJSONで送信する

    :param palette: 送信先のパレット
    :param action: アクション名
    :param data: 送信するデータ
    """
    palette.sendInfoToHTML(action, json.dumps(data))


def _send_status(palette: adsk.core.Palette, loadId: int, state: str, text: str, count: int = 0) -> None:
    """
    ロード状況(status)をパレットへ送信する

    :param palette: 送信先のパレット
    :param loadId: ロードの世代番号
    :param state: 状態 (loading / done / error など)
    :param text: 表示メッセージ
    :param count: 処理済みファイル数
    """
    _send_to_palette(
        palette,
        "status",
        {
            "loadId": loadId,
            "state": state,
            "text": text,
            "count": count,
        },
    )


def _send_error_to_palette(msg: str) -> None:
    """
    エラーメッセージをパレットへ送信する

    :param msg: エラーメッセージ
    """
    try:
        palette = _get_palette()
        if not palette:
            return

        _send_status(palette, _loadId, "error", msg)
    except Exception:
        futil.log("Failed to send error:\n{}".format(traceback.format_exc()))


def _fire_start_load(force: bool) -> None:
    """
    startLoadのCustomEventを発火する (失敗時はパレットへエラー送信)

    :param force: Falseの場合、同じファイルのロード中なら開始しない
    """
    eventArgs = {"action": "startLoad", "force": force}
    if not app.fireCustomEvent(_myCustomEventId, json.dumps(eventArgs)):
        _send_error_to_palette("Error: Failed to fire startLoad event.")


def _fire_load_step(loadId: int) -> bool:
    """
    loadStepのCustomEventを発火する (失敗時は別スレッドで再試行)

    :param loadId: ロードの世代番号
    :return: 発火に成功した、または再試行を開始した場合True
    """
    eventArgs = {"action": "loadStep", "loadId": loadId}
    return _fire_with_retry(json.dumps(eventArgs), lambda: loadId == _loadId)


def _fire_export_step(exportId: int) -> bool:
    """
    exportStepのCustomEventを発火する (失敗時は別スレッドで再試行)

    :param exportId: エクスポートの世代番号
    :return: 発火に成功した、または再試行を開始した場合True
    """
    eventArgs = {"action": "exportStep", "exportId": exportId}
    return _fire_with_retry(json.dumps(eventArgs), lambda: exportId == _exportId)


def _fire_with_retry(info: str, isCurrent) -> bool:
    """
    CustomEventを発火する (失敗時は別スレッドで再試行)

    :param info: additionalInfo
    :param isCurrent: 再試行を続けるか判定する関数 (古い世代になったらFalse)
    :return: 発火に成功した、または再試行を開始した場合True
    """
    if app.fireCustomEvent(_myCustomEventId, info):
        return True

    # 失敗時は別スレッドで再試行する
    def retry() -> None:
        """
        イベント発火の再試行
        """
        # 注意: このスレッドからは fireCustomEvent 以外のFusion APIを呼ばないこと
        for _ in range(LOAD_STEP_RETRY_COUNT):
            time.sleep(LOAD_STEP_RETRY_INTERVAL)
            if not isCurrent():
                return
            try:
                if app.fireCustomEvent(_myCustomEventId, info):
                    return
            except Exception:
                break
        print(f"Failed to fire event. ({info})")

    threading.Thread(target=retry, daemon=True).start()
    return True


def command_destroy(args: adsk.core.CommandEventArgs) -> None:
    """
    コマンド破棄イベントハンドラ

    :param args: コマンドイベントの引数
    """
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")

    global local_handlers
    local_handlers = []


class MyCustomEventHandle(adsk.core.CustomEventHandler):
    """
    CustomEventハンドラ (startLoad / loadStep / pollThumbnails を処理する)
    """

    def __init__(self) -> None:
        super().__init__()

    def notify(self, args: adsk.core.CustomEventArgs) -> None:
        """
        CustomEvent受信時の処理

        :param args: CustomEventの引数
        """
        try:
            if not args.additionalInfo:
                return

            eventArgs = json.loads(args.additionalInfo)
            action = eventArgs.get("action")

            # 高頻度のためログは出さない
            if action == "pollThumbnails":
                _poll_thumbnails(eventArgs.get("generation"))
                return

            if action == "loadStep":
                _load_step(eventArgs.get("loadId"))
                return

            if action == "exportStep":
                _export_step(eventArgs.get("exportId"))
                return

            futil.log(f"{CMD_NAME}: {args.firingEvent.name}")
            futil.log(f"Custom Event Info: {args.additionalInfo}")

            if action == "startLoad":
                _start_load(bool(eventArgs.get("force")))
            elif action == "startExport":
                _start_export(eventArgs.get("format"))
        except Exception:
            futil.log("Failed:\n{}".format(traceback.format_exc()))


def _start_load(force: bool) -> None:
    """
    ロード開始
    キャッシュがあれば先に表示し(buffer)、無ければ空のツリーに順次表示する(live)

    :param force: Falseの場合、同じファイルのロード中なら何もしない
    """
    global _loadId, _isLoading, _loadActiveId, _dataContainer, _loadTreeDone

    palette = _get_palette()
    if not palette:
        return

    activeId = _get_active_file_id()
    if not force and _isLoading and activeId == _loadActiveId:
        futil.log("Loading in progress. Skip startLoad.")
        return

    _loadId += 1
    loadId = _loadId

    # 前回のサムネイル取得・エクスポートを破棄
    _stop_thumbnail_polling()
    _cancel_export()

    futil.log(f"Start loading data... (loadId: {loadId})")
    _dataContainer = DataFileContainer()
    _isLoading = True
    _loadTreeDone = False
    _loadActiveId = activeId

    try:
        mode = "live"
        nodes = TreeStore.loadTree(activeId) if activeId else None
        if nodes:
            _send_to_palette(
                palette,
                "tree",
                {
                    "loadId": loadId,
                    "source": "cache",
                    "nodes": nodes,
                },
            )
            mode = "buffer"
            futil.log(f"Tree sent from cache. ({len(nodes)} nodes)")

        _send_to_palette(palette, "begin", {"loadId": loadId, "mode": mode})
        _send_status(palette, loadId, "loading", config.MESSAGES["Loading"].format(0), 0)

        if not _fire_load_step(loadId):
            raise Exception("Failed to fire loadStep event.")
    except Exception as e:
        futil.log("Failed:\n{}".format(traceback.format_exc()))
        _abort_load(f"Error: {e}")


def _abort_load(msg: str = "") -> None:
    """
    ロードの中止 (次回のボタン押下で再読み込みされるようにする)
    """
    global _isLoading, _loadActiveId, _loadTreeDone
    _isLoading = False
    _loadTreeDone = False
    _loadActiveId = None
    if msg:
        _send_error_to_palette(msg)


def _cancel_load() -> None:
    """
    実行中のロードとサムネイル取得・エクスポートを止める
    """
    global _loadId
    _loadId += 1
    _stop_thumbnail_polling()
    _cancel_export()
    _abort_load()


def _load_step(loadId: int) -> None:
    """
    ロードを1ステップ進める (メインスレッドで実行)
    ツリー構造が揃った時点で done を送り、以降はバージョン情報 (patchNodes) を送る
    """
    global _isLoading, _loadTreeDone

    # 古いロードのstepは無視
    if loadId != _loadId or not _isLoading:
        return

    palette = _get_palette()
    if not palette:
        futil.log("Palette not found. Load stopped.")
        _abort_load()
        return

    container = _dataContainer
    try:
        nodes, done = container.step(LOAD_STEP_BUDGET)
        count = container.fileNodeCount

        if len(nodes) > 0:
            _send_to_palette(palette, "addNodes", {"loadId": loadId, "nodes": nodes})

        if done:
            # エラー・データなし (ツリー完了前に終わった場合)
            if container.errorMessage:
                _abort_load(container.errorMessage)
                return

            if len(container.getNodes()) < 1:
                _abort_load(config.MESSAGES["NoDataError"])
                return

        # ツリー構造の完了 (バージョン確認の前)
        if not _loadTreeDone and (done or container.isCheckingVersions):
            _loadTreeDone = True
            _send_status(palette, loadId, "done", _load_done_text(container), count)
            _send_to_palette(palette, "done", {"loadId": loadId})
            futil.log("Data sent to palette.")

            TreeStore.saveTree(container.activeId, container.getNodes())

            # ツリー送信後にサムネイル取得を開始
            try:
                _start_thumbnail_polling(container)
            except Exception:
                futil.log("Failed to start thumbnails:\n{}".format(traceback.format_exc()))

        # バージョン情報
        patches = container.popPatches()
        if len(patches) > 0:
            checked, total = container.versionProgress
            _send_to_palette(
                palette,
                "patchNodes",
                {"loadId": loadId, "patches": patches, "checked": checked, "total": total},
            )

        if not done:
            if not _loadTreeDone:
                _send_status(palette, loadId, "loading", config.MESSAGES["Loading"].format(count), count)
            if not _fire_load_step(loadId):
                raise Exception("Failed to fire loadStep event.")
            return

        # 全完了 (バージョン情報込みでキャッシュを更新)
        _isLoading = False
        _send_status(palette, loadId, "done", _load_done_text(container), count)
        TreeStore.saveTree(container.activeId, container.getNodes())
        futil.log("Version check completed.")
    except Exception as e:
        futil.log("Failed:\n{}".format(traceback.format_exc()))
        _abort_load(f"Error: {e}")


def _load_done_text(container: DataFileContainer) -> str:
    """
    完了時のステータス文字列 (最新でない参照があれば件数を付ける)
    """
    count = container.fileNodeCount
    outdated = sum(1 for n in container.getNodes() if n.get("outdated"))
    if outdated > 0:
        return config.MESSAGES["LoadDoneOutdated"].format(count, outdated)
    return config.MESSAGES["LoadDone"].format(count)


# ***** エクスポート *****

def _send_export_status(state: str, text: str, done: int = 0, total: int = 0) -> None:
    """
    エクスポート状況をパレットへ送信する

    :param state: running / done / error / cancel
    :param text: 表示メッセージ
    """
    try:
        palette = _get_palette()
        if not palette:
            return
        _send_to_palette(
            palette,
            "exportStatus",
            {"state": state, "text": text, "done": done, "total": total},
        )
    except Exception:
        futil.log("Failed to send export status:\n{}".format(traceback.format_exc()))


def _cancel_export() -> None:
    """
    実行中のエクスポートを止める
    """
    global _exportId, _exporter
    _exportId += 1
    _exporter = None


def _start_export(fmt: str) -> None:
    """
    エクスポート開始 (保存先を選択し、ファイル情報の収集を始める)

    :param fmt: "csv" / "json"
    """
    global _exportId, _exporter

    if fmt not in ExporterModule.FORMATS:
        _send_export_status("error", config.MESSAGES["ExportError"].format(f"Unknown format: {fmt}"))
        return

    if _exporter is not None:
        futil.log("Export in progress. Skip startExport.")
        return

    container = _dataContainer
    if not _loadTreeDone or container is None or container.errorMessage or len(container.getNodes()) < 1:
        _send_export_status("error", config.MESSAGES["ExportNotReady"])
        return

    try:
        dlg = ui.createFileDialog()
        dlg.isMultiSelectEnabled = False
        dlg.title = config.MESSAGES["ExportTitle"]
        dlg.filter = "CSV (*.csv)" if fmt == "csv" else "JSON (*.json)"
        dlg.initialFilename = ExporterModule.defaultFileName(container, fmt)
        if dlg.showSave() != adsk.core.DialogResults.DialogOK:
            _send_export_status("cancel", "")
            return

        path = dlg.filename
        if not path.lower().endswith(f".{fmt}"):
            path += f".{fmt}"

        _exportId += 1
        exportId = _exportId
        _exporter = ExporterModule.Exporter(container, fmt, path)
        done, total = _exporter.progress
        futil.log(f"Start export: {path} ({total} files)")
        _send_export_status("running", config.MESSAGES["Exporting"].format(done, total), done, total)

        if not _fire_export_step(exportId):
            raise Exception("Failed to fire exportStep event.")
    except Exception as e:
        futil.log("Export Failed:\n{}".format(traceback.format_exc()))
        _exporter = None
        _send_export_status("error", config.MESSAGES["ExportError"].format(e))


def _export_step(exportId: int) -> None:
    """
    エクスポートを1ステップ進める (メインスレッドで実行)
    """
    global _exporter

    # 古いエクスポートのstepは無視
    if exportId != _exportId or _exporter is None:
        return

    exporter = _exporter
    try:
        collected = exporter.step(EXPORT_STEP_BUDGET)
        done, total = exporter.progress

        if not collected:
            _send_export_status("running", config.MESSAGES["Exporting"].format(done, total), done, total)
            if not _fire_export_step(exportId):
                raise Exception("Failed to fire exportStep event.")
            return

        exporter.write()
        _exporter = None
        futil.log(f"Export completed: {exporter.path}")
        _send_export_status("done", config.MESSAGES["ExportDone"].format(exporter.path), done, total)
    except Exception as e:
        futil.log("Export Failed:\n{}".format(traceback.format_exc()))
        _exporter = None
        _send_export_status("error", config.MESSAGES["ExportError"].format(e))


def _start_thumbnail_polling(container: DataFileContainer) -> None:
    """
    サムネイルFutureを一括発行し、ポーリングスレッドを開始する
    """
    global _thumbFutures, _thumbStopEvent, _thumbStartTime, _thumbThread

    _stop_thumbnail_polling()

    futures = container.requestThumbnails()
    if len(futures) < 1:
        return

    _thumbFutures = futures
    _thumbStartTime = time.time()

    generation = _thumbGeneration
    stopEvent = threading.Event()
    _thumbStopEvent = stopEvent

    def worker() -> None:
        """
        サムネイル確認用のpollThumbnailsイベントを定期的に発火する
        """
        # 注意: このスレッドからは fireCustomEvent 以外のFusion APIを呼ばないこと
        info = json.dumps({"action": "pollThumbnails", "generation": generation})
        limit = time.time() + THUMB_TIMEOUT + 5
        while not stopEvent.wait(THUMB_POLL_INTERVAL):
            if time.time() > limit:
                break
            try:
                app.fireCustomEvent(_myCustomEventId, info)
            except Exception:
                break

    thread = threading.Thread(target=worker, daemon=True)
    _thumbThread = thread
    thread.start()


def _stop_thumbnail_polling(wait: bool = False) -> None:
    """
    ポーリングスレッドを停止し、Futureを破棄する

    :param wait: Trueの場合スレッドの終了を待つ (アドイン停止時用)
    """
    global _thumbFutures, _thumbStopEvent, _thumbGeneration, _thumbThread

    _thumbGeneration += 1
    if _thumbStopEvent:
        _thumbStopEvent.set()
    _thumbStopEvent = None
    _thumbFutures = {}

    if wait and _thumbThread and _thumbThread.is_alive():
        _thumbThread.join(timeout=1.0)
    _thumbThread = None


def _poll_thumbnails(generation: int) -> None:
    """
    サムネイルFutureの状態確認 (メインスレッドで実行)
    完了分をまとめてパレットへ送る
    """
    global _thumbFutures

    # 古い世代のイベントは無視
    if generation != _thumbGeneration:
        return

    if len(_thumbFutures) < 1:
        _stop_thumbnail_polling()
        return

    palette = _get_palette()
    if not palette:
        _stop_thumbnail_polling()
        return

    results = {}
    remaining = {}
    future: adsk.core.DataObjectFuture
    for fileKey, future in _thumbFutures.items():
        try:
            state = future.state
        except Exception:
            continue

        if state == adsk.core.FutureStates.ProcessingFutureState:
            remaining[fileKey] = future
            continue

        if state == adsk.core.FutureStates.FinishedFutureState:
            thumbnail = ""
            try:
                thumbnail = future.dataObject.getAsBase64String()
            except Exception:
                thumbnail = ""

            if thumbnail:
                results[fileKey] = thumbnail

        # 失敗したものは破棄

    _thumbFutures = remaining

    if len(results) > 0:
        try:
            _send_to_palette(palette, "thumbs", {"data": results})
        except Exception:
            futil.log("Failed to send thumbnails:\n{}".format(traceback.format_exc()))

    if len(remaining) < 1:
        futil.log(f"Thumbnails completed. ({time.time() - _thumbStartTime:.3f}s)")
        _stop_thumbnail_polling()
    elif time.time() - _thumbStartTime > THUMB_TIMEOUT:
        futil.log(f"Thumbnails timeout. remaining: {len(remaining)}")
        _stop_thumbnail_polling()


# ファイルを開く
def execOpenDataFiles(dataFiles: list[adsk.core.DataFile]) -> None:
    """
    DataFileを開く (既に開いている場合はアクティブ化する)

    :param dataFiles: 開くDataFileのリスト
    """
    docs: adsk.core.Documents = futil.app.documents

    def getDocFromDatafileId(id: str) -> adsk.fusion.FusionDocument:
        """
        DataFile.idに一致する開いているドキュメントを返す (無ければNone)
        """
        for d in docs:
            if not d.dataFile:
                continue

            if d.dataFile.id == id:
                return d
        return None

    df: adsk.core.DataFile
    df: adsk.core.DataFile
    try:
        for df in dataFiles:
            doc: adsk.fusion.FusionDocument = getDocFromDatafileId(df.id)
            adsk.doEvents()
            if doc:
                futil.log(f"{CMD_NAME}: call doc.activate")
                doc.activate()
            else:
                futil.log(f"{CMD_NAME}: call doc.open")
                docs.open(df)
    except Exception:
        futil.log("execOpenDataFiles Failed:\n{}".format(traceback.format_exc()))
