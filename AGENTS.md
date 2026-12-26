# mycroft-classic-listener

The voice loop of mycroft-core on OVOS packages. One console script, `mycroft-classic-listener`, reads the microphone and puts transcripts on the OVOS messagebus.

## Map

| Path | Content |
| :--- | :--- |
| `mycroft_classic_listener/__main__.py` | `main()`, the console script |
| `mycroft_classic_listener/service.py` | `ClassicListener`, the bus handlers, the messages that go out |
| `mycroft_classic_listener/listener.py` | `RecognizerLoop`, the producer and consumer threads, plugin loading |
| `mycroft_classic_listener/mic.py` | PyAudio microphone, `ResponsiveRecognizer`, end of phrase detection |
| `mycroft_classic_listener/data_structures.py` | `RollingMean`, `CyclicAudioBuffer` |
| `mycroft_classic_listener/res/snd/` | the confirmation and error sounds |
| `test/unittests/` | tests of the data structures and of the bus handlers |
| `docs/` | user documentation and `check_examples.py` |

## Commands

PyAudio needs `portaudio19-dev` and `swig` (`.github/workflows/build-tests.yml`).

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e '.[test]'
.venv/bin/python -m pytest test          # .github/workflows/build-tests.yml
.venv/bin/python -m pytest test/ --cov=mycroft_classic_listener   # coverage.yml
uvx ruff check .                         # lint.yml
python3 docs/check_examples.py           # docs tables against the source
```

The other workflows check licenses, dependencies (`pip_audit.yml`), repository health and releases.

## Rules

- `test_service_handlers.py` asserts the exact set of loop events and bus topics. When you add or remove a handler, change the test and `docs/bus-messages.md`.
- When you add or change a key of the `listener` section, change `docs/configuration.md`.
- The release workflows write the version block in `mycroft_classic_listener/version.py`. Do not edit it.
- PR titles use conventional commits. `.github/workflows/conventional-label.yml` labels them.
- Ruff runs the rules `E` and `F` (`pyproject.toml`).
- The tests replace `pyaudio` with a stub, so they need no audio device.
