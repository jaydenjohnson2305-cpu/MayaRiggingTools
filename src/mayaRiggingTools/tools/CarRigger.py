#Send To Maya: alt-shift-m
# Car Rigger - Phase 1 (core rig): master control, body suspension, wheel spin and auto roll, locator-driven steering.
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
import mayaRiggingTools.core.mayaWidget # Imports mayaWidget module from the mayaRiggingTools
import mayaRiggingTools.core.mayaUtlities # Imports mayaUtilities module

import importlib # Imports Python Library module
importlib.reload(mayaRiggingTools.core.mayaWidget) # Re-Loads mayaWidget so edits are picked up without restarting Maya
importlib.reload(mayaRiggingTools.core.mayaUtlities) # Re-Loads mayaUtilities so edits are picked up without restarting Maya

import math
import re
import maya.cmds as mc # Imports Maya command module
import maya.mel as mel

from mayaRiggingTools.core.mayaUtlities import SetControllerColor, SetControllerThickness
from mayaRiggingTools.core.mayaWidget import QMayaWidget
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
                               QSpinBox, QDoubleSpinBox, QCheckBox, QGroupBox)
from PySide6.QtGui import QRegularExpressionValidator

DEFAULT_WHEEL_LABELS = ["Front Left", "Front Right", "Rear Left", "Rear Right"] # Labels for the first four rows
MAX_WHEELS = 12
ROLL_BAKE_SAMPLES_PER_FRAME = 4 # Bake Wheel Roll measures the path 4 times per frame so curves are followed closely

CONTROLLER_THICKNESS = 2
MASTER_COLOR = (1.0, 1.0, 0.0) # yellow
BODY_COLOR = (0.0, 0.6, 1.0)   # blue
WHEEL_COLOR = (1.0, 0.4, 0.0)  # orange
STEER_COLOR = (0.0, 1.0, 0.3)  # green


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


def CollectSelectedGeo():
    # Returns the one selected mesh or group. If a shape is selected, returns its transform instead.
    selection = mc.ls(sl=True)
    if len(selection) != 1:
        raise CarRiggerException(f"{selection} is the wrong selection, please select exactly one mesh or group")

    selected = selection[0]
    if mc.objectType(selected) != "transform":
        parent = mc.listRelatives(selected, p=True)
        if not parent or mc.objectType(parent[0]) != "transform":
            raise CarRiggerException(f"{selected} is not a mesh or group")
        selected = parent[0]
    return selected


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


def ProjectedForwardDistance(prevPos, pos, prevFwd, fwd):
    # Signed distance moved along the car's horizontal forward direction between two samples.
    # Same math as the live roll expression: average the two headings, ignore Y, then take the dot product.
    dirX = prevFwd[0] + fwd[0]
    dirZ = prevFwd[2] + fwd[2]
    length = math.hypot(dirX, dirZ)
    if length < 0.000001:
        return 0.0
    return ((pos[0] - prevPos[0]) * dirX + (pos[2] - prevPos[2]) * dirZ) / length


def StyleController(ctrl, color):
    SetControllerThickness(ctrl, CONTROLLER_THICKNESS)
    SetControllerColor(ctrl, color)


