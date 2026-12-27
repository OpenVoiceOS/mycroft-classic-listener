# Copyright 2017 Mycroft AI Inc.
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
import json
import os.path
import re
import time
from copy import deepcopy
from queue import Queue, Empty
from threading import Thread

import pyaudio
from ovos_bus_client.session import SessionManager
from ovos_config import Configuration
from ovos_plugin_manager.stt import OVOSSTTFactory as STTFactory
from ovos_plugin_manager.wakewords import OVOSWakeWordFactory as HotWordFactory
from ovos_utils.log import LOG
from ovos_utils.sound import play_audio
from pyee import EventEmitter
from requests import RequestException
from requests.exceptions import ConnectionError

from mycroft_classic_listener.mic import MutableMicrophone, ResponsiveRecognizer

MAX_MIC_RESTARTS = 20

AUDIO_DATA = 0
STREAM_START = 1
STREAM_DATA = 2
STREAM_STOP = 3


def find_input_device(device_name):
    """Find audio input device by name.

    Args:
        device_name: device name or regex pattern to match

    Returns: device_index (int) or None if device wasn't found
    """
    if pyaudio is None:
        raise ImportError("pyaudio not installed")
    LOG.info("Searching for input device: {}".format(device_name))
    LOG.debug("Devices: ")
    pa = pyaudio.PyAudio()
    pattern = re.compile(device_name)
    for device_index in range(pa.get_device_count()):
        dev = pa.get_device_info_by_index(device_index)
        LOG.debug("   {}".format(dev["name"]))
        if dev["maxInputChannels"] > 0 and pattern.match(dev["name"]):
            LOG.debug("    ^-- matched")
            return device_index
    return None


class AudioStreamHandler:
    def __init__(self, queue):
        self.queue = queue

    def stream_start(self):
        self.queue.put((STREAM_START, None))

    def stream_chunk(self, chunk):
        self.queue.put((STREAM_DATA, chunk))

    def stream_stop(self):
        self.queue.put((STREAM_STOP, None))


class AudioProducer(Thread):
    """AudioProducer
    Given a mic and a recognizer implementation, continuously listens to the
    mic for potential speech chunks and pushes them onto the queue.
    """

    def __init__(self, state, queue, mic, recognizer, emitter, stream_handler):
        super(AudioProducer, self).__init__()
        self.daemon = True
        self.state = state
        self.queue = queue
        self.mic = mic
        self.recognizer = recognizer
        self.emitter = emitter
        self.stream_handler = stream_handler

    def run(self):
        restart_attempts = 0
        with self.mic as source:
            self.recognizer.adjust_for_ambient_noise(source)
            while self.state.running:
                try:
                    audio = self.recognizer.listen(
                        source, self.emitter, self.stream_handler
                    )
                    if audio is not None:
                        self.queue.put((AUDIO_DATA, audio))
                    else:
                        LOG.warning("Audio contains no data.")
                except IOError as e:
                    # IOError will be thrown if the read is unsuccessful.
                    # If self.recognizer.overflow_exc is False (default)
                    # input buffer overflow IOErrors due to not consuming the
                    # buffers quickly enough will be silently ignored.
                    LOG.exception("IOError Exception in AudioProducer")
                    if e.errno == pyaudio.paInputOverflowed:
                        pass  # Ignore overflow errors
                    elif restart_attempts < MAX_MIC_RESTARTS:
                        # restart the mic
                        restart_attempts += 1
                        LOG.info("Restarting the microphone...")
                        source.restart()
                        LOG.info("Restarted...")
                    else:
                        LOG.error("Restarting mic doesn't seem to work. Stopping...")
                        raise
                except Exception:
                    LOG.exception("Exception in AudioProducer")
                    raise
                else:
                    # Reset restart attempt counter on sucessful audio read
                    restart_attempts = 0
                finally:
                    if self.stream_handler is not None:
                        self.stream_handler.stream_stop()

    def stop(self):
        """Stop producer thread."""
        self.state.running = False
        self.recognizer.stop()


