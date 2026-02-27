import { useState, useEffect, useCallback } from 'react';
import { useOutletContext } from 'react-router-dom';
import { toast } from 'react-toastify';
import { ordersApi, accountsApi } from '../../api';
import { Card, Badge, Modal } from '../../components/UI';
import './Orders.css';

const STATUS_OPTIONS = [
    { value: '', label: 'Tất cả' },
    { value: '1', label: 'Đang xử lý' },
    { value: '2', label: 'Người dùng hủy' },
    { value: '3', label: 'Hết thời gian' },
    { value: '5', label: 'Hoàn thành' },
    { value: '6', label: 'Khiếu nại' },
];

const BANK_MAP = {
    'Techcombank': { standardName: 'TCB', keywords: ['techcombank', 'techcombanh', 'tcb', 'techcom', 'teckcombank', 'techombank', 'tecombank', 'kỹ thương'] },
    'ACB': { standardName: 'ACB', keywords: ['acb', 'acbbank', 'a c b', 'á châu', 'acb bank'] },
    'Sacombank': { standardName: 'STB', keywords: ['sacombank', 'sacom'] },
    'BIDV': { standardName: 'BIDV', keywords: ['bidv', 'đầu tư'] },
    'Vietcombank': { standardName: 'VCB', keywords: ['vietcombank', 'vcb', 'vietcombanhk', 'ngoại thương việt nam', 'vietcom bank'] },
    'VietinBank': { standardName: 'vietinbank', keywords: ['vietinbank', 'viettinbank', 'vietin', 'công thương', 'viettin bank', 'vietınbank'] },
    'MBBank': { standardName: 'MB', keywords: ['mbbank', 'mb', 'mbank', 'ngân hàng quân đội', 'mbbak', 'mbb', 'mb bank'] },
    'SeaBank': { standardName: 'SEAB', keywords: ['sea', 'seabank', 'sea bank'] },
    'VPBank': { standardName: 'VPB', keywords: ['vpbank', 'vp bank', 'việt nam thịnh vượng', 'vpb'] },
    'TPBank': { standardName: 'TPB', keywords: ['tpbank', 'tp', 'tiên phong', 'tienphong bank'] },
    'LPBank': { standardName: 'LPB', keywords: ['lộc phát', 'lpbank', 'lp bank'] },
    'Agribank': { standardName: 'VBA', keywords: ['agribank', 'agri'] },
    'VIB': { standardName: 'VIB', keywords: ['vib', 'quốc tế'] },
    'OCB': { standardName: 'OCB', keywords: ['ocb', 'phương đông'] },
    'HDBank': { standardName: 'HDB', keywords: ['hdbank', 'hd bank'] },
    'VCCB': { standardName: 'VCCB', keywords: ['bản việt bank', 'bản việt', 'bvbank'] },
    'Woori': { standardName: 'WVN', keywords: ['wooribank', 'woori'] },
    'SCB': { standardName: 'SCB', keywords: ['scb'] },
    'SHB': { standardName: 'SHB', keywords: ['shb', 'shb bank'] },
    'Eximbank': { standardName: 'EIB', keywords: ['eximbank', 'exim', 'ngân hàng tmcp eximbank'] },
    'MSB': { standardName: 'MSB', keywords: ['msb', 'hàng hải', 'msb new'] },
    'Timo': { standardName: 'TIMO', keywords: ['timo', 'timobank', 'timo bank', 'bvbank timo'] },
    'BAB': { standardName: 'BAB', keywords: ['bắc á', 'bắc á bank'] },
    'VIETABANK': { standardName: 'VAB', keywords: ['vietabank'] },
    'NAB': { standardName: 'NAB', keywords: ['nam á bank', 'nam á'] },
    'VietBank': { standardName: 'VBB', keywords: ['vietbank', 'việtbank'] },
    'SHBVN': { standardName: 'SHBVN', keywords: ['shinhan', 'shinhanbank'] },
    'NCB': { standardName: 'NCB', keywords: ['ncb', 'ncb bank'] },
    'Vikki': { standardName: 'VCCB', keywords: ['viki', 'vikibank', 'vikki'] },
    'PVCombank': { standardName: 'PVCB', keywords: ['pv', 'pvcombank'] },
    'KLB': { standardName: 'KLB', keywords: ['klbank', 'kienlongbank', 'kiên long bank'] },
    'MBV': { standardName: 'MBV', keywords: ['mbv', 'mbv bank'] },
    'HSBC': { standardName: 'HSBC', keywords: ['hsbc'] },
    'ABB': { standardName: 'ABB', keywords: ['abbank', 'an bình'] },
    'PGBank': { standardName: 'PGB', keywords: ['pg bank', 'pgbank'] },
    'Cake': { standardName: 'CAKE', keywords: ['cake', 'cakebank'] }
};

