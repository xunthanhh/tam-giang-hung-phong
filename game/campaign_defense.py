"""Mission four: defend the guild courtyard against three approaching waves."""
GUILD_LINE = 1450.
WAVE_SIZES = (8, 10, 12)
ENTRY_GATES = (140., 745., 2420.)
DEFENDER_POSTS = (350., 815., 1120., 1910., 2440., GUILD_LINE)
# Each file enters through a painted gate and heads for its own defender.
# Only the two central files have orders to seize the master.
RAID_FILES = (
    ((0,0),(1,2),(0,1),(2,4),(1,5),(2,3),(0,0),(2,5)),
    ((2,4),(0,0),(1,1),(2,3),(1,5),(0,2),(2,5),(1,2),(0,1),(2,4)),
    ((0,0),(2,4),(1,1),(2,3),(1,5),(0,2),(2,5),(0,0),(1,2),(2,3),(1,1),(2,5)),
)
RIDERS = ((), (0, 8), (0, 3, 10))


class GuildDefense:
    def begin_defense_briefing(self):
        if self.mode != 'guild_rest' or not self.siege_completed or self.defense_completed:
            return
        self.defense_briefing = True
        self.dialogue = 0
        self.mode = 'play'
        self.emit('warning')

    def enter_defense(self):
        from game.campaign import MountedAlly
        self.defense_wave = 0
        self.defense_next_at = None
        self.defense_won = False
        self.guild_health = 100.
        self.master_capture = 0.
        self.capture_warning = False
        self.defense_captain = None
        if self.index != 7:
            return
        self.defense_briefing = False
        self.pending_wave = False
        self.inspected = True
        self.x = 430.
        self.camera = 0.
        self.mounted_allies = [MountedAlly(x) for x in DEFENDER_POSTS]
        self.spawn_defense_wave()

    def spawn_defense_wave(self):
        from game.campaign import Enemy
        self.defense_wave += 1
        self.defense_next_at = None
        count = WAVE_SIZES[self.defense_wave-1]
        for i in range(count):
            gate_index,post=RAID_FILES[self.defense_wave-1][i]
            gate = ENTRY_GATES[gate_index]
            enemy = Enemy.spawn('guard' if i%3==1 else 'spearman',gate)
            enemy.raid_post=post
            prior=[e for e in self.enemies if e.health>0 and e.raid_post==post]
            enemy.raid_flank=-prior[-1].raid_flank if prior else (1 if gate>DEFENDER_POSTS[post] else -1)
            enemy.rider=i in RIDERS[self.defense_wave-1]
            if enemy.rider:
                enemy.kind='spearman'
            enemy.entry_origin = gate
            direction=-1 if gate_index==2 else 1
            enemy.entry_end = gate+direction*(220+(i%3)*65)
            predecessors=sum(1 for gate_slot,_ in RAID_FILES[self.defense_wave-1][:i] if gate_slot==gate_index)
            enemy.entry_at = self.time+predecessors*.72+gate_index*.24
            enemy.depth = 200.
            enemy.state = 'entry_wait'
            enemy.health = (52,64,80)[self.difficulty]+(self.defense_wave-1)*6
            if self.defense_wave==3 and i==count-1:
                enemy.kind = 'guard'
                enemy.health = (112,144,172)[self.difficulty]
                self.defense_captain = enemy
            enemy.max_health = enemy.health
            self.enemies.append(enemy)
        self.request(('Quan quân phá cổng! Chặn chúng vào bắt thầy!',
                      'Kỵ binh qua cổng bên! Để ý mũi giáo và cứu thầy!',
                      'Đội trưởng dẫn quân xông vào! Bảo vệ Đặng Hổ!')[self.defense_wave-1])

    def update_defense_entry(self,enemy,dt):
        if enemy.entry_at is None:
            return False
        age=self.time-enemy.entry_at
        if age<0:
            enemy.state='entry_wait'
            return True
        progress=min(1.,age/1.55)
        previous=enemy.x
        enemy.x=enemy.entry_origin+(enemy.entry_end-enemy.entry_origin)*progress
        final_depth=(35.,-25.,12.,-42.,55.,-4.)[self.enemies.index(enemy)%6]
        enemy.depth=200.+(final_depth-200.)*progress
        enemy.walk_cycle+=abs(enemy.x-previous)+abs(200.-final_depth)*dt/1.55
        enemy.facing=1 if enemy.entry_end>enemy.entry_origin else -1
        enemy.state='walk'
        if progress>=1.:
            enemy.entry_at=None
        return True

    def raid_opponent(self, enemy):
        """Hold an exchange through its recovery; nearby Bách can intercept."""
        if not self.mounted_allies:
            return None
        if enemy.state not in ('wind','combo','parry','recover','ride_out'):
            enemy.targets_player=abs(self.x-enemy.x)<(118 if enemy.targets_player else 92)
        return None if enemy.targets_player else self.mounted_allies[enemy.raid_post]

    def move_raid_horse(self, enemy, speed, dt):
        previous=enemy.x
        enemy.x=max(75.,min(self.scene.length-75,enemy.x+enemy.facing*speed*dt))
        old_stride=enemy.walk_cycle
        enemy.walk_cycle+=abs(enemy.x-previous)
        if int(old_stride/65)!=int(enemy.walk_cycle/65):
            self.kick_hoof_dust(enemy.x-enemy.facing*38,enemy.depth,.82)
            if abs(self.x-enemy.x)<480:
                self.emit('hoof')

    def update_raid_rider(self, enemy, rival, dx, damage, dt):
        if enemy.state=='stun' and enemy.timer:
            return
        if enemy.state=='ride_out' and enemy.timer:
            self.move_raid_horse(enemy,192*min(1.,enemy.timer/.25),dt)
            return
        if enemy.state in ('wind','parry'):
            if enemy.timer:
                self.move_raid_horse(enemy,51,dt)
                return
            enemy.strikes+=1
            enemy.last_attack='thrust'
            enemy.state,enemy.timer='ride_out',.94
            if rival is None:
                self.enemy_strike(enemy,abs(dx),163,damage)
            elif -16<=dx*enemy.facing<=163 and not rival.flip:
                rival.stagger=.35
                self.body_contact(rival,rival.x,enemy.facing,damage,True)
            return
        enemy.facing=1 if dx>=0 else -1
        if abs(dx)<=156:
            enemy.state='wind'
            enemy.wind=enemy.timer=(.94,.81,.72)[self.difficulty]
            self.emit('warning')
        else:
            enemy.state='walk'
            self.move_raid_horse(enemy,216,dt)

    def update_defense(self,dt):
        if self.index!=7 or self.defense_won:
            return
        self.update_siege_allies(dt)
        master=self.mounted_allies[5] if len(self.mounted_allies)>5 else None
        master_x=master.x if master else GUILD_LINE
        attackers=[e for e in self.living if e.entry_at is None
                   and abs(e.x-master_x)<105 and e.state not in ('stun','parry')]
        guarded=abs(self.x-master_x)<230 or any(abs(a.x-master_x)<110 for a in self.mounted_allies[:5])
        capturing=len(attackers)>=2 and not guarded
        self.master_capture=max(0.,min(100.,self.master_capture+dt*(19 if capturing else -24)))
        self.guild_health=100.-self.master_capture
        if capturing and not self.capture_warning:
            self.request('Thầy bị vây! Quay lại đánh bật toán bắt người!')
            self.emit('warning')
        self.capture_warning=capturing
        if self.guild_health<=0:
            self.mode = 'lost'
            self.request('Đặng Hổ đã bị bắt · giữ 1 ngón để cứu thầy từ đầu trận')
            self.emit('lost')
            return
        if self.living:
            return
        if self.defense_wave==len(WAVE_SIZES):
            self.defense_won = True
            self.request('Đã đánh lui toán bắt người! Về gặp thầy giữa sân.')
            self.emit('learn')
        elif self.defense_next_at is None:
            self.defense_next_at = self.time+3.
            recovered = self.recover_health(*((40, 78), (28, 60), (20, 0))[self.difficulty])
            message = 'Đã đẩy lui một đợt'
            self.request(f'{message} · Hồi {recovered} máu' if recovered else message)
        elif self.time>=self.defense_next_at:
            self.spawn_defense_wave()

    @property
    def can_report_defense(self):
        return self.index == 7 and self.defense_won and abs(self.x-GUILD_LINE) < 140

    def defense_interact(self):
        from game.campaign import Travel
        if self.index!=7:
            return False
        if self.can_report_defense:
            self.defense_completed = True
            self.travel = Travel(0,homecoming=True)
            self.emit('travel')
        return True
