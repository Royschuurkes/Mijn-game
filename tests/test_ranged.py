exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read())
P=pygame
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
def free(f):f.is_blocked=lambda x,y:False
def dummy(f,d,k="melee",hp=1e6,ay=0):
    f._spawn(k);e=f.enemies[-1];e.x,e.y=f.player.x+d,f.player.y+ay;e.hp=e.hp_max=hp;e.update=lambda *a:None;aim(f,e);return e
def rec(f):
    H=[];o=f._land_hit
    def lh(t,d,nx,ny,data,shot=None):
        h=t.hp;o(t,d,nx,ny,data,shot);H.append((f.tick,shot.kind if shot else data["anim"],round(h-t.hp),t.last_reaction,t.id))
    f._land_hit=lh;return H
def go(f,n,ev={},at=None):
    for i in range(n):
        if at:aim(f,at)
        frame(f,ev.get(i,[]),True)

if 1:
    pass
part=sys.argv[2]
if part=='dps':
    # --- damage per second, left button only and best mix
    for w,o in(("sword",None),("dagger","dagger"),("hammer",None),("shortbow",None),("longbow",None),("crossbow",None),("wand",None),("staff",None),("dagger","wand")):
        for d in((45,) if w in("sword","dagger","hammer") and o!="wand" else (45,200)):
            f=L(w,o);free(f);sp=f.player;x0,y0=sp.x,sp.y;e=dummy(f,d);e._push=lambda *a:None;H=rec(f);T=600
            for t in range(T):
                e.x,e.y=x0+d,y0;aim(f,e);sp.x,sp.y=x0,y0;ev=[]
                if w=="longbow":M[0]=not(sp.charging and sp.charging>=40)
                elif w=="crossbow" and d<60 and not sp.loaded:ev=[click(3)] if t%5==0 else []
                elif o=="wand":
                    ev=[click(3 if (d>100 or not e.marked) else 1)] if t%5==0 else []
                elif t%5==0:ev=[click()]
                e.broken_timer=0;e.stance.reset();frame(f,ev)
            print(f"     {w}+{o} at {d}: {sum(h[2] for h in H)/T*60:.0f} dps, {len(H)/T*60:.1f} hits/s")
