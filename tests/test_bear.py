# every boss state, screenshots + clipping + timing
import sys,os,random,math,copy,time;sys.dont_write_bytecode=True
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy");sys.path.insert(0,sys.argv[1])
import pygame;pygame.init();s=pygame.display.set_mode((800,600));random.seed(4)
import constants,sound,forest,graphics,enemy_art,entities as E;sound.init_sound()
import puppet
for w,(_,an,f) in enemy_art.ENEMIES.items():      # nothing may touch the frame edge, also while leaning
    count=set();bad={}
    for a in an:
        for i in range(len(an[a])):
            for d in range(8):
                c=puppet.Creature(w,d*math.tau/8);c.anim,c.spot=a,i;c.phase=i/len(an[a]);v=c.angle;c.lean=[2.5*math.cos(v),2.5*math.sin(v)];c.flow=[3*math.cos(v),3*math.sin(v)]
                al=pygame.surfarray.array_alpha(c.picture())
                if a!="sleep":count.add((len(c.points[3]),len(c.points[2])))
                if al[:2].any() or al[-2:].any() or al[:,:2].any() or al[:,-2:].any():bad[a]=bad.get(a,0)+1
    assert len(count)==1,(w,count)
    if bad:print("CLIPPED",w,bad)
class K(dict):
    def __missing__(s,k):return False
pygame.key.get_pressed=lambda:K();pygame.mouse.get_pressed=lambda *a:(0,0,0);pygame.mouse.get_pos=lambda:(400,300)
f=forest.ForestScene(s,pygame.time.Clock(),copy.deepcopy(constants.DEFAULT_SAVE))
f._load_room([p for p,r in f.floor_graph.items() if r["type"]=="boss"][0]);f.room_intro_timer=0
shots=[];b=f.boss;ts=[];seen=set()
def run(state,frames,grab):
    if state:getattr(b,"_start_"+state)()
    if state:b.x,b.y=f.map_w*24-40,f.map_h*24
    f.player.x,f.player.y=b.x+150,b.y+60
    if state=='jump':f.player.x-=310
    f.cam_x,f.cam_y=b.x-350,b.y-300
    for i in range(frames):
        f.player.hp=100;f.player.flinch_cooldown=5;b.attack_cooldown=99
        t=time.perf_counter();f._update([]);f.tick+=1;f._draw();ts.append(time.perf_counter()-t);seen.add(b.state)
        if i in grab:shots.append(s.copy())
run(None,30,(29,));run("melee",150,(22,34,40,62));run(None,60,());run("charge",130,(12,34,48));run(None,60,())
run("stamp",150,(30,70,76,80));run(None,60,());run("jump",190,(20,50,66,100));run(None,60,(40,))
b.hp=1;f._update([]);b.take_damage_swing(50,1,0);b.hp=0
for i in range(120):
    f._update([]);f.tick+=1;f._draw()
    if i in(20,110):shots.append(s.copy())
print("boss",f.boss,"corpses",f.corpses,"player hp",f.player.hp)
assert f.boss is None and f.corpses;f._load_room(f.current_pos);assert not f.corpses
ts.sort();print("states",sorted(seen),"ms avg",round(sum(ts)/len(ts)*1e3,1),"p99",round(ts[int(len(ts)*.99)]*1e3,1))
c=pygame.Surface((2000,1500))
for i,x in enumerate(shots):c.blit(x.subsurface((120,90,500,375)),(i%4*500,i//4*375)) if i<16 else None
for i,x in enumerate(shots[16:]):pygame.image.save(x,f'end{i}.png')
pygame.image.save(c,"boss.png");print(len(shots))
