# Maya Rigging Tools
-------------
These are rigging tools to help speed up rigging in Maya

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
  - Contains external code and dependencies not made by the developer
    - EX: (**MayaSDK**) 
### .Env
  - Makes your code globally available and provides information to your code
    - Tells Python to look within your **src** folder so that your imports will work
### Install.mel
  - Contains code used for installing your tool into Maya
    - (When dragged into the Maya viewport it will add shelf buttons for the **Limb Rigger**, **Hand Rigger** and **Car Rigger** tools)
## Car Rigger

### How to Install
1. Download and extract full project folder
2. Keep project files together and place them in a safe location
3. Open **Maya** and select the shelf you want your tool button to appear on
4. Locate **install.mel** in the Project folder
5. Drag **install.mel** from your folder into Maya's viewport. This adds the **Car Rigger** button along with the other tools' buttons
6. Click the **Car Rigger** shelf button to open the tool

### Test scene
- Open **scenes/TESTCars_Scene.mb** (Maya 2027, Arnold) for ready-to-rig test vehicles: a sports car, an army truck and a Cole Speedster
- Scene units are feet. The textures are not included, so the models show without textures

### Preparing the model
- The car faces **+Z** with **Y up** (+X is the car's left side)
- Each wheel's pivot sits at its hub center (**Modify > Center Pivot**)
- The wheels must not be inside the body group in the Outliner
- The body's pivot does not matter. The body joint goes at the center of the body's bounding box
- Optional parts (steering wheel, mirrors) must not be inside the body group either
- **Steering wheel:** no pivot prep needed. The rig measures the wheel's spin axis (however much the column is tilted) and the center of its rim from the mesh. Load only the wheel itself, not the column or dashboard
- **Side mirrors:** pivot on the hinge where the mirror meets the door (press **D** or **Insert** to move the pivot)
- **Lights:** any lights, glow meshes or groups. They may stay inside the body group (they then drive with the car). The rig only toggles their visibility, so lights outside the body won't follow the car. Their visibility must not be locked, keyed or connected

### How to use Plugin
1. Click the **Car Rigger** shelf button
2. Enter a **car name / prefix** (EX: ColeSpeedster)
3. Select the body mesh or group, then click **<<<** next to **body**
4. Set the **number of wheels**. Each wheel gets a row with a label, a **<<<** button and a **steers** checkbox
5. Load each wheel with its **<<<** button
6. Optionally load the **steering wheel**, **left mirror** and **right mirror** under **Optional Parts**. For **lights**, select one or more lights / glow meshes / groups and click **<<<**. The **x** button clears an optional box
7. Click **Build Car Rig**. The whole build is one undo step

### Wheel roll
- The wheels roll live while you drag or rotate the master in the viewport, or while keyed motion plays. It works like an odometer, adding up each step since the last update. Jumping between frames or scrubbing backward through a curve can therefore leave the wheels at a slightly different angle than playing from the start

### Controls
- **master_ctrl** (yellow circle with an arrow): moves and rotates the whole car. The wheels roll from how far the master moves along the car's own forward arrow, in any heading. One tire circumference gives one full revolution, and backing up rolls the other way. Sliding sideways or turning in place adds no roll
  - **Wheel Spin**: extra spin in degrees, added on top of the automatic roll
  - **Brake All**: brakes every wheel (see Brakes below)
  - **Lights On** (only when lights were loaded): shows or hides every loaded light object together. Objects you didn't load, like the headlight housings, stay visible
- **body_ctrl** (blue four-arrow curve above the roof): the body suspension. **Translate Y** lifts the body, **Rotate X** pitches it forward or backward, and **Rotate Z** rolls it side to side. Its pivot is at the center of the body, and the wheels stay on the road
- **wheel_ctrl** (orange circles): translate a single wheel. **Spin Offset** adds extra spin to that wheel only. **Wheel Radius** comes from the wheel's bounding box and drives the automatic roll. Edit it in the Channel Box if a wheel rolls too fast or too slow. **Brake** brakes that wheel only
- **steer_loc** (green locator in front of the car): slide it along X to steer. Centered is straight ahead
  - **Steering Wheel Multiplier** (Channel Box, default 8): how many times farther the interior steering wheel turns than the road wheels
- **L_mirror_ctrl / R_mirror_ctrl** (purple circles at the hinges): rotate to fold or adjust each mirror. They ride on the body

### Brakes
- **Brake** (on each wheel_ctrl) and **Brake All** (on the master) go from 0 to 1. The wheel uses whichever is higher
- 0 rolls freely, 1 holds the wheel at the angle it had when the brake came on, and 0.5 rolls at half speed
- Engaging the brake never snaps the wheel back to 0, and releasing it continues from the held angle. The wheel only adds the *change* in roll + Wheel Spin + Spin Offset, scaled by (1 - brake)
- Key the brake with stepped tangents to engage it on an exact frame. Jumping back to the timeline's first frame clears the brake history
- Like the roll, this is evaluated step by step, so play or scrub forward from the start for consistent results

### Outliner hierarchy
```
<prefix>_rig_grp
  <prefix>_wheelRoll_data              (hidden: Live Roll distance)
  <prefix>_master_ctrl_grp
    <prefix>_master_ctrl
      <prefix>_skeleton_grp
        <prefix>_root_jnt
          <prefix>_body_jnt            (body geometry, follows body_ctrl)
            <prefix>_steeringWheel_jnt (optional, follows steeringWheel_spin_grp)
            <prefix>_L_mirror_jnt      (optional, follows L_mirror_ctrl, same for R)
          <prefix>_<Label>_wheel_jnt   (wheel geometry, follows its spin_grp)
      <prefix>_wheel_ctrls_grp
        <prefix>_<Label>_wheel_ctrl_grp
          <prefix>_<Label>_wheel_ctrl
            <prefix>_<Label>_steer_grp (steering wheels only)
              <prefix>_<Label>_spin_grp
      <prefix>_body_ctrl_grp
        <prefix>_body_ctrl
          <prefix>_steeringWheel_grp          (optional, at the rim center, Z along the column)
            <prefix>_steeringWheel_spin_grp
          <prefix>_L_mirror_ctrl_grp          (optional, same for R)
            <prefix>_L_mirror_ctrl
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
  - **ValidateInputs / CheckGeo / MeasureWheel**: check the inputs before any node is created. CheckGeo rejects geometry used twice or nested inside another input
  - **BuildRig**: builds the master control, body control and joints, the wheel control/steer/spin groups and joints, then parents the geometry to the joints
  - **BuildWheelRollTracker**: builds the vectorProduct nodes that read the master's world position and forward direction, plus the live roll expression
  - **CreateFourArrowCurve**: the body suspension control's shape
  - **BuildWheelSpinExpression**: one expression per wheel that combines auto roll, Wheel Spin and Spin Offset, and holds the angle while braking
  - **BuildSteering**: builds the steering reference and locator, plus the expressions that turn the locator's offset into one steer angle
  - **MeasureSteeringWheel**: uses numpy to find the steering wheel's column axis (the direction its vertices spread the least) and its rim center
  - **BuildSteeringWheel**: the interior steering wheel's column and spin groups, driven by the steer angle times the multiplier
  - **BuildMirror**: one rotate-only control and joint per side mirror, parented to the body control
  - **ValidateLights / BuildLightsToggle**: check the loaded light objects, then add **Lights On** to the master and connect it to their visibility
#### GeoField
  - A name box with a **<<<** load button (and an **x** clear button for optional inputs)
#### MultiObjectField
  - A GeoField that loads every selected object, used for the lights
#### WheelRowWidget
  - One UI row per wheel: label, wheel, steers
#### CarRiggerWidget
  - Inherits from **QMayaWidget**, builds the tool window and adds or removes wheel rows when the wheel count changes

## Limb Rigger

<img src="./assets/screenCaptures/limbRiggerUI.png">

### How to Install
1. Download and extract full project folder
2. Keep project files together and place them in a safe location
3. Open **Maya** and select the shelf you want your tool button to appear on
4. Locate **install.mel** in the Project folder
5. Drag **install.mel** from your folder into Maya's viewport
6. Click the **Limb Rigger** shelf button to open the tool
### How to use Plugin
1. Open the tool using the **Limb Rigger** shelf button
2. Select three connected joints in order: **Root**, **Middle**, **End** (EX: Shoulder, Elbow, Wrist)
3. Click **<<<** to collect joints. Their names appear in the Joints field
4. Enter a unique **namebase** (EX: Left_Arm) to name the rig
5. Click **Rig Limb** to create the controls and group the rig under **nameBase**_rig_grp
6. Select the plus-shaped blend controller and change **ikfk_blend** in the Channel Box:
   
   0 = FK
   
   1 = IK

## General Code Structure of limbRigger.py

#### **Classes and Their Purpose**
#### LimbRiggerException
  - Inherits from Python's **Exception** and reports invalid joint selection 

#### LimbRigger
  - Stores the name base and selected joints, validates the joint chain, and builds the FK/IK controls, constraints, expressions, and rig group
#### LimbRiggerWidget
  - Inherits from **QMayaWidget**, builds the tool window, and connects its buttons and text fields to a **LimbRigger** instance. Displays selection errors in a message box

## Dependencies
#### **Class/Module**
#### maya.cmds(mc)
  - Imports Maya command module
  - Creates and edits Maya objects, attributes, groups, constraints, IK handles, and expressions
#### maya.OpenMaya.MVector
  - The MVector class, used to calculate vectors for positioning the pole vector and blend controls
#### mayaRiggingTools.core.mayaUtlities
  - The file is really named **mayaUtlities.py** (missing the second "i"), and the imports use that spelling
  - Provides helpers for checking parents, creating controllers, and reading or setting positions
#### mayaRiggingTools.core.mayaWidget
  - Provides the shared base class for the Maya tool window.
#### PySide6.QtWidgets
  - Imports the widget classes you can add to your window and the layouts that define how the window is laid out
#### importlib
  - Imports Python Library module
  - Re-executes/Re-Loads the imported mayaWidget module
#### numpy
  - Ships with Maya. Car Rigger uses it to measure the steering wheel's column axis and rim center
