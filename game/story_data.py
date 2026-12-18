"""
Du lieu cot truyen chi tiet 'HUYET LO TAM GIANG' (Dang Trong the ky XVIII: 1721-1725).
Moi canh thoai: (bg_stage, left_char, right_char, speaker, title, line1, line2)
"""

CHAPTER_SCENES = {
    1: [
        (5, "hero", "dang_ho", "ĐẶNG HỔ (Lão Đại)", "MỞ MÀN — ĐƯỜNG THIÊN LÝ ĐÀNG TRONG (THẾ KỶ XVIII)",
         "Đoàn xe chở lúa của triều đình sắp đi qua hẻm núi Truông Nhà Hồ!",
         "Trần Bách, Hai Ngạnh — chuẩn bị lao xuống cướp lương chia cho dân nghèo!"),
        (1, "hero", "archer", "TRẦN BÁCH", "ĐÊM PHỤC KÍCH TRUÔNG NHÀ HỒ",
         "Ta vừa chém vỡ thùng xe... Khoan! Bên trong không có một hạt thóc nào!",
         "Hàng chục tinh binh giương nỏ của Nguyễn Khoa Đăng bật dậy! Cả khu rừng bốc cháy!"),
        (1, "hai_nganh", "dang_ho", "ĐẶNG HỔ", "CHẶN HẬU GIỮA BIỂN LỬA",
         "Ta ở lại cản đường! Hai đứa chạy về Phá Tam Giang tìm Bà Tư Sương!",
         "Lịch trình tối nay chỉ có 4 người biết — tìm ra kẻ đã bán đứng trại!"),
    ],
    2: [
        (2, "hai_nganh", "hero", "HAI NGẠNH", "CHƯƠNG 1: TRO TÀN TRUÔNG NHÀ HỒ",
         "Hắc Lâm Trại thành tro rồi. Lính triều đình lập trạm gác dày đặc khắp đường thiên lý.",
         "Mình vừa đột kích lấy bản đồ bố phòng, nhưng phía trước vẫn còn lính tuần!"),
        (6, "hero", "hai_nganh", "TRẦN BÁCH", "XÓM CHÀI VEN PHÁ — NỖI HOÀI NGHI",
         "Nghe dân làng cầu mong triều đình dẹp sạch thảo khấu... Lòng ta bắt đầu hoài nghi.",
         "Tại sao tại hiện trường lại có mũi tên sắt khắc dấu thủy triều Phá Tam Giang?"),
    ],
    3: [
        (3, "hero", "tu_suong", "BÀ TƯ SƯƠNG", "CHƯƠNG 2: BẾN ĐÒ MA GIỮA PHÁ TAM GIANG",
         "Muốn biết kẻ nội gián và lộ trình thuyền áp giải Đặng Hổ giữa đầm phá sao?",
         "Giúp ta cướp thuyền chở thuốc súng và muối lậu của triều đình ngoài cửa phá đêm nay!"),
        (8, "hai_nganh", "hero", "TRẦN BÁCH", "CHƯƠNG 3: MẬT LỆNH TRÊN THUYỀN THUỐC SÚNG",
         "Mở khoang thuyền rồi! Tờ mật lệnh đóng ấn tín người đã chết 2 năm trước...",
         "Nhưng nét chữ lại giống hệt Đặng Hổ! Phía sau lưng Bến Đò Ma đã bốc cháy ngùn ngụt!"),
    ],
    4: [
        (7, "khoa_dang", None, "QUAN NỘI TÁN NGUYỄN KHOA ĐĂNG", "DINH PHỦ THUẬN HÓA — NƯỚC CỜ CUỐI",
         "Ta cố tình để chúng cướp thuyền thuốc súng nhằm lấy cớ đóng cửa toàn bộ Phá Tam Giang.",
         "Thủy quân đã vây kín — hôm nay dẹp sạch cả thảo khấu lẫn thủy tặc trong một mẻ lưới!"),
        (4, "hero", "boss", "ĐỘI TRƯỞNG HỘ VỆ", "CHƯƠNG 4: SÓNG DỮ TAM GIANG (SÓNG ÔNG · SÓNG BÀ · SÓNG CON)",
         "Giữa cơn bão lớn nhất năm, ngươi dám một mình nhảy lên soái hạm của Quan Nội Tán?!",
         "Muốn chạm tới ngài Nguyễn Khoa Đăng, hãy bước qua thanh đao của ta trước!"),
    ],
    "PRE_CHOICE": [
        (4, "hero", "khoa_dang", "NGUYỄN KHOA ĐĂNG", "TẬP HỒ SƠ BÍ MẬT",
         "Đặng Hổ năm xưa từng tàn sát cả một đoàn thuyền buôn vô tội ở Truông Nhà Hồ để cướp vàng.",
         "Ta dẹp thảo khấu, trị thủy Phá Tam Giang để từ nay dân lành không còn cảnh mất mạng!"),
        (4, "hero", "khoa_dang", "NGUYỄN KHOA ĐĂNG", "LỰA CHỌN CUỐI CÙNG CỦA TRẦN BÁCH",
         "Ngươi muốn giữ cái 'nghĩa' cho một tên đồ tể...",
         "Hay buông đao nộp bản đồ mật đạo để Hai Ngạnh và anh em được sống như con người?"),
    ],
}
