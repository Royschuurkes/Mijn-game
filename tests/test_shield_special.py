import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
for w in("sword",):
    for order in((3,1),(1,3)):
        f=L(w,"wooden_shield");sp=f.player
        for b in order:M[b-1]=1;frame(f,[click(b)])
        ok(f"{w}+shield {order} = whirlwind",sp.kind=="special" and not sp.blocking)
        M[0]=0;t=0
        while not sp.blocking and t<99:frame(f);t+=1
        ok("  guard comes back up",sp.blocking,f"after {t} frames")
f=L("dagger","wooden_shield");sp=f.player;M[2]=1;frame(f,[click(3)]);[frame(f) for _ in range(12)];frame(f,[click()]);ok("dagger+shield = guard stab",sp.kind=="guard")
f=L("hammer","wooden_shield");sp=f.player;M[2]=1;frame(f,[click(3)]);M[0]=1;frame(f,[click()]);ok("hammer: still earthquake",sp.kind=="special" and sp.move["anim"]=="leap")
for w in("sword",):
  for sh in(None,"wooden_shield"):
    for mode in("combo","whirl"):
      f=L(w,sh);sp=f.player;f._spawn("iron_warden");e=f.enemies[0];e.x,e.y=sp.x+45,sp.y;e.hp=1e6;e.update=lambda *a:None;M[2]=int(mode=="whirl");up=0
      if M[2]:frame(f,[click(3)]);[frame(f) for _ in range(12)]
      for i in range(600):aim(f,e);frame(f,[click()] if i%5==0 else []);up+=sp.blocking
      print(f"   {w} {sh} {mode}: {(1e6-e.hp)/10:.0f} dmg/s, guard up {up/6:.0f}%")
f=L("sword","wooden_shield");f.show_help=False;sp=f.player;M[2]=1;frame(f,[click(3)],draw=True);frame(f,[click()],draw=True);R=[]
for i in range(36):
    frame(f,draw=True)
    if i%2==0:R.append(pygame.transform.scale(s.subsurface((int(sp.x-f.cam_x)-90,int(sp.y-f.cam_y)-100,180,170)),(270,255)))
c=pygame.Surface((270*6,255*3))
for i,x in enumerate(R):c.blit(x,(i%6*270,i//6*255))
pygame.image.save(c,"ws.png")
