import api from './client';

export const adsApi = {
    // CRUD
    getAll: (params = {}) => api.get('/ads/', { params }),
    getById: (id) => api.get(`/ads/${id}/`),
    create: (data) => api.post('/ads/', data),
    update: (id, data) => api.put(`/ads/${id}/`, data),
    delete: (id) => api.delete(`/ads/${id}/`),

    // Actions
    toggleStatus: (id) => api.post(`/ads/${id}/toggle_status/`),
    updateStep: (id, step) => api.post(`/ads/${id}/update_step/`, { step }),
    updateTradeType: (id, tradeType) => api.post(`/ads/${id}/update_trade_type/`, { trade_type: tradeType }),

    // BingX Proxy
    fetchBingxDetail: (id) => api.get(`/ads/${id}/fetch_bingx_detail/`),
    updateBingx: (id, data) => api.post(`/ads/${id}/update_bingx/`, data),
};
