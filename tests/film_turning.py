exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/film_helpers.py").read().split("\nP=[(")[0])
S=130
R=[("sword",None,0),("sword","wooden_shield",0),("sword","wooden_shield",1),("dagger","dagger",0),("hammer",None,0),("sword",None,1)]
B=pygame.Surface((8*S,len(R)*S))
f=None
for j,(w,o,bl) in enumerate(R):
    f=L(w,o);f.save["armor"]={};f.show_help=False;f.enemies.clear();f.endless=False
    M[:]=[0,0,0];LN=[]
    real=graphics.draw_held
    def dh(su,key,g,t,*a,**k):LN.append(math.hypot(t[0]-g[0],t[1]-g[1]));return real(su,key,g,t,*a,**k)
    graphics.draw_held=dh;out=[]
    for d in range(8):
        a=d*math.tau/8
        for t in range(26):
            look(f,120*math.cos(a),120*math.sin(a));go();M[2]=bl
            frame(f,[click(3)] if bl and t==0 and d==0 else [],True)
        out.append(round(LN[-1]))
        x,y=int(f.player.x-f.cam_x),int(f.player.y-f.cam_y);B.blit(s,(d*S,j*S),(x-65,y-75,S,S))
    graphics.draw_held=real;print(w,o,bl,out)
pygame.image.save(pygame.transform.scale_by(B,1.8),"film.png")
