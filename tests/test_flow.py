import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
def foe(f,t,d):
    f._spawn(t);e=f.enemies[-1];e.x,e.y=f.player.x+d,f.player.y;e.attack_cooldown=999;return e
W=weapons.WEAPONS
# step: against a target from far and near, standing still, backwards
for w in W:
    for i,m in enumerate(W[w]["combo"]):
        r=[]
        for mode in("still","walk","back","far","near"):
            f=L(w);sp=f.player;pos[:]=[600,300];frame(f)
            if mode in("far","near"):
                e=foe(f,"iron_warden",(weapons.reach(W[w])+40) if mode=="far" else 40);e.speed=0;e.update=lambda *a:None
                aim(f,e);frame(f)
            if mode in("walk","back"):keys[pygame.K_d if mode=="walk" else pygame.K_a]=True;[frame(f) for _ in range(10)]
            f._update_sword_hits=lambda:None
            sp._begin(dict(m,windup=0),"combo",i+1);x=sp.x;[frame(f) for _ in range(m["swing_frames"])]
            r.append(f"{mode} {sp.x-x:.0f}"+(f" gap {e.x-sp.x:.0f}" if mode in("far","near") else ""))
        print("    ",w,i+1,r)
# flow: sweep 2 starts where sweep 1 is
for w in("sword","dagger"):
    f=L(w);sp=f.player;pos[:]=[600,300];prev=None;jump=0;seen=set();idle=0
    for t in range(70):
        frame(f,[click()] if t%5==0 else [],draw=True);b=sp.blades[1][0];seen.add(sp.combo_step)
        if prev is not None:jump=max(jump,abs(entities.angle_diff(prev,b)))
        prev=b;hm=sp.anim_state in("idle","walk","settle") and t>3;idle+=hm and sp.anim_state!="settle"
        if hm:print("   ",w,t,sp.anim_state,sp.combo_step,sp.recover)
    ok(f"flow {w}: biggest blade jump per frame, idle frames while mashing",jump<42 and idle==0,(round(jump),idle,seen))
# follow-through can always be cancelled
for what in("dodge","block","swing"):
    f=L("sword");sp=f.player;pos[:]=[600,300];frame(f,[click()])
    while not sp.swing_timer:frame(f)
    while sp.swing_timer:frame(f)
    if what=="dodge":frame(f,[key(pygame.K_SPACE)]);c=sp.dodge_timer>0;n=1
    elif what=="block":M[2]=1;frame(f,[click(3)]);n=1;c=sp.blocking and sp.parry_timer>0
    else:
        frame(f,[click()]);n=1
        while not sp.swing_timer and n<30:frame(f);n+=1
        c=n<=8
    ok("follow-through cancels into "+what,c,n)
# pressure
for w in("sword","hammer","dagger"):
    for t in("wolf","melee"):
        f=L(w);sp=f.player;e=foe(f,t,50);e.hp=e.hp_max=1e6;log=[];hold=[];loose=None;glint=None;hit=None;brk=None
        o=f._land_hit
        def lh(target,*a):o(target,*a);log.append(target.last_reaction);hold.append(target.flinch_timer)
        f._land_hit=lh;og=e._show_glint
        def sg():
            global glint
            glint=glint or T;og()
        e._show_glint=sg;h0=sp.hp
        for T in range(1,500):
            aim(f,e);d=math.hypot(e.x-sp.x,e.y-sp.y);keys[pygame.K_d]=e.x>sp.x+20 and d>45;keys[pygame.K_a]=e.x<sp.x-20 and d>45;keys[pygame.K_s]=e.y>sp.y+20 and d>45;keys[pygame.K_w]=e.y<sp.y-20 and d>45
            frame(f,[click()] if T%7==0 else [])
            if e.attacking and not loose:loose=(T,len(log))
            if e.broken:brk=T;break
            if sp.hp<h0:hit=T;break
        ok(f"{w} mash on {t}",bool(loose or brk) and (not hit or (glint and hit-glint>=14)),dict(loose=loose,glint=glint,hit=hit,brk=brk,log=log[:9],hold=hold[:9]))
# parry then combo breaks it
for t in("wolf","melee"):
    f=L("sword");sp=f.player;e=foe(f,t,50);e.hp=e.hp_max=1e6;frame(f);aim(f,e);f._on_parry(e);n=0;brk=None;hits=0;o=f._land_hit
    def lh(target,*a):
        global hits
        o(target,*a);hits+=1
    f._land_hit=lh
    for T in range(1,260):
        aim(f,e);d=e.x-sp.x;keys[pygame.K_d]=d>45;frame(f,[click()] if T%7==0 else [])
        if e.broken and not brk:brk=(T,hits)
        if brk and not e.broken:break
    ok(f"parry + combo breaks {t}, then free hits",bool(brk),(brk,hits))
