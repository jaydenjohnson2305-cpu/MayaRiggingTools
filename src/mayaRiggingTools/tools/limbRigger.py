#Send To Maya: alt-shift-m
import mayaRiggingTools.core.mayaWidget #Imports mayaWidget module from the mayaRiggingTools
import mayaRiggingTools.core.mayaUtlities # Imports mayaUtilities module
from maya.OpenMaya import MVector

import importlib # Imports Pyhton Library module
importlib.reload(mayaRiggingTools.core.mayaWidget) # Re-excutes/Re-Loads the imported mayaWidget module
importlib.reload(mayaRiggingTools.core.mayaUtlities) # Re-excutes/Re-Loads the imported mayaWidget module

import maya.cmds as mc # Imports Maya command module

from mayaRiggingTools.core.mayaUtlities import (GetParent, 
                                                CreateCirclecontrollerForJnt, 
                                                CreateIKBoxControllerForJnt, 
                                                CreatePlus,
                                                GetPosAsMVec,
                                                PrintVec,
                                                SetPosToMVec,
                                                SetControllerThickness,
                                                SetControllerColor
                                                ) # Imports the projects GetParent and CreateCiclecontrollerForJnt helpers
from mayaRiggingTools.core.mayaWidget import QMayaWidget # IMports the projects QMayaWidget base class for the tool window
from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox, QDoubleSpinBox, QSlider, QComboBox, QColorDialog # Import classes that are Widgets you can add into your window. #Defines how the window is  laid out ()
from PySide6.QtGui import QRegularExpressionValidator, QColor, QPixmap, QIcon
from PySide6.QtCore import Qt

# Preset controller colors shown in the color dropdown, as (name, (r, g, b)) in the 0-1 range
CONTROLLER_COLOR_PRESETS = [
    ("Yellow", (1.0, 1.0, 0.0)),
    ("Red", (1.0, 0.0, 0.0)),
    ("Blue", (0.0, 0.3, 1.0)),
    ("Green", (0.0, 1.0, 0.2)),
    ("Cyan", (0.0, 1.0, 1.0)),
    ("Magenta", (1.0, 0.0, 1.0)),
    ("Orange", (1.0, 0.5, 0.0)),
    ("White", (1.0, 1.0, 1.0)),
]
CUSTOM_COLOR_LABEL = "Custom..."

class LimbRiggerException(Exception): # Defines class responsible for "Exception" which is the parent class for all errors
    pass #

