import React from 'react';

const Chat: React.FC = () => {
  return (
    <div className="flex flex-col h-[calc(100vh-8rem)]">
      <h1 className="text-3xl font-bold mb-6">聊天问答</h1>
      <div className="flex-1 border rounded-lg bg-muted/30 p-4 mb-4 overflow-y-auto">
        <div className="flex flex-col gap-4">
          <p className="text-center text-muted-foreground text-sm">选择一个知识库开始对话</p>
        </div>
      </div>
      <div className="flex gap-2">
        <input 
          type="text" 
          placeholder="输入您的问题..." 
          className="flex-1 px-4 py-2 border rounded-md focus:outline-none focus:ring-2 focus:ring-primary"
        />
        <button className="px-6 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors">
          发送
        </button>
      </div>
    </div>
  );
};

export default Chat;
