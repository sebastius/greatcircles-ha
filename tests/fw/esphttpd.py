# Minimal stand-in for the firmware's C module; configform.py only needs these two.
_HTML = str.maketrans({'"': "&quot;", "'": "&apos;", "&": "&amp;", "<": "&lt;", ">": "&gt;"})


def htmlencode(s):
    return s.translate(_HTML)


def urlencode_path(s):
    return s
