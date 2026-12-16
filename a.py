
import os, pygame, math, time, sys, socket,select, six.moves._thread, colorsys, random
from pygame.locals import *
sys.path.append(os.path.split(sys.path[0])[0])
from Net import *
if not pygame.font: print('Warning, fonts disabled')
if not pygame.mixer: print('Warning, sound disabled')
from utils import *
import game_state
from ob import Ob
from sound import Sound


class A(pygame.sprite.Sprite, Ob):
    """Base class defining all the objects"""

    def pyname(self):
        result = []
        for item in globals():
            if globals()[item] is self:  # thank you python, for being awesome. now vaiables know their own names
                result.append(item)
        return result

    def width(self):
        return self.scale

    def height(self):
        return self.scale / self.origwidth * self.origheight

    def redraw(self):
        if self.rescale() or self.recolor() or self.reangle():
            result = True
        else:
            result = False
        return result

    def reangle(self):
        try:
            if self.angle != self.anglel:
                result = True
            else:
                result = False
        except:
            result = True
        self.anglel = self.angle
        return result

    def recolor(self):
        try:
            if self.parent.rcolor != self.rcolorl or self.parent.rcolor != self.parent.rcolorl:
                result = True
            else:
                result = False
        except:
            result = True

        self.rcolorl = self.parent.rcolor
        return result

    def rescale(self):
        try:
            if self.scale != self.scalel:  # or self.angle != self.anglel:
                result = True
            else:
                result = False
        except:  # for first time
            result = True
        self.scalel = self.scale
        return result

    def __init__(self, limage=0, limage2=0):
        self.parent = self  # by default, so always a parent exists. ultimately means the parent of man is man
        pygame.sprite.Sprite.__init__(self)  # call Sprite initializer
        self.image1, self.rect1 = load_image(limage, None)
        self.image, self.rect = self.image1, self.rect1
        # self.image_subpixel = SubPixelSurface(self.image)

        self.original1, self.rect1 = load_image(limage, None)
        self.original, self.rect = self.original1, self.rect1
        if not limage2 == 0:
            self.image2, self.rect2 = load_image(limage2, None)  # for hearts
            self.original2, self.rect2 = load_image(limage2, None)  # for hearts

        self.image3, self.rect3 = get_alphaed(self.image1, 100)
        self.original3, self.rect3 = get_alphaed(self.image1, 100)

        self.origwidth = self.rect.width
        self.origheight = self.rect.height
        self.scale = self.rect.width
        self.scalelast = 0  # so that it will do the first scale

        self.x = 0
        self.y = 0
        self.xvc = 0.0
        self.yvc = 0.0
        self.xv = 0.0  # x velocity supplied
        self.yv = 0.0
        self.xf = 0.0
        self.yf = 0

        self.angle = 0
        self.scaleincrement = 0.0

        self.t = 0.2  # time step
        self.mu = 0.1
        self.modifiedx = 0
        self.modifiedy = 0
        self.jumpcount = 0

        self.hashit = 1
        self.hashitt = 0
        self.hashitb = 0
        self.hashitl = 0
        self.hashitr = 0

        self.xvlast = 0
        self.yvlast = 0
        self.xflast = 0
        self.yflast = 0

        self.name = 0
        self.framecount = 100
        self.weregoing = 0
        self.pressingbutton3 = 0
        self.maxfrac = 10
        self.maxframe = 8

        self.fullstate = 1
        self.timesincelasthealth = 9000
        self.title = 0
        self.firingstate = 0
        self.timesinceupdate = 0
        self.explodecount = 1

        self.hashitlastt = 0
        self.hashitlastb = 0
        self.hashitlastl = 0
        self.hashitlastr = 0
        self.catchcount = 0
        self.modifiedscale = 0
        self.lasthealth = 1
        self.lastscale = 0
        self.score = 0

        self.init = Ob(0, 0)
        self.fixed = Ob(0, 0)
        self.best = Ob(0.0)

        self.random = random.random()
        self.hookhitcount = 0

        self.rcolor = 0
        self.bcolor = 0
        self.gcolor = 0

        self.rcolorl = 0
        self.bcolorl = 0
        self.gcolorl = 0

        self.explosive = 0
        self.hasflag = 0

        self.flagtaken = 0

        self.sound = Sound("sample.wav")
        try:
            self.sound.array = pygame.sndarray.array(self.sound.sound)
        except:
            print(
                "please install numeric for your version of python, a version for python 2.5 (windows) can be found on the pygame download page")
        self.sound.parent = self

        # self.updated = 0
        self.flagbag = []

        self.tfirst = -1
        self.bfirst = -1
        self.lfirst = -1
        self.rfirst = -1
        self.lasttest = 0
        self.lasttest2 = 0
        self.listofblocks = []
        self.dealtwith = 0
        self.stopnow = 0
        self.werepoppin = 0
        self.oldlength = 0
        self.touching = 0

        self.best.x = 0
        self.best.y = 0
        self.targetfound = 0

        self.capturedlist = []
        self.captured = 0
        self.returned = 0

        try:
            self.target = game_state.man.init
        except:
            self.target = Ob()
        self.touchingcount = 0

        self.scroll = 0
        self.gunlist = []
        self.originallist = []
        self.state = 0
        self.lastscroll = 0
        self.on = 0
        self.onlast = 0
        self.blur = 0

    def update(self):  # man and otherss

        if self in game_state.home and not self in clones:
            for opponent in game_state.players:
                if opponent in game_state.grounds or opponent in game_state.bots:
                    if (
                    not opponent is self) and opponent.name != self.name:  # so bot  cant pick up network image of self
                        if opponent.flag.flagtaken == 0:  # grab a flag
                            if distance(opponent.flag, self) < self.scale / 1 + opponent.flag.height() / 2:
                                self.flagbag.append(opponent.flag)
                                self.capturedlist.append(opponent.name)

            if distance(self.init, self) < self.scale / 1 + self.flag.height() / 2:  # bring it home
                if self.flag.x == self.init.x and self.flag.y == self.init.y:
                    self.captured = 1
                # if len(self.flagbag) != 0:
                #	returnedflag.play(distance(self, focused))
            if distance(self, self.flag) < self.scale / 2:  # return your own flag
                if self.flag.x != self.init.x or self.flag.y != self.init.y:
                    if self.flag.flagtaken == 0:
                        self.returned = 1