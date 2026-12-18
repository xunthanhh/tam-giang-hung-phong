"""Campaign locations and dialogue for Huyết Lộ Tam Giang."""

from dataclasses import dataclass

GUILD_THEME = 'vadim_makes_sound-atlas-china-567494'
FINAL_SCENE = 10  # Keep the two legacy ending checkpoints at indices 8 and 9.
PIER_WAVES = (
    (('spearman',840),('guard',1060),('guard',1290)),
    (('guard',870),('spearman',1060),('elite',1260),('spearman',1460)),
    (('spearman',840),('captain',1050),('guard',1310)),
)


@dataclass(frozen=True)
class Evidence:
    x: int
    objective: str
    discovered: str


@dataclass(frozen=True)
class Scene:
    chapter: int
    name: str
    map_id: int
    length: int
    waypoint: int
    objective: str
    speaker: str
    lines: tuple[str, ...]
    enemies: tuple[tuple[str, int], ...] = ()
    reinforcements: tuple[tuple[str, int], ...] = ()
    npc: str = ''
    evidence: tuple[Evidence, ...] = ()


FERRY_CROSSING = 10.0
FERRY_LANDING = 2.0

# Two files of guards leave room in the middle for the cart and its draft animal.
PASS_ESCORT = tuple((x+lane*45,depth) for lane,depth in ((0,30),(1,4))
                    for x in (-278,-171,-66,192,297))
PASS_CART_START = 1030
PASS_LOOKOUT = 5750
PASS_CART_SPEED = 158.
PASS_RIDE_SPEED = 248.
PASS_FOLLOW_DISTANCE = 760.
PASS_RIDER_OFFSETS = (230,460)
PASS_RIDER_DEPTHS = (12,24)
PASS_DISMOUNT_TIME = 1.28
PASS_BASE_LENGTH = 8780
PASS_HANDOFF_X = 8510


def pass_prison_point(distance):
    if distance<0:
        return None
    knots=((0,8440,-130,.62),(300,8590,-65,.76),(550,8790,-6,.88),(1800,10040,0,.90))
    for a,b in zip(knots,knots[1:]):
        if distance<=b[0]:
            u=(distance-a[0])/(b[0]-a[0])
            return tuple(a[k]+(b[k]-a[k])*u for k in (1,2,3))
    return 10040+distance-1800,0,.90
PASS_CAMP_SLOTS = ((-310,4),(-440,98),(-310,99),(-180,98),
                   (330,4),(-50,99),(80,98),(210,99),(340,98),(50,30))


def pass_combat_depth(slot):
    return -10 if slot in (0,1,5) else -24 if slot in (3,4,9) else 0

# World-space offsets and ground depth, rear sentry first.
PRISON_ESCORT = tuple((offset,(-8,8)[i%2]) for i,offset in enumerate(
    (-600,-500,-400,-300,-200,-100,330,430,530,630,730,830)))

SCENES = (
    Scene(1, 'An Nghĩa Đường', 5, 2800, 1450, 'Nhận nhiệm vụ từ thầy Đặng Hổ', 'Đặng Hổ', (
        'Bách, quan quân vừa chiếm chuyến lương của dân chài. Con cùng Hai Ngạnh và Lâm xuống đèo Thiên Lý lấy lại.',
        'Đệ tử tuân lệnh, thưa thầy.',
        'Hai Ngạnh và Lâm sẽ đi cùng. Chuẩn bị rồi lên đường.',
    ), npc='dang_ho'),
    Scene(1, 'Đèo Thiên Lý', 9, 10280, 7300, 'Lấy lại lương cho dân chài', 'Hai Ngạnh', (
        'Rương đã thu hồi. Nhờ sư huynh trông giúp, đệ kiểm tra ngã ba.',
        'Xe tù rẽ xuống chợ! Ta giữ rương, Lâm đưa xe lương về. Đệ vòng Hắc Lâm đón đầu họ.',
    ), tuple(('guard',PASS_CART_START+offset) for offset,_ in PASS_ESCORT), npc='hai_nganh', evidence=(
        Evidence(275, 'Lên ngựa ở chân đèo', 'Bám theo chiếc xe chở rương.'),
        Evidence(PASS_LOOKOUT, 'Qua đường núi · dừng ở rặng tre', 'Xuống ngựa, hạ thấp người. Đợi đoàn xe nghỉ ở phía trước.'),
    )),
    Scene(2, 'Đường mòn Hắc Lâm', 2, 3300, 3060, 'Vượt chốt · đón đầu xe tù', 'Hai Ngạnh', (),
          (('spearman', 900), ('guard', 1730), ('spearman', 2480))),
    Scene(2, 'Chặn xe giữa chợ', 6, 4320, 4000, 'Theo dân chài xuống đò', 'Bà Tư Sương', (
        'Đủ người rồi! Lên đò đi cậu. Ghe áp giải còn ở bên kia lạch.',
    ), tuple(('spearman', 0) for _ in PRISON_ESCORT), evidence=(
        Evidence(1615, 'Hỏi lối qua chợ cá', 'Bác bán cá chỉ lối tắt xuống cầu bến.'),
        Evidence(3100, 'Chém dây trói ở xe tù', 'Dây đứt! Giữ đường xuống đò cho dân chài.'),
    )),
    Scene(2, 'Bến Tam Giang', 3, 2800, 720, 'Cập bến an toàn · trở về võ đường', 'Bà Tư Sương', ()),
    Scene(3, 'Đường tới trại quân', 10, 3300, 3060, 'Cùng sư huynh tới trại quân', 'Hai Ngạnh', (),
          (('spearman', 620), ('guard', 760), ('guard', 1530), ('spearman', 1690),
           ('spearman', 2370), ('guard', 2510), ('guard', 2850))),
    Scene(3, 'Phá trại cứu huynh đệ', 7, 4200, 3360, 'Phá vòng vây · mở nhà giam', 'Hai Ngạnh', (),
          tuple(('spearman' if i%3!=1 else 'guard',x) for i,x in enumerate(
              (650,780,920,1060, 1730,1850,1990,2130, 2600,2730,2870,3010, 3200,3330,3500,3630))),
          tuple(('guard' if i%3==1 else 'spearman',x) for i,x in enumerate(
              (3820,3940,4060,4180, 4300,4420,4540,4660)))),
    Scene(4, 'Giữ An Nghĩa Đường', 5, 2800, 1450, 'Cùng thầy giữ võ đường', 'Đặng Hổ', ()),
    Scene(4, 'Soái hạm giữa sóng dữ', 4, 1590, 604, 'Hạ Đội trưởng Hộ vệ trên soái hạm', 'Đội trưởng Hộ vệ', (
        'Ngươi dám đơn thương độc mã lội qua sóng dữ lên soái hạm cứu Đặng Hổ?',
        'Qua được lưỡi đao của ta rồi hãy hỏi lão vì sao mật lệnh mang dấu Hắc Lâm!',
    ), (('guard', 480), ('captain', 1084), ('guard', 1437)), npc='captain_ready'),
    Scene(4, 'Cửa phá trước bình minh', 11, 1960, 1500, 'Đối diện Quan Nội tán Nguyễn Khoa Đăng', 'Nguyễn Khoa Đăng', (
        'Đặng Hổ đang ở khoang sau. Bản đồ mật đạo trong tay ngươi đổi được đường sống cho cả bến chài.',
        'Giữ lời huyết thệ với sư phụ, hay giao bản đồ mở cửa phá cho dân chài thoát nạn trước bình minh?',
    ), npc='khoa_order'),
    Scene(5, 'Chuyến đò cuối · Bão Đêm Tam Giang', 3, 1650, 315, 'Giữ cầu ván cho ba thuyền dân rời bến', 'Hai Ngạnh', (),
          PIER_WAVES[0]),
)


