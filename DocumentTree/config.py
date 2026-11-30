"""
アドイン全体で共有するグローバル設定 (ID・名称・UI配置・メッセージ)
"""
# Application Global Variables
# This module serves as a way to share variables across different
# modules (global variables).

import os

# Flag that indicates to run in Debug mode or not. When running in Debug mode
# more information is written to the Text Command window. Generally, it's useful
# to set this to True while developing an add-in and set it to False when you
# are ready to distribute it.
DEBUG = False

# Gets the name of the add-in from the name of the folder the py file is in.
# This is used when defining unique internal names for various UI elements
# that need a unique name. It's also recommended to use a company name as
# part of the ID to better ensure the ID is unique.
ADDIN_NAME = os.path.basename(os.path.dirname(__file__))
COMPANY_NAME = "kantoku"

# Palettes
sample_palette_id = f"{COMPANY_NAME}_{ADDIN_NAME}_palette_id"

# Palette
PALETTE_NAME = "Document Tree"

# UI Location
WORKSPACE_ID = "FusionSolidEnvironment"
TAB_ID = "ToolsTab"
TAB_NAME = "Test"
PANEL_ID = "SolidScriptsAddinsPanel"
PANEL_NAME = "Document"
PANEL_AFTER = ""

# Messages
# 表示文言は commands/DocumentTree/i18n.py (多言語化)
UNKNOWN_USER = "?????"
