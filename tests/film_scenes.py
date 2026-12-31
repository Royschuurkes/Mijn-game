exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read())
P=pygame
def scene(w,o,act,kinds,shots,name,mouse=(150,20),helpon=False):
    random.seed(4);f=L(w,o);f.show_help=helpon;f.enemies.clear();sp=f.player;f.god_mode=False;f.endless=True
    for i,k in enumerate(kinds):
        f._spawn(k);e=f.enemies[-1];a=-.5+i*.5;e.x,e.y=sp.x+math.cos(a)*(130+20*i),sp.y+math.sin(a)*(130+20*i)
    for t in range(max(shots)+1):
        pos[:]=[sp.x-f.cam_x+mouse[0],sp.y-f.cam_y+mouse[1]];ev=act(f,sp,t) or []
        frame(f,ev,True)
        if t in shots:P.image.save(s,f"{name}{t}.png")
def left(f,sp,t):return [click()] if t>4 and t%6==0 else []
def both(f,sp,t):
    M[:]=[1,0,1] if 5<=t<9 else [0,0,0];return [click(3),click()] if t==5 else []
def rhold(f,sp,t):
    M[2]=5<=t<62;return [click(3)] if t==5 else []
def sbl(f,sp,t):return [click(3 if t<40 else 1)] if t>4 and t%6==0 else []
j=sys.argv[2]
if j=="a":scene("shortbow",None,both,["wolf","melee","wolf"],[26],"sb",helpon=True);scene("longbow",None,both,["melee","ranged","melee"],[66],"lb")
if j=="b":scene("crossbow",None,both,["melee","wolf","melee"],[21,24],"cb",(110,20));scene("wand",None,both,["melee","wolf","melee"],[32],"wa")
if j=="c":scene("staff",None,rhold,["melee","wolf","melee"],[58,78],"st",(150,40));scene("dagger","wand",sbl,["melee","melee","wolf"],[30],"sp")
