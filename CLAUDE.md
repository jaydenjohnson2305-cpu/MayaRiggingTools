# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Maya rigging tools written in Python 3.12 + PySide6. The code only runs inside Autodesk Maya: there is no build step, test suite or linter. `Vendor/mayaSDK` holds Maya's Python stubs (`maya`, `flux`, `shiboken6`) for editor autocompletion only. It is third-party code, so don't edit it.

`.env` sets `PYTHONPATH=./src;./vendor/mayaSDK` so the editor can resolve `mayaRiggingTools.*` and `maya.*` imports.

## Running code

- **Installing in Maya:** drag `install.mel` into the Maya viewport. It finds its own path through a dummy `ScriptLocator` proc and `whatIs`, then adds a shelf button. When clicked, the button appends `<repo>/src/` to `sys.path` and runs `exec(open(<repo>/src/mayaRiggingTools/tools/<name>.py).read())`. The shelf icon is `assets/icons/<name>.png` if that file exists.
- **Iterating from VS Code:** run `mc.commandPort(n="localhost:7001")` in Maya, then send the current file with alt+shift+m (MayaCode extension). See the comment header in `core/mayaWidget.py`.

## Architecture

- `src/mayaRiggingTools/core/` holds shared modules. There are no `__init__.py` files, so these are namespace packages.
  - `mayaWidget.py`: `QMayaWidget`, the base class for every tool window. It parents the window to Maya's main window through `MQtUtil.mainWindow()` and `shiboken6.wrapInstance`. It also deletes any existing widget with the same object name (`GetWidgetHash()`), so reopening a tool replaces the old window rather than adding another one. **Each tool subclass must override `GetWidgetHash()` with its own unique string.**
  - `mayaUtlities.py` (the misspelling is in the real filename and in the imports, so keep it): helpers for controller curves (circle FK, box IK, plus shape), parent lookup and world-space position reads/writes as `MVector`. Controller names follow `ac_fk_<jnt>` / `ac_ik_<jnt>`, with an offset group `<ctrl>_grp`.
- `src/mayaRiggingTools/tools/` holds one script per tool, and the filename must match the shelf name used in `install.mel`. Tool scripts are run with `exec`, not imported, so:
  - Each script ends with a top-level call that opens its window, for example `LimbRiggerWidget().show()`.
  - Each script calls `importlib.reload()` on the `core` modules so that edits are picked up without restarting Maya. Do the same in any new tool.
- Tool pattern (see `limbRigger.py`): a custom exception class, a logic class that wraps `maya.cmds`, and a `QMayaWidget` subclass for the UI. The widget catches the tool's exception and shows it in a `QMessageBox.critical` dialog.

## Adding a new tool

1. Create `src/mayaRiggingTools/tools/<toolName>.py` following the pattern above, with a unique `GetWidgetHash()`.
2. Optionally add an icon at `assets/icons/<toolName>.png`.
3. Add `AddPluginToShelf("<toolName>", "<Label>");` at the end of `install.mel`.
4. Document the tool in `README.md`, which describes each tool's install steps, usage and class structure.
