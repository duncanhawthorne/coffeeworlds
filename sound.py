from __future__ import annotations

import array
import math
from typing import TYPE_CHECKING, Any

import pygame

from runtime import wasm
from utils import load_sound

if TYPE_CHECKING:
    from components.base import Base


class _TonePlayer:
    def __init__(self) -> None:
        self.audio_initialized = not wasm
        self.channel: pygame.mixer.Channel | None = None
        self.frequency: float | None = None
        self.playing_end_phase = 0.0
        self.queued_end_phase = 0.0
        self.stopping = False

    def initialize_audio(self) -> None:
        if self.audio_initialized:
            return
        if pygame.mixer.get_init() is not None:
            pygame.mixer.quit()
        buffer_size = 2048 if wasm else 1024
        pygame.mixer.init(44100, -16, 2, buffer_size)
        pygame.mixer.set_reserved(1)
        self.channel = pygame.mixer.Channel(0)
        self.audio_initialized = True

    def play(self, frequency: float, duration: float | None = None) -> None:
        if not self.audio_initialized:
            return

        if duration is None:
            duration = 0.1 if wasm else 0.05

        audio_format = pygame.mixer.get_init()
        if audio_format is None:
            raise RuntimeError("pygame mixer is not initialized")
        sample_rate, sample_size, channels = audio_format
        if sample_size != -16 or channels not in (1, 2):
            raise RuntimeError(f"Unsupported pygame mixer format: {audio_format}")

        if self.channel is None:
            pygame.mixer.set_reserved(1)
            self.channel = pygame.mixer.Channel(0)

        if not self.channel.get_busy():
            self.stopping = False
            self.channel.set_volume(1.0)
            chunk, end_phase = _make_tone_chunk(
                frequency, frequency, 0.0, sample_rate, channels, duration, fade_in=True
            )
            self.playing_end_phase = end_phase
            self.queued_end_phase = end_phase
            self.frequency = frequency
            self.channel.play(chunk)
        elif self.stopping or self.channel.get_queue() is None:
            if self.channel.get_queue() is None:
                self.playing_end_phase = self.queued_end_phase
            self.stopping = False
            start_freq = self.frequency if self.frequency is not None else frequency
            chunk, end_phase = _make_tone_chunk(
                start_freq,
                frequency,
                self.playing_end_phase,
                sample_rate,
                channels,
                duration,
            )
            self.queued_end_phase = end_phase
            self.frequency = frequency
            self.channel.queue(chunk)

    def stop(self) -> None:
        if self.channel is not None and self.channel.get_busy() and not self.stopping:
            audio_format = pygame.mixer.get_init()
            if audio_format is not None and self.frequency is not None:
                if self.channel.get_queue() is None:
                    self.playing_end_phase = self.queued_end_phase
                sample_rate, _, channels = audio_format
                chunk, end_phase = _make_tone_chunk(
                    self.frequency,
                    self.frequency,
                    self.playing_end_phase,
                    sample_rate,
                    channels,
                    duration=0.015,
                    fade_out=True,
                )
                self.queued_end_phase = end_phase
                self.channel.queue(chunk)
            self.stopping = True
        elif self.channel is None or not self.channel.get_busy():
            self.stopping = False
            self.frequency = None
            self.playing_end_phase = 0.0
            self.queued_end_phase = 0.0


def pre_init_audio() -> None:
    if not wasm and not pygame.mixer:
        print("Warning, sound disabled")
    buffer_size = 2048 if wasm else 1024
    pygame.mixer.pre_init(44100, -16, 2, buffer_size)


_tone_player = _TonePlayer()
initialize_audio = _tone_player.initialize_audio
play_tone = _tone_player.play
stop_tone = _tone_player.stop


def _make_tone_chunk(
    start_freq: float,
    end_freq: float,
    start_phase: float,
    sample_rate: int,
    channels: int,
    duration: float,
    fade_in: bool = False,
    fade_out: bool = False,
) -> tuple[pygame.mixer.Sound, float]:
    sample_count = max(1, int(sample_rate * duration))
    fade_in_samples = min(sample_count, int(sample_rate * 0.015)) if fade_in else 0
    phase = start_phase
    two_pi_over_sr = 2.0 * math.pi / sample_rate
    freq_step = (end_freq - start_freq) / sample_count
    samples = array.array("h")
    for index in range(sample_count):
        if fade_out:
            amp = 2000.0 * (1.0 + math.cos(math.pi * index / sample_count))
        elif index < fade_in_samples:
            amp = 2000.0 * (1.0 - math.cos(math.pi * index / fade_in_samples))
        else:
            amp = 4000.0
        value = int(amp * math.sin(phase))
        phase += (start_freq + freq_step * index) * two_pi_over_sr
        for _ in range(channels):
            samples.append(value)
    end_phase = phase % (2.0 * math.pi)
    return pygame.mixer.Sound(buffer=samples.tobytes()), end_phase


def get_sound_array(sound: pygame.mixer.Sound) -> Any:
    return pygame.sndarray.array(sound)


def play_size_change_sample(sound: Sound, scale: float, distance: float = 0) -> None:
    sound.stop()
    for sound_index in range(len(sound.array)):
        # print sound_index
        # print array[sound_index]
        sound.array[sound_index][0] = int(
            4000 * math.sin(sound_index / 220 * 2 * math.pi / scale * 240)
        )
        sound.array[sound_index][1] = sound.array[sound_index][0]
    # print 1/220*2*math.pi/man.scale*120

    sound.set_array()
    sound.play(distance)

    # print array


class Sound:
    def __init__(
        self, name: str, parent: Base | None = None, load_array: bool = False
    ) -> None:
        self.name = name
        self.sound = (
            load_sound(name)
            if not wasm and pygame.mixer.get_init() is not None
            else None
        )
        self.array = None
        if load_array and not wasm:
            try:
                self.array = get_sound_array(self.sound)
            except (ImportError, NotImplementedError, TypeError, ValueError, pygame.error):
                print(
                    "please install numeric for your version of python, a version for python 2.5 (windows) can be found on the pygame download page"
                )
        self.parent = parent
        self.on = False
        self.onlast = False

    def play(self, dist: float = 0) -> None:
        if not _tone_player.audio_initialized:
            return
        if self.sound is None:
            self.sound = load_sound(self.name)
        # self.sound.set_volume(math.exp(-dist/400))
        # self.channel = self.sound.play() #by doing it through channel, should hopefully mean same sound from different players at different volumes
        self.sound.set_volume(math.exp(-dist / 400))
        self.sound.play()  # comment this line out to turn off sounds

    def stop(self) -> None:
        if self.sound is not None:
            self.sound.stop()

    def update(self) -> None:
        if self.on and not self.onlast:
            self.play()
        if not self.on and self.onlast:
            self.stop()
        self.onlast = self.on
        # need to set self.on to be zero when sound has finished playing

    def set_array(self) -> None:
        if self.sound is not None:
            self.sound = pygame.sndarray.make_sound(self.array)


explode = Sound("explode.wav")
jump = Sound("jump.wav")
fire = Sound("fire.wav")
hookhit = Sound("hookhit.wav")
hookfire = Sound("hookfire.wav")
hitwall = Sound("hitwall.wav")
gotlife = Sound("gotlife.wav")
injure = Sound("injure.wav")
changegun = Sound("changegun.wav")
saber = Sound("saber.wav")
pistolfire = Sound("pistolfire.wav")
saberhit = Sound("saberhit.wav")
laserfire = Sound("laserfire.wav")
returnedflag = Sound("returnedflag.wav")
pistolhit = Sound("pistolhit.wav")
clone = Sound("clone.wav")
