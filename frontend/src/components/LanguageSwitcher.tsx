import React from 'react';
import { Select, Space } from 'antd';
import { GlobalOutlined } from '@ant-design/icons';
import { useLanguage, Language } from '../contexts/LanguageContext';

const { Option } = Select;

interface LanguageSwitcherProps {
  style?: React.CSSProperties;
}

const LanguageSwitcher: React.FC<LanguageSwitcherProps> = ({ style }) => {
  const { language, setLanguage, t } = useLanguage();

  const handleLanguageChange = (value: Language) => {
    setLanguage(value);
  };

  return (
    <Space style={style}>
      <GlobalOutlined style={{ color: '#1890ff' }} />
      <Select
        value={language}
        onChange={handleLanguageChange}
        style={{ width: 120 }}
        size="small"
      >
        <Option value="en">{t.english}</Option>
        <Option value="zh">{t.chinese}</Option>
      </Select>
    </Space>
  );
};

export default LanguageSwitcher;
