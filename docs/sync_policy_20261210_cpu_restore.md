# 2026-12-10 CPU placement restoration

- Merge upstream 94c18aa77129: selfdrived returns to core6/FIFO53. Keep this branch runtime otherwise unchanged and do not restore retired navigation behavior.
- The existing generated Hyundai DBC had message-order differences from its current generator. Parsed message/signal definitions before regeneration and current generator output compare equal: zero removed, added or changed messages. Recompose only this generated file to match the current branch source byte-for-byte; no definitions are imported from another branch.
- CPU/UI/manager and ATC audio checks pass (55, with 7 Linux scheduling cases skipped). CAN basic-signal, SPAS admission, handover and speed-camera checks pass (246). No vehicle install, process restart, sysfs operation, CAN send or driving validation.
