const API_BASE_URL = 'http://localhost:8000/api';

export interface SearchFilters {
  role: string;
  specialty: string;
  budget: number;
  form: string;
  target: string;
  rating: string;
}

export interface SearchRequest extends SearchFilters {
  query: string;
}

export const apiService = {
  getStats: async () => {
    const response = await fetch(`${API_BASE_URL}/stats`);
    if (!response.ok) throw new Error('Failed to fetch stats');
    return response.json();
  },

  searchProducts: async (request: SearchRequest) => {
    const response = await fetch(`${API_BASE_URL}/search`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    });
    if (!response.ok) throw new Error('Search failed');
    return response.json();
  },

  processVoice: async (audioBlob: Blob, mode: string, role: string, history: any[], filters: any, currentResults: any[]) => {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');
    formData.append('mode', mode);
    formData.append('role', role);
    formData.append('history', JSON.stringify(history));
    formData.append('filters', JSON.stringify(filters));
    formData.append('current_results', JSON.stringify(currentResults));

    const response = await fetch(`${API_BASE_URL}/voice/process`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) throw new Error('Voice processing failed');
    return response.json();
  },

  exportPdf: async (results: any[]) => {
    const response = await fetch(`${API_BASE_URL}/export/pdf`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ results }),
    });

    if (!response.ok) throw new Error('Export failed');
    return response.blob();
  },

  exportPrescription: async (product: any) => {
    const response = await fetch(`${API_BASE_URL}/export/prescription`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ product }),
    });

    if (!response.ok) throw new Error('Prescription export failed');
    return response.blob();
  }
};