class AudioConsumer(Thread):
    """AudioConsumer
    Consumes AudioData chunks off the queue
    """

    # In seconds, the minimum audio size to be sent to remote STT
    MIN_AUDIO_SIZE = 0.5

    def __init__(
        self, state, queue, emitter, stt, wakeup_recognizer, wakeword_recognizer
    ):
        """
        Initialize the AudioConsumer which reads queued audio and dispatches
        it to wake-word and STT handlers.

        Parameters:
            state (RecognizerLoopState): Shared run/sleep state used to control
                loop behavior.
            queue (queue.Queue): Source of incoming audio and stream messages.
            emitter (EventEmitter): Event bus for emitting recognition and
                control events.
            stt: Speech-to-text engine used to transcribe audio frames.
            wakeup_recognizer: Hotword engine that detects a "wake up" phrase
                to exit sleeping state.
            wakeword_recognizer: Hotword engine that detects the configured
                wake word to start recognition.
        """
        super(AudioConsumer, self).__init__()
        self.daemon = True
        self.queue = queue
        self.state = state
        self.emitter = emitter
        self.stt = stt
        self.wakeup_recognizer = wakeup_recognizer
        self.wakeword_recognizer = wakeword_recognizer

    def run(self):
        """
        Continuously consume messages from the audio queue while the consumer
        is running.

        Logs that it is waiting for a wake word and repeatedly invokes read()
        until RecognizerLoopState.running is False.
        """
        LOG.info("Waiting for wake word")
        while self.state.running:
            self.read()

    def read(self):
        try:
            message = self.queue.get(timeout=0.5)
        except Empty:
            return

        if message is None:
            return

        tag, data = message

        if tag == AUDIO_DATA:
            if data is not None:
                if self.state.sleeping:
                    self.wake_up(data)
                else:
                    self.process(data)
        elif tag == STREAM_START:
            self.stt.stream_start()
        elif tag == STREAM_DATA:
            self.stt.stream_data(data)
        elif tag == STREAM_STOP:
            self.stt.stream_stop()
        else:
            LOG.error("Unknown audio queue type %r" % message)

    # TODO: Localization
    def wake_up(self, audio):
        if self.wakeup_recognizer.found_wake_word(audio.frame_data):
            SessionManager.touch()
            self.state.sleeping = False
            self.emitter.emit("recognizer_loop:awoken")
            self.metrics.increment("mycroft.wakeup")

    @staticmethod
    def _audio_length(audio):
        return float(len(audio.frame_data)) / (audio.sample_rate * audio.sample_width)

    # TODO: Localization
    def process(self, audio):

        if self._audio_length(audio) >= self.MIN_AUDIO_SIZE:
            transcription = self.transcribe(audio)
            if transcription:
                # STT succeeded, send the transcribed speech on for processing
                payload = {
                    "utterances": [transcription],
                    "lang": self.stt.lang,
                    "session": SessionManager.get().session_id,
                }
                self.emitter.emit("recognizer_loop:utterance", payload)

        else:
            LOG.warning("Audio too short to be processed")

    def transcribe(self, audio):
        """
        Attempt to convert an audio clip to transcribed text.

        Parameters:
                audio: Audio data object containing captured frames and metadata
                    for STT processing.

        Returns:
                str or None: The lowercased, trimmed transcription if successful;
                    `None` if transcription failed or no words were recognized.

        Notes:
                On failure this method emits recognizer loop events:
                - emits 'recognizer_loop:speech.recognition.unknown' when no
                    text could be transcribed,
                - emits 'recognizer_loop:no_internet' on connection errors.
                It also plays a short error audio file before returning `None`.
        """

        def send_unknown_intent():
            """Send message that nothing was transcribed."""
            self.emitter.emit("recognizer_loop:speech.recognition.unknown")

        try:
            # Invoke the STT engine on the audio clip
            text = self.stt.execute(audio)
            if text is not None:
                text = text.lower().strip()
                LOG.debug("STT: " + text)
            else:
                send_unknown_intent()
                LOG.info("no words were transcribed")
            return text
        except ConnectionError as e:
            LOG.error("Connection Error: {0}".format(e))

            self.emitter.emit("recognizer_loop:no_internet")
        except RequestException as e:
            LOG.error(e.__class__.__name__ + ": " + str(e))
        except Exception as e:
            send_unknown_intent()
            LOG.error(e)
            LOG.error("Speech Recognition could not understand audio")

        play_audio(f"{os.path.dirname(__file__)}/res/snd/error.mp3")
        return None

    def __speak(self, utterance):
        payload = {"utterance": utterance, "session": SessionManager.get().session_id}
        self.emitter.emit("speak", payload)


class RecognizerLoopState:
    def __init__(self):
        self.running = False
        self.sleeping = False


def recognizer_conf_hash(config):
    """Hash of the values important to the listener."""
    c = {
        "listener": config.get("listener"),
        "hotwords": config.get("hotwords"),
        "stt": config.get("stt"),
        "opt_in": config.get("opt_in", False),
    }
    return hash(json.dumps(c, sort_keys=True))


