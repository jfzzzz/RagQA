import React from 'react';

const Settings: React.FC = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">设置</h1>
      <div className="p-6 border rounded-lg space-y-4">
        <h2 className="text-xl font-semibold">模型配置</h2>
        <p className="text-sm text-muted-foreground">配置您的 LLM 和 Embedding 模型 Provider。</p>
        {/* 设置项占位 */}
      </div>
    </div>
  );
};

export default Settings;
