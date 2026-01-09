# System Design: P2P Trading Automation Tool

## 1. Tổng quan Kiến trúc (Architecture Overview)

Hệ thống được chia thành 2 module chính giao tiếp chung qua Cơ sở dữ liệu PostgreSQL.

- **Frontend (Django)**: Đóng vai trò CMS quản trị, Web App cho người dùng, và xử lý nghiệp vụ đơn hàng (Order), thanh toán (Payment).
- **Backend (Golang)**: Service chạy ngầm hiệu năng cao để xử lý các tác vụ Realtime như cập nhật giá quảng cáo, theo dõi giá thị trường.

### Cấu trúc thư mục dự kiến
```text
p2p/
├── frontend/          # Django Project
│   ├── core/          # Settings
│   ├── orders/        # Apps: Orders & QR Code
│   ├── users/         # Apps: Users & Accounts Key
│   ├── finance/       # Apps: Transactions & Banking
│   └── dashboard/     # Apps: Chart & Analytics
├── backend/           # Golang Module
│   ├── cmd/           # Main process
│   └── internal/      # Business logic (BingX Pricing, Competitor Scan)
├── migrations/        # Project-level SQL migrations
└── system_design.md   # Tài liệu thiết kế
```

## 2. Chi tiết Chức năng (Functional Requirements)

### Chức năng 1: Tạo mã QR thanh toán (Django)
- **Cơ chế**: Không sử dụng thư viện tạo ảnh local.
- **Thực hiện**:
    - Sử dụng dịch vụ VietQR hoặc API tạo QR online (Google Charts/QuickChart).
    - Client gọi API Django -> Django trả về URL -> Frontend render thẻ `<img src="URL_QR">`.
    - Định dạng: Thông tin tài khoản ngân hàng + Số tiền + Nội dung (Mã đơn hàng).

### Chức năng 2: Tự động mở khóa đơn hàng (Django)
- **Cơ chế**: Quét lịch sử giao dịch (LSGD) từ nguồn bên thứ 3.
- **Cấu hình**: Hệ thống cho phép config `1 URL` (API Endpoint) để thực hiện quét hoặc nhận Webhook LSGD ngân hàng.
- **Luồng xử lý**:
    - Service check transaction từ URL -> Lưu vào bảng `Transaction`.
    - Đối chiếu `content` (nội dung chuyển khoản) với Mã đơn hàng trong bảng `Order`.
    - Nếu khớp số tiền & nội dung -> Update `Order` status = `COMPLETED` -> Trigger hành động mở khóa coin (Release).

### Chức năng 3: Auto cập nhật giá Ads & Tham chiếu (Golang)
- **Nhiệm vụ**: Cạnh tranh giá Top 1.
- **Input**:
    - Giá tham chiếu từ Binance (Realtime Mark Price).
    - Giá danh sách Ads đối thủ trên BingX.
- **Xử lý**:
    - Tính toán giá bid tối ưu.
    - Gọi API `BingX` thông qua Key/Secret lưu trong DB để update giá quảng cáo.
- **Công nghệ**: Golang Goroutines.

### Chức năng 4: Thống kê (Django)
- **Nhiệm vụ**: Báo cáo ngày.
- **Dữ liệu**: Aggregation từ bảng `Order` trong DB.

## 3. Thiết kế Cơ sở dữ liệu (Database Schema)

Ngoài các bảng mặc định của Django (`auth_user`, `django_session`...), hệ thống thêm các bảng nghiệp vụ sau:

### 3.1. Platforms (Các sàn giao dịch)
Lưu thông tin các sàn hỗ trợ (BingX, Binance...).
- `id`: PK
- `name`: Tên sàn (BingX, Binance, Remitano...)
- `code`: Mã sàn (BINGX, BINANCE...)
- `status`: Active/Inactive

### 3.2. Accounts (Tài khoản kết nối)
Lưu API Key/Secret của từng User gắn với từng Sàn.
- `id`: PK
- `user_id`: FK (auth_user) - Người sở hữu.
- `platform_id`: FK (platforms) - Sàn nào.
- `api_key`: Encrypted String.
- `secret_key`: Encrypted String.
- `label`: Tên gợi nhớ (Ví dụ: "Acc BingX chính").
- `config`: JSON (Các cấu hình riêng nếu có).

### 3.3. Orders (Đơn hàng P2P)
Lưu toàn bộ đơn hàng đồng bộ từ sàn về. Cấu trúc mapping theo BingX API.
- `id`: PK (Auto Increment)
- `exchange_order_id`: BigInt (Maps to `orderNo`) - Unique.
- `account_id`: FK (accounts) - Đơn hàng thuộc tài khoản kết nối nào.
- `status`: Integer (Maps to `orderStatus`)
    - 1: In Progress
    - 2: User Cancelled
    - 3: Timeout Cancelled
    - 4: Paid
    - 5: Completed
    - 6: Appeal
- `trade_type`: Integer (Maps to `tradeType`) - 1: BUY, 2: SELL.
- `asset`: Varchar (Maps to `asset`) - e.g., USDT.
- `fiat_unit`: Varchar (Maps to `fiatUnit`) - e.g., VND.
- `price`: Decimal (Maps to `price`).
- `amount_token`: Decimal (Maps to `number`).
- `amount_fiat`: Decimal (Maps to `amount`).
- `created_at_exchange`: Datetime (Maps to `createTime`).
- `buyer_info`: JSON (Lưu `buyerInfo` - uid, nickName, realName).
- `seller_info`: JSON (Lưu `sellerInfo`).
- `payment_method_info`: JSON (Snapshot payment details).
- `created_at`: Datetime (System record time).
- `updated_at`: Datetime.

### 3.4. Transactions (Giao dịch Ngân hàng)
Lưu lịch sử dòng tiền bank để đối soát tự động.
- `id`: PK
- `user_id`: FK (auth_user) - Người quản lý dòng tiền này.
- `transaction_id`: Varchar - Mã giao dịch từ ngân hàng (Unique).
- `amount`: Decimal - Số tiền giao dịch.
- `transaction_type`: Varchar - IN (Tiền vào) / OUT (Tiền ra).
- `content`: Text - Nội dung chuyển khoản.
- `order_id`: FK (orders) - Nullable. Được điền khi Auto/Manual matching thành công.
- `bank_account_number`: Varchar - Số tài khoản ngân hàng liên quan (Optional).
- `transaction_date`: Datetime - Thời gian giao dịch.
- `is_processed`: Boolean - Đã xử lý cộng tiền/mở khoá chưa.


### 3.5. SystemConfigs (Cấu hình hệ thống)
- `key`: Key cấu hình (Ví dụ: `BANK_HISTORY_URL`).
- `value`: Giá trị.