OPENING = (
    'Quan quân chiếm lương, dân chài tới An Nghĩa Đường cầu viện.',
    'Trần Bách lên đường tìm Hai Ngạnh và Đặng Hổ.',
)

PRACTICE = (
    ('Đi tới vạch tập', 'Giơ 1 ngón trỏ, đưa bàn tay sang phải của khung webcam.'),
    ('Boxing · Jab và Cross', 'Đứng gần bao, giữ 2 ngón để tập Jab rồi Cross.'),
    ('Boxing · Hook và Uppercut', 'Giữ 3 ngón để tập Hook rồi Uppercut.'),
    ('Kiếm · Chém ngang', 'Rút kiếm, giơ 2 ngón để chém nhanh vào bao.'),
    ('Kiếm · Bổ kiếm', 'Giơ 3 ngón để bổ kiếm xuống bao tập.'),
    ('Giữ thế đỡ', 'Xòe tay và giữ yên. Đỡ đúng lúc có thể gạt đòn địch.'),
    ('Cước pháp và lộn vai', 'Xòe tay, vung hai lần để tập đá xoay rồi lộn vai.'),
)


# Travel beats are keyed by the destination scene, after the first playable location.
TRAVEL_LINES = (
    '',
    'Hai sư huynh đã lên yên. Cả ba cùng bám theo đoàn xe.',
    'Xe tù vừa khuất sau rặng cây. Bách rẽ xuống Hắc Lâm để đón đầu.',
    'Xe áp giải đi trước qua chợ. Bách giữ khoảng cách, chờ cơ hội cứu dân chài.',
    'Bà Tư đưa mọi người tới bến an toàn. Bách trở về An Nghĩa Đường báo tin cho thầy.',
    'Đặng Hổ giao nhiệm vụ mới. Cùng Hai Ngạnh và Lâm cứu huynh đệ bị quan quân giam giữ.',
    'Huynh đệ An Nghĩa Đường đã tập hợp. Đánh vào trại, mở cửa giam rồi cùng nhau rút lui.',
    'Quan quân kéo tới trả đũa. Đặng Hổ cùng các môn sinh giữ An Nghĩa Đường.',
    'Có thẻ qua cửa, Trần Bách áp sát soái hạm trong bão.',
    'Quan Nội tán đợi ở cửa phá. Ông biết Đặng Hổ ở đâu.',
    'Bà Tư đã đưa dân xuống bến. Hai Ngạnh mở dây neo, Lâm dẫn người lên thuyền. Bách giữ cầu ván.',
)


ENDINGS = {
    1: ('Huyết Thệ Giang Hồ', 'Trần Bách giữ mật đạo, đưa Đặng Hổ rời soái hạm qua cửa lạch hẹp.',
        'Hai Ngạnh ở lại bến giữ đèn. Món nợ ở Truông Nhà Hồ vẫn còn đó.'),
    2: ('Lặng Sóng Tam Giang', 'Trần Bách giao bản đồ. Hai Ngạnh đưa dân chài qua cửa phá trước sáng.',
        'Về tới xóm, Bà Tư Sương thắp lại ngọn đèn. Truông Nhà Hồ đã ở phía sau.'),
}
