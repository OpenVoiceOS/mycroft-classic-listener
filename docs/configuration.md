# Configuration
<!-- agent-hint
covers: each mycroft.conf key that the listener reads, with its default
source: mycroft_classic_listener/listener.py, mycroft_classic_listener/mic.py, mycroft_classic_listener/service.py
generated: no
verify: python3 docs/check_examples.py
see: listening.md
-->

This page lists the keys of `mycroft.conf` that the listener reads.
The column "Code default" is the value that the code uses when the key is absent.
The column "`ovos-config`" is the value in the default `mycroft.conf` of `ovos-config`, which `ovos-config` loads below your file.

## Keys under `listener`

| Key | Code default | `ovos-config` | Effect |
| :--- | :--- | :--- | :--- |
| `wake_word` | `"hey mycroft"` | `"hey_mycroft"` | The name of the `hotwords` entry for the wake word. |
| `stand_up_word` | `"wake up"` | `"wake_up"` | The name of the `hotwords` entry for the stand-up word. |
| `sample_rate` | none | `16000` | The sample rate of the microphone in Hz. |
| `device_index` | none | unset | The PyAudio index of the input device. |
| `device_name` | none | unset | A regular expression that matches the start of the device name. The listener reads it when `device_index` is unset or 0. |
| `mute_during_output` | none | `false` | Mutes the microphone during audio output. |
| `recording_timeout` | `10.0` | `10.0` | The maximum length of one recording in seconds. |
| `recording_timeout_with_silence` | `3.0` | `3.0` | The maximum quiet time in seconds when no speech came in. |
| `multiplier` | none | `1.0` | A factor on the energy threshold that marks audio as loud. It must have a number. |
| `energy_ratio` | none | `1.5` | The energy threshold follows the quiet level multiplied by this factor. It must have a number. |
| `overflow_exception` | `false` | unset | When true, an input buffer overflow restarts the wait for the wake word. |
| `save_utterances` | `false` | `false` | Writes each recording to `<save_path>/mycroft_utterances/`. |
| `record_wake_words` | `false` | `false` | Writes each wake word detection to `<save_path>/mycroft_wake_words/`. |
| `save_path` | `gettempdir()` | unset | The folder for the two keys above. It must exist. |
| `phonemes` | none | unset | A value for the `wake_word` entry, if that entry has no `phonemes`. |
| `threshold` | none | unset | A value for the `wake_word` entry, if that entry has no `threshold`. |
| `wake_word_upload.url` | none | `""` | Must be present, and the default `mycroft.conf` sets it. It has no effect: the listener uploads no audio. |
| `wake_word_upload.disable` | none | `true` | Must be present, and the default `mycroft.conf` sets it. The listener uploads no audio with any value. |

## Keys outside `listener`

| Key | Effect |
| :--- | :--- |
| `lang` | The language of the STT plugin and of the `lang` value in `ovos.utterance.handle`, when the `stt` section sets no `lang`. |
| `hotwords` | The wake word entries. |
| `stt` | The STT plugin in `stt.module`, and the configuration of that plugin. |
| `confirm_listening` | Plays a sound before each recording. The `ovos-config` value is true. |
| `play_wav_cmdline` | The command that plays the confirmation sound. |
| `play_mp3_cmdline` | The command that plays the error sound. |
| `opt_in` | Read, with no upload. |

The listener uses PyAudio for the microphone.
It does not read `listener.microphone`, `listener.VAD`, `listener.instant_listen`,
`listener.continuous_listen`, `listener.hybrid_listen` or `listener.retry_mic_init`.

## Wake word entries

An entry in `hotwords` names a plugin in `module`, and holds the settings of that plugin.
The documentation of each plugin lists its settings.
The listener does not read the `listen`, `wakeup` or `stopword` flags of an entry.

The default configuration has the entry `hey_mycroft_vosk`, which uses the Vosk plugin.
To use it as the wake word, set a `threshold` in the entry.
`0.75` is the default of the Vosk plugin.

```json
{
  "listener": {
    "wake_word": "hey_mycroft_vosk"
  },
  "hotwords": {
    "hey_mycroft_vosk": {
      "threshold": 0.75
    }
  }
}
```

[Limits](listening.md#limits) tells you why the `threshold` is necessary.

---
[← Prev](listening.md) · [Home](index.md) · [Next →](bus-messages.md)
