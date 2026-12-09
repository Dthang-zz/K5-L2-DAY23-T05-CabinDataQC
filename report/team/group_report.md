# Hồ sơ gói dữ liệu cabin GĐ2 — Ô 4: QC tự động (lô CAB-B01)

Người lập: Tạ Đức Thắng (2A202603163 · Nhóm T05)   Ngày: 2026-12-09   Guideline: Day21-DMS Gán nhãn và kiểm tra · Day22-OMS và kiểm tra

## 1. Máy quét gì
Tổng cộng script `src/kiem_cabin.py` sinh **74 cờ** trên lô `lo/CAB-B01` (gồm 53 cờ bắt buộc và 21 cờ tùy chọn nâng cao):

| Phần | Số mục quét | Số cờ | Cờ mức cao |
|---|---|---:|---:|
| Hồ sơ (manifest, phiếu, chia tập, ma trận) | 354 dòng manifest (`300` real, `54` synth), `56` phiếu, `110` người, `15` ô ma trận | 29 | 26 |
| DMS (frame, sự kiện, Bài 3, kịch bản) | 8 clip / 2.880 frame (`11` sự kiện, `143.695` dòng điểm mặt) | 22 | 16 |
| OMS (Bài 1, 2, 4) | 40 ảnh / 264 nhãn COCO (`97` person, `10` child_seat, `7` item, `150` seatbelt) + `1.632` dòng pose | 23 | 12 |

*(Chi tiết phân bổ mức: Hồ sơ có `26 cao, 3 tb`; DMS có `16 cao, 5 tb, 1 thap`; OMS có `12 cao, 5 tb, 6 thap`.)*

## 2. Người xem gì
- **Đã mở ảnh/video & đối chiếu bảng:** **32 cờ** được lập vào `ket-qua/issue_list.csv` (`I-001` đến `I-032`), trong đó:
  - **100% cờ OMS mức `cao` (12/12 cờ)** + 3 cờ OMS tùy chọn (`I-010`..`I-024`, đều đã mở ảnh bằng `src/xem.py oms`). Ngoài ra đã mở thêm 3 ảnh cờ `ghe_tre_khong_tre` mức thấp còn lại (`18`, `37`, `39` -> đều là ghế trống hợp lệ).
  - **9 cờ DMS** đại diện đủ checker cơ bản, TODO-3, TODO-4, TODO-5 và quy tắc nâng cao (`I-001`..`I-009`, đã mở frame và biểu đồ EAR/MAR bằng `src/xem.py dms` và `src/xem.py ear`).
  - **8 nhóm/dòng cờ Hồ sơ** đại diện toàn bộ các lỗi thiếu phiếu, phiếu đã rút, phiếu không hợp lệ, sai người, rò rỉ tập, synthetic trong test, thiếu ô ma trận và lộ danh tính (`I-025`..`I-032`, đã kiểm tra trực tiếp trên `manifest.csv`, `phieu_dong_y.csv`, `chia_tap.csv`, `nguoi_tham_gia.csv`).
- **Trong số đã mở vào `issue_list.csv` (32 cờ):** **30 lỗi thật**, **2 hợp lệ** (`I-007`: `cab_1006` ngẩng đầu nhìn trần theo kịch bản `DMS-06` camera táp-lô; `I-024`: `oms_10` ghế trẻ em trống thật) → precision ước lượng trên tập issue = **93,8%** (**30/32**; nếu tính cả 3 ảnh ghế trống `18, 37, 39` đã mở thêm là **30/35 = 85,7%**; riêng 28 ca cờ bắt buộc đã kiểm đều đạt **100%**).
- **Mẫu kiểm tay ngoài cờ (ảnh/clip KHÔNG bị cờ):** đã mở kiểm tra ngẫu nhiên **8 ảnh OMS ngoài cờ** (`1, 5, 7, 11, 20, 24, 27, 40` — bao gồm các ca ngoại lệ hợp lệ như người lớn bế trẻ ở ảnh `7` và khoanh tay ở ảnh `24`) và đối chiếu dòng bẫy `cab_2019.mp4` (`GPS tắt khi thu` — hợp lệ), thấy **0 lỗi lọt** trong 8 ảnh OMS đã xem → ước lượng tỷ lệ lỗi lọt trên các quy tắc đã quét rất thấp (`~0%` trên mẫu kiểm, tuy nhiên vẫn còn khả năng lọt lỗi định tính ở các phần chưa rà hết toàn bộ 40 ảnh và 2.880 frame).

## 3. Rủi ro đã biết (nói thật phần còn lọt)
- **Loại lỗi script không thấy được:**
  - Độ chặt/lỏng của `bbox` (hộp mặt DMS, hộp `person`, `child_seat`, `item` trong OMS) hoặc chất lượng vẽ biên mặt nạ dây an toàn bị thiếu/lệch nhẹ nhưng không đè lên cổ tay.
  - Sai nhãn phân biệt hướng nhìn `gaze` (`road` / `mirror` / `cluster` / `side`) hoặc hướng đầu `head` khi không vượt ngưỡng hình học.
  - Lỗi thiếu cả nhãn frame lẫn dòng `events.csv` cho một hành vi thực tế trong video nếu không đi kèm tín hiệu EAR/MAR rõ rệt (ví dụ nhìn điện thoại không đánh dấu `gaze=phone`).
  - Lỗi định tính chưa quét hết trên 32/40 ảnh OMS chưa mở ở các ảnh không có cờ, hoặc các frame trung gian không có cờ trong 8 clip DMS.
