import { useAuth } from '../../context/AuthContext';
import './Navbar.css';

export default function Navbar({ title, onMenuClick }) {
    const { user, logout } = useAuth();

    const handleLogout = () => {
        logout();
        window.location.href = '/login';
    };

    return (
        <nav className="navbar">
            <div className="navbar-left">
                <button className="mobile-menu-toggle" onClick={onMenuClick}>
                    <i className="fas fa-bars"></i>
                </button>
                <h1>{title}</h1>
            </div>
            <div className="navbar-right">
                <div className="user-info">
                    Xin chào, <strong>{user?.username || 'User'}</strong>
                </div>
                <button className="logout-btn" onClick={handleLogout} title="Đăng xuất">
                    <i className="fas fa-sign-out-alt"></i>
                </button>
            </div>
        </nav>
    );
}
