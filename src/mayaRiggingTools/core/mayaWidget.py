# import maya.cmds as mc ## PLACE THESE IN MAYA VIEWPORT ##

# import sys ## PLACE THESE IN MAYA VIEWPORT ##
# sys.path.append(" E:/Technical Direction/MayaRiggingTools") ## PLACE THESE IN MAYA VIEWPORT, change depending on location showing in vscode terminal ##

# mc.commandPort(n="localhost:7001") ## PLACE THESE IN MAYA VIEWPORT ##

# print("Hello from VSCode")#alt-shift-m
import maya.cmds as mc
import maya.OpenMayaUI as omui
from PySide6.QtWidgets import QMainWindow, QWidget
from PySide6.QtCore import Qt
from shiboken6 import wrapInstance

# mc.sphere(n="mySphere")
# mc.polyCube(n="myCube")

def GetMayaMainWindow()->QMainWindow:
    mayaMainWindow = omui.MQtUtil.mainWindow()
    # mayaMainWindow is a low C++ object, we convert it to an int to get it's address, and then convert to python QMainWindow
    return wrapInstance(int(mayaMainWindow), QMainWindow)

def RemoveWidgetWithHash(hashName):
    for widget in GetMayaMainWindow().findChildren(QWidget, hashName):
        widget.deleteLater()

# creates a class called QMayaWidget that is based on QWidget
class QMayaWidget(QWidget):
    def __init__(self):
        super().__init__(parent = GetMayaMainWindow())

        #Rmove any exisiting widget that has the hash name
        RemoveWidgetWithHash(self.GetWidgetHash())

        # give every new instance of this widjet the same widget hash as their name
        self.setObjectName(self.GetWidgetHash())
        self.setWindowFlags(Qt.WindowType.Window)
    
    # a hash is a globally unique id
    def GetWidgetHash(self):
        return "5ef2ae6d207320419a3d9ae3d5011f8b8e4422f1a9691c6bf9ff63d6a26b3c08"

# testWidget = QMainWindow()
# print(GetMayaMainWindow())
# testWidget.show()
# print(GetMayaMainWindow)
# print(GetMayaMainWindow())