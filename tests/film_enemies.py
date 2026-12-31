exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/film_helpers.py").read().split("\nP=[(")[0])
S=170;N=12
def show(kind,x,y,start,every,do=None):
    random.seed(4);f=L("sword",None);f.show_help=False;f.enemies.clear();f.endless=False;f.god_mode=f.player.god_mode=True
    if kind=="bear":f.boss=e=entities.Boss(f.player.x+x,f.player.y+y)
    else:f._spawn(kind);e=f.enemies[-1];e.x,e.y=f.player.x+x,f.player.y+y
    out=[];cx=cy=None
    for t in range(start+N*every):
        look(f,x,y);go();ev=[]
        if do:do(f,e,t)
        frame(f,ev,True)
        if t>=start and (t-start)%every==0 and len(out)<N:
            q=pygame.Surface((S,S));q.blit(s,(0,0),(int(e.x-f.cam_x)-85,int(e.y-f.cam_y)-100,S,S));out.append(q)
    return out
def kill(f,e,t):
    if t==8:
        k=f.corpses.append(e.corpse());f.enemies.remove(e) if e in f.enemies else setattr(f,"boss",None)
def hit(f,e,t):
    if t==6:e.take_damage_swing(5,1,0,impact=2);f._jolt(e,1,0,2,False,False);e.hp=500
R=[("wolf",250,60,4,4),("wolf",170,10,30,6),("melee",220,-90,4,4),("melee",60,10,10,4),("ranged",150,120,4,8),("iron_warden",200,60,4,4),("iron_warden",70,20,12,5),("bear",260,80,4,5),("bear",100,20,20,6),
("wolf",120,30,4,4,kill),("melee",120,60,4,4,kill),("bear",200,60,6,6,kill),("melee",100,60,4,2,hit)]
if __name__=="__main__":
    B=pygame.Surface((N*S,len(R)*S))
    for j,r in enumerate(R):
        for i,q in enumerate(show(*r)):B.blit(q,(i*S,j*S))
    for k in(0,1):pygame.image.save(B.subsurface((0,k*7*S,N*S,min(7,len(R)-7*k)*S)),"f%d.png"%k)
