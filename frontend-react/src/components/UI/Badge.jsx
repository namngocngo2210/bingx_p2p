import './Badge.css';

const colorMap = {
    success: '#22c55e',
    warning: '#f59e0b',
    danger: '#ef4444',
    info: '#3b82f6',
    muted: '#9ca3af',
};

export default function Badge({ children, color = 'muted' }) {
    const bgColor = colorMap[color] || colorMap.muted;

    return (
        <span className="badge" style={{ backgroundColor: bgColor }}>
            {children}
        </span>
    );
}
