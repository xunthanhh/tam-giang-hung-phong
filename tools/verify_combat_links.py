"""Check that releasing a successful parry preserves its actual follow-up window."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from game.campaign import Campaign,Enemy,Input
from game.campaign_data import PRACTICE


class ParryFollowUp(unittest.TestCase):
    def prepare(self,scene):
        g=Campaign();g.enter(scene);g.practice=len(PRACTICE);g.inspected=True
        g.pending_wave=False
        e=Enemy.spawn('guard',g.x+87);e.state='wind';e.timer=.16;e.wind=.77
        g.enemies=[e]
        for _ in range(13):g.step(1/60,Input(guard=True,face=1))
        self.assertEqual(g.parries,1)
        return g

    def test_release_then_heavy_keeps_phan_nguyet_available(self):
        g=self.prepare(2)
        g.step(1/60,Input());self.assertEqual(g.link_source,'parry')
        g.step(1/60,Input(heavy=True,face=1))
        self.assertEqual(g.action,'sword_form');self.assertEqual(g.active_form.name,'Phản Nguyệt')

    def test_release_then_light_keeps_diem_phong_available(self):
        g=self.prepare(7)
        g.step(1/60,Input());g.step(1/60,Input(light=True,face=1))
        self.assertEqual(g.action,'sword_form');self.assertEqual(g.active_form.name,'Điểm Phong')

    def test_expired_parry_allows_normal_guard_link(self):
        g=Campaign();g.enter(2);g.practice=len(PRACTICE);g.enemies=[]
        g.guarding=True;g.link_source='parry';g.link_until=-1
        g.step(1/60,Input())
        self.assertEqual(g.link_source,'guard')
        self.assertGreater(g.link_until,g.time)

    def test_early_swipe_during_heavy_attack_starts_back_kick(self):
        g=Campaign();g.enter(6);g.practice=len(PRACTICE)
        g.enemies=[];g.mounted_allies=[];g.pending_wave=False
        g.step(1/60,Input(heavy=True))
        for _ in range(5):g.step(1/60,Input())
        g.step(1/60,Input(dodge=True))
        for _ in range(90):
            g.step(1/60,Input())
            if g.action=='martial_form':break
        self.assertEqual(g.active_martial.name,'Đá hậu xoay')

    def test_buffered_swipe_is_cancelled_when_carrying(self):
        g=Campaign();g.enter(6);g.practice=len(PRACTICE)
        g.enemies=[];g.mounted_allies=[];g.pending_wave=False
        g.step(1/60,Input(light=True))
        g.step(1/60,Input(dodge=True))
        g.carrying=True
        for _ in range(90):g.step(1/60,Input())
        self.assertNotEqual(g.action,'martial_form')
        self.assertEqual(g.kick_buffer_until,-1.)

    def test_second_early_swipe_waits_for_dodge_recovery(self):
        g=Campaign();g.enter(6);g.practice=len(PRACTICE)
        g.enemies=[];g.mounted_allies=[];g.pending_wave=False
        g.step(1/60,Input(dodge=True))
        for _ in range(16):g.step(1/60,Input())
        g.step(1/60,Input(dodge=True))
        for _ in range(90):
            g.step(1/60,Input())
            if g.action=='martial_form':break
        self.assertEqual(g.active_martial.name,'Nhào lộn ngang')


if __name__=='__main__':unittest.main(verbosity=2)