- **Quy tắc còn báo nhầm / báo trùng:**
  - `ghe_tre_khong_tre` (mức `thap`): báo cả ghế trẻ em trống hợp lệ (`5/6` ảnh có cờ này ở `CAB-B01` là ghế trống thật ở ảnh `10, 18, 37, 39` và chỉ `1` ca thiếu nhãn trẻ thật ở ảnh `36` `I-023`, cộng `1` ca gán lệch ghế `I-022`). Cách xử lý: giữ mức `thap` để con người rà nhanh thay vì tăng mức hoặc xóa quy tắc.
  - `thieu_mat_na` (mức `cao`): ngoài ca thiếu mặt nạ thật ở ảnh `17` (`I-013`), còn bắn thêm cờ ở ảnh `33` (`I-020`: đoán `belt=fastened` khi bị che ngực) và ảnh `38` (`I-021`: gán nhầm `seat=S4` thay vì `S3`). Cách xử lý: kết hợp đối chiếu thêm với cờ `belt_khong_can_cu` và `seat_theo_hong` để sửa đúng nguyên nhân gốc.
  - `lech_kich_ban`: báo trùng lên các clip vốn đã có lỗi `su_kien_qua_ngan` (`cab_1005`) hoặc `chong_lan` (`cab_1007`).

## 4. Quyết định lô: Release / Hold / Rework
- **Quyết định:** **Hold (tạm giữ lô để Rework toàn diện trước khi bàn giao)**.
- **Lý do (dẫn mã issue):**
  1. **Vi phạm đồng ý & lộ danh tính (bắt buộc chặn Release):** Có **5 clip của `P021` đã rút đồng ý** nhưng vẫn nằm trong manifest (`I-026`), **2 clip thật thiếu phiếu** (`I-025`), **1 clip gắn sai mã phiếu** (`I-028`), **9 clip có phiếu không hợp lệ** (`C045` nhân viên tick thay và `C026` thiếu tick `rut_lai`, `I-027`), cùng **5 dòng lộ tên thật / tọa độ / biển số xe** (`I-032`).
  2. **Lỗi chia tập & thiếu dữ liệu đầu vào:** `3` ảnh synthetic lọt vào tập `test` (`I-029`), rò rỉ người `P002` giữa `train` và `test` (`I-030`), và **3 ô ma trận phủ chưa đạt mục tiêu 10 clip/ô**, đặc biệt ô `khau_trang × nang_gat` đang bằng `0/10` (`I-031`).
  3. **Lỗi nhãn DMS & OMS mức cao:** **12 lỗi OMS mức cao** (gồm trẻ ở ghế lái `I-011`, trùng ghế/lệch ghế `I-010`, `I-021`, `I-022`, thiếu thuộc tính `I-012`, thiếu mặt nạ/trùng mặt nạ/phủ tay `I-013..I-015`, thiếu pose/đảo pose/lỗi `scope`/`occ+out` `I-016..I-019`, đoán dây khi che ngực `I-020`), **1 ca thiếu hẳn box trẻ trong ghế trẻ em** (`I-023`), và **8 lỗi thật ở DMS** (đặt lệch/thiếu/chồng/quá ngắn sự kiện `I-001`, `I-002`, `I-005`; sai nhãn mắt/môi `I-004`, `I-009`; lỗi landmark Bài 3 lóa kính/đảo L-R/điểm ngoài hộp `I-003`, `I-006`, `I-008`).
- **Việc phải xong trước khi gửi khách:**
  1. **Xử lý pháp lý & danh tính (ưu tiên cao nhất):** Xóa vĩnh viễn 5 clip + nhãn của `P021` (`I-026`) và ghi log báo team model; tạm giữ `cab_2033`, `cab_2275` (`I-025`) và các clip của `P026`, `P045` (`I-027`) chờ bổ sung/ký lại phiếu hợp lệ; sửa mã phiếu `C002` cho `cab_2094` (`I-028`); ẩn danh tên file và xóa tọa độ/biển số ở `I-032`.
  2. **Chuẩn hóa chia tập & thu bổ sung:** Chuyển `syn_0001..0003.png` khỏi `test` (`I-029`), gom toàn bộ clip của `P002` về cùng một tập (`I-030`), và thu bổ sung đủ clip thật cho 3 ô ma trận thiếu (`I-031`).
  3. **Sửa nhãn & Re-QC DMS/OMS:** Sửa toàn bộ nhãn frame, bảng `events.csv` và điểm Bài 3 (`I-001..I-006`, `I-008`, `I-009`, cùng `cab_1003` `230-277`, `cab_1004` `300-304`, `cab_1005` `200-209`, `cab_1006` `20-80` & `220-230`, `cab_1007` `156-194`); sửa toàn bộ lỗi OMS (`I-010..I-023`); sau đó chạy lại `src/kiem_cabin.py` xác nhận sạch lỗi bắt buộc trước khi Re-review để **Release**.
