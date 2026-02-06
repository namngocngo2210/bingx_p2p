import { useState, useEffect } from 'react';
import { toast } from 'react-toastify';
import { accountsApi } from '../../api/accounts';
import { Modal } from '../../components/UI';

export default function AddPaymentMethodModal({ isOpen, onClose, onSuccess }) {
    const [systemMethods, setSystemMethods] = useState([]);
    const [selectedMethodId, setSelectedMethodId] = useState('');
    const [formData, setFormData] = useState({}); // Stores dynamic field values: { fieldId: value }
    const [loading, setLoading] = useState(false);
    const [submitting, setSubmitting] = useState(false);

    useEffect(() => {
        if (isOpen) {
            fetchSystemMethods();
            setFormData({});
            setSelectedMethodId('');
        }
    }, [isOpen]);

    const fetchSystemMethods = async () => {
        try {
            setLoading(true);
            const response = await accountsApi.getSystemPaymentMethods();
            // Data format: { result: [ { id, name, fieldConfigs: [...] } ] }
            const list = response.data.result || [];
            // Filter only supported ones if needed, or show all
            setSystemMethods(list);
        } catch (error) {
            toast.error('Lỗi tải danh sách ngân hàng: ' + (error.response?.data?.error || error.message));
        } finally {
            setLoading(false);
        }
    };

    const getSelectedMethodConfig = () => {
        return systemMethods.find(m => String(m.id) === String(selectedMethodId));
    };

    const handleFieldChange = (fieldId, value) => {
        setFormData(prev => ({ ...prev, [fieldId]: value }));
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!selectedMethodId) {
            toast.warning('Vui lòng chọn loại tài khoản');
            return;
        }

        const config = getSelectedMethodConfig();
        if (!config) return;

        // Validation based on fieldConfigs
        const fieldsPayload = [];
        for (const field of config.fieldConfigs) {
            const val = formData[field.id] || '';
            if (field.required === 1 && !val.trim()) {
                toast.warning(`Vui lòng nhập ${field.name}`);
                return;
            }
            fieldsPayload.push({
                id: field.id,
                value: val
            });
        }

        try {
            setSubmitting(true);
            await accountsApi.addUserPaymentMethod({
                paymentMethodId: Number(selectedMethodId),
                fields: fieldsPayload
            });
            toast.success('Thêm thành công!');
            onSuccess();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        } finally {
            setSubmitting(false);
        }
    };

    const selectedConfig = getSelectedMethodConfig();

    return (
        <Modal isOpen={isOpen} onClose={onClose} title="Thêm tài khoản nhận tiền">
            <div className="add-method-form">
                {loading ? (
                    <div>Đang tải cấu hình...</div>
                ) : (
                    <form onSubmit={handleSubmit}>
                        <div className="form-group" style={{ marginBottom: '1rem' }}>
                            <label style={{ display: 'block', marginBottom: '0.5rem' }}>Loại tài khoản / Ngân hàng:</label>
                            <select
                                className="form-control"
                                value={selectedMethodId}
                                onChange={(e) => {
                                    setSelectedMethodId(e.target.value);
                                    setFormData({}); // Reset fields when type changes
                                }}
                                style={{ width: '100%', padding: '0.5rem' }}
                            >
                                <option value="">-- Chọn --</option>
                                {systemMethods.map(m => (
                                    <option key={m.id} value={m.id}>{m.name}</option>
                                ))}
                            </select>
                        </div>

                        {selectedConfig && (
                            <div className="dynamic-fields">
                                {selectedConfig.fieldConfigs.map(field => (
                                    <div key={field.id} className="form-group" style={{ marginBottom: '1rem' }}>
                                        <label style={{ display: 'block', marginBottom: '0.5rem' }}>
                                            {field.name} {field.required === 1 && <span style={{ color: 'red' }}>*</span>}
                                        </label>
                                        <input
                                            type="text"
                                            className="form-control"
                                            value={formData[field.id] || ''}
                                            onChange={(e) => handleFieldChange(field.id, e.target.value)}
                                            placeholder={`Nhập ${field.name}`}
                                            maxLength={field.lengthLimit}
                                            style={{ width: '100%', padding: '0.5rem' }}
                                        />
                                    </div>
                                ))}
                            </div>
                        )}

                        <div className="form-actions" style={{ marginTop: '1.5rem', textAlign: 'right' }}>
                            <button
                                type="button"
                                className="btn btn-secondary"
                                onClick={onClose}
                                style={{ marginRight: '0.5rem' }}
                            >
                                Hủy
                            </button>
                            <button
                                type="submit"
                                className="btn btn-primary"
                                disabled={submitting || !selectedMethodId}
                            >
                                {submitting ? 'Đang lưu...' : 'Lưu lại'}
                            </button>
                        </div>
                    </form>
                )}
            </div>
        </Modal>
    );
}
