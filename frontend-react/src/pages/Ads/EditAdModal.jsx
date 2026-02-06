import { useState, useEffect } from 'react';
import { toast } from 'react-toastify';
import { adsApi, accountsApi } from '../../api';
import { Modal } from '../../components/UI';

export default function EditAdModal({ isOpen, onClose, adId, onSuccess }) {
    const [loading, setLoading] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [adData, setAdData] = useState(null);
    const [paymentMethods, setPaymentMethods] = useState([]);
    const [selectedMethods, setSelectedMethods] = useState([]);

    // Form fields
    const [price, setPrice] = useState('');
    const [amount, setAmount] = useState('');
    const [minAmount, setMinAmount] = useState('');
    const [maxAmount, setMaxAmount] = useState('');

    useEffect(() => {
        if (isOpen && adId) {
            fetchData();
        }
    }, [isOpen, adId]);

    const fetchData = async () => {
        setLoading(true);
        try {
            // Fetch User Payment Methods locally (or from BingX via proxy if we want only active ones)
            // But we need the list of ALL available user methods to let them pick.
            const methodsResp = await accountsApi.getUserPaymentMethods();
            const mData = methodsResp.data;
            // Deduplicate methods based on ID
            const uniqueMethods = [];
            const seenIds = new Set();

            (mData.results || mData.result || (Array.isArray(mData) ? mData : [])).forEach(method => {
                // Prefer userPaymentMethodId as the unique ID for user methods
                const id = String(method.userPaymentMethodId || method.id);
                if (!seenIds.has(id)) {
                    seenIds.add(id);
                    uniqueMethods.push(method);
                }
            });

            // Fetch Ad Details from BingX
            const adResp = await adsApi.fetchBingxDetail(adId);
            const data = adResp.data.data;
            setAdData(data);

            // Populate form
            setPrice(data.price);
            setAmount(data.transaction_amount); // availableAmount
            setMinAmount(data.min_amount || '');
            setMaxAmount(data.max_amount || '');

            // Payment Methods specific to this Ad (IDs)
            let currentIDs = [];
            if (data.payment_methods && data.payment_methods.length > 0) {
                // data.payment_methods is list of integers or strings (User Payment Method IDs)
                // Map all of them to strings for multi-selection
                currentIDs = data.payment_methods.map(id => String(id));
                setSelectedMethods(currentIDs);
            } else {
                setSelectedMethods([]);
            }

            // Sort payment methods: Selected (initially) first
            const sortedMethods = [...uniqueMethods].sort((a, b) => {
                const idA = String(a.userPaymentMethodId || a.id);
                const idB = String(b.userPaymentMethodId || b.id);
                const isA = currentIDs.includes(idA);
                const isB = currentIDs.includes(idB);

                // If A is selected and B is not, A comes first
                if (isA && !isB) return -1;
                // If B is selected and A is not, B comes first
                if (!isA && isB) return 1;
                return 0;
            });
            setPaymentMethods(sortedMethods);

        } catch (error) {
            toast.error('Lỗi tải thông tin: ' + (error.response?.data?.error || error.message));
            onClose(); // Close if fail
        } finally {
            setLoading(false);
        }
    };

    const handleMethodToggle = (id) => {
        const strId = String(id);
        setSelectedMethods(prev => {
            if (prev.includes(strId)) {
                return prev.filter(m => m !== strId);
            } else {
                return [...prev, strId];
            }
        });
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (selectedMethods.length === 0) {
            toast.warning('Vui lòng chọn ít nhất 1 phương thức thanh toán');
            return;
        }

        setSubmitting(true);
        try {
            await adsApi.updateBingx(adId, {
                price: price,
                total_number: amount,
                min_amount: minAmount,
                max_amount: maxAmount,
                payment_methods: selectedMethods.map(Number),
                // Include other required fields from existing data
                payment_time_limit: adData.payment_time_limit,
                terms_desc: adData.terms_desc,
                auto_reply_msg: adData.auto_reply_msg
            });
            toast.success('Cập nhật quảng cáo thành công!');
            onSuccess();
        } catch (error) {
            toast.error('Lỗi lưu: ' + (error.response?.data?.error || error.message));
        } finally {
            setSubmitting(false);
        }
    };

    if (!isOpen) return null;

    return (
        <Modal isOpen={isOpen} onClose={onClose} title={`Sửa quảng cáo`}>
            {loading || !adData ? (
                <div className="text-center p-4">Đang tải thông tin từ BingX...</div>
            ) : (
                <form onSubmit={handleSubmit}>
                    <div className="form-group mb-3">
                        <label className="block mb-1 font-bold">Mã Quảng Cáo</label>
                        <div className="p-2 bg-gray-100 rounded">{adData.advert_no}</div>
                    </div>

                    {/* Hidden fields to preserve data for API */}
                    <div style={{ display: 'none' }}>
                        <input value={price} readOnly />
                        <input value={amount} readOnly />
                        <input value={minAmount} readOnly />
                        <input value={maxAmount} readOnly />
                    </div>

                    <div className="form-group mb-3">
                        <label className="block mb-2 font-bold">Phương thức thanh toán:</label>
                        <div className="payment-methods-list" style={{ maxHeight: '300px', overflowY: 'auto', border: '1px solid #ddd', borderRadius: '4px' }}>
                            {paymentMethods.length === 0 ? (
                                <div className="p-3 text-center text-gray-500">Chưa có phương thức thanh toán nào.</div>
                            ) : (
                                <table className="table table-hover mb-0" style={{ fontSize: '0.95rem', width: '100%' }}>
                                    <thead className="bg-light sticky-top" style={{ position: 'sticky', top: 0, zIndex: 1, backgroundColor: '#f8f9fa' }}>
                                        <tr>
                                            <th style={{ width: '50px', textAlign: 'center' }}>#</th>
                                            <th style={{ width: '100px' }}>ID</th>
                                            <th>Ngân hàng</th>
                                            <th>Chi tiết tài khoản</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {paymentMethods.map((method) => {
                                            const id = String(method.userPaymentMethodId || method.id);
                                            const isSelected = selectedMethods.includes(id);
                                            return (
                                                <tr
                                                    key={id}
                                                    onClick={() => handleMethodToggle(id)}
                                                    style={{
                                                        cursor: 'pointer',
                                                        backgroundColor: isSelected ? '#e6f7ff' : 'inherit'
                                                    }}
                                                >
                                                    <td className="text-center align-middle">
                                                        <input
                                                            type="checkbox"
                                                            name="paymentMethod"
                                                            checked={isSelected}
                                                            readOnly
                                                            style={{ cursor: 'pointer' }}
                                                        />
                                                    </td>
                                                    <td className="align-middle text-muted">
                                                        <small>#{method.id || id}</small>
                                                    </td>
                                                    <td className="align-middle">
                                                        <strong>{method.name}</strong>
                                                    </td>
                                                    <td className="align-middle">
                                                        {method.fields && method.fields.map((field, idx) => (
                                                            <div key={idx} className="text-muted small">
                                                                <span className="text-gray-500 mr-1">{field.name}:</span>
                                                                {field.value}
                                                            </div>
                                                        ))}
                                                    </td>
                                                </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                            )}
                        </div>
                    </div>

                    <div className="flex justify-end gap-3 mt-4 pt-4 border-t" style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', marginTop: '1rem', paddingTop: '1rem', borderTop: '1px solid #eee' }}>
                        <button type="button" className="btn btn-secondary" onClick={onClose}>
                            Hủy
                        </button>
                        <button type="submit" className="btn btn-primary" disabled={submitting}>
                            {submitting ? 'Đang lưu...' : 'Lưu thay đổi'}
                        </button>
                    </div>
                </form>
            )}
        </Modal>
    );
}
