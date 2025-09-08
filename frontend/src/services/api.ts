import axios, { AxiosInstance, AxiosResponse } from 'axios';
import type {
  ForecastApiService,
  ProductForecastRequest,
  ShopPercentageForecastRequest,
  Job,
  ApiError,
  DataFileAnalysis,
  StorageInfo,
  CleanupResult
} from '../types';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor
apiClient.interceptors.request.use(
  (config) => {
    console.log('API Request:', config.method?.toUpperCase(), config.url);
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor
apiClient.interceptors.response.use(
  (response: AxiosResponse) => {
    console.log('API Response:', response.status, response.config.url);
    return response;
  },
  (error) => {
    console.error('API Error:', error.response?.status, error.config?.url, error.message);
    
    // Create a standardized error object
    const apiError: ApiError = {
      message: error.response?.data?.message || error.message || 'Unknown error occurred',
      status: error.response?.status,
      code: error.response?.data?.code || error.code
    };
    
    return Promise.reject(apiError);
  }
);

export const forecastApi: ForecastApiService = {
  // Submit product forecast
  submitProductForecast: async (data: ProductForecastRequest): Promise<{ job_id: string }> => {
    const response = await apiClient.post<{ job_id: string }>('/forecast/product', data);
    return response.data;
  },

  // Submit shop percentage forecast
  submitShopPercentageForecast: async (data: ShopPercentageForecastRequest): Promise<{ job_id: string }> => {
    const response = await apiClient.post<{ job_id: string }>('/forecast/shop-percentage', data);
    return response.data;
  },

  // Get job status
  getJobStatus: async (jobId: string): Promise<Job> => {
    const response = await apiClient.get<Job>(`/jobs/${jobId}`);
    return response.data;
  },

  // List all jobs
  listJobs: async (): Promise<Job[]> => {
    const response = await apiClient.get<Job[]>('/jobs');
    return response.data;
  },

  // Delete job
  deleteJob: async (jobId: string): Promise<void> => {
    await apiClient.delete(`/jobs/${jobId}`);
  },

  // Health check
  healthCheck: async (): Promise<{ status: string; message: string }> => {
    const response = await apiClient.get<{ status: string; message: string }>('/');
    return response.data;
  },

  // Analyze data file to get unique product codes
  analyzeDataFile: async (dataFile: string): Promise<DataFileAnalysis> => {
    const response = await apiClient.get<DataFileAnalysis>(`/analyze-data-file/${encodeURIComponent(dataFile)}`);
    return response.data;
  },

  // Get storage information
  getStorageInfo: async (): Promise<StorageInfo> => {
    const response = await apiClient.get<StorageInfo>('/jobs/storage/info');
    return response.data;
  },

  // Cleanup old jobs
  cleanupOldJobs: async (daysToKeep: number = 30): Promise<CleanupResult> => {
    const response = await apiClient.post<CleanupResult>(`/jobs/storage/cleanup?days_to_keep=${daysToKeep}`);
    return response.data;
  }
};

export default apiClient;