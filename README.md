# mycroft-classic-listener
<!-- agent-hint
covers: what the listener does, how to install and start it, and a minimal configuration
source: pyproject.toml, mycroft_classic_listener/__main__.py, mycroft_classic_listener/listener.py, mycroft_classic_listener/mic.py
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

`mycroft-classic-listener` is the voice loop of mycroft-core on [OpenVoiceOS](https://github.com/OpenVoiceOS) packages.
It reads the microphone and waits for one wake word.
It sends the next phrase to a speech-to-text (STT) plugin and puts the text on the OVOS messagebus.

The listener has no voice activity detection (VAD) plugin, no listening modes, no instant listen and no fallback STT.
It listens for one wake word at a time.

## Install

PyAudio needs the PortAudio library and its headers.
On Ubuntu, install the packages that the CI workflows use:

```bash
sudo apt install portaudio19-dev swig
```

Then install the listener and the plugins for the default configuration:

```bash
uv pip install --prerelease=allow mycroft-classic-listener ovos-stt-plugin-server ovos-ww-plugin-precise-onnx ovos-ww-plugin-vosk
```

`--prerelease=allow` is necessary because the stable release `0.1.0` needs `ovos-plugin-manager` below `1.0.0`.
The code that these pages describe is in the `1.x` prereleases.

| Plugin | Configuration entry that it serves |
| :--- | :--- |
| `ovos-stt-plugin-server` | `stt.module` |
| `ovos-ww-plugin-precise-onnx` | the wake word `hey_mycroft` |
| `ovos-ww-plugin-vosk` | the fallback of the stand-up word `wake_up` |

The listener also needs:

- a running OVOS messagebus
- an audio player for its sounds, such as SoX `play` or `pw-play`
- a network connection: the default STT plugin sends each phrase to a public server, and the wake word plugins download their models at the first start

## Start

```bash
mycroft-classic-listener
```

The command takes no options.
The log shows `Waiting for wake word` when the loop runs.
Say the wake word, wait for the sound, then speak.

## Configuration

The listener reads `mycroft.conf` through `ovos-config`.
These are the default values of the main keys:

```json
{
  "listener": {
    "wake_word": "hey_mycroft",
    "stand_up_word": "wake_up"
  },
  "stt": {
    "module": "ovos-stt-plugin-server"
  }
}
```

The default STT plugin sends the recorded phrase to a public server.
[Configuration](docs/configuration.md) lists each key that the listener reads.
[Limits](docs/listening.md#limits) tells you what fails, and how to prevent it.

## Documentation

| Page | What you get there |
| :--- | :--- |
| [How it listens](docs/listening.md) | the steps of the loop, sleep and mute, and the limits |
| [Configuration](docs/configuration.md) | each key, its default and its effect |
| [Bus messages](docs/bus-messages.md) | the topics that the listener handles and emits |
| [Speech Service](https://openvoiceos.github.io/beta-technical-manual/speech-service/) | the OVOS technical manual on the listeners |

## Related projects

- [ovos-dinkum-listener](https://github.com/OpenVoiceOS/ovos-dinkum-listener): the default OVOS listener, with VAD plugins and listening modes.
- [ovos-simple-listener](https://github.com/OpenVoiceOS/ovos-simple-listener): a small listener with a VAD plugin. It emits the same record and utterance topics, and it handles no bus message.
- [ovos-plugin-manager](https://github.com/OpenVoiceOS/ovos-plugin-manager): loads the STT and wake word plugins.

## Credits

The listener comes from the speech client of mycroft-core, copyright Mycroft AI Inc.
The `Microphone` class comes from [speech_recognition](https://github.com/Uberi/speech_recognition).

## License

Apache License 2.0. See [LICENSE](LICENSE).
