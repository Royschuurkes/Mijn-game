import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
P=pygame
def right(f,on):M[2]=1 if on else 0
def go(f,n,draw=False):
    for _ in range(n):frame(f,(),draw)
# --- dodge slots
f=L();sp=f.player;keys[P.K_d]=True;used=0;t=0
for i in range(60):
    d=sp.dodges;frame(f,[key(P.K_SPACE)] if i%6==0 else []);used+=d-sp.dodges
ok("two dodges then empty",used==2 and sp.dodges==0,(used,sp.no_dodge_flash))
i=0;sp.dodge_refill=150;first=None
while sp.dodges<2 and i<400:
    go(f,1);i+=1
    if sp.dodges==1 and first is None:first=i
ok("slots return after 2.5 and 3.5 s",abs(first-150)<3 and abs(i-210)<3,(first,i))
f=L();f.player.save["armor"]={"cloak":"shadow_cloak"};ok("cloak gives third dodge",f.player.dodge_max==3)
# --- attack forever: no pause because of a resource
f=L();sp=f.player;n=0;gap=0;mg=0;last=0
for i in range(900):
    frame(f,[click()] if i%7==0 else []);act=sp.swing_timer>0 or sp.windup>0;gap=0 if act else gap+1;mg=max(mg,gap if i>5 else 0)
ok("never blocked from attacking",mg<=16,("longest pause",mg))
# --- click kept in freeze / early
f=L();sp=f.player;f.freeze.start(5);frame(f,[click()]);go(f,6);ok("click in freeze",sp.combo_step==1)
f=L();sp=f.player;frame(f,[click()]);go(f,5);frame(f,[click()]);t=0
while sp.combo_step<2 and t<30:go(f,1);t+=1
ok("early click",sp.combo_step==2 and t<12,t)
# --- styles
f=L("sword");sp=f.player;M[2]=1;frame(f,[click(3)]);ok("sword blocks",sp.blocking and sp.parry_timer>0)
M[0]=1;frame(f,[click()]);ok("right+left = whirlwind",sp.kind=="special" and sp.windup>0);go(f,11);ok("one turn",sp.turns==1 and sp.swing_timer>0)

f=L("sword");sp=f.player;M[0]=1;frame(f,[click()]);go(f,3);M[2]=1;frame(f,[click(3)]);ok("left then right quickly = whirlwind",sp.kind=="special",sp.kind);M[0]=M[2]=0
f=L("sword","wooden_shield");sp=f.player;M[2]=1;frame(f,[click(3)]);M[0]=1;frame(f,[click()]);ok("shield: right+left = whirlwind",sp.kind=="special" and (sp.swing_timer>0 or sp.windup>0));M[0]=0;go(f,30);ok("guard comes back up",sp.blocking)
f=L("sword");sp=f.player;frame(f,[click()]);go(f,9);M[2]=1;frame(f,[click(3)]);ok("block breaks off a swing",sp.blocking and sp.parry_timer>0)
f=L("dagger");sp=f.player;M[2]=1;frame(f,[click(3)]);ok("dagger: right = rush",sp.kind=="rush" and not sp.blocking)
f=L("hammer","wooden_shield");sp=f.player;M[2]=1;frame(f,[click(3)]);go(f,49);ok("hammer charges on right",sp.kind=="charged" and sp.charging>=48 and not sp.blocking);M[2]=0;go(f,1);ok("full power",sp.power==1 and sp.swing_timer>0)
f=L("hammer");sp=f.player;pos[:]=[540,300];M[2]=1;frame(f,[click(3)]);go(f,3);M[0]=1;frame(f,[click()]);x=sp.x
ok("hammer right+left = leap",sp.move["anim"]=="leap");M[0]=M[2]=0;air=0;hit=False
for i in range(60):
    go(f,1)
    if sp.airborne:air+=1;hit|=sp.take_damage(5,0,0)
