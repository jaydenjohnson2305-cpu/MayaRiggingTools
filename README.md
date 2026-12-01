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
