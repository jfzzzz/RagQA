import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { kbApi } from '../../api';
import { Book, Plus, Loader2 } from 'lucide-react';
import { Link } from 'react-router-dom';

const KBList: React.FC = () => {
  const queryClient = useQueryClient();
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newKB, setNewKB] = useState({ name: '', description: '' });

  const { data: kbs, isLoading } = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: kbApi.list
  });

  const createMutation = useMutation({
    mutationFn: kbApi.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      setShowCreateModal(false);
      setNewKB({ name: '', description: '' });
    }
  });

  if (isLoading) return (
    <div className="flex justify-center items-center h-64">
      <Loader2 className="animate-spin text-primary" size={32} />
    </div>
  );

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold">知识库管理</h1>
        <button 
          onClick={() => setShowCreateModal(true)}
          className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors"
        >
          <Plus size={20} />
          创建知识库
        </button>
      </div>

      {kbs?.length === 0 ? (
        <div className="p-12 border-2 border-dashed rounded-lg text-center">
          <p className="text-muted-foreground mb-4">暂无知识库，快来创建一个吧！</p>
          <button 
            onClick={() => setShowCreateModal(true)}
            className="text-primary font-medium hover:underline"
          >
            立即创建 &rarr;
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {kbs?.map((kb) => (
            <Link 
              key={kb.id} 
              to={`/knowledge-bases/${kb.id}`}
              className="group p-6 border rounded-lg bg-card hover:shadow-md transition-all border-border hover:border-primary/50"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="p-2 bg-primary/10 rounded-md text-primary group-hover:bg-primary group-hover:text-white transition-colors">
                  <Book size={24} />
                </div>
                <span className="text-xs px-2 py-1 bg-secondary rounded-full font-medium">
                  {kb.document_count || 0} 个文档
                </span>
              </div>
              <h3 className="text-xl font-bold mb-2 truncate">{kb.name}</h3>
              <p className="text-sm text-muted-foreground line-clamp-2 h-10 mb-4">
                {kb.description || '暂无描述'}
              </p>
              <div className="text-xs text-muted-foreground pt-4 border-t">
                创建于 {new Date(kb.created_at).toLocaleDateString()}
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* Simple Modal for Creation */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-background w-full max-w-md p-6 rounded-lg shadow-xl border animate-in zoom-in-95 duration-200">
            <h2 className="text-xl font-bold mb-4">创建新知识库</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">名称</label>
                <input 
                  type="text" 
                  value={newKB.name}
                  onChange={(e) => setNewKB({ ...newKB, name: e.target.value })}
                  className="w-full px-3 py-2 border rounded-md focus:ring-2 focus:ring-primary focus:outline-none"
                  placeholder="例如：产品文档"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">描述 (可选)</label>
                <textarea 
                  value={newKB.description}
                  onChange={(e) => setNewKB({ ...newKB, description: e.target.value })}
                  className="w-full px-3 py-2 border rounded-md focus:ring-2 focus:ring-primary focus:outline-none min-h-[100px]"
                  placeholder="简单描述一下这个知识库的内容..."
                />
              </div>
            </div>
            <div className="flex justify-end gap-3 mt-6">
              <button 
                onClick={() => setShowCreateModal(false)}
                className="px-4 py-2 text-sm font-medium hover:bg-secondary rounded-md"
              >
                取消
              </button>
              <button 
                disabled={!newKB.name || createMutation.isPending}
                onClick={() => createMutation.mutate(newKB)}
                className="px-4 py-2 text-sm font-medium bg-primary text-primary-foreground rounded-md hover:bg-primary/90 disabled:opacity-50 flex items-center gap-2"
              >
                {createMutation.isPending && <Loader2 className="animate-spin" size={16} />}
                创建
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default KBList;
