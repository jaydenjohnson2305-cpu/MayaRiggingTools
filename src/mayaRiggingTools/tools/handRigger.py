#Send To Maya: alt-shift-m
#This will be a new rigger for hands 
import mayaRiggingTools.core.mayaWidget # Imports mayaWidget module from the mayaRiggingTools
import mayaRiggingTools.core.mayaWidget # Imports mayaWidget module from the mayaRiggingTools
import mayaRiggingTools.core.mayaUtlities # Imports mayaUtilities module

import importlib # Imports Python Library module
importlib.reload(mayaRiggingTools.core.mayaWidget) # Re-executes/Re-Loads the imported mayaWidget module
importlib.reload(mayaRiggingTools.core.mayaUtlities) # Re-executes/Re-Loads the imported mayaUtilities module

import maya.cmds as mc # Imports Maya command module

from mayaRiggingTools.core.mayaUtlities import CreateDrivenFKControllerForJnt, CreatePlus
from mayaRiggingTools.core.mayaWidget import QMayaWidget
from PySide6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
                               QDoubleSpinBox, QComboBox, QCheckBox)
from PySide6.QtGui import QRegularExpressionValidator

# Finger name -> keywords searched for (case-insensitive) in the finger's joint names
FINGER_KEYWORDS = {
    "thumb": ["thumb"],
    "index": ["index", "pointer"],
    "middle": ["middle"],
    "ring": ["ring"],
    "pinky": ["pinky", "pinkie", "little"],
}

# How far each finger rotates (in units of spreadDegreesPerUnit) when "spread" is 10. Middle stays put.
SPREAD_FACTORS = {"thumb": -1.0, "index": -1.0, "middle": 0.0, "ring": 1.0, "pinky": 2.0}

# Thumb curls less than the other fingers with the global "curl" attribute
CURL_FACTORS = {"thumb": 0.5}

# Predefined poses. Each finger: (curl 0-1 where 1 = fully closed, spread in degrees).
# Fingers missing from a pose stay open. Order matters: it is the order of the "pose" enum (after "none").
POSES = {
    "fist":     {"thumb": (0.6, 0), "index": (1, 0), "middle": (1, 0), "ring": (1, 0), "pinky": (1, 0)},
    "victory":  {"thumb": (0.8, 0), "index": (0, -10), "middle": (0, 10), "ring": (1, 0), "pinky": (1, 0)},
    "theBird":  {"thumb": (0.8, 0), "index": (1, 0), "ring": (1, 0), "pinky": (1, 0)},
    "point":    {"thumb": (0.8, 0), "middle": (1, 0), "ring": (1, 0), "pinky": (1, 0)},
    "rock":     {"thumb": (0.8, 0), "middle": (1, 0), "ring": (1, 0)},
    "thumbsUp": {"index": (1, 0), "middle": (1, 0), "ring": (1, 0), "pinky": (1, 0)},
    "relaxed":  {"thumb": (0.1, 0), "index": (0.15, 0), "middle": (0.2, 0), "ring": (0.25, 0), "pinky": (0.3, 0)},
}

FULL_CURL_DEGREES = 90.0 # Degrees per joint when a pose curl is 1, or bend/curl is 10
SPREAD_DEGREES_PER_UNIT = 2.0 # Degrees per spread unit (spread 10 * factor 1 = 20 degrees)


class HandRiggerException(Exception):
    pass


class Finger:
    # Stores one finger chain under the wrist
    def __init__(self, name, joints):
        self.name = name # "thumb", "index", ... or "finger<N>" when it could not be identified
        self.joints = joints # Joint chain from the wrist outwards, including the tip joint
        self.ctrls = [] # FK controller per joint (all joints except the tip)
        self.drvGrps = [] # "_drv" group per controller, driven by the hand control
        self.isIdentified = name in FINGER_KEYWORDS

    def GetControlledJoints(self):
        # The tip joint has nothing to rotate, so it gets no controller (unless it's the only joint)
        return self.joints[:-1] if len(self.joints) > 1 else self.joints

    def GetBendingDrvGrps(self):
        # Metacarpal joints sit inside the palm and should not curl with the finger
        return [drv for drv, jnt in zip(self.drvGrps, self.GetControlledJoints())
                if "meta" not in jnt.lower() and "carpal" not in jnt.lower()]


