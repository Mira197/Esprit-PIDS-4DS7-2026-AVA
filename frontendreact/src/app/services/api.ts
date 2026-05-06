const API_BASE_URL = 'http://localhost:8000/api';

export interface SearchFilters {
  role: string;
  specialty: string;
  budget: number;
  form: string;
  target: string;
  rating: string;
  mode: string;
  language: string;
}

export interface SearchRequest extends SearchFilters {
  query: string;
}

export const apiService = {
  resultCache: new Map<string, any>(),

  getStats: async () => {
    const response = await fetch(`${API_BASE_URL}/stats`);
    if (!response.ok) throw new Error('Failed to fetch stats');
    return response.json();
  },

  searchProducts: async (request: SearchRequest, options?: { forceFresh?: boolean }) => {
    const cacheKey = JSON.stringify(request);

    // If not forcing a fresh backend call, allow instant cache hit
    if (!options?.forceFresh && apiService.resultCache.has(cacheKey)) {
      console.log("[CACHE] Frontend instant hit for results");
      return apiService.resultCache.get(cacheKey);
    }

    // Always log the outbound payload when calling backend
    console.log('[SEARCH] calling backend', request);

    try {
      const response = await fetch(`${API_BASE_URL}/search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(request),
      });

      const data = await response.json();

      if (!response.ok) {
        // Capture FastAPI validation errors (422)
        if (response.status === 422) {
          console.error('[SEARCH] Validation error (422):', data);
          const details = data.detail || 'Validation error';
          const errorMsg = Array.isArray(details) 
            ? details.map((d: any) => `${d.loc?.join('.')} - ${d.msg}`).join('; ')
            : String(details);
          throw new Error(`Validation error: ${errorMsg}`);
        }
        throw new Error(`HTTP ${response.status}: ${data.detail || 'Search failed'}`);
      }

      // Log the backend response
      console.log('[SEARCH] backend response', data);

      // Cache only when not forcing a fresh request
      if (!options?.forceFresh) apiService.resultCache.set(cacheKey, data);
      return data;
    } catch (err) {
      console.error('[SEARCH] Request error:', err);
      throw err;
    }
  },

  processVoice: async (audioBlob: Blob, mode: string, role: string, history: any[], filters: any, currentResults: any[]) => {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');
    formData.append('audio_mime', audioBlob.type || 'audio/webm');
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

  processText: async (query: string, mode: string, role: string, history: any[], filters: any, currentResults: any[]) => {
    const response = await fetch(`${API_BASE_URL}/text/process`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query,
        mode,
        role,
        history,
        filters,
        current_results: currentResults
      }),
    });

    if (!response.ok) throw new Error('Text processing failed');
    return response.json();
  },

  exportPdf: async (results: any[], lang: string = 'fr') => {
    const response = await fetch(`${API_BASE_URL}/export/pdf`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ results, lang }),
    });


    if (!response.ok) throw new Error('Export failed');
    return response.blob();
  },

  exportPrescription: async (product: any, lang: string = 'fr') => {
    const response = await fetch(`${API_BASE_URL}/export-prescription`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product, lang })
    });
    if (!response.ok) throw new Error('Failed to export prescription');
    return response.blob();
  },

  submitFeedback: async (productName: string, isHelpful: boolean) => {
    const response = await fetch(`${API_BASE_URL}/feedback`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ product_name: productName, is_helpful: isHelpful }),
    });

    if (!response.ok) throw new Error('Feedback submission failed');
    return response.json();
  },

  exportCsv: async (results: any[]) => {
    const response = await fetch(`${API_BASE_URL}/export/csv`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ results }),
    });

    if (!response.ok) throw new Error('CSV Export failed');
    return response.blob();
  },

  exportJson: async (results: any[]) => {
    const response = await fetch(`${API_BASE_URL}/export/json`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ results }),
    });

    if (!response.ok) throw new Error('JSON Export failed');
    return response.blob();
  },

  getDailyReco: async (lang: string = "fr") => {
    const response = await fetch(`${API_BASE_URL}/daily-reco?lang=${lang}`);
    if (!response.ok) throw new Error('Failed to fetch daily recommendation');
    return response.json();
  },

  translate: async (text: string, target_lang: string) => {
    const response = await fetch(`${API_BASE_URL}/translate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, target_lang }),
    });
    if (!response.ok) throw new Error('Translation failed');
    return response.json();
  }
};
