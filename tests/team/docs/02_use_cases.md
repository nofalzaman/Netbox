# 02 - Use cases (browser end-to-end; 2 per member, each >=2 alternative and >=2 exception flows)
Owner split: UC-1, UC-2 -> Aoun; UC-3, UC-4 -> Nofal (automation drafted by Claude; Aoun runs/validates UC-1/UC-2 on his machine).

## UC-1 Create a rack (FR-01..06, BR-1, BR-4, BR-6)
Actor: technician. Pre: logged in; site "SQE Test Site" exists; rack name unused. Post: rack persisted, device_count 0, listed at /dcim/racks/.
Main: 1 Open Racks > Add. 2 Enter name, choose site, u_height=12, status Active. 3 Submit. 4 Success banner "Created rack ..."; detail page shows 12U, 0 devices.
Alt-A1: use u_height=1 (lower limit) -> success. Alt-A2: use u_height=100 (upper limit) -> success. Alt-A3: create via "Add and add another".
Exc-E1: u_height=101 -> form error on height field, no rack created. Exc-E2: name empty -> required error. Exc-E3: auditor opens Add page -> 403/permission denied, no Add button shown.

## UC-2 Mount a 2U server in a rack (FR-07..11, BR-2, BR-5)
Actor: technician. Pre: empty 12U rack; Server-2U type; role Server. Post: device saved with rack, position, face; units occupied in rack elevation.
Main: 1 Open Devices > Add. 2 Fill name, role, type, site, rack, face=Front, position=10. 3 Submit. 4 Confirmation; rack elevation shows U10-U11 occupied.
Alt-A1: position=11 (top edge) -> success. Alt-A2: position=1 (bottom) -> success. Alt-A3: choose rear face (full depth) -> success, both faces blocked.
Exc-E1: position U12 -> error "U12 is already occupied or does not have sufficient space to accommodate this device type: Server-2U (2.0U)", device not saved, rack unchanged. Exc-E2: position taken after the form was opened (stale form) -> same error, original device unchanged. Exc-E3: no face selected -> "Must specify rack face when defining rack position." Exc-E4 (position 1.25) is not reachable from the browser - the Position list only offers 0.5U steps - so it is tested at unit/API level only.
Usability variant (UC-2 keyboard test): Tab order Name -> Role -> Device type -> ... -> Rack -> Face -> Position -> Save, Enter submits.

## UC-3 Relocate or unmount a device (FR-12, BR-3 state change)
Actor: technician. Pre: server mounted at U10. Post: new position or none; old units free.
Main: edit device, set position=5, save; elevation shows U5-U6, U10-U11 free.
Alt-A1: clear position (rack-only) -> S1. Alt-A2: remove rack -> S0 (also clear position/face). Alt-A3: move to overlapping own units (U9, overlaps itself) -> allowed (exclude self).
Exc-E1: move onto occupied U -> 400, unchanged. Exc-E2: a raw API write setting rack=null while keeping position is rejected (API_X_015); the UI prevents this inconsistent state by clearing dependent placement values when the rack is removed. Exc-E3: auditor edit -> denied.

## UC-4 Resize rack and audit occupancy (FR-13, FR-14, BR-1, BR-4)
Actors: technician (resize), auditor (audit). Pre: rack with server at U11-U12.
Main: technician edits u_height 12->14, saves; auditor opens rack and sees elevation 14U with server in place.
Alt-A1: auditor views rack list filtered by site. Alt-A2: auditor views front vs rear elevation. Alt-A3: technician sets u_height to exactly 12 (no change, minimum for device) -> OK.
Exc-E1: technician reduces to 11 -> "Rack must be at least 12U tall". Exc-E2: auditor attempts edit -> denied. Exc-E3: u_height=0 -> validation error.
