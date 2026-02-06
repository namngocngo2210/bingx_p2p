import { useState, useEffect } from 'react';
import { useOutletContext } from 'react-router-dom';
import { toast } from 'react-toastify';
import { accountsApi } from '../../api/accounts';
import { Card, Badge } from '../../components/UI';
import AddPaymentMethodModal from './AddPaymentMethodModal';

export default function PaymentMethods() {
    const { setPageTitle } = useOutletContext();
    const [methods, setMethods] = useState([]);
    const [loading, setLoading] = useState(true);
    const [modalOpen, setModalOpen] = useState(false);

    useEffect(() => {
        setPageTitle('Phương thức thanh toán');
        fetchMethods();
    }, [setPageTitle]);

    const fetchMethods = async () => {
        try {
            setLoading(true);
            const response = await accountsApi.getUserPaymentMethods();
            const data = response.data;
            const list = data.results || data.result || (Array.isArray(data) ? data : []);
            setMethods(list);
        } catch (error) {
            toast.error('Lỗi tải danh sách: ' + (error.response?.data?.error || error.message));
        } finally {
            setLoading(false);
        }
    };

    const handleSuccess = () => {
        fetchMethods();
        setModalOpen(false);
    };

    return (
        <div className="payment-methods-page">
            <div className="page-header">
                <div>
                    <h2 className="page-title">Phương thức thanh toán</h2>
                    <p className="page-subtitle">Quản lý tài khoản nhận tiền của bạn</p>
                </div>
                <button className="btn btn-primary" onClick={() => setModalOpen(true)}>
                    <i className="fas fa-plus"></i> Thêm mới
                </button>
            </div>

            <Card>
                {loading ? (
                    <div className="loading-text">Đang tải...</div>
                ) : methods.length === 0 ? (
                    <div className="empty-text">Chưa có phương thức thanh toán nào.</div>
                ) : (
                    <div className="table-responsive">
                        <table className="table">
                            <thead>
                                <tr>
                                    <th>ID</th>
                                    <th>Loại</th>
                                    <th>Chi tiết</th>
                                    <th>Tham số</th>
                                </tr>
                            </thead>
                            <tbody>
                                {methods.map((item) => (
                                    <tr key={item.id || item.userPaymentMethodId}>
                                        <td>#{item.id || item.userPaymentMethodId}</td>
                                        <td>
                                            <strong>{item.name}</strong>
                                        </td>
                                        <td>
                                            {/* Display first few fields */}
                                            {item.fields && item.fields.map((f, idx) => (
                                                <div key={idx} style={{ fontSize: '0.9em' }}>
                                                    <span style={{ color: '#6b7280' }}>{f.name}:</span> {f.value}
                                                </div>
                                            ))}
                                        </td>
                                        <td>
                                            {/* Raw fields debug or status */}
                                            <Badge color="green">Active</Badge>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>

            <AddPaymentMethodModal
                isOpen={modalOpen}
                onClose={() => setModalOpen(false)}
                onSuccess={handleSuccess}
            />
        </div>
    );
}
