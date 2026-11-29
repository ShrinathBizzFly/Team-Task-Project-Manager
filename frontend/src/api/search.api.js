import { api } from './client.js';

export async function searchRecords({ q, type = 'all', page = 1, limit = 10, signal }) {
  const response = await api.get('/search', {
    params: { q, type, page, limit },
    signal,
  });
  return response.data;
}

export function searchErrorMessage(error) {
  const status = error.response?.status;
  if (status === 401) return 'Your session has expired. Please sign in again.';
  if (status === 403) return 'You do not have permission to search these records.';
  if (status === 404) return 'The search endpoint is unavailable. Restart the TeamSpace backend and try again.';
  if (status === 422) {
    const detail = error.response?.data?.detail;
    return typeof detail === 'string' ? detail : 'Enter a valid search query of at least two characters.';
  }
  if (status >= 500) return 'Search is temporarily unavailable. Please try again.';
  if (!error.response) return 'Unable to connect to the TeamSpace API. Check that the backend is running.';
  return 'Unable to search right now. Please try again.';
}
