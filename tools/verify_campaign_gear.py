"""Check equipment selection, rewards at each playable boundary and old saves."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from game.campaign import Campaign, Input, Travel
from game.campaign_save import save_checkpoint, load_checkpoint


class GearChecks(unittest.TestCase):
    def test_departure_checkpoint_keeps_first_prize_until_claimed(self):
        g=Campaign();g.enter(1);g.travel=Travel(2)
        g.step(g.travel.fade_out+.01,Input())
        self.assertEqual(g.pending_reward,1)
        with TemporaryDirectory() as folder:
            path=Path(folder)/'checkpoint.json'
            save_checkpoint(g,path)
            h=Campaign();h.resume(load_checkpoint(path))
        self.assertEqual(h.mode,'mission_reward')
        h.step(3,Input(choice=2))
        self.assertEqual((h.index,h.mode,h.reward_rank,h.outfit,h.weapon),(2,'play',1,3,4))
        self.assertFalse(h.lien_hoan_unlocked)

    def test_home_reports_unlock_each_prize_and_preserve_selected_gear(self):
        g=Campaign();g.reward_rank=1;g.outfit=3;g.weapon=4
        for rank in (2,3,4):
            g.siege_completed=rank>=3;g.defense_completed=rank==4
            g.enter(0);g.restore_homecoming()
            while g.dialogue>=0:g.interact()
            self.assertEqual((g.pending_reward,g.mode),(rank,'mission_reward'))
            g.step(3,Input(interact=True))
            self.assertEqual((g.mode,g.outfit,g.weapon,g.reward_rank),('guild_rest',3,4,rank))
        g.step(.016,Input(choice=3))
        self.assertEqual(g.mode,'prepare')
        g.prepare('point');self.assertEqual(g.travel.destination,7)

    def test_armory_cycles_only_owned_items_and_loads_legacy_progress(self):
        g=Campaign();g.mode='prepare';g.outfit=2;g.prepare('heavy')
        self.assertEqual(g.outfit,0)
        g.resume(dict(scene=5,health=91,defeated=30,parries=2,retries=0,lien_hoan_unlocked=True))
        g.mode='prepare';g.gear_slot=4;g.weapon=4
        g.prepare('heavy');self.assertEqual(g.weapon,5);self.assertTrue(g.uses_dao)
        g.prepare('heavy');self.assertEqual(g.weapon,0)
