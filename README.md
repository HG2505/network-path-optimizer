# Network Path Optimizer

Ứng dụng lý thuyết đồ thị và thuật toán Dijkstra trong tối ưu hóa đường đi của mạng máy tính.

Ứng dụng web Streamlit mô phỏng một mạng router dưới dạng đồ thị có trọng số `G = (V, E, w)`. Ứng dụng cho phép tìm đường đi có tổng trọng số nhỏ nhất bằng thuật toán Dijkstra do nhóm tự cài đặt (`heapq`), và mô phỏng việc ngắt một kết nối rồi tính lại tuyến đường.

> Đây là công cụ mô phỏng thuật toán, không phải hệ thống định tuyến thực. Trọng số trong dữ liệu mẫu là số minh họa, không phải độ trễ đo thật.

## Yêu cầu

- Python 3.10 trở lên
- Thư viện trong `requirements.txt`: `streamlit`, `plotly`, `networkx` (chỉ dùng trong test để đối chiếu kết quả, không dùng để tìm đường trong ứng dụng), `pytest`

## Cài đặt và chạy

Mọi lệnh đều chạy **từ thư mục gốc của repository**.

```bash
git clone https://github.com/HG2505/network-path-optimizer.git
cd network-path-optimizer
```

Tạo môi trường ảo và cài thư viện:

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Chạy ứng dụng:

```bash
streamlit run app.py
```

Trình duyệt sẽ tự mở trang `http://localhost:8501`.

## Chạy kiểm thử

```bash
pytest tests -v
```

hoặc, nếu không có pytest:

```bash
python -m unittest discover -s tests -v
```

| File | Nội dung |
| --- | --- |
| `tests/test_dijkstra.py` | Unit test thuật toán Dijkstra |
| `tests/test_integration.py` | Test tích hợp JSON mẫu + `graph_manager` + `dijkstra` + hình vẽ, đối chiếu với NetworkX |

## Cấu trúc repository

```text
network-path-optimizer/
├── app.py                              # Giao diện Streamlit
├── algorithms/dijkstra.py              # Thuật toán Dijkstra tự cài đặt
├── core/graph_manager.py               # Kiểm tra dữ liệu, danh sách kề
├── components/network_visualization.py # Vẽ sơ đồ mạng bằng Plotly
├── data/sample_network.json            # Mạng mẫu 6 router A–F
├── tests/test_dijkstra.py              # Unit test Dijkstra
├── tests/test_integration.py           # Test tích hợp
├── docs/                               # Báo cáo, slide
├── requirements.txt
└── README.md
```

## Định dạng dữ liệu mạng (JSON)

```json
{
  "directed": false,
  "nodes": [{"id": "A", "label": "Router A"}],
  "edges": [{"source": "A", "target": "B", "weight": 4, "enabled": true}]
}
```

- `id` của node là chuỗi không rỗng và không được trùng nhau.
- `weight` là số hữu hạn, không âm.
- `enabled` mặc định là `true` nếu không ghi. Cạnh có `enabled: false` không được đưa vào tính đường đi.
- `directed: false` nghĩa là mỗi cạnh đi được cả hai chiều.

## Mạng mẫu và kết quả mong đợi

Mạng vô hướng gồm 6 router A–F với 7 kết nối:

| Cạnh | A–B | A–C | C–B | B–D | C–D | D–E | E–F |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Trọng số | 4 | 2 | 1 | 5 | 8 | 2 | 3 |

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TC01 | A → F | A-C-B-D-E-F, tổng 13 |
| TC02 | A → B | A-C-B, tổng 3 |
| TC03 | Ngắt C–B, A → F | A-B-D-E-F, tổng **14** (\*) |
| TC04 | Hai node không liên thông | `path = None`, `distance = None` |
| TC05 | Nguồn trùng đích | `path = [nguồn]`, `distance = 0` |
| TC06 | Trọng số âm / NaN / Inf | Bị từ chối (`ValueError`) |
| TC07 | Nhiều đường cùng tổng nhỏ nhất | Trả về một đường tối ưu hợp lệ |

(\*) Master Spec v1.0 ghi kỳ vọng TC03 là A-C-D-E-F, tổng 15. Kỳ vọng này bị tính sai: tuyến A-B-D-E-F chỉ tốn 4 + 5 + 2 + 3 = 14. Nhóm chọn giữ nguyên trọng số và sửa kỳ vọng TC03 thành 14.
