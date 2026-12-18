"""Regression checks for mission boundaries, rescue gating and the earned move."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from game.campaign import Campaign,Input,Enemy
from game.campaign_siege import CELL_X,SAFE_X
from game.campaign_save import save_checkpoint,load_checkpoint
from tools.demo_siege import SiegeBot


class MissionChecks(unittest.TestCase):
    def camp(self):
        g=Campaign();g.enter(6);return g

    def test_guarded_cell_stays_closed(self):
        g=self.camp();g.x=CELL_X;g.interact()
        self.assertIsNone(g.cell_opened_at)
        self.assertEqual(len(g.enemies),16)

    def test_cell_opens_once_and_no_empty_dialogue_after_open(self):
        g=self.camp();g.x=CELL_X;g.enemies=[];g.interact()
        self.assertEqual(len(g.enemies),8)
        g.action='';g.interact()
        self.assertEqual(len(g.enemies),8)
        self.assertEqual(g.dialogue,-1)

    def test_rescued_brothers_wait_for_player_and_blocking_guard(self):
        g=self.camp();g.x=CELL_X;g.enemies=[];g.interact()
        g.time+=4;g.enemies=[];g.x=CELL_X+600
        g.update_siege(.5);self.assertEqual(g.siege_rescued_x,CELL_X)
        g.x=CELL_X+250;g.enemies=[Enemy.spawn('guard',CELL_X+120)]
        g.update_siege(.5);self.assertEqual(g.siege_rescued_x,CELL_X)
        g.enemies=[];g.update_siege(.5);self.assertGreater(g.siege_rescued_x,CELL_X)

    def test_cannot_leave_without_rescue_and_returns_to_guild(self):
        g=self.camp();g.x=g.scene.length-80;g.enemies=[];g.pending_wave=False
        g.interact();self.assertIsNone(g.travel)
        g.cell_opened_at=0.;g.time=10;g.siege_rescued_x=SAFE_X
        g.update_siege(.1);g.interact()
        self.assertEqual(g.travel.destination,0)
        self.assertTrue(g.travel.homecoming)
        self.assertTrue(g.siege_completed)

    def test_idle_player_can_die(self):
        g=self.camp();g.x=750;g.mounted_allies=[]
        for _ in range(60*60):
            g.step(1/60,Input())
            if g.mode=='lost':break
        self.assertEqual(g.mode,'lost')

    def test_checkpoint_retains_earned_skill_and_mission_completion(self):
        g=self.camp();g.lien_hoan_unlocked=True;g.siege_completed=True
        g.enter(0);g.restore_homecoming(True)
        with TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_checkpoint(g,path)
            h=Campaign();h.resume(load_checkpoint(path))
        self.assertTrue(h.lien_hoan_unlocked and h.siege_completed and h.home_return)
        h.begin_siege_briefing();self.assertFalse(h.siege_briefing)

    def test_reward_survives_save_and_requires_claim(self):
        g=Campaign();g.restore_homecoming(True);g.mode='mission_reward'
        with TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_checkpoint(g,path)
            h=Campaign();h.resume(load_checkpoint(path))
        self.assertEqual(h.mode,'mission_reward');self.assertFalse(h.lien_hoan_unlocked)
        h.step(3,Input(interact=True));self.assertTrue(h.lien_hoan_unlocked)
        self.assertEqual(h.mode,'guild_rest')
        self.assertEqual(h.dialogue,-1)

    def test_heavy_hold_does_not_trigger_combo_release_then_heavy_does(self):
        g=self.camp();g.enemies=[];g.mounted_allies=[];g.pending_wave=False;g.lien_hoan_unlocked=True
        for _ in range(60):
            g.step(1/60,Input(heavy=True));self.assertNotEqual(g.action,'lien_hoan')
        for _ in range(24):g.step(1/60,Input())
        for _ in range(40):
            g.step(1/60,Input(heavy=True))
            if g.action=='lien_hoan':break
        self.assertEqual(g.action,'lien_hoan')
        for _ in range(240):g.step(1/60,Input())
        self.assertEqual(g.air_height,0.);self.assertEqual(g.action,'')

    def test_full_mission_briefing_gear_route_battle_rescue_and_report(self):
        g=Campaign();g.lien_hoan_unlocked=True;g.restore_homecoming(True);b=SiegeBot();visited=set()
        for _ in range(180*60):
            visited.add(g.index);g.step(1/60,b.decide(g))
            self.assertNotEqual(g.mode,'lost')
            if g.siege_completed and g.mode=='guild_rest':break
        self.assertEqual(visited,{0,5,6})
        self.assertTrue(g.siege_completed and g.home_return)
        self.assertEqual(g.mode,'guild_rest')


if __name__=='__main__':unittest.main(verbosity=2)
