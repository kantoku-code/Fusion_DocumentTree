import json
import os
import threading
import time
import traceback

import adsk.core

from ... import config
from ...lib import fusionAddInUtils as futil
from .DataFileContainer import DataFileContainer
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

# サムネイル非同期取得用
THUMB_POLL_INTERVAL = 0.2
THUMB_TIMEOUT = 60
_thumbFutures = {}  # {fileKey: DataObjectFuture}
_thumbGeneration = 0
_thumbStopEvent: threading.Event = None
_thumbThread: threading.Thread = None
_thumbStartTime = 0


# Executed when add-in is run.
def start():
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
def stop():
    # ロード停止
    global _loadId, _isLoading
    _loadId += 1
    _isLoading = False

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


def command_created(args: adsk.core.CommandCreatedEventArgs):
    futil.log(f"{CMD_NAME}: Command created event.")

    futil.add_handler(
        args.command.execute, command_execute, local_handlers=local_handlers
    )
    futil.add_handler(
        args.command.destroy, command_destroy, local_handlers=local_handlers
    )


def command_execute(args: adsk.core.CommandEventArgs):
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


def palette_closed(args: adsk.core.UserInterfaceGeneralEventArgs):
    # 閉じる = 非表示のため、ハンドラは保持する
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")


def palette_navigating(args: adsk.core.NavigationEventArgs):
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")


def palette_incoming(html_args: adsk.core.HTMLEventArgs):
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

    except Exception:
        futil.log("Failed:\n{}".format(traceback.format_exc()))


def _parse_node_ref(data: str):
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
    id, fileId = _parse_node_ref(data)
    return _get_container().resolveDataFile(id, fileId, latest)


def _get_container() -> DataFileContainer:
    global _dataContainer
    if _dataContainer is None:
        _dataContainer = DataFileContainer()
    return _dataContainer


def _get_palette() -> adsk.core.Palette:
    palette = ui.palettes.itemById(PALETTE_ID)
    if not palette or not palette.isValid:
        return None
    return palette


def _get_active_file_id():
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


def _send_to_palette(palette: adsk.core.Palette, action: str, data: dict):
    palette.sendInfoToHTML(action, json.dumps(data))


def _send_status(palette: adsk.core.Palette, loadId: int, state: str, text: str, count: int = 0):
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


def _send_error_to_palette(msg: str):
    try:
        palette = _get_palette()
        if not palette:
            return

        _send_status(palette, _loadId, "error", msg)
    except Exception:
        futil.log("Failed to send error:\n{}".format(traceback.format_exc()))


def _fire_start_load(force: bool):
    eventArgs = {"action": "startLoad", "force": force}
    if not app.fireCustomEvent(_myCustomEventId, json.dumps(eventArgs)):
        _send_error_to_palette("Error: Failed to fire startLoad event.")


def _fire_load_step(loadId: int) -> bool:
    eventArgs = {"action": "loadStep", "loadId": loadId}
    info = json.dumps(eventArgs)
    if app.fireCustomEvent(_myCustomEventId, info):
        return True

    # 失敗時は別スレッドで再試行する
    def retry():
        # 注意: このスレッドからは fireCustomEvent 以外のFusion APIを呼ばないこと
        for _ in range(LOAD_STEP_RETRY_COUNT):
            time.sleep(LOAD_STEP_RETRY_INTERVAL)
            if loadId != _loadId:
                return
            try:
                if app.fireCustomEvent(_myCustomEventId, info):
                    return
            except Exception:
                break
        print(f"Failed to fire loadStep event. (loadId: {loadId})")

    threading.Thread(target=retry, daemon=True).start()
    return True


def command_destroy(args: adsk.core.CommandEventArgs):
    futil.log(f"{CMD_NAME}: {args.firingEvent.name}")

    global local_handlers
    local_handlers = []


class MyCustomEventHandle(adsk.core.CustomEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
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

            futil.log(f"{CMD_NAME}: {args.firingEvent.name}")
            futil.log(f"Custom Event Info: {args.additionalInfo}")

            if action == "startLoad":
                _start_load(bool(eventArgs.get("force")))
        except Exception:
            futil.log("Failed:\n{}".format(traceback.format_exc()))


def _start_load(force: bool):
    """
    ロード開始
    キャッシュがあれば先に表示し(buffer)、無ければ空のツリーに順次表示する(live)

    :param force: Falseの場合、同じファイルのロード中なら何もしない
    """
    global _loadId, _isLoading, _loadActiveId, _dataContainer

    palette = _get_palette()
    if not palette:
        return

    activeId = _get_active_file_id()
    if not force and _isLoading and activeId == _loadActiveId:
        futil.log("Loading in progress. Skip startLoad.")
        return

    _loadId += 1
    loadId = _loadId

    # 前回のサムネイル取得を破棄
    _stop_thumbnail_polling()

    futil.log(f"Start loading data... (loadId: {loadId})")
    _dataContainer = DataFileContainer()
    _isLoading = True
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


def _abort_load(msg: str = ""):
    """
    ロードの中止 (次回のボタン押下で再読み込みされるようにする)
    """
    global _isLoading, _loadActiveId
    _isLoading = False
    _loadActiveId = None
    if msg:
        _send_error_to_palette(msg)


def _cancel_load():
    """
    実行中のロードとサムネイル取得を止める
    """
    global _loadId
    _loadId += 1
    _stop_thumbnail_polling()
    _abort_load()


def _load_step(loadId):
    """
    ロードを1ステップ進める (メインスレッドで実行)
    """
    global _isLoading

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

        if not done:
            _send_status(palette, loadId, "loading", config.MESSAGES["Loading"].format(count), count)
            if not _fire_load_step(loadId):
                raise Exception("Failed to fire loadStep event.")
            return

        # 完了
        if container.errorMessage:
            _abort_load(container.errorMessage)
            return

        if len(container.getNodes()) < 1:
            _abort_load(config.MESSAGES["NoDataError"])
            return

        _isLoading = False
        _send_status(palette, loadId, "done", config.MESSAGES["LoadDone"].format(count), count)
        _send_to_palette(palette, "done", {"loadId": loadId})
        futil.log("Data sent to palette.")

        TreeStore.saveTree(container.activeId, container.getNodes())

        # ツリー送信後にサムネイル取得を開始
        try:
            _start_thumbnail_polling(container)
        except Exception:
            futil.log("Failed to start thumbnails:\n{}".format(traceback.format_exc()))
    except Exception as e:
        futil.log("Failed:\n{}".format(traceback.format_exc()))
        _abort_load(f"Error: {e}")


def _start_thumbnail_polling(container: DataFileContainer):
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

    def worker():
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


def _stop_thumbnail_polling(wait: bool = False):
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


def _poll_thumbnails(generation):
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
def execOpenDataFiles(dataFiles: list):
    docs: adsk.core.Documents = futil.app.documents

    def getDocFromDatafileId(id) -> adsk.fusion.FusionDocument:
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
