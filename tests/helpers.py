import sys,os,random,math,copy;sys.dont_write_bytecode=True
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy");sys.path.insert(0,sys.argv[1])
import pygame;pygame.init();s=pygame.display.set_mode((800,600));random.seed(5)
import constants,sound,lab,graphics,weapons,entities;from entities import Enemy,Boss
constants.SAVE_FILE="h_test.json";sound.init_sound()
class K(dict):
    def __missing__(s,k):return False
keys=K();M=[0,0,0];pos=[400,300]
pygame.key.get_pressed=lambda:keys;pygame.mouse.get_pressed=lambda *a:tuple(M);pygame.mouse.get_pos=lambda:tuple(pos)
def L(weapon="sword",shield=None):
    sv=copy.deepcopy(constants.DEFAULT_SAVE);sv["main_hand"]=weapon;sv["off_hand"]=shield
    f=lab.CombatLab(s,pygame.time.Clock(),sv);keys.clear();M[:]=[0,0,0];f.player.x=f.map_w*24;f.player.y=f.map_h*24
    f.cam_x,f.cam_y=f.player.x-400,f.player.y-300;return f
click=lambda b=1:pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=b,pos=(0,0))
key=lambda k:pygame.event.Event(pygame.KEYDOWN,key=k)
def frame(f,ev=(),draw=False):            # same order as BaseLevel.run
    ev=list(ev);f._handle_events(ev)
    if f.freeze.update():
        f.late_events+=[e for e in ev if e.type in(pygame.KEYDOWN,pygame.MOUSEBUTTONDOWN)]
        if draw:f._draw()
        return False
    f._update(f.late_events+ev);f.late_events=[];f.tick+=1
    if draw:f._draw()
    return True
def aim(f,t):pos[:]=[t.x-f.cam_x,t.y-f.cam_y]
