
I tested my Phase 1 Car Rigger in Maya and found two issues. Update 

the existing plug-in to fix both. Inspect the current build code first 

and reuse the master control, wheel setup, and body joint where possible. 

  

1. Fix automatic wheel roll when the master is rotated 

  

I want to rotate and move the car with the same master control. Right 

now, wheel roll only reads Translate Z. When I turn the car 45 or 90 

degrees and drag it forward along its new heading, the wheels slide or 

stop spinning. 

  

Calculate wheel roll from how far the master actually moves along the 

car's horizontal forward direction. Use the change in world position 

across X and Z and project it onto the car's forward direction for each 

sampled interval. Accumulate that signed distance and convert it to 

wheel rotation using each wheel's existing radius. 

  

- Forward and backward movement should roll the wheels in opposite 

  directions. Sideways movement and rotation in place should add zero roll. 

- Keep the manual Wheel Spin offset and make sure the front wheels can 

  still spin while steered. 

- The master should remain the control I drag to move the car. I should 

  not need a separate Travel control. 

- Preserve live wheel roll while dragging if it can work reliably. 

  For keyed motion, make sure scrubbing or jumping between frames gives 

  consistent results. If that requires baking, add a Bake Wheel Roll 

  button and explain which behavior is live and which requires baking. 

  

2. Add the missing Body Suspension control 

  

The Phase 1 build did not give me a visible body control. Create it 

through the existing Build Car Rig button. Use the attached image as 

a reference for the shape. 

  

- Make one selectable NURBS curve with four arrows pointing forward, 

  backward, left, and right. Display it horizontally above the car. 

- Offset the curve shape above the roof and keep the actual pivot 

  inside the chassis so the body tilts around the car's center. 

- Give it three keyable channels for vertical lift, forward/backward 

  pitch, and side-to-side roll. Use the existing rig's axis conventions. 

- Have it follow the master and drive the body joint or group. Keep 

  the road wheels outside the body control's hierarchy so they stay 

  planted when I lift, pitch, or lean the body. 

  

Keep both fixes within Phase 1. Test forward travel at 0, 45, and 90 

degrees, plus reverse travel, sideways movement, and rotation in place. 

Then turn the master 45 degrees and verify that the suspension control 

follows it and still lifts and tilts the body in the car's local axes 

with the wheels planted. 

  

List the files you changed, tell me whether I need to rebuild my current 

rig, and state which checks you actually ran in Maya. Then stop and 

wait for my feedback