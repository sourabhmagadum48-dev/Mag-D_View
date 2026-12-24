"""The three Mag-D View looks (0.7 Console design), in one place for every part of the app.
Plain colour values, no Qt, so any module can read them. theme.py applies them to the app.

Design rule: the frame is quiet grey, colour is kept for signals. Teal (ACC) marks what is selected
or active and nothing else; red/orange is kept for cursor C1 and alarms, amber for limits and
cautions, green for OK. No trace is red in any look.

Order in menus and for Ctrl+Shift+T: light, medium (shown as "Slate"), dark. Dark is the default.
The key "medium" stays so settings saved by 0.5 and 0.6 still pick the middle look.
"""

THEMES = ("light", "medium", "dark")
DEFAULT = "dark"
LABELS = {"light": "Light", "medium": "Slate", "dark": "Dark"}

# Surfaces, darkest to lightest in the dark looks (lightest to darker in Light):
#   BG      plot canvas and lists that hold data
#   TOP     menu bar, toolbar and status bar
#   PANEL   window and side panes
#   PANEL2  raised: cards, menus, table headers, readout strip
#   SURF3   hover and pressed
#   SURF4   scroll handles, slider grooves
# Lines: LINE hairlines, LINE2 control outlines (BTN_EDGE). Text: TEXT, MUTE (secondary),
# DISABLED (captions and disabled). ACC teal with ACC_TEXT on it and ACC_WEAK behind checked items.
# FLAME cursor C1, ACC_SOFT cursor C2, MARK markers, LIMIT limit lines and cautions, ALARM, OK/BAD.
PALETTES = {
    "dark": dict(
        BG="#05070a", TOP="#07090c", PANEL="#0b0e12", PANEL2="#0f1318", SURF3="#151b22", SURF4="#1c242d",
        ALT="#0d1015", LINE="#1d262f", LINE2="#2c3844", BTN="#0b0e12", BTN_EDGE="#2c3844",
        TEXT="#d5dee7", MUTE="#8ea0b2", DISABLED="#5c6b7a",
        ACC="#2ed3c0", ACC_TEXT="#03110f", ACC_WEAK="rgba(46,211,192,0.14)", ACC_SOFT="#d5dee7",
        FLAME="#ff6a3d", MARK="#e6e1c5", LIMIT="#ffc940", ALARM="#ff4d5a", CAUTION="#ffc940",
        OK="#3fd17f", BAD="#ffc940", GRID="#ffffff", AXIS="#6e8091", DARK_FRAME=True),
    "medium": dict(
        BG="#0d1318", TOP="#1b242c", PANEL="#212b34", PANEL2="#27323c", SURF3="#2f3b46", SURF4="#384552",
        ALT="#242f39", LINE="#323f4b", LINE2="#465564", BTN="#212b34", BTN_EDGE="#465564",
        TEXT="#e3eaf1", MUTE="#a9b8c6", DISABLED="#7e8e9e",
        ACC="#3fe0cc", ACC_TEXT="#04120f", ACC_WEAK="rgba(63,224,204,0.16)", ACC_SOFT="#e3eaf1",
        FLAME="#ff7448", MARK="#f3edd0", LIMIT="#ffcf52", ALARM="#ff5d69", CAUTION="#ffcf52",
        OK="#45d68a", BAD="#ffcf52", GRID="#ffffff", AXIS="#7f91a2", DARK_FRAME=True),
    "light": dict(
        BG="#fcfdfd", TOP="#e4e9ed", PANEL="#edf1f4", PANEL2="#f8fafb", SURF3="#dce3e8", SURF4="#cdd6dd",
        ALT="#f3f6f8", LINE="#c3cdd6", LINE2="#9dabb8", BTN="#f8fafb", BTN_EDGE="#9dabb8",
        TEXT="#0d141b", MUTE="#394856", DISABLED="#647484",
        ACC="#08877b", ACC_TEXT="#ffffff", ACC_WEAK="rgba(8,135,123,0.12)", ACC_SOFT="#0d141b",
        FLAME="#d8421b", MARK="#7a6a2f", LIMIT="#a86f00", ALARM="#cf2f3b", CAUTION="#a86f00",
        OK="#1b8a4b", BAD="#cf2f3b", GRID="#0f172a", AXIS="#4c5c6b", DARK_FRAME=False),
}

# Stock trace colours, the same position in each look, so a trace keeps its place when the look changes.
TRACES = {
    "dark": ["#e3e9ef", "#ffb238", "#4cc3ff", "#ff8fb7", "#b59cff", "#ffe27a", "#ff8c5a", "#6fe3cf",
             "#c8e86e", "#94b4ff", "#f0c9a0", "#9fe6ff"],
    "medium": ["#e3e9ef", "#ffb238", "#4cc3ff", "#ff8fb7", "#b59cff", "#ffe27a", "#ff8c5a", "#6fe3cf",
               "#c8e86e", "#94b4ff", "#f0c9a0", "#9fe6ff"],
    "light": ["#16202a", "#c47300", "#0277bd", "#c2185b", "#6a3fc1", "#8c6d00", "#e65100", "#00897b",
              "#5e8c00", "#2f5bd3", "#8d6e63", "#0091b5"],
}

# Stock colours of 0.5 and 0.6, so a calculated channel saved with them still follows the look.
LEGACY_TRACES = [
    ["#d9dcdf", "#ffb020", "#4fc3f7", "#f78fb3", "#c792ff", "#ffd166", "#ff8a5c", "#9ad1ff",
     "#e6e1c5", "#80cbc4", "#b8c4d6", "#ef9a9a"],
    ["#f0f2f4", "#ffbb33", "#5fd0ff", "#ff9cc0", "#d2a6ff", "#ffdb70", "#ff9a6e", "#a9dbff",
     "#f2edd2", "#8fdcd4", "#c9d4e4", "#f5a8a8"],
    ["#1f2933", "#c77700", "#0277bd", "#c2185b", "#7b1fa2", "#9e7c00", "#e65100", "#1565c0",
     "#6d4c41", "#00897b", "#455a64", "#8d6e63"],
]

# Python colouring in the script panel: keyword, API name, number, text, comment.
SYNTAX = {
    "dark": dict(keyword="#b59cff", api="#4cc3ff", number="#ffe27a", string="#9fe0a8", comment="#5c6b7a"),
    "medium": dict(keyword="#c9b6ff", api="#7dd6ff", number="#ffe48f", string="#b5ebbc", comment="#8c9cac"),
    "light": dict(keyword="#6a3fc1", api="#0277bd", number="#8c6d00", string="#1b8a4b", comment="#647484"),
}

# Fonts (bundled in ui/res/fonts, SIL Open Font License): Inter for words, JetBrains Mono for
# numbers, captions, file-format tags and switches.
UI_FONT = "Inter"
MONO_FONT = "JetBrains Mono"


def next_theme(name):
    """The look after `name` in the Ctrl+Shift+T cycle: light, medium, dark, light..."""
    i = THEMES.index(name) if name in THEMES else THEMES.index(DEFAULT)
    return THEMES[(i + 1) % len(THEMES)]
