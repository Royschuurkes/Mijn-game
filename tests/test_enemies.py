import sys,os,random,math,copy;sys.dont_write_bytecode=True
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy");sys.path.insert(0,sys.argv[1])
import pygame;pygame.init();s=pygame.display.set_mode((800,600));random.seed(2)
import constants,sound,forest,graphics;from entities import Enemy;sound.init_sound()
class K(dict):
    def __missing__(s,k):return False
pygame.key.get_pressed=lambda:K();pygame.mouse.get_pressed=lambda *a:(0,0,0);pygame.mouse.get_pos=lambda:(480,330)
f=forest.ForestScene(s,pygame.time.Clock(),copy.deepcopy(constants.DEFAULT_SAVE));f.room_intro_timer=0
p=f.player;p.x,p.y=f.map_w*24,f.map_h*24;f.cam_x,f.cam_y=p.x-400,p.y-300
f.enemies=[Enemy(p.x+dx,p.y+dy,t) for t,dx,dy in(("wolf",-190,-60),("wolf",170,-110),("ranged",-60,-170),("ranged",60,190),("melee",-60,20),("iron_warden",70,10))]
shots=[]
for i in range(260):
    p.hp=100;p.flinch_cooldown=9
    f._update([]);f.tick+=1
    if i in(140,143,146):
        for e in f.enemies[:]:
            if (i==140 and e.type in("melee","iron_warden")) or (i==143 and e.type=="ranged") or (i==146 and e.type=="wolf"):
                e.take_damage_swing(9999,1,0);f._award_exp(e);f._on_enemy_death(e)
                if e in f.enemies:f.enemies.remove(e)
    f._draw()
    if i in(4,30,62,100,150,200):shots.append(s.copy())
assert len(f.corpses)==6,len(f.corpses)
for i in range(500):f._update([]);f._draw()
assert not f.corpses,"corpses should fade"
c=pygame.Surface((1950,1000))
for i,x in enumerate(shots):c.blit(x.subsurface((75,50,650,500)),(i%3*650,i//3*500))
pygame.image.save(c,"foes.png");print("foes ok")