class RecognizerLoop(EventEmitter):
    """EventEmitter loop running speech recognition.

    Local wake word recognizer and remote general speech recognition.

    Args:
        watchdog: (callable) function to call periodically indicating
                  operational status.
    """

    def __init__(self, watchdog=None):
        super(RecognizerLoop, self).__init__()
        self._watchdog = watchdog
        self.mute_calls = 0
        self._load_config()

    def _load_config(self):
        """Load configuration parameters from configuration."""
        config = Configuration()
        self.config_core = config
        self._config_hash = recognizer_conf_hash(config)
        self.lang = config.get("lang")
        self.config = config.get("listener")
        rate = self.config.get("sample_rate")

        device_index = self.config.get("device_index")
        device_name = self.config.get("device_name")
        if not device_index and device_name:
            device_index = find_input_device(device_name)

        LOG.debug("Using microphone (None = default): " + str(device_index))

        self.microphone = MutableMicrophone(
            device_index, rate, mute=self.mute_calls > 0
        )

        self.wakeword_recognizer = self.create_wake_word_recognizer()
        # TODO - localization
        self.wakeup_recognizer = self.create_wakeup_recognizer()
        self.responsive_recognizer = ResponsiveRecognizer(
            self.wakeword_recognizer, self._watchdog
        )
        self.state = RecognizerLoopState()

    def create_wake_word_recognizer(self):
        """
        Create a local wake word recognizer for the configured wake word.

        Uses the hotword entry for the configured wake word; if no hotword entry
        exists, falls back to legacy listener configuration for phonemes and
        threshold when available. If phoneme or threshold values are missing from
        both places, the recognizer will be created without those overrides.

        Returns:
            recognizer: An instance of the hot word recognizer created by
                HotWordFactory.
        """
        LOG.info("Creating wake word engine")
        word = self.config.get("wake_word", "hey mycroft")

        # TODO remove this, only for server settings compatibility
        phonemes = self.config.get("phonemes")
        thresh = self.config.get("threshold")

        # Since we're editing it for server backwards compatibility
        # use a copy so we don't alter the hash of the config and
        # trigger a reload.
        config = deepcopy(self.config_core.get("hotwords", {}))
        if word not in config:
            # Fallback to using config from "listener" block
            LOG.warning(
                "Wakeword doesn't have an entry falling backto old listener config"
            )
            config[word] = {"module": "precise"}
            if phonemes:
                config[word]["phonemes"] = phonemes
            if thresh:
                config[word]["threshold"] = thresh
            if phonemes is None or thresh is None:
                config = None
        else:
            LOG.info("Using hotword entry for {}".format(word))
            if "phonemes" not in config[word] and phonemes is not None:
                LOG.warning(
                    "Phonemes are missing falling back to listeners configuration"
                )
                config[word]["phonemes"] = phonemes
            if "threshold" not in config[word] and thresh is not None:
                LOG.warning(
                    "Threshold is missing falling back to listeners configuration"
                )
                config[word]["threshold"] = thresh

        return HotWordFactory.create_hotword(word, config)

    def create_wakeup_recognizer(self):
        """
        Create a wake-up hotword recognizer using the configured stand-up word.

        Reads 'stand_up_word' from the recognizer configuration (defaults to
        "wake up") and returns a HotWordFactory-created recognizer for that word.

        Returns:
            A hotword recognizer instance configured to detect the stand-up word.
        """
        LOG.info("creating stand up word engine")
        word = self.config.get("stand_up_word", "wake up")
        return HotWordFactory.create_hotword(word)

    def start_async(self):
        """
        Start audio producer and consumer threads and prepare streaming support.

        Sets state.running to True, creates an STT engine and an internal Queue,
        initializes a stream handler if the STT engine supports streaming, and
        constructs and starts AudioProducer and AudioConsumer threads
        (assigned to self.producer and self.consumer).
        """
        self.state.running = True
        stt = STTFactory.create()
        queue = Queue()
        stream_handler = None
        if stt.can_stream:
            stream_handler = AudioStreamHandler(queue)
        self.producer = AudioProducer(
            self.state,
            queue,
            self.microphone,
            self.responsive_recognizer,
            self,
            stream_handler,
        )
        self.producer.start()
        self.consumer = AudioConsumer(
            self.state,
            queue,
            self,
            stt,
            self.wakeup_recognizer,
            self.wakeword_recognizer,
        )
        self.consumer.start()

    def stop(self):
        self.state.running = False
        self.producer.stop()
        # wait for threads to shutdown
        self.producer.join()
        self.consumer.join()

    def mute(self):
        """Mute microphone and increase number of requests to mute."""
        self.mute_calls += 1
        if self.microphone:
            self.microphone.mute()

    def unmute(self):
        """Unmute mic if as many unmute calls as mute calls have been received."""
        if self.mute_calls > 0:
            self.mute_calls -= 1

        if self.mute_calls <= 0 and self.microphone:
            self.microphone.unmute()
            self.mute_calls = 0

    def force_unmute(self):
        """Completely unmute mic regardless of the number of calls to mute."""
        self.mute_calls = 0
        self.unmute()

    def is_muted(self):
        if self.microphone:
            return self.microphone.is_muted()
        else:
            return True  # consider 'no mic' muted

    def sleep(self):
        self.state.sleeping = True

    def awaken(self):
        self.state.sleeping = False

    def run(self):
        """Start and reload mic and STT handling threads as needed.

        Wait for KeyboardInterrupt and shutdown cleanly.
        """
        try:
            self.start_async()
        except Exception:
            LOG.exception("Starting producer/consumer threads for listener failed.")
            return

        # Handle reload of consumer / producer if config changes
        while self.state.running:
            try:
                time.sleep(1)
                current_hash = recognizer_conf_hash(Configuration())
                if current_hash != self._config_hash:
                    self._config_hash = current_hash
                    LOG.debug("Config has changed, reloading...")
                    self.reload()
            except KeyboardInterrupt as e:
                LOG.error(e)
                self.stop()
                raise  # Re-raise KeyboardInterrupt
            except Exception:
                LOG.exception("Exception in RecognizerLoop")
                raise

    def reload(self):
        """Reload configuration and restart consumer and producer."""
        self.stop()
        self.wakeword_recognizer.stop()
        # load config
        self._load_config()
        # restart
        self.start_async()
