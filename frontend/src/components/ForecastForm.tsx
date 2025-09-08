import React, { useState, useEffect, useCallback } from 'react';
import {
  Form,
  Input,
  Select,
  DatePicker,
  Row,
  Col,
  Divider,
  Typography,
  Spin,
  message
} from 'antd';
import { RocketOutlined, BarChartOutlined, DatabaseOutlined } from '@ant-design/icons';
import { Moment } from 'moment';
import { useLanguage } from '../contexts/LanguageContext';
import type { ForecastFormProps, JobRequestData, ForecastType, ProductInfo, DataFileAnalysis } from '../types';
import { forecastApi } from '../services/api';

const { Option } = Select;
const { RangePicker } = DatePicker;
const { Text } = Typography;

interface FormValues {
  forecastType: ForecastType;
  dataPath: string;
  goodsCode: string;
  goodsName?: string;
  category?: string;
  originalPrice?: number;
  salePrice?: number;
  discountRate?: number;
  promotionPeriod: [Moment, Moment] | null;
}

const ForecastForm: React.FC<ForecastFormProps> = ({ onSubmit, loading }) => {
  const { t } = useLanguage();
  const [form] = Form.useForm<FormValues>();
  const [forecastType, setForecastType] = useState<ForecastType>('product');
  const [availableProducts, setAvailableProducts] = useState<ProductInfo[]>([]);
  const [analyzingData, setAnalyzingData] = useState<boolean>(false);
  const [dataFileAnalysis, setDataFileAnalysis] = useState<DataFileAnalysis | null>(null);

  // Sample data options
  const sampleDataFiles: string[] = [
    'wm_microsoft_poc_0610.csv',
    'merged_by_product.csv',
    'wm_microsoft_poc_0528.csv'
  ];

  const handleSubmit = (values: FormValues): void => {
    // Format promotion period
    const promotionPeriod = values.promotionPeriod 
      ? `${values.promotionPeriod[0].format('YYYY-MM-DD')}~${values.promotionPeriod[1].format('YYYY-MM-DD')}`
      : '';

    const formData: JobRequestData = {
      forecastType: values.forecastType,
      dataPath: values.dataPath,
      goodsCode: values.goodsCode,
      goodsName: values.goodsName || `Product ${values.goodsCode}`,
      category: values.category,
      originalPrice: values.originalPrice,
      salePrice: values.salePrice,
      discountRate: values.discountRate,
      promotionPeriod: promotionPeriod,
      historyDays: 365
    };

    onSubmit(formData);
  };

  const handleForecastTypeChange = (value: ForecastType): void => {
    setForecastType(value);
    // Clear form when switching types
    form.resetFields(['goodsName']);
  };

  const handleDataFileChange = useCallback(async (dataFile: string): Promise<void> => {
    try {
      setAnalyzingData(true);
      
      // Clear previous product selections
      form.setFieldsValue({
        goodsCode: undefined,
        goodsName: undefined
      });
      setAvailableProducts([]);
      setDataFileAnalysis(null);
      
      // Analyze the selected data file
      const analysis = await forecastApi.analyzeDataFile(dataFile);
      setDataFileAnalysis(analysis);
      setAvailableProducts(analysis.unique_products);
      
      message.success(
        `Data file analyzed successfully! Found ${analysis.unique_products.length} unique products from ${analysis.total_records} records.`
      );
      
    } catch (error: any) {
      console.error('Error analyzing data file:', error);
      message.error(`Failed to analyze data file: ${error.message || 'Unknown error'}`);
      setAvailableProducts([]);
      setDataFileAnalysis(null);
    } finally {
      setAnalyzingData(false);
    }
  }, [form]);

  const handleProductCodeChange = (goodsCode: string): void => {
    // Find the selected product info
    const selectedProduct = availableProducts.find(p => p.goods_code === goodsCode);
    
    if (selectedProduct) {
      // Calculate discount percentage if both prices are available
      let discountRate = undefined;
      if (selectedProduct.org_prc && selectedProduct.sale_price) {
        discountRate = ((selectedProduct.org_prc - selectedProduct.sale_price) / selectedProduct.org_prc) * 100;
      } else if (selectedProduct.discount) {
        // Convert discount ratio to percentage
        discountRate = (1 - selectedProduct.discount) * 100;
      }
      
      // Explicitly set all fields to ensure form validation works
      form.setFieldsValue({
        goodsCode: goodsCode,
        goodsName: selectedProduct.goods_name,
        category: selectedProduct.category,
        originalPrice: selectedProduct.org_prc,
        salePrice: selectedProduct.sale_price,
        discountRate: discountRate ? Math.round(discountRate * 100) / 100 : undefined // Round to 2 decimal places
      });
      
      // Trigger validation for the goodsCode field
      form.validateFields(['goodsCode']);
    }
  };

  // Auto-analyze default data file on component mount
  useEffect(() => {
    const defaultDataFile = 'wm_microsoft_poc_0610.csv';
    handleDataFileChange(defaultDataFile);
  }, [handleDataFileChange]);

  return (
    <div className="brand-professional-card" style={{ maxWidth: 800, margin: '0 auto' }}>
      <div style={{ padding: '24px 24px 0' }}>
        <h2 className="brand-section-title">
          <RocketOutlined /> {t.createNewForecast}
        </h2>
      </div>

      {/* <div className="brand-feature-highlight" style={{ margin: '0 24px 24px' }}>
        <h4>Smart Data Analysis</h4>
        <div className="brand-text-secondary">
          <p><strong>Smart Data Analysis:</strong> When you select a data file, we automatically extract:</p>
          <ul style={{ marginLeft: '20px', marginBottom: '8px' }}>
            <li>Unique product codes and names</li>
            <li>Product categories</li>
            <li>Original prices and sale prices</li>
            <li>Discount rates and pricing history</li>
          </ul>
          <p><strong>Forecast Types:</strong></p>
          <ul style={{ marginBottom: 0, paddingLeft: '20px' }}>
            <li><strong>Product Forecast:</strong> Predicts total sales quantity considering pricing and promotional factors</li>
            <li><strong>Shop Percentage:</strong> Predicts sales distribution percentages across different shops for a product</li>
          </ul>
        </div>
      </div> */}

      <div className="brand-form-section" style={{ margin: '0 24px 24px' }}>
        <Form<FormValues>
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
          initialValues={{
            forecastType: 'product',
            dataPath: 'wm_microsoft_poc_0610.csv'
          }}
        >
        <Row gutter={16}>
          <Col span={12}>
            <Form.Item
              name="forecastType"
              label="Forecast Type"
              rules={[{ required: true, message: 'Please select forecast type' }]}
            >
              <Select<ForecastType> onChange={handleForecastTypeChange}>
                <Option value="product">
                  <BarChartOutlined /> Product Sales Forecast
                </Option>
                <Option value="shop_percentage">
                  <BarChartOutlined /> Shop Percentage Distribution
                </Option>
              </Select>
            </Form.Item>
          </Col>
          
          <Col span={12}>
            <Form.Item
              name="dataPath"
              label={
                <span>
                  <DatabaseOutlined style={{ marginRight: '4px' }} />
                  {t.dataFile}
                  {dataFileAnalysis && (
                    <span style={{ marginLeft: '8px', fontSize: '12px', color: '#666' }}>
                      ({dataFileAnalysis.total_records} records, {dataFileAnalysis.unique_products.length} products)
                    </span>
                  )}
                </span>
              }
              rules={[{ required: true, message: t.pleaseSelectDataFile }]}
            >
              <Select 
                placeholder={t.selectDataFile}
                onChange={handleDataFileChange}
                loading={analyzingData}
              >
                {sampleDataFiles.map(file => (
                  <Option key={file} value={file}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span>{file}</span>
                      {dataFileAnalysis && dataFileAnalysis.data_file === file && (
                        <span style={{ fontSize: '11px', color: '#52c41a' }}>✓ Analyzed</span>
                      )}
                    </div>
                  </Option>
                ))}
              </Select>
            </Form.Item>
          </Col>
        </Row>

        <Row gutter={16}>
          <Col span={12}>
            <Form.Item
              name="goodsCode"
              label={t.goodsCode}
              rules={[{ required: true, message: t.pleaseSelectProductCode }]}
            >
              <Spin spinning={analyzingData}>
                <Select 
                  placeholder={availableProducts.length > 0 ? t.selectProductCode : t.selectDataFileFirst}
                  disabled={availableProducts.length === 0}
                  onChange={handleProductCodeChange}
                  value={form.getFieldValue('goodsCode')}
                  showSearch
                  allowClear
                  filterOption={(input, option) => {
                    const product = availableProducts.find(p => p.goods_code === option?.value);
                    if (product) {
                      return (
                        product.goods_code.toLowerCase().includes(input.toLowerCase()) ||
                        product.goods_name.toLowerCase().includes(input.toLowerCase())
                      );
                    }
                    return false;
                  }}
                  style={{ fontFamily: 'monospace' }}
                >
                  {availableProducts.map(product => (
                    <Option key={product.goods_code} value={product.goods_code}>
                      <div style={{ display: 'flex', flexDirection: 'column' }}>
                        <span style={{ fontWeight: 'bold', fontFamily: 'monospace' }}>
                          {product.goods_code}
                        </span>
                        <span style={{ fontSize: '12px', color: '#666' }}>
                          {product.goods_name}
                        </span>
                      </div>
                    </Option>
                  ))}
                </Select>
              </Spin>
            </Form.Item>
          </Col>
          
          {forecastType === 'product' && (
            <Col span={12}>
              <Form.Item
                name="goodsName"
                label={t.productNameAutoFilled}
              >
                <Input 
                  placeholder={t.productNamePlaceholder}
                  disabled={!form.getFieldValue('goodsCode')}
                  style={{ 
                    backgroundColor: form.getFieldValue('goodsCode') ? '#f6ffed' : '#f5f5f5',
                    borderColor: form.getFieldValue('goodsCode') ? '#b7eb8f' : '#d9d9d9'
                  }}
                />
              </Form.Item>
            </Col>
          )}
        </Row>

        {/* Product Category and Pricing Information */}
        <Row gutter={16}>
          <Col span={12}>
            <Form.Item
              name="category"
              label={t.productCategoryAutoFilled}
            >
              <Input 
                placeholder={t.categoryPlaceholder}
                disabled={!form.getFieldValue('goodsCode')}
                style={{ 
                  backgroundColor: form.getFieldValue('goodsCode') ? '#f6ffed' : '#f5f5f5',
                  borderColor: form.getFieldValue('goodsCode') ? '#b7eb8f' : '#d9d9d9'
                }}
              />
            </Form.Item>
          </Col>
          
          <Col span={12}>
            <Form.Item
              name="originalPrice"
              label={t.originalPriceAutoFilled}
            >
              <Input 
                placeholder={t.originalPricePlaceholder}
                disabled={!form.getFieldValue('goodsCode')}
                addonAfter="¥"
                style={{ 
                  backgroundColor: form.getFieldValue('goodsCode') ? '#f6ffed' : '#f5f5f5',
                  borderColor: form.getFieldValue('goodsCode') ? '#b7eb8f' : '#d9d9d9'
                }}
              />
            </Form.Item>
          </Col>
        </Row>

        <Row gutter={16}>
          <Col span={12}>
            <Form.Item
              name="salePrice"
              label={t.salePriceAutoFilled}
            >
              <Input 
                placeholder={t.salePricePlaceholder}
                disabled={!form.getFieldValue('goodsCode')}
                addonAfter="¥"
                style={{ 
                  backgroundColor: form.getFieldValue('goodsCode') ? '#f6ffed' : '#f5f5f5',
                  borderColor: form.getFieldValue('goodsCode') ? '#b7eb8f' : '#d9d9d9'
                }}
              />
            </Form.Item>
          </Col>
          
          <Col span={12}>
            <Form.Item
              name="discountRate"
              label={t.discountRateAutoCalculated}
            >
              <Input 
                placeholder={t.discountPercentagePlaceholder}
                disabled={!form.getFieldValue('goodsCode')}
                addonAfter="%"
                style={{ 
                  backgroundColor: form.getFieldValue('goodsCode') ? '#f6ffed' : '#f5f5f5',
                  borderColor: form.getFieldValue('goodsCode') ? '#b7eb8f' : '#d9d9d9'
                }}
              />
            </Form.Item>
          </Col>
        </Row>

        <Row gutter={16}>
          <Col span={24}>
            <Form.Item
              name="promotionPeriod"
              label={t.promotionPeriod}
              rules={[{ required: true, message: t.pleaseSelectPromotionPeriod }]}
            >
              <RangePicker
                style={{ width: '100%' }}
                format="YYYY-MM-DD"
                placeholder={[t.startDate, t.endDate]}
              />
            </Form.Item>
          </Col>
        </Row>

        <Divider />

        <Form.Item style={{ textAlign: 'center', marginBottom: 0 }}>
          <button 
            type="submit" 
            className="brand-pro-button"
            disabled={loading}
            style={{ minWidth: 200 }}
          >
            <RocketOutlined style={{ marginRight: '8px' }} />
            {loading ? t.submitting : t.startForecast}
          </button>
        </Form.Item>
        </Form>
      </div>

      <div style={{ textAlign: 'center', padding: '16px 24px 24px', borderTop: '1px solid #eaecf0' }}>
        <Text type="secondary" className="brand-text-secondary">
          The forecast will use advanced AI models to analyze historical data and predict future sales patterns
        </Text>
      </div>
    </div>
  );
};

export default ForecastForm;
