import os;exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"helpers.py")).read())
# a real wolf against a player that only mashes the combo
for w in weapons.WEAPONS:
    kills=[];lost=[];leaps=[]
    for seed in range(12):
        random.seed(seed);f=L(w);sp=f.player;f._spawn("wolf");e=f.enemies[0];lp=0;st="";d0=0
        for i in range(1800):
            aim(f,e);d=math.hypot(e.x-sp.x,e.y-sp.y)
            keys[pygame.K_d]=e.x>sp.x+20 and d>45;keys[pygame.K_a]=e.x<sp.x-20 and d>45;keys[pygame.K_s]=e.y>sp.y+20 and d>45;keys[pygame.K_w]=e.y<sp.y-20 and d>45
            fl=e.flinch_timer>0;h=sp.hp;frame(f,[click()] if i%8==0 and d<weapons.reach(weapons.WEAPONS[w])+25 else [])
            d0+=max(0,h-sp.hp)
            if e.wolf_state=="windup" and st!="windup":lp+=1
            st=e.wolf_state
            if not f.enemies:kills.append(i/60);break
        lost.append(d0);leaps.append(lp)
    print(f"{w:7} kills {len(kills)}/12 avg {sum(kills)/max(1,len(kills)):.1f}s  hp lost avg {sum(lost)/12:.0f}  leaps {sum(leaps)/12:.1f}")
