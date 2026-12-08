#Send To Maya: alt-shift-m
# Car Rigger
#   Phase 1 (core rig): master control, body suspension, wheel spin and auto roll, locator-driven steering.
#   Phase 2 (optional parts): interior steering wheel, side mirror controls, brake controls, Lights On toggle.
#
# ASSUMED CAR ORIENTATION (prepare the model like this before building):
#   * Y is up and the car's nose points down +Z. That makes +X the car's left side.
#   * The car sits on the ground plane at its starting position. It can be anywhere in X/Z.
#   * Wheels spin around X, steer around Y. Body pitch = rotateX, body lean = rotateZ.
#
# PIVOT PREP:
#   * Each wheel's pivot must sit at the center of its hub (Modify > Center Pivot usually does this).
#     The wheel joint, steer group and spin group are all placed on that pivot.
#   * The body's pivot does not matter: the body joint is placed at the center of the body's bounding box.
#   * Phase 2 parts must NOT be inside the body or wheel groups in the Outliner (the rig moves them itself).
#   * Interior steering wheel: no pivot prep needed. The rig measures the wheel's spin axis (the steering column,
#     however much it is tilted) and the center of its rim from the mesh itself. Load only the wheel, not the column.
#   * Side mirrors: pivot on the hinge where the mirror meets the door (press D or Insert to move the pivot).
#   * Lights: any lights, glow meshes or groups. The rig only connects their visibility to Lights On, it does not
#     move them, so keep them inside the body group (or parent them there) if they should drive with the car.
import mayaRiggingTools.core.mayaWidget # Imports mayaWidget module from the mayaRiggingTools
import mayaRiggingTools.core.mayaUtlities # Imports mayaUtilities module

import importlib # Imports Python Library module
importlib.reload(mayaRiggingTools.core.mayaWidget) # Re-Loads mayaWidget so edits are picked up without restarting Maya
importlib.reload(mayaRiggingTools.core.mayaUtlities) # Re-Loads mayaUtilities so edits are picked up without restarting Maya

import math
import re
import numpy as np # Ships with Maya. Used to measure the steering wheel's spin axis
import maya.cmds as mc # Imports Maya command module
import maya.mel as mel

from mayaRiggingTools.core.mayaUtlities import SetControllerColor, SetControllerThickness
from mayaRiggingTools.core.mayaWidget import QMayaWidget
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
                               QSpinBox, QDoubleSpinBox, QCheckBox, QGroupBox)
from PySide6.QtGui import QRegularExpressionValidator

DEFAULT_WHEEL_LABELS = ["Front Left", "Front Right", "Rear Left", "Rear Right"] # Labels for the first four rows
MAX_WHEELS = 12

CONTROLLER_THICKNESS = 2
MASTER_COLOR = (1.0, 1.0, 0.0) # yellow
BODY_COLOR = (0.0, 0.6, 1.0)   # blue
WHEEL_COLOR = (1.0, 0.4, 0.0)  # orange
STEER_COLOR = (0.0, 1.0, 0.3)  # green
MIRROR_COLOR = (0.7, 0.3, 1.0) # purple

DEFAULT_STEERING_WHEEL_MULTIPLIER = 8 # The interior steering wheel turns 8x farther than the road wheels


class CarRiggerException(Exception):
    pass


class WheelInfo:
    # Stores everything the rigger needs to know about one wheel row in the UI
    def __init__(self, label, geo, steers):
        self.label = label   # Readable label, e.g. "Front Left"
        self.geo = geo       # Wheel mesh or group
        self.steers = steers # True if this wheel turns with the steering locator
        self.hubPos = None   # World position of the wheel's pivot (filled in by validation)
        self.radius = None   # Half the wheel's height (filled in by validation)
        self.boundingBox = None

    def GetNamePart(self):
        # "Front Left" -> "FrontLeft", so the label can be used inside Maya node names
        return "".join(word[0].upper() + word[1:] for word in re.findall(r"[A-Za-z0-9]+", self.label))


def GetTransform(selected):
    # If a shape (mesh shape, light shape...) is selected, returns its transform instead
    if mc.objectType(selected) != "transform":
        parent = mc.listRelatives(selected, p=True)
        if not parent or mc.objectType(parent[0]) != "transform":
            raise CarRiggerException(f"{selected} is not a mesh, light or group")
        selected = parent[0]
    return selected


def CollectSelectedGeo():
    # Returns the one selected mesh or group
    selection = mc.ls(sl=True)
    if len(selection) != 1:
        raise CarRiggerException(f"{selection} is the wrong selection, please select exactly one mesh or group")
    return GetTransform(selection[0])


def CollectSelectedObjects():
    # Returns every selected light, mesh or group (each one only once)
    selection = mc.ls(sl=True)
    if not selection:
        raise CarRiggerException("Nothing is selected, please select one or more lights, meshes or groups")
    objects = []
    for selected in selection:
        transform = GetTransform(selected)
        if transform not in objects:
            objects.append(transform)
    return objects


def LockAndHide(node, attrs):
    # Locks the attributes and removes them from the Channel Box so animators can't touch them
    for attr in attrs:
        mc.setAttr(f"{node}.{attr}", lock=True, keyable=False, channelBox=False)


def CreateOffsetGroup(ctrl, position, parent):
    # Puts the controller in a "<ctrl>_grp" group, moves the group to the position and parents it.
    # The controller keeps zero transforms, so the animator can always zero it out to get back to the start.
    grp = mc.group(ctrl, n=f"{ctrl}_grp")
    mc.parent(grp, parent)
    mc.xform(grp, ws=True, t=position)
    return grp


def CreateJoint(name, position, parent):
    mc.select(clear=True) # Otherwise mc.joint makes the new joint a child of whatever is selected
    jnt = mc.joint(n=name, p=position)
    mc.parent(jnt, parent)
    return jnt


