import { createContext, useContext, useState, useEffect } from 'react';
import { authApi } from '../api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        // Check if user is already logged in
        const token = localStorage.getItem('access_token');
        if (token) {
            // For now, just set a simple user object
            // In a real app, you'd decode the JWT or fetch user info
            setUser({ authenticated: true });
        }
        setLoading(false);
    }, []);

    const login = async (username, password) => {
        const data = await authApi.login(username, password);
        authApi.setTokens(data.access, data.refresh);
        setUser({ username, authenticated: true });
        return data;
    };

    const logout = () => {
        authApi.logout();
        setUser(null);
    };

    const value = {
        user,
        login,
        logout,
        isAuthenticated: !!user,
        loading,
    };

    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
    const context = useContext(AuthContext);
    if (!context) {
        throw new Error('useAuth must be used within an AuthProvider');
    }
    return context;
}
