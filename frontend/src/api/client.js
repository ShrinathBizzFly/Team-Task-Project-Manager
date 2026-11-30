import axios from 'axios';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || (import.meta.env.DEV
    ? 'http://localhost:8000/api/v1'
    : 'https://team-task-project-manager.onrender.com/api/v1'),
  timeout: 15000,
});

api.interceptors.request.use(config => {
  const token = localStorage.getItem('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(response => {
  // Notify the shared header as soon as committed business writes complete.
  if (response.config.method && response.config.method.toLowerCase() !== 'get') {
    window.dispatchEvent(new Event('notifications:refresh'));
  }
  return response;
}, error => {
  if (error.response?.status === 401) {
    localStorage.removeItem('access_token');
    if (window.location.pathname !== '/login') window.location.assign('/login');
  }
  return Promise.reject(error);
});
