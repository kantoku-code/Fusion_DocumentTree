// ---- i18n ----（キーは manifest と同じ LCID）
const I18N = {
  1033: {
    search: "Search (* ? allowed)", expandAll: "Expand all", collapseAll: "Collapse all", export: "Export", reload: "Reload",
    settings: "Settings", close: "Close", theme: "Color theme", themeLight: "Light", themeDark: "Dark",
    treeLabel: "Document tree", ctxOpen: "Open file", ctxExpand: "Expand", ctxCollapse: "Collapse",
    exportCsv: "Export as CSV", exportJson: "Export as JSON", fetching: "Fetching data...", connecting: "Connecting to Fusion...",
    noDocs: "No documents to display", loadFailed: "Failed to load", reloading: "Reloading...",
    reloadReqFailed: "Failed to request reload", selectDest: "Select a save location...", exportReqFailed: "Failed to request export",
    cacheShown: "Showing cache ({0} items)", cacheUpdating: "Showing cache, updating... ({0} items)",
    loadingN: "Loading... ({0} items)", loadDoneN: "Loading complete ({0} items)", versionChecking: " · Checking versions ({0}/{1})",
  },
  2052: {
    search: "搜索 (可使用 * ?)", expandAll: "全部展开", collapseAll: "全部折叠", export: "导出", reload: "重新加载",
    settings: "设置", close: "关闭", theme: "颜色主题", themeLight: "浅色", themeDark: "深色",
    treeLabel: "文档树", ctxOpen: "打开文件", ctxExpand: "展开", ctxCollapse: "折叠",
    exportCsv: "导出为 CSV", exportJson: "导出为 JSON", fetching: "正在获取数据...", connecting: "正在连接 Fusion...",
    noDocs: "没有可显示的文档", loadFailed: "加载失败", reloading: "正在重新加载...",
    reloadReqFailed: "重新加载请求失败", selectDest: "请选择保存位置...", exportReqFailed: "导出请求失败",
    cacheShown: "正在显示缓存 ({0} 项)", cacheUpdating: "正在显示缓存并更新... ({0} 项)",
    loadingN: "正在加载... ({0} 项)", loadDoneN: "加载完成 ({0} 项)", versionChecking: " · 正在检查版本 ({0}/{1})",
  },
  1028: {
    search: "搜尋 (可使用 * ?)", expandAll: "全部展開", collapseAll: "全部摺疊", export: "匯出", reload: "重新載入",
    settings: "設定", close: "關閉", theme: "色彩佈景主題", themeLight: "淺色", themeDark: "深色",
    treeLabel: "文件樹", ctxOpen: "開啟檔案", ctxExpand: "展開", ctxCollapse: "摺疊",
    exportCsv: "匯出為 CSV", exportJson: "匯出為 JSON", fetching: "正在取得資料...", connecting: "正在連線至 Fusion...",
    noDocs: "沒有可顯示的文件", loadFailed: "載入失敗", reloading: "正在重新載入...",
    reloadReqFailed: "重新載入要求失敗", selectDest: "請選擇儲存位置...", exportReqFailed: "匯出要求失敗",
    cacheShown: "正在顯示快取 ({0} 項)", cacheUpdating: "正在顯示快取並更新... ({0} 項)",
    loadingN: "正在載入... ({0} 項)", loadDoneN: "載入完成 ({0} 項)", versionChecking: " · 正在檢查版本 ({0}/{1})",
  },
  1029: {
    search: "Hledat (lze použít * ?)", expandAll: "Rozbalit vše", collapseAll: "Sbalit vše", export: "Exportovat", reload: "Znovu načíst",
    settings: "Nastavení", close: "Zavřít", theme: "Barevný motiv", themeLight: "Světlý", themeDark: "Tmavý",
    treeLabel: "Strom dokumentů", ctxOpen: "Otevřít soubor", ctxExpand: "Rozbalit", ctxCollapse: "Sbalit",
    exportCsv: "Exportovat do CSV", exportJson: "Exportovat do JSON", fetching: "Načítání dat...", connecting: "Připojování k Fusion...",
    noDocs: "Žádné dokumenty k zobrazení", loadFailed: "Načtení se nezdařilo", reloading: "Opětovné načítání...",
    reloadReqFailed: "Požadavek na opětovné načtení se nezdařil", selectDest: "Vyberte umístění pro uložení...", exportReqFailed: "Požadavek na export se nezdařil",
    cacheShown: "Zobrazena mezipaměť (položek: {0})", cacheUpdating: "Zobrazena mezipaměť, probíhá aktualizace... (položek: {0})",
    loadingN: "Načítání... (položek: {0})", loadDoneN: "Načítání dokončeno (položek: {0})", versionChecking: " · Kontrola verzí ({0}/{1})",
  },
  1036: {
    search: "Rechercher (* ? autorisés)", expandAll: "Tout développer", collapseAll: "Tout réduire", export: "Exporter", reload: "Recharger",
    settings: "Paramètres", close: "Fermer", theme: "Thème de couleur", themeLight: "Clair", themeDark: "Sombre",
    treeLabel: "Arborescence des documents", ctxOpen: "Ouvrir le fichier", ctxExpand: "Développer", ctxCollapse: "Réduire",
    exportCsv: "Exporter en CSV", exportJson: "Exporter en JSON", fetching: "Récupération des données...", connecting: "Connexion à Fusion...",
    noDocs: "Aucun document à afficher", loadFailed: "Échec du chargement", reloading: "Rechargement...",
    reloadReqFailed: "Échec de la demande de rechargement", selectDest: "Sélectionnez un emplacement d'enregistrement...", exportReqFailed: "Échec de la demande d'exportation",
    cacheShown: "Affichage du cache ({0} éléments)", cacheUpdating: "Affichage du cache, mise à jour... ({0} éléments)",
    loadingN: "Chargement... ({0} éléments)", loadDoneN: "Chargement terminé ({0} éléments)", versionChecking: " · Vérification des versions ({0}/{1})",
  },
  1031: {
    search: "Suchen (* ? möglich)", expandAll: "Alle erweitern", collapseAll: "Alle reduzieren", export: "Exportieren", reload: "Neu laden",
    settings: "Einstellungen", close: "Schließen", theme: "Farbschema", themeLight: "Hell", themeDark: "Dunkel",
    treeLabel: "Dokumentbaum", ctxOpen: "Datei öffnen", ctxExpand: "Erweitern", ctxCollapse: "Reduzieren",
    exportCsv: "Als CSV exportieren", exportJson: "Als JSON exportieren", fetching: "Daten werden abgerufen...", connecting: "Verbindung zu Fusion wird hergestellt...",
    noDocs: "Keine Dokumente zum Anzeigen", loadFailed: "Laden fehlgeschlagen", reloading: "Wird neu geladen...",
    reloadReqFailed: "Anforderung zum Neuladen fehlgeschlagen", selectDest: "Speicherort auswählen...", exportReqFailed: "Exportanforderung fehlgeschlagen",
    cacheShown: "Cache wird angezeigt ({0} Elemente)", cacheUpdating: "Cache wird angezeigt, Aktualisierung läuft... ({0} Elemente)",
    loadingN: "Wird geladen... ({0} Elemente)", loadDoneN: "Laden abgeschlossen ({0} Elemente)", versionChecking: " · Versionen werden geprüft ({0}/{1})",
  },
  1038: {
    search: "Keresés (* ? használható)", expandAll: "Összes kibontása", collapseAll: "Összes összecsukása", export: "Exportálás", reload: "Újratöltés",
    settings: "Beállítások", close: "Bezárás", theme: "Színtéma", themeLight: "Világos", themeDark: "Sötét",
    treeLabel: "Dokumentumfa", ctxOpen: "Fájl megnyitása", ctxExpand: "Kibontás", ctxCollapse: "Összecsukás",
    exportCsv: "Exportálás CSV-be", exportJson: "Exportálás JSON-be", fetching: "Adatok lekérése...", connecting: "Csatlakozás a Fusionhöz...",
    noDocs: "Nincs megjeleníthető dokumentum", loadFailed: "A betöltés sikertelen", reloading: "Újratöltés...",
    reloadReqFailed: "Az újratöltési kérés sikertelen", selectDest: "Válassza ki a mentés helyét...", exportReqFailed: "Az exportálási kérés sikertelen",
    cacheShown: "Gyorsítótár megjelenítése ({0} elem)", cacheUpdating: "Gyorsítótár megjelenítése, frissítés... ({0} elem)",
    loadingN: "Betöltés... ({0} elem)", loadDoneN: "Betöltés kész ({0} elem)", versionChecking: " · Verziók ellenőrzése ({0}/{1})",
  },
  1040: {
    search: "Cerca (* ? consentiti)", expandAll: "Espandi tutto", collapseAll: "Comprimi tutto", export: "Esporta", reload: "Ricarica",
    settings: "Impostazioni", close: "Chiudi", theme: "Tema colori", themeLight: "Chiaro", themeDark: "Scuro",
    treeLabel: "Albero dei documenti", ctxOpen: "Apri file", ctxExpand: "Espandi", ctxCollapse: "Comprimi",
    exportCsv: "Esporta come CSV", exportJson: "Esporta come JSON", fetching: "Recupero dei dati...", connecting: "Connessione a Fusion...",
    noDocs: "Nessun documento da visualizzare", loadFailed: "Caricamento non riuscito", reloading: "Ricaricamento...",
    reloadReqFailed: "Richiesta di ricaricamento non riuscita", selectDest: "Seleziona una posizione di salvataggio...", exportReqFailed: "Richiesta di esportazione non riuscita",
    cacheShown: "Visualizzazione della cache ({0} elementi)", cacheUpdating: "Visualizzazione della cache, aggiornamento... ({0} elementi)",
    loadingN: "Caricamento... ({0} elementi)", loadDoneN: "Caricamento completato ({0} elementi)", versionChecking: " · Verifica delle versioni ({0}/{1})",
  },
  1041: {
    search: "検索 (* ? 使用可)", expandAll: "全て展開", collapseAll: "全て折りたたむ", export: "エクスポート", reload: "再読み込み",
    settings: "設定", close: "閉じる", theme: "カラーテーマ", themeLight: "ライト", themeDark: "ダーク",
    treeLabel: "ドキュメントツリー", ctxOpen: "ファイルを開く", ctxExpand: "展開", ctxCollapse: "折りたたむ",
    exportCsv: "CSV で出力", exportJson: "JSON で出力", fetching: "データを取得中...", connecting: "Fusion に接続中...",
    noDocs: "表示するドキュメントがありません", loadFailed: "読み込みに失敗しました", reloading: "再読み込み中...",
    reloadReqFailed: "再読み込みの要求に失敗しました", selectDest: "保存先を選択してください...", exportReqFailed: "エクスポートの要求に失敗しました",
    cacheShown: "キャッシュ表示中 ({0}件)", cacheUpdating: "キャッシュ表示中・更新中... ({0}件)",
    loadingN: "読み込み中... ({0}件)", loadDoneN: "読み込み完了 ({0}件)", versionChecking: " ・バージョン確認中 ({0}/{1})",
  },
  1042: {
    search: "검색 (* ? 사용 가능)", expandAll: "모두 펼치기", collapseAll: "모두 접기", export: "내보내기", reload: "다시 로드",
    settings: "설정", close: "닫기", theme: "색 테마", themeLight: "라이트", themeDark: "다크",
    treeLabel: "문서 트리", ctxOpen: "파일 열기", ctxExpand: "펼치기", ctxCollapse: "접기",
    exportCsv: "CSV로 내보내기", exportJson: "JSON으로 내보내기", fetching: "데이터를 가져오는 중...", connecting: "Fusion에 연결하는 중...",
    noDocs: "표시할 문서가 없습니다", loadFailed: "로드하지 못했습니다", reloading: "다시 로드하는 중...",
    reloadReqFailed: "다시 로드 요청에 실패했습니다", selectDest: "저장 위치를 선택하세요...", exportReqFailed: "내보내기 요청에 실패했습니다",
    cacheShown: "캐시 표시 중 ({0}개)", cacheUpdating: "캐시 표시 중・업데이트 중... ({0}개)",
    loadingN: "로드 중... ({0}개)", loadDoneN: "로드 완료 ({0}개)", versionChecking: " · 버전 확인 중 ({0}/{1})",
  },
  1045: {
    search: "Szukaj (można użyć * ?)", expandAll: "Rozwiń wszystko", collapseAll: "Zwiń wszystko", export: "Eksportuj", reload: "Wczytaj ponownie",
    settings: "Ustawienia", close: "Zamknij", theme: "Motyw kolorów", themeLight: "Jasny", themeDark: "Ciemny",
    treeLabel: "Drzewo dokumentów", ctxOpen: "Otwórz plik", ctxExpand: "Rozwiń", ctxCollapse: "Zwiń",
    exportCsv: "Eksportuj do CSV", exportJson: "Eksportuj do JSON", fetching: "Pobieranie danych...", connecting: "Łączenie z Fusion...",
    noDocs: "Brak dokumentów do wyświetlenia", loadFailed: "Nie udało się wczytać", reloading: "Ponowne wczytywanie...",
    reloadReqFailed: "Nie udało się wysłać żądania ponownego wczytania", selectDest: "Wybierz lokalizację zapisu...", exportReqFailed: "Nie udało się wysłać żądania eksportu",
    cacheShown: "Wyświetlanie pamięci podręcznej (elementów: {0})", cacheUpdating: "Wyświetlanie pamięci podręcznej, aktualizacja... (elementów: {0})",
    loadingN: "Wczytywanie... (elementów: {0})", loadDoneN: "Wczytywanie zakończone (elementów: {0})", versionChecking: " · Sprawdzanie wersji ({0}/{1})",
  },
  1046: {
    search: "Pesquisar (* ? permitidos)", expandAll: "Expandir tudo", collapseAll: "Recolher tudo", export: "Exportar", reload: "Recarregar",
    settings: "Configurações", close: "Fechar", theme: "Tema de cores", themeLight: "Claro", themeDark: "Escuro",
    treeLabel: "Árvore de documentos", ctxOpen: "Abrir arquivo", ctxExpand: "Expandir", ctxCollapse: "Recolher",
    exportCsv: "Exportar como CSV", exportJson: "Exportar como JSON", fetching: "Obtendo dados...", connecting: "Conectando ao Fusion...",
    noDocs: "Nenhum documento para exibir", loadFailed: "Falha ao carregar", reloading: "Recarregando...",
    reloadReqFailed: "Falha na solicitação de recarga", selectDest: "Selecione um local para salvar...", exportReqFailed: "Falha na solicitação de exportação",
    cacheShown: "Exibindo cache ({0} itens)", cacheUpdating: "Exibindo cache, atualizando... ({0} itens)",
    loadingN: "Carregando... ({0} itens)", loadDoneN: "Carregamento concluído ({0} itens)", versionChecking: " · Verificando versões ({0}/{1})",
  },
  1049: {
    search: "Поиск (можно * ?)", expandAll: "Развернуть все", collapseAll: "Свернуть все", export: "Экспорт", reload: "Перезагрузить",
    settings: "Настройки", close: "Закрыть", theme: "Цветовая тема", themeLight: "Светлая", themeDark: "Тёмная",
    treeLabel: "Дерево документов", ctxOpen: "Открыть файл", ctxExpand: "Развернуть", ctxCollapse: "Свернуть",
    exportCsv: "Экспорт в CSV", exportJson: "Экспорт в JSON", fetching: "Получение данных...", connecting: "Подключение к Fusion...",
    noDocs: "Нет документов для отображения", loadFailed: "Не удалось загрузить", reloading: "Перезагрузка...",
    reloadReqFailed: "Не удалось выполнить запрос на перезагрузку", selectDest: "Выберите место сохранения...", exportReqFailed: "Не удалось выполнить запрос на экспорт",
    cacheShown: "Отображается кэш (элементов: {0})", cacheUpdating: "Отображается кэш, идёт обновление... (элементов: {0})",
    loadingN: "Загрузка... (элементов: {0})", loadDoneN: "Загрузка завершена (элементов: {0})", versionChecking: " · Проверка версий ({0}/{1})",
  },
  1034: {
    search: "Buscar (se permite * ?)", expandAll: "Expandir todo", collapseAll: "Contraer todo", export: "Exportar", reload: "Recargar",
    settings: "Configuración", close: "Cerrar", theme: "Tema de color", themeLight: "Claro", themeDark: "Oscuro",
    treeLabel: "Árbol de documentos", ctxOpen: "Abrir archivo", ctxExpand: "Expandir", ctxCollapse: "Contraer",
    exportCsv: "Exportar como CSV", exportJson: "Exportar como JSON", fetching: "Obteniendo datos...", connecting: "Conectando con Fusion...",
    noDocs: "No hay documentos que mostrar", loadFailed: "Error al cargar", reloading: "Recargando...",
    reloadReqFailed: "Error en la solicitud de recarga", selectDest: "Seleccione una ubicación para guardar...", exportReqFailed: "Error en la solicitud de exportación",
    cacheShown: "Mostrando caché ({0} elementos)", cacheUpdating: "Mostrando caché, actualizando... ({0} elementos)",
    loadingN: "Cargando... ({0} elementos)", loadDoneN: "Carga completada ({0} elementos)", versionChecking: " · Comprobando versiones ({0}/{1})",
  },
  1055: {
    search: "Ara (* ? kullanılabilir)", expandAll: "Tümünü genişlet", collapseAll: "Tümünü daralt", export: "Dışa aktar", reload: "Yeniden yükle",
    settings: "Ayarlar", close: "Kapat", theme: "Renk teması", themeLight: "Açık", themeDark: "Koyu",
    treeLabel: "Belge ağacı", ctxOpen: "Dosyayı aç", ctxExpand: "Genişlet", ctxCollapse: "Daralt",
    exportCsv: "CSV olarak dışa aktar", exportJson: "JSON olarak dışa aktar", fetching: "Veriler alınıyor...", connecting: "Fusion'a bağlanılıyor...",
    noDocs: "Görüntülenecek belge yok", loadFailed: "Yükleme başarısız oldu", reloading: "Yeniden yükleniyor...",
    reloadReqFailed: "Yeniden yükleme isteği başarısız oldu", selectDest: "Kaydetme konumunu seçin...", exportReqFailed: "Dışa aktarma isteği başarısız oldu",
    cacheShown: "Önbellek gösteriliyor ({0} öğe)", cacheUpdating: "Önbellek gösteriliyor, güncelleniyor... ({0} öğe)",
    loadingN: "Yükleniyor... ({0} öğe)", loadDoneN: "Yükleme tamamlandı ({0} öğe)", versionChecking: " · Sürümler denetleniyor ({0}/{1})",
  },
};

const LANG_TAGS = {
  2052: "zh-CN", 1028: "zh-TW", 1029: "cs", 1033: "en", 1036: "fr", 1031: "de", 1038: "hu", 1040: "it",
  1041: "ja", 1042: "ko", 1045: "pl", 1046: "pt-BR", 1049: "ru", 1034: "es", 1055: "tr",
};

let currentLang = 1033;

// 未知の言語は 1033 にフォールバックする。{0} {1} ... は引数で置換する
function t(key, ...args) {
  const dict = I18N[currentLang] || I18N[1033];
  const s = dict[key] ?? I18N[1033][key] ?? key;
  return s.replace(/\{(\d+)\}/g, (m, i) => (args[i] !== undefined ? args[i] : m));
}

function applyLanguage(lang) {
  const n = Number(lang);
  currentLang = I18N[n] ? n : 1033;
  document.documentElement.lang = LANG_TAGS[currentLang];
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    const s = t(el.dataset.i18nTitle);
    el.dataset.tooltip = s;
    el.setAttribute("aria-label", s);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.querySelectorAll('[role="tree"]').forEach((el) => {
    el.setAttribute("aria-label", t("treeLabel"));
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    el.setAttribute("aria-label", t(el.dataset.i18nAria));
  });
}
