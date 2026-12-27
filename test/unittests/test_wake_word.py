# OpenVoiceOS - A community-driven voice assistant platform
# Copyright 2026 OpenVoiceOS
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
"""Wake word settings passed to plugins, without opening a microphone."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


class TestWakeWordSettings(unittest.TestCase):
    def create_engine(self, entry, **listener):
        sys.modules.setdefault("pyaudio", MagicMock(paInt16=8))
        from mycroft_classic_listener.listener import HotWordFactory, RecognizerLoop

        word = "hey_mycroft_vosk"
        loop = SimpleNamespace(config={"wake_word": word, **listener},
                               config_core={"hotwords": {word: entry}})
        with patch.object(HotWordFactory, "create_hotword") as create:
            RecognizerLoop.create_wake_word_recognizer(loop)
        return create.call_args.args[1][word]

    def test_missing_settings_leave_plugin_defaults_intact(self):
        entry = {"module": "vosk"}
        self.assertEqual(self.create_engine(entry), entry)
        self.assertEqual(self.create_engine(entry, threshold=None), entry)

    def test_fallback_keeps_zero_and_does_not_mutate_entry(self):
        entry = {"module": "vosk"}
        settings = self.create_engine(entry, threshold=0)
        self.assertEqual(settings, {"module": "vosk", "threshold": 0})
        self.assertNotIn("threshold", entry)

    def test_entry_takes_precedence_over_listener(self):
        settings = self.create_engine({"threshold": 0.75}, threshold=0.5,
                                      phonemes="HH EY")
        self.assertEqual(settings, {"threshold": 0.75, "phonemes": "HH EY"})
