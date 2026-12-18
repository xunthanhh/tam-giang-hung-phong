"""State and close-range combat for the standalone story campaign."""

from dataclasses import dataclass
import math
import random
from game.campaign_siege import SiegeMission, CELL_X, SAFE_X
from game.campaign_defense import GuildDefense, GUILD_LINE

from game.campaign_data import (FERRY_CROSSING, FERRY_LANDING, PRACTICE, SCENES, GUILD_THEME, FINAL_SCENE, PIER_WAVES,
    PRISON_ESCORT, PASS_CART_START, PASS_ESCORT, PASS_LOOKOUT, PASS_CART_SPEED,
    PASS_RIDE_SPEED, PASS_FOLLOW_DISTANCE, PASS_RIDER_OFFSETS, PASS_RIDER_DEPTHS, PASS_DISMOUNT_TIME,
    PASS_CAMP_SLOTS, pass_combat_depth, PASS_HANDOFF_X, pass_prison_point)


DIFFICULTIES = ('Thư thả','Vừa sức','Thử thách')
# (Health restored, minimum health at the start of a map) by difficulty.
MAP_RECOVERY = ((42, 85), (32, 70), (22, 0))
OUTFITS = ('Áo lam','Áo nâu','Áo chàm','Áo trấn đèo','Áo thủy lục','Áo võ sư','Áo chưởng môn')
WEAPONS = ('Kiếm ngắn','Đao cong','Kiếm thép lam','Đao thép hun',
           'Kiếm Ngân Phong','Đao Thủy Nguyệt','Kiếm Trúc Ảnh','Đao Xích Đồng')
REWARD_TITLES = ('','Lấy lại chuyến lương','Cứu dân chài','Phá trại cứu huynh đệ','Giữ An Nghĩa Đường')
GEAR = (
    ('outfit','Áo',OUTFITS),
    ('trousers','Quần',('Quần vải mực','Quần chàm','Quần nâu đất')),
    ('shoes','Giày',('Giày vải đen','Giày da nâu','Giày vải chàm')),
    ('hat','Nón',('Nón lá','Nón lá nhuộm nâu','Nón lá nhuộm chàm')),
    ('weapon','Binh khí',WEAPONS),
)
PRACTICE_LINE = 238
PRACTICE_POST = 327
RESCUE_CART = 3100.
RESCUE_OFFSETS = (160.,80.,0.)
RESCUE_SEATS = (42.,21.,0.)
RESCUE_UNLOAD_TIME = 2.16
RESCUE_BOARDING_TIME = 1.08
RESCUE_UNMOOR_TIME = 1.36
RESCUE_DEPART_TIME = 6.4
MARKET_CART_START = 1110.
MARKET_CART_SPEED = 155.
MARKET_BRAKE_DISTANCE = 224.
MARKET_BRAKE_START = (RESCUE_CART-MARKET_BRAKE_DISTANCE-MARKET_CART_START)/MARKET_CART_SPEED
MARKET_BRAKE_DURATION = 2*MARKET_BRAKE_DISTANCE/MARKET_CART_SPEED
MARKET_ESCORT_OFFSETS = tuple(offset for offset,_ in PRISON_ESCORT)
MARKET_WARNING_DISTANCE = 830.
MARKET_TEA_X = 720.
MARKET_TEA_RADIUS = 90.
TEA_APPROACH_TIME = .38
TEA_SIT_TIME = .92
TEA_MIN_STAY = 3.1
TEA_STAND_TIME = .90


@dataclass(frozen=True)
class Input:
    move: int = 0
    light: bool = False
    heavy: bool = False
    guard: bool = False
    dodge: bool = False
    interact: bool = False
    choice: int = 0
    face: int = 0
    skip_practice: bool = False
    switch_style: bool = False


def tea_approach(age):
    approach=min(1.,age/TEA_APPROACH_TIME)
    return approach*approach*(3-2*approach)


@dataclass(frozen=True)
class SwordForm:
    name: str
    unlock: int
    source: str
    follow: str
    cost: int
    duration: float
    contact: float
    damage: int
    reach: int
    targets: int
    push: int
    advance: int
    color: tuple[int, int, int]

    @property
    def hint(self):
        first = {'parry': 'Gạt chuẩn', 'light': '2 ngón', 'heavy': '3 ngón', 'dodge': 'Lộn né'}[self.source]
        second = '2 ngón' if self.follow == 'light' else '3 ngón'
        return f'{first} → {second}'


SWORD_FORMS = (
    SwordForm('Phản Nguyệt', 2, 'parry', 'heavy', 33, .68, .30, 49, 144, 2, 43, 26, (248, 204, 125)),
    SwordForm('Liên Vân', 3, 'light', 'heavy', 32, .75, .43, 44, 151, 2, 28, 38, (183, 216, 240)),
    SwordForm('Yến Hồi', 3, 'dodge', 'light', 19, .64, .37, 31, 135, 1, 27, 92, (166, 226, 199)),
    SwordForm('Điểm Phong', 4, 'parry', 'light', 16, .53, .24, 34, 147, 1, 20, 42, (248, 226, 172)),
    SwordForm('Trấn Môn', 4, 'heavy', 'light', 24, .75, .43, 39, 158, 3, 58, 18, (240, 177, 128)),
)


@dataclass(frozen=True)
class BoxingMove:
    name: str
    sprite: str
    duration: float
    contact: float
    reach: int
    damage: int
    stamina: int
    advance: int


BOXING_MOVES = {
    'light': (
        BoxingMove('Jab trái', 'jab', .36, .13, 89, 16, 10, 9),
        BoxingMove('Cross phải', 'cross', .42, .18, 96, 19, 13, 13),
    ),
    'heavy': (
        BoxingMove('Hook trái', 'hook', .51, .25, 84, 29, 22, 15),
        BoxingMove('Uppercut phải', 'uppercut', .56, .27, 86, 34, 25, 14),
    ),
}


@dataclass(frozen=True)
class MartialMove:
    name: str
    sprite: str
    source: str
    duration: float
    contact: float
    damage: int
    reach: int
    targets: int
    cost: int
    advance: int
    takeoff: float = 0.
    flight: float = 0.
    push: int = 26


MARTIAL_MOVES = (
    MartialMove('Đá hậu xoay', 'back_kick', 'heavy', .90, .52, 34, 112, 1, 24, 20),
    MartialMove('Bật nhảy đá thẳng', 'jump_front', 'light', 1.02, .49, 30, 116, 1, 25, 106, .20, .54),
    MartialMove('Bật nhảy đá vòng', 'tornado', 'guard', 1.18, .56, 32, 124, 2, 32, 94, .23, .64),
    MartialMove('Nhào lộn ngang', 'aerial', 'dodge', 1.18, .58, 0, 0, 0, 24, 178, .19, .65),
)


LIEN_HOAN_PHASES = (
    (0.,MartialMove('Liên Hoàn Cước','back_kick','heavy',.84,.46,18,120,2,44,18,push=8)),
    (.84,MartialMove('Liên Hoàn Cước','jump_front','heavy',.90,.43,21,128,2,0,66,.14,.50,16)),
    (1.74,MartialMove('Liên Hoàn Cước','tornado','heavy',1.00,.50,26,140,3,0,58,.16,.56,54)),
)
LIEN_HOAN_DURATION=2.74


def lien_hoan_phase(age):
    index=max(i for i,(start,_) in enumerate(LIEN_HOAN_PHASES) if age>=start)
    start,move=LIEN_HOAN_PHASES[index]
    return index,move,max(0.,age-start)


# Health, walk speed, damage, blade reach, wind-up.
ENEMIES = {
    'guard': (42, 101, 11, 96, .65),
    'spearman': (48, 93, 12, 111, .77),
    'raider': (38, 137, 11, 94, .53),
    'elite': (64, 86, 17, 111, .78),
    'captain': (149, 108, 22, 121, .82),
}


@dataclass
class Contact:
    time: float
    origin: float
    direction: int
    strength: float
    blade: bool
    push: float
    height: int


@dataclass(eq=False)
class Enemy:
    kind: str
    x: float
    health: int
    facing: int = -1
    state: str = 'idle'
    timer: float = 0
    wind: float = 0
    strikes: int = 0
    overhead: bool = False
    targets_player: bool = True
    walk_cycle: float = 0.
    depth: float = 0.
    counter_cooldown: float = 0.
    countering: bool = False
    max_health: int = 0
    last_attack: str = 'thrust'
    contact: Contact | None = None
    entry_at: float | None = None
    entry_origin: float = 0.
    entry_end: float = 0.
    raid_post: int = 0
    raid_flank: int = 0
    rider: bool = False

    @classmethod
    def spawn(cls, kind, x):
        return cls(kind, x, ENEMIES[kind][0],max_health=ENEMIES[kind][0])


@dataclass
class Spark:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    color: tuple[int, int, int]


@dataclass
class MountedAlly:
    x: float
    contact: Contact | None = None
    facing: int = 1
    cooldown: float = 0.
    swing: float = 0.
    stride: float = 0.
    moving: bool = False
    flip: float = 0.
    exchanges: int = 0
    stagger: float = 0.
    swing_target: Enemy | None = None
    action_total: float = .86
    move_kind: str = 'blade'

    def ride_to(self, destination, speed, dt):
        shift=max(-speed*dt,min(speed*dt,destination-self.x))
        self.moving=abs(shift)>.05
        if self.moving:
            self.facing=1 if shift>0 else -1
        self.x+=shift
        self.stride+=abs(shift)

@dataclass
class Travel:
    destination: int
    elapsed: float = 0.
    mounted: bool = False
    homecoming: bool = False

    FADE_OUT = .37
    TITLE_END = 2.85
    FINISH = 3.32

    @property
    def fade_out(self):
        return .55 if self.mounted or self.homecoming else self.FADE_OUT

    @property
    def title_end(self):
        return self.fade_out if self.mounted or self.homecoming else self.TITLE_END

    @property
    def finish(self):
        return 1.90 if self.mounted or self.homecoming else self.FINISH


