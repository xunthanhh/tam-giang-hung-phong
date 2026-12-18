"""Store progress at scene boundaries without saving active combat."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from game.campaign import GEAR
from game.campaign_data import SCENES, PIER_WAVES
from game.campaign_defense import WAVE_SIZES


SAVE_PATH = Path(__file__).resolve().parents[1]/'save'/'den_cuoi_canh_ba.json'


def load_checkpoint(path=SAVE_PATH):
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):
        return None
    if not isinstance(saved,dict) or saved.get('version')!=1:
        return None
    enemy_count=1+sum(WAVE_SIZES)+sum(len(scene.enemies)+len(scene.reinforcements) for scene in SCENES)
    enemy_count+=sum(len(wave) for wave in PIER_WAVES[1:])
    # After the guild defense, missions can be replayed with the same character.
    max_defeated=None if saved.get('defense_completed') is True else enemy_count
    bounds = {'scene':(0,len(SCENES)-1),'health':(1,100),'defeated':(0,max_defeated),
              'parries':(0,None),'retries':(0,None)}
    for key,(minimum,maximum) in bounds.items():
        value = saved.get(key)
        if type(value) is not int or value<minimum or (maximum is not None and value>maximum):
            return None
    if type(saved.get('difficulty',1)) is not int or saved.get('difficulty',1) not in (0,1,2) or type(saved.get('river_pass',False)) is not bool:
        return None
    if any(type(saved.get(key,False)) is not bool for key in ('home_return','return_reported','awaiting_reward','lien_hoan_unlocked','siege_active','siege_completed','defense_completed','finale_completed')):
        return None
    for field,_,items in GEAR:
        value=saved.get(field,0)
        if type(value) is not int or value not in range(len(items)):
            return None
    for field in ('reward_rank','pending_reward'):
        if type(saved.get(field,0)) is not int or saved.get(field,0) not in range(5):
            return None
    return saved


def save_checkpoint(game, path=SAVE_PATH):
    progress = {'version':1,'scene':game.index,'health':game.health,'defeated':game.defeated,
                'parries':game.parries,'retries':game.retries,**{field:getattr(game,field) for field,_,_ in GEAR},'difficulty':game.difficulty,'river_pass':game.river_pass}
    progress.update(home_return=game.home_return,return_reported=game.home_return and game.mode=='guild_rest')
    progress.update(reward_rank=game.reward_rank,pending_reward=game.pending_reward,
                    awaiting_reward=game.mode=='mission_reward',lien_hoan_unlocked=game.lien_hoan_unlocked,
                    siege_active=game.siege_active,siege_completed=game.siege_completed,defense_completed=game.defense_completed,
                    finale_completed=game.finale_completed)
    path.parent.mkdir(parents=True,exist_ok=True)
    pending=None
    try:
        with NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,delete=False) as handle:
            pending=Path(handle.name)
            json.dump(progress,handle,ensure_ascii=False)
        pending.replace(path)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
    return progress
