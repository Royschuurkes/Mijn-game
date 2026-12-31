import sys,os,shutil;sys.dont_write_bytecode=True
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy")
for n in("wardrobe.py","art_render.py","character.py","puppet.py","enemy_art.py","armor.py","savegame.json"):shutil.copy(sys.argv[1]+"/"+n,".")
sys.path.insert(0,".");sys.path.insert(1,sys.argv[1])
import pygame,wardrobe as W,json
w=W.Wardrobe();E=pygame.event.Event
for i in range(60):assert w.step([])
assert not w.error,w.error;w.outfit={};w.cycle("head",1);w.cycle("body",2);w.cycle("cloak",1);print(w.outfit)
assert json.load(open("savegame_test.json"))["armor"]==w.outfit
for i in range(60):w.step([])
pygame.image.save(w.screen,"wardrobe.png")
for who in ("wolf","archer","swordsman","warden","bear"):
    w.pick_who(who)
    for i in range(20):w.step([])
    assert not w.error,(who,w.error)
w.pick_anim('rear')
for i in range(60):w.step([])
assert not w.error,w.error;pygame.image.save(w.screen,'bear.png')
w.pick_who("player");p="character.py";src=open(p,encoding="utf8").read();old=os.path.getmtime(p)
open(p,"w",encoding="utf8").write(src+"\nx = = 1\n");os.utime(p,(old+5,old+5));w.tick=19;w.step([]);assert w.error;print("typo:",w.error)
open(p,"w",encoding="utf8").write(src);os.utime(p,(old+9,old+9));w.tick=19;w.step([]);assert not w.error;print("wardrobe ok")
