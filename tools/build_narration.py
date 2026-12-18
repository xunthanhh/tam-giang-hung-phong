"""
Tao 9 doan thu am dan chuyen tieng Viet day du (vi-VN-NamMinhNeural) cho Phim Trailer (~2 phut) Huyet Lo Tam Giang.
"""
import asyncio
import os
import subprocess
import wave

import edge_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VO_DIR = os.path.join(ROOT, "assets", "audio", "vo")
os.makedirs(VO_DIR, exist_ok=True)

VOICE = "vi-VN-NamMinhNeural"
LINES = [
    ("vo_1", "Đàng Trong thế kỷ mười tám, con đường thiên lý từ Quảng Bình, Quảng Trị vào Thuận Hóa phải vượt hai cửa tử: rừng rậm Truông Nhà Hồ và đầm phá Tam Giang."),
    ("vo_2", "Trần Bách, cựu lính thủy sư lưu lạc, trở thành Nhị Đương Gia của Hắc Lâm Trại, cùng trinh sát Hai Ngạnh và thủ lĩnh Đặng Hổ — tay thảo khấu nổi tiếng cướp của quan tham chia cho dân."),
    ("vo_3", "Đêm sương mù, đoàn xe chở lúa lăn bánh qua hẻm núi. Trần Bách lao xuống chém vỡ thùng xe... nhưng bên trong không có thóc, mà toàn tinh binh giương nỏ của Quan Nội Tán Nguyễn Khoa Đăng!"),
    ("vo_4", "Rừng đêm bốc cháy! Đặng Hổ ở lại chặn hậu cho Trần Bách và Hai Ngạnh thoát thân, trước khi bị bắt đã ném lại lệnh bài: Về Phá Tam Giang, tìm Bà Tư Sương!"),
    ("vo_5", "Hắc Lâm Trại thành tro. Trần Bách và Hai Ngạnh đột kích trạm gác triều đình, nhặt được một mũi tên sắt khắc dấu thủy triều — dấu tích của thủy tặc Phá Tam Giang."),
    ("vo_6", "Tại tửu quán nổi Bến Đò Ma giữa Phá Tam Giang, Bà Tư Sương đồng ý chỉ chỗ giam Đặng Hổ, đổi lấy việc Trần Bách cướp thuyền thuốc súng của triều đình trong đêm bão."),
    ("vo_7", "Khi mở khoang thuyền, Trần Bách sững sờ thấy mật lệnh mang nét chữ của Đặng Hổ! Thực chất Tư Sương đã bán tin, còn Nguyễn Khoa Đăng tương kế tựu kế đóng cửa Phá Tam Giang, thiêu rụi Bến Đò Ma để hốt trọn hai phe!"),
    ("vo_8", "Giữa cơn bão lớn Sóng Ông, Sóng Bà, Sóng Con, Trần Bách nhảy lên soái hạm, hạ Đội trưởng Hộ vệ và kề đao vào cổ Nguyễn Khoa Đăng. Vị quan thanh liêm mở tập hồ sơ: Đặng Hổ năm xưa từng tàn sát cả đoàn thuyền buôn vô tội để cướp vàng!"),
    ("vo_9", "Giữ cái nghĩa cho một tên đồ tể, hay buông đao giao nộp mật đạo để Hai Ngạnh và anh em được sống như con người? Huyết Lộ Tam Giang — lựa chọn nằm trong tay bạn!"),
]


async def gen_all():
    for name, text in LINES:
        mp3 = os.path.join(VO_DIR, f"{name}.mp3")
        wav = os.path.join(VO_DIR, f"{name}.wav")
        for attempt in range(4):
            try:
                com = edge_tts.Communicate(text, VOICE, rate="+6%", pitch="-3Hz")
                await com.save(mp3)
                break
            except Exception as e:
                if attempt == 3:
                    raise
                await asyncio.sleep(1.5)
        subprocess.run(["ffmpeg", "-y", "-i", mp3, "-ar", "44100", "-ac", "2", wav], capture_output=True)
        os.remove(mp3)
        with wave.open(wav, "rb") as w:
            dur = w.getnframes() / w.getframerate()
        print(f"{name}: {dur:.2f}s")
        await asyncio.sleep(0.4)


if __name__ == "__main__":
    asyncio.run(gen_all())