if part=='moves':
    # --- every button does its own thing
    def press(w,o,act,d=120,hp=1e6,k="melee",n=80):
        f=L(w,o);free(f);sp=f.player;e=dummy(f,d,k,hp);H=rec(f);x=sp.x;s0=sp.dodges;kinds=set()
        for t in range(n):
            aim(f,e);ev=[]
            if act=="left" and t==0:ev=[click()]
            if act=="right" and t==0:ev=[click(3)]
            if act=="both":
                if t==0:M[2]=1;ev=[click(3)]
                if t==2:M[0]=1;ev=[click()]
                if t==5:M[:]=[0,0,0]
            if act=="dodge":
                keys[P.K_d]=t<3
                if t==1:ev=[key(P.K_SPACE)]
                if t==9:ev=[click()]
            frame(f,ev,True)
            if sp.move:kinds.add((sp.kind,sp.move["anim"]))
        return f,sp,e,H,kinds,x,s0
    W=[("shortbow",None),("longbow",None),("crossbow",None),("wand",None),("staff",None),("dagger","wand"),("shortsword","wand")]
    want={("shortbow","both"):("special","shoot",6),("longbow","both"):("special","loft",4),("crossbow","both"):("special","aim",3),("wand","both"):("special","invoke",5),("staff","both"):("special","plant",0),
     ("shortbow","right"):("rush","hop",1),("longbow","right"):("rush","kick",0),("crossbow","right"):("rush","bash",0),("wand","right"):("rush","gust",0),
     ("shortbow","dodge"):("lunge","shoot",1),("longbow","dodge"):("lunge","shoot",1),("crossbow","dodge"):("lunge","aim",1),("wand","dodge"):("lunge","cast",1),("staff","dodge"):("lunge","sweep_right",0),
     ("shortbow","left"):("combo","shoot",1),("longbow","left"):("draw","shoot",1),("crossbow","left"):("combo","aim",1),("wand","left"):("combo","cast",1),("staff","left"):("combo","hurl",1)}
    for (w,a),(k,an,n) in want.items():
        f,sp,e,H,kinds,x,s0=press(w,None,a,(130 if a=="dodge" else 45) if n==0 and a!="both" else 100 if a!="both" else 90);ok(f"{w} {a}: {k} {an}",(k,an) in kinds and len(H)>=max(1,n),(len(H),"hits",sorted({h[1:4] for h in H})))
    for w in("dagger","shortsword"):
        f,sp,e,H,kinds,*_=press(w,"wand","right");ok(w+"+wand right: spark, mark",("rush","castl") in kinds and e.marked>0,H)
        m=e.marked;h=len(H);sp.x=e.x-45;go(f,25,{0:[click()]},e);ok("  stab bursts the mark",not e.marked and H[h][2]>=weapons.MARK_DAMAGE+13,H[h:])
        f,sp,e,H,kinds,*_=press(w,"wand","both",80);ok("  special stays the shadow step",("special","shadow") in kinds and any(h[1]=="stab" for h in H),(sorted(kinds),H))
        f=L(w,"wand");free(f);sp=f.player;e=dummy(f,45);H=rec(f);[(aim(f,e),setattr(e,'x',sp.x+45),frame(f,[click()] if t%5==0 else [],True)) for t in range(70)];ok("  left: stab stab gust",[h[1] for h in H][:3]==["stab","stab","gustl"],H[:4])
    # --- the hop: backwards, shorter than a dodge
    f,sp,e,H,kinds,x,_=press("shortbow",None,"right");ok("hop goes back, less than a dodge",-96<sp.x-x<-60,round(sp.x-x))
    f=L("shortbow");sp=f.player;sp.x+=30;tx=int(sp.x//48);f.is_blocked=lambda a,b:a<=tx-1;pos[:]=[790,300];go(f,40,{0:[click(3)]});ok("hop against trees stays out of them",sp.x-13>=tx*48-1,round(sp.x-tx*48))
if part=='rules':
    # --- longbow
    def draw(n,d=(120,180,240)):
        f=L("longbow");free(f);sp=f.player;es=[dummy(f,q) for q in d];H=rec(f);aim(f,es[0]);M[0]=1;frame(f,[click()])
        for _ in range(n-1):frame(f,[],True)
        M[0]=0;go(f,40);return H,sp
    for n in(3,20,39,41,50,60,120):
        H,sp=draw(n);print("     drawn",n,"frames:",[h[1:4] for h in H])
    ok("on the flash it goes through all three",len(draw(43)[0])==3);ok("too late: one",len(draw(70)[0])==1);ok("a tap still shoots",len(draw(1)[0])==1)
    f=L("longbow");free(f);sp=f.player;e=dummy(f,45);M[0]=1;frame(f,[click()]);go(f,25);M[2]=1;frame(f,[click(3)]);go(f,12);ok("kick out of a drawn bow",sp.move and sp.move["anim"]=="kick");M[2]=0;go(f,30);ok("  still holding: draws again",sp.kind=="draw" and sp.charging)
    f=L("longbow");free(f);sp=f.player;M[0]=1;frame(f,[click()]);go(f,25);keys[P.K_d]=True;x=sp.x;go(f,20);ok("walks while drawing",20<sp.x-x<40,round(sp.x-x));frame(f,[key(P.K_SPACE)]);go(f,3);ok("dodge out of a drawn bow",sp.dodge_timer>0);go(f,25);ok("  and draws on",sp.kind=="draw")
    # --- crossbow
    f=L("crossbow");free(f);sp=f.player;e=dummy(f,200);H=rec(f);go(f,20,{0:[click()]},e);ok("empty after a shot",not sp.loaded and len(H)==1);go(f,20,{0:[click()]},e);ok("a click on an empty one only loads",len(H)==1)
    f=L("crossbow");free(f);sp=f.player;e=dummy(f,200);H=rec(f);go(f,30,{0:[click()]},e);t=0
    while not sp.loaded:frame(f);t+=1
    ok("loads by itself",t<60,t);go(f,20,{0:[click()]},e);ok("  shoots again",len(H)==2);frame(f,[key(P.K_SPACE)]);ok("dodge loads",sp.loaded)
    f=L("crossbow");free(f);sp=f.player;e=dummy(f,42);H=rec(f);go(f,16,{0:[click()]},e);e.x=sp.x+42;go(f,20,{0:[click(3)]},e);ok("stock loads when it lands",sp.loaded,H)
    f=L("crossbow");free(f);sp=f.player;pos[:]=[700,300];go(f,16,{0:[click()]});go(f,20,{0:[click(3)]});ok("  not when it misses",not sp.loaded)
    f=L("crossbow");free(f);sp=f.player;e=dummy(f,200);H=rec(f)
    sp.loaded=False;sp.reload=52;go(f,40,{0:[click()]},e);ok("a click a little early is remembered",len(H)==1)
    # --- shots and the world
    f=L("shortbow");sp=f.player;tx=int(sp.x//48)+2;f.is_blocked=lambda a,b:a>=tx;e=dummy(f,200);H=rec(f);go(f,40,{0:[click()]},e);ok("a tree stops an arrow, it stays in there",not H and len(f.planted)==1 and not f.shots)
    f=L("shortbow");sp=f.player;tx=int(sp.x//48);sp.x=tx*48+48-14;f.is_blocked=lambda a,b:a>=tx+1;pos[:]=[790,300];go(f,40,{0:[click()]});ok("nose against a tree: no shot through it",len(f.planted)==1 and f.planted[0].x<tx*48+60,f.planted and round(f.planted[0].x-tx*48))
    f=L("staff");free(f);sp=f.player;pos[:]=[sp.x-f.cam_x+150,sp.y-f.cam_y];e=dummy(f,185);pos[:]=[sp.x-f.cam_x+150,sp.y-f.cam_y];H=rec(f);go(f,60,{0:[click()]});ok("orb bursts where you point",len(H)==1 and H[0][1]=="orb",H)
    f=L("staff");free(f);sp=f.player;es=[dummy(f,150,ay=y) for y in(-80,0,80)];H=rec(f);M[2]=1;frame(f,[click(3)]);[ (aim(f,es[1]),frame(f,[],True)) for _ in range(56)];ok("ring grows while he charges",sp.aiming_at()[2]>100);M[2]=0;go(f,30,{},es[1]);ok("fire from below hits all three",len(H)==3,H)
    f=L("wand");free(f);sp=f.player;pos[:]=[790,300]
    for a in(40,70,100):f.arrows.append(entities.Arrow(sp.x+a+40,sp.y,-10,0,25))
    h=sp.hp;go(f,20,{0:[click(3)]});ok("gust sweeps arrows away",sp.hp==h and not f.arrows)
    f=L("wand");free(f);sp=f.player;e=dummy(f,220,ay=70);H=rec(f);pos[:]=[790,300];go(f,60,{0:[click()]});ok("spark finds its way",len(H)==1,H)
    f=L("wand","wooden_shield");free(f);sp=f.player;e=dummy(f,150);H=rec(f);M[2]=1;frame(f,[click(3)]);go(f,12,{},e);ok("wand+shield blocks",sp.blocking);go(f,40,{0:[click()]},e);ok("  spark from behind the shield",len(H)==1 and sp.blocking,H)
    f=L("longbow");free(f);sp=f.player;f._spawn("iron_warden");e=f.enemies[-1];e.x,e.y=sp.x+400,sp.y;e.aggro=False;aim(f,e);M[0]=1;frame(f,[click()]);go(f,42,{},e);M[0]=0;go(f,30,{},e);ok("shot from afar wakes the Warden",e.aggro)
    f=L("shortbow");free(f);es=[dummy(f,60,hp=5),dummy(f,60,hp=5)];n=f.save["exp"];go(f,30,{0:[click()]},es[0]);ok("dead once",len(f.enemies)==1,(f.save["exp"]-n))
    # --- off hands
    for m,o,fits in(("dagger","wand",True),("wand","dagger",False),("sword","wand",False),("shortbow","wand",False),("staff","wand",False),("wand","wand",False)):
        sv=dict(main_hand=m,off_hand=None);ok(f"{m} + {o}: {fits}",weapons.toggle_off_hand(sv,o)==fits and (sv["off_hand"]==o)==fits)
    sv=dict(main_hand="dagger",off_hand="wand");weapons.equip_weapon(sv,"sword");ok("wand is put away with a sword",sv["off_hand"] is None)
    # --- all weapons through room changes, menu, help
    f=L("sword")
    for i in range(12):
        f._next_weapon();go(f,5,{0:[click()]});[f._next_off_hand() or go(f,3) for _ in range(5)];f.equip_menu_active=True;f.save["inventory_weapons"]=list(weapons.WEAPONS);f.inv_cursor=i;f._draw();f.equip_menu_active=False
    ok("menu and help draw for every weapon",True)
    f=L("staff");go(f,6,{0:[click()]});f._load_room((0,0));ok("new room: nothing left in the air",not f.shots and not f.zones and not f.player.fired);go(f,20)
if part=='rules':
    for w,o in(("shortbow",None),("longbow",None),("crossbow",None),("wand",None),("staff",None),("dagger","wand")):
        f=L(w,o);sp=f.player;f._spawn("boss");b=f.boss;b.x,b.y=sp.x+110,sp.y;b.hp=60;f._spawn("melee");t=0
        while f.boss and t<500:
            aim(f,b);sp.hp=100;M[0]=(w=="longbow" and t%60<44);frame(f,[click(3)] if t%23==0 else [click()] if t%5==0 and w!="longbow" else [],t%2==0);t+=1
        ok(f"{w} {o} brings the bear down",f.boss is None,t);go(f,20)
    # hit, dead or another weapon halfway a draw or a charge
    for w,b in(("longbow",0),("staff",2),("shortbow",0),("crossbow",0)):
        f=L(w);sp=f.player;M[b]=1;frame(f,[click(b+1)]);go(f,12);f.god_mode=sp.god_mode=False;sp.flinch_cooldown=0;sp.take_damage(5,sp.x+30,sp.y);go(f,6)
        ok(f"{w}: a blow breaks it off",sp.flinch_timer>0 and not sp.charging and not sp.windup);go(f,30)
        for k in weapons.WEAPONS:weapons.equip_weapon(f.save,k);go(f,4)
        weapons.equip_weapon(f.save,w);go(f,20);sp.hp=0;f._draw();M[b]=0
    ok("switching halfway draws fine",True)