class LimbRigger: # The actual Rigger class that is responsible for storing limb rigging data and its joint chain, as well as rigging the limbs
    def __init__(self): # Defines the LimbRigger constructor 
        self.nameBase = None # Sets nameBase prefix to None(No value Assigned)
        self.rootJnt = None # Sets rootJnt prefix to None(No value Assigned)
        self.midJnt = None # Sets midJnt prefix to None(No value Assigned)
        self.endJnt = None # Sets endJnt prefix to None(No value Assigned)
        self.controllerThickness = 1 # Curve lineWidth applied to every controller
        self.controllerColor = CONTROLLER_COLOR_PRESETS[0][1] # (r, g, b) in the 0-1 range applied to every controller
        self.controllerSize = 10 # Radius of the FK circles and size of the IK box; pole vector and blend controls scale relative to this

    def CollectSelectionAsJnt(self): # Defines method responsible for collecting all the joints
        selection = mc.ls(sl=True) # Returns name of currently selected Maya objects as a list
        if not selection or len(selection) != 3: # Test if the selection is empty or contains a number of objects other than three
            raise LimbRiggerException(f"{selection} is the wrong selection, please select the root, middle, and end joint") # Raises custom LimbRiggerException exception to show error meassge that "___" is the wrong selection
        
        print("collecting") # Prints out "collecting"
        for selected in selection: # Iterates once per selected object:
            if mc.objectType(selected) != "joint": # Checking if object selected is not a joint
                raise LimbRiggerException(f"{selection} is the wrong selection, please select the root, middle, and end joint") # Raises custom LimbRiggerException exception to show error meassge that "___" is the wrong selection

        if GetParent(selection[2]) != selection[1] or GetParent(selection[1]) != selection[0]: # Checks if third object is a child of the second, and if the second is the child of the first, or raises LimbRiggerException
            raise LimbRiggerException(f"selected joints ae not a limb chain: {selection}") # Raises custom LimbRiggerException exception to show error meassge that "___" is not in the selected limb chain
        
        self.rootJnt = selection[0] # Values of the 3 attributes are assigned to their joints
        self.midJnt = selection[1] # Values of the 3 attributes are assigned to their joints
        self.endJnt = selection[2] # Values of the 3 attributes are assigned to their joints
        
    def RigLimb(self): # Defines the method responsible for rigging the limbs
        endCtrl, endCtrlGrp = CreateCirclecontrollerForJnt(self.endJnt, self.controllerSize)
        midCtrl, midCtrlGrp = CreateCirclecontrollerForJnt(self.midJnt, self.controllerSize)
        rootCtrl, rootCtrlGrp = CreateCirclecontrollerForJnt(self.rootJnt, self.controllerSize)

         #Setting up the groups for the FK controller. 
        mc.parent(endCtrlGrp, midCtrl) # EndCrtlGrp will be parented under the midctrl
        mc.parent(midCtrlGrp, rootCtrl) # midCrtlGrp will be parented under the rootCtrl

        print("rigging")

        ikEndCtrl, ikEndCtrlGrp = CreateIKBoxControllerForJnt(self.endJnt, self.controllerSize)


        ikHandleName = f"ikHandle_{self.nameBase}"
        mc.ikHandle(n=ikHandleName, sj=self.rootJnt, ee=self.endJnt, sol="ikRPsolver")

        rootJntPos = GetPosAsMVec(self.rootJnt)
        endJntPos = GetPosAsMVec(self.endJnt)
        poleVectorValues = mc.getAttr(f"{ikHandleName}.poleVector")[0]
        poleVector = MVector(poleVectorValues[0], poleVectorValues[1], poleVectorValues[2])
        poleVector.normalize()

        PrintVec(rootJntPos)
        PrintVec(endJntPos)
        PrintVec(poleVector)

        rootToEndVec = endJntPos - rootJntPos
        limbLength = rootToEndVec.length()

        poleVectorCtrlPos = rootJntPos + rootToEndVec/2.0 + poleVector * limbLength

        ikMidCtrl = f"ac_ik_{self.midJnt}"
        mc.spaceLocator(n=ikMidCtrl)
        locatorScale = self.controllerSize / 10.0 # Locator is 1 unit at the default size of 10
        mc.setAttr(f"{ikMidCtrl}Shape.localScale", locatorScale, locatorScale, locatorScale, type="double3")

        ikMidCtrlGrp = f"{ikMidCtrl}_grp"
        mc.group(ikMidCtrl, n=ikMidCtrlGrp)

        SetPosToMVec(ikMidCtrl, poleVectorCtrlPos)
        mc.poleVectorConstraint(ikMidCtrl, ikHandleName)

        mc.parent(ikHandleName, ikEndCtrl)

        # ikfkBlend Ctrl
        ikfkBlendCtrl = CreatePlus(self.nameBase + "_ikfk_blend", self.controllerSize / 10.0) # Plus is 1 unit at the default size of 10
        ikfkBlendCtrlGrp = f"{ikfkBlendCtrl}_grp"
        mc.group(ikfkBlendCtrl, n=ikfkBlendCtrlGrp)
        ikfkBlendPos = rootJntPos + MVector(rootJntPos.x, 0, 0)
        SetPosToMVec(ikfkBlendCtrl, ikfkBlendPos)

        ikfkBlendAttrName = "ikfk_blend"
        mc.addAttr(ikfkBlendCtrl, ln=ikfkBlendAttrName, k=True, min=0, max=1, at="double")
        ikfkBlendAttr = f"{ikfkBlendCtrl}.{ikfkBlendAttrName}"
        mc.setAttr(f"{ikfkBlendCtrl}.tx", lock=True, channelBox=False, k=False)
        mc.setAttr(f"{ikfkBlendCtrl}.ty", lock=True, channelBox=False, k=False)
        mc.setAttr(f"{ikfkBlendCtrl}.tz", lock=True, channelBox=False, k=False)

        mc.setAttr(f"{ikfkBlendCtrl}.sx", lock=True, channelBox=False, k=False)
        mc.setAttr(f"{ikfkBlendCtrl}.sy", lock=True, channelBox=False, k=False)
        mc.setAttr(f"{ikfkBlendCtrl}.sz", lock=True, channelBox=False, k=False)

        mc.setAttr(f"{ikfkBlendCtrl}.rx", lock=True, channelBox=False, k=False)
        mc.setAttr(f"{ikfkBlendCtrl}.ry", lock=True, channelBox=False, k=False)
        mc.setAttr(f"{ikfkBlendCtrl}.rz", lock=True, channelBox=False, k=False)

        mc.setAttr(f"{ikfkBlendCtrl}.v", lock=True, channelBox=False, k=False)


        endOrientConstaint = mc.orientConstraint(ikEndCtrl, self.endJnt)[0]

        mc.expression(s=f"{ikHandleName}.ikBlend={ikfkBlendAttr};")
        mc.expression(s=f"{ikEndCtrlGrp}.v={ikfkBlendAttr};")
        mc.expression(s=f"{ikMidCtrlGrp}.v={ikfkBlendAttr};")

        # finish the rest of the rig:
        # 1, control the fk visbilty with expression, you only need one line to do this
        mc.expression(s=f"{rootCtrlGrp}.v=1-{ikfkBlendAttr};") # Shows Fk controls at Zero and Hides them at 1
        # 2, control the ikfk blend for the wrist rotation with expression, should be 2 lines, each controls one of the weight on the orient constraint
        # As the blend increases, Fk influnces decreases, IK influence increases
        mc.expression(s=f"{endOrientConstaint}.{endCtrl}W0=1-{ikfkBlendAttr};") # Decreases Fk's wrist influence as as the blend increases, sets Ik weight equal to the ikfk_blend
        mc.expression(s=f"{endOrientConstaint}.{ikEndCtrl}W1={ikfkBlendAttr};") # Decreases Ik's wrist influence as as the blend increases 
        # 3, group everything into a group with the name self.nameBase+"_rig.grp"
        # Apply thickness and color to every controller
        for ctrl in [rootCtrl, midCtrl, endCtrl, ikEndCtrl, ikMidCtrl, ikfkBlendCtrl]:
            SetControllerThickness(ctrl, self.controllerThickness)
            SetControllerColor(ctrl, self.controllerColor)

        mc.group(
            self.rootJnt,
            rootCtrlGrp,
            ikEndCtrlGrp,
            ikMidCtrlGrp,
            ikfkBlendCtrlGrp,
            n=self.nameBase + "_rig_grp"

        )

        # print(endOrientConstaint)


