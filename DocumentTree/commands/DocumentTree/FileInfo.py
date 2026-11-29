# Fusion360API Python Addin
# DataFile の詳細情報の収集 (ツールチップ・エクスポート共通)
# 各項目は個別に取得し、失敗した項目は None にする
import datetime
import adsk.core

from . import i18n


# 出力項目 (CSV の列順を兼ねる)
FIELDS = (
    "name",
    "fileExtension",
    "fullName",
    "id",
    "versionId",
    "versionNumber",
    "latestVersionNumber",
    "isOutdated",
    "description",
    "hubName",
    "projectName",
    "projectId",
    "folderPath",
    "folderId",
    "createdBy",
    "dateCreated",
    "lastUpdatedBy",
    "dateModified",
    "isMilestone",
    "milestoneName",
    "milestoneNames",
    "isInUse",
    "inUseBy",
    "isReadOnly",
    "isComplete",
    "hasChildReferences",
    "hasParentReferences",
    "hasOutofDateChildReferences",
    "fusionWebURL",
    "isShared",
    "sharedLinkURL",
)


def _get(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def _toIso(value) -> str | None:
    """
    UNIX epoch time をローカル時刻の ISO8601 文字列にする
    """
    if not isinstance(value, (int, float)) or value <= 0:
        return None
    try:
        return datetime.datetime.fromtimestamp(value).isoformat(timespec="seconds")
    except Exception:
        return None


def _userName(user: adsk.core.User) -> str | None:
    """
    ユーザーの表示名 (メール等の個人情報は出さない)
    """
    if not user:
        return None
    return _get(lambda: user.displayName)


def _folderPath(folder: adsk.core.DataFolder) -> str | None:
    """
    プロジェクトのルートフォルダからのパス (ルート直下は空文字)
    """
    if not folder:
        return None
    names = []
    while folder:
        if _get(lambda: folder.isRoot, True):
            break
        names.insert(0, _get(lambda: folder.name, "?"))
        folder = _get(lambda: folder.parentFolder)
    return "/".join(names)


def _milestoneNames(datafile: adsk.core.DataFile) -> list | None:
    milestones = _get(lambda: datafile.milestones)
    if milestones is None:
        return None
    names = []
    for i in range(_get(lambda: milestones.count, 0)):
        m: adsk.core.Milestone = _get(lambda: milestones.item(i))
        if not m:
            continue
        name = _get(lambda: m.name, "")
        ver = _get(lambda: m.version.versionNumber)
        names.append(f"{name} (v{ver})" if ver is not None else name)
    return names


def collect(datafile: adsk.core.DataFile) -> dict:
    """
    DataFile の情報を収集する

    :param datafile: 対象データファイル
    :return: FIELDS をキーとする辞書
    """
    df = datafile
    info = dict.fromkeys(FIELDS)

    info["name"] = _get(lambda: df.name)
    info["fileExtension"] = _get(lambda: df.fileExtension)
    info["fullName"] = f"{info['name']}.{info['fileExtension']}"
    info["id"] = _get(lambda: df.id)
    info["versionId"] = _get(lambda: df.versionId)
    info["versionNumber"] = _get(lambda: df.versionNumber)
    info["latestVersionNumber"] = _get(lambda: df.latestVersionNumber)
    info["isOutdated"] = isOutdated(info["versionNumber"], info["latestVersionNumber"])
    info["description"] = _get(lambda: df.description)

    project: adsk.core.DataProject = _get(lambda: df.parentProject)
    if project:
        info["projectName"] = _get(lambda: project.name)
        info["projectId"] = _get(lambda: project.id)
        info["hubName"] = _get(lambda: project.parentHub.name)

    folder: adsk.core.DataFolder = _get(lambda: df.parentFolder)
    if folder:
        info["folderPath"] = _folderPath(folder)
        info["folderId"] = _get(lambda: folder.id)

    info["createdBy"] = _userName(_get(lambda: df.createdBy))
    info["dateCreated"] = _toIso(_get(lambda: df.dateCreated))
    info["lastUpdatedBy"] = _userName(_get(lambda: df.lastUpdatedBy))
    info["dateModified"] = _toIso(_get(lambda: df.dateModified))

    info["isMilestone"] = _get(lambda: df.isMilestone)
    if info["isMilestone"]:
        info["milestoneName"] = _get(lambda: df.milestone.name)
    info["milestoneNames"] = _milestoneNames(df)

    info["isInUse"] = _get(lambda: df.isInUse)
    users = _get(lambda: df.inUseBy)
    if users is not None:
        info["inUseBy"] = [n for n in (_userName(u) for u in users) if n]
    info["isReadOnly"] = _get(lambda: df.isReadOnly)
    info["isComplete"] = _get(lambda: df.isComplete)

    info["hasChildReferences"] = _get(lambda: df.hasChildReferences)
    info["hasParentReferences"] = _get(lambda: df.hasParentReferences)
    info["hasOutofDateChildReferences"] = _get(lambda: df.hasOutofDateChildReferences)

    info["fusionWebURL"] = _get(lambda: df.fusionWebURL)
    link: adsk.core.SharedLink = _get(lambda: df.sharedLink)
    if link:
        info["isShared"] = _get(lambda: link.isShared)
        if info["isShared"]:
            info["sharedLinkURL"] = _get(lambda: link.linkURL)

    return info


def isOutdated(versionNumber, latestVersionNumber) -> bool | None:
    """
    最新バージョンでないか (判定できない場合は None)
    """
    if not isinstance(versionNumber, int) or not isinstance(latestVersionNumber, int):
        return None
    return versionNumber < latestVersionNumber


def formatTooltip(info: dict, unknownUser: str = "?") -> str:
    """
    ツールチップ用の文字列
    """

    def text(value, default="-"):
        return default if value is None or value == "" else str(value)

    def date(value):
        return text(value).replace("T", " ")

    ver = i18n.tr("TipVersion", text(info.get('versionNumber')))
    latest = info.get("latestVersionNumber")
    if info.get("isOutdated"):
        ver += "  " + i18n.tr("TipOutdated", latest)
    elif latest is not None:
        ver += "  " + i18n.tr("TipIsLatest")

    location = text(info.get("projectName"))
    if info.get("folderPath"):
        location += "/" + info["folderPath"]

    lines = [
        i18n.tr("TipFileName", text(info.get('fullName'))),
        ver,
        i18n.tr("TipLocation", location),
        i18n.tr("TipCreated", text(info.get('createdBy'), unknownUser), date(info.get('dateCreated'))),
        i18n.tr("TipUpdated", text(info.get('lastUpdatedBy'), unknownUser), date(info.get('dateModified'))),
    ]
    if info.get("milestoneName"):
        lines.append(i18n.tr("TipMilestone", info['milestoneName']))
    if info.get("isInUse"):
        lines.append(i18n.tr("TipInUse", ', '.join(info.get('inUseBy') or []) or '?'))
    if info.get("isReadOnly"):
        lines.append(i18n.tr("TipReadOnly"))
    if info.get("hasOutofDateChildReferences"):
        lines.append(i18n.tr("TipOutdatedRefs"))
    if info.get("description"):
        lines.append(info["description"])

    return "\n".join(lines)
