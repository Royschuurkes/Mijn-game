exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/film_helpers.py").read().split("def scene(")[0])
exec("def go"+open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/film_helpers.py").read().split("def go",1)[1].split("P=[(")[0])
import entities
W,H=230,190
def scene(w,off,armor,foe,click_at,frames,hp=None,plan=None,dist=58):
    f=L(w,off);f.save["armor"]=armor;f.show_help=False;f.enemies.clear();f.endless=False;out=[]
    random.seed(5)
    if foe=="bear":
        f.boss=e=entities.Boss(f.player.x+80,f.player.y+10)
    else:
        f._spawn(foe);e=f.enemies[-1]
    e.x,e.y=f.player.x+dist+(22 if foe=="bear" else 0),f.player.y+10
    for a in("fx","fy"):setattr(e,a,(-1.0,0.0)[a=="fy"])
    if hp:e.hp=hp
    for t in range(max(frames)+1):
        look(f,120,20);go()
        ev=plan(f,t,e) or [] if plan else [click(b) for c,b in click_at if c==t]
        frame(f,ev,True)
        if t in frames:
            x,y=int(f.player.x-f.cam_x),int(f.player.y-f.cam_y);q=pygame.Surface((W,H));q.blit(s,(0,0),(x-60,y-100,W,H));out.append(q)
    return out
def hurt(f,t,e):
    if t==6:f.god_mode=False;f.player.god_mode=False;f.player.dodge_timer=f.player.flinch_cooldown=0;f._damage_player(6,e.x,e.y) if hasattr(f,"_damage_player") else None
R=lambda a,n,st:[a+i*st for i in range(n)]
P=[("sword",None,{},"wolf",[(3,1)],R(8,9,3),900),
("sword",None,{},"melee",[(3,1),(24,1),(45,1)],R(10,9,8),900),
("dagger","dagger",{},"melee",[(3,1),(14,1),(25,1),(36,1)],R(6,9,7),900),
("hammer",None,{},"melee",[(3,1)],R(24,9,4),900),
("sword",None,{},"iron_warden",[(3,1),(24,1)],R(8,9,4),900),
("hammer",None,{},"bear",[(3,1)],R(24,9,4),None),
("sword",None,{},"ranged",[(3,1)],[10,13,16,20,26,34,50,90,170],1)]
if __name__=="__main__":
    B=pygame.Surface((9*W,len(P)*H))
    for j,r in enumerate(P):
        for i,q in enumerate(scene(*r)):B.blit(q,(i*W,j*H))
    pygame.image.save(B,"film.png");pygame.image.save(pygame.transform.scale_by(B.subsurface((0,0,5*W,4*H)),2),"a.png")
    pygame.image.save(pygame.transform.scale_by(B.subsurface((4*W,3*H,5*W,4*H)),2),"b.png")
