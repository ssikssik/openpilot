# 2026-12-09 Bluetooth integration

- Integrate Joongyu 6c90d97b9 device-purpose selection, explicit OBD address, disconnect and delete UI. Preserve original default-off state and do not select a live device.
- Preserve current CarState ordinals, including paddlePause@120 and vehicleNaviTurnSource@144, rather than adopt upstream ordinal migration.
- Keep user-specific lane-change and steering menu entries and persistent ATC key. Keep ATC first, Lab visible and all user features.
- Rebuild conflicted generated tools bundle and asset manifest from the composed source using locked esbuild 0.28.1.
- Keep the original section-control release/fallback and C/J temperature/hidden DM policy; no navigation or HUD runtime replacement is needed for this update.
