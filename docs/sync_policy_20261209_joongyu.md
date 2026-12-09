# 2026-12-09 Joongyu integration policy

- Preserve the deployed CarState ordinals, including paddlePause@120 and the existing navigation/power fields. Do not adopt upstream ordinal reshuffling.
- Preserve this branch's freeway/city pre-lane progress, crossing tracking and multi-lane count reset behavior.
- Keep the 85% Jetson status and C/J temperature row, with no CAN badge. Integrate GPS calibration and OBD panels below the lowest visible badge.
- Keep branch-specific ej/Lab settings and update setting test totals to the actual 295-entry catalogue.
- Retain signal-road fixture source dictionaries and add canValid to the fixture as required by the merged policy.
- Preserve permanent DM disable, stock EV4 steering bounds, existing native-model selections and EV4 navigation fallback. No vehicle installation or CAN transmission is part of this merge.

- WIP c3e50706f ADASIS inputs are composed after the existing speed policies; retain dev's POSITION-missing EV4 section fallback unchanged.
- Keep dev's VehicleNaviAtcControl key and saved default-off state rather than adopting the lower-priority VehicleNaviRouteDrive rename. New descriptions refer to this existing key.
- Append vehicleNaviTurnSource@144 without changing prior field numbers. Native Bluetooth KickOutput remains disabled by this branch's existing flag; do not activate an alternate CAN output.

- Exclude Joongyu section_held behavior when VehicleNaviSectionAvgControl is OFF: dev explicitly retains its prior release behavior and EV4 fallback. Four existing section-toggle regressions exposed the automatic semantic conflict; keep their expectations unchanged.

- Adapt incoming OBD tests to the user's hidden onroad DM preview and temperature-only badges. Track the shared runtime-badge bottom before drawing OBD/GPS.
- Narrow the existing import guard to raylib factory unions (unsafe); ordinary builtin int|None is valid and retained.
