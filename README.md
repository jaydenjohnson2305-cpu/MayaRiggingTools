# Maya Rigging Tools
-------------
This is the rigging tools to help sped up rigging in Maya

### Tech Stack
|NAME  | VERSION|
|------|--------|
|python|3.12    |
|pySide|6       |

## Project Structure 
-----

### Src 
  - Contains the original code written for the plugin
    - tools: Contains the actual plugin scripts
    - core: Contains shared scripts
### Assets
  - Contains project images and other supporting files
    - Icons: Contains **LimbRigger** icon for Maya UI
    - ScreenCaptures: Contains visual of **LimbRigger** Tool inside Maya
### Vendor
  - Contains external code and dependents not made by the developer
    - EX: (**MayaSDK**) 
### .Env
  - Makes your code globally available and provides information to your code
    - Tells Python to look within your **src** folder so that your inputs will work
### Install.mel
  - Contains code used for intstalling your Tool into Maya
    - (When Dragged into Maya ViewPort it will add a shelf button for the "**Limb Rigger Tool**")
## Limb Rigger

<img src="./assets/screenCaptures/limbRiggerUI.png">

### How to Install
1. Download and extract full project folder
2. Keep project files togther and place in safe location
3. Open **Maya** and select the shelf you want your tool button to appear
4. Locate **install.mel** in the Project folder
5. Drag **install.mel** from your folder into Maya's viewport
6. Click the **Limb Rigger** shelf button to open the tool
### How to use Plugin
1. Open the tool using the **Limb Rigger** shelf button
2. Select three connected joints in order: **Root**, **Middle**, **End** (EX: Shoulder, Elbow, Wrist)
3. Click **<<<** to collect joints. Their names appear in th Joints Field
4. Enter a unique **namebase** (EX: Left_Arm) to name the rig
5. Click **Rig Limb** to create the controls and group the rig under **nameBase**_rig_grp
6. Select the plus-shaped blend controller and change **ikfk_blend** in the Channel Box:
   
   0 = FK
   
   1 = Ik

## General Code Structure of limbRigger.py

#### **Classes and Their Purpose**
#### LimbRiggerException
  - Inherits from Python's **Exceptions** and reports invalid joint selection 

#### LimbRigger
  - Stores the name base and selected joints, validates the joint chain, and builds th FK/IK controls, constraints, expressions, and rig group
#### LimbRiggerWidget
  - Inherits from **QMayaWidget**, builds the tool window, and connects its buttons and text fields to a **LimbRigger** instance. Displays selection errors in a message box
## Car Rigger (Phase 1)

