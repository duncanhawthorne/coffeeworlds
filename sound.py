import colorsys
import math
import os
import pygame
import pygame
import random
import select
import socket
import sys
import time

import game_state
from utils import load_sound

if not pygame.mixer:
    print("Warning, sound disabled")
pygame.mixer.pre_init(44100, -16, 2, 1024)
pygame.mixer.init()


class Sound:
    def __init__(self, name):
        self.sound = load_sound(name)
        self.array = None
        self.parent = None
        self.on = 0
        self.onlast = 0

    def play(self, dist=0):
        None
        # self.sound.set_volume(math.exp(-dist/400))
        # self.channel = self.sound.play() #by doing it through channel, should hopefully mean same sound from different players at different volumes
        self.sound.set_volume(math.exp(-dist / 400))
        self.sound.play()  # comment this line out to turn off sounds

    def stop(self):
        None
        self.sound.stop()

    def update(self):
        if self.on == 1 and self.onlast == 0:
            self.play()
        if self.on == 0 and self.onlast == 1:
            self.stop()
        self.onlast = self.on
        # need to set self.on to be zero when sound has finished playing

    def setArray(self):
        self.sound = pygame.sndarray.make_sound(self.array)


explode = Sound("explode.wav")
jump = Sound("jump.wav")
fire = Sound("fire.wav")
hookhit = Sound("hookhit.wav")
hookfire = Sound("hookfire.wav")
game_state.hitwall = Sound("hitwall.wav")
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
