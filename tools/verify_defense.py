"""Check defense waves, failure, restart and persisted mission progression."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from game.campaign import Campaign,Enemy,Input
from game.campaign_save import save_checkpoint,load_checkpoint
from game.campaign_defense import GUILD_LINE


class DefenseChecks(unittest.TestCase):
    def test_completed_rescue_opens_defense_briefing_and_equipment(self):
        g=Campaign();g.siege_completed=True;g.lien_hoan_unlocked=True
        g.restore_homecoming(True);g.step(.1,Input(choice=2))
        self.assertTrue(g.defense_briefing)
        g.interact();g.interact()
        self.assertEqual(g.mode,'prepare')
        g.prepare('point');self.assertEqual(g.travel.destination,7)

    def test_wave_cannot_advance_while_soldier_lives(self):
        g=Campaign();g.enter(7);g.update_defense(9)
        self.assertEqual(g.defense_wave,1);self.assertFalse(g.clear)

    def test_three_waves_once_and_victory_returns_home(self):
        g=Campaign();g.enter(7)
        for wave in (1,2):
            g.enemies=[];g.update_defense(.1)
            g.time+=3.1;g.update_defense(.1)
            self.assertEqual(g.defense_wave,wave+1)
        self.assertIsNotNone(g.defense_captain)
        g.enemies=[];g.update_defense(.1)
        self.assertTrue(g.defense_won)
        g.x=GUILD_LINE;g.interact()
        self.assertEqual(g.travel.destination,0)
        self.assertTrue(g.defense_completed)

    def test_master_can_be_captured_and_retry_resets_wave(self):
        g=Campaign();g.enter(7);g.x=100
        g.mounted_allies=[];g.master_capture=99
        g.enemies=[Enemy.spawn('guard',GUILD_LINE-40),Enemy.spawn('guard',GUILD_LINE+40)]
        g.update_defense(1)
        self.assertEqual(g.mode,'lost')
        g.retry();self.assertEqual(g.defense_wave,1)
        self.assertEqual(g.guild_health,100)
        self.assertEqual(len(g.living),8)

    def test_player_can_interrupt_the_capture(self):
        g=Campaign();g.enter(7);g.x=GUILD_LINE;g.mounted_allies=[];g.master_capture=60
        g.enemies=[Enemy.spawn('guard',GUILD_LINE-40),Enemy.spawn('guard',GUILD_LINE+40)]
        g.update_defense(.5)
        self.assertLess(g.master_capture,60)
        self.assertEqual(g.mode,'play')

    def test_arrival_runs_from_the_painted_gate_to_the_courtyard(self):
        g=Campaign();g.enter(7);e=g.enemies[0]
        self.assertEqual(e.x,e.entry_origin)
        self.assertEqual(e.depth,200)
        g.time=e.entry_at+.7;g.update_defense_entry(e,.016)
        self.assertGreater(e.x,e.entry_origin)
        self.assertGreater(e.depth,55)
        g.time=e.entry_at+1.6;g.update_defense_entry(e,.016)
        self.assertIsNone(e.entry_at)
        self.assertEqual(e.x,e.entry_end)
        self.assertLessEqual(abs(e.depth),55)

    def test_sword_cannot_hit_soldiers_still_behind_the_fighting_lane(self):
        g=Campaign();g.enter(7);e=g.enemies[0];g.enemies=[e]
        g.x=e.x-40;g.facing=1
        before=e.health;g.resolve_attack(True)
        self.assertEqual(e.health,before)

    def test_outer_court_fights_while_player_stays_at_main_gate(self):
        g=Campaign();g.enter(7);g.x=150
        for _ in range(360):
            g.step(1/60,Input())
        self.assertGreater(g.mounted_allies[4].exchanges,0)
        self.assertTrue(any(e.contact for e in g.enemies if e.raid_post==4))

    def test_second_file_circles_to_the_other_side(self):
        g=Campaign();g.enter(7);g.x=2250
        left,right=[e for e in g.enemies if e.raid_post==0]
        self.assertEqual(left.raid_flank,-right.raid_flank)
        right.entry_at=None;right.state='walk'
        right.x=g.mounted_allies[0].x-right.raid_flank*65
        before=right.x
        g.update_enemy(right,.05)
        self.assertEqual(right.state,'circle')
        self.assertGreater((right.x-before)*right.raid_flank,0)

    def test_mounted_pass_has_windup_single_hit_and_follow_through(self):
        g=Campaign();g.enter(7);g.x=800
        e=Enemy.spawn('spearman',700);e.rider=True;e.targets_player=True
        g.enemies=[e]
        g.update_enemy(e,.01)
        self.assertEqual(e.state,'wind')
        self.assertEqual(g.health,100)
        g.update_enemy(e,e.timer+.01)
        health=g.health;self.assertLess(health,100)
        self.assertEqual(e.state,'ride_out')
        before=e.x;g.update_enemy(e,.20)
        self.assertGreater(e.x,before);self.assertEqual(g.health,health)

    def test_saved_completion_and_skill_survive_reload(self):
        g=Campaign();g.siege_completed=True;g.defense_completed=True
        g.lien_hoan_unlocked=True;g.defeated=75
        g.restore_homecoming(True)
        with TemporaryDirectory() as directory:
            path=Path(directory)/'save.json';save_checkpoint(g,path)
            checkpoint=load_checkpoint(path);self.assertIsNotNone(checkpoint)
            h=Campaign();h.resume(checkpoint)
        self.assertTrue(h.defense_completed and h.lien_hoan_unlocked)
        self.assertEqual(h.level,4)
        h.begin_defense_briefing();self.assertFalse(h.defense_briefing)


if __name__=='__main__':unittest.main(verbosity=2)
