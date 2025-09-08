// API Response Types
export interface ApiResponse<T = unknown> {
  success: boolean;
  data?: T;
  message?: string;
  error?: string;
}

// Job Status Types
export type JobStatus = 'pending' | 'running' | 'completed' | 'failed';

export interface JobRequestData {
  forecastType: 'product' | 'shop_percentage';
  dataPath: string;
  goodsCode: string;
  goodsName?: string;
  category?: string;
  originalPrice?: number;
  salePrice?: number;
  discountRate?: number;
  promotionPeriod: string;
  historyDays?: number;
}

export interface Job {
  job_id: string;
  status: JobStatus;
  request_data: JobRequestData;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  result: ForecastResult | null;
  error: string | null;
}

// Forecast Types
export interface DailyForecast {
  date: string;
  sales: number;
}

export interface ShopPercentage {
  shop_code: string;
  shop_name: string;
  predicted_percentage: number;
  city: string;
}

export interface ProductForecastResult {
  total_forecast: number;
  confidence_level?: string;
  forecast?: DailyForecast[];
  daily_forecasts?: Record<string, number>; // Legacy format
}

export interface ShopPercentageForecastResult {
  shop_percentages: ShopPercentage[] | Record<string, ShopPercentage>;
  total_percentage?: number;
}

export interface HistoricalDataPoint {
  date: string;
  sales: number;
  type: 'historical';
  is_promotion?: boolean;
}

export interface ForecastResult {
  forecast_type: 'product' | 'shop_percentage';
  goods_code: string;
  goods_name?: string;
  category?: string;
  original_price?: number;
  sale_price?: number;
  discount_rate?: number;
  promotion_period: string;
  data_points_used?: number;
  shop_count?: number;
  forecast_result: ProductForecastResult | ShopPercentageForecastResult;
  historical_data?: HistoricalDataPoint[];
  raw_response?: string;
  raw_prompt?: string;
}

// API Request Types
export interface ProductForecastRequest {
  data_path: string;
  goods_code: string;
  goods_name?: string;
  category?: string;
  original_price?: number;
  sale_price?: number;
  discount_rate?: number;
  promotion_period: string;
  forecast_type: 'product';
  history_days?: number;
}

export interface ShopPercentageForecastRequest {
  data_path: string;
  goods_code: string;
  promotion_period: string;
}

// Component Props Types
export interface ForecastFormProps {
  onSubmit: (formData: JobRequestData) => Promise<void>;
  loading: boolean;
}

export interface JobStatusProps {
  jobs: Job[];
  activeJob: Job | null;
  onJobSelect: (job: Job) => void;
  onJobDelete: (jobId: string) => Promise<void>;
}

export interface ForecastResultsProps {
  job: Job | null;
}

// Form Data Types
export interface ForecastFormData {
  forecastType: 'product' | 'shop_percentage';
  dataPath: string;
  goodsCode: string;
  goodsName?: string;
  promotionPeriod: [moment.Moment, moment.Moment] | null;
}

// Chart Data Types
export interface ChartDataPoint {
  date: string;
  forecast?: number;
  historical?: number;
  sales?: number; // For backward compatibility
}

export interface TimeSeriesDataPoint {
  date: string;
  historical?: number;
  forecast?: number;
  type: 'historical' | 'forecast';
  is_promotion?: boolean;
}

export interface PieChartDataPoint {
  name: string;
  value: number;
  color: string;
}

export interface TableShopData {
  key: number;
  shopCode: string;
  shopName: string;
  percentage: number;
  city: string;
}

// Storage Management Types
export interface StorageInfo {
  storage_dir: string;
  jobs_file: string;
  total_jobs: number;
  status_counts: Record<string, number>;
  file_size_bytes: number;
  last_modified: string | null;
}

export interface CleanupResult {
  message: string;
  deleted_count: number;
  remaining_jobs: number;
}

// API Service Types
export interface ForecastApiService {
  submitProductForecast: (data: ProductForecastRequest) => Promise<{ job_id: string }>;
  submitShopPercentageForecast: (data: ShopPercentageForecastRequest) => Promise<{ job_id: string }>;
  getJobStatus: (jobId: string) => Promise<Job>;
  listJobs: () => Promise<Job[]>;
  deleteJob: (jobId: string) => Promise<void>;
  healthCheck: () => Promise<{ status: string; message: string }>;
  analyzeDataFile: (dataFile: string) => Promise<DataFileAnalysis>;
  getStorageInfo: () => Promise<StorageInfo>;
  cleanupOldJobs: (daysToKeep?: number) => Promise<CleanupResult>;
}

// Error Types
export interface ApiError {
  message: string;
  status?: number;
  code?: string;
}

// Utility Types
export type ForecastType = 'product' | 'shop_percentage';

export interface DataFile {
  name: string;
  size?: number;
  lastModified?: string;
}

export interface ProductInfo {
  goods_code: string;
  goods_name: string;
  category?: string;
  org_prc?: number;
  sale_price?: number;
  discount?: number;
  price_range?: {
    org_prc_min?: number;
    org_prc_max?: number;
    sale_price_min?: number;
    sale_price_max?: number;
  };
}

export interface DataFileAnalysis {
  data_file: string;
  total_records: number;
  unique_products: ProductInfo[];
  date_range: {
    start: string;
    end: string;
  };
}

// Constants
export const FORECAST_TYPES = {
  PRODUCT: 'product' as const,
  SHOP_PERCENTAGE: 'shop_percentage' as const,
} as const;

export const JOB_STATUSES = {
  PENDING: 'pending' as const,
  RUNNING: 'running' as const,
  COMPLETED: 'completed' as const,
  FAILED: 'failed' as const,
} as const;