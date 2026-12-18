"""Mission three: a group assault, physical cell door, and a guarded withdrawal."""
import math

CELL_X = 3360.
SAFE_X = 4080.
ALLY_LANES = (-36., 23., -13., 42., -53., 4.)


class SiegeMission:
    def begin_siege_briefing(self):
        if self.mode != 'guild_rest' or self.siege_completed:
            return
        self.siege_briefing = True
        self.dialogue = 0
        self.mode = 'play'
        self.emit('interact')

    def enter_siege(self):
        from game.campaign import MountedAlly
        self.cell_opened_at = None
        self.siege_rescued_x = CELL_X
        self.siege_rescued_stride = 0.
        self.siege_rescued_moving = False
        self.siege_alarm = False
        self.siege_stage = 0
        self.siege_dust_at = 0.
        if self.index not in (5, 6):
            return
        self.siege_active = True
        self.siege_briefing = False
        self.inspected = self.index == 5
        self.mounted_allies = [MountedAlly(max(55., self.x+(i-1)*95))
                              for i in range(2 if self.index == 5 else 6)]
        self.request('An Nghĩa Đường xuất trận · giữ thế đỡ khi bị vây')

    def siege_interact(self):
        from game.campaign import Enemy, Travel
        if self.index != 6:
            return False
        if self.cell_opened_at is None and abs(self.x-CELL_X)<103:
            if self.action or self.air_height:
                return True
            if any(abs(e.x-CELL_X)<195 for e in self.living):
                self.request('Đánh lui lính quanh cửa giam trước')
                return True
            self.cell_opened_at=self.time
            self.action='unlock_cell'
            self.action_time=self.action_total=1.2
            self.walk_velocity=0.
            self.found=1
            self.emit('interact')
            self.emit('warning')
            self.request('Cửa giam đã mở! Viện binh đang tới · giữ lối cho huynh đệ')
            for kind,x in self.scene.reinforcements:
                soldier=Enemy.spawn(kind,x)
                soldier.health+=(8,14,24)[self.difficulty]
                soldier.max_health=soldier.health
                self.enemies.append(soldier)
            self.pending_wave=False
            self.siege_alarm=True
            return True
        if self.x>self.scene.length-137:
            if self.clear:
                self.siege_completed=True
                self.travel=Travel(0,homecoming=True)
                self.emit('travel')
            else:
                self.request('Đưa đủ hai huynh đệ ra cổng · đánh lui quân đuổi theo')
            return True
        return True

    def update_siege(self,dt):
        if self.index not in (5,6):return
        self.update_siege_allies(dt)
        if self.index!=6:return
        if self.cell_opened_at is None:
            stage=0 if self.x<1860 else 1
        else:
            stage=2
            if self.time-self.cell_opened_at>=2.7:
                # Two rescued men keep a formation and wait for their escort.
                blocked=any(self.siege_rescued_x-55<e.x<self.siege_rescued_x+190
                            for e in self.living)
                delta=min(self.x+30,SAFE_X)-self.siege_rescued_x
                distance=max(0.,min(112*dt,delta)) if not blocked and abs(self.x-self.siege_rescued_x)<410 else 0.
                self.siege_rescued_x+=distance
                self.siege_rescued_stride+=distance
                self.siege_rescued_moving=distance>.01
            self.inspected=self.siege_rescued_x>=SAFE_X-5
            if self.inspected:stage=3
        if stage!=self.siege_stage:
            self.siege_stage=stage
            self.request(('Phá vòng canh ở đường vào','Đánh vào cổng trại · tới nhà giam',
                          'Hai huynh đệ đã ra ngoài · đánh chặn viện binh',
                          'Đã cứu đủ hai người · trở về An Nghĩa Đường')[stage])

    def update_siege_allies(self,dt):
        from game.campaign import MARTIAL_MOVES
        from game.campaign_defense import DEFENDER_POSTS
        acrobatics={m.sprite:m for m in MARTIAL_MOVES}
        claimed=set()
        for i,ally in enumerate(self.mounted_allies):
            ally.cooldown=max(0.,ally.cooldown-dt)
            ally.swing=max(0.,ally.swing-dt)
            ally.stagger=max(0.,ally.stagger-dt)
            technique=acrobatics.get(ally.move_kind) if ally.swing else None
            if technique:
                age=ally.action_total-ally.swing
                airborne=technique.takeoff<age<technique.takeoff+technique.flight
                ally.flip=dt if airborne and technique.sprite=='aerial' else 0.
                if airborne:
                    direction=-ally.facing if ally.flip else ally.facing
                    distance=88 if ally.flip else 18
                    ally.x=max(65.,min(self.scene.length-65,ally.x+direction*distance*dt/technique.flight))
                if age-dt<technique.takeoff+technique.flight<=age and technique.flight:
                    self.kick_hoof_dust(ally.x,-ALLY_LANES[i],.65)
            else:
                ally.flip=0.
            if ally.swing_target is not None:
                target=ally.swing_target
                claimed.add(id(target));ally.moving=False
                contact=technique.contact if technique else ally.action_total*.54
                if ally.action_total-ally.swing<contact and not ally.stagger:continue
                ally.swing_target=None
                reach=technique.reach if technique else 110
                if not ally.stagger and target.health>0 and reach and -15<=(target.x-ally.x)*ally.facing<=reach:
                    # Soldiers parry too; the player's flank remains useful.
                    if target.state in ('idle','walk','ready') and target.counter_cooldown<=0 and ally.move_kind=='blade':
                        target.state,target.timer='parry',.30
                        target.counter_cooldown=3.8
                        target.countering=True
                        self.burst(target.x,self.floor-94,'parry')
                    else:
                        damage=round(technique.damage*.60) if technique else 13+i%3*2
                        target.health=max(0,target.health-damage)
                        target.state='stun' if target.health else 'dead'
                        target.timer=.22 if target.health else .88
                        self.body_contact(target,target.x,ally.facing,damage,ally.move_kind=='blade' and not (self.index==7 and i==5))
                        if not target.health:self.defeated+=1
                continue
            if ally.swing:
                ally.moving=False;continue
            candidates=[e for e in self.living if id(e) not in claimed
                        and abs(e.x-self.x)<690 and abs(e.x-ally.x)<520
                        and not any(a.swing_target is e for a in self.mounted_allies)]
            if self.index==7:
                station=DEFENDER_POSTS[i]
                radius=180 if i==5 else 325
                candidates=[e for e in self.living if e.entry_at is None and id(e) not in claimed
                            and abs(e.x-station)<radius and not any(a.swing_target is e for a in self.mounted_allies)]
            # Prefer a separate duel when another soldier is available. The
            # player's own target remains available if the group is small.
            target=min(candidates,key=lambda e:(
                abs(e.x-self.x)<125,
                sum(abs(e.x-other.x)<150 for other in self.living if id(other) in claimed),
                sum(abs(e.x-other.x)<130 for other in self.mounted_allies if other is not ally),
                abs(e.x-ally.x),
            ),default=None)
            if ally.stagger:
                ally.moving=False;continue
            if target is not None:
                claimed.add(id(target))
                side=(1 if target.x>=ally.x else -1) if self.index==7 else (1 if i%2==0 else -1)
                goal=target.x-side*(72+6*(i%3))
                if self.index==7:
                    goal=max(station-radius+85,min(station+radius-85,goal))
                    if target.state=='circle' and abs(target.x-ally.x)<95:
                        goal=ally.x
                ally.ride_to(goal,200,dt)
                ally.facing=1 if target.x>=ally.x else -1
                if abs(target.x-ally.x)<98 and not ally.cooldown:
                    ally.exchanges+=1
                    ally.action_total=.90
                    ally.swing=.90
                    ally.cooldown=1.45+i%3*.12
                    ally.move_kind='kick' if ally.exchanges%3==0 else 'blade'
                    if self.index in (6,7) and not (self.index==7 and i==5):
                        cycle=('blade','back_kick','blade','tornado','back_kick')
                        ally.move_kind=cycle[(ally.exchanges+i-1)%len(cycle)]
                        if target.state=='wind' and (target.rider or ally.exchanges%2==0):
                            ally.move_kind='aerial'
                        if ally.move_kind in acrobatics:
                            ally.action_total=acrobatics[ally.move_kind].duration
                            ally.swing=ally.action_total
                            ally.cooldown=ally.action_total+.50+.08*(i%3)
                    ally.swing_target=target
            else:
                if self.index==7:
                    goal=DEFENDER_POSTS[i]
                else:
                    goal=max(55,min(self.scene.length-70,self.x+(-300,220,-140,400,-450,80)[i]))
                ally.ride_to(goal,175,dt)
                if not ally.moving:ally.facing=self.facing
            if ally.moving and ally.stride%64<200*dt and abs(ally.x-self.x)<650:
                # Footsteps raise sparse dust, never a spell trail.
                self.dust.append((self.time,ally.x))
