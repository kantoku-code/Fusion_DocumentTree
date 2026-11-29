# Fusion360API Python Addin
# ツリーのディスクキャッシュと設定の保存
# 読み込み・保存の失敗は無視する (ログには出す)
import hashlib
import json
import os
import tempfile
import time
import traceback
from typing import Any

from ...lib import fusionAddInUtils as futil


CACHE_VERSION = 2  # 2: ノードにバージョン情報を追加
MAX_CACHE_FILES = 200

_DEFAULT_SETTINGS = {
    "theme": "light",   # "light" / "dark"
}


def _getBaseDir() -> str:
    """
    保存先フォルダ (OneDriveの同期を避けるため %LOCALAPPDATA% を使う)
    """
    base = os.environ.get("LOCALAPPDATA")
    if not base or not os.path.isdir(base):
        base = tempfile.gettempdir()
    return os.path.join(base, "DocumentTree")


def _getCacheDir() -> str:
    """
    キャッシュ保存先フォルダ
    """
    return os.path.join(_getBaseDir(), "cache")


def _getCachePath(activeId: str) -> str:
    """
    activeId に対応するキャッシュファイルのパス
    """
    name = hashlib.sha1(activeId.encode("utf-8")).hexdigest()
    return os.path.join(_getCacheDir(), f"{name}.json")


def _getSettingsPath() -> str:
    """
    設定ファイル (setting.json) のパス
    """
    return os.path.join(_getBaseDir(), "setting.json")


def _writeJson(path: str, data: Any) -> None:
    """
    一時ファイルに書いてから置き換える
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmpPath = f"{path}.tmp"
    with open(tmpPath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmpPath, path)


# ***** ツリーキャッシュ *****

def loadTree(activeId: str) -> list | None:
    """
    キャッシュからノードリストを読み込む

    :param activeId: アクティブなDataFile.id
    :return: ノードリスト (無い・不正な場合はNone)
    """
    if not activeId:
        return None

    path = _getCachePath(activeId)
    if not os.path.isfile(path):
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        futil.log("TreeStore loadTree Failed:\n{}".format(traceback.format_exc()))
        return None

    if not isinstance(data, dict):
        return None
    if data.get("version") != CACHE_VERSION:
        return None
    if data.get("activeId") != activeId:
        return None

    nodes = data.get("nodes")
    if not isinstance(nodes, list) or len(nodes) < 1:
        return None

    return nodes


def saveTree(activeId: str, nodes: list) -> None:
    """
    ノードリストをキャッシュに保存する

    :param activeId: アクティブなDataFile.id
    :param nodes: ノードリスト
    """
    if not activeId:
        return

    try:
        _writeJson(
            _getCachePath(activeId),
            {
                "version": CACHE_VERSION,
                "activeId": activeId,
                "savedAt": time.time(),
                "nodes": nodes,
            },
        )
    except Exception:
        futil.log("TreeStore saveTree Failed:\n{}".format(traceback.format_exc()))
        return

    _pruneCache()


def _pruneCache() -> None:
    """
    古いキャッシュから削除し、最大 MAX_CACHE_FILES 件にする
    """
    try:
        cacheDir = _getCacheDir()
        files = []
        for name in os.listdir(cacheDir):
            if not name.endswith(".json"):
                continue
            path = os.path.join(cacheDir, name)
            try:
                files.append((os.path.getmtime(path), path))
            except Exception:
                continue

        if len(files) <= MAX_CACHE_FILES:
            return

        files.sort(reverse=True)
        for _, path in files[MAX_CACHE_FILES:]:
            try:
                os.remove(path)
            except Exception:
                futil.log("TreeStore remove Failed:\n{}".format(traceback.format_exc()))
    except Exception:
        futil.log("TreeStore pruneCache Failed:\n{}".format(traceback.format_exc()))


# ***** 設定 *****

def normalizeSettings(data: Any) -> dict:
    """
    デフォルトとマージし、不正な値はデフォルトに戻した設定を返す
    """
    settings = dict(_DEFAULT_SETTINGS)
    if not isinstance(data, dict):
        return settings
    if data.get("theme") in ("light", "dark"):
        settings["theme"] = data["theme"]
    return settings


def loadSettings() -> dict:
    """
    setting.json を読み込む。無い・壊れている場合はデフォルト
    """
    path = _getSettingsPath()
    if not os.path.isfile(path):
        return dict(_DEFAULT_SETTINGS)

    try:
        with open(path, "r", encoding="utf-8") as f:
            return normalizeSettings(json.load(f))
    except Exception:
        futil.log("TreeStore loadSettings Failed:\n{}".format(traceback.format_exc()))
        return dict(_DEFAULT_SETTINGS)


def saveSettings(data: Any) -> None:
    """
    既存の設定に data をマージし、検証して setting.json に保存する
    """
    try:
        settings = loadSettings()
        if isinstance(data, dict):
            settings.update(data)
        _writeJson(_getSettingsPath(), normalizeSettings(settings))
    except Exception:
        futil.log("TreeStore saveSettings Failed:\n{}".format(traceback.format_exc()))
