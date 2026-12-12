# Báo cáo cá nhân · Day26 Release gate — HoangMinhHuy-2A202603495

> Mọi nhận định bên dưới đều dẫn trực tiếp từ số liệu thực chạy, `trace_id` thực tế trên Langfuse Cloud, digest, `release_id`, audit log và ảnh bằng chứng trong `submission/evidence/` của MSSV `2A202603495`.

## 1. Thông tin

- Họ tên: Hoàng Minh Huy
- MSSV (trùng `student.yaml`): `2A202603495`
- Email: `minhhuy108205@gmail.com`
- Link repository: https://github.com/hmhuyyy/K5-Track2-DAY26-HoangMinhHuy-2A202603495-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-9624b5c533` (`main`, n=20); `ds-d557f2a725` (`peak`, n=20)
- Hệ điều hành / Python: Windows / Python 3.12.9 (`.venv`: `langfuse 4.18.0`, `google-adk 2.16.1`, `openinference-instrumentation-google-adk 1.1.12`, `pytest 9.2.0`)

## 2. CP1 — Trace agent ADK

Đã hoàn thành toàn bộ TODO 2–7 trong `src/part1_adk_tracing.py` và chạy thành công 4 ví dụ lên Langfuse Cloud (lọc theo `user_id = 2A202603495`):

- **Trace Example 1** (span tool `say_hello`, session `demo-session`, output `Hello Langfuse 👋`):
  - `trace_id`: `8ea9ef4cc43ecaeddf00bcd6d1650e4b` (spans: `invocation [hello_app]` → `agent_run [hello_agent]` → `call_llm` → `say_hello` → `call_llm`)
  - Ảnh bằng chứng: [cp1-trace-example1.png](../../submission/evidence/cp1-trace-example1.png)
- **Trace Example 2** (`hello-agent-request`, tags `["google-adk", "cookbook"]`, metadata `{"example": "named-trace"}`, session `demo-session-2`, output `Hello Langfuse 👋`):
  - `trace_id`: `19ecfacaae6382e84e549ab2eb952ecd`
  - Ảnh bằng chứng: [cp1-trace-named.png](../../submission/evidence/cp1-trace-named.png)
- **Trace Example 3** (`research-pipeline`, workflow `START -> researcher -> writer` qua session state `{research_notes}`, session `pipeline-session`):
  - `trace_id`: `7193035daf409e858d6d6314eb46b1c7` (spans: `invocation [hello_app]` → `invoke_workflow research_pipeline` → `agent_run [researcher]` → `agent_run [writer]`; `writer` tóm tắt đúng 2 gạch đầu dòng của `researcher` về nền tảng Langfuse; `$0.005`, `1k tokens`)
  - Ảnh bằng chứng: [cp1-trace-pipeline.png](../../submission/evidence/cp1-trace-pipeline.png)
- **Trace Example 4** (`adk-request`, score `user-feedback = 1`, `NUMERIC`, comment `"The answer was helpful."`, session `scored-session`):
  - `trace_id`: `ae1910af110203121d476170cd20f48c`
  - Ảnh bằng chứng: [cp1-trace-score.png](../../submission/evidence/cp1-trace-score.png)
