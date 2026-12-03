Help me build Car Rigger, a beginner-friendly Maya Python plug-in for my 

rigging class. It should generate joints and animation controllers for a 

modular car rig that can be used to animate simple vehicle motion. 

  

Start by inspecting the files in my workspace. If I already have a class 

plug-in or starter code, follow its registration, UI, and naming patterns. 

Use maya.cmds for scene operations and keep the Python readable enough that 

I can explain it in class. Tell me which files you plan to change and why, 

then implement Phase 1 only. Wait for me to test it in Maya before starting 

Phase 2. 

  

USER INPUTS 

  

- Car name or rig prefix. 

- Car body mesh or group. This includes parts that move with the body, 

  such as the hood, seats, and headlights. 

- Number of wheels. Create one input row per wheel. 

- For each wheel, let me load a mesh or group from the Maya selection, 

  assign it a label such as Front Left, and mark whether it steers. 

- In Phase 2, add optional inputs for the interior steering wheel, 

  left and right side mirrors, and brake meshes. 

  

The plug-in should create the master control. I should only have to 

supply the body and wheel geometry to build the first version. My first 

test vehicle is a four-wheel Cole Speedster with front-wheel steering, 

but the code should create wheels from the input rows so it can handle 

other wheel counts. 

  

PHASE 1 — CORE RIG 

  

1. Master control 

   Create a master control that translates and rotates the whole car. 

   Every rig component should follow it. 

  

2. Body suspension control 

   Create a body joint and control that can lift, pitch, and lean the 

   body while the road wheels stay in place. Keep the wheel controls 

   outside the body control's hierarchy. 

  

3. Wheel joints and spin 

   Create a joint for each wheel at its hub pivot. Give each wheel its 

   own spin transform. Add a keyable Wheel Spin attribute that drives 

   the wheels. Use manual spin for this phase. 

  

4. Locator-driven steering 

   Create a steering locator in front of the car. The animator moves 

   it sideways like a knee locator. Centered means straight ahead. 

   Left and right produce matching steering angles on the wheels 

   marked as steerable. 

  

   Use a shared steering reference at the center of the front axle. 

   Calculate the angle from the locator's horizontal direction in 

   master-control space. The locator and steering reference should 

   follow the master so the angle stays consistent when the entire car 

   turns. Use one steering angle for all steerable wheels. 

  

   Give each steerable wheel a steer group at its hub. Put its spin 

   group underneath the steer group so it can spin while turned. 

  

5. Build and validate 

   Add a Build Car Rig button. Before creating nodes, check that the 

   body and wheel inputs exist and that a wheel is not assigned twice. 

   Use the supplied mesh pivots for the wheel hubs and preserve the 

   geometry's starting positions. Group the build into one Maya undo 

   operation. Explain the car's assumed up and forward axes and how I 

   should prepare the mesh pivots. 

  

PHASE 2 — OPTIONAL COMPONENTS 

  

- Interior steering wheel: Drive its rotation from the same steering 

  angle as the road wheels. Add an adjustable multiplier so the 

  interior wheel can rotate farther than the road wheels. 

- Side mirrors: Create a pivot control for each supplied mirror so it 

  can be adjusted independently. Parent the controls to the body. 

- Brake meshes: If supplied, have them follow the relevant wheel's 

  steering without inheriting tire spin. 

- Brake controls: Add a simple keyable way to hold a wheel's spin 

  during braking. First explain how you would handle this with manual 

  wheel spin so engaging the brake does not snap the wheel back to zero. 

  

AFTER PHASE 1 

  

Show me how to load the plug-in and build the rig in Maya. Explain the 

Outliner hierarchy and which code creates the UI, builds the joints and 

controls, and connects steering. Give me short manual tests for master 

rotation, body tilt, wheels spinning while steered, and a rig with a 

different wheel count. Be clear about anything you could not test in Maya. 