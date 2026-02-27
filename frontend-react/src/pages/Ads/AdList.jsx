import { useState, useEffect, useCallback } from 'react';
import { useOutletContext } from 'react-router-dom';
import { toast } from 'react-toastify';
import { adsApi, accountsApi } from '../../api';
import { Card, Badge, Modal } from '../../components/UI';
import EditAdModal from './EditAdModal';
import './Ads.css';

export default function AdList() {
    const { setPageTitle } = useOutletContext();
    const [ads, setAds] = useState([]);
    const [accounts, setAccounts] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState({ account: '' });
    const [modalOpen, setModalOpen] = useState(false);
    const [editModalOpen, setEditModalOpen] = useState(false);
    const [selectedAdId, setSelectedAdId] = useState(null);
    const [submitting, setSubmitting] = useState(false);
    const [formData, setFormData] = useState({ advert_no: '', account: '', trade_type: 1, price_step: 0 });

    const handleCreate = async (e) => {
        e.preventDefault();
        setSubmitting(true);
        try {
            await adsApi.create(formData);
            setModalOpen(false);
            setFormData({ advert_no: '', account: '', trade_type: 1, price_step: 0 });
            toast.success('Thêm quảng cáo thành công!');
            fetchAds();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        } finally {
            setSubmitting(false);
        }
    };

    // ... existing code ...




    useEffect(() => {
        setPageTitle('Quản lý quảng cáo');
    }, [setPageTitle]);

    const fetchAds = useCallback(async () => {
        try {
            const params = filter.account ? { account: filter.account } : {};
            const response = await adsApi.getAll(params);
            setAds(response.data.results || response.data || []);
        } catch (error) {
            console.error('Error fetching ads:', error);
        } finally {
            setLoading(false);
        }
    }, [filter]);

    const fetchAccounts = async () => {
        try {
            const response = await accountsApi.getAll();
            setAccounts(response.data.results || response.data || []);
        } catch (error) {
            console.error('Error fetching accounts:', error);
        }
    };

    useEffect(() => {
        fetchAccounts();
    }, []);

    useEffect(() => {
        fetchAds();
    }, [fetchAds]);

    useEffect(() => {
        const interval = setInterval(() => {
            fetchAds();
        }, 5000);
        return () => clearInterval(interval);
    }, [fetchAds]);

    const handleToggleStatus = async (id) => {
        try {
            await adsApi.toggleStatus(id);
            toast.success('Đã cập nhật trạng thái!');
            fetchAds();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        }
    };

    const handleDelete = async (id) => {
        if (!confirm('Bạn có chắc muốn xóa quảng cáo này?')) return;
        try {
            await adsApi.delete(id);
            toast.success('Đã xóa quảng cáo!');
            fetchAds();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        }
    };

    const handleStepUpdate = async (id, newStep) => {
        try {
            await adsApi.updateStep(id, newStep);
            toast.success('Cập nhật bước giá thành công!');
            // Only update local state if needed (fetchAds already updates everything)
            fetchAds();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        }
    };

    // Inline component for Step Input
    const StepInput = ({ ad }) => {
        const [value, setValue] = useState(ad.price_step);

        const handleBlur = () => {
            if (parseFloat(value) !== ad.price_step) {
                handleStepUpdate(ad.id, value);
            }
        };

        const handleKeyDown = (e) => {
            if (e.key === 'Enter') {
                e.target.blur();
            }
        };

        return (
            <input
                type="number"
                step="0.01"
                className="form-control form-control-sm step-input"
                style={{
                    width: '80px',
                    display: 'inline-block',
                    textAlign: 'center',
                    border: '1px solid transparent',
                    backgroundColor: 'transparent',
                    padding: '2px 4px'
                }}
                value={value}
                onFocus={(e) => {
                    e.target.style.border = '1px solid #ced4da';
                    e.target.style.backgroundColor = '#fff';
                }}
                onBlur={(e) => {
                    e.target.style.border = '1px solid transparent';
                    e.target.style.backgroundColor = 'transparent';
                    handleBlur();
                }}
                onChange={(e) => setValue(e.target.value)}
                onKeyDown={handleKeyDown}
            />
        );
    };



    return (
        <div className="ads-page">
            <div className="page-header">
                <div>
                    <h2 className="page-title">Quảng cáo P2P</h2>
                    <p className="page-subtitle">Quản lý các quảng cáo mua bán</p>
                </div>
                <button className="btn btn-primary" onClick={() => setModalOpen(true)}>
                    <i className="fas fa-plus"></i> Thêm quảng cáo
                </button>
            </div>

            {/* Filters */}
            <Card className="filters-card">
                <div className="filters">
                    <div className="filter-group">
                        <label>Tài khoản:</label>
                        <select
                            value={filter.account}
                            onChange={(e) => setFilter({ account: e.target.value })}
                        >
                            <option value="">Tất cả</option>
                            {accounts.map((acc) => (
                                <option key={acc.id} value={acc.id}>
                                    {acc.label || 'Không tên'} ({acc.platform_name})
                                </option>
                            ))}
                        </select>
                    </div>
                </div>
            </Card>

            {/* Ads Table */}
            <Card>
                {loading ? (
                    <div className="loading-text">Đang tải...</div>
                ) : ads.length === 0 ? (
                    <div className="empty-text">Chưa có quảng cáo nào.</div>
                ) : (
                    <div className="table-responsive">
                        <table className="table">
                            <thead>
                                <tr>
                                    <th>Mã QC</th>
                                    <th>Tài khoản</th>
                                    <th>Loại</th>
                                    <th>Giá</th>
                                    <th>Step</th>
                                    <th>Trạng thái</th>
                                    <th>Thao tác</th>
                                </tr>
                            </thead>
                            <tbody>
                                {ads.map((ad) => (
                                    <tr key={ad.id}>
                                        <td data-label="Mã QC"><code>{ad.advert_no}</code></td>
                                        <td data-label="Tài khoản">{ad.account_label}</td>
                                        <td data-label="Loại">
                                            <Badge color={ad.trade_type === 1 ? 'success' : 'info'}>
                                                {ad.trade_type_display}
                                            </Badge>
                                        </td>
                                        <td data-label="Giá">{ad.price_formatted}</td>
                                        <td data-label="Step">
                                            <StepInput ad={ad} />
                                        </td>
                                        <td data-label="Trạng thái">
                                            <Badge color={ad.status === 1 ? 'success' : 'muted'}>
                                                {ad.status_display}
                                            </Badge>
                                        </td>
                                        <td data-label="Thao tác">
                                            <div className="actions">
                                                <button
                                                    className={`btn btn-sm ${ad.status === 1 ? 'btn-warning' : 'btn-success'}`}
                                                    onClick={() => handleToggleStatus(ad.id)}
                                                >
                                                    {ad.status === 1 ? 'Tắt' : 'Bật'}
                                                </button>
                                                <button
                                                    className="btn btn-sm btn-info"
                                                    style={{ marginRight: '0.5rem', color: 'white' }}
                                                    onClick={() => {
                                                        setSelectedAdId(ad.id);
                                                        setEditModalOpen(true);
                                                    }}
                                                >
                                                    Sửa
                                                </button>
                                                <button
                                                    className="btn btn-sm btn-danger"
                                                    onClick={() => handleDelete(ad.id)}
                                                >
                                                    Xóa
                                                </button>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>

            {/* Create Modal */}
            <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title="Thêm quảng cáo">
                <form onSubmit={handleCreate}>
                    <div className="form-group">
                        <label>Mã quảng cáo (Advert No)</label>
                        <input
                            type="text"
                            value={formData.advert_no}
                            onChange={(e) => setFormData({ ...formData, advert_no: e.target.value })}
                            placeholder="Nhập mã quảng cáo từ BingX"
                            required
                        />
                    </div>
                    <div className="form-group">
                        <label>Tài khoản</label>
                        <select
                            value={formData.account}
                            onChange={(e) => setFormData({ ...formData, account: e.target.value })}
                            required
                        >
                            <option value="">Chọn tài khoản</option>

                            {accounts.map((acc) => (
                                <option key={acc.id} value={acc.id}>
                                    {acc.label || 'Không tên'} ({acc.platform_name})
                                </option>
                            ))}
                        </select>
                    </div>
                    <div className="form-group">
                        <label>Loại quảng cáo</label>
                        <select
                            value={formData.trade_type}
                            onChange={(e) => setFormData({ ...formData, trade_type: parseInt(e.target.value) })}
                            required
                        >
                            <option value={1}>MUA (Buy)</option>
                            <option value={2}>BÁN (Sell)</option>
                        </select>
                    </div>
                    <div className="form-group">
                        <label>Bước giá (Step)</label>
                        <input
                            type="number"
                            step="0.01"
                            value={formData.price_step}
                            onChange={(e) => setFormData({ ...formData, price_step: parseFloat(e.target.value) })}
                            placeholder="Nhập bước giá (VD: 10)"
                        />
                    </div>
                    <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={submitting}>
                        {submitting ? 'Đang xử lý...' : 'Thêm quảng cáo'}
                    </button>
                </form>
            </Modal>

            <EditAdModal
                isOpen={editModalOpen}
                onClose={() => setEditModalOpen(false)}
                adId={selectedAdId}
                onSuccess={() => {
                    setEditModalOpen(false);
                    fetchAds();
                }}
            />
        </div >
    );
}
