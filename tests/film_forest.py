exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/film_helpers.py").read().split("\nP=[(")[0])

def full(kind,x,y,n,mood=None,fire=None,bear=False):
    random.seed(4);f=L("sword",None);f.save["armor"]=KN;f.show_help=False;f.enemies.clear();f.endless=False;f.god_mode=f.player.god_mode=True
    if mood:f.floor_graph[(0,0)]["type"]=mood
    if fire:f.campfire_positions=[(f.player.x+fire[0],f.player.y+fire[1])]
    for i,k in enumerate(kind):
        if k=="bear":f.boss=entities.Boss(f.player.x+x,f.player.y+y);continue
        f._spawn(k);f.enemies[-1].x=f.player.x+(x if i%2 else -x);f.enemies[-1].y=f.player.y+y-40*i
    for t in range(n):
        look(f,x,y);go();frame(f,[],True)
    return s.copy()
P=[full(["melee","wolf"],150,60,30),full(["melee","ranged","melee"],110,40,40,fire=(40,-60)),full(["bear"],170,-40,40,"boss"),full([],170,-40,300,"rest",(70,30))]
B=pygame.Surface((1600,1200))
for i,q in enumerate(P):B.blit(q,(i%2*800,i//2*600))
pygame.image.save(B,"air.png")
pygame.image.save(pygame.transform.scale(B.subsurface((230,230,400,150)),(1600,600)),"z.png")
