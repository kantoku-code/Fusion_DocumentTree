# ***Autodesk Fusion DocumentTree***
This is an add-in for Autodesk Fusion.

Display the dependencies of Autodesk Fusion documents in a tree view.

![Expanded document tree with designs, drawings and a version warning](docs/images/tree-en.png)

[日本語](#日本語)

---

## **Installation**:

1. Quit Autodesk Fusion.
2. Download and extract the zip file.
3. Run `installer\install_Win.cmd` in the extracted folder.
4. Follow the on-screen instructions and enter `Y`.
5. The "DocumentTree" folder is copied to `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\DocumentTree`.

To uninstall, delete the copied "DocumentTree" folder.

---
## **usage method**:

- After launching the add-in, the "Document Tree" command will be added to the "Add-Ins" panel of the "Utilities" tab in the "Design" workspace.

  ![Document Tree command in the Add-Ins menu](docs/images/command-en.png)

- Open a document saved in the cloud and execute the command. A palette will appear, displaying the related documents as a tree. Use the first toolbar button to expand all nodes.

  ![Expanded tree in the palette](docs/images/tree-en.png)

- Right-clicking on a document and selecting "Open file" opens that document (if it is already open, it is activated).
  - The latest version of the document is opened.

  ![Right-click menu with Open file](docs/images/context-menu-en.png)

---

## **Features**:

- **Tree structure**
  - Starting from the active document, the add-in follows the parent references up to the top-level documents, and displays them as roots.
  - Each root is shown under a project node (`-- Project: <name> --`).
  - Under each design (f3d), the referenced designs (f3d) and the drawings (f2d) that reference it are displayed.
  - Circular references are skipped.

- **Display**
  - Designs (f3d), drawings (f2d) and projects are shown with their own icons.
  - The palette text switches to match Fusion's display language (15 languages supported by Fusion).
  - Hovering the mouse cursor over a document shows a tooltip with the thumbnail and the following information.
    - File name, version, location, created / updated (user and date), milestone, in use, read only

- **Version mismatch warning**
  - After the tree is displayed, the latest version of each document is checked in the background.
  - A ⚠ icon is shown on documents that reference a version that is not the latest.
  - A dot is shown on the parent documents that contain such a document.
  - The number of outdated references is shown in the status bar.

- **Loading / Cache**
  - Data is loaded step by step, so the tree is displayed gradually while loading.
  - The loaded tree is cached. The next time the same document is displayed, the cache is shown first and then updated.
  - Cache and settings are saved in `%LOCALAPPDATA%\DocumentTree`.
  - The "Reload" button on the toolbar reloads the data.

- **Search / Toolbar**
  - You can search for documents with the search box at the top of the tree.
    - Partial match, case-insensitive.
    - Wildcards can be used (`*`: any string, `?`: any single character).
    - Matching documents are shown in bold, and only the groups containing matches are expanded.
  - The buttons to the right of the search box provide "Expand All", "Collapse All", "Export", "Reload" and "Settings".

- **Export**
  - The "Export" button on the toolbar exports the tree and the file information as CSV or JSON.
    - CSV: One row for each occurrence in the tree (UTF-8 with BOM, so it can be opened in Excel).
    - JSON: Tree structure and file information.
  - Export is available after loading has finished.

- **Settings**
  - The "Settings" button on the toolbar opens the settings panel.
    - Color Theme (Light / Dark)
  - Settings are restored the next time the palette is shown.

  ![Color theme setting](docs/images/settings-en.png)

- **Keyboard operation**
  - ↑ / ↓ : Move to the previous / next item
  - → : Expand a node, or move to its first child if already expanded
  - ← : Collapse a node, or move to the parent
  - Home / End : Move to the first / last item

- **Restrictions**
  - It cannot be used in offline mode.
  - Documents that have not been saved to the cloud are not supported.

---

## **Environment**:

The following environment is confirmed.

- Autodesk Fusion Ver2706.1.17
- Windows11 64bit Home

---

## **License**:
- Apache License 2.0

---
---

# 日本語

このアドインは、Autodesk Fusion用アドインです。

Autodesk Fusion のドキュメントの依存関係をツリー表示します。

![デザイン、図面、バージョン警告を表示したツリー](docs/images/tree.png)

---

## **インストール**:
1. Fusion を終了します。
2. zip ファイルをダウンロードし、展開します。
3. 展開したフォルダ内の `installer\install_Win.cmd` を実行します。
4. 画面の指示に従い、`Y` を入力します。
5. "DocumentTree" フォルダが `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\DocumentTree` にコピーされます。

アンインストールはコピーされた "DocumentTree" フォルダを削除してください。

---
## **使用法**:

- アドイン起動後は、"デザイン" ワークスペースの "ユーティリティ" タブ内 "アドイン" パネルに "ドキュメントツリー" コマンドが追加されます。

  ![アドインメニュー内のドキュメントツリーコマンド](docs/images/command.png)

- クラウドに保存されたドキュメントを開いた状態でコマンドを実行すると、パレットが表示され、関連するドキュメントがツリー表示されます。ツールバー左端のボタンで全て展開できます。

  ![全て展開したドキュメントツリー](docs/images/tree.png)

- ドキュメントを右クリックして "ファイルを開く" を選ぶと、該当するドキュメントが開きます（既に開いている場合はアクティブになります）。
  - 開かれるのは最新バージョンです。

  ![右クリックメニューのファイルを開く](docs/images/context-menu.png)

---

## **機能**:

- **ツリーの構成**
  - アクティブドキュメントから親の参照を辿って最上位のドキュメントを探し、それをルートとして表示します。
  - 各ルートはプロジェクトノード（`-- プロジェクト名:<名前> --`）の下に表示されます。
  - 各デザイン（f3d）の下には、参照しているデザイン（f3d）と、そのデザインを参照している図面（f2d）が表示されます。
  - 循環参照はスキップします。

- **表示内容**
  - デザイン（f3d）・図面（f2d）・プロジェクトは、それぞれ専用のアイコンで表示されます。
  - パレットの文言は、Fusion の表示言語に合わせて切り替わります（Fusion 対応の15言語）。
  - ドキュメントにマウスカーソルを合わせると、サムネイルと以下の情報がツールチップで表示されます。
    - ファイル名・バージョン・場所・作成／更新（ユーザーと日時）・マイルストーン・使用中・読み取り専用

- **バージョンずれ警告**
  - ツリー表示後、各ドキュメントの最新バージョンをバックグラウンドで確認します。
  - 最新ではないバージョンを参照しているドキュメントには ⚠ アイコンが表示されます。
  - そのようなドキュメントを含む親ドキュメントには点が表示されます。
  - 最新でない参照の件数はステータスバーに表示されます。

- **読み込み・キャッシュ**
  - データは段階的に読み込まれるため、読み込み中も順次ツリーが表示されます。
  - 読み込んだツリーはキャッシュされ、次回同じドキュメントを表示した際は、先にキャッシュを表示してから更新します。
  - キャッシュと設定は `%LOCALAPPDATA%\DocumentTree` に保存されます。
  - ツールバーの "再読み込み" ボタンでデータを読み込み直します。

- **検索・ツールバー**
  - ツリー上部の検索ボックスで、ドキュメントを検索できます。
    - 部分一致で、大文字・小文字は区別しません。
    - ワイルドカード（`*`: 任意の文字列、`?`: 任意の1文字）が使えます。
    - ヒットしたドキュメントは太字で表示され、ヒットを含むグループのみ展開されます。
  - 検索ボックスの右のボタンで、"全て展開"・"全て折りたたむ"・"エクスポート"・"再読み込み"・"設定" を行えます。

- **エクスポート**
  - ツールバーの "エクスポート" ボタンで、ツリーとファイル情報を CSV または JSON で出力できます。
    - CSV: ツリー内の出現箇所ごとに1行（Excel で開けるよう UTF-8 BOM 付き）
    - JSON: ツリー構造とファイル情報
  - エクスポートは読み込み完了後に行えます。

- **設定**
  - ツールバーの "設定" ボタンで設定パネルが開きます。
    - カラーテーマ（ライト／ダーク）
  - 設定は次回表示時に復元されます。

  ![カラーテーマの設定画面](docs/images/settings.png)

- **キーボード操作**
  - ↑ / ↓ : 前 / 次の項目へ移動
  - → : ノードを展開、展開済みなら最初の子へ移動
  - ← : ノードを折りたたみ、または親へ移動
  - Home / End : 先頭 / 末尾の項目へ移動

- **制限事項**
  - オフラインモードでは使用できません。
  - クラウドに保存されていないドキュメントには対応していません。

---

## **動作環境**:
- Autodesk Fusion Ver2706.1.17

- Windows11 64bit Home

---

## **ライセンス**:
- Apache License 2.0

---

## **謝辞** :

- [日本語フォーラム](https://forums.autodesk.com/t5/fusion-360-ri-ben-yu/bd-p/707)の皆さん、ありがとう。
