"""
Dinh nghia bo 9 chieu (lop) dung chung cho: thu du lieu, huan luyen AI, test realtime.
Ten de ASCII de cv2.putText va matplotlib hien thi on dinh.
"""
from perception.hand_tracker import ACTIONS

NUM_CLASSES = len(ACTIONS)
CLASS_NAMES = [ACTIONS[i] for i in range(NUM_CLASSES)]

# Huong dan ngan hien tren man hinh khi thu du lieu (ASCII, khong dau)
INSTRUCTIONS = {
    0: "Thu The: de 1-2 tay yen truoc camera (mo/nam ho), KHONG ra chieu",
    1: "Truc Quyen Trai: tay TRAI nam dam, dam thang ve phia camera",
    2: "Truc Quyen Phai: tay PHAI nam dam, dam thang ve phia camera",
    3: "Song Chuong: xoe mot ban tay roi vung sang ben nhu khi ne trong game",
    4: "Nhat Duong Chi: duoi ngon tro, giu va dua tay sang trai/phai hoac giua khung",
    5: "Kiem Quyet: gio ngon tro + giua (chu V), giu yen ~1 giay",
    6: "Kim Cang Ho The: xoe mot ban tay va giu yen nhu khi do trong game",
    7: "Phach Chuong: ban tay duoi thang (canh tay), chem tu tren xuong",
    8: "Tu Khi: gio 3 ngon (tro+giua+ap ut), giu the tay nhu khi danh don nang",
}

# Lat guong anh: Trai <-> Phai (dung cho tang cuong du lieu)
MIRROR_LABEL = {i: i for i in range(NUM_CLASSES)}
MIRROR_LABEL[1], MIRROR_LABEL[2] = 2, 1

# Anh xa ten chieu cua bo luat (RuleGestureClassifier) -> id lop
RULE_TO_ID = {
    "Thu The": 0,
    "Song Chuong": 3,
    "Nhat Duong Chi": 4,
    "Kiem Quyet": 5,
    "Kim Cang Ho The": 6,
    "Tu Khi": 8,
    # "Truc Quyen" -> 1 hoac 2 tuy tay (xu ly rieng)
    # Phach Chuong (7): bo luat KHONG ho tro -> day la diem yeu cua baseline
}
