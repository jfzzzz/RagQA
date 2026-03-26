import React from 'react';

const Home: React.FC = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">欢迎使用 RagQA</h1>
      <p className="text-muted-foreground">这是一个基于 RAG (Retrieval-Augmented Generation) 的知识库问答系统。</p>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-8">
        <div className="p-6 border rounded-lg bg-card shadow-sm">
          <h2 className="text-xl font-semibold mb-2">📚 知识库管理</h2>
          <p className="text-sm text-muted-foreground mb-4">上传文档、切块、索引并管理您的个人知识库。</p>
          <a href="/knowledge-bases" className="text-primary font-medium hover:underline">去管理 &rarr;</a>
        </div>
        <div className="p-6 border rounded-lg bg-card shadow-sm">
          <h2 className="text-xl font-semibold mb-2">💬 智能对话</h2>
          <p className="text-sm text-muted-foreground mb-4">基于您的知识库进行问答，支持引用来源显示。</p>
          <a href="/chat" className="text-primary font-medium hover:underline">开始聊天 &rarr;</a>
        </div>
      </div>
    </div>
  );
};

export default Home;
