import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
def ok(n,c,x=""):print("ok  " if c else "FAIL",n,x)
def go(f,n,ev={}):
    for i in range(n):frame(f,[click(ev[i])] if i in ev else [])
P=("dagger","shortsword")
# combo order and hands
f=L(*P);sp=f.player;S=[]
for i in range(70):
    frame(f,[click()] if i%4==0 else [])
    if sp.swing_timer==sp.swing_total and sp.swing_timer:S.append((sp.move["anim"],sp.combo_step))
ok("combo right, left, cross",[a for a,_ in S[:4]]==["stab","stabl","cross","stab"],S)
# damage per hand
f=L(*P);sp=f.player;f._spawn("iron_warden");e=f.enemies[0];e.x,e.y=sp.x+45,sp.y;e.hp=1e6;e.update=lambda *a:None;D=[];o=f._land_hit
def lh(t,d,*a):D.append((sp.move["anim"],round(d,1),sp.kind));o(t,d,*a)
f._land_hit=lh;aim(f,e);go(f,60,{0:1,10:1,20:1});ok("each hand its own weapon, cross hits twice",[d for _,d,_ in D]==[15.6,20.4,22.5,22.5],D)
# no block, no guard stab, sprint lunge still there, right+left
f=L(*P);sp=f.player;M[2]=1;go(f,60);ok("cannot block",not sp.blocking and sp._block_stats() is None);frame(f,[click()]);ok("left while right held = combo",sp.kind=="combo");M[2]=0
f=L(*P);sp=f.player;keys[pygame.K_LSHIFT]=keys[pygame.K_d]=True;go(f,8);frame(f,[click(3)]);ok("pounce from sprint",sp.kind=="rush");keys.clear()
f=L(*P);sp=f.player;keys[pygame.K_d]=True;frame(f,[key(pygame.K_SPACE)]);go(f,16,{4:3});ok("pounce remembered during dodge",sp.kind=="rush");keys.clear()
# stops in front of the target
for g in(60,100,140):
    f=L(*P);sp=f.player;f._spawn("melee");e=f.enemies[0];e.x,e.y=sp.x+g,sp.y;e.hp=1e6;e.update=lambda *a:None;h=[];o=f._land_hit
    f._land_hit=lambda *a,o=o:(h.append(1),o(*a));aim(f,e);w=999;frame(f,[click(3)])
    for i in range(21):
        frame(f)
        if sp.kind=="rush" and (sp.windup or sp.swing_timer):w=min(w,e.x-sp.x)
    ok(f"pounce at {g} hits once, not through",len(h)==1 and w>e.radius,(len(h),round(w)))
# off hand only next to a light weapon; switching while fighting
f=L("sword","dagger");ok("dagger next to sword ignored",f.player._off_weapon() is None and f.player._block_stats());go(f,40,{0:1,8:3},)
f=L(*P);frame(f,[key(pygame.K_7)]);print("   lab 7:",f.save["main_hand"],f.save["off_hand"])
f=L("dagger");Q=[]
for _ in range(5):frame(f,[key(pygame.K_8)]);Q.append(f.save["off_hand"])
ok("lab 8 cycles",Q==["wooden_shield","dagger","shortsword","wand",None],Q)
f=L("hammer","wooden_shield");frame(f,[key(pygame.K_8)]);ok("hammer: shield or nothing",f.save["off_hand"] is None)
# menu
f=L("sword");sv=f.save;sv["inventory_weapons"]=list(weapons.WEAPONS);sv["inventory_shields"]=["wooden_shield"];f.inv_cursor=f.inv_scroll=0;I=[e["key"] for e in f._inv_items()]
def menu(k,b):f.inv_cursor=I.index(k);f._handle_equip_events([key(b)])
menu("dagger",pygame.K_f);ok("F refused next to sword",sv["off_hand"] is None)
menu("dagger",pygame.K_RETURN);menu("dagger",pygame.K_f);ok("pair of daggers",(sv["main_hand"],sv["off_hand"])==("dagger","dagger"))
menu("shortsword",pygame.K_f);ok("mix",sv["off_hand"]=="shortsword")
f._draw_equip_menu();pygame.image.save(s,"menu.png")
menu("wooden_shield",pygame.K_RETURN);ok("shield replaces",sv["off_hand"]=="wooden_shield" and f.player._shield())
menu("shortsword",pygame.K_f);menu("sword",pygame.K_RETURN);ok("axe puts it away",sv["main_hand"]=="sword" and sv["off_hand"] is None)
f._handle_equip_events([pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=3,pos=(400,45))]);menu("sword",pygame.K_0);ok("no crash",True)
