# 2026-12-11 route preview policy

- Merge Joongyu aa41cafd9271 first, retaining the established carrot-dev camera/bump compensation and the existing apply_ci timing boundary. The remaining conflicts are equivalent fixture formatting.
- Merge upstream dfcb8ec001c2 ancestry, but exclude its fixed five-second route-turn preview under the standing user policy preserving carrot-dev curve/ramp/fork navigation. Retain the existing backward speed-profile output and original setting explanations. Do not add an unused preview helper, its dedicated tests or CI registration.
- The other maintained WIP-policy branches receive the upstream preview independently. This exception must not be removed by a later clean automatic merge.
- Preserve existing steering, permanent DM, HUD, model, CAN and DBC behavior. Offline validation is not real-vehicle validation; no device operation is performed.

## Follow-up geometry replacement (4f5d82ffa062)

- Retain the established dev navigation exception. Exclude the new RouteGeometry estimator, distance-domain braking/release replacement, fixed preview, their CI entries and setting descriptions. Keep existing camera/bump compensation, fine-chord route calculations and source behavior. Execution code and the setting catalog remain identical to origin/carrot-dev for this sync.
- Merge source ancestry with this explicit policy record; do not restore this excluded behavior through a later clean merge. WIP-policy branches adopt it independently.
