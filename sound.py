import pygame
from utils import load_sound
import os, pygame, math, time, sys, socket,select, six.moves._thread, colorsys, random

class Sound():
	def __init__(self, name):
		self.sound = load_sound(name)
		self.on = 0
		self.onlast = 0
	def play(self, dist):
		None
		#self.sound.set_volume(math.exp(-dist/400))
		#self.channel = self.sound.play() #by doing it through channel, should hopefully mean same sound from different players at different volumes
		self.sound.set_volume(math.exp(-dist/400))
		self.sound.play()#comment this line out to turn off sounds
	def stop(self):
		None
		self.sound.stop()
	def update(self):
		if self.on == 1 and self.onlast == 0:
			self.play()
		if self.on == 0 and self.onlast == 1:
			self.stop()
		self.onlast = self.on
		#need to set self.on to be zero when sound has finished playing
	def setArray(self):
		self.sound = pygame.sndarray.make_sound(self.array)
