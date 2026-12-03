I tested the Phase 1 automatic wheel roll. Update the existing rig so 

I can grab the master control in the viewport and move it forward or 

backward to roll the wheels automatically. 

  

- Use the existing master control's Translate Z as the input to the 

  current automatic wheel-roll calculation. Assume the car faces +Z 

  in its default orientation. 

- Let the master transform move the car. Remove the separate Travel 

  attribute from newly built rigs and remove its connection that 

  translates the car a second time. Reuse any existing groups still 

  needed by the rig. 

- Keep the per-wheel radius calculation, the manual Wheel Spin offset, 

  and the ability for the front wheels to spin while steered. 

- Keep this change within Phase 1. Test that positive and negative 

  Translate Z roll the wheels in opposite directions, that the car 

  moves only once, and that scrubbing keyed Translate Z updates the 

  wheels. Tell me whether I need to rebuild my existing rig in Maya