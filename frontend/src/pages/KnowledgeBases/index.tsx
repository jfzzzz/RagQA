import React from 'react';

const KnowledgeBases: React.FC = () => {
  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold">知识库管理</h1>
        <button className="px-4 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors">
          创建知识库
        </button>
      </div>
      <div className="p-8 border-2 border-dashed rounded-lg text-center">
        <p className="text-muted-foreground">暂无知识库，点击右上角按钮创建一个吧。</p>
      </div>
    </div>
  );
};

export default KnowledgeBases;
