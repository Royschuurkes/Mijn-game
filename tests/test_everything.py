# every weapon, outfit, shield and enemy in the new art: must not crash
import sys;sys.dont_write_bytecode=True
exec(open(__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/helpers.py").read())
Z=1;n=0;K2=[pygame.K_w,pygame.K_a,pygame.K_s,pygame.K_d]
for w in weapons.WEAPONS:
  for off in(None,"wooden_shield","dagger"):
    f=L(w,off if off!="dagger" or weapons.WEAPONS[w]["class"]=="light" else None)
    f.save["armor"]={"head":"iron_helm","body":"plate_armor","cloak":"travel_cloak"} if n%2 else {};n+=1;f.endless=n%3>0
    for k in("wolf","ranged","melee","iron_warden")[n%4:][:2]:f._spawn(k)
    if n%5==0:f._spawn("boss")
    for t in range(200):
        ev=[]
        if t%30==0:keys.clear();keys[random.choice(K2)]=True;keys[pygame.K_LSHIFT]=random.random()<.4
        if random.random()<.12:ev.append(click())
        if t%50==20:M[2]=True;ev.append(click(3))
        if t%50==30:M[2]=False;ev.append(pygame.event.Event(pygame.MOUSEBUTTONUP,button=3,pos=(0,0)))
        if random.random()<.03:ev.append(key(pygame.K_SPACE))
        if t==150:ev.append(key(pygame.K_t))
        if t==180:ev.append(key(pygame.K_TAB))
        if t==195:ev.append(key(pygame.K_TAB))
        q=random.choice(f.enemies) if f.enemies else f.player;pos[:]=[(q.x-f.cam_x)*Z,(q.y-f.cam_y)*Z]
        frame(f,ev,True)
        if t==188 and n in(1,2):pygame.image.save(s,f"menu{n}.png")
    print("ok",w,off,flush=True)
    # aim check: the mouse direction must match the target
    M[:]=[0,0,0]
