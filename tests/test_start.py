# the real start: main.py --lab --new, plays 4 seconds, then Esc
import sys,os;sys.dont_write_bytecode=True;os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy")
sys.path.insert(0,sys.argv[1]);sys.argv=["main.py"]+sys.argv[2:]
import time,pygame,main;t0=time.time();n=[0];fl=pygame.display.flip
def flip():
    n[0]+=1
    if n[0]==1:print("started after %.1f s"%(time.time()-t0))
    if n[0]==60:pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_t))
    if n[0]==200:pygame.image.save(pygame.display.get_surface(),"start.png");pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE))
    fl()
pygame.display.flip=flip;main.main(lab=True);print("ended, frames",n[0])