class HandRigger:
    def __init__(self):
        self.nameBase = None
        self.wristJnt = None
        self.controllerSize = 2 # Finger controls are much smaller than limb controls
        self.bendAxis = "z" # Rotation axis that curls the fingers (depends on the skeleton's joint orient)
        self.spreadAxis = "y" # Rotation axis that spreads the fingers
        self.invertBend = False # Flip when positive bend opens the hand instead of closing it

    def CollectSelectionAsWrist(self):
        selection = mc.ls(sl=True)
        if not selection or len(selection) != 1 or mc.objectType(selection[0]) != "joint":
            raise HandRiggerException(f"{selection} is the wrong selection, please select only the wrist joint")

        if not mc.listRelatives(selection[0], c=True, type="joint"):
            raise HandRiggerException(f"{selection[0]} has no finger joints under it")

        self.wristJnt = selection[0]

    def CollectFingers(self):
        fingers = []
        unknownCount = 0
        for fingerRoot in mc.listRelatives(self.wristJnt, c=True, type="joint"):
            joints = [fingerRoot]
            children = mc.listRelatives(fingerRoot, c=True, type="joint")
            while children:
                if len(children) > 1:
                    print(f"Warning: {joints[-1]} has more than one child joint, following {children[0]}")
                joints.append(children[0])
                children = mc.listRelatives(children[0], c=True, type="joint")

            name = self.IdentifyFinger(joints)
            if name is None or name in [finger.name for finger in fingers]:
                unknownCount += 1
                name = f"finger{unknownCount}"
            fingers.append(Finger(name, joints))

        unknownFingers = [finger.joints[0] for finger in fingers if not finger.isIdentified]
        if unknownFingers:
            print(f"Warning: could not tell which finger these are from their names, so spread and poses skip them: {unknownFingers}")

        return fingers

    def IdentifyFinger(self, joints):
        chainNames = " ".join(joints).lower()
        for fingerName, keywords in FINGER_KEYWORDS.items():
            if any(keyword in chainNames for keyword in keywords):
                return fingerName
        return None

    def RigHand(self):
        if not self.wristJnt:
            raise HandRiggerException("Please collect the wrist joint first")
        if not self.nameBase:
            raise HandRiggerException("Please enter a name base")

        mc.undoInfo(openChunk=True) # Lets the whole rig be undone with one ctrl+z
        try:
            self.BuildRig()
        finally:
            mc.undoInfo(closeChunk=True)

    def BuildRig(self):
        fingers = self.CollectFingers()

        # FK controllers for every finger, each joint's group parented under the previous controller
        fingerRootGrps = []
        for finger in fingers:
            previousCtrl = None
            for jnt in finger.GetControlledJoints():
                ctrl, drv, grp = CreateDrivenFKControllerForJnt(jnt, self.controllerSize)
                if previousCtrl:
                    mc.parent(grp, previousCtrl)
                else:
                    fingerRootGrps.append(grp)
                finger.ctrls.append(ctrl)
                finger.drvGrps.append(drv)
                previousCtrl = ctrl

        # All finger controls follow the wrist (works with the Limb Rigger's IK/FK wrist)
        fingersGrp = mc.group(fingerRootGrps, n=f"{self.nameBase}_fingers_ctrl_grp")
        mc.parentConstraint(self.wristJnt, fingersGrp, mo=True)

        handCtrl, handCtrlGrp = self.CreateHandControl(fingers)
        mc.parentConstraint(self.wristJnt, handCtrlGrp, mo=True)

        for finger in fingers:
            self.DriveFinger(finger, handCtrl)

        mc.group(fingersGrp, handCtrlGrp, n=f"{self.nameBase}_hand_rig_grp")
        mc.select(handCtrl)

    def CreateHandControl(self, fingers):
        handCtrl = CreatePlus(f"{self.nameBase}_hand_ctrl", self.controllerSize / 2.0)
        handCtrlGrp = mc.group(handCtrl, n=f"{handCtrl}_grp")
        mc.matchTransform(handCtrlGrp, self.wristJnt, position=True)
        mc.move(0, self.controllerSize * 4, 0, handCtrlGrp, relative=True, worldSpace=True) # Float above the wrist

        # The hand control is only a container for attributes, so hide its transform channels
        for attr in ["tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"]:
            mc.setAttr(f"{handCtrl}.{attr}", lock=True, channelBox=False, k=False)

        for finger in fingers:
            mc.addAttr(handCtrl, ln=f"{finger.name}Bend", at="double", min=-10, max=10, dv=0, k=True)
        mc.addAttr(handCtrl, ln="spread", at="double", min=-10, max=10, dv=0, k=True)
        mc.addAttr(handCtrl, ln="curl", at="double", min=-10, max=10, dv=0, k=True)
        mc.addAttr(handCtrl, ln="pose", at="enum", en=":".join(["none"] + list(POSES.keys())), k=True)
        mc.addAttr(handCtrl, ln="poseBlend", at="double", min=0, max=1, dv=1, k=True)

        return handCtrl, handCtrlGrp

    def BuildPoseTerm(self, handCtrl, fingerName, valueIndex, scale):
        # Builds a nested MEL conditional that picks this finger's value for the active pose, e.g.
        # (hand.pose==1 ? 90 : (hand.pose==2 ? 0 : 0))
        term = "0"
        for poseIndex, poseName in reversed(list(enumerate(POSES.keys(), start=1))):
            value = POSES[poseName].get(fingerName, (0, 0))[valueIndex] * scale
            if value != 0:
                term = f"({handCtrl}.pose=={poseIndex} ? {value} : {term})"
        return term

    def DriveFinger(self, finger, handCtrl):
        bendSign = -1 if self.invertBend else 1
        curlFactor = CURL_FACTORS.get(finger.name, 1.0)
        degreesPerUnit = FULL_CURL_DEGREES / 10.0

        bendTerm = f"{handCtrl}.{finger.name}Bend * {degreesPerUnit}"
        curlTerm = f"{handCtrl}.curl * {degreesPerUnit * curlFactor}"
        lines = []

        bendingDrvGrps = finger.GetBendingDrvGrps()
        poseCurlTerm = self.BuildPoseTerm(handCtrl, finger.name, 0, FULL_CURL_DEGREES) if finger.isIdentified else "0"
        for drv in bendingDrvGrps:
            lines.append(f"{drv}.r{self.bendAxis} = {bendSign} * ({bendTerm} + {curlTerm} + {handCtrl}.poseBlend * {poseCurlTerm});")

        # Spread only rotates the first joint that bends (the knuckle)
        if finger.isIdentified and bendingDrvGrps:
            spreadFactor = SPREAD_FACTORS[finger.name]
            poseSpreadTerm = self.BuildPoseTerm(handCtrl, finger.name, 1, 1)
            lines.append(f"{bendingDrvGrps[0]}.r{self.spreadAxis} = "
                         f"{handCtrl}.spread * {SPREAD_DEGREES_PER_UNIT * spreadFactor} + {handCtrl}.poseBlend * {poseSpreadTerm};")

        if lines:
            mc.expression(s="\n".join(lines), n=f"{self.nameBase}_{finger.name}_drive_expr")


