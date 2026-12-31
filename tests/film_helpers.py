import os;os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,time
src=open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read()
if 'real' in sys.argv:src=src.replace('SDL_VIDEODRIVER="dummy",','').replace('set_mode((800,600))','set_mode((800,600),pygame.SCALED|pygame.FULLSCREEN)')
exec(src)
KN={"head":"iron_helm","body":"plate_armor","cloak":"travel_cloak"}
def scene(w,off,armor,plan,n,every,enemy=False):
    f=L(w,off);f.save["armor"]=armor;f.show_help=False;f.enemies.clear();out=[];ts=[]
    f.endless=True
    if enemy:f._spawn("melee");f._spawn("wolf")
    for t in range(n):
        ev=plan(f,t) or [];a=time.perf_counter();frame(f,ev,True);ts.append((time.perf_counter()-a)*1e3)
        if 'real' in sys.argv:pygame.event.pump();pygame.display.flip();f.clock.tick(60)
        if t%every==0:
            x,y=int(f.player.x-f.cam_x),int(f.player.y-f.cam_y);q=pygame.Surface((150,150));q.blit(s,(0,0),(x-75,y-90,150,150));out.append(q)
    return out,ts
def go(*ks):
    keys.clear()
    for k in ks:keys[k]=True
W_,A,S_,D,SH=pygame.K_w,pygame.K_a,pygame.K_s,pygame.K_d,pygame.K_LSHIFT
def look(f,x,y):pos[:]=[f.player.x-f.cam_x+x,f.player.y-f.cam_y+y]
def run(k,x,y,sh=False,stop=40):
    def p(f,t):
        look(f,x,y);go(*(([k]+([SH] if sh else [])) if t<stop else []))
    return p
def fight(x,y,start=6,gap=14,btn=1,walk=None):
    def p(f,t):
        look(f,x,y);go(*([walk] if walk else []))
        if t>=start and (t-start)%gap==0:
            return [click(btn)]
    return p
def block(f,t):
    look(f,60,60);go(*([D] if t>10 else []));M[2]=1
    return [click(3)] if t==1 else []
def misc(f,t):
    look(f,100,30);go(*([D] if 3<t<30 else []))
    if t==6:return[key(pygame.K_SPACE)]
    if t==34:f.player.god_mode=False;f.player.dodge_timer=f.player.flinch_cooldown=0;f.player.take_damage(1,f.player.x+50,f.player.y)
    if t==60:f.player.flinch_cooldown=0;f.player.god_mode=False;f.player.take_damage(9999,f.player.x+50,f.player.y)
def lunge(f,t):
    look(f,150,20);go(D,SH)
    return [click()] if t==24 else []
P=[("sword",None,{},run(D,100,0),60,5),("sword",None,{},run(S_,0,100),60,5),("sword","wooden_shield",{},run(W_,0,-100),60,5),("greatsword" if "greatsword" in weapons.WEAPONS else "axe",None,KN,run(D,100,10,True),60,5),
("sword",None,{},fight(90,30),60,5),("dagger","dagger",{"head":"hood","cloak":"shadow_cloak"},fight(90,30,6,9),60,5),("sword","wooden_shield",KN,block,60,5),("sword",None,{},misc,120,10),("sword",None,KN,lunge,60,5),("hammer" if "hammer" in weapons.WEAPONS else "sword",None,{},fight(-80,60),60,5)]
B=pygame.Surface((12*150,len(P)*150));T=[]
for j,r in enumerate(P):
    o,ts=scene(*r);T+=ts[10:]
    for i,q in enumerate(o[:12]):B.blit(q,(i*150,j*150))
o,ts=scene("sword",None,KN,fight(90,30,6,14,1,D),300,25,True);T+=ts[10:]
T.sort();print("frame ms median %.1f p95 %.1f max %.1f"%(T[len(T)//2],T[int(len(T)*.95)],T[-1]))
pygame.image.save(B,"film.png")