- **Vì sao Example 2 phải dùng `run_async()`:**
  - `propagate_attributes(...)` gắn `trace_name`, `tags` và `metadata` vào **OpenTelemetry Context (`contextvars`)** của coroutine/thread hiện tại.
  - Hàm đồng bộ `runner.run()` của Google ADK (như ở Example 1, trace `8ea9ef4cc43ecaeddf00bcd6d1650e4b`) chạy vòng lặp async trong một thread/event-loop riêng bên trong, khiến `contextvars` từ khối `with propagate_attributes(...)` ở ngoài không được truyền vào các span sinh ra bởi ADK — trace sẽ mang tên mặc định `invocation [hello_app]` và mất tags/metadata.
  - Khi dùng `async for event in runner.run_async(...)` ở Example 2 (trace `19ecfacaae6382e84e549ab2eb952ecd`), agent chạy trực tiếp trong cùng event loop và cùng ngữ cảnh `contextvars`, nên toàn bộ span kế thừa đúng `trace_name = "hello-agent-request"`, 2 tags và metadata `example = named-trace`.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (`release/bundles/v1.yaml`, đăng ký thành `v1` trong `release/registry.json`, mirror `langfuse_version = 1` trên Langfuse Prompt Management).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools`. Đây là 4 thành phần quyết định trực tiếp hành vi, độ chính xác, độ trễ và chi phí của trợ lý AI. Đổi bất kỳ giá trị nào (như `temperature`, `max_tokens`, nội dung `prompt`, schema `tools`) đều đổi hành vi runtime nên phải đổi digest; JSON được chuẩn hóa `sort_keys=True` để kết quả bất biến với thứ tự key (kể cả key lồng bên trong).
  - **Không nằm trong digest:** `name`, `description`, `commit_message` và các metadata mô tả khác vì chúng chỉ phục vụ con người đọc và ghi chú phát hành, không làm đổi output của mô hình.
- **Metric baseline v1** (`submission/reports/eval-v1-417e8368.json`, `run_id = eval-main-dc8a96d6`, `version = v1-417e8368`, dataset `ds-9624b5c533`, `n=20`, `coverage=100.0%`, `traced=true`):
  - `score`: **75.0%** (`category_acc`: **90.0%**, `priority_acc`: **65.0%**, `escalate_acc`: **70.0%**)
  - `json_valid_rate`: **100.0%**
  - `tool_error_rate`: **0.0%**
  - `p95_latency_ms`: **1070.8 ms**
  - `cost_per_item_usd`: **\$0.000064**
- **Field yếu nhất và 3 trace minh họa** (ảnh Langfuse lọc theo `version = v1-417e8368`: [cp2-langfuse-filter-v1.png](../../submission/evidence/cp2-langfuse-filter-v1.png)):
  - Field yếu nhất là **`priority` (`priority_acc = 65.0%`, sai 7/20 ticket: `T002`, `T007`, `T019`, `T021`, `T027`, `T039`, `T053`)**, kế tiếp là **`escalate` (`70.0%`, sai 6/20 ticket)**. Nguyên nhân là `v1.yaml` chỉ ghi `priority là P1, P2 hoặc P3. escalate là true hoặc false` mà không có quy tắc phân loại rõ ràng hay ví dụ.
  - **Trace minh họa 1 — `T002`** (`trace_id = f4bbbdceb704ce57a5f0d3f2c925bc0f`): Ticket `"Đơn LX887507 ghi sai số nhà nên shipper không tìm được, đang bị giữ ở bưu cục Vinh."` Gold là `priority = P2`, nhưng v1 trả về `{"category": "sai_dia_chi", "priority": "P3", "escalate": false, ...}` (đánh giá thấp sự cố sai địa chỉ thành P3).
  - **Trace minh họa 2 — `T027`** (`trace_id = 731ee12bf242f0e88bd1309a9a3d291d`): Ticket `"Làm sao để đổi số điện thoại trên tài khoản LogiX của tôi?"` Gold là `category = khac`, `priority = P3`, nhưng v1 trả về `{"category": "khac", "priority": "P1", "escalate": false, ...}` (gán nhầm P1 khẩn cấp cho câu hỏi tài khoản thông thường).
  - **Trace minh họa 3 — `T053`** (`trace_id = 6fcb4076913cfdb5b9ae38a012dac4f7`): Đơn `LX471649` trễ 8 ngày, gold `priority = P1`, v1 trả về `P2`.
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi chạy `eval --label production` hoặc `release`, hệ thống tính lại `load_bundle(...)` rồi đối chiếu `bundle.digest` với `entry["digest"]` trong `release/registry.json` (`src/run.py`, `src/lab/release.py`). Nếu khác nhau, CLI dừng ngay với lỗi file đã bị sửa sau khi đăng ký vì **version là bất biến**.
  - Điều này đúng vì nó đảm bảo tính tái lập và khả năng rollback chính xác: khi rollback về `v1`, hệ thống chắc chắn khôi phục đúng 100% cấu hình đã kiểm chứng, ngăn sửa lén production mà không có version mới hay audit log.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - Lệnh:
    - `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json` (`n=10`, `score=66.7%`, `traced=true`)
    - `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`
  - Kết quả: **`GATE (gate-v1): INCONCLUSIVE`** (exit code `2`), log lưu tại `submission/evidence/cp3-gate-inconclusive.txt`.
  - Lý do: `candidate: n=10 < min_samples (15)` — không đủ cỡ mẫu tối thiểu theo `release/policy.yaml`.
- **Lần thử với bundle `scratch/`:**
  - Tạo `scratch/v1-temp.yaml` (sao chép `v1.yaml`, đổi `temperature: 0.2 -> 1.2`, digest `sha256:b33975849fe06000`).
  - Lệnh:
    - `python src/run.py eval --bundle scratch/v1-temp.yaml` (`submission/reports/eval-v1-temp-b3397584.json`: `n=20`, `score=58.3%`, `json_valid=95.0%`, `p95=1082 ms`, `cost=$0.000064`, `traced=true`)
    - `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b3397584.json`
  - Kết quả: **`GATE (gate-v1): FAIL`** (exit code `1`), log lưu tại `submission/evidence/cp3-gate-scratch.txt`.
  - Chi tiết 5 check:
    - Đạt (4): `json_valid_rate = 0.9500 >= 0.95`, `tool_error_rate = 0.0000 <= 0.05`, `p95_latency_ratio = 1.0107 <= 1.3`, `cost_ratio = 1.0000 <= 2.0`.
    - Hỏng (1): **`score_drop = 0.1667` không đạt `<= 0.02`** (score tụt 16.67 điểm phần trăm từ 75.0% xuống 58.3% do tăng `temperature` lên 1.2).
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - **FAIL** nghĩa là đã có **đủ bằng chứng** đo lường đáng tin cậy và bằng chứng đó chứng minh candidate vi phạm ít nhất một tiêu chí chất lượng/hiệu năng/chi phí -> cần sửa bundle.
  - **INCONCLUSIVE** nghĩa là **chưa đủ bằng chứng** (thiếu mẫu `n < min_samples`, judge chấm thiếu `judge_coverage < min_judge_coverage`, thiếu metric hoặc baseline latency/cost không hợp lệ) -> chưa thể kết luận candidate tốt hay xấu, cần chạy lại eval hoặc kiểm tra pipeline chấm điểm.
  - Không được coi INCONCLUSIVE là PASS vì "chưa đo đủ nên chưa thấy lỗi" không đồng nghĩa "an toàn lên production"; release gate phải hoạt động theo nguyên tắc **fail-closed** để lỗi của hệ thống eval không mở cửa cho bản lỗi lọt lên production.
- **Vì sao `score_drop` so với baseline:**
  - Nếu chỉ dùng ngưỡng tuyệt đối (ví dụ `score >= 0.70`), khi production đã đạt `93.3%`, một candidate tụt xuống `85.0%` (-8.3 điểm %) vẫn vượt ngưỡng tuyệt đối nhưng thực chất là một regression lớn đối với khách hàng. Kiểm tra `baseline.score - candidate.score <= 0.02` bảo vệ chất lượng hiện tại của production.

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml`** (digest `sha256:adb227133eff26bf`, `langfuse_version = 2`, giữ nguyên `model: logix-mini` và tool schema `lookup_order(order_id)`):
  - Nhắm trực tiếp vào 2 điểm yếu lớn nhất ở CP2 là `priority_acc` (`65.0%`) và `escalate_acc` (`70.0%`):
    1. Bổ sung **quy tắc phân loại rõ ràng cho `P1`, `P2`, `P3`** (theo số ngày giao trễ, giá trị hàng hỏng, khách VIP, đe dọa pháp lý/báo chí, hỏi đáp chung).
    2. Bổ sung **quy tắc điều kiện cho `escalate`** (`true` khi P1, VIP gặp sự cố nghiêm trọng, hoặc khách đe dọa báo chí/luật sư; ngược lại `false`).
    3. Bổ sung **2 ví dụ minh họa đầu vào -> JSON chuẩn** (`Ví dụ:`).
    4. Hạ nhẹ `temperature` từ `0.2` xuống `0.1` để tăng độ ổn định khi xuất JSON có cấu trúc.
