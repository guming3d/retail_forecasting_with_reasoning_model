import React from 'react';
import {
  Card,
  List,
  Tag,
  Button,
  Space,
  Typography,
  Progress,
  Empty,
  Popconfirm,
  Tooltip
} from 'antd';
import {
  ClockCircleOutlined,
  LoadingOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  DeleteOutlined
} from '@ant-design/icons';
import moment from 'moment';
import { useLanguage } from '../contexts/LanguageContext';
import type { JobStatusProps, Job, JobStatus as JobStatusType } from '../types';

const { Title, Text } = Typography;

const JobStatus: React.FC<JobStatusProps> = ({ jobs, activeJob, onJobSelect, onJobDelete }) => {
  const { t } = useLanguage();
  
  const getStatusIcon = (status: JobStatusType): React.ReactNode => {
    switch (status) {
      case 'pending':
        return <ClockCircleOutlined style={{ color: '#faad14' }} />;
      case 'running':
        return <LoadingOutlined style={{ color: '#1890ff' }} />;
      case 'completed':
        return <CheckCircleOutlined style={{ color: '#52c41a' }} />;
      case 'failed':
        return <CloseCircleOutlined style={{ color: '#ff4d4f' }} />;
      default:
        return <ClockCircleOutlined />;
    }
  };

  const getStatusColor = (status: JobStatusType): string => {
    switch (status) {
      case 'pending':
        return 'orange';
      case 'running':
        return 'blue';
      case 'completed':
        return 'green';
      case 'failed':
        return 'red';
      default:
        return 'default';
    }
  };

  const getProgressPercent = (job: Job): number => {
    switch (job.status) {
      case 'pending':
        return 0;
      case 'running':
        return 50;
      case 'completed':
        return 100;
      case 'failed':
        return 100;
      default:
        return 0;
    }
  };

  const formatDuration = (startTime: string | null, endTime: string | null): string => {
    if (!startTime) return t.notStarted;
    if (!endTime) return `${t.startedAgo} ${moment(startTime).fromNow()}`;
    
    const duration = moment(endTime).diff(moment(startTime));
    return moment.duration(duration).humanize();
  };

  const renderJobItem = (job: Job): React.ReactNode => (
    <List.Item
      key={job.job_id}
      className={job.status === 'completed' ? 'clickable-job-item' : ''}
      onClick={(e) => {
        // Prevent click if clicking on delete button area
        if (!(e.target as HTMLElement).closest('.ant-btn')) {
          if (job.status === 'completed') {
            onJobSelect(job);
          }
        }
      }}
      style={{
        padding: '16px',
        border: activeJob?.job_id === job.job_id ? '2px solid #1890ff' : '1px solid #e8e8e8',
        borderRadius: '8px',
        marginBottom: '12px',
        backgroundColor: activeJob?.job_id === job.job_id ? '#f6ffed' : '#ffffff',
        boxShadow: activeJob?.job_id === job.job_id ? '0 4px 12px rgba(24, 144, 255, 0.15)' : '0 2px 8px rgba(0, 0, 0, 0.06)',
        transition: 'all 0.3s ease',
        cursor: job.status === 'completed' ? 'pointer' : 'default',
        opacity: job.status === 'completed' ? 1 : 0.8
      }}
      actions={[
        <Popconfirm
          key="delete"
          title={t.deleteJobConfirm}
          onConfirm={() => onJobDelete(job.job_id)}
          okText={t.yes}
          cancelText={t.no}
        >
          <Tooltip title={t.deleteJob}>
            <Button icon={<DeleteOutlined />} danger size="small" />
          </Tooltip>
        </Popconfirm>
      ]}
    >
      <List.Item.Meta
        avatar={getStatusIcon(job.status)}
        title={
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
            <Text strong style={{ fontSize: '16px', color: '#262626' }}>
              {(job.request_data?.forecastType === 'product' || (job.request_data as any)?.forecast_type === 'product') ? t.productForecast : t.shopPercentage}
            </Text>
            <Tag 
              color={getStatusColor(job.status)}
              style={{ 
                fontSize: '12px', 
                fontWeight: 'medium',
                borderRadius: '6px',
                padding: '2px 8px'
              }}
            >
              {job.status === 'pending' ? t.pending : 
               job.status === 'running' ? t.running : 
               job.status === 'completed' ? t.completed : t.failed}
            </Tag>
          </div>
        }
        description={
          <div>
            <div style={{ marginBottom: '8px' }}>
              <Text type="secondary" style={{ fontSize: '13px' }}>
                <strong>{t.goodsName}:</strong> {
                  job.request_data?.goodsName || 
                  (job.request_data as any)?.goods_name || 
                  (job.result as any)?.forecast_result?.product_name || 
                  'N/A'
                }
              </Text>
            </div>
            <div style={{ marginBottom: '6px', display: 'flex', gap: '16px', flexWrap: 'wrap' }}>
              <Text type="secondary" style={{ fontSize: '12px' }}>
                <strong>{t.goodsCode}:</strong> {job.request_data?.goodsCode || (job.request_data as any)?.goods_code}
              </Text>
              <Text type="secondary" style={{ fontSize: '12px' }}>
                <strong>{t.promotionPeriod}:</strong> {job.request_data?.promotionPeriod || (job.request_data as any)?.promotion_period}
              </Text>
            </div>
            <div style={{ marginBottom: '6px', display: 'flex', gap: '16px', flexWrap: 'wrap' }}>
              <Text type="secondary" style={{ fontSize: '12px' }}>
                <strong>{t.created}:</strong> {moment(job.created_at).format('YYYY-MM-DD HH:mm')}
              </Text>
              {job.status !== 'pending' && job.status !== 'running' && (
                <Text type="secondary" style={{ fontSize: '12px' }}>
                  <strong>{t.duration}:</strong> {formatDuration(job.started_at, job.completed_at)}
                </Text>
              )}
            </div>
            {job.status !== 'completed' && (
              <div style={{ width: '100%', marginTop: '8px' }}>
                <Progress
                  percent={getProgressPercent(job)}
                  size="small"
                  status={job.status === 'failed' ? 'exception' : 'normal'}
                  showInfo={false}
                />
              </div>
            )}
            {job.error && (
              <div style={{ marginTop: '6px' }}>
                <Text type="danger" style={{ fontSize: '12px' }}>
                  <strong>{t.error}:</strong> {job.error}
                </Text>
              </div>
            )}
          </div>
        }
      />
    </List.Item>
  );

  const getJobCountByStatus = (status: JobStatusType): number => {
    return jobs.filter(j => j.status === status).length;
  };

  return (
    <div>
      <Card
        title={
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Title level={4} style={{ margin: 0, color: '#262626' }}>
              {t.forecastJobs} ({jobs.length})
            </Title>
            {jobs.length > 0 && (
              <Space size="small">
                <Tag color="orange" style={{ borderRadius: '8px', padding: '2px 8px' }}>
                  {t.pending}: {getJobCountByStatus('pending')}
                </Tag>
                <Tag color="blue" style={{ borderRadius: '8px', padding: '2px 8px' }}>
                  {t.running}: {getJobCountByStatus('running')}
                </Tag>
                <Tag color="green" style={{ borderRadius: '8px', padding: '2px 8px' }}>
                  {t.completed}: {getJobCountByStatus('completed')}
                </Tag>
                <Tag color="red" style={{ borderRadius: '8px', padding: '2px 8px' }}>
                  {t.failed}: {getJobCountByStatus('failed')}
                </Tag>
              </Space>
            )}
          </div>
        }
        style={{ borderRadius: '8px' }}
        bodyStyle={{ padding: '16px' }}
      >
        {jobs.length === 0 ? (
          <Empty
            description={t.noForecastJobs}
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            style={{ margin: '40px 0' }}
          />
        ) : (
          <List
            dataSource={jobs}
            renderItem={renderJobItem}
            style={{ maxHeight: '600px', overflowY: 'auto' }}
            split={false}
          />
        )}
      </Card>
    </div>
  );
};

export default JobStatus;