ok("leap: safe in the air, lands at the mouse",air in(27,28) and not hit and 120<sp.x-x<155,(air,round(sp.x-x)))
f.player.dodge_buffer=9;go(f,1);ok("open after landing",sp.dodge_timer==0 and sp.recover>0,sp.recover);go(f,50);frame(f,[key(P.K_SPACE)]);ok("dodge works again",sp.dodge_timer>0)
# --- guard and stance
for w,sh in(("sword",None),("sword","wooden_shield"),("dagger","wooden_shield")):
    f=L(w,sh);sp=f.player;f._spawn("melee");e=f.enemies[0];e.x=sp.x+40;e.y=sp.y;f.enemies=[];aim(f,e);M[2]=1;frame(f,[click(3)]);go(f,20);n=0
    while not sp.stunned and n<20:n+=1;f._enemy_hits_player(e,e.x,e.y,35,sp.blocking);go(f,16)
    ok(f"guard {w} {sh}",sp.stunned,(n,"wolf bites until stunned, hp left",round(sp.hp)))
    h=sp.hp;frame(f,[click()]);a=sp.swing_timer;go(f,60);ok("  stun ends, stance full",a==0 and not sp.stunned and sp.stance.value==100)
# --- gains
f=L();sp=f.player;f._spawn("melee");e=f.enemies[0];e.x,e.y=sp.x+45,sp.y;e.speed=0;e.attack_cooldown=999;sp.stance.value=40;sp.stance.wait=999;aim(f,e);frame(f,[click()]);go(f,12);ok("hit restores stance",sp.stance.value>40,round(sp.stance.value))
sp.dodges=0;sp.dodge_refill=150;sp.parry_timer=5;r=f._guard(20,e.x,e.y,True);ok("parry returns a dodge",r=="parry" and sp.dodges==1)
# --- what you see is what hits: same reach for combo and special, right up to the tip
for w in [k for k in weapons.WEAPONS if weapons.WEAPONS[k]["type"]=="melee"]:
    r=weapons.reach(weapons.WEAPONS[w],weapons.WEAPONS[w]["combo"][0]);res=[]
    for d in(r+13-4,r+13+4):
        f=L(w);sp=f.player;f._spawn("melee");e=f.enemies[0];e.speed=0;e.attack_cooldown=999;e.x,e.y=sp.x+d,sp.y;h=e.hp;aim(f,e);frame(f);sp.save
        sp._begin(dict(weapons.WEAPONS[w]["combo"][0],step=0,windup=0),"combo",1);go(f,16);res.append(e.hp<h or e.hp<=0)
    ok("honest reach "+w,res==[True,False],(r,res))
# --- boss and enemy parry with a human reaction on the flash
def react(f,e,frames=200):
    sp=f.player;g=None
    for i in range(frames):
        aim(f,e);ev=[]
        if e.glint and g is None:g=0
        if g is not None:
            g+=1
            if g==14:ev=[click(3)]
        s0,h0=e.stance.value,sp.hp;frame(f,ev,True)
        if e.stance.value<s0:return "parry"
        if sp.hp<h0:return "hit"
for sh in(None,"wooden_shield"):
    for t in("wolf","melee","iron_warden","melee_boss","charge_boss"):
        f=L("sword",sh);sp=f.player
        if "boss" in t:
            f._spawn("boss");e=f.boss;e.x,e.y=sp.x+(110 if "melee" in t else 230),sp.y;getattr(e,"_start_"+t.split("_")[0])()
        else:
            f._spawn(t);e=f.enemies[0];e.x,e.y=sp.x+(150 if t=="wolf" else 60),sp.y;e.attack_cooldown=0
        r=react(f,e);ok(f"parry {t} {sh}",r=="parry",r)
# --- pressure
f=L();sp=f.player;mx=0
for t in["wolf"]*3+["melee"]*3+["ranged"]*2:f._spawn(t)
for i in range(1200):sp.hp=100;frame(f);mx=max(mx,sum(e.attacking for e in f.enemies))
ok("max two attackers",mx==2,mx)
f=L();sp=f.player;f._spawn("wolf");b=0;h=sp.hp
while sp.falls if hasattr(sp,"falls") else (f.falls==0 and b<3000):b+=1;frame(f)
ok("wolf kills in 3 bites",f.enemies and f.falls==1,(round(b/60,1),"s"))
