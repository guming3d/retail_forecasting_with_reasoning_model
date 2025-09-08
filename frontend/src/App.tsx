import React, { useState, useEffect, useCallback } from 'react';
import { Layout, Typography, Tabs, message, Spin } from 'antd';
import ForecastForm from './components/ForecastForm';
import JobStatus from './components/JobStatus';
import ForecastResults from './components/ForecastResults';
import Footer from './components/Footer';
import LanguageSwitcher from './components/LanguageSwitcher';
import { useLanguage } from './contexts/LanguageContext';
import { forecastApi } from './services/api';
import type { 
  Job, 
  JobRequestData, 
  ProductForecastRequest, 
  ShopPercentageForecastRequest 
} from './types';
import './App.css';

const { Header, Content } = Layout;
const { Title } = Typography;

const App: React.FC = () => {
  const { t } = useLanguage();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [activeJob, setActiveJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [initialLoading, setInitialLoading] = useState<boolean>(true);

  // Load existing jobs on startup
  const loadExistingJobs = useCallback(async () => {
    try {
      console.log('Loading existing jobs from server...');
      const existingJobs = await forecastApi.listJobs();
      console.log(`Loaded ${existingJobs.length} existing jobs`);
      setJobs(existingJobs);
      
      // Set the most recent job as active if no job is currently active
      if (existingJobs.length > 0 && !activeJob) {
        setActiveJob(existingJobs[0]);
      }
    } catch (error) {
      console.error('Failed to load existing jobs:', error);
      message.warning(t.loadJobsError);
    } finally {
      setInitialLoading(false);
    }
  }, [activeJob, t.loadJobsError]);

  useEffect(() => {
    loadExistingJobs();
  }, [loadExistingJobs]);

  // Poll for job updates
  useEffect(() => {
    const interval = setInterval(async () => {
      if (jobs.length > 0) {
        try {
          const updatedJobs = await Promise.all(
            jobs.map(job => forecastApi.getJobStatus(job.job_id))
          );
          setJobs(updatedJobs);
          
          // Update active job if it's in the list
          if (activeJob) {
            const updatedActiveJob = updatedJobs.find(job => job.job_id === activeJob.job_id);
            if (updatedActiveJob) {
              setActiveJob(updatedActiveJob);
            }
          }
        } catch (error) {
          console.error('Failed to update job status:', error);
        }
      }
    }, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, [jobs, activeJob]);

  const handleForecastSubmit = async (formData: JobRequestData): Promise<void> => {
    setLoading(true);
    try {
      let response: { job_id: string };
      
      if (formData.forecastType === 'product') {
        const productRequest: ProductForecastRequest = {
          data_path: formData.dataPath,
          goods_code: formData.goodsCode,
          goods_name: formData.goodsName,
          category: formData.category,
          original_price: formData.originalPrice,
          sale_price: formData.salePrice,
          discount_rate: formData.discountRate,
          promotion_period: formData.promotionPeriod,
          forecast_type: 'product',
          history_days: 365
        };
        response = await forecastApi.submitProductForecast(productRequest);
      } else {
        const shopRequest: ShopPercentageForecastRequest = {
          data_path: formData.dataPath,
          goods_code: formData.goodsCode,
          promotion_period: formData.promotionPeriod
        };
        response = await forecastApi.submitShopPercentageForecast(shopRequest);
      }
      
      // Create initial job object
      const newJob: Job = {
        job_id: response.job_id,
        status: 'pending',
        request_data: formData,
        created_at: new Date().toISOString(),
        started_at: null,
        completed_at: null,
        result: null,
        error: null
      };
      
      setJobs(prevJobs => [newJob, ...prevJobs]);
      setActiveJob(newJob);
      message.success(t.forecastSubmittedSuccess);
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Unknown error occurred';
      message.error(`${t.forecastSubmittedError}: ${errorMessage}`);
    } finally {
      setLoading(false);
    }
  };

  const handleJobSelect = (job: Job): void => {
    setActiveJob(job);
  };

  const handleJobDelete = async (jobId: string): Promise<void> => {
    try {
      await forecastApi.deleteJob(jobId);
      setJobs(prevJobs => prevJobs.filter(job => job.job_id !== jobId));
      if (activeJob && activeJob.job_id === jobId) {
        setActiveJob(null);
      }
      message.success('Job deleted successfully');
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Unknown error occurred';
      message.error('Failed to delete job: ' + errorMessage);
    }
  };

  return (
    <Layout className="app-container">
      <Header style={{ 
        background: 'linear-gradient(135deg, #ffffff 0%, #f8fafe 100%)', 
        padding: '0 40px', 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'space-between',
        boxShadow: '0 1px 3px rgba(16, 24, 40, 0.1), 0 1px 2px rgba(16, 24, 40, 0.06)',
        borderBottom: '1px solid #eaecf0',
        height: '80px'
      }}>

            <Title level={2} style={{ 
              color: '#4a4a4a', 
              margin: 0, 
              fontWeight: 700,
              fontSize: '28px',
              lineHeight: 1.2
            }}>
              Retail Sales Forecasting
            </Title>
            
          </div>
        </div>
        <LanguageSwitcher />
      </Header>
      
      <Content style={{ 
        background: 'transparent',
        minHeight: 'calc(100vh - 80px)',
        padding: '32px 40px'
      }}>
        {initialLoading ? (
          <div style={{ 
            display: 'flex', 
            justifyContent: 'center', 
            alignItems: 'center', 
            height: '400px',
            flexDirection: 'column',
            gap: '16px'
          }}>
            <Spin size="large" />
            <Typography.Text style={{ color: '#667085', fontSize: '16px' }}>
              {t.loading}...
            </Typography.Text>
          </div>
        ) : (
          <Tabs 
            defaultActiveKey="1" 
            type="card"
            style={{
              background: 'transparent'
            }}
            tabBarStyle={{
              background: '#ffffff',
              borderRadius: '12px',
              padding: '6px',
              marginBottom: '32px',
              border: '1px solid #eaecf0',
              boxShadow: '0 1px 3px rgba(16, 24, 40, 0.1), 0 1px 2px rgba(16, 24, 40, 0.06)'
            }}
            className="brand-modern-tabs"
            items={[
              {
                key: '1',
                label: t.newForecast,
                children: (
                  <ForecastForm 
                    onSubmit={handleForecastSubmit} 
                    loading={loading}
                  />
                )
              },
              {
                key: '2',
                label: t.jobStatus,
                children: (
                  <JobStatus 
                    jobs={jobs}
                    activeJob={activeJob}
                    onJobSelect={handleJobSelect}
                    onJobDelete={handleJobDelete}
                  />
                )
              },
              {
                key: '3',
                label: t.results,
                children: (
                  <ForecastResults 
                    job={activeJob}
                  />
                )
              }
            ]}
          />
        )}
      </Content>
      
      <Footer />
    </Layout>
  );
};

export default App;
