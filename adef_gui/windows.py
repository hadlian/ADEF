"""The few things that Tkinter does not have: files dropped on a window, sharp text, a desktop shortcut. Windows only."""
from __future__ import annotations

import ctypes
import os
import pathlib
import sys
from ctypes import wintypes

WM_DROPFILES, WM_NCDESTROY, GA_ROOT = 0x233, 0x82, 2
_PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_size_t, ctypes.c_size_t)


def _function(library, name, result, *arguments):
    f = getattr(ctypes.WinDLL(library), name)
    f.restype, f.argtypes = result, arguments
    return f


def before_the_window():
    """Text in the real resolution of the screen, and an own place in the taskbar."""
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(1)
        ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p("ADEF.Desktop"))
    except (OSError, AttributeError):
        pass


def tell(text):
    """A message without Tkinter, for a start that fails."""
    ctypes.WinDLL("user32").MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p("ADEF"), 0x10)


class DropTarget:
    """Collects the paths of dropped files in `dropped`. The window looks there from time to time: Windows calls in the middle
    of Tkinter's own work, where nothing of Tkinter may be used."""

    def __init__(self, widget):
        self.dropped = []
        self.window = _function("user32", "GetAncestor", wintypes.HWND, wintypes.HWND, wintypes.UINT)(widget.winfo_id(), GA_ROOT)
        self._next = _function("comctl32", "DefSubclassProc", ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t)
        self._remove = _function("comctl32", "RemoveWindowSubclass", wintypes.BOOL, wintypes.HWND, _PROC, ctypes.c_size_t)
        self._query = _function("shell32", "DragQueryFileW", wintypes.UINT, ctypes.c_size_t, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT)
        self._finish = _function("shell32", "DragFinish", None, ctypes.c_size_t)
        self._proc = _PROC(self._message)                        # must live as long as the window
        _function("comctl32", "SetWindowSubclass", wintypes.BOOL, wintypes.HWND, _PROC, ctypes.c_size_t, ctypes.c_size_t)(self.window, self._proc, 1, 0)
        _function("shell32", "DragAcceptFiles", None, wintypes.HWND, wintypes.BOOL)(self.window, True)

    def _message(self, window, message, w, l, _id, _data):
        if message == WM_DROPFILES:
            for n in range(self._query(w, 0xFFFFFFFF, None, 0)):
                size = self._query(w, n, None, 0) + 1
                text = ctypes.create_unicode_buffer(size)
                self._query(w, n, text, size)
                self.dropped.append(text.value)
            self._finish(w)
            return 0
        if message == WM_NCDESTROY:
            self.close()
        return self._next(window, message, w, l)

    def take(self):
        out, self.dropped[:] = list(self.dropped), []
        return out

    def close(self):
        self._remove(self.window, self._proc, 1)


def drives():
    return os.listdrives()


def show_in_folder(path):
    """Opens Explorer with the file selected."""
    import subprocess
    subprocess.Popen('explorer.exe /select,"%s"' % os.path.normpath(path))


def create_shortcut(app, config, folder=None) -> str:
    """ADEF.lnk on the desktop: this Python without a console, this program, these settings."""
    import win32com.client                                       # pywin32, which the MCP SDK brings
    shell = win32com.client.Dispatch("WScript.Shell")
    path = os.path.join(folder or shell.SpecialFolders("Desktop"), "ADEF.lnk")
    app = pathlib.Path(app).resolve()
    s = shell.CreateShortcut(path)
    s.TargetPath = str(pathlib.Path(sys.executable).with_name("pythonw.exe"))
    s.Arguments = '-I "%s" --config "%s"' % (app, pathlib.Path(config).resolve())
    s.WorkingDirectory = str(app.parents[1])
    s.IconLocation = str(app.with_name("adef.ico"))
    s.Description = "ADEF: extract automotive calibration files"
    s.Save()
    return path
