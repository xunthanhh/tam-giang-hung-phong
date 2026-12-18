"""Check the player gesture path without opening a capture device."""
import unittest
import threading
import time

from game.campaign import Campaign
from game.campaign_defense import GUILD_LINE
from game.campaign_data import FINAL_SCENE, PIER_WAVES
from game.campaign import Input
from game.campaign_save import save_checkpoint,load_checkpoint
from tempfile import TemporaryDirectory
from pathlib import Path
from game.campaign_siege import CELL_X
from game.play_campaign import GestureControl
from game.dual_cam import DualCamPipeline, HandState


class GestureInteractionChecks(unittest.TestCase):
    def camera_fixture(self):
        camera = DualCamPipeline.__new__(DualCamPipeline)
        camera._lock = threading.Lock()
        camera._last_img = None
        camera.mode = 'split'
        camera.frame = None
        camera.left, camera.right = HandState(), HandState()
        camera.p1, camera.p2, camera.single = HandState(), HandState(), HandState()
        return camera

    def test_split_camera_confirms_menu_and_stale_frames_cannot_confirm(self):
        camera = self.camera_fixture()
        data = {'p1': ('Nhat Duong Chi', .5), 'p2': ('Thu The', None)}
        for _ in range(60):
            camera._sample = (time.monotonic(), 0, 'split', data, None)
            camera.read(1/60)
        self.assertEqual(camera.single.confirm(('point',), .72), 'point')
        camera._sample = (time.monotonic()-2, 0, 'split', data, None)
        camera.read(1/60)
        self.assertGreaterEqual(camera.failures, 30)
        self.assertFalse(camera.single.tracking)
        self.assertIsNone(camera.single.confirm(('point',), .72))

    def test_missing_frame_and_old_mode_clear_previous_gestures(self):
        camera = self.camera_fixture()
        for _ in range(60):
            camera._sample = (time.monotonic(), 0, 'split', {'p1': ('Kiem Quyet', .5)}, None)
            camera.read(1/60)
        camera._sample = (time.monotonic(), 1, 'split', {}, None)
        camera.read(1/60)
        self.assertFalse(camera.p1.tracking)
        camera._sample = (time.monotonic(), 0, '2hand', {'R': ('Kiem Quyet', .5)}, None)
        camera.read(1/60)
        self.assertFalse(camera.right.tracking)

    def test_two_hands_can_take_reward_and_choose_market_route(self):
        game = Campaign()
        camera = DualCamPipeline.__new__(DualCamPipeline)
        camera.left, camera.right = HandState(), HandState()
        # Only the right hand is visible in this fixture. read() mirrors it to single.
        camera.single = camera.right
        game.mode, game.pending_reward, game.reward_elapsed = 'mission_reward', 1, 0.
        for _ in range(60):
            camera.right.observe('Kiem Quyet', .5, 1/60)
            self.assertFalse(camera.command_two_hands(game).choice)
        game.reward_elapsed = 3.
        game.step(1/60, camera.command_two_hands(game))
        self.assertEqual((game.reward_rank,game.mode), (1,'play'))
        game.mode = 'market_choice'
        camera.right.release_required = True
        for _ in range(13):
            camera.right.observe('Thu The', .5, 1/60)
        self.assertFalse(camera.right.release_required)
        for _ in range(65):
            camera.right.observe('Nhat Duong Chi', .5, 1/60)
            if game.mode == 'market_choice':
                game.step(1/60, camera.command_two_hands(game))
        self.assertEqual(game.mode, 'play')

    def setUp(self):
        self.game = Campaign()
        self.hand = GestureControl()

    def hold(self, frames, x=.5):
        commands = []
        for _ in range(frames):
            self.hand.observe('Nhat Duong Chi', x, 1/60)
            commands.append(self.hand.command(self.game))
        return commands

    def test_defense_reports_at_master_and_only_once(self):
        g = self.game
        g.enter(7)
        g.defense_won = True
        g.x = g.scene.length-80
        self.assertFalse(any(c.interact for c in self.hold(60)))
        g.x = GUILD_LINE
        self.assertFalse(any(c.interact for c in self.hold(12)))
        self.assertGreater(self.hand.confirmation(g,False,False),0)
        inputs = [c for c in self.hold(60) if c.interact]
        self.assertEqual(len(inputs),1)
        g.step(1/60,inputs[0])
        self.assertTrue(g.defense_completed)
        self.assertTrue(g.travel.homecoming)

    def test_final_boat_requires_victory_and_centered_gesture(self):
        g=self.game
        g.enter(FINAL_SCENE)
        g.x=g.scene.waypoint
        for wave in range(len(PIER_WAVES)):
            self.assertEqual(g.final_wave,wave)
            self.assertFalse(any(cmd.interact for cmd in self.hold(50)))
            for enemy in g.living:
                enemy.health=0
            if wave<2:
                for _ in range(183):
                    g.step(1/60,Input())
                self.assertEqual(len(g.boat_departures),wave+1)
        g.x=g.scene.length-60
        self.assertIsNone(g.point_prompt)
        g.x=g.scene.waypoint
        g.step(1/60,next(cmd for cmd in self.hold(60) if cmd.interact))
        self.assertEqual(len(g.boat_departures),3)
        for _ in range(900):
            g.step(1/60,Input())
            if g.home_return and not g.travel:break
        self.assertTrue(g.finale_completed and g.home_return)
        with TemporaryDirectory() as d:
            path=Path(d)/'test.json'
            save_checkpoint(g,path)
            restored=Campaign()
            restored.resume(load_checkpoint(path))
            self.assertTrue(restored.finale_completed and restored.home_return)

    def test_cell_requires_clear_guards_and_completed_hold(self):
        g = self.game
        g.enter(6)
        g.x = CELL_X
        self.assertFalse(any(c.interact for c in self.hold(45)))
        g.enemies.clear()
        self.hold(20)
        self.hold(1,None)
        self.assertFalse(any(c.interact for c in self.hold(18)))
        self.assertTrue(any(c.move == 1 for c in self.hold(20,.85)))
        cmds = self.hold(60)
        g.step(1/60,next(c for c in cmds if c.interact))
        self.assertIsNotNone(g.cell_opened_at)
        self.assertIsNone(g.point_prompt)

    def test_rope_and_ferry_do_not_offer_point_confirmation(self):
        g = self.game
        g.enter(3)
        g.found = 1
        g.elapsed = 200
        g.x = g.market_cart_x
        self.assertFalse(any(c.interact for c in self.hold(60)))
        g.enter(4)
        g.x = g.scene.waypoint
        self.assertFalse(any(c.interact for c in self.hold(60)))

    def test_handoff_dialogue_waits_for_convoy_then_accepts_hold(self):
        g = self.game
        g.enter(1)
        g.bridge_reveal = g.time
        g.knocks = 3
        g.dialogue = 0
        self.assertFalse(any(c.interact for c in self.hold(60)))
        g.time += 4.3
        self.assertFalse(any(c.interact for c in self.hold(15)))
        cmd = next(c for c in self.hold(30) if c.interact)
        g.step(1/60,cmd)
        self.assertEqual(g.dialogue,1)
        self.assertFalse(g.dialogue_ready)
