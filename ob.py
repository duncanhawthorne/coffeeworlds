import colorsys
import math
import os
import pygame
import random
import select
import socket
import sys
import time


class Ob:
    def __init__(self, x=0, y=0):
        self.x = x
        self.y = y

    def __getitem__(self, number):
        if number == 0:
            return self.x
        if number == 1:
            return self.y
        if number == 2:
            try:
                self.z
                return self.z
            except:
                # print "fail"
                return "garbage"
            # return self.z
        if number > 2:
            return "garbage"  # need to learn how to raise errors

    def __setitem__(self, number, result):
        if number == 0:
            self.x = result
        if number == 1:
            self.y = result
        if number == 2:
            self.z = result

    def __len__(self):
        # return 2
        count = 0
        a = True
        while a == True:
            # print self[count]
            if self[count] != "garbage" and self[count] is not None:
                # self[count]
                count += 1
            else:
                a = False
                return count
        return count

    # 	count = 0
    # 	try:
    # 		while True:
    # 			self[count]
    # 			count +=1
    # 	except:
    # 		return count
