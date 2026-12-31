# skp2cad

Dựng bản vẽ 2D (DXF R12 + PDF xem trước) từ mô hình SketchUp: tổng mặt bằng, mặt bằng, mái, mặt đứng, mặt cắt.

## Quy trình
1. Mở file `.skp` bằng SketchUp connector trong Claude, chạy `extract_sketchup.py`, lưu kết quả thành `faces.json`.
2. Chép `config.example.json` thành `config.json`, sửa lưới trục, cao độ, vị trí cắt, khung nhìn (`window`) theo công trình. Số trong file mẫu là số giả.
3. Muốn dùng khung tên của mình: đặt `titleblock.dwf` là đường dẫn tới một tờ DWF mẫu. Để `null` thì chỉ vẽ khung chữ nhật.
4. `pip install -r requirements.txt` rồi `python build.py config.json`.

## Cấu hình
- `layer_map`: tag trong SketchUp → layer CAD (không có trong bảng thì vào `A-DETL`).
- `cuts`: `[trục, giá trị mm, chiều]`, giữ phần có `chiều*(toạ độ - giá trị) <= 0`.
- `section`: `[trục, giá trị mm]`, mặt phẳng lấy nét cắt. Trục: 0=X, 1=Y, 2=Z.
- `titleblock.column_from`: vị trí bắt đầu cột khung tên, tính theo tỷ lệ bề rộng tờ.
- Khung tên xuất ra chỉ có đường kẻ ô và tên mục, không điền thông tin.

## Giới hạn
- Chưa có nội thất bổ sung, tên/diện tích phòng, ký hiệu cửa, hatch, ghi chú vật liệu.
- Dim là nét và chữ rời, chỉ theo lưới trục.
- Đã thử với một mô hình (nhập từ DWG của Revit) và một kiểu khung tên. Mô hình hoặc mẫu khác có thể cần chỉnh.
- Bộ đọc DWF chỉ hỗ trợ các lệnh W2D đã gặp; gặp lệnh lạ sẽ dừng và báo lỗi.
- DXF chưa được kiểm tra trong AutoCAD.

Không đưa file dự án (`.skp`, `.dwf`, bản vẽ) lên repo.