class CarRigger:
    def __init__(self):
        self.prefix = None
        self.bodyGeo = None
        self.wheels = [] # list of WheelInfo
        self.controllerScale = 1.0 # Multiplies the automatic controller sizes

    # ---------------------------------------------------------------- validation
    def ValidateInputs(self):
        if not self.prefix:
            raise CarRiggerException("Please enter a car name / rig prefix")
        if mc.objExists(f"{self.prefix}_rig_grp"):
            raise CarRiggerException(f"{self.prefix}_rig_grp already exists, please use a different prefix")

        if not self.bodyGeo:
            raise CarRiggerException("Please load the car body mesh or group")
        if not mc.objExists(self.bodyGeo):
            raise CarRiggerException(f"The body {self.bodyGeo} no longer exists in the scene")
        self.bodyGeo = mc.ls(self.bodyGeo, long=True)[0] # Full path, so two objects with the same short name can't be confused

        if not self.wheels:
            raise CarRiggerException("Please add at least one wheel")

        assignedGeo = {self.bodyGeo: "the body"} # full path -> what it is assigned to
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
            if not mc.objExists(wheel.geo):
                raise CarRiggerException(f"{wheel.geo} ({wheel.label}) no longer exists in the scene")
            wheel.geo = mc.ls(wheel.geo, long=True)[0]

            for otherGeo, owner in assignedGeo.items():
                if wheel.geo == otherGeo:
                    raise CarRiggerException(f"{wheel.geo} is assigned to both {owner} and wheel '{wheel.label}'")
                # A wheel inside the body group (or the other way round) would be moved twice by the rig
                if wheel.geo.startswith(otherGeo + "|") or otherGeo.startswith(wheel.geo + "|"):
                    raise CarRiggerException(f"Wheel '{wheel.label}' and {owner} are inside each other's hierarchy. "
                                             "Move the wheels out of the body group in the Outliner first")
            assignedGeo[wheel.geo] = f"wheel '{wheel.label}'"

            self.MeasureWheel(wheel)

        if not any(wheel.steers for wheel in self.wheels):
            print("Warning: no wheel is marked as steering, so the steering locator will not be created")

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
        # Off = live roll (follows the master while you drag it). On = baked roll keys (made by Bake Wheel Roll).
        mc.addAttr(masterCtrl, ln="useBakedRoll", nn="Use Baked Roll", at="bool", dv=False)
        mc.setAttr(f"{masterCtrl}.useBakedRoll", channelBox=True)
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

        # 3. Wheels. Hierarchy per wheel (outside the body control, so the wheels stay on the road):
        #   <wheel>_wheel_ctrl_grp > <wheel>_wheel_ctrl > [<wheel>_steer_grp >] <wheel>_spin_grp
        steerGrps = []
        wheelJnts = []
        for wheel in self.wheels:
            wheelName = f"{p}_{wheel.GetNamePart()}"

            wheelCtrl = mc.circle(n=f"{wheelName}_wheel_ctrl", r=wheel.radius * 1.25 * self.controllerScale,
                                  nr=(1, 0, 0), ch=False)[0]
            CreateOffsetGroup(wheelCtrl, wheel.hubPos, wheelCtrlsGrp)
            mc.addAttr(wheelCtrl, ln="spinOffset", nn="Spin Offset", at="double", dv=0, k=True) # Extra spin for this wheel only
            # Radius measured from the wheel's bounding box, in scene units. Editable in the Channel Box if it's off.
            mc.addAttr(wheelCtrl, ln="wheelRadius", nn="Wheel Radius", at="double", min=0.001, dv=wheel.radius)
            mc.setAttr(f"{wheelCtrl}.wheelRadius", channelBox=True)
            LockAndHide(wheelCtrl, ["rx", "ry", "rz", "sx", "sy", "sz", "v"]) # Translate is left free for bumps
            StyleController(wheelCtrl, WHEEL_COLOR)

            spinParent = wheelCtrl
            if wheel.steers:
                steerGrp = mc.group(empty=True, n=f"{wheelName}_steer_grp", p=wheelCtrl) # Sits at the hub
                steerGrps.append(steerGrp)
                spinParent = steerGrp # Spin under steer, so the wheel can roll while it is turned

            spinGrp = mc.group(empty=True, n=f"{wheelName}_spin_grp", p=spinParent)
            # Auto roll: the roll distance is how far the car has driven along its own forward direction
            # (live or baked, see BuildWheelRollTracker). One circumference (2 * pi * radius) = 360 degrees.
            # Every spin group starts with zero rotation, so +rotateX rolls the top of the wheel forward (+Z)
            # on both sides of the car, and a negative distance rolls it backward.
            mc.expression(n=f"{wheelName}_spin_expr", s=(
                f"float $distance = {rollData}.liveRoll;\n"
                f"if ({masterCtrl}.useBakedRoll) $distance = {rollData}.bakedRoll;\n"
                f"float $autoRoll = $distance / (2 * 3.14159265 * {wheelCtrl}.wheelRadius) * 360;\n"
                f"{spinGrp}.rotateX = $autoRoll + {masterCtrl}.wheelSpin + {wheelCtrl}.spinOffset;"))

            wheelJnt = CreateJoint(f"{wheelName}_wheel_jnt", wheel.hubPos, rootJnt)
            mc.parentConstraint(spinGrp, wheelJnt, mo=True)
            wheelJnts.append(wheelJnt)

        # 4. Locator-driven steering
        if steerGrps:
            steerWheels = [wheel for wheel in self.wheels if wheel.steers]
            locatorZ = carFront + carLength * 0.5 # Half a car length in front of the bumper
            self.BuildSteering(steerWheels, steerGrps, masterCtrl, locatorZ, carSize)

        # Attach the geometry to the joints. mc.parent keeps the geometry where it is in world space.
        mc.parent(self.bodyGeo, bodyJnt)
        for wheel, wheelJnt in zip(self.wheels, wheelJnts):
            mc.parent(wheel.geo, wheelJnt)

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

        # The roll distances live on a hidden node outside the master, so the master never feeds back into itself.
        #   liveRoll:  written by the live expression below
        #   bakedRoll: keyed by the Bake Wheel Roll button
        rollData = mc.group(empty=True, n=f"{p}_wheelRoll_data", p=rigGrp)
        mc.setAttr(f"{rollData}.v", 0)
        mc.addAttr(rollData, ln="liveRoll", nn="Live Roll", at="double", dv=0)
        mc.setAttr(f"{rollData}.liveRoll", channelBox=True)
        mc.addAttr(rollData, ln="bakedRoll", nn="Baked Roll", at="double", dv=0, k=True)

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

    def BakeWheelRoll(self):
        # BAKED ROLL: walks the timeline from the start frame, using the same projection as the live roll,
        # and keys the total distance on every frame. Keys give the same answer however you scrub or jump.
        p = self.prefix
        if not p:
            raise CarRiggerException("Please enter the car name / prefix of the rig to bake")
        masterCtrl = f"{p}_master_ctrl"
        rollData = f"{p}_wheelRoll_data"
        posDm = f"{p}_rollPos_dm"
        fwdVp = f"{p}_rollFwd_vp"
        for node in [masterCtrl, rollData, posDm, fwdVp]:
            if not mc.objExists(node):
                raise CarRiggerException(f"Could not find {node}. Rebuild the rig with this version of Car Rigger")

        start = mc.playbackOptions(q=True, min=True)
        end = mc.playbackOptions(q=True, max=True)
        sampleCount = int(round((end - start) * ROLL_BAKE_SAMPLES_PER_FRAME))

        mc.undoInfo(openChunk=True, chunkName="BakeWheelRoll")
        try:
            mc.cutKey(rollData, at="bakedRoll", clear=True) # Remove the previous bake
            # getAttr with time= evaluates the master at that time without moving the time slider
            prevPos = mc.getAttr(f"{posDm}.outputTranslate", time=start)[0]
            prevFwd = mc.getAttr(f"{fwdVp}.output", time=start)[0]
            distance = 0.0
            mc.setKeyframe(rollData, at="bakedRoll", t=start, v=distance)
            for sample in range(1, sampleCount + 1):
                time = start + float(sample) / ROLL_BAKE_SAMPLES_PER_FRAME
                pos = mc.getAttr(f"{posDm}.outputTranslate", time=time)[0]
                fwd = mc.getAttr(f"{fwdVp}.output", time=time)[0]
                distance += ProjectedForwardDistance(prevPos, pos, prevFwd, fwd)
                prevPos, prevFwd = pos, fwd
                if sample % ROLL_BAKE_SAMPLES_PER_FRAME == 0: # Key whole frames only
                    mc.setKeyframe(rollData, at="bakedRoll", t=time, v=distance)
            mc.keyTangent(rollData, at="bakedRoll", itt="linear", ott="linear")
            mc.setAttr(f"{masterCtrl}.useBakedRoll", True)
        finally:
            mc.undoInfo(closeChunk=True)
        print(f"Baked wheel roll for {p} from frame {start} to {end}")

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


