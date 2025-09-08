import React, { useState } from 'react';
import '../styles/ForecastResults.css';
import {
  Card,
  Typography,
  Descriptions,
  Table,
  Alert,
  Tabs,
  Button,
  Divider,
  Empty,
  Tag,
  Statistic,
  Row,
  Col,
  Collapse,
  TableColumnsType
} from 'antd';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Line,
  ReferenceLine,
  ComposedChart
} from 'recharts';
import {
  BarChartOutlined,
  PieChartOutlined,
  TableOutlined,
  DownloadOutlined,
  InfoCircleOutlined,
  LineChartOutlined
} from '@ant-design/icons';
import { useLanguage } from '../contexts/LanguageContext';
import type { 
  ForecastResultsProps, 
  ChartDataPoint, 
  PieChartDataPoint, 
  TableShopData,
  ProductForecastResult,
  ShopPercentageForecastResult,
  DailyForecast,
  ShopPercentage,
  TimeSeriesDataPoint,
  HistoricalDataPoint
} from '../types';

const { Title, Text } = Typography;
const { TabPane } = Tabs;
const { Panel } = Collapse;

const ForecastResults: React.FC<ForecastResultsProps> = ({ job }) => {
  const { t } = useLanguage();
  const [activeTab, setActiveTab] = useState<string>('summary');

  if (!job) {
    return (
      <Empty
        description={t.noJobSelected}
        image={Empty.PRESENTED_IMAGE_SIMPLE}
      />
    );
  }

  if (job.status !== 'completed') {
    return (
      <Alert
        message={t.jobNotCompleted}
        description={`${t.jobStatus}: ${job.status}. ${t.jobStillProcessing}`}
        type="info"
        showIcon
      />
    );
  }

  if (!job.result) {
    return (
      <Alert
        message={t.noResultsAvailable}
        description={t.jobCompletedNoResults}
        type="warning"
        showIcon
      />
    );
  }

  const result = job.result;

  const renderProductForecastResults = (): React.ReactNode => {
    const forecastResult = result.forecast_result as ProductForecastResult;
    
    // Prepare chart data if we have daily forecasts
    const chartData: ChartDataPoint[] = [];
    let totalForecast = 0;
    
    // Prepare time series data combining historical and forecast
    const prepareTimeSeriesData = (): TimeSeriesDataPoint[] => {
      const timeSeriesData: TimeSeriesDataPoint[] = [];
      
      // Add historical data
      if (result.historical_data && Array.isArray(result.historical_data)) {
        result.historical_data.forEach((item: HistoricalDataPoint) => {
          timeSeriesData.push({
            date: item.date,
            historical: item.sales,
            type: 'historical',
            is_promotion: item.is_promotion
          });
        });
      }
      
      // Add forecast data
      if (forecastResult.forecast && Array.isArray(forecastResult.forecast)) {
        forecastResult.forecast.forEach((item: DailyForecast) => {
          const sales = typeof item.sales === 'number' ? item.sales : 0;
          timeSeriesData.push({
            date: item.date,
            forecast: sales,
            type: 'forecast'
          });
        });
      }
      
      // Sort by date
      return timeSeriesData.sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime());
    };
    
    const timeSeriesData = prepareTimeSeriesData();
    
    // Handle different forecast data structures
    if (forecastResult.forecast && Array.isArray(forecastResult.forecast)) {
      // New format: forecast is an array of {date, sales} objects
      forecastResult.forecast.forEach((item: DailyForecast) => {
        const sales = typeof item.sales === 'number' ? item.sales : 0;
        chartData.push({
          date: item.date,
          forecast: sales
        });
        totalForecast += sales;
      });
    } else if (forecastResult.daily_forecasts) {
      // Legacy format: daily_forecasts is an object with date keys
      Object.entries(forecastResult.daily_forecasts).forEach(([date, value]) => {
        chartData.push({
          date: date,
          forecast: typeof value === 'number' ? value : 0
        });
        totalForecast += (typeof value === 'number' ? value : 0);
      });
    }

    const dailyTableColumns: TableColumnsType<ChartDataPoint & { key: number }> = [
      {
        title: 'Date',
        dataIndex: 'date',
        key: 'date',
        render: (text: string) => <Text code>{text}</Text>
      },
      {
        title: 'Forecast (units)',
        dataIndex: 'forecast',
        key: 'forecast',
        render: (value: number) => <Text strong>{value}</Text>
      }
    ];

    return (
      <Tabs 
        activeKey={activeTab} 
        onChange={setActiveTab}
        size="small"
        className="forecast-results-tabs"
        tabBarStyle={{ 
          marginBottom: '12px',
          paddingLeft: '0px',
          background: '#fafafa'
        }}
        style={{ minHeight: '600px' }}
      >
        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <InfoCircleOutlined style={{ marginRight: '6px' }} />
              {t.summary}
            </span>
          } 
          key="summary"
        >
          <Row gutter={[16, 16]} className="forecast-stats-row">
            <Col span={8}>
              <Card>
                <Statistic
                  title="Total Forecast"
                  value={forecastResult.total_forecast || totalForecast || 0}
                  suffix="units"
                  precision={0}
                />
              </Card>
            </Col>
            <Col span={8}>
              <Card>
                <Statistic
                  title="Forecast Period"
                  value={result.promotion_period}
                  formatter={(value) => <Text code>{String(value)}</Text>}
                />
              </Card>
            </Col>
            <Col span={8}>
              <Card>
                <Statistic
                  title="Data Points Used"
                  value={result.data_points_used || 0}
                  suffix="records"
                />
              </Card>
            </Col>
          </Row>

          <Divider />

          <Descriptions title="Forecast Details" bordered>
            <Descriptions.Item label="Product Code">
              <Text code>{result.goods_code}</Text>
            </Descriptions.Item>
            <Descriptions.Item label="Product Name">
              {result.goods_name || 'N/A'}
            </Descriptions.Item>
            <Descriptions.Item label="Forecast Type">
              <Tag color="blue">{result.forecast_type}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label="Total Forecast" span={2}>
              <Text strong style={{ fontSize: '16px' }}>
                {forecastResult.total_forecast || totalForecast || 0} units
              </Text>
            </Descriptions.Item>
          </Descriptions>

          {forecastResult.confidence_level && (
            <Alert
              message={`Confidence Level: ${forecastResult.confidence_level}`}
              type="success"
              showIcon
              style={{ marginTop: 16 }}
            />
          )}
        </TabPane>

        {timeSeriesData.length > 0 && (
          <>
            <TabPane 
              tab={
                <span style={{ display: 'inline-flex', alignItems: 'center' }}>
                  <LineChartOutlined style={{ marginRight: '6px' }} />
                  {t.timeSeries}
                </span>
              } 
              key="timeseries"
            >
              <Card 
                title="Historical Sales and Forecast Trends" 
                className="forecast-results-card"
                extra={
                  <div style={{ fontSize: '12px', color: '#666' }}>
                    <span style={{ marginRight: '16px' }}>
                      <span style={{ color: '#52c41a', fontWeight: 'bold' }}>●</span> Normal Days
                    </span>
                    <span>
                      <span style={{ color: '#ff4d4f', fontWeight: 'bold' }}>●</span> Promotion Days
                    </span>
                  </div>
                }
              >
                <div className="forecast-chart-container">
                  <ResponsiveContainer>
                    <ComposedChart data={timeSeriesData} margin={{ top: 20, right: 30, left: 20, bottom: 60 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                      <XAxis 
                        dataKey="date" 
                        tick={{ fontSize: 12 }}
                        angle={-45}
                        textAnchor="end"
                        height={80}
                        interval="preserveStartEnd"
                      />
                      <YAxis 
                        tick={{ fontSize: 12 }}
                        label={{ value: 'Sales Units', angle: -90, position: 'insideLeft' }}
                      />
                      <Tooltip 
                        labelFormatter={(label) => `Date: ${label}`}
                        formatter={(value: number, name: string, props: any) => {
                          const isPromotion = props.payload?.is_promotion;
                          const displayName = name === 'historical' ? 'Historical Sales' : 'Forecast';
                          return [
                            `${value} units`, 
                            isPromotion ? `${displayName} (Promotion)` : displayName
                          ];
                        }}
                        contentStyle={{
                          backgroundColor: '#fff',
                          border: '1px solid #d9d9d9',
                          borderRadius: '4px',
                          boxShadow: '0 2px 8px rgba(0,0,0,0.15)'
                        }}
                      />
                      <Legend 
                        wrapperStyle={{ paddingTop: '20px' }}
                        iconType="line"
                      />
                      
                      {/* Historical data line */}
                      <Line
                        type="monotone"
                        dataKey="historical"
                        stroke="#52c41a"
                        strokeWidth={2}
                        dot={(props: any) => {
                          const { cx, cy, payload } = props;
                          const isPromotion = payload?.is_promotion;
                          return (
                            <circle
                              cx={cx}
                              cy={cy}
                              r={2}
                              fill={isPromotion ? '#ff4d4f' : '#52c41a'}
                              stroke={isPromotion ? '#ff4d4f' : '#52c41a'}
                              strokeWidth={1}
                            />
                          );
                        }}
                        activeDot={{ r: 4, stroke: '#52c41a', strokeWidth: 2 }}
                        name="Historical Sales"
                        connectNulls={false}
                      />
                      
                      {/* Forecast data line */}
                      <Line
                        type="monotone"
                        dataKey="forecast"
                        stroke="#1890ff"
                        strokeWidth={3}
                        strokeDasharray="5 5"
                        dot={{ fill: '#1890ff', strokeWidth: 1, r: 2 }}
                        activeDot={{ r: 4, stroke: '#1890ff', strokeWidth: 2 }}
                        name="Forecast"
                        connectNulls={false}
                      />
                      
                      {/* Reference line to separate historical from forecast */}
                      {result.historical_data && result.historical_data.length > 0 && (
                        <ReferenceLine 
                          x={result.historical_data[result.historical_data.length - 1]?.date} 
                          stroke="#ff7875" 
                          strokeDasharray="8 8"
                          strokeWidth={2}
                          label={{ value: "Forecast Start", position: "top" }}
                        />
                      )}
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
                
                <div style={{ marginTop: 16, display: 'flex', justifyContent: 'space-around' }}>
                  <div style={{ textAlign: 'center' }}>
                    <Text type="secondary">Historical Period</Text>
                    <br />
                    <Text strong style={{ color: '#52c41a' }}>
                      {result.historical_data?.length || 0} days
                    </Text>
                  </div>
                  <div style={{ textAlign: 'center' }}>
                    <Text type="secondary">Forecast Period</Text>
                    <br />
                    <Text strong style={{ color: '#1890ff' }}>
                      {forecastResult.forecast?.length || 0} days
                    </Text>
                  </div>
                  <div style={{ textAlign: 'center' }}>
                    <Text type="secondary">Total Forecast</Text>
                    <br />
                    <Text strong style={{ fontSize: '16px' }}>
                      {totalForecast} units
                    </Text>
                  </div>
                </div>
              </Card>
            </TabPane>
            
            <TabPane 
              tab={
                <span style={{ display: 'inline-flex', alignItems: 'center' }}>
                  <BarChartOutlined style={{ marginRight: '6px' }} />
                  {t.dailyChart}
                </span>
              } 
              key="chart"
            >
              <Card title="Daily Forecast Breakdown">
                <div style={{ width: '100%', height: 400 }}>
                  <ResponsiveContainer>
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="date" />
                      <YAxis />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="forecast" fill="#1890ff" name="Forecast (units)" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </TabPane>
            
          </>
        )}

        {chartData.length > 0 && (
          <TabPane 
            tab={
              <span style={{ display: 'inline-flex', alignItems: 'center' }}>
                <TableOutlined style={{ marginRight: '6px' }} />
                {t.dailyDetails}
              </span>
            } 
            key="daily-table"
          >
              <Card title="Daily Forecast Details" className="forecast-results-card">
                <div className="forecast-table-container">
                  <Table
                  dataSource={chartData.map((item, index) => ({
                    key: index,
                    ...item
                  }))}
                  columns={dailyTableColumns}
                  pagination={false}
                  size="small"
                  summary={(pageData) => (
                    <Table.Summary.Row>
                      <Table.Summary.Cell index={0}>
                        <Text strong>Total</Text>
                      </Table.Summary.Cell>
                      <Table.Summary.Cell index={1}>
                        <Text strong>
                          {pageData.reduce((sum, item) => sum + (item.forecast || 0), 0)} units
                        </Text>
                      </Table.Summary.Cell>
                    </Table.Summary.Row>
                  )}
                  />
                </div>
              </Card>
            </TabPane>
        )}

        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <TableOutlined style={{ marginRight: '6px' }} />
              {t.rawData}
            </span>
          } 
          key="raw"
        >
          <Collapse>
            <Panel 
              header={
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>Generated Prompt (Sent to LLM)</span>
                  <span style={{ 
                    fontSize: '11px', 
                    color: '#666', 
                    fontWeight: 'normal',
                    fontStyle: 'italic'
                  }}>
                    - Complete prompt including product info, historical data, and instructions
                  </span>
                </div>
              } 
              key="1"
            >
              <div style={{ 
                backgroundColor: '#f8f9fa', 
                border: '1px solid #dee2e6', 
                borderRadius: '4px', 
                padding: '12px',
                maxHeight: '500px',
                overflowY: 'auto'
              }}>
                <Text code style={{ 
                  whiteSpace: 'pre-wrap', 
                  fontSize: '12px',
                  fontFamily: 'Monaco, Menlo, "Ubuntu Mono", monospace',
                  lineHeight: '1.4',
                  display: 'block'
                }}>
                  {result.raw_prompt || 'Prompt data not available'}
                </Text>
              </div>
            </Panel>
            <Panel 
              header={
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>LLM Reasoning Summary</span>
                  <span style={{ 
                    fontSize: '11px', 
                    color: '#666', 
                    fontWeight: 'normal',
                    fontStyle: 'italic'
                  }}>
                    - AI's step-by-step reasoning process
                  </span>
                </div>
              }
              key="2"
            >
              {(() => {
                const summaryTexts = extractReasoningSummary(result.raw_response);
                
                if (summaryTexts.length === 0) {
                  return (
                    <div style={{ 
                      padding: '16px',
                      textAlign: 'center',
                      color: '#666',
                      fontStyle: 'italic'
                    }}>
                      No reasoning summary available
                    </div>
                  );
                }
                
                return (
                  <div style={{ 
                    backgroundColor: '#f8f9fa',
                    border: '1px solid #dee2e6',
                    borderRadius: '4px',
                    padding: '16px',
                    maxHeight: '500px',
                    overflowY: 'auto'
                  }}>
                    {summaryTexts.map((text, index) => (
                      <div key={index} style={{ marginBottom: index < summaryTexts.length - 1 ? '16px' : '0' }}>
                        <div style={{
                          fontSize: '14px',
                          lineHeight: '1.6',
                          color: '#333',
                          whiteSpace: 'pre-wrap'
                        }}>
                          {text}
                        </div>
                        {index < summaryTexts.length - 1 && (
                          <hr style={{ 
                            margin: '16px 0 0 0',
                            border: 'none',
                            borderTop: '1px solid #e0e0e0'
                          }} />
                        )}
                      </div>
                    ))}
                  </div>
                );
              })()}
            </Panel>
            <Panel header="Raw LLM Response" key="3">
              <Text code style={{ whiteSpace: 'pre-wrap' }}>
                {result.raw_response}
              </Text>
            </Panel>
            <Panel header="Parsed Results" key="4">
              <Text code style={{ whiteSpace: 'pre-wrap' }}>
                {JSON.stringify(forecastResult, null, 2)}
              </Text>
            </Panel>
          </Collapse>
        </TabPane>
      </Tabs>
    );
  };

  const renderShopPercentageResults = (): React.ReactNode => {
    const forecastResult = result.forecast_result as ShopPercentageForecastResult;
    const shopPercentages = forecastResult.shop_percentages || [];
    
    // Prepare data for charts - handle both array and object formats
    let tableData: TableShopData[] = [];
    if (Array.isArray(shopPercentages)) {
      // New format: array of shop objects
      tableData = shopPercentages.map((shop: ShopPercentage, index: number) => ({
        key: index,
        shopCode: shop.shop_code || 'Unknown',
        shopName: shop.shop_name || 'Unknown',
        percentage: shop.predicted_percentage || 0,
        city: shop.city || 'Unknown'
      }));
    } else if (typeof shopPercentages === 'object') {
      // Legacy format: object with shop codes as keys
      tableData = Object.entries(shopPercentages).map(([shopCode, data], index) => ({
        key: index,
        shopCode,
        shopName: (data as any).shop_name || 'Unknown',
        percentage: (data as any).percentage || (data as any).predicted_percentage || 0,
        city: (data as any).city || 'Unknown'
      }));
    }

    // Sort shops by percentage (descending) and take top 10 for chart
    const sortedShops = [...tableData].sort((a, b) => b.percentage - a.percentage);
    const topShops = sortedShops.slice(0, 10);
    const othersPercentage = sortedShops.slice(10).reduce((sum, shop) => sum + shop.percentage, 0);
    
    const pieData: PieChartDataPoint[] = topShops.map((item, index) => ({
      name: `${item.shopCode} (${item.shopName})`,
      value: item.percentage,
      color: `hsl(${(index * 137.5) % 360}, 70%, 60%)`
    }));
    
    // Add "Others" segment if there are more than 10 shops
    if (sortedShops.length > 10) {
      pieData.push({
        name: `Others (${sortedShops.length - 10} shops)`,
        value: othersPercentage,
        color: '#cccccc'
      });
    }

    const shopTableColumns: TableColumnsType<TableShopData> = [
      {
        title: 'Shop Code',
        dataIndex: 'shopCode',
        key: 'shopCode',
        render: (text: string) => <Text code>{text}</Text>
      },
      {
        title: 'Shop Name',
        dataIndex: 'shopName',
        key: 'shopName'
      },
      {
        title: 'City',
        dataIndex: 'city',
        key: 'city'
      },
      {
        title: 'Percentage',
        dataIndex: 'percentage',
        key: 'percentage',
        render: (value: number) => `${value.toFixed(2)}%`,
        sorter: (a, b) => a.percentage - b.percentage,
        defaultSortOrder: 'descend' as const
      }
    ];

    return (
      <Tabs 
        activeKey={activeTab} 
        onChange={setActiveTab}
        size="small"
        className="forecast-results-tabs"
        tabBarStyle={{ 
          marginBottom: '12px',
          paddingLeft: '0px',
          background: '#fafafa'
        }}
        style={{ minHeight: '600px' }}
      >
        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <InfoCircleOutlined style={{ marginRight: '6px' }} />
              {t.summary}
            </span>
          } 
          key="summary"
        >
          <Row gutter={[16, 16]} className="forecast-stats-row">
            <Col span={8}>
              <Card>
                <Statistic
                  title="Total Shops"
                  value={result.shop_count || 0}
                  suffix="shops"
                />
              </Card>
            </Col>
            <Col span={8}>
              <Card>
                <Statistic
                  title="Forecast Period"
                  value={result.promotion_period}
                  formatter={(value) => <Text code>{String(value)}</Text>}
                />
              </Card>
            </Col>
            <Col span={8}>
              <Card>
                <Statistic
                  title="Total Percentage"
                  value={tableData.reduce((sum, item) => sum + item.percentage, 0)}
                  suffix="%"
                  precision={2}
                />
              </Card>
            </Col>
          </Row>

          <Divider />

          <Descriptions title="Forecast Details" bordered>
            <Descriptions.Item label="Product Code">
              <Text code>{result.goods_code}</Text>
            </Descriptions.Item>
            <Descriptions.Item label="Forecast Type">
              <Tag color="green">{result.forecast_type}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label="Shop Count">
              {result.shop_count} shops
            </Descriptions.Item>
          </Descriptions>
        </TabPane>

        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <PieChartOutlined style={{ marginRight: '6px' }} />
              {t.distribution}
            </span>
          } 
          key="chart"
        >
          <Card 
            title="Shop Percentage Distribution (Top 10 Shops)"
            extra={
              sortedShops.length > 10 && (
                <Text type="secondary" style={{ fontSize: '12px' }}>
                  Showing top 10 of {sortedShops.length} shops
                </Text>
              )
            }
          >
            {sortedShops.length > 10 && (
              <Alert
                message={`Displaying top 10 shops out of ${sortedShops.length} total shops for better readability`}
                description="The 'Others' segment represents the combined percentage of all remaining shops. View the 'Shop Details' tab to see all shops."
                type="info"
                showIcon
                style={{ marginBottom: 16 }}
              />
            )}
            <div style={{ width: '100%', height: 500 }}>
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={pieData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, value }: { name: string; value: number }) => 
                      value > 1 ? `${name}: ${value.toFixed(1)}%` : `${value.toFixed(1)}%`
                    }
                    outerRadius={150}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {pieData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip 
                    formatter={(value: number, name: string) => [
                      `${value.toFixed(2)}%`,
                      name.includes('Others') ? name : `${name}`
                    ]} 
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </TabPane>

        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <BarChartOutlined style={{ marginRight: '6px' }} />
              {t.topShops}
            </span>
          } 
          key="bar-chart"
        >
          <Card 
            title="Top 10 Shops by Percentage"
            extra={
              <Text type="secondary" style={{ fontSize: '12px' }}>
                Bar chart view for better comparison
              </Text>
            }
          >
            <div style={{ width: '100%', height: 500 }}>
              <ResponsiveContainer>
                <BarChart 
                  data={topShops.map(shop => ({
                    shopName: `${shop.shopCode}\n${shop.shopName.length > 15 ? shop.shopName.substring(0, 15) + '...' : shop.shopName}`,
                    percentage: shop.percentage,
                    fullName: `${shop.shopCode} - ${shop.shopName}`,
                    city: shop.city
                  }))}
                  margin={{ top: 20, right: 30, left: 20, bottom: 80 }}
                >
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis 
                    dataKey="shopName" 
                    tick={{ fontSize: 11 }}
                    angle={-45}
                    textAnchor="end"
                    height={100}
                    interval={0}
                  />
                  <YAxis 
                    label={{ value: 'Percentage (%)', angle: -90, position: 'insideLeft' }}
                    tick={{ fontSize: 12 }}
                  />
                  <Tooltip 
                    formatter={(value: number) => [`${value.toFixed(2)}%`, 'Percentage']}
                    labelFormatter={(label) => {
                      const shop = topShops.find(s => 
                        label.includes(s.shopCode)
                      );
                      return shop ? `${shop.shopCode} - ${shop.shopName} (${shop.city})` : label;
                    }}
                  />
                  <Bar 
                    dataKey="percentage" 
                    fill="#1890ff"
                    name="Percentage"
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
            {sortedShops.length > 10 && (
              <Alert
                message={`Showing top 10 shops out of ${sortedShops.length} total shops`}
                description="These are the shops with the highest predicted sales percentage. View all shops in the 'Shop Details' tab."
                type="info"
                showIcon
                style={{ marginTop: 16 }}
              />
            )}
          </Card>
        </TabPane>

        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <TableOutlined style={{ marginRight: '6px' }} />
              {t.shopDetails}
            </span>
          } 
          key="table"
        >
          <Card 
            title="Shop Percentage Breakdown"
            extra={
              <Text type="secondary" style={{ fontSize: '12px' }}>
                {sortedShops.length} shops total
              </Text>
            }
          >
            <Table
              columns={shopTableColumns}
              dataSource={sortedShops} // Use sorted data by default
              pagination={{ 
                pageSize: 20,
                showSizeChanger: true,
                pageSizeOptions: ['10', '20', '50', '100'],
                showQuickJumper: true,
                showTotal: (total, range) => `${range[0]}-${range[1]} of ${total} shops`
              }}
              size="small"
              summary={(pageData) => {
                const totalPercentage = pageData.reduce((sum, item) => sum + item.percentage, 0);
                return (
                  <Table.Summary.Row>
                    <Table.Summary.Cell index={0} colSpan={3}>
                      <Text strong>Page Total</Text>
                    </Table.Summary.Cell>
                    <Table.Summary.Cell index={3}>
                      <Text strong>{totalPercentage.toFixed(2)}%</Text>
                    </Table.Summary.Cell>
                  </Table.Summary.Row>
                );
              }}
            />
          </Card>
        </TabPane>

        <TabPane 
          tab={
            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
              <TableOutlined style={{ marginRight: '6px' }} />
              {t.rawData}
            </span>
          } 
          key="raw"
        >
          <Collapse>
            <Panel 
              header={
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>Generated Prompt (Sent to LLM)</span>
                  <span style={{ 
                    fontSize: '11px', 
                    color: '#666', 
                    fontWeight: 'normal',
                    fontStyle: 'italic'
                  }}>
                    - Complete prompt including product info, historical data, and instructions
                  </span>
                </div>
              } 
              key="1"
            >
              <div style={{ 
                backgroundColor: '#f8f9fa', 
                border: '1px solid #dee2e6', 
                borderRadius: '4px', 
                padding: '12px',
                maxHeight: '500px',
                overflowY: 'auto'
              }}>
                <Text code style={{ 
                  whiteSpace: 'pre-wrap', 
                  fontSize: '12px',
                  fontFamily: 'Monaco, Menlo, "Ubuntu Mono", monospace',
                  lineHeight: '1.4',
                  display: 'block'
                }}>
                  {result.raw_prompt || 'Prompt data not available'}
                </Text>
              </div>
            </Panel>
            <Panel 
              header={
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>LLM Reasoning Summary</span>
                  <span style={{ 
                    fontSize: '11px', 
                    color: '#666', 
                    fontWeight: 'normal',
                    fontStyle: 'italic'
                  }}>
                    - AI's step-by-step reasoning process
                  </span>
                </div>
              }
              key="2"
            >
              {(() => {
                const summaryTexts = extractReasoningSummary(result.raw_response);
                
                if (summaryTexts.length === 0) {
                  return (
                    <div style={{ 
                      padding: '16px',
                      textAlign: 'center',
                      color: '#666',
                      fontStyle: 'italic'
                    }}>
                      No reasoning summary available
                    </div>
                  );
                }
                
                return (
                  <div style={{ 
                    backgroundColor: '#f8f9fa',
                    border: '1px solid #dee2e6',
                    borderRadius: '4px',
                    padding: '16px',
                    maxHeight: '500px',
                    overflowY: 'auto'
                  }}>
                    {summaryTexts.map((text, index) => (
                      <div key={index} style={{ marginBottom: index < summaryTexts.length - 1 ? '16px' : '0' }}>
                        <div style={{
                          fontSize: '14px',
                          lineHeight: '1.6',
                          color: '#333',
                          whiteSpace: 'pre-wrap'
                        }}>
                          {text}
                        </div>
                        {index < summaryTexts.length - 1 && (
                          <hr style={{ 
                            margin: '16px 0 0 0',
                            border: 'none',
                            borderTop: '1px solid #e0e0e0'
                          }} />
                        )}
                      </div>
                    ))}
                  </div>
                );
              })()}
            </Panel>
            <Panel header="Raw LLM Response" key="3">
              <Text code style={{ whiteSpace: 'pre-wrap' }}>
                {result.raw_response}
              </Text>
            </Panel>
            <Panel header="Shop Percentages Data" key="4">
              <Text code style={{ whiteSpace: 'pre-wrap' }}>
                {JSON.stringify(shopPercentages, null, 2)}
              </Text>
            </Panel>
            <Panel header="Complete Results" key="5">
              <Text code style={{ whiteSpace: 'pre-wrap' }}>
                {JSON.stringify(forecastResult, null, 2)}
              </Text>
            </Panel>
          </Collapse>
        </TabPane>
      </Tabs>
    );
  };

  const handleExport = (): void => {
    const dataStr = JSON.stringify(result, null, 2);
    const dataBlob = new Blob([dataStr], { type: 'application/json' });
    const url = URL.createObjectURL(dataBlob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `forecast_results_${job.job_id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const extractReasoningSummary = (rawResponse: string | undefined): string[] => {
    if (!rawResponse) return [];
    
    try {
      const response = JSON.parse(rawResponse);
      
      // Check if response has the new format with reasoning output
      if (response.output && Array.isArray(response.output)) {
        for (const output of response.output) {
          if (output.type === 'reasoning' && output.summary && Array.isArray(output.summary)) {
            return output.summary.map((item: any) => item.text || '').filter((text: string) => text.length > 0);
          }
        }
      }
      
      return [];
    } catch (error) {
      console.error('Failed to parse raw response for reasoning summary:', error);
      return [];
    }
  };

  return (
    <div style={{ padding: '8px' }}>
      <Card
        title={
          <div style={{ 
            display: 'flex', 
            justifyContent: 'space-between', 
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '12px'
          }}>
            <Title level={4} style={{ margin: 0, fontSize: '18px' }}>
              {t.forecastResults}
            </Title>
            <Button
              icon={<DownloadOutlined />}
              onClick={handleExport}
              size="middle"
            >
              {t.exportResults}
            </Button>
          </div>
        }
        style={{ 
          boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
          borderRadius: '8px'
        }}
        bodyStyle={{ padding: '16px' }}
      >
        <div style={{ 
          overflow: 'hidden',
          minHeight: '500px'
        }}>
          {result.forecast_type === 'product' ? renderProductForecastResults() : renderShopPercentageResults()}
        </div>
      </Card>
    </div>
  );
};

export default ForecastResults;