from __future__ import annotations

import array
import math
from typing import Any

import pygame

from game_state import wasm
from utils import load_sound

_audio_initialized = not wasm
_tone_sound = None
_tone_frequency = None
_tone_channels = None
_tone_channel_index = 0

if not wasm:
    if not pygame.mixer:
        print("Warning, sound disabled")
    pygame.mixer.pre_init(44100, -16, 2, 1024)
    pygame.mixer.init()


def initialize_audio() -> None:
    global _audio_initialized, _tone_channels

    if _audio_initialized:
        return
    pygame.mixer.pre_init(44100, -16, 2, 1024)
    pygame.mixer.init()
    pygame.mixer.set_reserved(2)
    _tone_channels = (pygame.mixer.Channel(0), pygame.mixer.Channel(1))
    _audio_initialized = True


def play_tone(frequency: float, duration: float = 0.3) -> None:
    global _tone_channel_index, _tone_channels, _tone_frequency, _tone_sound

    if not _audio_initialized:
        return

    audio_format = pygame.mixer.get_init()
    if audio_format is None:
        raise RuntimeError("pygame mixer is not initialized")
    sample_rate, sample_size, channels = audio_format
    if sample_size != -16 or channels not in (1, 2):
        raise RuntimeError(f"Unsupported pygame mixer format: {audio_format}")

    frequency = int(frequency)
    frequency_changed = _tone_frequency != frequency
    if frequency_changed:
        cycle_count = max(1, round(frequency * duration))
        sample_count = round(cycle_count * sample_rate / frequency)
        samples = array.array("h")
        for index in range(sample_count):
            value = int(
                4000 * math.sin(2 * math.pi * cycle_count * index / sample_count)
            )
            for _ in range(channels):
                samples.append(value)
        _tone_sound = pygame.mixer.Sound(buffer=samples.tobytes())
        _tone_frequency = frequency

    if _tone_channels is None:
        pygame.mixer.set_reserved(2)
        _tone_channels = (pygame.mixer.Channel(0), pygame.mixer.Channel(1))

    if frequency_changed or not _tone_channels[_tone_channel_index].get_busy():
        old_channel = _tone_channels[_tone_channel_index]
        _tone_channel_index = 1 - _tone_channel_index
        new_channel = _tone_channels[_tone_channel_index]
        old_channel.fadeout(20)
        new_channel.play(_tone_sound, loops=-1)


def stop_tone() -> None:
    if _tone_channels is not None:
        for channel in _tone_channels:
            channel.stop()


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
    def __init__(self, name: str) -> None:
        self.name = name
        self.sound = None if wasm else load_sound(name)
        self.array = None
        self.parent = None
        self.on = 0
        self.onlast = 0

    def play(self, dist: float = 0) -> None:
        if not _audio_initialized:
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
        if self.on == 1 and self.onlast == 0:
            self.play()
        if self.on == 0 and self.onlast == 1:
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
