# Tam Giang Hùng Phong

**Game võ thuật 2D điều khiển bằng cử chỉ tay qua webcam**

Bài tập lớn môn Thị giác máy tính, Trường Đại học Đại Nam. Tác giả **Quách Xuân Thành · CNTT 18-01**.

![Võ khố và màn hình chọn chế độ trong game Tam Giang Hùng Phong](docs/github/vo-kho.jpg)

**[Cách chạy](#cách-chạy)** · **[Cách chơi](#cách-chơi)** · **[Các chế độ](#các-chế-độ)** · **[Tài liệu kỹ thuật](docs/KY_THUAT.md)**

## Câu chuyện

Trần Bách, môn sinh An Nghĩa Đường, được thầy Đặng Hổ giao lấy lại chuyến lương ở đèo Thiên Lý. Từ cuộc chặn xe ở chợ, Bách cùng các huynh đệ phá trại cứu người, quay về giữ võ đường và bảo vệ chuyến đò cuối ở phá Tam Giang. Câu chuyện hư cấu, lấy cảm hứng từ bối cảnh Việt Nam đầu thế kỷ XVIII.

| Màn | Việc người chơi cần làm |
| --- | --- |
| 1 · Đèo Thiên Lý | Theo đoàn xe, đánh bại lính hộ tống và lấy lại chuyến lương. |
| 2 · Chợ ven phá | Giữ khoảng cách với xe tù, chém dây và mở lối cho dân chài xuống đò. |
| 3 · Trại quân | Qua vòng canh, mở nhà giam và hộ tống huynh đệ rút ra. |
| 4 · An Nghĩa Đường | Chặn các đợt lính và quay về khi thầy Đặng Hổ bị vây. |
| 5 · Bến Tam Giang | Giữ cầu ván cho đủ ba chuyến đò rời bến. |

## Các chế độ

| Chế độ | Nội dung |
| --- | --- |
| **Cốt truyện** | Chiến dịch năm màn có võ khố, phần thưởng và lưu tiến độ. |
| **Tập luyện** | Thử các chiêu kiếm, quyền và cước trong sân võ đường. Mở cẩm nang bằng `F1`. |
| **Đấu 1v1** | Hai người, hai phe. Webcam chia làm vùng P1 và P2. |
| **Đấu 2v2** | Mỗi phe có một người chơi và một đồng đội do game điều khiển. |

<table>
  <tr>
    <td><img src="docs/github/tap-luyen.jpg" alt="Sân tập An Nghĩa Đường" width="420"><br><strong>Tập luyện</strong></td>
    <td><img src="docs/github/doi-khang.jpg" alt="Đấu trường đối kháng Tam Giang Hùng Phong" width="420"><br><strong>Đấu đối kháng</strong></td>
  </tr>
</table>

## Cách chạy

Bản phát triển và kiểm tra dùng **Windows 10/11, Python 3.11 x64**. Chế độ Cốt truyện cần webcam. Tập luyện và Đối kháng có phím dự phòng để kiểm thử.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\play.bat --windowed
```

`play.bat` ưu tiên môi trường `.venv` của dự án. Máy đã cài dự án theo cấu trúc ban đầu vẫn có thể dùng `.venv` trong thư mục `mediapipe-hand` bên cạnh. Có thể mở thư mục trong VS Code và chạy ba dòng trên trong Terminal.

Khi vào game, chọn **Cốt truyện**, chọn trang bị trong Võ khố rồi đưa một ngón vào giữa khung để xác nhận. Nếu đang kiểm thử sân tập, có thể chọn mục **Tập luyện** từ menu.

> Giữ nguyên cấu trúc `assets/` và `models/hand_landmarker.task` khi sao chép bản chạy. Đây là tài nguyên đồ họa, âm thanh và mô hình theo dõi bàn tay, tách khỏi mã xử lý game.

## Cách chơi

| Cử chỉ | Tác dụng cơ bản |
| --- | --- |
| Một ngón hướng trái hoặc phải | Di chuyển. |
| Một ngón ở giữa khung | Xác nhận hoặc tương tác khi có chỉ dẫn. |
| Hai ngón / ba ngón | Đòn nhẹ / đòn mạnh. |
| Xòe tay / vung tay | Đỡ / né và nối chiêu tùy trạng thái. |
| Nắm tay ở giữa khung | Đổi giữa binh khí và quyền pháp khi game cho phép. |

Ở chế độ hai tay, tay trái ưu tiên di chuyển và đỡ, tay phải ra chiêu. Mở **F1** trong chiến dịch hoặc sân tập để xem các tổ hợp cử chỉ và chiêu đã mở.

## Cấu trúc và minh chứng

| Thư mục | Vai trò |
| --- | --- |
| [`game/`](game/) | Chiến dịch, tủ đồ, sân tập, đối kháng, hoạt ảnh và giao diện. |
| [`perception/`](perception/) | Theo dõi điểm bàn tay, lọc nhiễu và nhận diện cử chỉ. |
| [`ai/`](ai/) | Mã thử nghiệm DTW và LSTM. |
| [`tools/`](tools/) | Công cụ thu mẫu, huấn luyện, kiểm thử và tạo demo. |

Game mặc định dùng bộ luật nhận diện cử chỉ. MediaPipe trả 21 điểm mỗi bàn tay, bộ lọc One Euro làm mượt dữ liệu và Pygame nhận lệnh để cập nhật hành động. Bot trong đoạn demo là bộ điều khiển nhân vật của game. [Tài liệu kỹ thuật](docs/KY_THUAT.md) giải thích cách nhận cử chỉ, xử lý đòn đánh, chuyển màn và trạng thái thử nghiệm DTW/LSTM.
