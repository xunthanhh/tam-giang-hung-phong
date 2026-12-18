# Kỹ thuật của Tam Giang Hùng Phong

## Nhận diện cử chỉ

```mermaid
flowchart LR
    A[Webcam OpenCV] --> B[MediaPipe Hand Landmarker]
    B --> C[21 điểm mỗi bàn tay]
    C --> D[Chuẩn hóa và lọc One Euro]
    D --> E[Nhận diện theo luật]
    E --> F[Lệnh điều khiển trong Pygame]
```

`game/dual_cam.py` đọc webcam và lấy trạng thái tay. `perception/hand_tracker.py` chuẩn hóa tọa độ, theo dõi 21 điểm mỗi tay và giảm rung. `perception/gesture_classifier.py` phân loại theo hình dạng bàn tay và động tác. Cử chỉ giữ ở giữa khung được xác nhận trước khi dùng cho thao tác như chọn đồ hoặc sang cảnh. Hai chế độ đấu chia ảnh webcam thành hai vùng để lấy lệnh của P1 và P2.

## Vòng lặp game

`game/play_campaign.py` nhận lệnh và chuyển vào chiến dịch, sân tập hoặc đối kháng. Trạng thái game xử lý di chuyển, đòn đánh và điều kiện nhiệm vụ theo thời gian. Lớp dựng cảnh đọc trạng thái để vẽ nhân vật, bản đồ và HUD, gồm thanh máu, thể lực, cẩm nang và vùng webcam.

- **Chiến dịch** dùng `game/campaign.py` và các mô-đun nhiệm vụ. Điều kiện sang đoạn sau có thể là lấy được rương, đưa người đến điểm an toàn, giữ được thầy hoặc bảo vệ đủ số thuyền.
- **Đánh cận chiến** tách đòn ra thành chuẩn bị, chạm và thu đòn. Khi đến nhịp chạm, game kiểm tra hướng, tầm và trạng thái của đối thủ rồi cập nhật máu, âm thanh và hiệu ứng.
- **Hoạt ảnh** dùng các khung sprite khác nhau cho đi, chạy, ra đòn, né và bị đánh. Khung hình được đặt gần đúng vị trí chân để chuyển động bám sàn.
- **Đối kháng** dùng `game/versus_arena.py`. Trong 2v2, mỗi phe có một nhân vật người chơi và một đồng đội AI chọn đối thủ gần rồi di chuyển, đánh hoặc đỡ.
- **Lưu tiến độ** do `game/campaign_save.py` xử lý. Tệp lưu cục bộ nằm trong `save/`.

## Rule, DTW và LSTM

| Thành phần | Trạng thái |
| --- | --- |
| Rule | Đường điều khiển mặc định của game. |
| DTW + kNN | Mã đối chiếu chuỗi đặc trưng dùng để thử nghiệm và so sánh. |
| LSTM | Kiến trúc và công cụ huấn luyện đã có. Lệnh `--lstm` cần trọng số tại `models/lstm_actions.pt`. |

Chưa có kết quả đánh giá DTW/LSTM trên tập kiểm thử độc lập từ người thật trong bản báo cáo này. Dữ liệu giả lập từng dùng để chạy thử quy trình, không dùng làm số liệu đánh giá. Khi thu dữ liệu thật, tách tập huấn luyện và kiểm thử theo **người thực hiện cử chỉ**.

Nếu cần thử hướng nghiên cứu, cài PyTorch CPU theo hướng dẫn của PyTorch, sau đó dùng cùng môi trường Python của game:

```powershell
.\.venv\Scripts\python.exe tools\record_dataset.py
.\.venv\Scripts\python.exe tools\train_ai.py
.\.venv\Scripts\python.exe tools\live_test.py
```

## Kiểm tra

```powershell
.\.venv\Scripts\python.exe -m tools.verify_gesture_interactions
.\.venv\Scripts\python.exe -m tools.verify_combat_links
.\.venv\Scripts\python.exe -m tools.verify_siege
.\.venv\Scripts\python.exe -m tools.verify_defense
```

Ở video nộp, đoạn tự chơi có webcam được tách rõ với đoạn bot chạy lại màn giữ An Nghĩa Đường. Ảnh trong README lấy từ bản game chạy kiểm thử với camera tắt.
