import React from 'react';
import { Layout, Typography } from 'antd';
import { CopyrightOutlined } from '@ant-design/icons';
import { useLanguage } from '../contexts/LanguageContext';

const { Footer: AntFooter } = Layout;
const { Text } = Typography;

const Footer: React.FC = () => {
  const { t } = useLanguage();
  
  return (
    <AntFooter style={{ 
      background: 'linear-gradient(135deg, #1d2939, #344054)', 
      color: 'rgba(255, 255, 255, 0.85)',
      marginTop: 'auto',
      padding: '24px',
      borderTop: '1px solid #eaecf0'
    }}>
      <div style={{ 
        maxWidth: '1200px', 
        margin: '0 auto',
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '16px'
      }}>
        <Text style={{ color: 'rgba(255, 255, 255, 0.65)' }}>
          <CopyrightOutlined /> 2025 Retail Forecasting. {t.allRightsReserved}.
        </Text>
        <Text style={{ color: 'rgba(255, 255, 255, 0.65)' }}>
          {t.poweredByAzure}
        </Text>
      </div>
    </AntFooter>
  );
};

export default Footer;