def StyleController(ctrl, color):
    SetControllerThickness(ctrl, CONTROLLER_THICKNESS)
    SetControllerColor(ctrl, color)


class CarRigger:
    def __init__(self):
        self.prefix = None
        self.bodyGeo = None
        self.wheels = [] # list of WheelInfo
        self.controllerScale = 1.0 # Multiplies the automatic controller sizes

        # Phase 2 optional parts. Empty string = not supplied.
        self.steeringWheelGeo = ""
        self.steeringWheelCenter = None # Center of the steering wheel's rim (measured by MeasureSteeringWheel)
        self.steeringWheelAxis = None   # Direction of the steering column, pointing forward (measured)
        self.leftMirrorGeo = ""
        self.rightMirrorGeo = ""
        self.lightObjects = [] # Lights / glow meshes / groups shown and hidden by Lights On. Empty = no toggle

    # ---------------------------------------------------------------- validation
    def CheckGeo(self, geo, owner, assignedGeo):
        # Checks that geo still exists and isn't already used by another input, then returns its full path.
        # assignedGeo maps the full path of every geometry checked so far -> what it is assigned to.
        if not mc.objExists(geo):
            raise CarRiggerException(f"{geo} ({owner}) no longer exists in the scene")
        fullPath = mc.ls(geo, long=True)[0] # Full path, so two objects with the same short name can't be confused

        for otherGeo, otherOwner in assignedGeo.items():
            if fullPath == otherGeo:
                raise CarRiggerException(f"{fullPath} is assigned to both {otherOwner} and {owner}")
            # A part inside another part's group would be moved twice by the rig
            if fullPath.startswith(otherGeo + "|") or otherGeo.startswith(fullPath + "|"):
                raise CarRiggerException(f"{owner} and {otherOwner} are inside each other's hierarchy. "
                                         "Move one of them out of the other's group in the Outliner first")
        assignedGeo[fullPath] = owner
        return fullPath

    def ValidateInputs(self):
        if not self.prefix:
            raise CarRiggerException("Please enter a car name / rig prefix")
        if mc.objExists(f"{self.prefix}_rig_grp"):
            raise CarRiggerException(f"{self.prefix}_rig_grp already exists, please use a different prefix")

        if not self.bodyGeo:
            raise CarRiggerException("Please load the car body mesh or group")
        if not self.wheels:
            raise CarRiggerException("Please add at least one wheel")

        assignedGeo = {} # full path -> what it is assigned to
        self.bodyGeo = self.CheckGeo(self.bodyGeo, "the body", assignedGeo)
        usedNameParts = set()
        for rowNumber, wheel in enumerate(self.wheels, start=1):
            rowName = f"wheel row {rowNumber}"
            namePart = wheel.GetNamePart()
            if not namePart:
                raise CarRiggerException(f"{rowName} needs a label, such as Front Left")
            if namePart in usedNameParts:
                raise CarRiggerException(f"The label '{wheel.label}' is used by more than one wheel")
            usedNameParts.add(namePart)

            if not wheel.geo:
                raise CarRiggerException(f"{rowName} ({wheel.label}) has no wheel geometry loaded")
            wheel.geo = self.CheckGeo(wheel.geo, f"wheel '{wheel.label}'", assignedGeo)

            self.MeasureWheel(wheel)

        if not any(wheel.steers for wheel in self.wheels):
            if self.steeringWheelGeo:
                raise CarRiggerException("The interior steering wheel needs at least one road wheel marked as steers")
            print("Warning: no wheel is marked as steering, so the steering locator will not be created")

        # Phase 2 optional parts
        if self.steeringWheelGeo:
            self.steeringWheelGeo = self.CheckGeo(self.steeringWheelGeo, "the steering wheel", assignedGeo)
            self.MeasureSteeringWheel()
        if self.leftMirrorGeo:
            self.leftMirrorGeo = self.CheckGeo(self.leftMirrorGeo, "the left mirror", assignedGeo)
        if self.rightMirrorGeo:
            self.rightMirrorGeo = self.CheckGeo(self.rightMirrorGeo, "the right mirror", assignedGeo)

        self.ValidateLights(assignedGeo)

    def MeasureSteeringWheel(self):
        # A steering wheel is a flat ring. Its spin axis (the column) is the direction in which its vertices
        # spread out the LEAST, and the center of the rim is halfway between its edges inside the ring's plane.
        # numpy's eigh() on the vertices' covariance gives those directions, sorted from least to most spread.
        shapes = mc.listRelatives(self.steeringWheelGeo, ad=True, type="mesh", f=True, ni=True) or []
        if not shapes:
            raise CarRiggerException(f"The steering wheel {self.steeringWheelGeo} has no mesh in it")
        points = []
        for shape in shapes:
            points += mc.xform(f"{shape}.vtx[*]", q=True, ws=True, t=True) # [x, y, z, x, y, z, ...]
        points = np.array(points).reshape(-1, 3)

        average = points.mean(axis=0)
        spreads, directions = np.linalg.eigh(np.cov((points - average).T)) # Columns of directions = axes
        axis, inPlane1, inPlane2 = directions[:, 0], directions[:, 1], directions[:, 2]

        # If the thinnest direction isn't clearly thinner than the ring's width, this isn't a flat wheel
        if spreads[0] > spreads[1] * 0.6:
            raise CarRiggerException(f"{self.steeringWheelGeo} does not look like a flat steering wheel. "
                                     "Load only the wheel, without the steering column or dashboard")
        if axis[2] < 0:
            axis = -axis # Point the axis forward, from the driver toward the dashboard (+Z)
        if axis[2] < 0.5:
            raise CarRiggerException(f"The steering wheel {self.steeringWheelGeo} does not face the driver. "
                                     "Make sure the car faces +Z with Y up")

        # Rim center: the middle of the wheel's extents along the two in-plane directions
        offset1 = (points - average) @ inPlane1
        offset2 = (points - average) @ inPlane2
        center = (average + inPlane1 * (offset1.max() + offset1.min()) / 2
                          + inPlane2 * (offset2.max() + offset2.min()) / 2)

        self.steeringWheelAxis = [float(v) for v in axis]
        self.steeringWheelCenter = [float(v) for v in center]
        tilt = math.degrees(math.atan2(-axis[1], axis[2]))
        print(f"Steering wheel: center {[round(v, 3) for v in self.steeringWheelCenter]}, column tilted {tilt:.1f} degrees")

    def ValidateLights(self, assignedGeo):
        # Light objects may sit inside the body group (glow meshes usually do), so they are not checked
        # against the other inputs like CheckGeo does. Lights On only drives their visibility.
        lights = []
        for obj in self.lightObjects:
            if not mc.objExists(obj):
                raise CarRiggerException(f"The light object {obj} no longer exists in the scene")
            fullPath = mc.ls(obj, long=True)[0]
            if fullPath in lights:
                continue
            if fullPath in assignedGeo:
                raise CarRiggerException(f"{obj} is already assigned to {assignedGeo[fullPath]}, "
                                         "so Lights On would hide it. Load the light or glow mesh itself instead")
            # Lights On has to connect to the visibility, which can't happen if it is locked or already driven
            if mc.getAttr(f"{fullPath}.visibility", lock=True):
                raise CarRiggerException(f"The visibility of {obj} is locked. Unlock it in the Channel Box first")
            if mc.listConnections(f"{fullPath}.visibility", s=True, d=False):
                raise CarRiggerException(f"The visibility of {obj} is already keyed or connected. "
                                         "Delete its visibility keys or connection first")
            if not any(fullPath.startswith(geo + "|") for geo in assignedGeo):
                print(f"Warning: {obj} is not inside the body or another rigged part, so it will not move with the car")
            lights.append(fullPath)
        # Store UUIDs: a light inside the body group gets a new full path when the body is parented to its joint
        self.lightObjects = mc.ls(lights, uuid=True) if lights else []

    def MeasureWheel(self, wheel):
        wheel.hubPos = mc.xform(wheel.geo, q=True, ws=True, rp=True) # The mesh pivot is the hub
        bb = mc.exactWorldBoundingBox(wheel.geo) # [xmin, ymin, zmin, xmax, ymax, zmax]
        wheel.boundingBox = bb
        height = bb[4] - bb[1]
        length = bb[5] - bb[2]
        wheel.radius = height / 2.0

        if wheel.radius <= 0:
            raise CarRiggerException(f"Wheel '{wheel.label}' has no size, please load the wheel mesh")

        # Seen from the side, a wheel is round, so its height and front-to-back length should match.
        # If not, the car is probably not facing +Z.
        if length < height * 0.5 or length > height * 2.0:
            raise CarRiggerException(f"Wheel '{wheel.label}' does not look round from the side. "
                                     "Make sure the car faces +Z with Y up")

        # The pivot should be at the hub, which is the middle of the wheel when seen from the side
        centerY = (bb[1] + bb[4]) / 2.0
        centerZ = (bb[2] + bb[5]) / 2.0
        pivotOffset = math.hypot(wheel.hubPos[1] - centerY, wheel.hubPos[2] - centerZ)
        if pivotOffset > wheel.radius * 0.25:
            raise CarRiggerException(f"The pivot of wheel '{wheel.label}' ({wheel.geo}) is not at the hub. "
                                     "Select the wheel and use Modify > Center Pivot")

    # ---------------------------------------------------------------- build
    def BuildCarRig(self):
        self.ValidateInputs() # Check everything before any node is created

        mc.undoInfo(openChunk=True, chunkName="BuildCarRig") # The whole build is undone with one ctrl+z
        try:
            self.BuildRig()
        finally:
            mc.undoInfo(closeChunk=True)

    def BuildRig(self):
        p = self.prefix

        # Measure the car
        bodyBB = mc.exactWorldBoundingBox(self.bodyGeo)
        bodyCenter = [(bodyBB[i] + bodyBB[i + 3]) / 2.0 for i in range(3)]
        bodySize = [bodyBB[i + 3] - bodyBB[i] for i in range(3)]
        allBBs = [bodyBB] + [wheel.boundingBox for wheel in self.wheels]
        carFront = max(bb[5] for bb in allBBs)
        carLength = carFront - min(bb[2] for bb in allBBs)
        carWidth = max(bb[3] for bb in allBBs) - min(bb[0] for bb in allBBs)
        groundY = min(wheel.boundingBox[1] for wheel in self.wheels) # Bottom of the tires
        carSize = max(carLength, carWidth) * self.controllerScale

        # 1. Master control: on the ground under the middle of the body. Everything else lives under it.
        rigGrp = mc.group(empty=True, n=f"{p}_rig_grp")
        masterCtrl = self.CreateMasterCurve(f"{p}_master_ctrl", carSize * 0.6)
        masterPos = (bodyCenter[0], groundY, bodyCenter[2])
        CreateOffsetGroup(masterCtrl, masterPos, rigGrp)
        mc.addAttr(masterCtrl, ln="wheelSpin", nn="Wheel Spin", at="double", dv=0, k=True) # Degrees, added on top of the auto roll
        # 0 = rolling freely, 1 = every wheel holds its current angle (see BuildWheelSpinExpression)
        mc.addAttr(masterCtrl, ln="brakeAll", nn="Brake All", at="double", min=0, max=1, dv=0, k=True)
        LockAndHide(masterCtrl, ["sx", "sy", "sz", "v"])
        StyleController(masterCtrl, MASTER_COLOR)

        skeletonGrp = mc.group(empty=True, n=f"{p}_skeleton_grp", p=masterCtrl)
        wheelCtrlsGrp = mc.group(empty=True, n=f"{p}_wheel_ctrls_grp", p=masterCtrl)
        rootJnt = CreateJoint(f"{p}_root_jnt", masterPos, skeletonGrp)

        rollData = self.BuildWheelRollTracker(masterCtrl, rigGrp)

        # 2. Body suspension control: a flat four-arrow curve drawn above the roof.
        # Its pivot stays at the body center so the body tilts around the middle of the chassis.
        # Lift = translateY, pitch = rotateX, roll (lean) = rotateZ. Everything else is locked.
        roofHeight = bodyBB[4] - bodyCenter[1] # Distance from the body center up to the roof
        bodyCtrl = self.CreateFourArrowCurve(f"{p}_body_ctrl",
                                             size=max(bodySize[0], bodySize[2]) * 0.5 * self.controllerScale,
                                             height=roofHeight + bodySize[1] * 0.25) # A quarter body-height above the roof
        CreateOffsetGroup(bodyCtrl, bodyCenter, masterCtrl) # Follows the master, separate from the wheel controls
        LockAndHide(bodyCtrl, ["tx", "tz", "ry", "sx", "sy", "sz", "v"])
        StyleController(bodyCtrl, BODY_COLOR)

        bodyJnt = CreateJoint(f"{p}_body_jnt", bodyCenter, rootJnt)
        mc.parentConstraint(bodyCtrl, bodyJnt, mo=True)

        # Every (geometry, joint) pair is collected here and parented at the end of the build
        attachments = [(self.bodyGeo, bodyJnt)]

        # 3. Wheels. Hierarchy per wheel (outside the body control, so the wheels stay on the road):
        #   <wheel>_wheel_ctrl_grp > <wheel>_wheel_ctrl > [<wheel>_steer_grp >] <wheel>_spin_grp
        steerGrps = []
        for wheel in self.wheels:
            wheelName = f"{p}_{wheel.GetNamePart()}"

            wheelCtrl = mc.circle(n=f"{wheelName}_wheel_ctrl", r=wheel.radius * 1.25 * self.controllerScale,
                                  nr=(1, 0, 0), ch=False)[0]
            CreateOffsetGroup(wheelCtrl, wheel.hubPos, wheelCtrlsGrp)
            mc.addAttr(wheelCtrl, ln="spinOffset", nn="Spin Offset", at="double", dv=0, k=True) # Extra spin for this wheel only
            # Radius measured from the wheel's bounding box, in scene units. Editable in the Channel Box if it's off.
            mc.addAttr(wheelCtrl, ln="wheelRadius", nn="Wheel Radius", at="double", min=0.001, dv=wheel.radius)
            mc.setAttr(f"{wheelCtrl}.wheelRadius", channelBox=True)
            # 0 = rolling freely, 1 = this wheel holds its current angle (see BuildWheelSpinExpression)
            mc.addAttr(wheelCtrl, ln="brake", nn="Brake", at="double", min=0, max=1, dv=0, k=True)
            LockAndHide(wheelCtrl, ["rx", "ry", "rz", "sx", "sy", "sz", "v"]) # Translate is left free for bumps
            StyleController(wheelCtrl, WHEEL_COLOR)

            spinParent = wheelCtrl
            if wheel.steers:
                steerGrp = mc.group(empty=True, n=f"{wheelName}_steer_grp", p=wheelCtrl) # Sits at the hub
                steerGrps.append(steerGrp)
                spinParent = steerGrp # Spin under steer, so the wheel can roll while it is turned

            spinGrp = mc.group(empty=True, n=f"{wheelName}_spin_grp", p=spinParent)
            self.BuildWheelSpinExpression(wheel, spinGrp, wheelCtrl, masterCtrl, rollData)

            wheelJnt = CreateJoint(f"{wheelName}_wheel_jnt", wheel.hubPos, rootJnt)
            mc.parentConstraint(spinGrp, wheelJnt, mo=True)
            attachments.append((wheel.geo, wheelJnt))

        # 4. Locator-driven steering
        steerRef = steerLoc = None
        if steerGrps:
            steerWheels = [wheel for wheel in self.wheels if wheel.steers]
            locatorZ = carFront + carLength * 0.5 # Half a car length in front of the bumper
            steerRef, steerLoc = self.BuildSteering(steerWheels, steerGrps, masterCtrl, locatorZ, carSize)

        # 5. Phase 2 optional parts that ride on the body
        if self.steeringWheelGeo:
            attachments.append(self.BuildSteeringWheel(bodyCtrl, bodyJnt, steerRef, steerLoc))
        if self.leftMirrorGeo:
            attachments.append(self.BuildMirror("L", self.leftMirrorGeo, bodyCtrl, bodyJnt))
        if self.rightMirrorGeo:
            attachments.append(self.BuildMirror("R", self.rightMirrorGeo, bodyCtrl, bodyJnt))

        # Attach the geometry to the joints. mc.parent keeps the geometry where it is in world space.
        for geo, jnt in attachments:
            mc.parent(geo, jnt)

        # 6. Lights On toggle, only when lights were assigned
        if self.lightObjects:
            self.BuildLightsToggle(masterCtrl)

        mc.select(masterCtrl)
        print(f"Car rig built: {rigGrp}")

    def CreateMasterCurve(self, name, radius):
        # A flat circle with an arrow pointing forward (+Z), both as shapes of one transform
        masterCtrl = mc.circle(n=name, r=radius, nr=(0, 1, 0), ch=False)[0]
        half = radius * 0.2
        arrow = mc.curve(d=1, p=[(-half, 0, radius * 1.05), (0, 0, radius * 1.35), (half, 0, radius * 1.05)])
        arrowShape = mc.listRelatives(arrow, s=True)[0]
        arrowShape = mc.parent(arrowShape, masterCtrl, r=True, s=True)[0] # Move the arrow shape onto the circle's transform
        mc.rename(arrowShape, f"{name}ArrowShape")
        mc.delete(arrow) # The arrow's empty transform
        return masterCtrl

    def CreateFourArrowCurve(self, name, size, height):
        # One flat NURBS curve: a plus sign with an arrow head on each arm (forward, backward, left, right).
        # The outline is drawn in a -1..1 square on the XZ plane, scaled by size and lifted by height.
        # The transform's pivot stays at 0, so only the drawing floats above the car.
        shaft = 0.15      # Half the width of each arm
        headWidth = 0.35  # Half the width of each arrow head
        headStart = 0.6   # Where each arrow head begins
        outline = [(0, 1), (headWidth, headStart), (shaft, headStart), (shaft, shaft), (headStart, shaft),
                   (headStart, headWidth), (1, 0), (headStart, -headWidth), (headStart, -shaft), (shaft, -shaft),
                   (shaft, -headStart), (headWidth, -headStart), (0, -1), (-headWidth, -headStart), (-shaft, -headStart),
                   (-shaft, -shaft), (-headStart, -shaft), (-headStart, -headWidth), (-1, 0), (-headStart, headWidth),
                   (-headStart, shaft), (-shaft, shaft), (-shaft, headStart), (-headWidth, headStart), (0, 1)]
        points = [(x * size, height, z * size) for x, z in outline]
        return mc.curve(n=name, d=1, p=points)

    def BuildWheelRollTracker(self, masterCtrl, rigGrp):
        # Measures how far the master moves along the car's own forward direction (+Z of the master).
        p = self.prefix

        # Two nodes read the master's world matrix:
        #   rollPos_dm: decomposeMatrix, the master's world position. Its outputTranslate is a distance attribute,
        #               so it reads in the scene's units (ft, m, cm...), the same units as each wheel's radius.
        #               (Raw matrix values are always centimeters, which made the wheels spin 30.48x too fast in feet.)
        #   rollFwd_vp: vectorProduct, the car's world forward direction (the vector 0,0,1 pushed through the matrix).
        #               Only its direction is used, so its units don't matter.
        posDm = mc.createNode("decomposeMatrix", n=f"{p}_rollPos_dm")
        mc.connectAttr(f"{masterCtrl}.worldMatrix[0]", f"{posDm}.inputMatrix")
        fwdVp = mc.createNode("vectorProduct", n=f"{p}_rollFwd_vp")
        mc.setAttr(f"{fwdVp}.operation", 3) # 3 = Vector Matrix Product
        mc.setAttr(f"{fwdVp}.input1", 0, 0, 1, type="double3")
        mc.connectAttr(f"{masterCtrl}.worldMatrix[0]", f"{fwdVp}.matrix")

        # The roll distance (liveRoll) lives on a hidden node outside the master, so the master never feeds back into itself.
        rollData = mc.group(empty=True, n=f"{p}_wheelRoll_data", p=rigGrp)
        mc.setAttr(f"{rollData}.v", 0)
        mc.addAttr(rollData, ln="liveRoll", nn="Live Roll", at="double", dv=0)
        mc.setAttr(f"{rollData}.liveRoll", channelBox=True)

        # LIVE ROLL: an odometer. Every time Maya evaluates the expression (while you drag the master, or on a
        # frame change) it takes the step since the last evaluation, flattens it to X/Z, projects it onto the
        # car's forward direction and adds it to the total. Sideways steps and turning in place add 0.
        # The previous sample is kept in MEL global variables, named after the prefix so two cars don't mix.
        g = f"$carRig_{p}"
        mel.eval(f"global int {g}_hasPrev; {g}_hasPrev = 0; global float {g}_distance; {g}_distance = 0;")
        mc.expression(n=f"{p}_wheelRoll_live_expr", s=(
            f"global int {g}_hasPrev;\n"
            f"global float {g}_distance;\n"
            f"global float {g}_prevX;\n"
            f"global float {g}_prevZ;\n"
            f"global float {g}_prevFwdX;\n"
            f"global float {g}_prevFwdZ;\n"
            f"float $x = {posDm}.outputTranslateX;\n"
            f"float $z = {posDm}.outputTranslateZ;\n"
            f"float $fwdX = {fwdVp}.outputX;\n"
            f"float $fwdZ = {fwdVp}.outputZ;\n"
            f"if ({g}_hasPrev) {{\n"
            f"    // Forward direction for this step: the average of the previous and current headings\n"
            f"    float $dirX = {g}_prevFwdX + $fwdX;\n"
            f"    float $dirZ = {g}_prevFwdZ + $fwdZ;\n"
            f"    float $length = sqrt($dirX * $dirX + $dirZ * $dirZ);\n"
            f"    if ($length > 0.000001)\n"
            f"        {g}_distance += (($x - {g}_prevX) * $dirX + ($z - {g}_prevZ) * $dirZ) / $length;\n"
            f"}}\n"
            f"{g}_hasPrev = 1;\n"
            f"{g}_prevX = $x;\n"
            f"{g}_prevZ = $z;\n"
            f"{g}_prevFwdX = $fwdX;\n"
            f"{g}_prevFwdZ = $fwdZ;\n"
            f"{rollData}.liveRoll = {g}_distance;"))
        return rollData

    def BuildWheelSpinExpression(self, wheel, spinGrp, wheelCtrl, masterCtrl, rollData):
        # The "drive" angle is what the wheel would show with no brake:
        #   auto roll (roll distance / circumference * 360) + master Wheel Spin + this wheel's Spin Offset.
        # Every spin group starts with zero rotation, so +rotateX rolls the top of the wheel forward (+Z)
        # on both sides of the car, and a negative distance rolls it backward.
        #
        # BRAKE: we can't just multiply the angle by (1 - brake), because the brake would snap the wheel back to 0.
        # Instead the wheel keeps its own angle and only adds the CHANGE in the drive angle since the last
        # evaluation, scaled by (1 - brake). Brake 0 = follows the drive exactly, 1 = holds its current angle,
        # 0.5 = rolls at half speed (skidding). Releasing the brake continues from the held angle, no jump.
        # Like the roll odometer, the held angle lives in MEL globals named after the prefix and wheel.
        # Jumping back to the first frame of the timeline clears the brake history (angle = drive again).
        g = f"$carRigWheel_{self.prefix}_{wheel.GetNamePart()}"
        mel.eval(f"global int {g}_hasPrev; {g}_hasPrev = 0;")
        mc.expression(n=f"{self.prefix}_{wheel.GetNamePart()}_spin_expr", s=(
            f"global int {g}_hasPrev;\n"
            f"global float {g}_prevDrive;\n"
            f"global float {g}_prevFrame;\n"
            f"global float {g}_angle;\n"
            f"float $drive = {rollData}.liveRoll / (2 * 3.14159265 * {wheelCtrl}.wheelRadius) * 360"
            f" + {masterCtrl}.wheelSpin + {wheelCtrl}.spinOffset;\n"
            f"float $brake = clamp(0, 1, max({masterCtrl}.brakeAll, {wheelCtrl}.brake));\n"
            f"float $startFrame = `playbackOptions -q -min`;\n"
            f"int $backToStart = (frame != {g}_prevFrame && frame <= $startFrame);\n"
            f"if (!{g}_hasPrev || $backToStart)\n"
            f"    {g}_angle = $drive;\n"
            f"else\n"
            f"    {g}_angle += ($drive - {g}_prevDrive) * (1 - $brake);\n"
            f"{g}_hasPrev = 1;\n"
            f"{g}_prevDrive = $drive;\n"
            f"{g}_prevFrame = frame;\n"
            f"{spinGrp}.rotateX = {g}_angle;"))

    def BuildSteering(self, steerWheels, steerGrps, masterCtrl, locatorZ, carSize):
        p = self.prefix
        steeringGrp = mc.group(empty=True, n=f"{p}_steering_grp", p=masterCtrl) # Follows the master

        # Shared steering reference at the center of the front (steering) axle
        axleCenter = [sum(wheel.hubPos[i] for wheel in steerWheels) / len(steerWheels) for i in range(3)]
        steerRef = mc.spaceLocator(n=f"{p}_steer_ref")[0]
        mc.parent(steerRef, steeringGrp)
        mc.xform(steerRef, ws=True, t=axleCenter)
        mc.setAttr(f"{steerRef}.v", 0) # Helper only, animators don't need to see it
        mc.addAttr(steerRef, ln="steerAngle", nn="Steer Angle", at="double", dv=0) # Read by every steer group (and Phase 2)
        mc.setAttr(f"{steerRef}.steerAngle", channelBox=True)

        # Steering locator in front of the car, in line with the axle center. The animator slides it sideways (X).
        steerLoc = mc.spaceLocator(n=f"{p}_steer_loc")[0]
        locatorScale = carSize * 0.08
        mc.setAttr(f"{steerLoc}Shape.localScale", locatorScale, locatorScale, locatorScale, type="double3")
        steerLocGrp = CreateOffsetGroup(steerLoc, (axleCenter[0], axleCenter[1], locatorZ), steeringGrp)
        LockAndHide(steerLoc, ["ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"])
        StyleController(steerLoc, STEER_COLOR)

        # Angle from the axle center to the locator, measured from straight ahead (+Z).
        # steer_ref and steer_loc_grp are both children of steering_grp (which has no rotation), so their
        # translate values are already in master-control space and the angle stays right when the car turns.
        mc.expression(n=f"{p}_steer_angle_expr", s=(
            f"float $dx = ({steerLocGrp}.translateX + {steerLoc}.translateX) - {steerRef}.translateX;\n"
            f"float $dz = ({steerLocGrp}.translateZ + {steerLoc}.translateZ) - {steerRef}.translateZ;\n"
            f"{steerRef}.steerAngle = rad_to_deg(atan2($dx, $dz));"))

        # One steering angle for every steerable wheel. Positive rotateY turns the nose toward +X (left).
        for steerGrp in steerGrps:
            mc.expression(s=f"{steerGrp}.rotateY = {steerRef}.steerAngle;", n=f"{steerGrp}_expr")

        return steerRef, steerLoc

    def BuildSteeringWheel(self, bodyCtrl, bodyJnt, steerRef, steerLoc):
        # Interior steering wheel. Hierarchy (rides on the body, so it lifts and tilts with it):
        #   <p>_steeringWheel_grp (at the rim center, local Z along the column) > <p>_steeringWheel_spin_grp
        p = self.prefix
        center = self.steeringWheelCenter

        # Build the group's orientation from the measured column axis: Z = column (forward),
        # X = the car's side direction (world up x Z), Y = the wheel's "up" (Z x X). Then rotateZ spins around the column.
        zAxis = np.array(self.steeringWheelAxis)
        xAxis = np.cross([0.0, 1.0, 0.0], zAxis)
        xAxis /= np.linalg.norm(xAxis)
        yAxis = np.cross(zAxis, xAxis)
        rotation = list(xAxis) + [0] + list(yAxis) + [0] + list(zAxis) + [0, 0, 0, 0, 1]

        columnGrp = mc.group(empty=True, n=f"{p}_steeringWheel_grp", p=bodyCtrl)
        mc.xform(columnGrp, ws=True, m=[float(v) for v in rotation]) # Orientation only
        # Position set separately: a matrix's translation is always read in centimeters, but t= uses the
        # scene's units (ft, m...), the same units the wheel was measured in
        mc.xform(columnGrp, ws=True, t=center)
        spinGrp = mc.group(empty=True, n=f"{p}_steeringWheel_spin_grp", p=columnGrp)

        # The multiplier lives on the steering locator, next to the control that steers the car
        mc.addAttr(steerLoc, ln="steeringWheelMultiplier", nn="Steering Wheel Multiplier", at="double",
                   dv=DEFAULT_STEERING_WHEEL_MULTIPLIER)
        mc.setAttr(f"{steerLoc}.steeringWheelMultiplier", channelBox=True)

        # Same steer angle as the road wheels, times the multiplier. Turning left (positive steer angle) turns the
        # wheel counter-clockwise as seen from the driver's seat, which is a negative rotation around the column (+Z).
        mc.expression(n=f"{p}_steeringWheel_expr", s=(
            f"{spinGrp}.rotateZ = -{steerRef}.steerAngle * {steerLoc}.steeringWheelMultiplier;"))

        steeringWheelJnt = CreateJoint(f"{p}_steeringWheel_jnt", center, bodyJnt)
        mc.parentConstraint(spinGrp, steeringWheelJnt, mo=True)
        return self.steeringWheelGeo, steeringWheelJnt

    def BuildMirror(self, side, geo, bodyCtrl, bodyJnt):
        # One rotate-only control per side mirror, at the mirror's pivot (its hinge), parented to the body control
        p = self.prefix
        pivot = mc.xform(geo, q=True, ws=True, rp=True)
        bb = mc.exactWorldBoundingBox(geo)
        radius = max(bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]) * 0.6 * self.controllerScale

        mirrorCtrl = mc.circle(n=f"{p}_{side}_mirror_ctrl", r=radius, nr=(0, 1, 0), ch=False)[0]
        CreateOffsetGroup(mirrorCtrl, pivot, bodyCtrl)
        LockAndHide(mirrorCtrl, ["tx", "ty", "tz", "sx", "sy", "sz", "v"]) # Fold = rotateY, tilt = rotateX / rotateZ
        StyleController(mirrorCtrl, MIRROR_COLOR)

        mirrorJnt = CreateJoint(f"{p}_{side}_mirror_jnt", pivot, bodyJnt)
        mc.parentConstraint(mirrorCtrl, mirrorJnt, mo=True)
        return geo, mirrorJnt

    def BuildLightsToggle(self, masterCtrl):
        # One keyable on/off switch on the master, wired straight into the visibility of every assigned object.
        # Only those objects are affected, so headlight housings outside the list stay visible.
        mc.addAttr(masterCtrl, ln="lightsOn", nn="Lights On", at="bool", dv=True, k=True)
        for uuid in self.lightObjects:
            obj = mc.ls(uuid, long=True)[0] # Look the object up again: parenting the body may have moved it
            mc.connectAttr(f"{masterCtrl}.lightsOn", f"{obj}.visibility")


