import api from './client';

export const accountsApi = {
    // Accounts CRUD
    getAll: () => api.get('/accounts/'),
    getById: (id) => api.get(`/accounts/${id}/`),
    create: (data) => api.post('/accounts/', data),
    update: (id, data) => api.put(`/accounts/${id}/`, data),
    delete: (id) => api.delete(`/accounts/${id}/`),

    // Platforms
    getPlatforms: () => api.get('/platforms/'),

    // System Config
    getSystemConfig: () => api.get('/system-config/'),
    updateSystemConfig: (data) => api.put('/system-config/1/', data),

    // Backend Config JSON
    getConfig: () => api.get('/config/'),
    saveConfig: (config) => api.post('/config/', { config }),

    // Payment Methods
    getSystemPaymentMethods: () => api.get('/payment-methods/system/'),
    getUserPaymentMethods: () => api.get('/payment-methods/user/'),
    addUserPaymentMethod: (data) => api.post('/payment-methods/add/', data),
};
