import api from './client';

export const dashboardApi = {
    getStats: (accountId) => api.get(`/dashboard/?account_id=${accountId}`),
};
