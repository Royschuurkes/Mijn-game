exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
P=pygame
def dummy(f,d,k="melee",real=False):
    f._spawn(k);e=f.enemies[-1];e.x,e.y=f.player.x+d,f.player.y;e.hp=e.hp_max=1e6;e.attack_cooldown=999
    if not real:e.update=lambda *a:None
    aim(f,e);return e
def rec(f):
    H=[];o=f._land_hit
    def lh(t,d,*a):o(t,d,*a);H.append((f.tick,f.player.kind,f.player.move["anim"],round(d),t.last_reaction))
    f._land_hit=lh;return H
def go(f,n,ev={},aimat=None):
    for i in range(n):
        if aimat:aim(f,aimat)
        frame(f,ev.get(i,[]))
# 1 block + stab with shield, pose, guard stays up
for w in("sword","dagger","shortsword"):
    f=L(w,"wooden_shield");sp=f.player;e=dummy(f,48);H=rec(f);M[2]=1;frame(f,[click(3)]);go(f,30);f._draw();a=sp.anim_state;pose=sp._pose()[0];up=0;hit=0
    ok(w+"+shield raises the shield, sword at the hip",a=="block" and pose=="guard" and sp.blocking)
    for i in range(150):aim(f,e);frame(f,[click()] if i%5==0 else [],True);up+=sp.blocking
    ok("  stabs from guard, shield always up",{h[1] for h in H}=={"guard"} and up==150,(len(H),"stabs",sum(h[3] for h in H)/2.5,"dmg/s"))
    sp.flinch_cooldown=0;sp.parry_timer=0;h0=sp.hp;n=len(H);f._enemy_hits_player(e,e.x,e.y,20,sp.blocking);ok("  a blow during the stab is blocked",h0-sp.hp<6 and not sp.flinch_timer,round(h0-sp.hp,1))
for w,sh in(("sword",None),("sword","wooden_shield")):
    for gap,want in((0,"special"),(4,"special"),(8,"special"),(16,"guard"),(60,"guard")):
        f=L(w,sh);sp=f.player;M[2]=1;frame(f,[click(3)]);go(f,gap);M[0]=1;frame(f,[click()]);go(f,3);ok(f"{w} {sh} left {gap+1} frames after right: {want}",sp.kind==want,sp.kind)
    f=L(w,sh);sp=f.player;M[0]=1;M[2]=1;frame(f,[click(),click(3)]);go(f,2);ok("  same frame: special",sp.kind=="special",sp.kind)
# 2 rush
for w in("dagger","shortsword"):
    f=L(w);sp=f.player;f.is_blocked=lambda x,y:False;pos[:]=[700,300];x=sp.x;d0=sp.dodges;frame(f,[click(3)]);t=1
    while not sp._ready() and t<200:frame(f);t+=1
    ok(w+" rush",sp.dodges==d0 and 75<sp.x-x<97,(f"{sp.x-x:.0f}px in {t} frames"))
    f=L(w);sp=f.player;e=dummy(f,110);H=rec(f);frame(f,[click(3)]);go(f,60);ok("  one stab",len(H)==1,H)
f=L("dagger","shortsword");sp=f.player;e=dummy(f,110);H=rec(f);frame(f,[click(3)]);t=1
while not sp._ready() and t<200:frame(f);t+=1
ok("dual rush: leap and four stabs from one click",[h[2] for h in H]==["pounce","stab","stabl","stab","stabl"],(H,t,"frames"))
f=L("dagger","dagger");sp=f.player;f.is_blocked=lambda x,y:False;pos[:]=[700,300];x=sp.x;frame(f,[click(3)]);go(f,21);ok("  leap shorter than a dodge",sp.x-x<96,round(sp.x-x));frame(f,[key(P.K_SPACE)]);go(f,8);ok("  dodge breaks it off",not sp.queue)
# 3 cross pushes away, right click catches up
for k in("wolf","melee","ranged"):
    f=L("dagger","dagger");sp=f.player;f.is_blocked=lambda x,y:False;e=dummy(f,45,k,True);H=rec(f);t=0;d=[];caught=None;T0=None
    while t<160:
        aim(f,e);ev=[]
        cr=[h for h in H if h[2]=="cross"]
        if len(cr)<2:ev=[click()] if t%5==0 else []
        elif T0 is None:T0=t
        elif t==T0+12:ev=[click(3)]
        frame(f,ev);t+=1
        if T0 is not None:d.append(round(e.x-sp.x))
        if any(h[1]=="rush" for h in H) and caught is None:caught=(t-T0,e.attacking,e.flinch_timer)
    ok(f"cross throws {k} back, rush catches it",T0 and max(d[:14])>85 and caught,(T0,d[:28:3],caught,sum(h[1]=="rush" for h in H),"rush hits"))
# 4 lunge after dodge
for w,o in(("sword",None),("sword","wooden_shield"),("dagger",None),("dagger","dagger"),("shortsword",None),("hammer",None)):
  for c in(3,11,18):
    f=L(w,o);sp=f.player;f.is_blocked=lambda x,y:False;keys[P.K_d]=True;pos[:]=[790,300];frame(f,[key(P.K_SPACE)]);x=sp.x;n=sp.dodges;keys.clear();go(f,40,{c:[click()]} if 0 else {});
    f=L(w,o);sp=f.player;f.is_blocked=lambda x,y:False;keys[P.K_d]=True;pos[:]=[790,300];x=sp.x;frame(f,[key(P.K_SPACE)]);keys.clear();ks=[];nxt=None;end=None;L0=None
    for t in range(1,110):
        frame(f,[click()] if t==c or (t>c+10 and t%4==0) else [])
        if sp.kind=="lunge" and L0 is None and sp.swing_timer:L0=t;xs=sp.x
        if L0 and end is None and not sp.swing_timer:end=t;xe=sp.x
        if end and sp.kind=="combo" and nxt is None:nxt=t
    if c==3 or not(L0 and nxt):ok(f"{w} {o} click {c}: lunge, then combo",L0 and nxt and sp.dodges<2 ,(f"starts {L0}, {xe-xs:.0f}px, breather {nxt-end} frames" if L0 and nxt else (L0,nxt)))
f=L();sp=f.player;keys[P.K_d]=True;frame(f,[key(P.K_SPACE)]);go(f,24);frame(f,[click()]);ok("too late: plain combo",sp.kind=="combo")
f=L();sp=f.player;keys[P.K_LSHIFT]=keys[P.K_d]=True;go(f,12);frame(f,[click()]);ok("sprint + left: plain combo",sp.kind=="combo" and sp.combo_step==1)
f=L("hammer");sp=f.player;keys[P.K_LSHIFT]=keys[P.K_d]=True;go(f,12);frame(f,[click()]);ok("hammer too",sp.kind=="combo")
ok("no axe","axe" not in weapons.WEAPONS)
f=L("sword");f.save["inventory_weapons"]=["sword","axe"];ok("axe in an old save is ignored",len([e for e in f._inv_items() if e["cat"]=="Weapon"])==1)
