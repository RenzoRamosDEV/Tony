# Spec Delta

## MODIFIED Requirements

### Requirement: Honest device selection
Selecting an audio device from `voice.input_device` or `voice.output_device` SHALL only match devices that can serve the requested kind (input devices for input, output devices for output). A name SHALL match exactly first, then ignoring case and surrounding whitespace. When the configured device is not found, the default device of that kind SHALL be used. A `null` device SHALL select the default device.

#### Scenario: Missing output device
- **WHEN** `voice.output_device` is "Foo" and no output device named "Foo" exists
- **THEN** the default output is used

#### Scenario: Device of the wrong kind
- **WHEN** `voice.output_device` names an input-only device
- **THEN** it does not match and the default output is used

#### Scenario: Case difference
- **WHEN** `voice.input_device` is "usb mic" and the device is called "USB Mic"
- **THEN** that device is used

## REMOVED Requirements

### Requirement: Device discovery does not block the core loop
**Reason**: The `list_devices` command and the `audio_devices` event had one sender and one reader, the «Ajustes» device picker removed by `simple-chat-ui`; no page, CLI command or core component sends or reads them now.
**Migration**: Set `voice.input_device` / `voice.output_device` in `config/tony.yaml` (device names as shown by the system sound settings, or `null` for the default) and restart the app.

### Requirement: Concurrent discovery requests share one query
**Reason**: Device discovery is removed together with the `list_devices` command.
**Migration**: None needed beyond "Device discovery does not block the core loop".

### Requirement: Late discovery results are dropped
**Reason**: Device discovery is removed together with the `list_devices` command, so no late result can exist.
**Migration**: None needed beyond "Device discovery does not block the core loop".