- **Metric v1 → v2** (từ `submission/reports/rel-c9c36d62ad-baseline.json` và `submission/reports/rel-c9c36d62ad-candidate.json`, cả hai đều `traced=true`):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:adb227133eff26bf`) | Chênh lệch / Tỉ lệ |
|---|---:|---:|---|
| score | 75.0% (`0.7500`) | **93.3%** (`0.9333`) | **+18.33 điểm %** (`score_drop = -0.1833 <= 0.02`) |
| category / priority / escalate | 90.0% / 65.0% / 70.0% | **95.0% / 90.0% / 95.0%** | +5.0pp / **+25.0pp** / **+25.0pp** |
| json_valid_rate / tool_error_rate | 100.0% / 0.0% | 100.0% / 0.0% | Giữ nguyên tối ưu |
| p95 latency | 1070.8 ms | 1177.6 ms | +106.8 ms (`ratio = 1.0997 <= 1.3`) |
| cost / item | \$0.000064 | \$0.000104 | +\$0.000040 (`ratio = 1.6250 <= 2.0`) |

- **Đánh đổi cost/latency so với giới hạn trong policy:**
  - Prompt chi tiết hơn làm tăng số input token: **p95 latency tăng +10.0%** (`ratio = 1.0997 <= 1.3`) và **cost/item tăng +62.5%** (`ratio = 1.6250 <= 2.0`). Cả hai đều nằm an toàn dưới giới hạn `gate-v1`, đổi lại nâng `priority_acc` từ `65% -> 90%`, `escalate_acc` từ `70% -> 95%` và tổng `score` từ `75.0% -> 93.3%`.
- **Release `paused` và `promoted`:**
  - **`paused`** (`--judge-timeout 0.3`): `release_id = rel-4e7a9821e2` (`2026-12-12T11:10:36+00:00`), `judge_coverage = 70.0% < 90.0%` -> `INCONCLUSIVE`, giữ `production = v1`. Evidence: `submission/reports/rel-4e7a9821e2-{baseline,candidate,gate}.json`.
  - **`promoted`**: `release_id = rel-c9c36d62ad` (`2026-12-12T11:10:42+00:00`), `GATE = PASS` (5/5 checks OK), chuyển `production -> v2` (đồng bộ nhãn `production` sang version 2 trên Langfuse Prompt Management). Evidence: `submission/reports/rel-c9c36d62ad-{baseline,candidate,gate}.json`.
- **Link PR có check `eval-gate` xanh:** https://github.com/hmhuyyy/K5-Track2-DAY26-HoangMinhHuy-2A202603495-LLMOps-AgentOps-Release-Observability/pull/1 (`feat/v2-bundle` → `main`, `eval-gate / gate (pull_request)` xanh sau 6s, đã merge). Ảnh bằng chứng: [cp4-pr-green.png](../../submission/evidence/cp4-pr-green.png).
- **So sánh trace v1 và v2 trên cùng một ticket** (ảnh đối chiếu trực tiếp `v1` vs `v2` trên `T002`: [cp4-trace-v1-vs-v2.png](../../submission/evidence/cp4-trace-v1-vs-v2.png)):
  - **`T002`** (`LX887507`, sai số nhà):
    - v1 (`v1-417e8368`): `trace_id = 9dedc9fb147b5ee313ba28289fb7c21e` -> `priority = "P3"` (sai).
    - v2 (`cand-adb22713`): `trace_id = abbe9842a7ce7abf7b08e608fb6742e1` -> `priority = "P2"` (đúng cả 3 field).
  - **`T027`** (hỏi cách đổi số điện thoại):
    - v1 (`v1-417e8368`): `trace_id = df7ababb84a31b27d984bc68b7b7297f` -> `priority = "P1"` (sai).
    - v2 (`cand-adb22713`): `trace_id = 8c57c3c37bfb5dd1c2b21e87acda7867` -> `priority = "P3"` (đúng cả 3 field).
  - **`T053`** (trễ 8 ngày):
    - v1 (`v1-417e8368`): `trace_id = ae69940161550bd43bb71c8f9d836323` -> `priority = "P2"` (sai).
    - v2 (`cand-adb22713`): `trace_id = 5b4fb45702221dbbe045f02a214de28a` -> `priority = "P1"` (đúng cả 3 field).

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC, từ `release/audit_log.jsonl` và `release/registry.json`):**
  1. `2026-12-12T11:11:32+00:00` — Đồng nghiệp gửi hotfix `release/bundles/v3-hotfix.yaml` (`sha256:e63bd60273f04dab`, `langfuse_version = 3`, commit message: `"Giảm chi phí output token theo yêu cầu tài chính"`). Chạy `release` (`rel-de4f79455b`) -> gate trả **`FAIL`**, hành động **`blocked`**, `production` giữ nguyên `v2`.
  2. `2026-12-12T11:11:39+00:00` — Sales yêu cầu đẩy gấp tối nay -> chạy override `emergency-promotion-v1` kèm ticket `INC-2026-001` (`rel-7d45c895a8`) -> **`override-promoted`**, `production` chuyển sang `v3`.
  3. `2026-12-12T11:11:42+00:00` — Quan sát production (`eval --label production`, `submission/reports/eval-v3-hotfix-e63bd602.json`, `run_id = eval-main-1437e364`, `version = v3-e63bd602`) -> xác nhận regression nghiêm trọng trên Langfuse (20/20 ticket có `json_valid = 0.0`, `score = 0.0%`).
  4. `2026-12-12T11:11:45+00:00` — Thực hiện `rollback --to-version 2 --ticket INC-2026-001` (`rel-56aafe13bc`) -> **`rolled-back`**, `production` quay về `v2` (`sha256:adb227133eff26bf`) ngay lập tức (dời cả nhãn local lẫn Langfuse).
- **Thay đổi trong hotfix (`diff` với v2):**
  - Trường pinned khác nhau duy nhất: `params`
  - `params.max_tokens`: **`256` → `40`** (giữ nguyên `temperature: 0.1`, `model`, `prompt`, `tools`).
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** `params.max_tokens` bị giảm xuống quá thấp (`40` token ≈ 120 ký tự), không đủ chỗ cho một JSON object gồm 4 trường `category`, `priority`, `escalate`, `summary`.
  - **Biểu hiện trong trace Langfuse** (ảnh bằng chứng: [cp5-trace-hotfix-1.png](../../submission/evidence/cp5-trace-hotfix-1.png), [cp5-trace-hotfix-2.png](../../submission/evidence/cp5-trace-hotfix-2.png)):
    - **`T001`** — candidate trace `c864701a32aedcf36662cf39061ed267` (`cand-e63bd602`) & production trace `b075219efe8176306b7d95828d4a6cce` (`v3-e63bd602`): generation bị đánh dấu `WARNING`, `finish_reason = "length"`, score `json_valid = 0.0`, output bị cắt cụt giữa trường `summary`: `{"category": "giao_tre", "priority": "P2", "escalate": false, "summary": "[giao_tre/P2] Tôi chờ đơn LX730226 (bình hoa t`.
    - **`T002`** — candidate trace `8bf190c89a4e017890b161f18291bd7b` (`cand-e63bd602`) & production trace `053d1ee7251a960153a5a9c853dc3960` (`v3-e63bd602`): `finish_reason = "length"`, score `json_valid = 0.0`, output bị cắt cụt: `{"category": "sai_dia_chi", "priority": "P2", "escalate": false, "summary": "[sai_dia_chi/P2] Đơn LX887507 ghi sai số nh`.
    - Toàn bộ **20/20 ticket** đều hỏng JSON nên hệ thống downstream không thể parse bất kỳ trường phân loại nào.
  - **Check gate hỏng (`submission/reports/rel-de4f79455b-gate.json`):**
    - `[X] json_valid_rate = 0.0000` (yêu cầu `>= 0.95`)
    - `[X] score_drop = 0.9333` (yêu cầu `<= 0.02`; score rơi từ `93.3%` xuống `0.0%`)
    - 3 check còn lại đạt (`tool_error_rate = 0.0000`, `p95_latency_ratio = 0.8930`, `cost_ratio = 0.8846` — giảm ~11.5% chi phí nhưng làm hỏng 100% response).
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - Với riêng sự cố `max_tokens = 40` của MSSV `2A202603495`, **CÓ** bị bắt bởi ngưỡng tuyệt đối `json_valid_rate_min >= 0.95` vì `json_valid_rate` tụt thẳng về `0.0000` (và `score = 0.0%` cũng thấp hơn mọi ngưỡng tuyệt đối hợp lý).
  - Tuy nhiên, nếu một hotfix khác chỉ làm giảm chất lượng tinh vi (ví dụ tăng `temperature` lên `1.0` khiến `score` tụt từ `93.3%` xuống `84%` trong khi `json_valid_rate >= 0.95`), policy chỉ có ngưỡng tuyệt đối sẽ **bỏ lọt**, còn check tương đối `score_drop <= 0.02` sẽ chặn được. Vì vậy phải kết hợp cả ngưỡng tuyệt đối và ngưỡng tương đối so với baseline.
- **Override:**
  - `name = "emergency-promotion-v1"`, `reason = "Sales yeu cau phat hanh gap toi nay theo de xuat giam chi phi output token"`, `ticket = "INC-2026-001"`.
  - **Kiểm soát override:** (1) Bắt buộc phê duyệt 2 người (on-call + tech lead/owner); (2) Giới hạn traffic qua **canary 5%** kèm auto-abort thay vì đẩy thẳng 100% production; (3) Gắn TTL buộc phải review/post-mortem sau sự cố; (4) Thiết lập hard-stop không cho override khi lỗi gãy nghiêm trọng (`json_valid_rate < 0.50`).
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2026-001` (`rel-56aafe13bc`).
  - Thời gian thực hiện: **~1 giây** (chỉ dời nhãn `production: 3 -> 2` trong `release/registry.json` và trên Langfuse Prompt Management, ghi 1 dòng audit).
  - **Nhanh hơn rollback code** vì không cần revert commit Git, build lại image, chạy lại CI/CD hay restart pod — version `v2` bất biến đã tồn tại sẵn trong registry.
- **Phòng ngừa:**
  - Bật Branch Protection trên GitHub yêu cầu check `eval-gate` xanh mới cho merge.
  - Bổ sung kiểm tra `truncated_rate` (`finish_reason == "length"`) và giới hạn schema `max_tokens >= 128` trong pre-flight check.
  - Triển khai canary sticky (B1) có auto-abort cho mọi release khẩn cấp.
- **Link PR có check `eval-gate` đỏ (không merge):** https://github.com/hmhuyyy/K5-Track2-DAY26-HoangMinhHuy-2A202603495-LLMOps-AgentOps-Release-Observability/pull/2 (`hotfix/v3-hotfix` → `main`, `eval-gate / gate (pull_request)` đỏ/fail sau 7s, giữ nguyên trạng thái Open không merge). Ảnh bằng chứng: [cp5-pr-red.png](../../submission/evidence/cp5-pr-red.png).

## 7. Bonus

- **B1 — Canary sticky (`src/lab/canary.py`, `tests/test_my_canary.py`):**
  - Đã cài `StickyRouter.assign` và `StickyRouter.abort`, kèm 3 unit test trong `tests/test_my_canary.py`:
    1. `test_existing_session_stays_stable_when_canary_percent_increases`: kiểm tra session có bucket trong `[10, 20)` được gán `stable` ở 5% vẫn giữ nguyên `stable` khi tăng tỉ lệ lên 25% và 50% (test sẽ **FAIL** nếu `assign` bốc thăm lại theo `canary_percent` hiện tại ở mỗi lượt), trong khi session mới cùng dải bucket đi vào `canary`.
    2. `test_abort_routes_new_sessions_to_stable_and_drains_canary_sessions_smoothly`: kiểm tra `abort()` đặt `aborted=True`, `canary_percent=0`, trả về danh sách session canary đã sắp xếp tăng dần, giữ sticky cho session canary đang mở tới khi `end_session()`, và đẩy mọi session mới về `stable`.
    3. `test_abort_blocks_new_canary_even_if_percent_changed_later`: đảm bảo sau khi abort, dù gọi `set_percent(100)` thì session mới vẫn về `stable`.
  - **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** Hash chỉ cố định `bucket(session_id)` (ví dụ `15`), nhưng nếu mỗi lượt hội thoại đều kiểm tra lại `bucket < canary_percent`, thì khi tăng canary `5% -> 25%`, một ticket đang mở ở lượt 1 (`stable` vì `15 >= 5`) sẽ bị đổi đột ngột sang `canary` ở lượt 2 (`15 < 25`), gây đứt gãy trải nghiệm và sai lệch đánh giá. Do đó phải lưu cohort assignment một lần khi mở session và giữ nguyên cho đến khi `end_session()`.
- **B2 — Drift đầu vào (`src/lab/drift.py`, `tests/test_my_drift.py`):**
  - Log `python src/run.py drift` lưu tại `submission/evidence/b2-drift.txt`:
    - `giao_tre`: `50.0% -> 57.5%`; `hang_hong`: `20.0% -> 5.0%`; `sai_dia_chi`: `15.0% -> 17.5%`; `hoan_tien`: `10.0% -> 10.0%`; `khac`: `5.0% -> 10.0%`.
    - **`PSI = 0.2569 -> drift`** (`> 0.2`, mức drift đáng kể).
  - Chạy `eval --label production --dataset peak` (`submission/reports/eval-v2-adb22713.json`, `run_id = eval-peak-9274eabc`, `version = v2-adb22713`, dataset `ds-d557f2a725`, `traced=true`, ví dụ trace `P001 = 1f994d705ee405d27845a9665dd659e0`, `P002 = c87db3a61dd1811c7b4581aec192efa6`):
    - **`score` giảm từ `93.3%` → `91.7%`** (-1.67 điểm %), riêng **`category_acc` giảm từ `95.0%` → `85.0%`** (-10 điểm %); `priority_acc` giữ `90.0%`, `escalate_acc` đạt `100.0%`.
    - **`p95_latency_ms` tăng từ `1177.6 ms` → `1190.7 ms`** (+13.1 ms) và `cost/item` tăng `\$0.000104 → \$0.000105` do tỉ lệ ticket cần gọi tool `lookup_order` (`giao_tre` + `sai_dia_chi`) tăng từ `65%` lên `75%`.
    - Dù bundle `v2` không đổi, input drift vẫn làm thay đổi cả accuracy lẫn latency trên production.
  - **Ngưỡng cảnh báo đề xuất để tránh báo động giả:** Áp dụng cửa sổ trượt với cỡ mẫu tối thiểu (`n >= 200` ticket/24h):
    - `PSI >= 0.10` liên tiếp 2 cửa sổ -> mức **watch** (thông báo Slack, lấy mẫu đánh giá thủ công).
    - `PSI >= 0.20` (hoặc `PSI >= 0.15` kèm tụt `field_accuracy` > 3% hoặc p95 tăng > 10%) -> mức **drift / cảnh báo on-call** và kích hoạt đánh giá lại bộ eval mùa cao điểm.

## 8. Khó khăn và cách xử lý

- **Lưu ý ghi đè tên file report ở CP3:** Lệnh `eval --bundle release/bundles/v1.yaml --limit 10` nếu không truyền `--out` sẽ ghi đè lên `eval-v1-417e8368.json`. Cách xử lý: luôn truyền `--out submission/reports/eval-v1-limit10.json`.
- **Giới hạn RPM free tier Gemini ở CP1:** Khi chạy tuần tự 4 ví dụ (8 LLM calls), free tier có độ trễ retry giữa các ví dụ (~4 phút cho cả script). Cách xử lý: giữ nguyên quá trình retry mặc định của Google ADK/GenAI (không cắt ngang) để cả 4 ví dụ hoàn tất trọn vẹn và ghi đủ trace + score lên Langfuse.
- **Tương thích CI GitHub Actions với test tự viết:** Workflow `.github/workflows/eval-gate.yml` chỉ cài `pyyaml`, `python-dotenv`, `pytest` rồi chạy `pytest -q`. Cách xử lý: viết toàn bộ test trong `tests/test_my_*.py` chỉ phụ thuộc thư viện lõi để CI luôn chạy nhanh và xanh.

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - C1 (CP1): 10/10 (đủ TODO 2–7, 4 trace ID & 4 ảnh bằng chứng trên Langfuse Cloud, giải thích rõ `run_async`).
  - C2 (CP2): 15/15 (`compute_digest` pass mọi test biên, `registry.json` mirror Langfuse, report v1 tái lập khớp, ảnh lọc `v1-417e8368` + 3 trace minh họa field yếu nhất `priority`).
  - C3 (CP3): 25/25 (`decide` pass mọi test biên, đủ 2 log `cp3-gate-inconclusive.txt` và `cp3-gate-scratch.txt` khớp report, giải thích đầy đủ).
  - C4 (CP4): 20/20 (`decide_and_record` pass mọi test biên, `v2.yaml` PASS gate nâng score `75.0% -> 93.3%`, audit có `paused` rồi `promoted`, PR #1 xanh + ảnh `cp4-pr-green.png`, ảnh so trace `cp4-trace-v1-vs-v2.png`).
  - C5 (CP5): 20/20 (`v3-hotfix.yaml` từ `make-fault`, PR #2 đỏ không merge + ảnh `cp5-pr-red.png`, audit đủ `blocked` / `override-promoted` / `rolled-back`, nguyên nhân gốc kèm diff + gate + 2 ảnh trace `cp5-trace-hotfix-1.png`, `cp5-trace-hotfix-2.png`, production cuối cùng là `v2`).
  - C6 (Báo cáo & nộp bài): 10/10 (đúng tên repo và tên file báo cáo, đủ mọi file JSON và ảnh không lộ key, đã commit & push lên `main`).
  - Bonus B1: 5/5 (`canary.py` + 3 test có ý nghĩa trong `tests/test_my_canary.py` + giải thích sticky session).
  - Bonus B2: 5/5 (`drift.py` + 3 test + log `b2-drift.txt` + report `eval --dataset peak` + phân tích PSI và đề xuất cảnh báo).
- **Điều học được nhiều nhất:** Cách biến một hệ thống AI từ "chạy được trên prompt mới" thành **quy trình phát hành có thể kiểm chứng và rollback tức thì**: cố định hành vi bằng content digest, phân biệt `INCONCLUSIVE` với `FAIL`, gắn `version` vào mọi trace Langfuse để khoanh vùng regression theo bundle, và theo dõi input drift bằng PSI.

## 10. Tài liệu tham khảo

- Tài liệu bài giảng Day26 (LLMOps & AgentOps), `README.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `RULES.md`, `SUBMISSION.md` trong repo đề bài.
- Tài liệu chính thức Langfuse Python SDK v4 và OpenInference Google ADK Instrumentation.
- **Công cụ AI đã dùng:** Antigravity (trợ lý lập trình AI) — hỗ trợ thiết kế unit test biên theo TDD cho `bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`, rà soát API `google-adk` / `langfuse` cho CP1, kiểm thử quy trình CLI và tổng hợp bảng đối chiếu số liệu + `trace_id` từ các report JSON thực chạy.
