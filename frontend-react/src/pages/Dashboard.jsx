import { useState, useEffect, useCallback } from 'react';
import { useOutletContext } from 'react-router-dom';
import { accountsApi, dashboardApi } from '../api';
import './Dashboard.css';

export default function Dashboard() {
    const { setPageTitle } = useOutletContext();
    const [accounts, setAccounts] = useState([]);
    const [selectedAccount, setSelectedAccount] = useState('');
    const [stats, setStats] = useState(null);
    const [loading, setLoading] = useState(false);
    const [lastUpdate, setLastUpdate] = useState(null);

    useEffect(() => {
        setPageTitle('Dashboard');
    }, [setPageTitle]);

    // Fetch accounts on mount
    useEffect(() => {
        const fetchAccounts = async () => {
            try {
                const response = await accountsApi.getAll();
                const accs = response.data.results || response.data || [];
                setAccounts(accs);
                if (accs.length > 0 && !selectedAccount) {
                    setSelectedAccount(accs[0].id);
                }
            } catch (error) {
                console.error('Error fetching accounts:', error);
            }
        };
        fetchAccounts();
    }, []);

    // Helper to fetch stats
    const fetchStatsData = async (accountId) => {
        try {
            const response = await dashboardApi.getStats(accountId);
            setStats(response.data);
            setLastUpdate(new Date());
        } catch (error) {
            console.error('Error fetching dashboard stats:', error);
        }
    };

    // Initial load / Account change
    useEffect(() => {
        if (!selectedAccount) return;

        const loadInitialData = async () => {
            // For initial load, we set loading state but don't block UI
            // UI will show 0/-- values until data arrives
            setLoading(true);
            try {
                await fetchStatsData(selectedAccount);
            } finally {
                setLoading(false);
            }
        };

        loadInitialData();
    }, [selectedAccount]);

    // Auto refresh every 5s (background)
    useEffect(() => {
        if (!selectedAccount) return;

        const interval = setInterval(() => {
            fetchStatsData(selectedAccount);
        }, 5000);

        return () => clearInterval(interval);
    }, [selectedAccount]);

    const formatCurrency = (value) => {
        if (value === undefined || value === null) return '0';
        return new Intl.NumberFormat('en-US').format(value);
    };

    // Default object when stats is null/loading
    const displayStats = stats || {
        buy: { total: 0, done: 0, cancel: 0, usdt: 0, avg_price: 0 },
        sell: { total: 0, done: 0, cancel: 0, usdt: 0, avg_price: 0 },
        total_usdt: 0,
        price_diff: 0
    };

    return (
        <div className="dashboard">
            <div className="page-header">
                <div>
                    <h2 className="page-title">Tổng quan</h2>
                    <p className="page-subtitle">Thống kê giao dịch hôm nay</p>
                </div>
                <div className="dashboard-filter">
                    {/* Show updated time or Loading text */}
                    {loading && !stats ? (
                        <span style={{ fontSize: '0.8rem', color: '#6b7280', marginRight: '0.5rem' }}>
                            <i className="fas fa-spinner fa-spin"></i> Đang tải...
                        </span>
                    ) : lastUpdate && (
                        <span style={{ fontSize: '0.8rem', color: '#6b7280', marginRight: '0.5rem' }}>
                            Cập nhật: {lastUpdate.toLocaleTimeString()}
                        </span>
                    )}

                    <select
                        value={selectedAccount}
                        onChange={(e) => {
                            setSelectedAccount(e.target.value);
                            setStats(null); // Reset stats to show 0s/loading state
                        }}
                    >
                        {accounts.length === 0 && <option value="">Đang tải tài khoản...</option>}
                        {accounts.map(acc => (
                            <option key={acc.id} value={acc.id}>
                                {acc.label || 'Không tên'} ({acc.platform_name})
                            </option>
                        ))}
                    </select>
                </div>
            </div>

            {!selectedAccount ? (
                <div className="dashboard-placeholder">
                    <i className="fas fa-chart-bar"></i>
                    <p>Vui lòng chọn tài khoản để xem thống kê</p>
                </div>
            ) : (
                <>
                    {/* BUY Section */}
                    <div className="section-header">
                        <h3><i className="fas fa-shopping-cart"></i> Giao dịch MUA</h3>
                    </div>
                    <div className="stats-grid" style={{ opacity: loading && !stats ? 0.6 : 1, transition: 'opacity 0.2s' }}>
                        <div className="stat-card">
                            <h3>{displayStats.buy.total}</h3>
                            <p>Tổng số</p>
                        </div>
                        <div className="stat-card stat-success">
                            <h3>{displayStats.buy.done}</h3>
                            <p>Hoàn thành</p>
                        </div>
                        <div className="stat-card stat-danger">
                            <h3>{displayStats.buy.cancel}</h3>
                            <p>Đã hủy</p>
                        </div>
                        <div className="stat-card stat-info">
                            <h3>{formatCurrency(displayStats.buy.usdt)}</h3>
                            <p>USDT đã mua</p>
                        </div>
                        <div className="stat-card">
                            <h3>{formatCurrency(displayStats.buy.avg_price)}</h3>
                            <p>Giá TB (VND)</p>
                        </div>
                    </div>

                    {/* SELL Section */}
                    <div className="section-header">
                        <h3><i className="fas fa-coins"></i> Giao dịch BÁN</h3>
                    </div>
                    <div className="stats-grid" style={{ opacity: loading && !stats ? 0.6 : 1, transition: 'opacity 0.2s' }}>
                        <div className="stat-card">
                            <h3>{displayStats.sell.total}</h3>
                            <p>Tổng số</p>
                        </div>
                        <div className="stat-card stat-success">
                            <h3>{displayStats.sell.done}</h3>
                            <p>Hoàn thành</p>
                        </div>
                        <div className="stat-card stat-danger">
                            <h3>{displayStats.sell.cancel}</h3>
                            <p>Đã hủy</p>
                        </div>
                        <div className="stat-card stat-info">
                            <h3>{formatCurrency(displayStats.sell.usdt)}</h3>
                            <p>USDT đã bán</p>
                        </div>
                        <div className="stat-card">
                            <h3>{formatCurrency(displayStats.sell.avg_price)}</h3>
                            <p>Giá TB (VND)</p>
                        </div>
                    </div>

                    {/* Summary */}
                    <div className="summary-card" style={{ opacity: loading && !stats ? 0.6 : 1, transition: 'opacity 0.2s' }}>
                        <div className="summary-row">
                            <span>Tổng USDT giao dịch:</span>
                            <strong>{formatCurrency(displayStats.total_usdt)} USDT</strong>
                        </div>
                        <div className="summary-row">
                            <span>Chênh lệch giá (Bán - Mua):</span>
                            <strong className={displayStats.price_diff >= 0 ? 'text-success' : 'text-danger'}>
                                {formatCurrency(displayStats.price_diff)} VND
                            </strong>
                        </div>
                    </div>
                </>
            )}
        </div>
    );
}
