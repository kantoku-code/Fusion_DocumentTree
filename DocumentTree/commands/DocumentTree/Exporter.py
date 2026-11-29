# Fusion360API Python Addin
# ツリーと全ファイル情報のエクスポート (CSV / JSON)
# step() を繰り返し呼び出してファイル情報を少しずつ収集し、write() で書き出す
import csv
import datetime
import json
import os
import re
import time

from ... import config
from . import FileInfo
from .DataFileContainer import DataFileContainer


FORMATS = ("csv", "json")
JSON_FORMAT_VERSION = 1

# CSV のツリー列 (この後に FileInfo.FIELDS が続く)
TREE_FIELDS = (
    "nodeId",
    "parentNodeId",
    "depth",
    "treePath",
    "rootProject",
    "kind",
    "occurrenceCount",
    "isActiveDocument",
)


def defaultFileName(container: DataFileContainer, fmt: str) -> str:
    """
    既定の出力ファイル名 (<ルート名>_DocumentTree_YYYYMMDD_HHMM.<拡張子>)
    """
    rootName = "DocumentTree"
    for node in container.getNodes():
        if node.get("kind") != "project" and node.get("text"):
            rootName = os.path.splitext(node["text"])[0]
            break

    # ファイル名に使えない文字を置き換える
    rootName = re.sub(r'[\\/:*?"<>|]', "_", rootName).strip() or "DocumentTree"
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    return f"{rootName}_DocumentTree_{stamp}.{fmt}"


def _addinVersion() -> str | None:
    """
    manifest に記載のアドインバージョン
    """
    try:
        path = os.path.join(
            os.path.dirname(os.path.abspath(config.__file__)), f"{config.ADDIN_NAME}.manifest"
        )
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f).get("version")
    except Exception:
        return None


def _csvValue(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (list, tuple)):
        return "; ".join(str(v) for v in value)
    return str(value)


class Exporter:
    """
    段階的エクスポーター
    """

    def __init__(self, container: DataFileContainer, fmt: str, path: str) -> None:
        """
        :param container: ロード完了済みのコンテナ
        :param fmt: "csv" / "json"
        :param path: 出力先パス
        """
        if fmt not in FORMATS:
            raise ValueError(f"Unknown format: {fmt}")
        self.container = container
        self.format = fmt
        self.path = path
        self._files = list(container.uniqueFiles.items())
        self._index = 0
        self._infos = {}


    @property
    def progress(self) -> tuple[int, int]:
        """
        (収集済み数, ユニークファイル数)
        """
        return self._index, len(self._files)


    @property
    def isCollected(self) -> bool:
        return self._index >= len(self._files)


    def step(self, budgetSec: float = 0.03) -> bool:
        """
        ファイル情報の収集を少し進める (最低1件)

        :return: 収集が完了したか
        """
        start = time.perf_counter()
        while not self.isCollected:
            fileKey, datafile = self._files[self._index]
            self._infos[fileKey] = self.container.getFileInfo(datafile)
            self._index += 1
            if time.perf_counter() - start > budgetSec:
                break
        return self.isCollected


    def write(self) -> None:
        """
        収集した情報をファイルに書き出す
        """
        if self.format == "csv":
            self._writeCsv()
        else:
            self._writeJson()


    # ***** ツリーの組み立て *****

    def _treeRows(self) -> list[dict]:
        """
        ノードごとのツリー情報 (親が先に来る順)
        プロジェクトノードは rootProject として子に引き継ぐ
        """
        nodes = self.container.getNodes()
        counts = {}
        for node in nodes:
            key = node.get("fileKey")
            if key:
                counts[key] = counts.get(key, 0) + 1

        rows = []
        byId = {}
        for node in nodes:
            parent = byId.get(node.get("parentId"))
            if node.get("kind") == "project":
                row = {
                    "node": node,
                    "isProject": True,
                    "rootProject": node.get("projectName"),
                    "depth": -1,
                    "path": [],
                    "parentNodeId": None,
                }
            else:
                isUnderProject = parent is None or parent["isProject"]
                row = {
                    "node": node,
                    "isProject": False,
                    "rootProject": parent["rootProject"] if parent else None,
                    "depth": (parent["depth"] + 1) if parent else 0,
                    "path": (parent["path"] if parent else []) + [node.get("text") or ""],
                    "parentNodeId": None if isUnderProject else parent["node"].get("id"),
                    "occurrenceCount": counts.get(node.get("fileKey"), 0),
                }
            byId[node.get("id")] = row
            rows.append(row)
        return rows


    def _isActive(self, node: dict) -> bool:
        return bool(node.get("fileKey")) and node.get("fileKey") == self.container.activeKey


    # ***** CSV *****

    def _writeCsv(self) -> None:
        """
        ツリーの行単位 (同一ファイルは出現箇所ごとに1行)
        Excel で文字化けしないよう UTF-8 BOM 付き
        """
        header = list(TREE_FIELDS) + list(FileInfo.FIELDS)
        with open(self.path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            for row in self._treeRows():
                if row["isProject"]:
                    continue
                node = row["node"]
                info = self._infos.get(node.get("fileKey")) or {}
                values = [
                    node.get("id"),
                    row["parentNodeId"],
                    row["depth"],
                    " / ".join(row["path"]),
                    row["rootProject"],
                    node.get("kind"),
                    row["occurrenceCount"],
                    self._isActive(node),
                ]
                values += [info.get(name) for name in FileInfo.FIELDS]
                writer.writerow([_csvValue(v) for v in values])


    # ***** JSON *****

    def _writeJson(self) -> None:
        """
        files: ファイル情報 (重複なし) / tree: 入れ子のツリー (fileKey で files を参照)
        """
        roots = []
        items = {}
        for row in self._treeRows():
            node = row["node"]
            if row["isProject"]:
                item = {
                    "kind": "project",
                    "projectName": row["rootProject"],
                    "children": [],
                }
            else:
                item = {
                    "nodeId": node.get("id"),
                    "kind": node.get("kind"),
                    "name": node.get("text"),
                    "fileKey": node.get("fileKey"),
                    "depth": row["depth"],
                    "occurrenceCount": row["occurrenceCount"],
                    "isActiveDocument": self._isActive(node),
                    "children": [],
                }
            items[node.get("id")] = item

            parent = items.get(node.get("parentId"))
            if parent is None:
                roots.append(item)
            else:
                parent["children"].append(item)

        fileNodes = [n for n in self.container.getNodes() if n.get("kind") != "project"]
        activeInfo = self._infos.get(self.container.activeKey) or {}
        data = {
            "format": "DocumentTree",
            "formatVersion": JSON_FORMAT_VERSION,
            "exportedAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "addin": {"name": config.ADDIN_NAME, "version": _addinVersion()},
            "activeDocument": {
                "id": self.container.activeId,
                "fileKey": self.container.activeKey,
                "fullName": activeInfo.get("fullName"),
            },
            "summary": {
                "nodeCount": len(fileNodes),
                "fileCount": len(self._infos),
                "outdatedFileCount": sum(1 for i in self._infos.values() if i.get("isOutdated")),
            },
            "files": self._infos,
            "tree": roots,
        }

        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