class LimbRiggerWidget(QMayaWidget):
    def __init__(self): # Defines the LimbRiggerWidget constructor
        super().__init__() # Calls the parent class initializer to perform its window setup
        self.setWindowTitle("Limb Rigger") #Sets the window titled displayed to "Limb Rigger"

        self.rigger = LimbRigger() # UI class holds an instance of the LimbRigger class so it can talk to that instance

        masterLayout = QVBoxLayout() # making a vertical layout (Layout must exists first before you can put in UI elements)
        self.setLayout(masterLayout) # Sets the layout as the masterLayout with a vertical layout

        masterLayout.addWidget(QLabel("Please Select the root, middle, and end joint of the limb:")) # Adds widget to Master Layout, QLabel is text or image(Default expectation is Text) that will be displayed in the box layout

        jntInfoLayout = QHBoxLayout() # Tells layout to have a horizontal layout, by first making the layout and make it be the Layout.
        masterLayout.addLayout(jntInfoLayout) # Adds jntInfoLayout to masterLayout, without this, jntinfolayout will not appear in your masterlayout
        jntInfoLayout.addWidget(QLabel("Joints:")) # Adds widget to jntInfoLayout, Adds QLabel titled "Joints: " within  that box layout format
        self.jntSelectionLineEdit = QLineEdit() # Creates editable line Next to "Joints: "
        self.jntSelectionLineEdit.setReadOnly(True) # Making jntSelectionLineEdit a greyed out, non-editable box. Meant to display based on user selection rather than directly edited
        jntInfoLayout.addWidget(self.jntSelectionLineEdit) # Adds jntSelectionLineEdit to jntInfoLayout
        collectJntNameBtn = QPushButton("<<<") # Makes a UI Button element with the name "<<<"
        collectJntNameBtn.clicked.connect(self.CollectJntNameBtnClicked) # Connect's button clicked signal to the CollectJntNameBtnClicked function
        jntInfoLayout.addWidget(collectJntNameBtn) # Adds collectJntNameBtn widget to jntInfoLayout

        rigInfoLayout = QHBoxLayout() # Creates Horizontal layout titled "rigInfoLayout"
        masterLayout.addLayout(rigInfoLayout) # Adds rigInfoLayout to masterLayout
        rigInfoLayout.addWidget(QLabel("name base: ")) ## Adds widget to rigInfoLayout, Adds QLabel titled "name base: " within  that box layout format
        self.nameBaseLineEdit = QLineEdit() #Creates editable line next to "name base: "
        self.nameBaseLineEdit.setValidator(QRegularExpressionValidator("[a-zA-Z_]+[0-9]*"))
        rigInfoLayout.addWidget(self.nameBaseLineEdit) # Adds nameBaseLineEdit widget to the rigInfoLayout

        ctrlSizeLayout = QHBoxLayout() # Horizontal layout for the controller size setting
        masterLayout.addLayout(ctrlSizeLayout)
        ctrlSizeLayout.addWidget(QLabel("controller size: "))
        self.ctrlSizeSpinBox = QDoubleSpinBox() # Number field with up/down arrows for the controller size
        self.ctrlSizeSpinBox.setRange(0.1, 1000)
        self.ctrlSizeSpinBox.setSingleStep(1)
        self.ctrlSizeSpinBox.setValue(self.rigger.controllerSize)
        self.ctrlSizeSpinBox.valueChanged.connect(self.CtrlSizeValueChanged)
        ctrlSizeLayout.addWidget(self.ctrlSizeSpinBox)

        ctrlThicknessLayout = QHBoxLayout() # Horizontal layout for the thickness slider and its value text
        masterLayout.addLayout(ctrlThicknessLayout)
        ctrlThicknessLayout.addWidget(QLabel("controller thickness: "))
        self.ctrlThicknessSlider = QSlider(Qt.Orientation.Horizontal)
        self.ctrlThicknessSlider.setRange(1, 10)
        self.ctrlThicknessSlider.setValue(self.rigger.controllerThickness)
        self.ctrlThicknessSlider.valueChanged.connect(self.CtrlThicknessValueChanged)
        ctrlThicknessLayout.addWidget(self.ctrlThicknessSlider)
        self.ctrlThicknessLabel = QLabel(str(self.rigger.controllerThickness)) # Text that displays the current slider value
        ctrlThicknessLayout.addWidget(self.ctrlThicknessLabel)

        ctrlColorLayout = QHBoxLayout() # Horizontal layout for the color dropdown and custom color picker
        masterLayout.addLayout(ctrlColorLayout)
        ctrlColorLayout.addWidget(QLabel("controller color: "))
        self.ctrlColorComboBox = QComboBox()
        for colorName, rgb in CONTROLLER_COLOR_PRESETS:
            self.ctrlColorComboBox.addItem(self.MakeColorIcon(rgb), colorName, rgb)
        self.ctrlColorComboBox.addItem(CUSTOM_COLOR_LABEL)
        self.ctrlColorComboBox.activated.connect(self.CtrlColorPresetActivated)
        ctrlColorLayout.addWidget(self.ctrlColorComboBox)
        self.ctrlColorSwatch = QLabel() # Shows the color that will be applied
        self.ctrlColorSwatch.setFixedSize(24, 24)
        ctrlColorLayout.addWidget(self.ctrlColorSwatch)
        self.UpdateColorSwatch()

        rigBtn = QPushButton("Rig Limb") # Makes a UI Button element with the name "Rig Limb: "
        rigBtn.clicked.connect(self.RigBtnClicked)
        masterLayout.addWidget(rigBtn) # Adds rigBtn to masterLayout and after the rigInfoLayout, making the button vetrical based on the masterLayout
        
    def CtrlSizeValueChanged(self, newValue): # Keeps the rigger's controller size in sync with the spin box
        self.rigger.controllerSize = newValue

    def CtrlThicknessValueChanged(self, newValue): # Keeps the rigger's thickness and the value text in sync with the slider
        self.rigger.controllerThickness = newValue
        self.ctrlThicknessLabel.setText(str(newValue))

    def CtrlColorPresetActivated(self, index): # Applies the picked preset, or opens the color editor for "Custom..."
        if self.ctrlColorComboBox.itemText(index) == CUSTOM_COLOR_LABEL:
            r, g, b = self.rigger.controllerColor
            pickedColor = QColorDialog.getColor(QColor.fromRgbF(r, g, b), self, "Pick Controller Color")
            if pickedColor.isValid():
                self.rigger.controllerColor = (pickedColor.redF(), pickedColor.greenF(), pickedColor.blueF())
                self.ctrlColorComboBox.setItemIcon(index, self.MakeColorIcon(self.rigger.controllerColor))
        else:
            self.rigger.controllerColor = self.ctrlColorComboBox.itemData(index)
        self.UpdateColorSwatch()

    def MakeColorIcon(self, rgb): # Small solid-color square used in the dropdown
        pixmap = QPixmap(16, 16)
        pixmap.fill(QColor.fromRgbF(rgb[0], rgb[1], rgb[2]))
        return QIcon(pixmap)

    def UpdateColorSwatch(self):
        r, g, b = self.rigger.controllerColor
        self.ctrlColorSwatch.setStyleSheet(f"background-color: {QColor.fromRgbF(r, g, b).name()}; border: 1px solid black;")

    def RigBtnClicked(self):
        try: 
            # self.rigger.nameBase = self.nameBaseLineEdit # First Try
            self.rigger.nameBase = self.nameBaseLineEdit.text() # self.nameBaseLineEdit will reference your widget and reetrieve it as a string, self.rigger.nameBase assigns that string to your namebase attribute of limbrigger
            self.rigger.RigLimb()
            
        except LimbRiggerException as e:
            QMessageBox.critical(self,"Failed to rig the limb", f"{e} ")

    def CollectJntNameBtnClicked(self): # Defines the method responsible for collecting the joint names when the  collect button is clicked
        try:
            self.rigger.CollectSelectionAsJnt() # Ask Rigger to call the CollectJntNameBtnClicked function 
            self.jntSelectionLineEdit.setText(f"{self.rigger.rootJnt},{self.rigger.midJnt},{self.rigger.endJnt}")
        except LimbRiggerException as e: # Catches the LimbRiggerException as the variable e
            QMessageBox.critical(self, "Failed to collection Joints", f"{e}") # Displays critical error dialog window(in front) with the text "Failed to collection Joints"

    def GetWidgetHash(self): # Defines the method that reutrns the unique string identifier
        return "5ef2ae6d207300419a3d9ae3d5011f8b804422f1a9691c6bf9ff63d6a26b3c08" # Returns the unique string indentifier

LimbRiggerWidget().show() # Instantiate the tool window to display it