class WheelRowWidget(QWidget):
    # One row in the UI: label, wheel geometry, load button, steers checkbox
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

        self.geoLineEdit = QLineEdit()
        self.geoLineEdit.setReadOnly(True)
        self.geoLineEdit.setPlaceholderText("select the wheel, then click <<<")
        layout.addWidget(self.geoLineEdit)
        loadGeoBtn = QPushButton("<<<")
        loadGeoBtn.clicked.connect(self.LoadGeoBtnClicked)
        layout.addWidget(loadGeoBtn)

        self.steersCheckBox = QCheckBox("steers")
        self.steersCheckBox.setChecked(defaultLabel.startswith("Front"))
        layout.addWidget(self.steersCheckBox)

    def LoadGeoBtnClicked(self):
        try:
            self.geoLineEdit.setText(CollectSelectedGeo())
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to load the wheel", f"{e}")

    def GetWheelInfo(self):
        return WheelInfo(self.labelLineEdit.text().strip(), self.geoLineEdit.text(), self.steersCheckBox.isChecked())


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
        self.bodyLineEdit = QLineEdit()
        self.bodyLineEdit.setReadOnly(True)
        self.bodyLineEdit.setPlaceholderText("select the body mesh or group, then click <<<")
        bodyLayout.addWidget(self.bodyLineEdit)
        loadBodyBtn = QPushButton("<<<")
        loadBodyBtn.clicked.connect(self.LoadBodyBtnClicked)
        bodyLayout.addWidget(loadBodyBtn)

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

        bakeNote = QLabel("Wheel roll is live while you drag the master. For keyed animation, click Bake Wheel Roll "
                          "(uses the prefix above and the time slider range) so scrubbing always matches. "
                          "Re-bake after changing the animation, or turn off Use Baked Roll on the master to go back to live.")
        bakeNote.setWordWrap(True)
        masterLayout.addWidget(bakeNote)
        bakeBtn = QPushButton("Bake Wheel Roll")
        bakeBtn.clicked.connect(self.BakeBtnClicked)
        masterLayout.addWidget(bakeBtn)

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

    def LoadBodyBtnClicked(self):
        try:
            self.bodyLineEdit.setText(CollectSelectedGeo())
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to load the body", f"{e}")

    def BuildBtnClicked(self):
        self.rigger.prefix = self.prefixLineEdit.text()
        self.rigger.bodyGeo = self.bodyLineEdit.text()
        self.rigger.wheels = [row.GetWheelInfo() for row in self.wheelRows]
        self.rigger.controllerScale = self.ctrlScaleSpinBox.value()
        try:
            self.rigger.BuildCarRig()
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to build the car rig", f"{e}")

    def BakeBtnClicked(self):
        self.rigger.prefix = self.prefixLineEdit.text()
        try:
            self.rigger.BakeWheelRoll()
        except CarRiggerException as e:
            QMessageBox.critical(self, "Failed to bake the wheel roll", f"{e}")

    def GetWidgetHash(self):
        return "c7a24e91f05b3d68a1e9c4b27f6d0538e2b19a4c7d6f3e0582b1a9c4e7d2f6b3"


CarRiggerWidget().show()