class GeoField(QWidget):
    # A read-only name box with a <<< button that loads the selected mesh or group.
    # Optional inputs also get an x button that clears the box.
    def __init__(self, placeholder, optional=False):
        super().__init__()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        self.lineEdit = QLineEdit()
        self.lineEdit.setReadOnly(True)
        self.lineEdit.setPlaceholderText(placeholder)
        layout.addWidget(self.lineEdit)

        loadBtn = QPushButton("<<<")
        loadBtn.clicked.connect(self.LoadBtnClicked)
        layout.addWidget(loadBtn)

        if optional:
            clearBtn = QPushButton("x")
            clearBtn.setFixedWidth(24)
            clearBtn.clicked.connect(self.lineEdit.clear)
            layout.addWidget(clearBtn)

    def LoadBtnClicked(self):
        try:
            self.lineEdit.setText(CollectSelectedGeo())
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to load the geometry", f"{e}")

    def GetGeo(self):
        return self.lineEdit.text()


class MultiObjectField(GeoField):
    # Like GeoField, but <<< loads every selected object. The box shows their names separated by commas.
    def __init__(self, placeholder):
        super().__init__(placeholder, optional=True)
        self.objects = []
        self.lineEdit.textChanged.connect(self.TextChanged)

    def LoadBtnClicked(self):
        try:
            objects = CollectSelectedObjects()
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to load the objects", f"{e}")
            return
        self.objects = objects
        self.lineEdit.setText(", ".join(objects))
        self.lineEdit.setToolTip("\n".join(objects))

    def TextChanged(self, text):
        if not text: # The x button cleared the box
            self.objects = []
            self.lineEdit.setToolTip("")

    def GetObjects(self):
        return list(self.objects)


