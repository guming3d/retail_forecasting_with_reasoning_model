export interface Translations {
  // Common
  loading: string;
  error: string;
  success: string;
  warning: string;
  confirm: string;
  cancel: string;
  yes: string;
  no: string;
  delete: string;
  view: string;
  submit: string;
  reset: string;
  
  // Job Status
  forecastJobs: string;
  pending: string;
  running: string;
  completed: string;
  failed: string;
  noForecastJobs: string;
  productForecast: string;
  shopPercentage: string;
  jobId: string;
  product: string;
  period: string;
  created: string;
  started: string;
  duration: string;
  notStarted: string;
  deleteJobConfirm: string;
  deleteJob: string;
  viewResults: string;
  
  // Forecast Form
  forecastConfiguration: string;
  createNewForecast: string;
  forecastType: string;
  dataPath: string;
  dataFile: string;
  goodsCode: string;
  goodsName: string;
  category: string;
  originalPrice: string;
  salePrice: string;
  discountRate: string;
  promotionPeriod: string;
  submitForecast: string;
  resetForm: string;
  
  // Form validation messages
  pleaseSelectDataFile: string;
  pleaseSelectProductCode: string;
  pleaseSelectPromotionPeriod: string;
  
  // Form placeholders
  selectDataFile: string;
  selectProductCode: string;
  selectDataFileFirst: string;
  selectPromotionPeriod: string;
  
  // Auto-filled form labels
  productNameAutoFilled: string;
  productCategoryAutoFilled: string;
  originalPriceAutoFilled: string;
  salePriceAutoFilled: string;
  discountRateAutoCalculated: string;
  
  // Form placeholders for auto-filled fields
  productNamePlaceholder: string;
  categoryPlaceholder: string;
  originalPricePlaceholder: string;
  salePricePlaceholder: string;
  discountPercentagePlaceholder: string;
  
  // Date placeholders
  startDate: string;
  endDate: string;
  
  // Button text
  submitting: string;
  startForecast: string;
  
  // Messages
  forecastSubmittedSuccess: string;
  forecastSubmittedError: string;
  loadJobsError: string;
  updateJobError: string;
  
  // Time
  startedAgo: string;
  
  // Footer
  version: string;
  allRightsReserved: string;
  poweredByAzure: string;
  
  // Language
  language: string;
  english: string;
  chinese: string;
  
  // Tabs
  newForecast: string;
  jobStatus: string;
  results: string;
  
  // Results
  noJobSelected: string;
  jobNotCompleted: string;
  jobStillProcessing: string;
  noResultsAvailable: string;
  jobCompletedNoResults: string;
  totalForecast: string;
  avgDailySales: string;
  peakSalesDay: string;
  summary: string;
  charts: string;
  detailedData: string;
  forecastResults: string;
  timeSeries: string;
  dailyChart: string;
  dailyDetails: string;
  rawData: string;
  distribution: string;
  topShops: string;
  shopDetails: string;
  exportResults: string;
}

