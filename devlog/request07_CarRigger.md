Update my existing Maya Car Rigger plug-in with these two changes. 

Inspect the current UI and build code first, then make targeted edits. 

  

1. Remove brake mesh setup and keep Brake All 

  

Remove the brake mesh inputs from the UI and the build logic that 

assigns, parents, or constrains brake meshes. Leave the original 

brake geometry in the Maya scene untouched. 

  

Brake All already exists. Keep the existing control and how it works. 

If the control currently depends on a brake mesh being assigned, 

remove that dependency so it still controls all road wheels when 

the rig is built without brake meshes. 

  

2. Add an optional Lights On control 

  

Add an optional Lights input to the build UI. Let me load one or 

more selected Maya lights, meshes, or groups. When I assign objects, 

add one keyable Lights On toggle to the existing master control. 

It should show or hide all assigned objects together. Only affect 

the objects I assign so I can toggle the lights or glow meshes 

while keeping the headlight housings visible. 

  

If I leave the Lights input empty, build the rig normally and omit 

the Lights On toggle. 

  

Keep the existing master movement, wheel roll, steering, and body 

suspension working. Check that the rig builds without brake mesh 

inputs, Brake All still works, and the Lights On toggle works on 

multiple assigned objects. Also check that the rig builds with 

no lights assigned. 

  

List the files you changed, state which checks you actually ran in 

Maya, and tell me whether I need to rebuild my current rig
