import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
# bowling
f=L("hammer");sp=f.player;f._spawn("wolf");f._spawn("wolf");a,b=f.enemies;a.x,a.y=sp.x+50,sp.y;b.x,b.y=sp.x+110,sp.y
for e in(a,b):e.update_=e.update
aim(f,a);b.attack_cooldown=a.attack_cooldown=999;hb=b.hp;frame(f,[click()]);f._land_hit(a,20,1,0,{"hitstop":2});w=0
sp.swing_timer=0
for i in range(30):frame(f,draw=True);w=max(w,b.flinch_timer)
ok("launched wolf bowls over the next",b.hp<hb and w>20,(hb-b.hp,w))
# tree
f=L("hammer");sp=f.player;f._spawn("melee");e=f.enemies[0];e.x,e.y=sp.x+45,sp.y;h=e.hp;o=f.is_blocked;tx=int((sp.x+45)//48)+1
f.is_blocked=lambda x,y:x>=tx or o(x,y)
e.take_damage_swing(5,1,0,impact=3);
for i in range(20):frame(f,draw=True)
ok("tree hurts once",h-e.hp==17,h-e.hp)
e.hp=5;e.pressure=0;e.defiant=0;e.x-=20;e.take_damage_swing(1,1,0,impact=3);[frame(f,draw=True) for _ in range(20)];ok("smashed to death counts",e not in f.enemies and len(f.corpses)==1)
# burning kills in time
f=L();f._spawn("melee");e=f.enemies[0];e.hp=5;e.burning_timer=360;e.burning_tick=3;e.may_attack=False;[frame(f) for _ in range(200)];ok("burning kills",e not in f.enemies)
# zoom comes back
f=L();f._camera_punch(1.1);z=f.cam_zoom;[frame(f,draw=True) for _ in range(50)];ok("zoom punches and returns",z==1.1 and f.cam_zoom==1.0)
f.shake.kick(1,0,8);k=f.shake.update();ok("kick",k[0]<0 and k[1]==0,k)
# pictures of heavy blows
S=[]
for w,mk in(("hammer","combo"),("hammer","special"),("sword","combo")):
    f=L(w);f.show_help=False;sp=f.player;f._spawn("melee");e=f.enemies[0];e.x,e.y=sp.x+62,sp.y;e.hp=1e6;e.attack_cooldown=999;aim(f,e);frame(f)
    n=len(weapons.WEAPONS[w]["combo"]);m=weapons.WEAPONS[w][mk];sp._begin(m[-1] if mk=="combo" else m,mk,n)
    while sp.windup:frame(f,draw=True)
    g=0
    for t in range(200):
        frame(f,draw=True)
        if f.scars or (w=="sword" and e.hp<1e6):
            if g%5==0:S.append(s.subsurface((int(sp.x-f.cam_x)-110,int(sp.y-f.cam_y)-120,250,210)).copy())
            g+=1
        if g>=30:break
c=pygame.Surface((250*6,210*4))
for i,x in enumerate(S[:24]):c.blit(x,(i%6*250,i//6*210))
pygame.image.save(c,"heavy.png");print(len(S))
