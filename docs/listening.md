# How it listens
<!-- agent-hint
covers: the steps of the recognition loop, sleep, mute, reload and the known limits
source: mycroft_classic_listener/listener.py, mycroft_classic_listener/mic.py, mycroft_classic_listener/service.py
generated: no
verify: python3 docs/check_examples.py
see: configuration.md, bus-messages.md
-->

This page tells you what the listener does with the sound from the microphone.
Read it to set up sleep and mute, or to find why the listener does not answer.

## One phrase

1. The listener measures the noise level of the room for one second.
2. It gives each audio chunk to the wake word plugin, and asks for a detection about every 0.2 seconds.
3. On a detection, it emits `recognizer_loop:wakeword`.
4. If `confirm_listening` is true, it mutes the microphone, plays a sound and unmutes.
5. It emits the record start message and records the phrase.
6. It emits the record end message.
7. The STT plugin transcribes the phrase. The listener makes the text lowercase and emits `ovos.utterance.handle`.

A streaming STT plugin receives the audio while the listener records it.

The recording stops in one of these conditions:

- more than 0.5 seconds of loud audio came in, and then the level stayed low for more than 0.25 seconds
- not enough loud audio came in, and the quiet time passed `recording_timeout_with_silence`
- the recording reached `recording_timeout`

The listener does not use the transcript of a recording shorter than 0.5 seconds.

## STT errors

| Result of the STT plugin | Message | Error sound |
| :--- | :--- | :--- |
| Text | `ovos.utterance.handle` | no |
| Empty text | none | no |
| No result (`None`) | `mycroft.speech.recognition.unknown` | no |
| Connection error of `requests` | `enclosure.notify.no_internet` | yes |
| Other request error | none | yes |
| Other error | `mycroft.speech.recognition.unknown` | yes |

The default plugin `ovos-stt-plugin-server` catches its request errors and returns no result.
With that plugin, a network failure gives `mycroft.speech.recognition.unknown` and no error sound.

The listener loads one STT plugin and does not read `stt.fallback_module`.

## Wake word fallback

The listener loads one wake word, the entry that `listener.wake_word` names.
If its plugin fails to load, `ovos-plugin-manager` tries the entry that `fallback_ww` names.
The stand-up word uses the same rule.
If no entry of the chain loads, the listener logs `Audio service failed to launch`.

## Sleep

The message `ovos.listener.sleep` puts the listener to sleep.
The message `recognizer_loop:wake_up` wakes it.
While it sleeps, it emits no utterance.
A streaming STT plugin still receives the audio of each recording.
It gives the phrase after the wake word to the plugin of `stand_up_word`.
The stand-up word does not work: see [Limits](#limits).

## Mute

Each `mycroft.mic.mute` adds one mute request, and each `mycroft.mic.unmute` removes one.
The microphone opens when no request is left.
The message `mycroft.stop` removes all requests.

If `listener.mute_during_output` is true, audio output also adds and removes a request.
The `ovos-config` value is false, so the microphone stays open while the device speaks.

The message `ovos.mic.listen` starts a recording without the wake word.

## Configuration changes

Each second, the loop compares the `listener`, `hotwords`, `stt` and `opt_in` sections with the loaded values.
If they differ, it loads the plugins and the microphone again.
The listener starts no file watcher and no bus handler for configuration.
Restart it after you edit `mycroft.conf`.

## Limits

**The stand-up word does not wake the listener.**
The listener calls `found_wake_word()` of the plugin with the audio as an argument.
The wake word interface of `ovos-plugin-manager` takes no argument, so the call raises an error.
The error stops the thread that runs STT.
To prevent this, send `recognizer_loop:wake_up` to a sleeping listener before anyone says the wake word and before a service sends `ovos.mic.listen`.
If the thread stopped, restart the listener.
See [issue #37](https://github.com/OpenVoiceOS/mycroft-classic-listener/issues/37).

**Set a `threshold` in the wake word entry for Vosk and wakeforge.**
The listener adds `phonemes` and `threshold` to the entry of `wake_word` when the entry has none.
It takes the values from `listener.phonemes` and `listener.threshold`, which are unset by default.
The entry then holds a null `threshold`.
The Vosk plugin fails when it scores a transcript, and the recording thread stops.
The wakeforge plugin fails to load.
[Configuration](configuration.md#wake-word-entries) has an example.
See [issue #38](https://github.com/OpenVoiceOS/mycroft-classic-listener/issues/38).

**The confirmation sound needs an audio player.**
Without a player, the thread that records stops after the wake word.
Install a player, set `play_wav_cmdline`, or set `confirm_listening` to false.
See [issue #39](https://github.com/OpenVoiceOS/mycroft-classic-listener/issues/39).

**An STT load error does not stop the process.**
The log shows `Starting producer/consumer threads for listener failed.`
The process stays alive and does not listen.

**Microphone errors.**
The listener restarts the microphone after a read error.
After 20 restarts in sequence, it stops the recording thread.

---
[← Prev](index.md) · [Home](index.md) · [Next →](configuration.md)
