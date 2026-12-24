# mycroft-classic-listener documentation
<!-- agent-hint
covers: the reading order of the documentation pages
source: mycroft_classic_listener/
generated: no
verify: python3 docs/check_examples.py
see: ../README.md
-->

The listener turns one wake word and one spoken phrase into a text message on the OVOS messagebus.

```mermaid
flowchart LR
    mic[Microphone] --> ww[Wake word plugin]
    ww --> rec[Record one phrase]
    rec --> stt[STT plugin]
    stt --> bus[ovos.utterance.handle]
```

The [README](../README.md) has the install and start steps.

| Page | What you get there |
| :--- | :--- |
| [How it listens](listening.md) | the steps of the loop, sleep and mute, and the limits |
| [Configuration](configuration.md) | each key, its default and its effect |
| [Bus messages](bus-messages.md) | the topics that the listener handles and emits |
