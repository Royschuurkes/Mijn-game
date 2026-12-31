exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read())
P=pygame
# weapon, off, action, aim(x,y), enemy dist, frames
A=dict(
 sb=[("shortbow",None,"left",(120,20),0),("shortbow",None,"left",(-60,-90),0),("shortbow",None,"right",(100,20),0),("shortbow",None,"both",(100,40),0),("shortbow",None,"walk",(100,10),0),("shortbow",None,"idle",(80,60),0)],
 lb=[("longbow",None,"hold",(120,10),0),("longbow",None,"hold",(20,100),0),("longbow",None,"hold",(10,-100),0),("longbow",None,"right",(60,10),45),("longbow",None,"both",(110,40),0),("longbow",None,"idle",(80,-40),0)],
 cb=[("crossbow",None,"left",(120,10),0),("crossbow",None,"left",(-20,100),0),("crossbow",None,"right",(60,10),45),("crossbow",None,"both",(90,40),70),("crossbow",None,"reload",(90,30),0),("crossbow",None,"idle",(-80,-40),0)],
 wa=[("wand",None,"left",(120,10),0),("wand","wooden_shield","left",(20,100),0),("wand",None,"right",(80,20),60),("wand",None,"both",(100,-30),0),("dagger","wand","right",(100,20),70),("dagger","wand","left",(60,10),45)],
 st=[("staff",None,"left",(120,20),0),("staff",None,"left",(-90,-40),0),("staff",None,"rhold",(90,30),0),("staff",None,"both",(60,10),45),("staff",None,"lunge",(80,20),60),("staff",None,"idle",(60,60),0)])
which=sys.argv[2]; W,H=150,150; COLS=12
B=P.Surface((COLS*W,len(A[which])*H))
for j,(w,o,act,(ax,ay),ed) in enumerate(A[which]):
    f=L(w,o);f.show_help=False;f.enemies.clear();f.endless=True;sp=f.player;f.is_blocked=lambda x,y:False
    if ed:
        f._spawn("melee");e=f.enemies[-1];n=math.hypot(ax,ay);e.x,e.y=sp.x+ax/n*ed,sp.y+ay/n*ed;e.hp=e.hp_max=1e6;e.attack_cooldown=9999
    step={"hold":6,"rhold":6,"reload":7,"both":4}.get(act,3)
    if act=="walk":step=3
    c=0
    for t in range(8+step*COLS):
        pos[:]=[sp.x-f.cam_x+ax,sp.y-f.cam_y+ay];ev=[];u=t-6
        keys.clear()
        if act=="left" and u>=0 and u%6==0:ev=[click()]
        if act=="walk":
            keys[P.K_d]=True
            if u>=0 and u%6==0:ev=[click()]
        if act=="reload" and u==0:ev=[click()]
        if act=="reload" and u>30:keys[P.K_d]=True
        if act=="right" and u==0:ev=[click(3)]
        if act=="both" and u==0:ev=[click(3),click()];M[:]=[1,0,1]
        if act=="both" and u==3:M[:]=[0,0,0]
        if act in("hold","rhold"):
            b=0 if act=="hold" else 2
            if u==0:ev=[click(b+1)]
            M[b]=1 if 0<=u<(44 if b==0 else 54) else 0
        if act=="lunge":
            if u==0:keys[P.K_a]=True;ev=[key(P.K_SPACE)]
            if u==8:ev=[click()]
        if act=="idle" and t>20:keys[P.K_d]=True
        frame(f,ev,True)
        if u>=0 and u%step==0 and c<COLS:
            x,y=int(sp.x-f.cam_x),int(sp.y-f.cam_y);B.blit(s,(c*W,j*H),(x-W//2,y-H//2-8,W,H));c+=1
P.image.save(B,sys.argv[3])
