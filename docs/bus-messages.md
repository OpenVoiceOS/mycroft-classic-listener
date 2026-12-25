# Bus messages
<!-- agent-hint
covers: the messagebus topics that the listener handles and emits
source: mycroft_classic_listener/service.py, mycroft_classic_listener/listener.py, mycroft_classic_listener/mic.py
generated: no
verify: python3 docs/check_examples.py
see: listening.md
-->

This page lists the messagebus topics of the listener, for skill and service authors.
Some topics have an `ovos.*` name and a legacy name.
`ovos-bus-client` sends both names by default.

## Handled

| Topic | Legacy name | Name in the code | Effect |
| :--- | :--- | :--- | :--- |
| `ovos.listener.sleep` | `recognizer_loop:sleep` | `SpecMessage.LISTENER_SLEEP` | Puts the listener to sleep. |
| `recognizer_loop:wake_up` | | `recognizer_loop:wake_up` | Wakes the listener. |
| `mycroft.mic.mute` | | `mycroft.mic.mute` | Adds one mute request. |
| `mycroft.mic.unmute` | | `mycroft.mic.unmute` | Removes one mute request. |
| `mycroft.mic.get_status` | | `mycroft.mic.get_status` | Asks for the mute state. |
| `ovos.mic.listen` | `mycroft.mic.listen` | `SpecMessage.MIC_LISTEN` | Records without the wake word. |
| `ovos.audio.output.started` | `recognizer_loop:audio_output_start` | `SpecMessage.AUDIO_OUTPUT_STARTED` | Mutes, if `mute_during_output` is true. |
| `ovos.audio.output.ended` | `recognizer_loop:audio_output_end` | `SpecMessage.AUDIO_OUTPUT_ENDED` | Removes that mute request. |
| `mycroft.stop` | | `mycroft.stop` | Removes all mute requests. |

The listener also handles `open`, a local event of `MessageBusClient`.
The client raises it when it connects to the messagebus.
If it connects after the listener registers its handlers, the listener emits `enclosure.reset`.
Do not send `open` as a bus message: the handler takes no message and fails.

## Emitted

| Topic | Legacy name | Name in the code | When | Data |
| :--- | :--- | :--- | :--- | :--- |
| `recognizer_loop:wakeword` | | `recognizer_loop:wakeword` | The plugin detects the wake word. | `utterance` (the entry name), `session` |
| `ovos.listener.record.started` | `recognizer_loop:record_begin` | `SpecMessage.LISTENER_RECORD_STARTED` | A recording starts. | none |
| `ovos.listener.record.ended` | `recognizer_loop:record_end` | `SpecMessage.LISTENER_RECORD_ENDED` | A recording ends. | none |
| `ovos.utterance.handle` | `recognizer_loop:utterance` | `SpecMessage.UTTERANCE` | STT returns text. | `utterances`, `lang`, `session` |
| `mycroft.speech.recognition.unknown` | | `mycroft.speech.recognition.unknown` | STT gives no result, or raises an error that is not a `requests` error. | none |
| `enclosure.notify.no_internet` | | `enclosure.notify.no_internet` | STT raises a connection error. | none |
| `ovos.listener.awoken` | `mycroft.awoken` | `SpecMessage.LISTENER_AWOKEN` | The stand-up word wakes the listener. This path fails: see [Limits](listening.md#limits). | none |
| `mycroft.mic.get_status.response` | | `response` | A reply to `mycroft.mic.get_status`. | `muted` |
| `enclosure.reset` | | `EnclosureAPI.reset` | The bus client connects to the messagebus after the listener registers its handlers, for example on a reconnection. | none |

The record, awoken, unknown and no-internet messages have this context: `client_name` is `mycroft_listener`, and `source` is `audio`.
The utterance message also has `destination` with the value `skills`.
The listener gives `recognizer_loop:wakeword` no context.

## Service status

The listener reports its status with the process name `speech`.
It answers `mycroft.speech.is_alive` and `mycroft.speech.is_ready`.
It reports ready before the STT plugin loads.

---
[← Prev](configuration.md) · [Home](index.md)
