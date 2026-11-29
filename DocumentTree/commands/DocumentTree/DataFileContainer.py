# Fusion360API Python Addin
import adsk.core
import adsk.fusion
import time
import traceback
from collections import deque
from ... import config
from ...lib import fusionAddInUtils as futil
from . import FileInfo


# 対象拡張子
TARGET_FILE_EXTENSIONS = ("f3d",)
DRAW_FILE_EXTENSIONS = ("f2d",)

# ロードのフェーズ
PHASE_INIT = 0
PHASE_UP = 1     # 親方向の探索 (ルート探し)
PHASE_TREE = 2   # 子方向の展開 (主キュー → 低優先キュー → バージョン確認キュー)
PHASE_DONE = 3

# アイコン (Font Awesome 5)
ICON_PROJECT = "fab fa-fort-awesome"
ICON_F3D = "fas fa-dice-d6"
ICON_F2D = "fas fa-drafting-compass"
ICON_FILE = "fas fa-file"


class DataFileContainer:
    """
    段階的ローダー
    step() を繰り返し呼び出してツリーのノードを少しずつ生成する。
    1回の step で通信が発生するタスクは最大1つ。
    """

    def __init__(self) -> None:
        """
        初期化
        """
        self.idNumber = 0
        self.projectNumber = 0
        # ノードID -> DataFile
        self.datas = {}
        # ノードID -> fileId (versionId)
        self._fileIds = {}
        # 生成済みノード (親が先に来る順)
        self._allNodes = []
        # step中に生成されたノードの受け皿
        self._newNodes = None

        # エラーメッセージ (空でなければエラー終了)
        self.errorMessage = ""
        # アクティブなDataFile.id / キャッシュ用キー
        self.activeId = None
        self.activeKey = None

        # タスクキュー
        self._phase = PHASE_INIT
        self._upQueue = deque()     # ("up", df)
        self._mainQueue = deque()   # ("down", df, nodeId, ancestorIds)
        self._lowQueue = deque()    # ("draw", df, nodeId)
        self._verQueue = deque()    # ("ver", df, fileKey)
        # up探索済みのDataFile.id
        self._visitedIds = set()
        # ルートDataFileリスト
        self._roots = []

        self._startTime = None
        self._initCaches()


    def _initCaches(self) -> None:
        """
        ロード1回分のキャッシュ・計測値の初期化
        """
        # versionId -> 参照リストのキャッシュ
        self._parentRefCache = {}
        self._childRefCache = {}
        # fileKey -> DataFile (サムネイル用 ユニークファイル)
        self._fileByKey = {}
        # fileKey -> ツールチップ文字列
        self._tooltipCache = {}
        # fileKey -> FileInfo.collect の結果
        self._infoCache = {}
        # fileKey -> 同じファイルのノードリスト
        self._nodesByKey = {}
        # fileKey -> (latestVersionNumber, outdated) 確認済みのバージョン情報
        self._verInfo = {}
        # 未送信のバージョン情報 {fileKey: {...}}
        self._patches = {}
        # 計測値 name -> [累積時間, 呼び出し回数]
        self._stats = {}


    def _cacheKey(self, datafile: adsk.core.DataFile) -> str:
        """
        キャッシュ用キー (バージョン単位)
        DataFile.idは全バージョン共通のため、versionIdを優先する
        """
        try:
            key = datafile.versionId
            if key:
                return key
        except Exception:
            pass
        return datafile.id


    def _addStat(self, name: str, elapsed: float) -> None:
        """
        計測値の加算
        """
        stat = self._stats.setdefault(name, [0.0, 0])
        stat[0] += elapsed
        stat[1] += 1


    def _logStats(self) -> None:
        """
        計測値のログ出力
        """
        lines = ["DataFileContainer load stats:"]
        for name, (elapsed, count) in self._stats.items():
            lines.append(f"  {name}: {elapsed:.3f}s ({count} calls)")
        lines.append(f"  nodes: {self.idNumber}  unique files: {len(self._fileByKey)}")
        futil.log("\n".join(lines))


    @property
    def isDone(self) -> bool:
        """
        ロードが完了したか
        """
        return self._phase == PHASE_DONE


    @property
    def fileNodeCount(self) -> int:
        """
        ファイルノード数 (プロジェクトノードを除く)
        """
        return self.idNumber


    def getNodes(self) -> list:
        """
        生成済みの全ノード (親が先に来る順)
        """
        return list(self._allNodes)


    @property
    def uniqueFiles(self) -> dict:
        """
        ユニークなファイル {fileKey: DataFile}
        """
        return dict(self._fileByKey)


    @property
    def versionProgress(self) -> tuple:
        """
        バージョン確認の進捗 (確認済み数, ユニークファイル数)
        """
        return len(self._verInfo), len(self._fileByKey)


    @property
    def isCheckingVersions(self) -> bool:
        """
        バージョン確認フェーズ中か (主キュー・低優先キューが空)
        """
        return (
            self._phase == PHASE_TREE
            and not self._mainQueue
            and not self._lowQueue
        )


    def popPatches(self) -> dict:
        """
        未送信のバージョン情報を取り出す

        :return: {fileKey: {"latestVersionNumber": int|None, "outdated": bool|None}}
        """
        patches = self._patches
        self._patches = {}
        return patches


    # ***** 段階的ロード *****

    def step(self, budgetSec: float = 0.03) -> tuple[list[dict], bool]:
        """
        ロードを少し進める
        キャッシュに当たるタスクは予算内でまとめて処理し、
        通信が発生するタスクは最大1つだけ処理する

        :param budgetSec: キャッシュヒットタスクの処理時間の予算(秒)
        :return: (新規ノードリスト, 完了したか)
        :rtype: tuple
        """
        stepStart = time.perf_counter()
        if self._startTime is None:
            self._startTime = stepStart

        newNodes = []
        if self._phase == PHASE_DONE:
            return newNodes, True

        self._newNodes = newNodes
        try:
            if self._phase == PHASE_INIT:
                self._begin()

            usedNetwork = False
            while self._phase != PHASE_DONE:
                task = self._peekTask()
                if task is None:
                    wasUp = self._phase == PHASE_UP
                    self._advancePhase()
                    if wasUp:
                        # ルート出力(parentProject取得)で通信の可能性があるため、ここで区切る
                        break
                    continue

                if self._needsNetwork(task):
                    if usedNetwork:
                        break
                    usedNetwork = True

                self._popTask()
                self._runTask(task)

                # 通信タスクを処理した or 予算切れ
                if usedNetwork or time.perf_counter() - stepStart > budgetSec:
                    break
        except Exception as e:
            futil.log("DataFileContainer step Failed:\n{}".format(traceback.format_exc()))
            self.errorMessage = f"Error: {e}"
            self._phase = PHASE_DONE
        finally:
            self._newNodes = None
            self._addStat("step", time.perf_counter() - stepStart)

        done = self._phase == PHASE_DONE
        if done:
            self._addStat("load(total)", time.perf_counter() - self._startTime)
            self._logStats()

        return newNodes, done


    def _begin(self) -> None:
        """
        ロード開始 (実行チェックと初期タスクの投入)
        """
        msg = self.__checkExec__()
        if len(msg) > 0:
            self.errorMessage = msg
            self._phase = PHASE_DONE
            return

        app: adsk.core.Application = adsk.core.Application.get()
        dataFile: adsk.core.DataFile = app.activeDocument.dataFile
        self.activeId = dataFile.id
        self.activeKey = self._cacheKey(dataFile)
        self._upQueue.append(("up", dataFile))
        self._phase = PHASE_UP


    def _peekTask(self) -> tuple | None:
        """
        次のタスクを取得 (取り出さない)
        """
        if self._phase == PHASE_UP:
            return self._upQueue[0] if self._upQueue else None

        if self._phase == PHASE_TREE:
            # ツリー構造を先に、図面は後から、バージョン確認は最後
            if self._mainQueue:
                return self._mainQueue[0]
            if self._lowQueue:
                return self._lowQueue[0]
            if self._verQueue:
                return self._verQueue[0]

        return None


    def _popTask(self) -> tuple:
        """
        次のタスクを取り出す (_peekTaskと同じ順)
        """
        if self._phase == PHASE_UP:
            return self._upQueue.popleft()

        if self._mainQueue:
            return self._mainQueue.popleft()
        if self._lowQueue:
            return self._lowQueue.popleft()
        return self._verQueue.popleft()


    def _advancePhase(self) -> None:
        """
        キューが空になった時のフェーズ遷移
        """
        if self._phase == PHASE_UP:
            # 全ての up が終わったらプロジェクト・ルートノードを出す
            self._emitRoots()
            self._phase = PHASE_TREE
        else:
            self._phase = PHASE_DONE


    def _needsNetwork(self, task: tuple) -> bool:
        """
        タスクが通信 (参照の問い合わせ) を必要とするか
        """
        kind = task[0]
        df: adsk.core.DataFile = task[1]
        if kind == "up":
            if df.id in self._visitedIds:
                return False
            return self._cacheKey(df) not in self._parentRefCache
        if kind == "down":
            return self._cacheKey(df) not in self._childRefCache
        if kind == "draw":
            return self._cacheKey(df) not in self._parentRefCache
        # "ver" は通信の有無が不明なため、予算で区切る
        return False


    def _runTask(self, task: tuple) -> None:
        """
        タスク種別に応じた処理の実行
        """
        kind = task[0]
        if kind == "up":
            self._taskUp(task[1])
        elif kind == "down":
            self._taskDown(task[1], task[2], task[3])
        elif kind == "draw":
            self._taskDraw(task[1], task[2])
        elif kind == "ver":
            self._taskVer(task[1], task[2])


    def _taskUp(self, df: adsk.core.DataFile) -> None:
        """
        up(df): f3dの親を探す。親がなければルートにする
        """
        dfId = df.id
        if dfId in self._visitedIds:
            return
        self._visitedIds.add(dfId)

        parents = [
            d
            for d in self._getParentReferences(df)
            if d.fileExtension in TARGET_FILE_EXTENSIONS
        ]
        if len(parents) < 1:
            self._roots.append(df)
        else:
            for d in parents:
                self._upQueue.append(("up", d))


    def _emitRoots(self) -> None:
        """
        プロジェクトノードとルートノードを出し、ルートの down を積む
        """
        for root in self._roots:
            self.projectNumber += 1
            projectId = self.projectNumber * -1

            try:
                projectName = root.parentProject.name
            except Exception:
                projectName = ""

            fileKey = self._cacheKey(root)
            self._addNode(
                {
                    "id": projectId,
                    "parentId": None,
                    "text": config.MESSAGES["ProjectNamePrefix"].format(projectName),
                    "projectName": projectName,
                    "kind": "project",
                    "icon": ICON_PROJECT,
                    "fileId": None,
                    "fileKey": None,
                    # サムネイルは子ルートのものを使う
                    "thumbKey": fileKey,
                }
            )

            rootId = self._addFileNode(root, projectId)
            self._mainQueue.append(("down", root, rootId, frozenset()))


    def _taskDown(self, df: adsk.core.DataFile, nodeId: int, ancestorIds: frozenset) -> None:
        """
        down(df): 子のf3dを出す。孫の down は主キュー、自身の draw は低優先キューへ
        """
        # 循環参照対策 (祖先に自身を含める)
        ancestorIds = ancestorIds | {df.id}

        for d in self._getChildReferences(df):
            if d.fileExtension not in TARGET_FILE_EXTENSIONS:
                continue

            if d.id in ancestorIds:
                futil.log(f"Circular reference skipped: {self._get_data_file_fullname(d)}")
                continue

            childId = self._addFileNode(d, nodeId)
            self._mainQueue.append(("down", d, childId, ancestorIds))

        self._lowQueue.append(("draw", df, nodeId))


    def _taskDraw(self, df: adsk.core.DataFile, nodeId: int) -> None:
        """
        draw(df): parentReferencesのf2dを出す
        """
        for d in self._getParentReferences(df):
            if d.fileExtension in DRAW_FILE_EXTENSIONS:
                self._addFileNode(d, nodeId)


    def _taskVer(self, df: adsk.core.DataFile, fileKey: str) -> None:
        """
        ver(df): 最新バージョン番号を取得し、同じファイルの全ノードに反映する
        """
        t = time.perf_counter()
        try:
            latest = df.latestVersionNumber
        except Exception:
            latest = None
        finally:
            self._addStat("latestVersionNumber", time.perf_counter() - t)

        try:
            current = df.versionNumber
        except Exception:
            current = None

        outdated = FileInfo.isOutdated(current, latest)
        self._verInfo[fileKey] = (latest, outdated)
        for node in self._nodesByKey.get(fileKey, []):
            node["latestVersionNumber"] = latest
            node["outdated"] = outdated
        self._patches[fileKey] = {"latestVersionNumber": latest, "outdated": outdated}


    def _addNode(self, node: dict) -> None:
        """
        ノードの登録 (全ノードリストとstep中の新規ノード受け皿へ追加)
        """
        self._allNodes.append(node)
        if self._newNodes is not None:
            self._newNodes.append(node)


    def _addFileNode(self, datafile: adsk.core.DataFile, parentId: int) -> int:
        """
        ファイルノードの生成

        :return: ノードID
        :rtype: int
        """
        t = time.perf_counter()
        try:
            self.idNumber += 1
            id = self.idNumber

            fileKey = self._cacheKey(datafile)
            self.datas[id] = datafile
            self._fileIds[id] = fileKey

            # 同一ファイルは1つだけ記録 (サムネイル共有用)
            # 初出のファイルはバージョン確認を積む
            if fileKey not in self._fileByKey:
                self._fileByKey[fileKey] = datafile
                self._verQueue.append(("ver", datafile, fileKey))

            ext = datafile.fileExtension

            # https://fontawesome.com/v5.15/icons?d=gallery&p=2
            icon = ICON_FILE
            kind = "f3d"
            if ext == "f3d":
                icon = ICON_F3D
            elif ext == "f2d":
                icon = ICON_F2D
                kind = "f2d"

            try:
                versionNumber = datafile.versionNumber
            except Exception:
                versionNumber = None

            # 確認済みならバージョン情報を引き継ぐ
            latest, outdated = self._verInfo.get(fileKey, (None, None))

            # ツールチップ・サムネイル・最新バージョンは後から取得する
            node = {
                "id": id,
                "parentId": parentId,
                "text": self._get_data_file_fullname(datafile),
                "kind": kind,
                "icon": icon,
                "fileId": fileKey,
                "fileKey": fileKey,
                "thumbKey": None,
                "versionNumber": versionNumber,
                "latestVersionNumber": latest,
                "outdated": outdated,
            }
            self._nodesByKey.setdefault(fileKey, []).append(node)
            self._addNode(node)
            return id
        finally:
            self._addStat("addFileNode", time.perf_counter() - t)


    def __checkExec__(self) -> str:
        """
        実行チェック

        :return: エラーメッセージ
        :rtype: str
        """
        app: adsk.core.Application = adsk.core.Application.get()

        # オフラインチェック
        if app.isOffLine:
            return config.MESSAGES["OfflineError"]

        # datafileチェック
        actData: adsk.core.DataFile = None
        try:
            actData = app.activeDocument.dataFile
        except Exception:
            actData = None
        if not actData:
            return config.MESSAGES["NoDataError"]

        return ""


    def _getParentReferences(self, datafile: adsk.core.DataFile) -> list:
        """
        parentReferencesの取得 (versionId単位でキャッシュ)

        :param datafile: 対象データファイル
        :type datafile: adsk.core.DataFile
        :return: 親データファイルリスト
        :rtype: list
        """
        key = self._cacheKey(datafile)
        if key in self._parentRefCache:
            return self._parentRefCache[key]

        t = time.perf_counter()
        try:
            if not datafile.hasParentReferences:
                refs = []
            else:
                refs = list(datafile.parentReferences.asArray())
        finally:
            self._addStat("parentReferences", time.perf_counter() - t)

        self._parentRefCache[key] = refs
        return refs


    def _getChildReferences(self, datafile: adsk.core.DataFile) -> list:
        """
        childReferencesの取得 (versionId単位でキャッシュ)

        :param datafile: 対象データファイル
        :type datafile: adsk.core.DataFile
        :return: 子データファイルリスト
        :rtype: list
        """
        key = self._cacheKey(datafile)
        if key in self._childRefCache:
            return self._childRefCache[key]

        t = time.perf_counter()
        try:
            if not datafile.hasChildReferences:
                refs = []
            else:
                refs = list(datafile.childReferences.asArray())
        finally:
            self._addStat("childReferences", time.perf_counter() - t)

        self._childRefCache[key] = refs
        return refs


    # ***** パレットからの問い合わせ *****

    def resolveDataFile(self, id: int, fileId: str, latest: bool = False) -> adsk.core.DataFile:
        """
        ノードID・fileIdからデータファイルを取得
        ローダーに同じIDかつ同じfileIdのノードがあればそれを使い、
        無ければ app.data.findFileById(fileId) で取得する (キャッシュ表示のノード用)

        :param id: ノードID
        :param fileId: DataFile.versionId
        :param latest: Trueの場合、findFileById はバージョン指定を外して最新版を取得する
        :return: データファイル (取得出来ない場合はNone)
        :rtype: adsk.core.DataFile
        """
        if id in self.datas and fileId and self._fileIds.get(id) == fileId:
            return self.datas[id]

        if not fileId:
            return None

        findId = fileId.split("?version=")[0] if latest else fileId
        try:
            app: adsk.core.Application = adsk.core.Application.get()
            return app.data.findFileById(findId)
        except Exception:
            futil.log("findFileById Failed:\n{}".format(traceback.format_exc()))
            return None


    def getTooltip(self, id: int, fileId: str) -> str:
        """
        ノードからツールチップ文字列を取得 (versionId単位でキャッシュ)

        :param id: ノードID
        :param fileId: DataFile.versionId
        :return: ツールチップ文字列 (不明時は空文字)
        :rtype: str
        """
        if fileId and fileId in self._tooltipCache:
            return self._tooltipCache[fileId]

        datafile: adsk.core.DataFile = self.resolveDataFile(id, fileId)
        if not datafile:
            return ""

        key = self._cacheKey(datafile)
        if key not in self._tooltipCache:
            info = self.getFileInfo(datafile)
            self._tooltipCache[key] = FileInfo.formatTooltip(info, config.MESSAGES["UnknownUser"])

        return self._tooltipCache[key]


    def getFileInfo(self, datafile: adsk.core.DataFile) -> dict:
        """
        ファイル情報の取得 (versionId単位でキャッシュ)

        :param datafile: 対象データファイル
        :return: FileInfo.collect の結果
        :rtype: dict
        """
        key = self._cacheKey(datafile)
        if key not in self._infoCache:
            t = time.perf_counter()
            self._infoCache[key] = FileInfo.collect(datafile)
            self._addStat("fileInfo", time.perf_counter() - t)
        return self._infoCache[key]


    def requestThumbnails(self) -> dict:
        """
        全ユニークDataFileのサムネイル取得を開始する

        :return: {fileKey: DataObjectFuture}
        :rtype: dict
        """
        t = time.perf_counter()
        futures = {}
        for fileKey, datafile in self._fileByKey.items():
            try:
                future: adsk.core.DataObjectFuture = datafile.thumbnail
            except Exception:
                continue

            if future:
                futures[fileKey] = future

        futil.log(f"Thumbnail requests: {len(futures)} ({time.perf_counter() - t:.3f}s)")
        return futures


    def _get_data_file_fullname(self, datafile: adsk.core.DataFile) -> str:
        """
        拡張子付きファイル名取得

        :param datafile: 対象データファイル
        :type datafile: adsk.core.DataFile
        :return: 拡張子付きファイル名
        :rtype: str
        """
        return f"{datafile.name}.{datafile.fileExtension}"