class HandRiggerWidget(QMayaWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hand Rigger")

        self.rigger = HandRigger()

        masterLayout = QVBoxLayout()
        self.setLayout(masterLayout)

        masterLayout.addWidget(QLabel("Please select the wrist joint of the hand:"))

        wristLayout = QHBoxLayout()
        masterLayout.addLayout(wristLayout)
        wristLayout.addWidget(QLabel("Wrist:"))
        self.wristLineEdit = QLineEdit()
        self.wristLineEdit.setReadOnly(True)
        wristLayout.addWidget(self.wristLineEdit)
        collectWristBtn = QPushButton("<<<")
        collectWristBtn.clicked.connect(self.CollectWristBtnClicked)
        wristLayout.addWidget(collectWristBtn)

        nameBaseLayout = QHBoxLayout()
        masterLayout.addLayout(nameBaseLayout)
        nameBaseLayout.addWidget(QLabel("name base: "))
        self.nameBaseLineEdit = QLineEdit()
        self.nameBaseLineEdit.setValidator(QRegularExpressionValidator("[a-zA-Z_]+[0-9]*"))
        nameBaseLayout.addWidget(self.nameBaseLineEdit)

        ctrlSizeLayout = QHBoxLayout()
        masterLayout.addLayout(ctrlSizeLayout)
        ctrlSizeLayout.addWidget(QLabel("controller size: "))
        self.ctrlSizeSpinBox = QDoubleSpinBox()
        self.ctrlSizeSpinBox.setRange(0.1, 100)
        self.ctrlSizeSpinBox.setSingleStep(0.5)
        self.ctrlSizeSpinBox.setValue(self.rigger.controllerSize)
        ctrlSizeLayout.addWidget(self.ctrlSizeSpinBox)

        # Which rotation axes bend/spread depends on how the skeleton's joints are oriented
        axisLayout = QHBoxLayout()
        masterLayout.addLayout(axisLayout)
        axisLayout.addWidget(QLabel("bend axis: "))
        self.bendAxisComboBox = QComboBox()
        self.bendAxisComboBox.addItems(["x", "y", "z"])
        self.bendAxisComboBox.setCurrentText(self.rigger.bendAxis)
        axisLayout.addWidget(self.bendAxisComboBox)
        axisLayout.addWidget(QLabel("spread axis: "))
        self.spreadAxisComboBox = QComboBox()
        self.spreadAxisComboBox.addItems(["x", "y", "z"])
        self.spreadAxisComboBox.setCurrentText(self.rigger.spreadAxis)
        axisLayout.addWidget(self.spreadAxisComboBox)
        self.invertBendCheckBox = QCheckBox("invert bend")
        axisLayout.addWidget(self.invertBendCheckBox)

        rigBtn = QPushButton("Rig Hand")
        rigBtn.clicked.connect(self.RigBtnClicked)
        masterLayout.addWidget(rigBtn)

    def CollectWristBtnClicked(self):
        try:
            self.rigger.CollectSelectionAsWrist()
            self.wristLineEdit.setText(self.rigger.wristJnt)
        except HandRiggerException as e:
            QMessageBox.critical(self, "Failed to collect the wrist joint", f"{e}")

    def RigBtnClicked(self):
        self.rigger.nameBase = self.nameBaseLineEdit.text()
        self.rigger.controllerSize = self.ctrlSizeSpinBox.value()
        self.rigger.bendAxis = self.bendAxisComboBox.currentText()
        self.rigger.spreadAxis = self.spreadAxisComboBox.currentText()
        self.rigger.invertBend = self.invertBendCheckBox.isChecked()
        try:
            self.rigger.RigHand()
        except HandRiggerException as e:
            QMessageBox.critical(self, "Failed to rig the hand", f"{e}")

    def GetWidgetHash(self):
        return "a3f9c1e27b4d4e8f9a6b2c5d7e1f3a9b8c4d6e2f1a7b9c3d5e8f2a4b6c1d3e5f"


HandRiggerWidget().show()
