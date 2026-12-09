# Nhờ trợ lý AI viết một quy tắc kiểm — mẫu 4 phần (Day 23 · chặng 4)

Quy tắc chọn viết: **Đối chiếu EAR theo từng clip (`ear_vs_nhan` — TODO-4, DMS × Bài 3)**.

## 1. Prompt đủ bốn phần đã dùng

1. **Dữ liệu vào**:
   - `dms/frames.csv`: cột `clip`, `frame`, `eye` (`open`, `half`, `closed`, `occluded`), tốc độ 30 fps.
   - `dms/face_points.csv`: cột `clip`, `frame`, `point_id` (`0`–`49`), `x`, `y`, `occluded` (`0`/`1`), `outside` (`0`/`1`).
   - Sử dụng hàm `ear_mat(diem, mat)` có sẵn từ `src/cabin_chuan.py` và `gop_frame`/`runs` để gộp các frame liên tiếp (đoạn `start-end` tính cả hai đầu).
2. **Quy tắc (từ guideline Day 21 & Bài 3)**:
   - Tính EAR riêng cho `mattrai` (điểm `14–21`: khoé `14, 18`; hai cặp đứng `(15, 21)`, `(17, 19)`) và `matphai` (điểm `22–29`: khoé `22, 26`; hai cặp đứng `(23, 29)`, `(25, 27)`), chỉ dùng các điểm có tọa độ và `outside == "0"`.
   - Mức "mắt mở" của mỗi clip là **trung vị EAR trên các frame có `eye == "open"` của chính clip đó** (tính riêng cho `mattrai` và `matphai`), không dùng ngưỡng cứng chung 0.2 cho mọi người.
   - Cờ các đoạn liên tiếp dài **≥ 5 frame** có `eye == "open"` nhưng ít nhất một mắt có `EAR < 45%` mức mắt mở của clip đó.
3. **Kết quả ra**:
   - Gọi `flag("dms", clip, f"{s}-{e}", "ear_vs_nhan", "cao", "DMS × Bài 3", chi_tiet)` để xuất ra `ket-qua/report_CAB-B01.csv` với đủ cột `phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet`.
4. **Ràng buộc**:
   - Chỉ dùng thư viện chuẩn (`statistics`, `math`, `csv`) và hàm trong `cabin_chuan.py`; hàm ngắn gọn, rõ ràng; không đọc ảnh hay video.
   - Không dán ảnh mặt hay video vào trợ lý AI — chỉ cung cấp schema cột và các dòng tọa độ giả lập.

---

## 2. Kết quả thử trên 5 ca SAI cố ý và 5 ca ĐÚNG

Đã chạy thử trực tiếp hàm `todo4_dms_ear` trong `src/kiem_cabin.py` trên bộ dữ liệu kiểm thử tổng hợp (30 frame/clip):

### Bộ 5 ca SAI cố ý (kỳ vọng: 5 cờ)
1. `sai_1_nham_ca_2_mat`: frame `10–15` gắn `eye=open` nhưng cả 2 mắt `EAR = 0.05` (mức mở `0.30`) → **Ra cờ `10-15`**.
2. `sai_2_loa_mat_trai`: frame `5–12` gắn `eye=open`, mắt phải `0.30`, riêng mắt trái tụt xuống `0.04` (giả lập lóa kính) → **Ra cờ `5-12`**.
3. `sai_3_loa_mat_phai`: frame `8–14` gắn `eye=open`, mắt trái `0.30`, riêng mắt phải tụt xuống `0.04` → **Ra cờ `8-14`**.
4. `sai_4_deo_kinh_nham`: người đeo kính có mức mở thấp (`0.21`), đoạn `10–16` gắn `eye=open` nhưng `EAR = 0.06` (`< 0.45 * 0.21 = 0.0945`) → **Ra cờ `10-16`**.
5. `sai_5_dung_nguong_5f`: đoạn đúng biên `5` frame (`20–24`) có `eye=open` và `EAR = 0.12` (`< 0.45 * 0.30 = 0.135`) → **Ra cờ `20-24`**.

→ **Kết quả bộ SAI:** **5/5 cờ** (`ear_vs_nhan`, đúng từng đoạn frame).

### Bộ 5 ca ĐÚNG hợp lệ (kỳ vọng: 0 cờ)
1. `dung_1_deo_kinh_mo`: người đeo kính mở mắt bình thường suốt clip với `EAR = 0.21` ổn định → **0 cờ**.
2. `dung_2_chop_mat_4f`: chớp mắt ngắn `4` frame (`10–13`, `< 5` frame) có `EAR = 0.05` dù nhãn `open` → **0 cờ**.
3. `dung_3_nhan_closed`: đoạn `10–20` có `EAR = 0.05` nhưng đã gắn nhãn đúng `eye=closed` → **0 cờ**.
4. `dung_4_nheo_50pct`: đoạn `10–16` có `eye=open` và `EAR = 0.15` (`= 50%` mức mở `0.30`, lớn hơn ngưỡng `45%`) → **0 cờ**.
5. `dung_5_outside_1`: đoạn `10–16` mắt trái bị `outside=1` (`x=""`), mắt phải bình thường `0.30` → **0 cờ**.

→ **Kết quả bộ ĐÚNG:** **0/5 cờ**.

---

## 3. Chỗ đã chỉnh sửa từ code gợi ý của AI

* **Không dùng ngưỡng cố định `0.2`:** Code mẫu phổ biến hay viết `ear < 0.2`, dễ báo nhầm người đeo kính (`cab_9002` lô luyện có trung vị ~`0.216`, `cab_1003` lô chấm có trung vị ~`0.210`). Đã sửa thành `0.45 * median(open_ear)` tính riêng cho từng clip và từng mắt.
* **Lọc `outside == "0"` và `x != ""` trước khi tính EAR:** Tránh lỗi `ValueError` khi ép `float` trên điểm ngoài khung hình (`x=""`) và tránh tính sai trung vị khi thiếu điểm mắt.
* **Xét riêng từng mắt (`or` thay vì trung bình 2 mắt):** Nếu dùng trung bình 2 mắt thì trường hợp chỉ một mắt bị lóa kính (`cab_1003` mắt trái `~0.04`, mắt phải `~0.22`) có thể bị kéo trung bình lên gần ngưỡng và bị bỏ lọt.
* **Kiểm tra trên lô luyện & lô chấm:** Trên `luyen/CAB-L01` bắt đúng `cab_9004` (`142-159`) với 0 cờ nhầm ở `cab_9002`; trên `lo/CAB-B01` bắt đúng 2 ca (`cab_1003` `154-171` do lóa kính và `cab_1004` `92-109` do sai nhãn mắt).