class WheelRowWidget(QWidget):
    # One row in the UI: label, wheel geometry, steers checkbox
    def __init__(self, rowIndex):
        super().__init__()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        defaultLabel = DEFAULT_WHEEL_LABELS[rowIndex] if rowIndex < len(DEFAULT_WHEEL_LABELS) else f"Wheel {rowIndex + 1}"
        layout.addWidget(QLabel("label:"))
        self.labelLineEdit = QLineEdit(defaultLabel)
        self.labelLineEdit.setValidator(QRegularExpressionValidator("[a-zA-Z0-9 _]+"))
        layout.addWidget(self.labelLineEdit)

        self.wheelField = GeoField("select the wheel, then click <<<")
        layout.addWidget(self.wheelField)


        self.steersCheckBox = QCheckBox("steers")
        self.steersCheckBox.setChecked(defaultLabel.startswith("Front"))
        layout.addWidget(self.steersCheckBox)

    def GetWheelInfo(self):
        return WheelInfo(self.labelLineEdit.text().strip(), self.wheelField.GetGeo(), self.steersCheckBox.isChecked())


class CarRiggerWidget(QMayaWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Car Rigger")

        self.rigger = CarRigger()
        self.wheelRows = []

        masterLayout = QVBoxLayout()
        self.setLayout(masterLayout)

        note = QLabel("The car must face +Z with Y up. Each wheel's pivot must be at its hub (Modify > Center Pivot).")
        note.setWordWrap(True)
        masterLayout.addWidget(note)

        prefixLayout = QHBoxLayout()
        masterLayout.addLayout(prefixLayout)
        prefixLayout.addWidget(QLabel("car name / prefix: "))
        self.prefixLineEdit = QLineEdit()
        self.prefixLineEdit.setValidator(QRegularExpressionValidator("[a-zA-Z_]+[a-zA-Z0-9_]*"))
        prefixLayout.addWidget(self.prefixLineEdit)

        bodyLayout = QHBoxLayout()
        masterLayout.addLayout(bodyLayout)
        bodyLayout.addWidget(QLabel("body: "))
        self.bodyField = GeoField("select the body mesh or group, then click <<<")
        bodyLayout.addWidget(self.bodyField)

        wheelCountLayout = QHBoxLayout()
        masterLayout.addLayout(wheelCountLayout)
        wheelCountLayout.addWidget(QLabel("number of wheels: "))
        self.wheelCountSpinBox = QSpinBox()
        self.wheelCountSpinBox.setRange(1, MAX_WHEELS)
        self.wheelCountSpinBox.valueChanged.connect(self.UpdateWheelRows)
        wheelCountLayout.addWidget(self.wheelCountSpinBox)

        wheelsGroupBox = QGroupBox("Wheels")
        masterLayout.addWidget(wheelsGroupBox)
        self.wheelRowsLayout = QVBoxLayout()
        wheelsGroupBox.setLayout(self.wheelRowsLayout)

        # Phase 2 optional parts. Leave a box empty to skip that part.
        optionalGroupBox = QGroupBox("Optional Parts")
        masterLayout.addWidget(optionalGroupBox)
        optionalLayout = QVBoxLayout()
        optionalGroupBox.setLayout(optionalLayout)

        steeringWheelLayout = QHBoxLayout()
        optionalLayout.addLayout(steeringWheelLayout)
        steeringWheelLayout.addWidget(QLabel("steering wheel: "))
        self.steeringWheelField = GeoField("optional interior steering wheel", optional=True)
        steeringWheelLayout.addWidget(self.steeringWheelField)

        leftMirrorLayout = QHBoxLayout()
        optionalLayout.addLayout(leftMirrorLayout)
        leftMirrorLayout.addWidget(QLabel("left mirror (+X): "))
        self.leftMirrorField = GeoField("optional, pivot on the hinge", optional=True)
        leftMirrorLayout.addWidget(self.leftMirrorField)

        rightMirrorLayout = QHBoxLayout()
        optionalLayout.addLayout(rightMirrorLayout)
        rightMirrorLayout.addWidget(QLabel("right mirror (-X): "))
        self.rightMirrorField = GeoField("optional, pivot on the hinge", optional=True)
        rightMirrorLayout.addWidget(self.rightMirrorField)

        lightsLayout = QHBoxLayout()
        optionalLayout.addLayout(lightsLayout)
        lightsLayout.addWidget(QLabel("lights: "))
        self.lightsField = MultiObjectField("optional, select lights / glow meshes, then click <<<")
        lightsLayout.addWidget(self.lightsField)

        ctrlScaleLayout = QHBoxLayout()
        masterLayout.addLayout(ctrlScaleLayout)
        ctrlScaleLayout.addWidget(QLabel("controller scale: "))
        self.ctrlScaleSpinBox = QDoubleSpinBox()
        self.ctrlScaleSpinBox.setRange(0.1, 10)
        self.ctrlScaleSpinBox.setSingleStep(0.1)
        self.ctrlScaleSpinBox.setValue(self.rigger.controllerScale)
        ctrlScaleLayout.addWidget(self.ctrlScaleSpinBox)

        buildBtn = QPushButton("Build Car Rig")
        buildBtn.clicked.connect(self.BuildBtnClicked)
        masterLayout.addWidget(buildBtn)

        self.wheelCountSpinBox.setValue(4) # Creates the four default wheel rows

    def UpdateWheelRows(self, count):
        # Add rows until there are enough, or remove rows from the end. Existing rows keep their inputs.
        while len(self.wheelRows) < count:
            row = WheelRowWidget(len(self.wheelRows))
            self.wheelRowsLayout.addWidget(row)
            self.wheelRows.append(row)
        while len(self.wheelRows) > count:
            row = self.wheelRows.pop()
            row.setParent(None)
            row.deleteLater()
        self.adjustSize()

    def BuildBtnClicked(self):
        self.rigger.prefix = self.prefixLineEdit.text()
        self.rigger.bodyGeo = self.bodyField.GetGeo()
        self.rigger.wheels = [row.GetWheelInfo() for row in self.wheelRows]
        self.rigger.controllerScale = self.ctrlScaleSpinBox.value()
        self.rigger.steeringWheelGeo = self.steeringWheelField.GetGeo()
        self.rigger.leftMirrorGeo = self.leftMirrorField.GetGeo()
        self.rigger.rightMirrorGeo = self.rightMirrorField.GetGeo()
        self.rigger.lightObjects = self.lightsField.GetObjects()
        try:
            self.rigger.BuildCarRig()
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to build the car rig", f"{e}")

    def GetWidgetHash(self):
        return "c7a24e91f05b3d68a1e9c4b27f6d0538e2b19a4c7d6f3e0582b1a9c4e7d2f6b3"


CarRiggerWidget().show()
