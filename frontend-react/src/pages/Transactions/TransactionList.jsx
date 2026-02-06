import { useEffect } from 'react';
import { useOutletContext } from 'react-router-dom';
import { Card } from '../../components/UI';
import './Transactions.css';

export default function TransactionList() {
    const { setPageTitle } = useOutletContext();

    useEffect(() => {
        setPageTitle('Quản lý giao dịch');
    }, [setPageTitle]);

    // Note: Transactions API not implemented in this version
    // This is a placeholder page

    return (
        <div className="transactions-page">
            <div className="page-header">
                <h2 className="page-title">Lịch sử giao dịch</h2>
                <p className="page-subtitle">Theo dõi các giao dịch ngân hàng</p>
            </div>

            <Card>
                <div className="empty-text">
                    <i className="fas fa-info-circle" style={{ marginRight: '0.5rem' }}></i>
                    Tính năng quản lý giao dịch sẽ được cập nhật trong phiên bản tiếp theo.
                </div>
            </Card>
        </div>
    );
}