const getBankCode = (bankName) => {
    if (!bankName) return '';
    const lowerName = bankName.toLowerCase().trim();
    for (const [key, value] of Object.entries(BANK_MAP)) {
        if (lowerName === key.toLowerCase()) return value.standardName;
        for (const keyword of value.keywords) {
            if (lowerName.includes(keyword.toLowerCase())) return value.standardName;
        }
    }
    return bankName;
};

const BANK_CODE_OPTIONS = Array.from(
    new Set(Object.values(BANK_MAP).map((item) => item.standardName))
).sort();


const CountdownTimer = ({ seconds }) => {
    const [timeLeft, setTimeLeft] = useState(seconds);

    useEffect(() => {
        setTimeLeft(seconds);
    }, [seconds]);

    useEffect(() => {
        if (timeLeft <= 0) return;
        const interval = setInterval(() => {
            setTimeLeft(prev => prev - 1);
        }, 1000);
        return () => clearInterval(interval);
    }, [timeLeft]);

    const formatTime = (s) => {
        const m = Math.floor(s / 60);
        const second = s % 60;
        return `${m}:${second.toString().padStart(2, '0')}`;
    };

    if (timeLeft <= 0) return <span style={{ color: '#ef4444', fontWeight: 'bold' }}>Hết thời gian</span>;
    return <span style={{ color: '#d97706', fontWeight: 'bold' }}>{formatTime(timeLeft)}</span>;
};

