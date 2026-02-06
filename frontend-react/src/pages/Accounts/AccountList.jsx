import { useState, useEffect } from 'react';
import { useOutletContext } from 'react-router-dom';
import { toast } from 'react-toastify';
import { accountsApi } from '../../api';
import { Card, Badge, Modal } from '../../components/UI';
import './Accounts.css';

export default function AccountList() {
    const { setPageTitle } = useOutletContext();
    const [accounts, setAccounts] = useState([]);
    const [platforms, setPlatforms] = useState([]);
    const [loading, setLoading] = useState(true);
    const [modalOpen, setModalOpen] = useState(false);
    const [editingAccount, setEditingAccount] = useState(null);
    const [formData, setFormData] = useState({
        label: '',
        platform: '',
        api_key: '',
        secret_key: '',
    });
    const [systemConfig, setSystemConfig] = useState({
        url_transaction: '',
        prefix_content: '',
        unlock_delay: 60,
        max_unlock_amount: 0,
    });
    const [backendConfig, setBackendConfig] = useState('');
    const [submitting, setSubmitting] = useState(false);
    const [configSubmitting, setConfigSubmitting] = useState(false);
    const [backendConfigSubmitting, setBackendConfigSubmitting] = useState(false);

    // ... existing code (handleCreateOrUpdate) ...
    const handleCreateOrUpdate = async (e) => {
        e.preventDefault();
        setSubmitting(true);
        try {
            if (editingAccount) {
                await accountsApi.update(editingAccount.id, formData);
            } else {
                await accountsApi.create(formData);
            }
            setModalOpen(false);
            setFormData({ label: '', platform: '', api_key: '', secret_key: '' });
            setEditingAccount(null);
            fetchAccounts();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        } finally {
            setSubmitting(false);
        }
    };

    // ... existing code (handleSaveSystemConfig) ...
    const handleSaveSystemConfig = async (e) => {
        e.preventDefault();
        setConfigSubmitting(true);
        try {
            await accountsApi.updateSystemConfig(systemConfig);
            toast.success('Đã lưu cấu hình!');
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        } finally {
            setConfigSubmitting(false);
        }
    };

    // ... existing code (handleSaveBackendConfig) ...
    const handleSaveBackendConfig = async () => {
        setBackendConfigSubmitting(true);
        try {
            const config = JSON.parse(backendConfig);
            await accountsApi.saveConfig(config);
            toast.success('Đã lưu config!');
        } catch (error) {
            if (error instanceof SyntaxError) {
                toast.error('JSON không hợp lệ!');
            } else {
                toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
            }
        } finally {
            setBackendConfigSubmitting(false);
        }
    };




    useEffect(() => {
        setPageTitle('Cấu hình');
    }, [setPageTitle]);

    const fetchAccounts = async () => {
        try {
            const response = await accountsApi.getAll();
            setAccounts(response.data.results || response.data || []);
        } catch (error) {
            console.error('Error fetching accounts:', error);
        } finally {
            setLoading(false);
        }
    };

    const fetchPlatforms = async () => {
        try {
            const response = await accountsApi.getPlatforms();
            setPlatforms(response.data.results || response.data || []);
        } catch (error) {
            console.error('Error fetching platforms:', error);
        }
    };

    const fetchSystemConfig = async () => {
        try {
            const response = await accountsApi.getSystemConfig();
            const data = response.data.results?.[0] || response.data;
            if (data) {
                setSystemConfig({
                    url_transaction: data.url_transaction || '',
                    prefix_content: data.prefix_content || '',
                    unlock_delay: data.unlock_delay || 60,
                    max_unlock_amount: data.max_unlock_amount || 0,
                });
            }
        } catch (error) {
            console.error('Error fetching system config:', error);
        }
    };

    const fetchBackendConfig = async () => {
        try {
            const response = await accountsApi.getConfig();
            setBackendConfig(JSON.stringify(response.data.config, null, 2));
        } catch (error) {
            console.error('Error fetching backend config:', error);
        }
    };

    useEffect(() => {
        fetchAccounts();
        fetchPlatforms();
        fetchSystemConfig();
        fetchBackendConfig();
    }, []);



    const handleEdit = (account) => {
        setEditingAccount(account);
        setFormData({
            label: account.label || '',
            platform: account.platform,
            api_key: '',
            secret_key: '',
        });
        setModalOpen(true);
    };

    const handleDelete = async (id) => {
        if (!confirm('Bạn có chắc muốn xóa tài khoản này?')) return;
        try {
            await accountsApi.delete(id);
            toast.success('Đã xóa tài khoản!');
            fetchAccounts();
        } catch (error) {
            toast.error('Lỗi: ' + (error.response?.data?.error || error.message));
        }
    };



    return (
        <div className="accounts-page">
            <div className="page-header">
                <div>
                    <h2 className="page-title">API Keys</h2>
                    <p className="page-subtitle">Quản lý các tài khoản kết nối sàn giao dịch</p>
                </div>
                <button className="btn btn-primary" onClick={() => { setEditingAccount(null); setFormData({ label: '', platform: '', api_key: '', secret_key: '' }); setModalOpen(true); }}>
                    <i className="fas fa-plus"></i> Thêm
                </button>
            </div>


            {/* Accounts Table */}
            <Card style={{ marginBottom: '1.5rem' }}>
                {loading ? (
                    <div className="loading-text">Đang tải...</div>
                ) : accounts.length === 0 ? (
                    <div className="empty-text">Chưa có tài khoản nào.</div>
                ) : (
                    <div className="table-responsive">
                        <table className="table">
                            <thead>
                                <tr>
                                    <th>Tên</th>
                                    <th>Sàn</th>
                                    <th>API Key</th>
                                    <th>Trạng thái</th>
                                    <th>Ngày tạo</th>
                                    <th></th>
                                </tr>
                            </thead>
                            <tbody>
                                {accounts.map((acc) => (
                                    <tr key={acc.id}>
                                        <td data-label="Tên"><strong>{acc.label || 'Không tên'}</strong></td>
                                        <td data-label="Sàn">{acc.platform_name}</td>
                                        <td data-label="API Key"><code>********</code></td>
                                        <td data-label="Trạng thái">
                                            <Badge color={acc.is_active ? 'success' : 'muted'}>
                                                {acc.is_active ? 'Hoạt động' : 'Tắt'}
                                            </Badge>
                                        </td>
                                        <td data-label="Ngày tạo">{acc.created_at_formatted}</td>
                                        <td data-label="Thao tác">
                                            <div className="actions">
                                                <button className="btn btn-sm btn-info" onClick={() => handleEdit(acc)}>Sửa</button>
                                                <button className="btn btn-sm btn-danger" onClick={() => handleDelete(acc.id)}>Xóa</button>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>

            {/* System Config */}
            <Card style={{ marginBottom: '1.5rem' }}>
                <div className="card-header-flex">
                    <h3 style={{ margin: 0, fontSize: '1rem' }}>Cấu hình hệ thống</h3>
                    <button type="button" className="btn btn-primary" onClick={handleSaveSystemConfig} disabled={configSubmitting}>
                        <i className="fas fa-save"></i> {configSubmitting ? 'Đang lưu...' : 'Lưu'}
                    </button>
                </div>
                <form onSubmit={handleSaveSystemConfig}>
                    <div className="config-grid">
                        <div className="form-group">
                            <label>URL Transaction</label>
                            <input
                                type="text"
                                value={systemConfig.url_transaction}
                                onChange={(e) => setSystemConfig({ ...systemConfig, url_transaction: e.target.value })}
                                placeholder="https://api.example.com/..."
                            />
                        </div>
                        <div className="form-group">
                            <label>Prefix nội dung</label>
                            <input
                                type="text"
                                value={systemConfig.prefix_content}
                                onChange={(e) => setSystemConfig({ ...systemConfig, prefix_content: e.target.value })}
                                placeholder="VD: GD"
                            />
                        </div>
                        <div className="form-group">
                            <label>Thời gian mở khóa (giây)</label>
                            <input
                                type="number"
                                value={systemConfig.unlock_delay}
                                onChange={(e) => setSystemConfig({ ...systemConfig, unlock_delay: parseInt(e.target.value) || 0 })}
                                min="0"
                            />
                        </div>
                        <div className="form-group">
                            <label>Số tiền tối đa mở khóa (VND)</label>
                            <input
                                type="number"
                                value={systemConfig.max_unlock_amount}
                                onChange={(e) => setSystemConfig({ ...systemConfig, max_unlock_amount: parseInt(e.target.value) || 0 })}
                                min="0"
                            />
                        </div>
                    </div>
                </form>
            </Card>

            {/* Backend Config JSON */}
            <Card>
                <div className="card-header-flex">
                    <h3 style={{ margin: 0, fontSize: '1rem' }}>Backend Config</h3>
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                        <button className="btn btn-secondary" onClick={fetchBackendConfig}>
                            <i className="fas fa-sync"></i> Tải lại
                        </button>
                        <button className="btn btn-primary" onClick={handleSaveBackendConfig} disabled={backendConfigSubmitting}>
                            <i className="fas fa-save"></i> {backendConfigSubmitting ? 'Đang lưu...' : 'Lưu'}
                        </button>
                    </div>
                </div>
                <textarea
                    value={backendConfig}
                    onChange={(e) => setBackendConfig(e.target.value)}
                    style={{ width: '100%', minHeight: '300px', fontFamily: 'monospace', fontSize: '0.875rem', padding: '1rem', border: '1px solid #d1d5db', borderRadius: '0.375rem', background: '#f9fafb' }}
                />
            </Card>

            {/* Create/Edit Modal */}
            <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title={editingAccount ? 'Sửa tài khoản' : 'Thêm tài khoản'}>
                <form onSubmit={handleCreateOrUpdate}>
                    <div className="form-group">
                        <label>Tên tài khoản</label>
                        <input
                            type="text"
                            value={formData.label}
                            onChange={(e) => setFormData({ ...formData, label: e.target.value })}
                            placeholder="VD: BingX Main"
                        />
                    </div>
                    <div className="form-group">
                        <label>Sàn giao dịch</label>
                        <select
                            value={formData.platform}
                            onChange={(e) => setFormData({ ...formData, platform: e.target.value })}
                            required
                        >
                            <option value="">Chọn sàn</option>
                            {platforms.map((p) => (
                                <option key={p.id} value={p.id}>{p.name}</option>
                            ))}
                        </select>
                    </div>
                    <div className="form-group">
                        <label>API Key</label>
                        <input
                            type="text"
                            value={formData.api_key}
                            onChange={(e) => setFormData({ ...formData, api_key: e.target.value })}
                            placeholder={editingAccount ? 'Để trống nếu không thay đổi' : 'Nhập API Key'}
                            required={!editingAccount}
                        />
                    </div>
                    <div className="form-group">
                        <label>Secret Key</label>
                        <input
                            type="password"
                            value={formData.secret_key}
                            onChange={(e) => setFormData({ ...formData, secret_key: e.target.value })}
                            placeholder={editingAccount ? 'Để trống nếu không thay đổi' : 'Nhập Secret Key'}
                            required={!editingAccount}
                        />
                    </div>
                    <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={submitting}>
                        {submitting ? 'Đang xử lý...' : (editingAccount ? 'Cập nhật' : 'Thêm tài khoản')}
                    </button>
                </form>
            </Modal>
        </div>
    );
}