class Campaign(SiegeMission, GuildDefense):
    def __init__(self):
        self.random = random.Random(1903)
        self.time = 0.
        self.health = 100
        self.parries = 0
        self.defeated = 0
        self.retries = 0
        self.events = []
        self.ending = 0
        self.lien_hoan_unlocked=False
        self.siege_active=False
        self.siege_completed=False
        self.siege_briefing=False
        self.defense_briefing=False
        self.defense_completed=False
        self.finale_completed=False
        self.reward_rank=0
        self.pending_reward=0
        self.travel = None
        self.outfit = self.weapon = 0
        self.trousers=self.shoes=self.hat=self.gear_slot=0
        self.boxing = False
        self.difficulty = 1
        self.river_pass = False
        self.practice = 0
        self.practice_hits = 0
        self.practice_pending = False
        self.practice_acrobat = 'spin'
        self.bag_hit_at = -10.
        self.checkpoint_revision = 0
        self.free_training = False
        self.enter(0)

    @property
    def level(self):
        if getattr(self, 'free_training', False):
            return 5
        if self.index==FINAL_SCENE or self.home_return and self.finale_completed:
            return 5
        if self.index in (7,8,9) or self.home_return and self.defense_completed:
            return 4
        return 3 if self.home_return or self.index in (5,6) else 2 if self.index==4 else self.index//2 + 1

    @property
    def available_forms(self):
        if self.boxing or self.carrying or self.practicing or self.time > self.link_until:
            return ()
        return tuple(form for form in SWORD_FORMS if self.level>=form.unlock and form.source==self.link_source)

    @property
    def can_switch_style(self):
        return (self.mode=='play' and self.dialogue<0 and not self.practicing and not self.action
                and not self.mounted and not self.stalking and not self.carrying and not self.travel and not self.air_height
                and self.rescue_castoff is None and self.tea_since is None
                and not (self.index==4 and self.elapsed<FERRY_CROSSING+FERRY_LANDING))

    @property
    def first_form_sentry(self):
        if self.index==2 and not self.first_form_practiced and self.enemies:
            sentry=self.enemies[0]
            if sentry.health>0 and abs(self.x-sentry.x)<245:
                return sentry
        return None

    def open_link(self, source, duration=.62):
        self.link_source = source
        # Allow recognition and a hand change during the recovery animation.
        self.link_duration = duration
        self.link_until = self.time+duration

    def cancel_link(self):
        self.link_source = ''
        self.queued_form = None

    @property
    def scene(self):
        return SCENES[self.index]

    @property
    def floor(self):
        return 565 if self.scene.map_id in (3, 4, 6, 8) else 568

    @property
    def practicing(self):
        return self.index == 0 and self.practice < len(PRACTICE)

    @property
    def evidence(self):
        return self.scene.evidence[self.found] if self.found< len(self.scene.evidence) else None

    @property
    def cart_x(self):
        # Ease the final second of travel to a halt beside the shelter.
        remaining=self.camp_arrival-self.elapsed
        if remaining<=0:
            return self.scene.waypoint
        if remaining<1:
            return self.scene.waypoint-.5*PASS_CART_SPEED*remaining**2
        return PASS_CART_START+self.elapsed*PASS_CART_SPEED

    @property
    def camp_arrival(self):
        return (self.scene.waypoint-PASS_CART_START)/PASS_CART_SPEED+.5

    @property
    def watching_camp(self):
        return self.stalking and self.time-self.lookout_at<2.4

    @property
    def stalking(self):
        return self.index==1 and self.found==2 and self.ambush_time is None

    @property
    def dismounting(self):
        return self.stalking and self.time-self.lookout_at<PASS_DISMOUNT_TIME

    @property
    def dismount_step(self):
        phase=max(0.,min(1.,((self.time-self.lookout_at)/PASS_DISMOUNT_TIME-.35)/.65))
        return 80*phase*phase*(3-2*phase)

    @property
    def escort_blocks(self):
        return self.index==1 and self.ambush_time is not None and self.chest_on_cart and bool(self.living)

    @property
    def wagon_braking(self):
        return self.index==3 and MARKET_BRAKE_START<=self.elapsed<MARKET_BRAKE_START+MARKET_BRAKE_DURATION

    @property
    def market_cart_moving(self):
        return self.index==3 and self.elapsed<MARKET_BRAKE_START+MARKET_BRAKE_DURATION

    @property
    def market_cart_x(self):
        if self.elapsed<MARKET_BRAKE_START:
            return MARKET_CART_START+self.elapsed*MARKET_CART_SPEED
        progress=min(1.,(self.elapsed-MARKET_BRAKE_START)/MARKET_BRAKE_DURATION)
        return RESCUE_CART-MARKET_BRAKE_DISTANCE*(1-progress)**2

    @property
    def tea_nearby(self):
        return (self.index==3 and self.tea_since is None and self.found<2 and self.market_alert<3
                and abs(self.x-MARKET_TEA_X)<MARKET_TEA_RADIUS and not self.action)

    @property
    def tea_can_leave(self):
        return (self.tea_since is not None and self.tea_leaving_at is None
                and self.time-self.tea_since>=TEA_MIN_STAY)

    @property
    def escorting(self):
        return self.index==3 and self.found==2 and self.rescue_x<self.scene.waypoint

    @property
    def rescue_unloading(self):
        return self.rescue_released_at is not None and self.time-self.rescue_released_at<RESCUE_UNLOAD_TIME

    @property
    def rescue_boarded(self):
        return sum(self.rescue_x>=self.scene.waypoint+seat-offset
                   for offset,seat in zip(RESCUE_OFFSETS,RESCUE_SEATS))

    @property
    def rescue_blocked(self):
        return any(self.rescue_x-105<enemy.x<self.rescue_x+162
                   and enemy.state not in ('stun','recover') for enemy in self.living)

    @property
    def rescue_nearby(self):
        return abs(self.x-self.rescue_x)<(360 if self.rescue_speed>2 else 310)

    @property
    def interaction_x(self):
        if self.index==3 and self.found==1:
            return self.market_cart_x
        if self.index==3 and self.found==2 and not self.inspected:
            return self.rescue_x
        if self.index == 1 and self.found == 2:
            return PASS_HANDOFF_X if self.carrying else self.cart_x if self.chest_on_cart else self.chest_x
        return self.evidence.x if self.evidence else self.scene.waypoint

    @property
    def dialogue_ready(self):
        if self.dialogue < 0:
            return False
        if self.index != 1 or self.bridge_reveal is None:
            return True
        age = self.time - self.bridge_reveal
        return (self.knocks >= 3 and age >= 4.2) if self.dialogue == 0 else age >= 7.2

    @property
    def point_prompt(self):
        """Action available to a player holding one finger at the center."""
        if (self.mode != 'play' or self.dialogue >= 0 or self.travel or self.practicing
                or self.escorting or self.rescue_castoff is not None or self.index == 4
                or self.air_height or self.action in ('martial_form','lien_hoan')):
            return None
        if self.index == FINAL_SCENE:
            return 'Lên thuyền Bà Tư' if self.can_board_final_boat else None
        if self.index == 7:
            if self.can_report_defense:
                return 'Báo tin cho thầy Đặng Hổ'
            return None
        if self.tea_since is not None:
            return 'Rời quán nước' if self.tea_can_leave else None
        if self.tea_nearby:
            return 'Ngồi uống trà'
        if self.index == 6 and self.cell_opened_at is None:
            if (abs(self.x-CELL_X) < 103 and not self.action
                    and not any(abs(e.x-CELL_X) < 195 for e in self.living)):
                return 'Mở cửa giam'
            return None
        if self.clear and self.x > self.scene.length-137:
            if self.index == 1 and self.bridge_reveal is not None and self.time-self.bridge_reveal < 11.5:
                return None
            return 'Qua cảnh'
        if (self.inspected or self.index in (2,6) or self.rope_target is not None
                or abs(self.x-self.interaction_x) >= 103):
            return None
        if self.mounted and (self.horse_rear_time or abs(self.walk_velocity) > 35):
            return None
        if self.index == 1 and self.found == 2:
            if self.carrying:
                return 'Giao rương cho Hai Ngạnh'
            if self.stalking or self.escort_blocks or self.chest_air or self.action or self.chest_owner is not None:
                return None
            return 'Nhấc rương'
        if self.evidence:
            return self.evidence.objective
        return 'Gặp ' + self.scene.speaker

    @property
    def objective(self):
        if self.index==FINAL_SCENE:
            if self.rescue_castoff is not None:return 'Ba thuyền đã rời bến'
            if self.final_wave==2:
                return 'Hạ chỉ huy ở cầu ván' if self.living else 'Lên thuyền cùng Bà Tư'
            return f'Giữ bến · {len(self.boat_departures)}/3 thuyền đã đi'
        if self.index==7:
            return 'Về gặp thầy giữa sân' if self.defense_won else f'Chặn toán bắt thầy · đợt {self.defense_wave}/3'
        if self.index==6:
            return ('Cùng huynh đệ phá vòng canh · tới nhà giam' if self.cell_opened_at is None
                    else 'Đã cứu đủ 2 người · về võ đường' if self.inspected
                    else 'Hộ tống 2 huynh đệ ra cổng · đánh lui viện binh')
        if self.index==0 and self.dojo_departing:
            return 'Ra cổng gặp hai sư huynh'
        if self.index==3 and self.found<2 and self.market_cart_moving:
            return 'Giữ khoảng cách với xe áp giải'
        if self.index==3 and self.found==2:
            if self.rescue_castoff is not None:
                return 'Rời bến cùng Bà Tư'
            if self.rescue_unloading:
                return 'Giữ lối cho dân xuống xe'
            if self.escorting:
                return f'Hộ tống dân chài · {self.rescue_boarded}/3'
            return 'Gặp Bà Tư trên đò · 3/3'
        if self.watching_camp:
            return 'Nấp đầu dốc · quan sát trạm nghỉ'
        if self.stalking:
            return 'Áp sát xe · 2 ngón ra hiệu xung trận'
        if self.index == 1 and self.carrying:
            return 'Giao rương ở ngã ba'
        return self.evidence.objective if self.evidence else self.scene.objective

    @property
    def living(self):
        return [enemy for enemy in self.enemies if enemy.health > 0]

    @property
    def clear(self):
        if self.index==FINAL_SCENE:return False
        if self.index==7:return self.defense_won
        return self.inspected and (self.index in (1,2,3) or not self.living) and not self.pending_wave

    @property
    def tide(self):
        return False

    def music_cue(self, menu=False, versus=False):
        if menu or versus:
            return GUILD_THEME, .40
        if self.mode == 'mission_reward':
            return GUILD_THEME, .44
        if self.mode == 'ending':
            return GUILD_THEME, .42
        if self.mode == 'guild_rest' and self.finale_completed:
            return GUILD_THEME, .26
        if self.free_training:
            return GUILD_THEME, .35
        quiet = (self.dialogue >= 0 or self.mode in ('later', 'prepare')
                 or self.stalking or self.practicing or self.tea_since is not None)
        return GUILD_THEME, .22 if quiet else .38

    def enter(self, index):
        self.free_training = False
        self.index = index
        self.contact = None
        self.home_return=False
        self.dojo_departing = False
        self.active_martial = None
        self.lien_buffer_until=-1.
        self.lien_stage=-1
        self.reward_elapsed=0.
        self.martial_sword_return = False
        self.martial_launched = False
        self.air_height = 0.
        self.air_speed = 0.
        self.mounted = False
        self.horse_stride = 0.
        self.horse_rear_time = 0.
        self.horse_rear_total = 1.85
        self.horse_rear_cooldown = 0.
        self.horse_trigger = False
        self.horse_voice_at = self.time+12.
        self.hoof_dust = []
        self.elapsed = 0.
        self.x = 132.
        if index==4:self.x=720.
        self.camera = 0.
        self.facing = 1
        self.enemies = [Enemy.spawn(*enemy) for enemy in self.scene.enemies]
        self.pending_wave = bool(self.scene.reinforcements) and not (index==7 and self.river_pass)
        self.chest_x = float(self.scene.waypoint)
        self.carrying = False
        self.rescue_x = RESCUE_CART
        self.rescue_speed = 0.
        self.rescue_released_at = None
        self.rescue_castoff = None
        self.channel_opened_at=None
        self.pier_order_at=None
        self.market_alert = 0
        self.market_close_time = 0.
        self.market_escort = tuple(self.enemies) if index==3 else ()
        for enemy,offset in zip(self.market_escort,MARKET_ESCORT_OFFSETS):
            enemy.x = MARKET_CART_START+offset
            enemy.facing = 1
            enemy.state = 'escort'
        self.tea_since = None
        self.tea_leaving_at = None
        self.tea_start_x = self.x
        self.tea_visited = False
        self.walk_cycle = 0.
        self.gait='walk'
        self.gait_phase=0.
        self.market_people=[dict(x=float(x),home=x,role=role,depth=depth,phase=i*.7,
            speed=0.,stride=0.,facing=1,attention=0.,watch_x=None) for i,(x,role,depth) in enumerate((
            (1040,'vendor',-18),(1370,'porter',22),(1615,'fisher',-20),
            (2250,'vendor',20),(2570,'porter',-18),(3240,'fisher',22),
            (1160,'hai',24),(1830,'lam',-22),(2070,'rider',-18),
            (2420,'hai',25),(2870,'lam',-20),(3490,'hai',22)))] if index==3 else []
        self.sword_draw = 0.
        self.sword_ready_until = 0.
        self.pier_guard_sent = False
        self.walk_velocity = 0.
        self.dust = []
        self.lookout_at=0.
        self.tether_x=()
        if index==1:
            for slot,enemy in enumerate(self.enemies):
                enemy.health=(78,92,104)[self.difficulty]+(slot%3)*4
                enemy.depth=PASS_ESCORT[slot][1]
        elif index==2:
            for enemy in self.enemies:
                enemy.health+=24
        elif index==3:
            for slot,enemy in enumerate(self.enemies):
                enemy.health=(44,52,68)[self.difficulty]+slot%3*4
        elif index in (4,5,6):
            for enemy in self.enemies:enemy.health+=18
        for enemy in self.enemies:
            enemy.max_health=enemy.health
        self.ambush_time = None
        self.mounted_allies=[MountedAlly(self.x-offset) for offset in PASS_RIDER_OFFSETS] if index==1 else []
        self.contract_start = None
        self.bridge_reveal = None
        self.handoff_origin = PASS_HANDOFF_X
        self.plank_start = None
        self.knocks = 0
        self.chest_air = 0.
        self.chest_owner = None
        self.chest_on_cart = index == 1
        self.entry_pass = self.river_pass
        self.inspected = False
        self.found = 0
        self.dialogue = -1
        self.chapter_card = 1.48
        self.mode = 'play'
        self.stamina = 100.
        self.action = ''
        self.active_form = None
        self.boxing_move = None
        self.boxing_turn = {'light': 0, 'heavy': 0}
        self.boxing_buffer = None
        self.link_source = ''
        self.link_until = -1.
        self.link_duration = .62
        self.kick_buffer_until = -1.
        self.first_form_practiced = False
        self.first_form_until = -1.
        self.queued_form = None
        self.attack_pose = ''
        self.action_time = 0.
        self.action_total = 0.
        self.attack_landed = False
        self.dodge_cooldown = 0.
        self.immune = 0.
        self.guard_age = 1.
        self.guarding = False
        self.moving = False
        self.flash = 0.
        self.notice = ''
        self.notice_time = 0.
        self.sparks = []
        self.checkpoint = self.defeated, self.parries
        self.enter_siege()
        self.enter_defense()
        if index==FINAL_SCENE:
            self.x=550.
            self.inspected=True
            self.final_wave=0
            self.boat_departures=[]
            self.boss_phase2=False
            self.request('Bão đêm ập tới! Giữ cầu ván cho 3 thuyền dân rời bến!')
        else:
            self.boss_phase2=False
        self.emit('chapter')
        if index==7:
            self.request('Đặng Hổ: "Giữ chặt An Nghĩa Đường! Đừng để chúng vượt bậc thềm!"')
        elif index==3:
            self.request('Xe triều đình đang áp giải · giữ cách hơn nửa màn hình')

    def prepare(self, pose):
        if self.mode!='prepare':
            return
        if pose=='point':
            if self.defense_briefing:
                self.defense_briefing=False
                self.mode='play'
                self.travel=Travel(7)
                self.emit('travel')
                return
            if self.siege_briefing:
                self.siege_briefing=False
                self.mode='play'
                self.travel=Travel(5)
                self.emit('travel')
                return
            self.mode='play'
            self.dojo_departing=True
            self.action=''
            self.action_time=0.
            self.boxing=False
            self.request('Đã sửa soạn · ra cổng gặp hai sư huynh')
            self.emit('interact')
        elif pose=='light':
            self.gear_slot=(self.gear_slot+1)%len(GEAR)
        elif pose=='heavy':
            attr,_,items=GEAR[self.gear_slot]
            count=(3+self.reward_rank if attr=='outfit' else 4+self.reward_rank if attr=='weapon' else len(items))
            setattr(self,attr,(getattr(self,attr)+1)%count)
        elif pose=='palm':
            self.difficulty=(self.difficulty+1)%len(DIFFICULTIES)

    @property
    def uses_dao(self):
        return self.weapon%2==1

    def resume(self, checkpoint):
        for attr,_,_ in GEAR:
            setattr(self,attr,checkpoint.get(attr,0))
        self.practice = len(PRACTICE)
        self.health = checkpoint['health']
        self.defeated = checkpoint['defeated']
        self.parries = checkpoint['parries']
        self.retries = checkpoint['retries']
        self.difficulty = checkpoint.get('difficulty',1)
        self.river_pass = checkpoint.get('river_pass',False)
        self.lien_hoan_unlocked=checkpoint.get('lien_hoan_unlocked',False)
        self.siege_active=checkpoint.get('siege_active',False)
        self.siege_completed=checkpoint.get('siege_completed',False)
        self.defense_completed=checkpoint.get('defense_completed',False)
        self.finale_completed=checkpoint.get('finale_completed',False)
        legacy_rank=(4 if self.defense_completed else 3 if self.siege_completed else 2 if self.lien_hoan_unlocked
                     else 1 if checkpoint['scene']>=2 or checkpoint.get('home_return') else 0)
        self.reward_rank=checkpoint.get('reward_rank',legacy_rank)
        self.pending_reward=checkpoint.get('pending_reward',0)
        self.enter(checkpoint['scene'])
        self.health = max(self.health, MAP_RECOVERY[self.difficulty][1])
        if checkpoint.get('home_return',False) and self.index==0:
            self.restore_homecoming(checkpoint.get('return_reported',False))
            if checkpoint.get('awaiting_reward',False):
                self.mode='mission_reward'
                self.dialogue=-1
                self.inspected=True
        elif self.index==0:
            self.mode='later'
            self.later_since=self.time
        if self.pending_reward:
            self.mode='mission_reward'

    def restore_homecoming(self,reported=False):
        self.home_return=True
        self.practice=len(PRACTICE)
        self.health=100
        self.boxing=False
        self.x=self.scene.waypoint-140
        self.camera=max(0.,self.x-480)
        self.contract_start=self.time
        self.dialogue=-1 if reported else 0
        self.inspected=reported
        self.mode='guild_rest' if reported else 'play'
        self.moving=False
        self.walk_velocity=0.

    def retry(self):
        self.retries += 1
        self.defeated, self.parries = self.checkpoint
        self.health = 100
        self.river_pass = self.entry_pass
        self.enter(self.index)

    def emit(self, effect):
        self.events.append((self.time, effect))

    def recover_health(self, amount, minimum=0):
        if self.health <= 0:
            return 0
        previous = self.health
        self.health = min(100, max(minimum, self.health + amount))
        recovered = self.health - previous
        if recovered:
            self.emit('heal')
        return recovered

    def burst(self, x, y, effect):
        physical=self.boxing or self.action in ('martial_form','lien_hoan')
        color = (163,140,109) if physical else (255, 204, 120) if effect in ('parry', 'hit', 'defeat') else (230, 219, 193)
        for _ in range(6 if physical else 19 if effect == 'parry' else 12):
            a = self.random.uniform(0, math.tau)
            speed = self.random.uniform(25,105) if physical else self.random.uniform(65, 350)
            self.sparks.append(Spark(x, y, math.cos(a)*speed, math.sin(a)*speed,
                                     self.random.uniform(.16, .40), color))
        self.flash = 0. if physical else .16 if effect == 'parry' else .09
        self.emit(effect)

    def body_contact(self, victim, origin, direction, damage, blade, height=99):
        if blade:
            self.emit('blade_contact')
        victim.contact = Contact(self.time, origin, direction, min(1., .28+damage/65),
                                 blade, victim.x-origin, height)
        self.emit('hurt' if victim is self else 'defeat' if getattr(victim,'health',100)<=0 else 'hit')

    def request(self, notice):
        self.notice, self.notice_time = notice, 2.25

    @property
    def rope_target(self):
        if self.index==3 and self.found==1:
            return self.market_cart_x
        return self.evidence.x if self.index==5 and self.evidence else None

    @property
    def lines(self):
        if self.home_return and self.finale_completed:
            return ('Thưa thầy, ba thuyền đều đã về làng. Bà Tư nhắn khi nào rảnh, mời thầy xuống bến uống trà.',
                    'Vậy là tốt rồi. Bách, con ra sân đi. Hôm nay tới lượt con chỉ bài quyền đầu tiên cho sư đệ.')
        if self.home_return and self.defense_briefing:
            return ('Quan quân đã tới cổng! Chúng muốn bắt thầy. Bách, cùng anh em chặn chúng từ cổng vào sân!',
                    'Anh em theo ta! Không để chúng bắt sư phụ!')
        if self.home_return and self.defense_completed:
            return ('Thưa thầy, toán bắt người đã bị đánh lui. Thầy và anh em đều an toàn!',
                    'Bà Tư vừa báo: quan quân sắp khóa bến. Ba thuyền dân còn mắc lại. Bách, con cùng hai sư huynh ra phá ngay!')
        if self.home_return and self.siege_briefing:
            return ('Quan quân đang giữ hai huynh đệ trong trại ven phá. Bách, con cùng Hai Ngạnh và Lâm dẫn anh em đi cứu họ.',
                    'Đệ tử tuân lệnh. Chúng con nhất định đưa mọi người về đủ!')
        if self.home_return and self.siege_completed:
            return ('Thưa thầy, hai huynh đệ đã thoát khỏi trại. Anh em đều đã về đủ.',
                    'Tốt lắm! An Nghĩa Đường không bỏ lại huynh đệ. Các con nghỉ ngơi dưỡng sức.')
        if self.home_return:
            return ('Thưa thầy, lương đã lấy lại. Những người bị bắt cũng đã về bến an toàn.',
                    'Tốt. Các con đã vất vả rồi. Về nghỉ ngơi, rồi hãy tính chuyện lên đường.')
        if self.index==7:
            return ()
        return self.scene.lines

    def interact(self):
        if getattr(self, 'free_training', False):
            return
        if self.mounted and (self.horse_rear_time or abs(self.walk_velocity)>35):
            self.request('Dừng ngựa, chờ hạ chân rồi xuống yên')
            return
        if self.action in ('martial_form','lien_hoan') or self.air_height>0:
            return
        if self.dialogue >= 0:
            if not self.dialogue_ready:
                return
            if self.index==1:
                if self.dialogue==0:
                    self.facing=-1
                if self.dialogue==0:
                    self.plank_start=self.time
            self.dialogue += 1
            if self.dialogue == len(self.lines):
                self.dialogue = -1
                self.inspected = True
                if self.index == 0:
                    self.mode='prepare'
                    if self.home_return and not (self.siege_briefing or self.defense_briefing):
                        rank=4 if self.defense_completed else 3 if self.siege_completed else 2
                        self.pending_reward=rank if self.reward_rank<rank else 0
                        self.mode='mission_reward' if self.pending_reward else 'guild_rest'
                    self.reward_elapsed=0.
                    if self.home_return:self.checkpoint_revision+=1
                elif self.index == 3:
                    self.rescue_castoff = self.time
                    self.health = 100
                    self.request('Dân chài đã lên đò · Bà Tư băng vết thương cho bạn')
                    self.emit('heal')
                elif self.index == 9:
                    self.mode = 'choice'
                elif self.index == 5:
                    self.request('Đã tháo dây chắn')
            return
        if self.siege_interact():return
        if self.defense_interact():return
        if self.index==FINAL_SCENE:
            if self.can_board_final_boat:
                self.rescue_castoff=self.time
                self.boat_departures.append(self.time)
                self.emit('interact')
            return
        if self.index==2 and not self.inspected:
            return
        if self.escorting:
            return
        if self.tea_since is not None:
            if self.tea_can_leave:
                self.tea_leaving_at=self.time
            return
        if self.tea_nearby:
            self.tea_since=self.time
            self.tea_start_x=self.x
            self.tea_visited=True
            self.moving=self.guarding=False
            self.walk_velocity=0.
            self.sword_draw=0.
            self.sword_ready_until=0.
            self.facing=1
            self.request('Chủ quán: Ngồi dùng chén trà. Đợi xe đi xa hãy theo.')
            self.emit('interact')
            return
        if not self.inspected and abs(self.x-self.interaction_x) < 103:
            if self.index == 1 and self.found == 2 and not self.carrying:
                if self.stalking:
                    self.request('Áp sát đuôi xe rồi giơ 2 ngón')
                    return
                if self.escort_blocks:
                    self.request(f'Còn {len(self.living)} lính hộ tiêu · hạ hết mới lấy được rương')
                    return
                if self.chest_air or self.action or self.chest_owner is not None:
                    self.request('Đánh bật hòm khỏi tay hộ tiêu' if self.chest_owner else 'Chờ hòm chạm đất')
                    return
                self.action = 'pickup'
                self.action_time = self.action_total = .52
                self.emit('interact')
                return
            if self.rope_target is not None:
                if self.market_cart_moving:
                    self.request('Xe còn chạy · đợi xe dừng hẳn')
                else:
                    self.request('Nắm tay giữa khung để rút vũ khí cắt dây' if self.boxing else 'Giơ 2 ngón để chém đứt dây')
                return
            if self.evidence:
                self.request(self.evidence.discovered)
                self.found += 1
                if self.index==3 and self.found==1:
                    self.mode = 'market_choice'
                if self.scene.map_id == 9:
                    self.mounted = self.found == 1
                    if not self.mounted:
                        self.lookout_at=self.time
                        self.tether_x=(self.x,*(ally.x for ally in self.mounted_allies))
                    self.action = ''
                    self.action_time = 0.
            else:
                self.dialogue = 0
                if self.index == 1:
                    self.bridge_reveal = self.time
                    self.handoff_origin=self.x
                    self.knocks=3
                    self.chest_x = self.x+28
                    self.facing=1
                    self.moving=False
                    self.walk_velocity=0.
                    self.carrying = False
                elif self.index==0:
                    self.contract_start=self.time
                elif self.index==3:
                    self.moving=False
                    self.walk_velocity=0.
                    self.guarding=False
                    self.action=''
                    self.action_time=0.
            self.emit('interact')
        elif self.x > self.scene.length-137:
            if self.clear:
                if self.index==1 and self.bridge_reveal is not None and self.time-self.bridge_reveal<11.5:
                    self.request('Đợi hậu quân qua đường nhánh rồi theo sau')
                    return
                if self.index < len(SCENES)-1:
                    self.travel = Travel(self.index+1,mounted=self.index==0 and self.dojo_departing)
                    self.moving = False
                    self.guarding = False
                    self.emit('travel')
            else:
                self.request('Hoàn thành mục tiêu trước khi đi tiếp')

    def step(self, dt, cmd):
        self.time += dt
        if self.mode=='guild_rest':
            if cmd.choice==3 and self.defense_completed:
                self.defense_briefing=True
                self.mode='prepare'
                return
            if cmd.choice==2:
                if self.defense_completed:
                    self.mode='play'
                    self.travel=Travel(FINAL_SCENE)
                    self.emit('travel')
                elif self.siege_completed:self.begin_defense_briefing()
                else:self.begin_siege_briefing()
            return
        if self.mode=='mission_reward':
            self.reward_elapsed+=dt
            if (cmd.interact or cmd.choice==2) and self.reward_elapsed>=2.5:
                rank=self.pending_reward or 2
                self.reward_rank=max(self.reward_rank,rank)
                self.lien_hoan_unlocked|=rank>=2
                if cmd.choice==2:
                    self.outfit=2+rank
                    self.weapon=3+rank
                self.pending_reward=0
                self.mode='play' if rank==1 else 'guild_rest'
                self.checkpoint_revision+=1
                self.emit('learn')
                self.request('Đã trang bị bộ mới' if cmd.choice==2 else 'Đã cất phần thưởng vào võ khố')
            return
        if self.mode=='later':
            if self.time-self.later_since>=2.8:
                self.mode='play'
                self.x=self.scene.waypoint
                self.camera=max(0.,self.x-480)
                self.interact()
            return
        if self.mode=='prepare':
            if cmd.choice in (1,2,3,4):
                self.prepare(('point','light','heavy','palm')[cmd.choice-1])
            return
        if self.travel is not None:
            travel=self.travel
            travel.elapsed+=dt
            if travel.elapsed>=travel.fade_out and self.index!=travel.destination:
                self.enter(travel.destination)
                if not travel.homecoming:
                    self.recover_health(*MAP_RECOVERY[self.difficulty])
                if travel.destination==2 and self.reward_rank<1:
                    self.pending_reward=1
                if travel.homecoming:self.restore_homecoming()
                if travel.mounted:
                    self.mounted=True
                    self.found=1
                    self.request('Ba huynh đệ lên đường · bám theo xe lương')
                self.chapter_card=0.
                self.checkpoint_revision+=1
            if travel.mounted and self.index==travel.destination:
                self.x+=95*dt
                self.horse_stride+=95*dt
                self.moving=True
                for i,ally in enumerate(self.mounted_allies):
                    ally.ride_to(self.x-PASS_RIDER_OFFSETS[i],200,dt)
            if travel.elapsed>=travel.finish:
                self.travel=None
                if self.pending_reward:
                    self.mode='mission_reward'
                    self.reward_elapsed=0.
                self.moving=False
                self.walk_velocity=0.
                if travel.mounted:
                    self.request('Bám theo đoàn xe · 3 ngón để ngựa chồm')
            return
        if self.rescue_castoff is not None:
            self.moving=False
            self.guarding=False
            self.action=''
            if self.time-self.rescue_castoff>=RESCUE_DEPART_TIME:
                if self.index==FINAL_SCENE:
                    self.finale_completed=True
                    self.travel=Travel(0,homecoming=True)
                else:
                    self.travel=Travel(self.index+1)
                self.emit('travel')
            return
        if self.mode == 'market_choice':
            if cmd.choice in (1,2):
                self.river_pass = cmd.choice==2
                self.mode = 'play'
                self.request('Đã nhận thẻ cá · lối ven nước' if self.river_pass else 'Đã chọn đường cái qua trạm')
                self.emit('interact')
            return
        if self.mode == 'choice':
            if cmd.choice in (1, 2):
                self.ending, self.mode = cmd.choice, 'ending'
                self.emit('ending')
            return
        if self.mode != 'play':
            return
        if self.practicing:
            if cmd.skip_practice:
                self.finish_practice()
            else:
                self.step_practice(dt,cmd)
            return
        if self.index == 4:
            self.elapsed+=dt
            self.chapter_card=max(0.,self.chapter_card-dt)
            if FERRY_CROSSING+FERRY_LANDING<=self.elapsed<FERRY_CROSSING+FERRY_LANDING+1.4:
                self.request('Bà Tư: Đã tới bến an toàn. Cậu về báo tin cho thầy đi!')
            if self.elapsed>=FERRY_CROSSING+FERRY_LANDING+1.4:
                self.travel=Travel(0,homecoming=True)
                self.emit('travel')
            return
        if self.bridge_reveal is not None and self.knocks<3:
            if self.time-self.bridge_reveal >= .35+self.knocks*.46:
                self.knocks+=1
                self.emit('knock')
        if cmd.interact:
            self.interact()
            if self.mode != 'play' or self.travel is not None or self.rescue_castoff is not None:
                return
        if self.dialogue >= 0:
            return
        self.elapsed += dt
        self.chapter_card = max(0.,self.chapter_card-dt)
        self.notice_time = max(0.,self.notice_time-dt)
        self.flash = max(0.,self.flash-dt)
        self.immune = max(0.,self.immune-dt)
        self.dodge_cooldown = max(0.,self.dodge_cooldown-dt)
        self.update_sparks(dt)
        self.chest_air = max(0., self.chest_air-dt)
        if self.tea_since is None:
            self.update_hero(dt,cmd)
        else:
            stay=self.time-self.tea_since
            self.x=self.tea_start_x+(MARKET_TEA_X-self.tea_start_x)*tea_approach(stay)
            if cmd.move and self.tea_can_leave:
                self.tea_leaving_at=self.time
            if self.tea_leaving_at is not None and self.time-self.tea_leaving_at>=TEA_STAND_TIME:
                self.tea_since=self.tea_leaving_at=None
        if self.index==3 and self.found<2:
            self.update_market_watch(dt)
        if self.index==3:
            for i,p in enumerate(self.market_people):
                watching=self.market_alert==3 and any(abs(e.x-p['x'])<650 for e in self.living) and self.camera-100<p['x']<self.camera+1450
                p['attention']=min(1.,p['attention']+dt*3) if watching else max(0.,p['attention']-dt*2)
                active=p['role'] in ('porter','hai','lam','rider')
                goal=p['home']+math.sin(self.elapsed*.20+p['phase'])*(180 if p['role']=='rider' else 75)
                if watching:
                    if p['watch_x'] is None:
                        side=1 if p['x']>=self.x else -1
                        p['watch_x']=max(450.,min(3590.,self.x+side*(370+85*(i%6)))) if abs(p['x']-self.x)<310 else p['x']
                    goal=p['watch_x']
                    target=max(-85.,min(85.,(goal-p['x'])*1.8)) if abs(goal-p['x'])>9 else 0.
                else:
                    p['watch_x']=None
                    target=max(-65.,min(65.,(goal-p['x'])*1.4)) if active else 0.
                for j,other in enumerate(self.market_people):
                    if i==j or abs(other['depth']-p['depth'])>14:continue
                    distance=p['x']-other['x']
                    if abs(distance)<100:
                        direction=1 if distance>0 or distance==0 and i>j else -1
                        target+=direction*(100-abs(distance))*1.5
                target=max(-90.,min(90.,target))
                p['speed']+=(target-p['speed'])*(1-math.exp(-dt/.20))
                delta=p['speed']*dt;p['x']+=delta;p['stride']+=abs(delta)
                if abs(p['speed'])>5:p['facing']=1 if p['speed']>0 else -1
                elif p['attention']>.35:p['facing']=1 if self.x>p['x'] else -1
        if self.index in (2,3) and not self.uses_dao and self.tea_since is None and not self.boxing:
            rope=self.rope_target
            threat=any(enemy.health>0 and abs(enemy.x-self.x)<165 for enemy in self.enemies)
            if self.action or self.guarding or threat or (rope is not None and abs(rope-self.x)<143):
                self.sword_ready_until=self.time+.82
            if self.time<self.sword_ready_until:
                self.sword_draw=min(1.,self.sword_draw+dt/.28)
            else:
                self.sword_draw=max(0.,self.sword_draw-dt/.42)
        if self.pending_wave and self.inspected and not self.living:
            self.enemies.extend(Enemy.spawn(*enemy) for enemy in self.scene.reinforcements)
            self.pending_wave = False
            self.request('Có địch tiếp viện!')
        for enemy in self.enemies:
            if self.found<2 and enemy.state in ('escort','escort_warn','escort_idle'):
                continue
            self.update_enemy(enemy,dt)
        if self.index==1 and self.found:
            self.update_mounted_allies(dt)
        self.update_siege(dt)
        self.update_defense(dt)
        if self.index==FINAL_SCENE and not self.living and self.final_wave<2:
            if len(self.boat_departures)==self.final_wave:
                self.boat_departures.append(self.time)
                self.emit('interact')
                recovered = self.recover_health(*((38, 75), (25, 58), (0, 0))[self.difficulty])
                message = ('Thuyền 1 đã rời bến! Quân tinh nhuệ sắp tràn lên cầu!'
                           if self.final_wave == 0 else 'Thuyền 2 đã ra khơi! Chuẩn bị đón Thống Lĩnh Thủy Quân!')
                self.request(f'{message} +{recovered} máu' if recovered else message)
            elif self.time-self.boat_departures[-1]>=3.0:
                self.final_wave+=1
                spawned = [Enemy.spawn(*unit) for unit in PIER_WAVES[self.final_wave]]
                if self.final_wave==2:
                    for unit in spawned:
                        if unit.kind=='captain':
                            unit.health = unit.max_health = 210
                    self.request('THỐNG LĨNH THỦY QUÂN xuất trận! Giữ vững cầu ván!')
                self.enemies.extend(spawned)
                self.emit('warning')
        if self.index==2 and self.x>=self.scene.waypoint:
            self.inspected=True
        if self.index==3:
            limit=self.scene.waypoint+12
            self.x=min(limit,self.x)
            for enemy in self.enemies:
                enemy.x=min(limit-45,enemy.x)
            if self.escorting and self.rescue_x>=self.scene.waypoint-355 and not self.pier_guard_sent:
                self.pier_guard_sent=True
                self.enemies.append(Enemy.spawn('guard',self.scene.waypoint-110))
                self.request('Lính tràn ra cầu ván!')
        if self.escorting and not self.rescue_unloading and self.rescue_nearby and not self.rescue_blocked:
            previous_boarded=self.rescue_boarded
            remaining=self.scene.waypoint-self.rescue_x
            pace=min(1.,max(0.,(remaining-42)/128))
            target_speed=44+81*pace*pace*(3-2*pace)
            self.rescue_speed+=(target_speed-self.rescue_speed)*(1.-math.exp(-dt/.22))
            self.rescue_x=min(self.scene.waypoint,self.rescue_x+self.rescue_speed*dt)
            if self.rescue_boarded>previous_boarded:
                self.emit('interact')
                if self.rescue_boarded==3:
                    self.rescue_speed=0.
                    self.request('Bà Tư đã lên đò · tới cầu ván')
        else:
            self.rescue_speed=0.
        if self.tide and 820 < self.x < 1040 and not self.immune:
            self.health -= 7
            self.immune = .75
            self.x = max(58,self.x-54)
            self.request('Sóng dạt vào lạch. Chờ nước rút!')
            self.burst(self.x,self.floor-20,'hurt')
            self.emit('splash')
        if self.health <= 0:
            self.health = 0
            self.mode = 'lost'
            self.emit('lost')
        if getattr(self, 'free_training', False):
            self.health = 100
            self.stamina = min(100., self.stamina + 48. * dt)
            self.x = max(62., min(695., self.x))
            if not self.living:
                sparring = Enemy.spawn('guard', 520 if self.x < 380 else 220)
                sparring.health = sparring.max_health = 120
                self.enemies = [sparring]
        target = max(0.,min(self.scene.length-1280,self.x-585))
        # Keep the player visible while scouting; the old automatic look-ahead
        # jumped an entire screen to the cart and snapped back afterwards.
        self.camera += (target-self.camera)*(1.-math.exp(-dt*(3.5 if self.index==1 else 5.8)))

    def enter_free_training(self):
        """Enter An Nghia Duong free training dojo with every martial skill unlocked."""
        self.enter(0)
        self.free_training = True
        self.mode = 'play'
        self.dialogue = -1
        self.dojo_departing = True
        self.practice = len(PRACTICE)
        self.reward_rank = 4
        self.lien_hoan_unlocked = True
        self.health = 100
        self.stamina = 100.
        self.x = 240.
        self.facing = 1
        self.enemies = [Enemy.spawn('guard', 500)]
        self.enemies[0].health = self.enemies[0].max_health = 120
        self.pending_wave = False
        self.request('Võ đường Tự do · Toàn bộ chiêu thức đã mở khóa!')

    def update_mounted_allies(self,dt):
        engaged=set()
        for i,ally in enumerate(self.mounted_allies):
            ally.cooldown=max(0.,ally.cooldown-dt)
            ally.swing=max(0.,ally.swing-dt)
            if self.bridge_reveal is not None:
                if self.inspected and i==1:
                    ally.ride_to(self.scene.waypoint+190,170,dt)
                elif self.time-self.bridge_reveal<.8:
                    ally.ride_to(self.x+(88,210)[i],180,dt)
                else:
                    ally.moving=False
                ally.facing=-1
                continue
            if self.ambush_time is None:
                if self.dismounting:
                    ally.x=self.tether_x[i+1]+self.dismount_step
                    ally.moving=False
                    continue
                if not self.moving:
                    ally.moving=False
                    continue
                # One formation in road coordinates. Both attendants take the leader's
                # exact displacement, including the last partial step at a waypoint.
                goal=self.x-PASS_RIDER_OFFSETS[i]
                previous_stride=ally.stride
                ally.ride_to(goal,320,dt)
                ally.facing=self.facing
                if self.mounted and ally.stride//96>previous_stride//96:
                    for offset in (-48,46):
                        self.kick_hoof_dust(ally.x+offset,PASS_RIDER_DEPTHS[i],.68)
                continue
            ally.flip=max(0.,ally.flip-dt)
            ally.stagger=max(0.,ally.stagger-dt)
            if self.found>=2 and not self.living:
                ally.ride_to(PASS_HANDOFF_X+(100,210)[i],225,dt)
                if not ally.moving:
                    ally.facing=-1
                continue
            flank=self.scene.waypoint+(-225,225)[i]
            if ally.swing_target is not None:
                target=ally.swing_target
                engaged.add(id(target))
                ally.moving=False
                if ally.swing>ally.action_total*.46 and not ally.stagger:
                    continue
                ally.swing_target=None
                distance=(target.x-ally.x)*ally.facing
                if not ally.stagger and target.health>0 and -10<=distance<=103:
                    if target.state in ('idle','walk') and target.counter_cooldown<=0 and ally.move_kind=='blade':
                        target.state,target.timer='parry',.34
                        target.counter_cooldown=3.2
                        target.countering=True
                        target.health=max(1,target.health-3)
                        self.burst(target.x,self.floor-95,'parry')
                        continue
                    target.health=max(0,target.health-(15+i*2))
                    target.state='stun' if target.health else 'dead'
                    target.timer=.27 if target.health else .88
                    self.body_contact(target,target.x,ally.facing,15+i*2,ally.move_kind=='blade')
                    if not target.health:
                        self.defeated+=1
                continue
            if ally.swing:
                ally.moving=False
                continue
            living=self.living
            candidates=[e for e in living if id(e) not in engaged and
                        not any(other.swing_target is e for other in self.mounted_allies)]
            if len(living)<=2:
                candidates=[e for e in candidates if abs(e.x-self.x)>125 and
                            min(self.mounted_allies,key=lambda other:abs(other.x-e.x)) is ally]
                if abs(flank-self.x)<135:
                    flank=self.x+(-150,150)[i]
            target=min(candidates,key=lambda e:abs(e.x-flank),default=None)
            if target is None or ally.stagger:
                ally.ride_to(flank,0 if ally.stagger else 175,dt)
                continue
            engaged.add(id(target))
            side=1 if i==0 else -1
            destination=target.x-side*(65+25*math.sin(self.time*2+i))
            ally.ride_to(destination,225,dt)
            ally.facing=1 if target.x>=ally.x else -1
            if abs(ally.x-target.x)<=90 and not ally.cooldown:
                ally.exchanges+=1
                ally.cooldown=1.30+.15*i
                ally.action_total=.86
                ally.swing=ally.action_total
                ally.move_kind='kick' if ally.exchanges%3==0 else 'blade'
                ally.flip=0.
                ally.swing_target=target

    def update_market_watch(self,dt):
        distance=abs(self.x-self.market_cart_x)
        previous=self.market_alert
        if self.tea_since is not None or distance>MARKET_WARNING_DISTANCE+45:
            self.market_alert=0
            self.market_close_time=0.
        elif previous<3:
            limit=MARKET_WARNING_DISTANCE+45 if previous else MARKET_WARNING_DISTANCE
            self.market_alert=2 if distance<436 else 1 if distance<limit else 0
            self.market_close_time=self.market_close_time+dt if distance<285 else 0.
            if self.market_close_time>=.82 or (distance<358 and self.action in ('light','heavy','sword_form','martial_form','boxing')):
                self.market_alert=3
            if self.market_alert>previous:
                self.request((
                    '',
                    'Lính áp giải: Tránh lối! Giữ xa xe tù.',
                    'Hộ vệ giơ giáo: Dừng lại! Lùi ra sau.',
                    'Lính áp giải: Đã cảnh cáo! Bắt lấy hắn!',
                )[self.market_alert])
                self.emit('warning')

        cart=self.market_cart_x
        for slot,enemy in enumerate(self.market_escort):
            if enemy.health<=0:
                continue
            pursues=self.market_alert==3 and (slot<3 or not self.market_cart_moving)
            if pursues:
                if enemy.state in ('escort','escort_warn','escort_idle'):
                    enemy.state='idle'
                continue
            if enemy.state=='stun' and enemy.timer>0.:
                continue
            target=cart+MARKET_ESCORT_OFFSETS[slot]
            step=max(-235*dt,min(235*dt,target-enemy.x))
            enemy.x+=step
            enemy.walk_cycle+=abs(step)
            enemy.facing=(-1 if self.x<enemy.x else 1) if slot==0 and self.market_alert else (-1 if step<0 else 1)
            enemy.state='escort_warn' if slot==0 and self.market_alert else 'escort' if abs(step)>.08 else 'escort_idle'
            enemy.timer=0.

    def kick_dust(self,x):
        if self.scene.map_id not in (1,2,5,6,7,9,10,11):
            return
        self.dust=[p for p in self.dust if self.time-p[0]<.45]
        self.dust.append((self.time,x))

    def kick_hoof_dust(self,x,depth=0.,strength=1.):
        self.hoof_dust=[p for p in self.hoof_dust if self.time-p[0]<.7]
        self.hoof_dust.append((self.time,x,depth,strength))

    def update_hero(self, dt, cmd):
        previous_x=self.x
        foot_contact=False
        if self.air_height>0 or self.air_speed>0:
            self.air_speed-=2000*dt
            self.air_height=max(0.,self.air_height+self.air_speed*dt)
            if not self.air_height:
                self.air_speed=0.
                obstacle=min(self.living,key=lambda enemy:abs(enemy.x-self.x),default=None)
                if obstacle is not None and abs(obstacle.x-self.x)<42:
                    side=1 if self.x>=obstacle.x else -1
                    self.x=max(54,min(self.scene.length-54,obstacle.x+side*42))
                self.kick_dust(self.x)
        if self.dismounting:
            self.x=self.tether_x[0]+self.dismount_step
            self.moving=False
            return
        if self.watching_camp:
            self.moving=False
            return
        if self.stalking:
            self.moving=bool(cmd.move)
            self.facing=cmd.move or self.facing
            self.x=max(PASS_LOOKOUT-140,min(self.cart_x-125,self.x+cmd.move*98*dt)) if self.cart_x>PASS_LOOKOUT else self.x
            if not (cmd.light or cmd.heavy) or abs(self.x-self.cart_x)>245:
                return
            self.ambush_time=self.time
            self.request('Hộ tiêu: Giữ rương! Có người đánh úp!')
            self.emit('warning')
        if self.mounted:
            self.guarding = False
            self.horse_rear_cooldown=max(0.,self.horse_rear_cooldown-dt)
            trigger=cmd.heavy and not self.horse_trigger
            self.horse_trigger=cmd.heavy
            if trigger and not self.horse_rear_cooldown and not self.horse_rear_time:
                self.horse_rear_time=self.horse_rear_total
                self.horse_rear_cooldown=3.6
                self.walk_velocity=0.
                self.emit('neigh')
                self.horse_voice_at=self.time+18.
            if self.horse_rear_time:
                previous=self.horse_rear_time
                self.horse_rear_time=max(0.,previous-dt)
                self.moving=False
                if previous>.36>=self.horse_rear_time:
                    self.kick_hoof_dust(self.x+self.facing*55,strength=1.45)
                    self.emit('hoof')
                return
            target=cmd.move*PASS_RIDE_SPEED
            self.walk_velocity+=(target-self.walk_velocity)*(1.-math.exp(-dt/(.22 if cmd.move else .095)))
            if abs(self.walk_velocity)<2:
                self.walk_velocity=0.
            before=self.x
            ceiling=min(self.interaction_x+28,max(54.,self.cart_x-PASS_FOLLOW_DISTANCE))
            self.x=max(54,min(ceiling,self.x+self.walk_velocity*dt))
            distance=abs(self.x-before)
            previous_stride=self.horse_stride
            self.horse_stride+=distance
            self.moving=distance>.02
            if self.moving:
                self.facing=1 if self.x>before else -1
                if self.time>=self.horse_voice_at:
                    self.emit('neigh')
                    self.horse_voice_at=self.time+18.
            elif cmd.move:
                self.walk_velocity=0.
            if self.horse_stride//96>previous_stride//96:
                for offset in (-51,48):
                    self.kick_hoof_dust(self.x+offset,strength=.60+.4*abs(self.walk_velocity)/PASS_RIDE_SPEED)
                self.emit('hoof')
            return
        if self.action_time > 0:
            self.action_time = max(0.,self.action_time-dt)
            if not self.action_time:
                if self.action == 'pickup':
                    self.chest_on_cart = False
                    self.carrying = True
                    self.request('Mang rương đến cho Hai Ngạnh ở ngã ba')
                finished=self.action
                self.action = ''
                self.boxing_move = None
                if finished in ('martial_form','lien_hoan') and self.martial_sword_return:
                    self.action='draw_return'
                    self.action_time=self.action_total=.22
        if cmd.switch_style and self.can_switch_style:
            self.boxing=not self.boxing
            self.boxing_buffer=None
            self.cancel_link()
            self.sword_draw=0. if self.boxing else 1.
            self.sword_ready_until=0. if self.boxing else self.time+.72
            self.action='switch_style'
            self.action_time=self.action_total=.28
            self.request('Tay không · Jab, Cross, Hook, Uppercut' if self.boxing else f'Đã rút {WEAPONS[self.weapon].lower()}')
            self.emit('draw')
        pose = 'heavy' if cmd.heavy else 'light' if cmd.light else ''
        if self.boxing:
            if cmd.guard or cmd.dodge or self.action=='hurt':
                self.boxing_buffer=None
            elif pose and pose!=self.attack_pose and self.boxing_move and self.action_time<=.20:
                self.boxing_buffer=(pose,cmd.face,self.time+.23)
            if self.boxing_buffer and self.time>self.boxing_buffer[2]:
                self.boxing_buffer=None
        if pose and pose != self.attack_pose and not cmd.guard and not cmd.dodge:
            candidate = next((form for form in self.available_forms if form.follow == pose), None)
            if candidate is not None and self.stamina>=candidate.cost:
                self.queued_form = candidate
        fresh_heavy=pose=='heavy' and self.attack_pose!='heavy'
        if (fresh_heavy and self.lien_hoan_unlocked and not self.practicing
                and self.link_source=='heavy' and self.time<=self.link_until):
            self.lien_buffer_until=self.time+.55
        self.attack_pose = pose
        if cmd.dodge and not self.practicing and not self.carrying:
            if self.action in ('light', 'heavy', 'dodge'):
                self.kick_buffer_until = self.time + .85
        if self.time > self.kick_buffer_until or self.action == 'hurt' or self.carrying:
            self.kick_buffer_until = -1.
        if self.time > self.link_until or cmd.guard or cmd.dodge or self.carrying:
            self.queued_form = None
        if cmd.guard or cmd.dodge or self.carrying:self.lien_buffer_until=-1.
        self.moving = False
        can_act = not self.action and not self.carrying and not self.air_height
        buffered=self.boxing_buffer if can_act and self.boxing and not pose else None
        wants_light=cmd.light or bool(buffered and buffered[0]=='light')
        wants_heavy=cmd.heavy or bool(buffered and buffered[0]=='heavy')
        heavy_move=BOXING_MOVES['heavy'][self.boxing_turn['heavy']] if self.boxing else None
        light_move=BOXING_MOVES['light'][self.boxing_turn['light']] if self.boxing else None
        heavy_cost=heavy_move.stamina if heavy_move else 31
        light_cost=light_move.stamina if light_move else 14
        if can_act and cmd.face:
            self.facing = cmd.face
        elif buffered and buffered[1]:
            self.facing=buffered[1]
        was_guarding = self.guarding
        self.guarding = cmd.guard and can_act and self.stamina > 7
        self.guard_age = (self.guard_age+dt if was_guarding else 0.) if self.guarding else 1.
        if self.guarding and not was_guarding:
            self.emit('guard')
            if not self.practicing:
                self.open_link('guard',1.2)
        elif (was_guarding and not self.guarding and not self.practicing
              and not (self.link_source=='parry' and self.time<=self.link_until)):
            self.open_link('guard',1.2)
        martial=next((move for move in MARTIAL_MOVES if move.source==self.link_source),None)
        use_martial=(can_act and not self.practicing and (cmd.dodge or self.time<=self.kick_buffer_until)
                     and not self.dodge_cooldown and self.time<=self.link_until
                     and martial is not None and self.stamina>=martial.cost)
        if can_act and self.time<=self.lien_buffer_until and self.stamina>=44:
            self.action='lien_hoan'
            self.action_total=self.action_time=LIEN_HOAN_DURATION
            self.lien_stage=-1
            self.lien_buffer_until=-1.
            self.martial_sword_return=not self.boxing
            self.stamina-=44
            self.cancel_link()
            self.guarding=False
            self.dodge_cooldown=LIEN_HOAN_DURATION+.18
            self.request('Liên Hoàn Cước')
            self.emit('ult')
        elif use_martial:
            self.kick_buffer_until=-1.
            self.active_martial=martial
            self.martial_sword_return=not self.boxing
            self.action='martial_form'
            self.action_total=self.action_time=martial.duration
            self.attack_landed=False
            self.martial_launched=False
            self.stamina-=martial.cost
            self.dodge_cooldown=martial.duration+.18
            self.facing=cmd.face or self.facing
            self.guarding=False
            self.boxing_buffer=None
            self.cancel_link()
            self.request(martial.name)
            self.emit('heavy_swing')
        elif can_act and self.queued_form is not None:
            self.active_form = form = self.queued_form
            self.cancel_link()
            self.facing = cmd.face or cmd.move or self.facing
            self.action = 'sword_form'
            self.action_total = self.action_time = form.duration
            self.attack_landed = False
            self.stamina -= form.cost
            self.emit('heavy_swing')
        elif can_act and cmd.dodge and not self.dodge_cooldown and self.stamina >= 18:
            self.cancel_link()
            self.action = 'dodge'
            self.action_time = self.action_total = .48
            self.attack_landed=False
            self.kick_dust(self.x)
            self.dodge_cooldown = .67
            self.immune = .41
            self.stamina -= 18
            self.dodge_direction = cmd.move or self.facing
            self.guarding = False
            self.emit('dodge')
            if not self.practicing:
                self.open_link('dodge',1.35)
        elif can_act and not self.guarding and ((wants_heavy and self.stamina>=heavy_cost) or (wants_light and self.stamina>=light_cost)):
            if cmd.move:
                self.facing = cmd.move
            self.cancel_link()
            self.action = 'heavy' if wants_heavy and self.stamina>=heavy_cost else 'light'
            self.boxing_move=heavy_move if self.action=='heavy' else light_move
            self.attack_landed = False
            if self.boxing_move:
                self.boxing_buffer=None
                self.boxing_turn[self.action]=1-self.boxing_turn[self.action]
                self.action_time=self.action_total=self.boxing_move.duration
                self.stamina-=self.boxing_move.stamina
                self.emit('fist_swing')
            else:
                self.action_time=self.action_total=.67 if self.action=='heavy' else .39
                self.stamina-=heavy_cost if self.action=='heavy' else light_cost
                self.emit('heavy_swing' if self.action=='heavy' else 'swing')
        if self.action:
            self.walk_velocity=0.
        age = self.action_total-self.action_time
        if self.action == 'lien_hoan':
            index,move,local=lien_hoan_phase(age)
            if index!=self.lien_stage:
                self.lien_stage=index
                self.attack_landed=False
                self.martial_launched=False
            if move.flight and local>=move.takeoff and not self.martial_launched:
                self.martial_launched=True
                self.air_speed=1000*move.flight
                self.kick_dust(self.x)
            if .10<local<move.duration-.12:
                advance=move.advance/(move.duration-.22)*dt
                gap=min(((e.x-self.x)*self.facing for e in self.living if (e.x-self.x)*self.facing>=0),default=999.)
                self.x+=self.facing*min(advance,max(0.,gap-42))
            if local>=move.contact and not self.attack_landed:
                self.attack_landed=True
                self.resolve_attack(False,form=move)
                self.emit('punch')
                self.kick_dust(self.x+self.facing*28)
        elif self.action == 'martial_form':
            move=self.active_martial
            if move.flight and age>=move.takeoff and not self.martial_launched:
                self.martial_launched=True
                self.air_speed=1000*move.flight
                self.kick_dust(self.x)
            if .12<=age<move.duration-.18:
                distance=move.advance/(move.duration-.30)*dt
                if move.damage or self.air_height<25:
                    gap=min(((enemy.x-self.x)*self.facing for enemy in self.living
                             if (enemy.x-self.x)*self.facing>=0),default=999.)
                    distance=min(distance,max(0.,gap-42))
                self.x+=self.facing*distance
            if age>=move.contact and not self.attack_landed:
                self.attack_landed=True
                if move.damage:
                    self.resolve_attack(False,form=move)
                    self.emit('punch')
                    if not move.flight:
                        self.kick_dust(self.x)
        elif self.action == 'dodge':
            phase=min(1.,age/.48)
            steady,burst=(85,245) if self.boxing else (130,340)
            self.x += self.dodge_direction*(steady+burst*math.sin(math.pi*phase))*dt
            if phase>=.72 and not self.attack_landed:
                self.attack_landed=True
                self.kick_dust(self.x)
                if not self.practicing and not self.carrying and not self.boxing:
                    target=min(self.living,key=lambda e:abs(e.x-self.x),default=None)
                    if target and abs(target.x-self.x)<110:
                        self.facing=1 if target.x>=self.x else -1
                    self.open_link('dodge',1.35)
        elif self.action == 'sword_form':
            form = self.active_form
            if age<form.contact+.07:
                progress=age/(form.contact+.07)
                step=form.advance/(form.contact+.07)*(0.3+1.1*math.sin(math.pi*progress))*dt
                gaps=[(enemy.x-self.x)*self.facing for enemy in self.living
                      if (enemy.x-self.x)*self.facing>=0]
                if gaps:
                    step=min(step,max(0.,min(gaps)-32))
                self.x+=self.facing*step
            if age>=form.contact and not self.attack_landed:
                self.attack_landed = True
                self.kick_dust(self.x+35*self.facing)
                sentry=self.first_form_sentry
                before=sentry.health if sentry else 0
                self.resolve_attack(False, form)
                if form is SWORD_FORMS[0] and sentry and sentry.health<before:
                    self.first_form_practiced=True
                    self.first_form_until=self.time+2.4
                    self.emit('learn')
        elif self.action in ('light','heavy'):
            heavy=self.action=='heavy'
            punch=self.boxing_move
            hit_time=punch.contact if punch else .29 if heavy else .135
            if punch and age<hit_time:
                step=(punch.advance/hit_time)*math.sin(math.pi*age/hit_time)*dt
                gap=min(((enemy.x-self.x)*self.facing for enemy in self.living
                         if (enemy.x-self.x)*self.facing>=0),default=999.)
                self.x+=self.facing*min(step,max(0.,gap-34))
            elif not punch and hit_time-.11 < age < hit_time+.10:
                self.x += self.facing*(144 if self.action=='heavy' else 87)*dt
            if age >= hit_time and not self.attack_landed:
                self.attack_landed = True
                if self.action=='heavy':
                    self.kick_dust(self.x+35*self.facing)
                self.resolve_attack(heavy,punch=punch)
                if not punch:
                    self.open_link(self.action,1.2)
                elif not self.practicing:
                    self.open_link(self.action,1.2)
        elif not self.action and not self.air_height:
            speed=93 if self.guarding else (165 if self.index==1 else 195) if self.carrying else 205 if self.index in (1,3) else 245
            target=cmd.move*speed
            smoothing=.16 if cmd.move else .10
            self.walk_velocity+=(target-self.walk_velocity)*(1.-math.exp(-dt/smoothing))
            if abs(self.walk_velocity)<9 and not cmd.move:
                self.walk_velocity=0.
            self.x+=self.walk_velocity*dt
            self.walk_cycle+=abs(self.walk_velocity)*dt
            velocity=abs(self.walk_velocity)
            if velocity>178:self.gait='jog'
            elif velocity<140:self.gait='walk'
            prev_gait=self.gait_phase
            self.gait_phase+=abs(self.walk_velocity)*dt/(160 if self.gait=='jog' else 110)
            if not self.guarding and abs(self.walk_velocity)>=9:
                self.facing=1 if self.walk_velocity>0 else -1
            self.moving=abs(self.walk_velocity)>=15
            if self.moving and not self.mounted and not self.practicing and int(prev_gait*2)!=int(self.gait_phase*2):
                foot_contact=True
        recovery=9 if self.guarding or self.action in ('martial_form','lien_hoan') or self.air_height else 26
        self.stamina = min(100.,self.stamina+recovery*dt)
        unclamped=self.x
        ceiling=self.scene.waypoint+12 if self.index==3 else self.scene.length-54
        self.x = min(ceiling,max(720 if self.index==4 else 54,self.x))
        if self.moving and self.x!=unclamped:
            self.walk_cycle=max(0.,self.walk_cycle-abs(unclamped-self.x))
            self.walk_velocity=(self.x-previous_x)/dt
            self.moving=abs(self.x-previous_x)>.02
        if self.index==1 and self.bridge_reveal is not None and self.inspected:
            tail=pass_prison_point((self.time-self.bridge_reveal-.7)*155-860)
            limit=max(self.handoff_origin,tail[0]-210) if tail else self.handoff_origin
            excess=max(0.,self.x-limit)
            if excess:
                self.x-=excess
                self.walk_cycle=max(0.,self.walk_cycle-excess)
                self.moving=abs(self.x-previous_x)>.02
                self.walk_velocity=(self.x-previous_x)/dt if self.moving else 0.

        if foot_contact and self.moving and abs(self.x-previous_x)>.02:
            self.emit('run' if self.gait=='jog' else 'step')

    def step_practice(self, dt, cmd):
        self.chapter_card = 0.
        self.boxing = self.practice <= 2
        self.flash = max(0.,self.flash-dt)
        self.dodge_cooldown=max(0.,self.dodge_cooldown-dt)
        self.update_sparks(dt)
        if not self.action and self.practice==6:
            self.practice_acrobat='spin' if self.practice_hits==0 else 'roll'
        previous_x=self.x
        previous_stride=self.walk_cycle
        previous_action=self.action
        recovering=self.practice_pending or previous_action=='dodge'
        self.update_hero(dt,Input(move=0 if recovering else cmd.move,face=cmd.face,
                                  light=not recovering and cmd.light and self.practice in (1,3),
                                  heavy=not recovering and cmd.heavy and self.practice in (2,4),
                                  guard=cmd.guard and self.practice==5,
                                  dodge=not recovering and cmd.dodge and self.practice==6))
        if self.practice==6 and self.practice_acrobat=='spin' and self.action=='dodge':
            self.x=previous_x
            age=self.action_total-self.action_time
            if age>=.24 and self.bag_hit_at<self.time-age:
                if -18<=(PRACTICE_POST-self.x)*self.facing<=142:
                    self.bag_hit_at=self.time
                    self.burst(PRACTICE_POST,self.floor-98,'hit')
                    self.emit('punch')
        # Students can repeat a gesture in the practice area without having to wait for stamina.
        self.stamina = 100.
        self.x = min(self.x,PRACTICE_POST-62.)
        if self.moving:
            self.walk_cycle=previous_stride+abs(self.x-previous_x)
            if abs(self.x-previous_x)<.05:
                self.moving=False
                self.walk_velocity=0.
        if self.walk_cycle//37>previous_stride//37:
            self.kick_dust(self.x)
            self.emit('run' if self.gait=='jog' else 'step')
        if self.practice_pending and not self.action:
            self.complete_practice_step()
            return
        if self.practice==0:
            passed=self.moving and self.x>=PRACTICE_LINE
        elif self.practice in (1,2,3,4):
            passed=False  # The actual strike advances these lessons in resolve_attack.
        elif self.practice==5:
            passed=self.guarding and self.guard_age>=.55
        else:
            passed=previous_action=='dodge' and self.action!='dodge'
            if passed:
                self.practice_hits+=1
                passed=self.practice_hits>=2
        if passed:
            self.complete_practice_step()

    def update_sparks(self, dt):
        for p in self.sparks:
            p.x += p.vx*dt
            p.y += p.vy*dt
            p.vy += 515*dt
            p.life -= dt
        self.sparks = [p for p in self.sparks if p.life > 0]

    def complete_practice_step(self):
        self.practice+=1
        self.practice_hits=0
        self.practice_pending=False
        self.emit('learn')
        if not self.practicing:
            self.finish_practice()

    def finish_practice(self):
        self.practice=len(PRACTICE)
        self.practice_pending=False
        self.boxing=False
        self.mode='later'
        self.moving=False
        self.action=''
        self.later_since=self.time
        self.checkpoint_revision+=1

    def resolve_attack(self, heavy, form=None, *, punch=None):
        if self.practicing:
            if self.practice in ((2,4) if heavy else (1,3)) and -18 <= (PRACTICE_POST-self.x)*self.facing <= 142:
                self.bag_hit_at=self.time
                self.burst(PRACTICE_POST,self.floor-98,'hit')
                self.practice_hits+=1
                if self.practice in (1,2) and self.practice_hits<2:
                    return
                self.practice_pending=True
            return
        reach = punch.reach if punch else form.reach if form else 137 if heavy else 110
        targets = 1 if punch else form.targets if form else 2 if heavy else 1
        rope = self.rope_target
        if punch and rope is not None and not self.market_cart_moving and abs(rope-self.x)<116:
            self.request('Nắm tay giữa khung để rút vũ khí cắt dây')
        if not punch and not isinstance(form,MartialMove) and rope is not None and not self.market_cart_moving and -15 <= (rope-self.x)*self.facing <= reach:
            self.request(self.evidence.discovered)
            self.found += 1
            self.burst(rope,self.floor-66,'hit')
            if self.index==3:
                self.rescue_released_at=self.time
                self.enemies.append(Enemy.spawn('spearman',3480))
            elif self.index==5:
                self.channel_opened_at=self.time
        near = [e for e in self.living if -15 <= (e.x-self.x)*self.facing <= reach
                and not (self.index==7 and e.entry_at is not None)]
        if self.index==3 and self.market_alert<3 and any(e in self.market_escort for e in near):
            # An attack on the rear guard alerts the convoy too. Measuring only
            # distance to the cart let players hit its rear file without response.
            self.market_alert=3
            self.market_close_time=.82
            self.request('Hộ vệ: Có kẻ tập kích! Bảo vệ xe tù!')
            self.emit('warning')
        for enemy in sorted(near,key=lambda e:abs(e.x-self.x))[:targets]:
            damage = ((22,37),(19,42),(24,34),(17,46),(24,39),(21,43),(26,41),(22,47))[self.weapon][int(heavy)]
            if form is not None:
                damage = form.damage + (3 if isinstance(form,SwordForm) and self.uses_dao else 0)
            elif punch:
                damage=punch.damage
            if enemy.kind in ('elite','captain') and enemy.state in ('idle','walk') and (self.x-enemy.x)*enemy.facing>0:
                if not isinstance(form,MartialMove) and enemy.counter_cooldown<=0 and enemy.strikes%2==0:
                    chip=max(2,round(damage*.22))
                    enemy.health=max(1,enemy.health-chip)
                    enemy.state,enemy.timer='parry',.38
                    enemy.counter_cooldown=3.6
                    enemy.countering=True
                    self.burst((self.x+enemy.x)/2,self.floor-104,'parry')
                    self.request('Cao thủ gạt đòn · Lộn né hoặc phản cước!')
                    continue
                damage -= 10
                self.request('Đỡ đòn phản công để phá thế thủ')
            if (self.index in (1,2,3,4,5,6,7,8,FINAL_SCENE) and enemy.kind in ('guard','spearman')
                    and not isinstance(form,MartialMove) and enemy.counter_cooldown<=0
                    and enemy.state in ('idle','walk') and (self.x-enemy.x)*enemy.facing>0):
                chip=max(2,round(damage*(.35 if heavy else .18)))
                enemy.health=max(1,enemy.health-chip)
                enemy.state,enemy.timer='parry',.34
                enemy.counter_cooldown=3.2
                enemy.countering=True
                self.burst((self.x+enemy.x)/2,self.floor-100,'parry')
                self.request('Lính gạt đòn · đỡ/né rồi phản công bằng cước!')
                continue
            self.drop_loot(enemy)
            enemy.health -= damage
            enemy.state = 'dead' if enemy.health <= 0 else 'stun'
            enemy.timer = .88 if enemy.health <= 0 else .56 if heavy or form is not None else .31
            origin=enemy.x
            enemy.x = min(self.scene.length-55,max(55,enemy.x+self.facing*(form.push if form else 25 if heavy else 12)))
            blade=punch is None and not isinstance(form,MartialMove)
            self.body_contact(enemy,origin,self.facing,damage,blade,115 if punch or isinstance(form,MartialMove) else 99)
            if enemy.health <= 0:
                self.defeated += 1

    def drop_loot(self, owner):
        if self.index != 1 or self.inspected:
            return
        if owner is None and self.carrying or owner is not None and self.chest_owner is owner:
            self.chest_x = self.x if owner is None else owner.x
            self.chest_owner = None
            self.carrying = False
            self.chest_air = .42

    def update_enemy(self, enemy, dt):
        enemy.timer = max(0.,enemy.timer-dt)
        enemy.counter_cooldown=max(0.,enemy.counter_cooldown-dt)
        if enemy.health <= 0:
            return
        if self.index==7 and self.update_defense_entry(enemy,dt):
            return
        hp,speed,damage,reach,wind = ENEMIES[enemy.kind]
        if self.index==3:
            # A full twelve-man convoy needs more room for gesture recovery
            # than the three isolated forest sentries.
            damage=round(damage*.80)
            wind*=1.12
        dx = self.x-enemy.x
        rival = None
        if self.index==7:
            speed*=1.48+(self.enemies.index(enemy)%3)*.06
        if self.index in (5,6):
            slot=self.enemies.index(enemy)
            # Two thirds contest allied fighters, the rest pressure the player.
            if slot%3!=2 and abs(dx)>105 and self.mounted_allies:
                rival=min(self.mounted_allies,key=lambda a:abs(a.x-enemy.x))
                dx=rival.x-enemy.x
            damage=round(damage*.85)
            wind*=1.12
        if self.index==7:
            from game.campaign_siege import ALLY_LANES
            rival=self.raid_opponent(enemy)
            dx=(rival.x if rival else self.x)-enemy.x
            lane=-ALLY_LANES[enemy.raid_post] if rival else 0.
            circling=(rival is not None and enemy.raid_flank and not enemy.rider and
                      (enemy.x-rival.x)*enemy.raid_flank<52 and abs(dx)<190 and
                      enemy.state in ('walk','ready','idle','circle'))
            if circling:
                lane+=enemy.raid_flank*36
            # Keep the second rank visible behind the first.
            slot=self.enemies.index(enemy)
            lane+=(1 if slot%2 else -1)*(16 if enemy.rider else 10)
            enemy.depth+=max(-85*dt,min(85*dt,lane-enemy.depth))
            if circling:
                enemy.state='circle'
                enemy.facing=enemy.raid_flank
                enemy.x+=enemy.raid_flank*speed*dt
                enemy.walk_cycle+=speed*dt
                return
            damage=round(damage*.72)
            wind*=1.21
            if enemy.rider:
                self.update_raid_rider(enemy,rival,dx,damage,dt)
                return
        if self.index == 1:
            if self.bridge_reveal is None and self.ambush_time is None and enemy.kind=='guard':
                slot=next(i for i,e in enumerate(self.enemies) if e is enemy)
                previous_x=enemy.x
                enemy.x=self.cart_x+PASS_ESCORT[slot][0]
                enemy.depth=PASS_ESCORT[slot][1]
                rested=self.elapsed-self.camp_arrival-slot*.09
                enemy.state='walk' if self.cart_x<self.scene.waypoint else 'idle'
                if rested>=0 and slot not in (0,4,9):
                    target,depth=PASS_CAMP_SLOTS[slot]
                    phase=min(1.,rested/1.35)
                    blend=phase*phase*(3-2*phase)
                    enemy.x=self.cart_x+PASS_ESCORT[slot][0]+(target-PASS_ESCORT[slot][0])*blend
                    enemy.depth+=(depth-enemy.depth)*blend
                    enemy.state='camp_walk' if phase<1 else 'camp_rest'

                enemy.walk_cycle+=abs(enemy.x-previous_x)
                enemy.facing=(-1 if enemy.x<previous_x else 1) if enemy.state=='camp_walk' else (-1 if slot%2 else 1) if enemy.state=='camp_rest' else 1
            if self.bridge_reveal is not None or self.ambush_time is None:
                return
            if enemy.state in ('camp_rest','settling','camp_walk'):
                enemy.state,enemy.timer='camp_rise',.72
            if enemy.state=='camp_rise' and enemy.timer:
                return
            if enemy.state=='camp_rise':
                enemy.state,enemy.timer='camp_leave',1.15
            if enemy.state=='camp_leave':
                goal=pass_combat_depth(self.enemies.index(enemy))
                shift=max(-110*dt,min(110*dt,goal-enemy.depth))
                enemy.depth+=shift
                enemy.walk_cycle+=abs(shift)*1.25
                if enemy.timer:
                    return
                enemy.depth=goal
                enemy.state='idle'
            slot=self.enemies.index(enemy)
            # Outer files engage the two companions. Central guards contest the chest.
            flank=0 if slot in (0,1,5) else 1 if slot in (3,4,9) else None
            if flank is not None and abs(dx)>86:
                rival=self.mounted_allies[flank]
                dx=rival.x-enemy.x
            damage+=2
            wind*=.94
        enemy.targets_player = rival is None
        dist = abs(dx)
        if enemy.state=='dodge':
            enemy.x = min(self.scene.length-55,max(55,enemy.x-enemy.facing*245*dt))
            if not enemy.timer:
                enemy.state='ready'
                enemy.counter_cooldown=2.4
            return
        if enemy.state=='leap':
            enemy.x = min(self.scene.length-55,max(55,enemy.x+enemy.facing*260*dt))
            if not enemy.timer:
                enemy.last_attack='leap'
                enemy.state,enemy.timer='recover',.62
                enemy.strikes+=1
                self.kick_dust(enemy.x+enemy.facing*45)
                if rival:
                    if abs(rival.x-enemy.x)<=reach+24 and (rival.x-enemy.x)*enemy.facing>=-25 and not rival.flip:
                        rival.stagger=.36
                        rival.cooldown=max(rival.cooldown,.55)
                        self.body_contact(rival,rival.x,enemy.facing,round(damage*1.25),True)
                else:
                    self.enemy_strike(enemy,abs(self.x-enemy.x),reach+22,round(damage*1.25))
            return
        if enemy.state=='parry':
            if not enemy.timer:
                if enemy.kind=='captain' and enemy.strikes%3==1:
                    enemy.state,enemy.timer='dodge',.46
                    self.kick_dust(enemy.x)
                    return
                enemy.overhead=False
                enemy.wind=enemy.timer=.68*(1.20,1.,.90)[self.difficulty]
                enemy.state='wind'
                self.emit('warning')
            return
        boss_max = enemy.max_health if getattr(enemy, 'max_health', 0) else hp
        enraged = enemy.kind=='captain' and enemy.health <= boss_max/2
        if enraged and not getattr(self, 'boss_phase2', False):
            self.boss_phase2 = True
            self.flash = max(self.flash, 0.35)
            self.stamina = min(100., self.stamina + 25.)
            self.burst(enemy.x, self.floor - 110, 'heavy')
            self.emit('warning')
            if self.index == FINAL_SCENE:
                self.request('THỐNG LĨNH THỦY QUÂN · BÃO NỘ! Gạt chuẩn & tung Liên Hoàn Cước!')
            else:
                self.request('Đội trưởng Hộ vệ nổi trận lôi đình · Cẩn thận liên chiêu!')
        if enemy.kind=='captain' and not self.inspected:
            return
        if enemy.state == 'wind':
            if not enemy.timer:
                enemy.last_attack='thrust'
                combo = (enraged or self.index in (1,2,3,4,5,6,7) and enemy.countering) and enemy.strikes%2==0
                enemy.state,enemy.timer = 'combo' if combo else 'recover', .36 if combo else .64
                if enemy.overhead:
                    damage=round(damage*1.3)
                    reach+=9
                    self.kick_dust(enemy.x+enemy.facing*reach)
                enemy.strikes += 1
                if rival:
                    if dist <= reach and dx*enemy.facing >= -19:
                        if not rival.flip:
                            rival.stagger=.32
                            rival.cooldown=max(rival.cooldown,.48)
                            self.body_contact(rival,rival.x,enemy.facing,damage,True)
                else:
                    self.enemy_strike(enemy,dist,reach,damage)
            return
        if enemy.state == 'combo':
            if not enemy.timer:
                enemy.last_attack='kick'
                enemy.state,enemy.timer = 'recover',.61
                if rival:
                    if dist<=reach+13 and dx*enemy.facing>=-19 and not rival.flip:
                        rival.stagger=.32
                        rival.cooldown=max(rival.cooldown,.48)
                        self.body_contact(rival,rival.x,enemy.facing,damage,False)
                else:
                    self.enemy_strike(enemy,dist,reach+13,round(damage*.78) if self.index in (1,2,3) else damage)
            return
        if enemy.state in ('stun','recover') and enemy.timer:
            return
        enemy.countering=False
        enemy.facing = 1 if dx>0 else -1
        if dist > (2800 if self.index==7 else 1300 if self.index==3 and self.market_alert==3 else 650 if self.index in (5,6) else 850 if self.index==1 and self.carrying else 463):
            enemy.state = 'idle'
        elif enemy.kind=='captain' and 145 < dist < 265 and enemy.counter_cooldown<=0 and enemy.strikes%2==1:
            enemy.state,enemy.timer='leap',.68
            enemy.counter_cooldown=3.2 if not enraged else 2.2
            self.emit('warning')
            self.kick_dust(enemy.x)
        elif dist <= reach*.92:
            # One opponent commits at a time, so a surrounding group still gives a readable response window.
            if not rival and sum(other is not enemy and other.targets_player and other.health>0 and
                   (other.state in ('wind','combo') or (other.state=='recover' and other.timer>.42))
                   for other in self.enemies)>=(2 if self.index in (3,4,5,6,7) else 1):
                enemy.state = 'ready'
                return
            enemy.overhead=enemy.kind in ('guard','raider') and enemy.strikes%2==1
            enemy.wind = wind*(1.32 if enemy.overhead else 1.)*(.71 if enraged else 1)*(1.30,1.,.88)[self.difficulty]
            if enemy is self.first_form_sentry:
                enemy.wind=max(enemy.wind,.77)
            enemy.state,enemy.timer = 'wind',enemy.wind
            self.emit('warning')
        else:
            enemy.state = 'walk'
            if self.index==1 and self.carrying:
                speed *= 1.55
            stride = enemy.facing*speed*(1.26 if enraged else 1)*dt
            ahead = [abs(other.x-enemy.x) for other in self.enemies
                     if other is not enemy and other.health>0 and (other.x-enemy.x)*enemy.facing>0
                     and abs(other.x-self.x)<dist and (self.index not in (3,5,6,7) or self.enemies.index(other)%3==self.enemies.index(enemy)%3)]
            room = max(0.,min(ahead)-49) if ahead and not rival else abs(stride)
            if room == 0.:
                enemy.state = 'ready'
            else:
                distance=min(abs(stride),room)
                enemy.x += enemy.facing*distance
                enemy.walk_cycle += distance

    def enemy_strike(self, enemy, dist, reach, damage):
        self.emit('swing')
        if (dist > reach or (self.x-enemy.x)*enemy.facing < -19) or self.immune:
            return
        if self.guarding and (enemy.x-self.x)*self.facing >= -18:
            lesson=enemy is self.first_form_sentry
            if self.guard_age < (.34 if lesson else .275):
                self.parries += 1
                self.open_link('parry',1.15 if lesson else .95)
                enemy.state,enemy.timer = 'stun', .96
                self.stamina = min(100.,self.stamina+14)
                self.request('Gạt đòn! Phản công ngay')
                self.burst((enemy.x+self.x)/2,self.floor-115,'parry')
            else:
                self.stamina = max(0.,self.stamina-19)
                self.health -= 2
                self.burst((enemy.x+self.x)/2,self.floor-108,'block')
            return
        self.cancel_link()
        self.drop_loot(None)
        self.lien_buffer_until=-1.
        self.health -= round(damage*(.70,1.,1.20)[self.difficulty])
        self.immune = .54
        self.action = 'hurt'
        self.action_time = self.action_total = .29
        origin=self.x
        self.x = min(self.scene.length-54,max(54,self.x+enemy.facing*43))
        self.body_contact(self,origin,enemy.facing,damage,enemy.last_attack!='kick')

    @property
    def can_board_final_boat(self):
        return (self.index==FINAL_SCENE and self.final_wave==2 and not self.living
                and self.rescue_castoff is None and abs(self.x-self.scene.waypoint)<103)

    def goal_x(self):
        if self.index==FINAL_SCENE:
            return min(self.living,key=lambda e:abs(e.x-self.x)).x if self.living else self.scene.waypoint
        if self.index==7:
            return min(self.living,key=lambda e:abs(e.x-self.x)).x if self.living else GUILD_LINE
        if self.index==6:
            if self.cell_opened_at is None:return CELL_X
            if not self.inspected:return min(SAFE_X,self.siege_rescued_x+220)
        if self.practicing:
            return PRACTICE_LINE if self.practice==0 else PRACTICE_POST
        if not self.inspected:
            return self.interaction_x
        if self.clear:
            return self.scene.length-80
        if self.living:
            return min(self.living,key=lambda e:abs(e.x-self.x)).x
        return self.scene.length-80