export const translations: Record<'en' | 'zh', Translations> = {
  en: {
    // Common
    loading: 'Loading',
    error: 'Error',
    success: 'Success',
    warning: 'Warning',
    confirm: 'Confirm',
    cancel: 'Cancel',
    yes: 'Yes',
    no: 'No',
    delete: 'Delete',
    view: 'View',
    submit: 'Submit',
    reset: 'Reset',
    
    // Job Status
    forecastJobs: 'Forecast Jobs',
    pending: 'Pending',
    running: 'Running',
    completed: 'Completed',
    failed: 'Failed',
    noForecastJobs: 'No forecast jobs yet',
    productForecast: 'Product Forecast',
    shopPercentage: 'Shop Percentage',
    jobId: 'Job ID',
    product: 'Product',
    period: 'Period',
    created: 'Created',
    started: 'Started',
    duration: 'Model Calculation Time',
    notStarted: 'Not started',
    deleteJobConfirm: 'Are you sure you want to delete this job?',
    deleteJob: 'Delete Job',
    viewResults: 'View Results',
    
    // Forecast Form
    forecastConfiguration: 'Forecast Configuration',
    createNewForecast: 'Create New Forecast',
    forecastType: 'Forecast Type',
    dataPath: 'Data Path',
    dataFile: 'Data File',
    goodsCode: 'Goods Code',
    goodsName: 'Goods Name',
    category: 'Category',
    originalPrice: 'Original Price',
    salePrice: 'Sale Price',
    discountRate: 'Discount Rate',
    promotionPeriod: 'Promotion Period',
    submitForecast: 'Submit Forecast',
    resetForm: 'Reset Form',
    
    // Form validation messages
    pleaseSelectDataFile: 'Please select data file',
    pleaseSelectProductCode: 'Please select product code',
    pleaseSelectPromotionPeriod: 'Please select promotion period',
    
    // Form placeholders
    selectDataFile: 'Select data file',
    selectProductCode: 'Select product code',
    selectDataFileFirst: 'Select data file first',
    selectPromotionPeriod: 'Select promotion period',
    
    // Auto-filled form labels
    productNameAutoFilled: 'Product Name (Auto-filled)',
    productCategoryAutoFilled: 'Product Category (Auto-filled)',
    originalPriceAutoFilled: 'Original Price (Auto-filled)',
    salePriceAutoFilled: 'Sale Price (Auto-filled)',
    discountRateAutoCalculated: 'Discount Rate (Auto-calculated)',
    
    // Form placeholders for auto-filled fields
    productNamePlaceholder: 'Product name will be automatically filled when you select a product code',
    categoryPlaceholder: 'Category will be automatically filled from data file',
    originalPricePlaceholder: 'Original price from data file',
    salePricePlaceholder: 'Sale price from data file',
    discountPercentagePlaceholder: 'Discount percentage calculated automatically',
    
    // Date placeholders
    startDate: 'Start Date',
    endDate: 'End Date',
    
    // Button text
    submitting: 'Submitting...',
    startForecast: 'Start Forecast',
    
    // Messages
    forecastSubmittedSuccess: 'Forecast job submitted successfully!',
    forecastSubmittedError: 'Failed to submit forecast job',
    loadJobsError: 'Could not load previous forecast jobs',
    updateJobError: 'Failed to update job status',
    
    // Time
    startedAgo: 'Started',
    
    // Footer
    version: 'Version',
    allRightsReserved: 'All rights reserved',
    poweredByAzure: 'Powered by Azure OpenAI',
    
    // Language
    language: 'Language',
    english: 'English',
    chinese: '中文',
    
    // Tabs
    newForecast: 'New Forecast',
    jobStatus: 'Job Status',
    results: 'Results',
    
    // Results
    noJobSelected: 'No job selected',
    jobNotCompleted: 'Job Not Completed',
    jobStillProcessing: 'This job is still being processed. Please wait for it to complete.',
    noResultsAvailable: 'No Results Available',
    jobCompletedNoResults: 'The job completed but no results were found.',
    totalForecast: 'Total Forecast',
    avgDailySales: 'Avg Daily Sales',
    peakSalesDay: 'Peak Sales Day',
    summary: 'Summary',
    charts: 'Charts',
    detailedData: 'Detailed Data',
    forecastResults: 'Forecast Results',
    timeSeries: 'Time Series',
    dailyChart: 'Daily Chart',
    dailyDetails: 'Daily Details',
    rawData: 'Raw Data',
    distribution: 'Distribution',
    topShops: 'Top Shops',
    shopDetails: 'Shop Details',
    exportResults: 'Export Results'
  },
  
  zh: {
    // Common
    loading: '加载中',
    error: '错误',
    success: '成功',
    warning: '警告',
    confirm: '确认',
    cancel: '取消',
    yes: '是',
    no: '否',
    delete: '删除',
    view: '查看',
    submit: '提交',
    reset: '重置',
    
    // Job Status
    forecastJobs: '预测任务',
    pending: '等待中',
    running: '运行中',
    completed: '已完成',
    failed: '失败',
    noForecastJobs: '暂无预测任务',
    productForecast: '产品预测',
    shopPercentage: '店铺占比',
    jobId: '任务ID',
    product: '产品',
    period: '周期',
    created: '创建时间',
    started: '开始时间',
    duration: '模型计算时间',
    notStarted: '未开始',
    deleteJobConfirm: '确定要删除这个任务吗？',
    deleteJob: '删除任务',
    viewResults: '查看结果',
    
    // Forecast Form
    forecastConfiguration: '预测配置',
    createNewForecast: '创建新预测',
    forecastType: '预测类型',
    dataPath: '数据路径',
    dataFile: '数据文件',
    goodsCode: '商品代码',
    goodsName: '商品名称',
    category: '类别',
    originalPrice: '原价',
    salePrice: '售价',
    discountRate: '折扣率',
    promotionPeriod: '促销期间',
    submitForecast: '提交预测',
    resetForm: '重置表单',
    
    // Form validation messages
    pleaseSelectDataFile: '请选择数据文件',
    pleaseSelectProductCode: '请选择商品代码',
    pleaseSelectPromotionPeriod: '请选择促销期间',
    
    // Form placeholders
    selectDataFile: '选择数据文件',
    selectProductCode: '选择商品代码',
    selectDataFileFirst: '请先选择数据文件',
    selectPromotionPeriod: '选择促销期间',
    
    // Auto-filled form labels
    productNameAutoFilled: '商品名称（自动填充）',
    productCategoryAutoFilled: '商品分类（自动填充）',
    originalPriceAutoFilled: '原价（自动填充）',
    salePriceAutoFilled: '售价（自动填充）',
    discountRateAutoCalculated: '折扣率（自动计算）',
    
    // Form placeholders for auto-filled fields
    productNamePlaceholder: '选择商品代码后将自动填充商品名称',
    categoryPlaceholder: '将从数据文件中自动填充分类',
    originalPricePlaceholder: '来自数据文件的原价',
    salePricePlaceholder: '来自数据文件的售价',
    discountPercentagePlaceholder: '自动计算折扣百分比',
    
    // Date placeholders
    startDate: '开始日期',
    endDate: '结束日期',
    
    // Button text
    submitting: '提交中...',
    startForecast: '开始预测',
    
    // Messages
    forecastSubmittedSuccess: '预测任务提交成功！',
    forecastSubmittedError: '预测任务提交失败',
    loadJobsError: '无法加载之前的预测任务',
    updateJobError: '更新任务状态失败',
    
    // Time
    startedAgo: '开始于',
    
    // Footer
    version: '版本',
    allRightsReserved: '版权所有',
    poweredByAzure: '由 Azure OpenAI 提供支持',
    
    // Language
    language: '语言',
    english: 'English',
    chinese: '中文',
    
    // Tabs
    newForecast: '新建预测',
    jobStatus: '任务状态',
    results: '结果',
    
    // Results
    noJobSelected: '未选择任务',
    jobNotCompleted: '任务未完成',
    jobStillProcessing: '该任务仍在处理中，请等待完成。',
    noResultsAvailable: '无可用结果',
    jobCompletedNoResults: '任务已完成但未找到结果。',
    totalForecast: '总预测量',
    avgDailySales: '平均日销售额',
    peakSalesDay: '销售高峰日',
    summary: '摘要',
    charts: '图表',
    detailedData: '详细数据',
    forecastResults: '预测结果',
    timeSeries: '时间序列',
    dailyChart: '日销量图表',
    dailyDetails: '每日详情',
    rawData: '原始数据',
    distribution: '分布情况',
    topShops: '主要店铺',
    shopDetails: '店铺详情',
    exportResults: '导出结果'
  }
};
