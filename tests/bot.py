exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read())
import statistics as S
P=pygame;w,o=sys.argv[2],(None if sys.argv[3]=="-" else sys.argv[3])
MIX=dict(wolves=["wolf"]*3,camp=["melee","melee","ranged"],warden=["iron_warden"])
melee=w in("sword","dagger","hammer")
for name,kinds in MIX.items():
    R=[]
    for seed in range(6):
        random.seed(seed);f=L(w,o);sp=f.player;f.enemies.clear();[f._spawn(k) for k in kinds];t=0;hurt=0;idle=0;acts=0;hp=sp.hp;last=0;strafe=1
        while f.enemies and t<3600 and hurt<100:
            es=f.enemies;e=min(es,key=lambda e:math.hypot(e.x-sp.x,e.y-sp.y));dx,dy=e.x-sp.x,e.y-sp.y;d=math.hypot(dx,dy) or 1;aim(f,e);ev=[]
            if random.random()<.01:strafe*=-1
            want=(40 if melee or(o=="wand" and any(q.marked for q in es)) else 190)
            r=1 if d>want+30 else -1 if d<want-30 else 0
            mx,my=dx/d*r-dy/d*strafe*.8,dy/d*r+dx/d*strafe*.8
            for k,v in((P.K_d,mx>.35),(P.K_a,mx<-.35),(P.K_s,my>.35),(P.K_w,my<-.35)):keys[k]=v
            danger=any((getattr(q,"wolf_state","")=="dash" and math.hypot(q.x-sp.x,q.y-sp.y)<120) or (q.edef["ai"]=="melee" and 0<q.windup_timer<9 and math.hypot(q.x-sp.x,q.y-sp.y)<100) for q in es)
            # a human reacts now and then too late
            if danger and t-last>14 and random.random()<.35:ev=[key(P.K_SPACE)];last=t
            elif w=="longbow" and d>70:M[0]=not(sp.charging and sp.charging>=42)
            else:
                M[0]=0
                if t%6==0:
                    close=d<75 and not melee
                    ev=[click(3 if close and o!="wand" or (o=="wand" and d>70) or (w=="crossbow" and close) else 1)]
                    if w=="staff" and close:M[2]=M[0]=1;ev=[click(3),click()]
                    elif w=="staff":M[2]=0
            h=sp.hp;frame(f,ev);t+=1
            if sp.hp<h:hurt+=h-sp.hp
            sp.hp=100
            if sp._ready() and not sp.sprinting:idle+=1
        R.append((t/60,hurt,idle/max(1,t),not f.enemies))
    print(f"{w}+{o} {name:7} won {sum(r[3] for r in R)}/6  {S.mean(r[0] for r in R):5.1f}s  damage taken {S.mean(r[1] for r in R):4.0f}  hands free {S.mean(r[2] for r in R):.0%}")