export default function OrderList() {

    const { setPageTitle } = useOutletContext();
    const [orders, setOrders] = useState([]);
    const [accounts, setAccounts] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filters, setFilters] = useState({ account: '', status: '1', search: '' });
    const [autoRefresh, setAutoRefresh] = useState(true);
    const [selectedOrder, setSelectedOrder] = useState(null);
    const [modalOpen, setModalOpen] = useState(false);
    const [lastUpdate, setLastUpdate] = useState(null);
    const [manualQrBankCode, setManualQrBankCode] = useState('');


    useEffect(() => {
        setPageTitle('Quản lý lệnh');
    }, [setPageTitle]);

    const fetchOrders = useCallback(async () => {
        try {
            const params = {};
            if (filters.account) params.account = filters.account;
            if (filters.status) params.status = filters.status;
            if (filters.search) params.search = filters.search;

            const response = await ordersApi.getAll(params);
            const rawOrders = response.data.results || response.data || [];
            setOrders(rawOrders.filter((item) => Number(item.status) !== 4));
        } catch (error) {
            console.error('Error fetching orders:', error);
        } finally {
            setLoading(false);
        }
    }, [filters]);

    const fetchAccounts = async () => {
        try {
            const response = await accountsApi.getAll();
            const accs = response.data.results || response.data || [];
            setAccounts(accs);
            if (accs.length > 0 && !filters.account) {
                setFilters(prev => ({ ...prev, account: accs[0].id }));
            }
        } catch (error) {
            console.error('Error fetching accounts:', error);
        }
    };

    useEffect(() => {
        fetchAccounts();
    }, []);


    useEffect(() => {
        fetchOrders();
    }, [fetchOrders]);

    // Auto refresh every 5s
    useEffect(() => {
        if (!autoRefresh) return;

        // Initial fetch
        // fetchOrders(); // Removed to avoid double fetch on mount

        const interval = setInterval(() => {
            fetchOrders();
            setLastUpdate(new Date());
        }, 5000);
        return () => clearInterval(interval);
    }, [autoRefresh, fetchOrders]);


    const handleViewOrder = async (orderNo) => {
        try {
            const response = await ordersApi.getById(orderNo);
            setSelectedOrder(response.data);
            setModalOpen(true);
        } catch (error) {
            console.error('Error fetching order detail:', error);
        }
    };

    const handleConfirmOrder = async (orderNo) => {
        try {
            await ordersApi.confirm(orderNo);
            toast.success('Thao tác thành công!');
            fetchOrders();
            setModalOpen(false);
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        }
    };

    const copyToClipboard = (text) => {
        navigator.clipboard.writeText(text).then(() => {
            toast.success('Đã sao chép: ' + text);
        });
    };

    const getQrUrl = (order, bankCodeOverride = '') => {
        if (order.trade_type !== 1 || !order.payment_info) return '';
        const { payment_info, amount_fiat, exchange_order_id, buyer_real_name, buyer_nickname } = order;
        const { bankName, accountNo, accountName, bankCode } = payment_info;

        const resolvedBankCode = bankCodeOverride || getBankCode(bankCode || bankName || '');
        if (resolvedBankCode && accountNo) {
            const cleanAccountNo = accountNo.replace(/\s/g, '');
            const shortOrderNo = exchange_order_id.toString().slice(-6);
            const buyerName = buyer_real_name || buyer_nickname || '';
            const memo = `${buyerName} ${shortOrderNo}`.trim().toUpperCase();

            return `https://img.vietqr.io/image/${encodeURIComponent(resolvedBankCode)}-${cleanAccountNo}-qr_only.png?amount=${parseInt(amount_fiat)}&addInfo=${encodeURIComponent(memo)}&accountName=${encodeURIComponent(accountName || '')}`;
        }
        return '';
    };

    useEffect(() => {
        if (!selectedOrder) {
            setManualQrBankCode('');
            return;
        }
        const autoCode = getBankCode(
            selectedOrder.payment_info?.bankCode || selectedOrder.payment_info?.bankName || ''
        );
        setManualQrBankCode(autoCode || '');
    }, [selectedOrder]);

    return (
        <div className="orders-page">
            <div className="page-header">
                <div>
                    <h2 className="page-title">Danh sách lệnh</h2>
                    <p className="page-subtitle">Theo dõi các lệnh P2P từ sàn giao dịch</p>
                </div>
            </div>

            {/* Filters */}
            <Card className="filters-card">
                <div className="filters">
                    <div className="filter-group">
                        <label>Tài khoản:</label>
                        <select
                            value={filters.account}
                            onChange={(e) => setFilters({ ...filters, account: e.target.value })}
                        >
                            <option value="">Tất cả</option>
                            {accounts.map((acc) => (
                                <option key={acc.id} value={acc.id}>
                                    {acc.label || 'Không tên'} ({acc.platform_name})
                                </option>
                            ))}
                        </select>
                    </div>

                    <div className="filter-group">
                        <label>Trạng thái:</label>
                        <select
                            value={filters.status}
                            onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                        >
                            {STATUS_OPTIONS.map((opt) => (
                                <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                </option>
                            ))}
                        </select>
                    </div>

                    <div className="filter-group">
                        <label>Tìm mã lệnh:</label>
                        <input
                            type="text"
                            placeholder="Nhập mã lệnh..."
                            value={filters.search}
                            onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                        />
                    </div>

                    <div className="filter-group auto-refresh" style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                        {lastUpdate && (
                            <span style={{ fontSize: '0.8rem', color: '#6b7280' }}>
                                Cập nhật: {lastUpdate.toLocaleTimeString('vi-VN', { hour12: false })}
                            </span>
                        )}
                        <label>
                            <input
                                type="checkbox"
                                checked={autoRefresh}
                                onChange={(e) => setAutoRefresh(e.target.checked)}
                            />
                            Tự động cập nhật (5s)
                        </label>
                    </div>

                </div>
            </Card>

            {/* Orders Table */}
            <Card>
                {loading ? (
                    <div className="loading-text">Đang tải...</div>
                ) : orders.length === 0 ? (
                    <div className="empty-text">Chưa có lệnh nào.</div>
                ) : (
                    <div className="table-responsive">
                        <table className="table">
                            <thead>
                                <tr>
                                    <th>Mã lệnh</th>
                                    <th>Số lượng</th>
                                    <th>Giá</th>
                                    <th>Tổng tiền</th>
                                    <th>Trạng thái</th>
                                    <th>Thời gian</th>
                                    <th>Người bán</th>
                                    <th>Thao tác</th>
                                </tr>
                            </thead>
                            <tbody>
                                {orders.map((order) => (
                                    <tr key={order.id}>
                                        <td data-label="Mã lệnh">
                                            <code>{order.exchange_order_id}</code>
                                        </td>
                                        <td data-label="Số lượng">
                                            {order.amount_token_formatted} {order.asset}
                                        </td>
                                        <td data-label="Giá">
                                            {order.price_formatted} {order.fiat_unit}
                                        </td>
                                        <td data-label="Tổng tiền">
                                            <strong>{order.amount_fiat_formatted} {order.fiat_unit}</strong>
                                        </td>
                                        <td data-label="Trạng thái">
                                            <Badge color={order.status_color}>{order.status_display}</Badge>
                                        </td>
                                        <td data-label="Thời gian">
                                            {order.status == 1 && order.remaining_seconds > 0 ? (
                                                <CountdownTimer seconds={order.remaining_seconds} />
                                            ) : (
                                                order.created_at_exchange_formatted
                                            )}
                                        </td>
                                        <td data-label="Người bán">
                                            <strong>{order.seller_nickname}</strong>
                                        </td>
                                        <td data-label="Thao tác">
                                            <button
                                                className="btn btn-sm btn-info"
                                                onClick={() => handleViewOrder(order.exchange_order_id)}
                                            >
                                                Xem
                                            </button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>

            {/* Order Detail Modal */}
            <Modal
                isOpen={modalOpen}
                onClose={() => setModalOpen(false)}
                title={`Chi tiết lệnh #${selectedOrder?.exchange_order_id || ''}`}
            >
                {selectedOrder && (
                    <div className="order-detail">
                        <div className="detail-row">
                            <span>Trạng thái:</span>
                            <Badge color={selectedOrder.status_color}>{selectedOrder.status_display}</Badge>
                        </div>
                        {selectedOrder.status == 1 && (
                            <div className="detail-row">
                                <span>Thời gian còn lại:</span>
                                <CountdownTimer seconds={selectedOrder.remaining_seconds || 0} />
                            </div>
                        )}
                        <div className="detail-row">
                            <span>Số lượng:</span>
                            <strong>{selectedOrder.amount_token_formatted} {selectedOrder.asset}</strong>
                        </div>

                        <div className="detail-row">
                            <span>Tổng tiền:</span>
                            <strong>{selectedOrder.amount_fiat_formatted} {selectedOrder.fiat_unit}</strong>
                        </div>
                        <div className="detail-row">
                            <span>Người bán:</span>
                            <strong>{selectedOrder.seller_nickname}</strong>
                        </div>

                        {selectedOrder.payment_info && (
                            <div className="payment-info">
                                <h4>Thông tin thanh toán</h4>

                                {selectedOrder.trade_type === 1 && (
                                    <div className="detail-row">
                                        <span>Ngân hàng QR:</span>
                                        <select
                                            value={manualQrBankCode}
                                            onChange={(e) => setManualQrBankCode(e.target.value)}
                                            style={{ minWidth: '140px' }}
                                        >
                                            <option value="">Tự động</option>
                                            {BANK_CODE_OPTIONS.map((code) => (
                                                <option key={code} value={code}>
                                                    {code}
                                                </option>
                                            ))}
                                        </select>
                                    </div>
                                )}

                                {selectedOrder.trade_type === 1 && getQrUrl(selectedOrder, manualQrBankCode) && (
                                    <div style={{ textAlign: 'center', margin: '0.5rem 0 1rem' }}>
                                        <img
                                            src={getQrUrl(selectedOrder, manualQrBankCode)}
                                            alt="QR Code"
                                            style={{ width: '100%', maxWidth: '300px', borderRadius: '8px' }}
                                        />
                                    </div>
                                )}

                                <div className="detail-row">
                                    <span>Ngân hàng:</span>
                                    <strong>{selectedOrder.payment_info.bankName}</strong>
                                </div>
                                <div className="detail-row">
                                    <span>Số tài khoản:</span>
                                    <strong
                                        onClick={() => copyToClipboard(selectedOrder.payment_info.accountNo)}
                                        style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.5rem' }}
                                        title="Click để sao chép"
                                    >
                                        {selectedOrder.payment_info.accountNo} <i className="fas fa-copy" style={{ fontSize: '0.8em', color: '#6b7280' }}></i>
                                    </strong>
                                </div>
                                <div className="detail-row">
                                    <span>Tên TK:</span>
                                    <strong>{selectedOrder.payment_info.accountName}</strong>
                                </div>
                            </div>
                        )}

                        {selectedOrder.trade_type === 1 && selectedOrder.status == 1 && (
                            <button
                                className="btn btn-info"
                                style={{ marginTop: '1rem', width: '100%' }}
                                onClick={() => handleConfirmOrder(selectedOrder.exchange_order_id)}
                            >
                                Hoàn thành
                            </button>
                        )}
                        {selectedOrder.status === 4 && (
                            <button
                                className="btn btn-primary"
                                style={{ marginTop: '1rem', width: '100%' }}
                                onClick={() => handleConfirmOrder(selectedOrder.exchange_order_id)}
                            >
                                Xác nhận Release
                            </button>
                        )}
                    </div>
                )}
            </Modal>
        </div>
    );
}
