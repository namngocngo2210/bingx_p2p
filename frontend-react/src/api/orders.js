import api from './client';

export const ordersApi = {
    // List with filters
    getAll: (params = {}) => api.get('/orders/', { params }),

    // Detail by order number
    getById: (orderNo) => api.get(`/orders/${orderNo}/`),

    // Actions
    confirm: (orderNo) => api.post(`/orders/${orderNo}/confirm/`),
    modifyStatus: (orderNo, action) => api.post(`/orders/${orderNo}/modify-status/${action}/`),
};
