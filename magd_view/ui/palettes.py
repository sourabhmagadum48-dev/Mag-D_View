"""The three Mag-D looks, in one place for every part of the app (Data and CAD sections alike).
Plain colour values, no Qt, so any module can read them. theme.py applies them to the app.

Order in menus and for Ctrl+Shift+T: light, medium, dark. Dark (graphite) is the default.
Red is kept for cursor C1 and markers, so no trace is red in any look.
"""

THEMES = ("light", "medium", "dark")
DEFAULT = "dark"
LABELS = {"light": "Light", "medium": "Medium", "dark": "Dark"}

# UI colours. BG: plot and list backgrounds; PANEL/PANEL2: window and raised panels; ALT: alternate
# rows; LINE: hairlines; BTN/BTN_EDGE: buttons; TEXT/MUTE/DISABLED: text; ACC: HUD lines and
# highlights; ACC_SOFT: hover; FLAME: cursor C1; MARK: markers; LIMIT: limit lines and warnings;
# OK/BAD: check lines (formula dialog); DARK_FRAME: Windows title bar dark or not.
PALETTES = {
    "dark": dict(BG="#0b0b0c", PANEL="#141516", PANEL2="#1a1b1d", ALT="#111213", LINE="#2c2e31",
                 BTN="#1d1e20", BTN_EDGE="#3a3c40", TEXT="#e6e6e6", MUTE="#9a9da1", DISABLED="#5c5f63",
                 ACC="#d9dcdf", ACC_SOFT="#ffffff", FLAME="#ff4b1f", MARK="#e6e1c5", LIMIT="#ffb020",
                 OK="#7bd88f", BAD="#ffb020", DARK_FRAME=True),
    "medium": dict(BG="#46494e", PANEL="#515459", PANEL2="#5b5e64", ALT="#4b4e53", LINE="#6c7076",
                   BTN="#585b61", BTN_EDGE="#7a7e85", TEXT="#f4f4f5", MUTE="#cfd2d6", DISABLED="#959aa0",
                   ACC="#f0f2f4", ACC_SOFT="#ffffff", FLAME="#ff6a40", MARK="#f3edd0", LIMIT="#ffc24d",
                   OK="#9ee8ad", BAD="#ffc24d", DARK_FRAME=True),
    "light": dict(BG="#ffffff", PANEL="#f2f3f5", PANEL2="#e8eaed", ALT="#f7f8fa", LINE="#cfd3d9",
                  BTN="#ffffff", BTN_EDGE="#b9bec6", TEXT="#1b1d20", MUTE="#5c626b", DISABLED="#a3a8b0",
                  ACC="#1f2933", ACC_SOFT="#000000", FLAME="#e0361a", MARK="#7a6a2f", LIMIT="#c77700",
                  OK="#2e7d32", BAD="#c62828", DARK_FRAME=False),
}

# Stock trace colours, the same position in each look, so a trace keeps its place when the look changes.
TRACES = {
    "dark": ["#d9dcdf", "#ffb020", "#4fc3f7", "#f78fb3", "#c792ff", "#ffd166", "#ff8a5c", "#9ad1ff",
             "#e6e1c5", "#80cbc4", "#b8c4d6", "#ef9a9a"],
    "medium": ["#f0f2f4", "#ffbb33", "#5fd0ff", "#ff9cc0", "#d2a6ff", "#ffdb70", "#ff9a6e", "#a9dbff",
               "#f2edd2", "#8fdcd4", "#c9d4e4", "#f5a8a8"],
    "light": ["#1f2933", "#c77700", "#0277bd", "#c2185b", "#7b1fa2", "#9e7c00", "#e65100", "#1565c0",
              "#6d4c41", "#00897b", "#455a64", "#8d6e63"],
}

# Python colouring in the script panel: keyword, API name, number, text, comment.
SYNTAX = {
    "dark": dict(keyword="#c792ff", api="#4fc3f7", number="#ffd166", string="#a5d6a7", comment="#7d8288"),
    "medium": dict(keyword="#e0b8ff", api="#8adcff", number="#ffe08a", string="#c4ecc6", comment="#bcc0c5"),
    "light": dict(keyword="#7b1fa2", api="#0277bd", number="#9e7c00", string="#2e7d32", comment="#6b7178"),
}


def next_theme(name):
    """The look after `name` in the Ctrl+Shift+T cycle: light, medium, dark, light..."""
    i = THEMES.index(name) if name in THEMES else THEMES.index(DEFAULT)
    return THEMES[(i + 1) % len(THEMES)]
