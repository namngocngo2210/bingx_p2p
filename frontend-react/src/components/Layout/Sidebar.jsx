import { NavLink } from 'react-router-dom';
import './Sidebar.css';

const menuItems = [
    { path: '/', icon: 'fa-home', label: 'Dashboard' },
    { path: '/orders', icon: 'fa-list-alt', label: 'Quản lý lệnh' },
    { path: '/ads', icon: 'fa-bullhorn', label: 'Quản lý quảng cáo' },
    { path: '/payment-methods', icon: 'fa-credit-card', label: 'Phương thức thanh toán' },
    { path: '/transactions', icon: 'fa-exchange-alt', label: 'Quản lý giao dịch' },
    { path: '/accounts', icon: 'fa-cog', label: 'Cấu hình' },
];

export default function Sidebar({ isOpen, onClose }) {
    return (
        <>
            <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
                <div className="sidebar-logo">
                    <i className="fas fa-exchange-alt"></i>
                    <span>P2P Trading</span>
                </div>

                <ul className="nav-menu">
                    {menuItems.map((item) => (
                        <li key={item.path} className="nav-item">
                            <NavLink
                                to={item.path}
                                className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                                onClick={onClose}
                            >
                                <i className={`fas ${item.icon}`}></i>
                                <span>{item.label}</span>
                            </NavLink>
                        </li>
                    ))}
                </ul>
            </aside>

            {isOpen && <div className="sidebar-overlay" onClick={onClose}></div>}
        </>
    );
}
