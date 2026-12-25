"""Classic-Fassung (Windows 7/8/8.1): PySide6-Namen auf Qt 5 (PySide2) abgebildet.

Nur die Classic-Version nimmt diesen Ordner in den Suchpfad auf. Die normale
Version (Qt 6) benutzt ihn nie und bleibt dadurch unveraendert.
Der Quelltext von SimpleVNA und NanoVNASaver bleibt gleich, nur die Qt-Namen
werden hier uebersetzt.
"""
import os
import sys

import PySide2
from PySide2 import QtCore, QtGui, QtSvg, QtWidgets

__version__ = PySide2.__version__
__version_info__ = PySide2.__version_info__
__classic__ = True

# Qt 6 hat diese Klassen in QtGui, Qt 5 in QtWidgets
for _n in ("QAction", "QActionGroup", "QShortcut", "QUndoCommand", "QUndoStack", "QUndoGroup"):
    if not hasattr(QtGui, _n) and hasattr(QtWidgets, _n):
        setattr(QtGui, _n, getattr(QtWidgets, _n))
# QFileSystemModel ist in Qt 6 ebenfalls in QtGui
if not hasattr(QtGui, "QFileSystemModel") and hasattr(QtWidgets, "QFileSystemModel"):
    QtGui.QFileSystemModel = QtWidgets.QFileSystemModel

# exec() statt exec_()
for _mod in (QtCore, QtGui, QtWidgets):
    for _name in dir(_mod):
        _cls = getattr(_mod, _name, None)
        if isinstance(_cls, type) and hasattr(_cls, "exec_") and not hasattr(_cls, "exec"):
            try:
                setattr(_cls, "exec", getattr(_cls, "exec_"))
            except (TypeError, AttributeError):
                pass

# Qt 6: QLibraryInfo.path(LibraryPath.X), Qt 5: QLibraryInfo.location(LibraryLocation.X)
if not hasattr(QtCore.QLibraryInfo, "path"):
    QtCore.QLibraryInfo.LibraryPath = QtCore.QLibraryInfo.LibraryLocation
    QtCore.QLibraryInfo.path = staticmethod(QtCore.QLibraryInfo.location)

# Qt 6 skaliert auf hochaufloesenden Bildschirmen von selbst, Qt 5 muss es einschalten
os.environ.setdefault("QT_SCALE_FACTOR_ROUNDING_POLICY", "PassThrough")   # 150 % bleiben 150 %, wie in Qt 6
QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

for _name, _mod in (("QtCore", QtCore), ("QtGui", QtGui), ("QtWidgets", QtWidgets), ("QtSvg", QtSvg)):
    sys.modules["PySide6." + _name] = _mod
