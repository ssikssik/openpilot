# 2026-12-07 carrot-dev synchronization decisions

- Merge `upstream/joongyu01/carrot-wip-dev` at `992f6a1055bfdd3d5513e22d8495d248c86095d0`; its wip parent is `abbe9fa525cbd420188f91623fd11580698d7dac`.
- Preserve current user CarState field ordinals, including `paddlePause @120` and appended EV4/navigation fields. Do not renumber existing serialized fields to match the contributor branch.
- Apply the saved carrot-dev navigation policy: retain EV4 fallback without POSITION and existing section cancellation, route-exit and merge-ignore behavior. Exclude the contributor's new always-hold section cap when average control is OFF; retain explicit OFF/ON regressions and adapt the added multi-step test to this branch policy.
- Preserve the user's rear-gap/BSD and unverified-lamp lane-admission checks. The contributor's dashed/tunnel condition already follows them; do not remove the preceding guards.
- Keep Joongyu Kick modes 0..3 and retired host-SPAS bits reserved/unset. Import the accepted-TX gate before SPAS piggyback queuing and its native regressions; rejected DLC/relay/allowlist frames must not enter a delayed queue.
- Retain the retired-bit invariance regression alongside the new contributor safety cases. Restore UDS constants used by existing diagnostic/tests without adding a sender.
- Apply the contributor's APRK diagnostic conflict cleanup for the retired host selector; active Kick/stalk/steering owners still block the probe. Update localized explanations.
- Preserve current user DBC/RX additions, stock EV4 steering limits, persistent DM OFF, HUD/models, volume and Orin support. No device settings, services, firmware or vehicle CAN were changed.

Desktop checks do not establish physical vehicle behavior or firmware validation. Linux-only native packet-ABI cases are reported as skips on this host.
