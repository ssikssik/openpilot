# 2026-12-10 BVM and Bluetooth OBD integration

- Merge Joongyu f75cfda4b, including its Bluetooth daemon syntax repair. Retain current carrot-dev navigation, EV4 stock steering limits, DM, models and HUD behavior.
- Preserve all existing receive definitions. Recompose the Hyundai generated DBC from the merged generator source; add BVM_VIEW once and retain the existing APRK_DIAG_RESP definition once. Regenerate web assets from the merged source rather than choosing a whole generated file.
- Keep existing Bluetooth input regressions and add the incoming BVM action tests. The RFCOMM socket fixture supplies Linux-only constants on macOS; application code and actual transport semantics are unchanged by that test adjustment.
- Stock BVM reception is optional and size-checked. Remote BVM toggles remain runtime-only, yield to the stock display and do not alter saved mappings or steering limits. Paired SPP OBD support preserves explicit dongle selection.
- Update Korean/English branch guides for the existing BVM/OBD behavior. PIN pairing details remain in the localized Bluetooth UI. No setting key, default or range is added; branch-only Lab settings are not introduced into the upstream WIP-generated Wiki catalog.
- Offline validation: 454 Python checks (including actual Bluetooth daemon input loop, BVM/SPAS/controller, OBD and Wiki generator tests); 872 web checks; changed Python syntax; exact generated Hyundai DBC match; web bundle regeneration. No vehicle installation, radio operation, CAN transmission or road validation.
