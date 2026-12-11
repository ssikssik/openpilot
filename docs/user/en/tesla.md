# Tesla Vehicle Integration

This branch removes Tesla automatic speed-wheel, CAN red-light stopping, automatic turn-signal, lane-lamp, and CAN wake settings.

On supported Tesla Model 3 and Model Y vehicles, carrotpilot reads vehicle speed, steering state, accelerator input, and brake input from CAN. The harness must match the model year and vehicle hardware. Control is not allowed when a required CAN message is invalid.

## Brake-input compatibility

Some older vehicles transmit the `0x39D` iBooster status message, but this message is absent on some vehicles, including the refreshed Model Y. carrotpilot uses the driver-brake state in `0x145 ESP_status`, which is common across the supported vehicles.

The same signal is used by both layers:

- Vehicle state determines whether the driver is pressing the brake pedal.
- Panda safety independently monitors the brake input and clears control permission when the driver presses the brake while moving.

The former behavior could repeatedly report `0x39D IBST_status not valid` and make `canValid` false because it required a message that the newer vehicle does not transmit. If `0x145` is also absent or has an invalid counter, checksum, or frequency, check the harness and CAN wiring and provide a drive log that includes a brake-pedal press.

> This change does not alter how braking is commanded. It standardizes the CAN source used to detect the driver's brake input.

## Cooperative steering and tire pressure

Cooperative steering blends the driver's steering torque with the planned angle, ramps steering back in on engagement, and removes excess override when an angle limit is reached. Existing EPS override and steering-angle limits still apply.

When the vehicle bus supplies tire-pressure data, the four tire readings are available to the display. A sensor's unavailable value is shown as unavailable rather than as a pressure reading.

<a id="engagement-and-standstill"></a>
## Engagement and standstill

With the vehicle CAN extension, a three-finger contact on the infotainment screen toggles `AlwaysLateral` between 0 and 1, applied live on the next control update. Release before the next contact; holding or duplicate press events do not toggle repeatedly. The shortcut no longer changes Experimental/Chill mode or requires `ExperimentalModeConfirmed`. The existing initialization default and saved values are preserved.

OFF removes only cruise-independent lateral permission: steering can still operate while driving control is active. This gesture is not an emergency disengagement or a longitudinal-control switch.

Tesla standstill detection uses the vehicle's ESP signal independently of the stock cruise state. Supported Tesla vehicles can steer at true standstill when driving control is active, or when `AlwaysLateral` is enabled in a forward-driving gear and lateral control is already on. Steering faults and the lateral-enable switch still block steering; minimum steering-speed limits still apply while moving.

Normal stock TACC operation is not treated as an Autosteer conflict. Where the vehicle provides its Autosteer setting, Autosteer or FSD must remain disabled. Existing steering-conflict checks still apply. A continuously idle stock ACC state no longer repeatedly cancels a new stalk engagement; a real transition from active or holding ACC to a cancel state is still forwarded briefly.
