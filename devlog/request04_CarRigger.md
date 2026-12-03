Phase 1 of Car Rigger is already implemented. Update the existing code 

to add automatic wheel roll. Inspect how the master control, wheel spin 

groups, and steering are currently wired, then make the smallest changes 

needed. Reuse the existing UI and rig structure. 

  

- Add a keyable Travel attribute to the existing master control. Changing 

  Travel should move the whole vehicle along its local forward axis. 

  Rotating the master should set the direction of travel. 

- Use Travel to drive each wheel's existing spin group based on that 

  wheel's radius. One tire circumference of travel should produce one 

  full revolution. Negative travel should roll the wheels backward. 

  Check that wheels on both sides spin in the correct direction. 

- Reuse radius data if the rig already has it. Otherwise, add an editable 

  radius to each existing wheel row in Maya scene units. Use the existing 

  wheel list so the feature works with different wheel counts. 

- Keep the existing manual Wheel Spin attribute as an additive offset. 

  The front wheels should still roll while steered. Automatic roll should 

  update when I edit Travel or scrub its keyframes on the timeline. 

  

Keep this update in Phase 1. Implement straight-line forward and backward 

travel only. Leave brakes, the interior steering wheel, side mirrors, 

and curved-path wheel roll for Phase 2. 

  

After editing, list the files you changed and tell me whether I need to 

rebuild my existing rig in Maya. Give me quick checks for forward and 

reverse roll, one full revolution, and rolling while steered. State what 

you tested, then stop and wait for my Maya feedback