src=open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/film_helpers.py").read().split("P=[(")[0]
exec(src)
w,o,act,kind=sys.argv[-4:];o=None if o=="-" else o
KINDS=dict(pack=["wolf"]*7,mix=["melee","wolf"])[kind]
random.seed(3);f=L(w,o);f.save["armor"]=KN;f.show_help=False;f.enemies.clear();f.god_mode=True
for k in KINDS:f._spawn(k)
ts=[]
for t in range(480):
    for e in f.enemies:e.hp=9999
    ev=fight(90,30,6,14,1,D if t%80<40 else A)(f,t) or []
    if act=="both" and t%70==6:M[:]=[1,0,1];ev=[click(3),click()]
    if act=="both" and t%70==10:M[:]=[0,0,0]
    if act=="both" and 6<t%70<60:ev=[e for e in ev if t%70==6]
    if act=="hold":M[0]=t%62<50;ev=[]
    a=time.perf_counter();frame(f,ev,True);ts.append((time.perf_counter()-a)*1e3)
    pygame.event.pump();pygame.display.flip();f.clock.tick(60)
T=sorted(ts[60:]);print(w,o,act,kind,"median %.1f p95 %.1f p99 %.1f"%(T[len(T)//2],T[int(len(T)*.95)],T[int(len(T)*.99)]))