### Preparing the model
- The car faces **+Z** with **Y up** (+X is the car's left side)
- Each wheel's pivot sits at its hub center (**Modify > Center Pivot**)
- The wheels must not be inside the body group in the Outliner
- The body's pivot does not matter. The body joint goes at the center of the body's bounding box

### How to use Plugin
1. Click the **Car Rigger** shelf button
2. Enter a **car name / prefix** (EX: ColeSpeedster)
3. Select the body mesh or group, then click **<<<** next to **body**
4. Set the **number of wheels**. Each wheel gets a row with a label, a **<<<** button and a **steers** checkbox
5. Load each wheel with its **<<<** button
6. Click **Build Car Rig**. The whole build is one undo step

### Live roll vs. baked roll
- **Live** (Use Baked Roll off): the wheels roll while you drag or rotate the master in the viewport. It works like an odometer, adding up each step since the last update, so the result depends on the order you moved things. Jumping between frames or scrubbing backward through a curve can leave the wheels at a different angle than playing from the start
- **Baked** (Use Baked Roll on): after keying the master, enter the rig's prefix and click **Bake Wheel Roll**. It measures the path through the time slider range (4 samples per frame) and keys the roll distance on every frame, so scrubbing and jumping always give the same result. Bake again after changing the animation

### Controls
- **master_ctrl** (yellow circle with an arrow): moves and rotates the whole car. The wheels roll from how far the master moves along the car's own forward arrow, in any heading. One tire circumference gives one full revolution, and backing up rolls the other way. Sliding sideways or turning in place adds no roll
  - **Wheel Spin**: extra spin in degrees, added on top of the automatic roll
  - **Use Baked Roll**: off means live roll, on means the wheels use the keys made by **Bake Wheel Roll**
- **body_ctrl** (blue four-arrow curve above the roof): the body suspension. **Translate Y** lifts the body, **Rotate X** pitches it forward or backward, and **Rotate Z** rolls it side to side. Its pivot is at the center of the body, and the wheels stay on the road
- **wheel_ctrl** (orange circles): translate a single wheel. **Spin Offset** adds extra spin to that wheel only. **Wheel Radius** comes from the wheel's bounding box and drives the automatic roll. Edit it in the Channel Box if a wheel rolls too fast or too slow
- **steer_loc** (green locator in front of the car): slide it along X to steer. Centered is straight ahead

### Outliner hierarchy
```
<prefix>_rig_grp
  <prefix>_wheelRoll_data              (hidden: Live Roll and Baked Roll distances)
  <prefix>_master_ctrl_grp
    <prefix>_master_ctrl
      <prefix>_skeleton_grp
        <prefix>_root_jnt
          <prefix>_body_jnt            (body geometry, follows body_ctrl)
          <prefix>_<Label>_wheel_jnt   (wheel geometry, follows its spin_grp)
      <prefix>_wheel_ctrls_grp
        <prefix>_<Label>_wheel_ctrl_grp
          <prefix>_<Label>_wheel_ctrl
            <prefix>_<Label>_steer_grp (steering wheels only)
              <prefix>_<Label>_spin_grp
      <prefix>_body_ctrl_grp
        <prefix>_body_ctrl
      <prefix>_steering_grp
        <prefix>_steer_ref             (hidden, front axle center, holds Steer Angle)
        <prefix>_steer_loc_grp
          <prefix>_steer_loc
```

## General Code Structure of CarRigger.py
#### CarRiggerException
  - Reports invalid inputs (missing geometry, a wheel used twice, bad pivots)
#### WheelInfo
  - Stores one wheel row: its label, geometry, whether it steers, and its measured hub position and radius
#### CarRigger
  - **ValidateInputs / MeasureWheel**: check the inputs before any node is created
  - **BuildRig**: builds the master control, body control and joints, the wheel control/steer/spin groups and joints, then parents the geometry to the joints
  - **BuildWheelRollTracker**: builds the vectorProduct nodes that read the master's world position and forward direction, plus the live roll expression
  - **BakeWheelRoll**: keys the roll distance across the time slider (the **Bake Wheel Roll** button)
  - **CreateFourArrowCurve**: the body suspension control's shape
  - **BuildSteering**: builds the steering reference and locator, plus the expressions that turn the locator's offset into one steer angle
#### WheelRowWidget
  - One UI row per wheel
#### CarRiggerWidget
  - Inherits from **QMayaWidget**, builds the tool window and adds or removes wheel rows when the wheel count changes

## Dependencies
#### **Class/Module**
#### maya.cmds(mc)
  - Imports Maya command module
  - Creates and edits Maya objects, attributes, groups, constraints, IK handles, and expressions
#### maya.OpenMaya.MVector
  - the MVector class used to calculates vectors for positioning the pole vector and blend controls
#### mayaRiggingTools.core.mayaUtilities
  - Provides helpers for checking parents, creating controllers, and reading or setting positions
#### mayaRiggingTools.core.mayaWidget
  - Provides the shared base class for the Maya tool window.
#### PySide6.QtWidgets
  - Import classes that are Widgets you can add into your window. #Defines how the window is  laid out ()
#### importlib
  - Imports Pyhton Library module
  - Re-excutes/Re-Loads the imported mayaWidget module
