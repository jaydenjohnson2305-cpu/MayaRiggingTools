import maya.cmds as mc
import maya.mel as mel
from maya.OpenMaya import MVector

def GetParent(objectToGetParent):
    parent = mc.listRelatives(objectToGetParent, p=True)
    if not parent or len(parent) == 0:
        return None

    return parent[0]

def CreateCirclecontrollerForJnt(jnt, size=10):
    crtlName = "ac_fk_" + jnt
    mc.circle(n=crtlName, r=size, nr=(1,0,0))
    
    crtlGrp = crtlName + "_grp"
    mc.group(n=crtlGrp)

    mc.matchTransform(crtlGrp, jnt)

    mc.orientConstraint(crtlName, jnt)

    return crtlName, crtlGrp
def CreateIKBoxControllerForJnt(jnt, size=10):
    boxName = "ac_ik_" + jnt
    boxName = CreateBox(boxName, size)
    boxGrpName = boxName + "_grp"
    mc.group(boxName, n=boxGrpName)
    mc.matchTransform(boxGrpName, jnt)

    return boxName, boxGrpName

def CreateBox(name, size):
    mel.eval(f"curve -n {name} -d 1 -p -0.5 0.5 -0.5 -p -0.5 0.5 0.5 -p -0.5 -0.5 0.5 -p -0.5 -0.5 -0.5 -p -0.5 0.5 -0.5 -p 0.5 0.5 -0.5 -p 0.5 -0.5 -0.5 -p -0.5 -0.5 -0.5 -p -0.5 0.5 -0.5 -p 0.5 0.5 -0.5 -p 0.5 0.5 0.5 -p 0.5 -0.5 0.5 -p 0.5 -0.5 -0.5 -p 0.5 0.5 -0.5 -p 0.5 0.5 0.5 -p -0.5 0.5 0.5 -p -0.5 -0.5 0.5 -p 0.5 -0.5 0.5 -k 0 -k 1 -k 2 -k 3 -k 4 -k 5 -k 6 -k 7 -k 8 -k 9 -k 10 -k 11 -k 12 -k 13 -k 14 -k 15 -k 16 -k 17;")
    mc.setAttr(f"{name}.scale", size, size, size, type="double3")

    # mc.setAttr(f"{name}.sx", size)
    # mc.setAttr(f"{name}.sy", size)
    # mc.setAttr(f"{name}.sz", size)

    # this is freezed transformation
    mc.makeIdentity(name, apply=True)
    return name

def CreatePlus(name, size):
    mel.eval(f"curve -n {name} -d 1 -p -1 3 0 -p -1 1 0 -p -3 1 0 -p -3 -1 0 -p -1 -1 0 -p -1 -3 0 -p 1 -3 0 -p 1 -1 0 -p 3 -1 0 -p 3 1 0 -p 1 1 0 -p 1 3 0 -p -1 3 0 -k 0 -k 1 -k 2 -k 3 -k 4 -k 5 -k 6 -k 7 -k 8 -k 9 -k 10 -k 11 -k 12;")
    mc.setAttr(f"{name}.scale", size, size, size, type="double3")
    
        # mc.setAttr(f"{name}.sx", size)
        # mc.setAttr(f"{name}.sy", size)
        # mc.setAttr(f"{name}.sz", size)
    
        # this is freezed transformation
    mc.makeIdentity(name, apply=True)
    return name

def GetPosAsMVec(Object)->MVector:
    # q means we are querying, t means we query translate, ws means world spacee
    positions = mc.xform(Object, q=True, t=True, ws=True) # returns [x,y,z] where x,y,z, is the x ,y,z translation
    return MVector(positions[0], positions[1], positions[2])

def PrintVec(vec: MVector):
    print(f"<{vec.x},{vec.y},{vec.z}>")

def SetPosToMVec(Object, vec):
    mc.xform(Object, t=(vec.x, vec.y, vec.z), ws=True)

def SetControllerThickness(ctrl, thickness):
    # lineWidth only exists on curve shapes (not locators); -1 means Maya's default thickness
    for shape in mc.listRelatives(ctrl, s=True, f=True) or []:
        if mc.attributeQuery("lineWidth", node=shape, exists=True):
            mc.setAttr(f"{shape}.lineWidth", thickness)

def SetControllerColor(ctrl, rgb):
    # rgb is (r, g, b) in the 0-1 range; uses drawing overrides on the shapes so the transform stays clean
    for shape in mc.listRelatives(ctrl, s=True, f=True) or []:
        mc.setAttr(f"{shape}.overrideEnabled", 1)
        mc.setAttr(f"{shape}.overrideRGBColors", 1)
        mc.setAttr(f"{shape}.overrideColorRGB", rgb[0], rgb[1], rgb[2], type="double3")

def CreateDrivenFKControllerForJnt(jnt, size=10):
    # Like CreateCirclecontrollerForJnt, but adds a "_drv" group between the offset group and the controller:
    #   <ctrl>_grp (matches the joint) > <ctrl>_drv (driven by global controls) > <ctrl> (animator's FK control)
    # This lets global attributes (curl, spread, poses) rotate the joint while the animator can still offset it by hand.
    ctrlName = "ac_fk_" + jnt
    mc.circle(n=ctrlName, r=size, nr=(1,0,0))
    mc.delete(ctrlName, constructionHistory=True)

    ctrlDrv = ctrlName + "_drv"
    mc.group(ctrlName, n=ctrlDrv)

    ctrlGrp = ctrlName + "_grp"
    mc.group(ctrlDrv, n=ctrlGrp)

    mc.matchTransform(ctrlGrp, jnt)
    mc.orientConstraint(ctrlName, jnt)

    return ctrlName, ctrlDrv, ctrlGrp
