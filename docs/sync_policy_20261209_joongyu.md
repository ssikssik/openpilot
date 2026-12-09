# 2026-12-09 Joongyu integration policy

- Preserve the deployed CarState ordinals, including paddlePause@120 and the existing navigation/power fields. Do not adopt upstream ordinal reshuffling.
- Preserve this branch's freeway/city pre-lane progress, crossing tracking and multi-lane count reset behavior.
- Keep the 85% Jetson status and C/J temperature row, with no CAN badge. Integrate GPS calibration and OBD panels below the lowest visible badge.
- Keep branch-specific ej/Lab settings and update setting test totals to the actual 295-entry catalogue.
- Retain signal-road fixture source dictionaries and add canValid to the fixture as required by the merged policy.
- Preserve permanent DM disable, stock EV4 steering bounds, existing native-model selections and EV4 navigation fallback. No vehicle installation or CAN transmission is part of this merge.
