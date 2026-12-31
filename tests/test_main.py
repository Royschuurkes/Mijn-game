# real entry point: main.main(test) for some frames, then quit
import sys,os;sys.dont_write_bytecode=True
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy");sys.path.insert(0,sys.argv[1])
import pygame,main,constants;pygame.init()
n=0;real=pygame.event.get;sm=pygame.display.set_mode;pygame.display.set_mode=lambda size,*a:sm(size)
def get(*a):
    global n;n+=1
    if n==60:pygame.image.save(pygame.display.get_surface(),"main_%s.png"%sys.argv[2])
    return [pygame.event.Event(pygame.QUIT)] if n>120 else []
pygame.event.get=get;main.main(test=sys.argv[2]=="test");print("main",sys.argv[2],"ok, files:",os.listdir("."),constants.SAVE_FILE)
