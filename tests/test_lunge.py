import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
for w,sh in(("sword","wooden_shield"),("dagger","wooden_shield")):
  for held in(0,1):
    f=L(w,sh);sp=f.player;f._spawn("melee");e=f.enemies[0];e.x,e.y=sp.x+45,sp.y;e.hp=1e6;e.update=lambda *a:None;hits=0;kinds=set();up=0
    o=f._land_hit
    def lh(*a):
        global hits
        hits+=1;kinds.add(sp.kind);o(*a)
    f._land_hit=lh;M[2]=held;aim(f,e)
    if held:frame(f,[click(3)]);[frame(f) for _ in range(12)]
    for i in range(300):frame(f,[click()] if i%5==0 else []);up+=sp.blocking
    print(f"   {w} {sh} block held {held}: {hits} hits, {(1e6-e.hp)/5:.0f} dmg/s, {kinds}, guard up {up*100//300}%")
    if held:ok("no combo behind guard",kinds=={"guard"} and sp.combo_step==0)
# whirlwind: pushes a ring of wolves away, one hit each; can it be spammed
for w in("sword",):
    f=L(w);sp=f.player;f.is_blocked=lambda x,y:False;W=[]
    for k in range(6):
        f._spawn("wolf");e=f.enemies[-1];a=k*math.tau/6;e.x,e.y=sp.x+math.cos(a)*55,sp.y+math.sin(a)*55;e.attack_cooldown=999;e.hp=1e6;W.append(e)
    n={};o=f._land_hit
    def lh(t,*a):n[t.id]=n.get(t.id,0)+1;o(t,*a)
    f._land_hit=lh;M[2]=1;frame(f,[click(3)]);frame(f,[click()]);M[2]=0;S=[]
    for i in range(70):
        frame(f,draw=True)
        if i%4==0 and w=="sword":S.append(s.subsurface((210,130,380,340)).copy())
    d=[round(math.hypot(e.x-sp.x,e.y-sp.y)) for e in W];ok(f"{w} whirlwind throws all six away",min(d)>110 and len(n)==6 and max(n.values())==1,(d,list(n.values())))
    if S:
        c=pygame.Surface((380*5,340*3))
        for i,x in enumerate(S[:15]):c.blit(x,(i%5*380,i//5*340))
        pygame.image.save(c,"whirl.png")
    f=L(w);sp=f.player;f._spawn("iron_warden");e=f.enemies[0];e.x,e.y=sp.x+45,sp.y;e.hp=1e6;e.update=lambda *a:None;M[2]=1
    for i in range(600):aim(f,e);frame(f,[click()] if i%5==0 else [])
    print(f"   {w} whirlwind spam {(1e6-e.hp)/10:.0f} dmg/s")
