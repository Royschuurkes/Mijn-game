exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/test_kit.py").read().split("# 1 block")[0])
def both(f,order=(3,1),gap=0):
    for b in order:
        M[b-1]=1;frame(f,[click(b)])
        if b==order[0]:go(f,gap)
    M[0]=M[2]=0
for w,o in(("dagger",None),("shortsword",None),("dagger","dagger"),("dagger","wooden_shield"),("shortsword","dagger")):
  for order in((3,1),(1,3)):
   for gap in(0,4):
    f=L(w,o);sp=f.player;f.is_blocked=lambda x,y:False;e=dummy(f,100);H=rec(f);both(f,order,gap);d=sp.dodges;out=None
    go(f,14);x=sp.x-e.x;fx=sp.fx;go(f,40)
    S=[h for h in H if h[1]=="special"]
    ok(f"{w} {o} {order} gap {gap}",d==1 and x>25 and fx<-.9 and len(S)==1 and len(H)==1,(d,round(x),round(fx,1),H))
for w in("sword","hammer"):
    f=L(w);both(f);ok(w+" keeps its own special",f.player.move["anim"] in("spin","leap"))
f=L("dagger");sp=f.player;sp.dodges=0;sp.dodge_refill=200;e=dummy(f,100);H=rec(f);both(f);go(f,50);ok("no dodge left: no step, the click still works",not any(h[1]=="special" for h in H) and sp.dodges==0,H)
f=L("dagger");sp=f.player;f.is_blocked=lambda x,y:False;pos[:]=[700,300];x=sp.x;both(f);x1=[];
for i in range(45):frame(f)
ok("no enemy: slips ahead",80<sp.x-x<140,round(sp.x-x))
f=L("dagger");sp=f.player;M[2]=1;frame(f,[click(3)]);go(f,60);frame(f,[click()]);ok("left while right is held long: stab",sp.kind=="combo")
# reward: against real attacks, at every moment of the attack
def real(k,start,delay,w=("dagger",None),d=70):
    f=L(*w);sp=f.player;f.is_blocked=lambda x,y:False
    if k=="boss":f._spawn("boss");e=f.boss;e.x,e.y=sp.x+110,sp.y;e.hp=e.hp_max=1e6;getattr(e,"_start_"+start)()
    else:f._spawn(k);e=f.enemies[0];e.x,e.y=sp.x+(150 if k in("wolf","ranged") else 60),sp.y;e.attack_cooldown=0;e.hp=e.hp_max=1e6
    t=0
    while not e.attacking and t<200:aim(f,e);frame(f);t+=1
    go(f,delay,aimat=e)
    if not e.attacking:return None
    H=rec(f);h=sp.hp;aim(f,e);both(f);go(f,20);c=sp.caught;go(f,14)
    return c,sum(x[3] for x in H),h-sp.hp,H[0][4] if H else None,e.attacking
for k,s_ in(("wolf",0),("melee",0),("ranged",0),("iron_warden",0),("boss","melee"),("boss","charge"),("boss","stamp")):
    r=[real(k,s_,q) for q in(0,6,12,18,24)];r=[x for x in r if x]
    ok(f"during attack {k} {s_ or 0}",all(x[1]>50 or x[2]>0 for x in r) and (k=="boss" or sum(x[2]>0 for x in r)<=1),r)
f=L("dagger");sp=f.player;e=dummy(f,100,"wolf");H=rec(f);both(f);go(f,40);print("   calm:",H);f._spawn("wolf");print("   wolf hp",f.enemies[-1].hp_max)
# trees around the enemy, never inside one
bad=0;stuck=0;N=0
for i in range(150):
    f=L("dagger");sp=f.player;sp.x,sp.y=random.uniform(150,f.map_w*48-150),random.uniform(150,f.map_h*48-150)
    if not sp._free(sp.x,sp.y) or f.is_blocked(int(sp.x//48),int(sp.y//48)):continue
    a=random.uniform(0,6.28);f._spawn("melee");e=f.enemies[0];e.x,e.y=sp.x+math.cos(a)*90,sp.y+math.sin(a)*90;e.update=lambda *a:None;e.hp=1e6;frame(f)
    if not sp._free(sp.x,sp.y):continue
    f.cam_x,f.cam_y=sp.x-400,sp.y-300;aim(f,e);H=rec(f);both(f);go(f,40);N+=1;bad+=not sp._free(sp.x,sp.y);stuck+=not H
ok("between trees",bad==0,(N,"tries, in a tree:",bad,", no hit:",stuck))
# film
B=pygame.Surface((12*220,4*220))
for j,(w,o,k) in enumerate((("dagger",None,"melee"),("dagger","dagger","wolf"),("shortsword","wooden_shield","iron_warden"),("dagger",None,"boss"))):
    f=L(w,o);f.show_help=False;sp=f.player;f.is_blocked=lambda x,y:False;f._spawn(k);e=f.boss if k=="boss" else f.enemies[0];e.x,e.y=sp.x+(150 if k=="wolf" else 85 if k!="boss" else 120),sp.y+10;e.hp=1e6;e.attack_cooldown=0
    if k=="boss":e._start_melee()
    t=0
    while not e.attacking and t<200:aim(f,e);frame(f,draw=True);t+=1
    cx,cy=(sp.x+e.x)/2,(sp.y+e.y)/2;aim(f,e);both(f)
    for i in range(12):
        x,y=int(cx-f.cam_x),int(cy-f.cam_y);q=pygame.Surface((220,220));frame(f,draw=True);x,y=int(cx-f.cam_x),int(cy-f.cam_y);q.blit(s,(0,0),(x-110,y-120,220,220));B.blit(q,(i*220,j*220));frame(f,draw=True)
pygame.image.save(B,"ss.png")
