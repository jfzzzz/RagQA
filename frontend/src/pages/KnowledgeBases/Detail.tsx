import React, { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { kbApi, documentApi } from '../../api';
import {
  ArrowLeft,
  Upload,
  FileText,
  Trash2,
  Loader2,
  CheckCircle2,
  Clock,
  XCircle,
  RefreshCw
} from 'lucide-react';

const KBDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const [uploading, setUploading] = useState(false);

  const { data: kb, isLoading: kbLoading } = useQuery({
    queryKey: ['knowledge-base', id],
    queryFn: () => kbApi.get(id!),
    enabled: !!id
  });

  const { data: documents, isLoading: docsLoading } = useQuery({
    queryKey: ['documents', id],
    queryFn: () => documentApi.list(id!),
    enabled: !!id,
    refetchInterval: (query) => {
      const hasPending = query.state.data?.some(
        doc => doc.index_status === 'pending' || doc.index_status === 'processing'
      );
      return hasPending ? 3000 : false;
    }
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => documentApi.upload(id!, file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents', id] });
    }
  });

  const deleteMutation = useMutation({
    mutationFn: documentApi.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents', id] });
    }
  });

  const reindexMutation = useMutation({
    mutationFn: documentApi.reindex,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents', id] });
    }
  });

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    setUploading(true);
    try {
      await uploadMutation.mutateAsync(file);
    } catch (err) {
      console.error(err);
    } finally {
      setUploading(false);
      e.target.value = ''; // Reset input
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed': return <CheckCircle2 className="text-green-500" size={16} />;
      case 'failed': return <XCircle className="text-destructive" size={16} />;
      case 'processing': return <Loader2 className="animate-spin text-primary" size={16} />;
      default: return <Clock className="text-muted-foreground" size={16} />;
    }
  };

  if (kbLoading) return (
    <div className="flex justify-center items-center h-64">
      <Loader2 className="animate-spin text-primary" size={32} />
    </div>
  );

  if (!kb) return <div>未找到知识库</div>;

  return (
    <div className="space-y-6 pb-12">
      <div className="flex items-center gap-4">
        <Link to="/knowledge-bases" className="p-2 hover:bg-secondary rounded-full transition-colors">
          <ArrowLeft size={20} />
        </Link>
        <div>
          <h1 className="text-3xl font-bold">{kb.name}</h1>
          <p className="text-muted-foreground">{kb.description || '暂无描述'}</p>
        </div>
      </div>

      <div className="flex justify-between items-center p-6 border rounded-lg bg-card shadow-sm">
        <div className="flex items-center gap-4">
          <div className="p-3 bg-primary/10 rounded-full text-primary">
            <Upload size={24} />
          </div>
          <div>
            <h3 className="font-bold">上传文档</h3>
            <p className="text-sm text-muted-foreground">支持 PDF, DOCX, Markdown, TXT (最大 50MB)</p>
          </div>
        </div>
        <label className="relative cursor-pointer px-6 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors flex items-center gap-2">
          {uploading ? <Loader2 className="animate-spin" size={20} /> : <Upload size={20} />}
          {uploading ? '上传中...' : '选择文件'}
          <input 
            type="file" 
            className="hidden" 
            accept=".pdf,.docx,.md,.txt"
            onChange={handleFileUpload}
            disabled={uploading}
          />
        </label>
      </div>

      <div className="bg-card border rounded-lg overflow-hidden">
        <div className="p-4 border-b bg-muted/20">
          <h3 className="font-bold flex items-center gap-2">
            <FileText size={18} />
            已上传文档 ({documents?.length || 0})
          </h3>
        </div>
        
        {docsLoading ? (
          <div className="p-8 text-center text-muted-foreground">加载文档列表中...</div>
        ) : documents?.length === 0 ? (
          <div className="p-12 text-center text-muted-foreground">尚未上传任何文档</div>
        ) : (
          <div className="divide-y">
            {documents?.map((doc) => (
              <div key={doc.id} className="p-4 flex items-center justify-between hover:bg-muted/10 transition-colors">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="p-2 bg-secondary rounded text-muted-foreground">
                    <FileText size={20} />
                  </div>
                  <div className="min-w-0">
                    <p className="font-medium truncate">{doc.filename}</p>
                    <div className="flex items-center gap-4 text-xs text-muted-foreground mt-1">
                      <span>{(doc.file_size / 1024 / 1024).toFixed(2)} MB</span>
                      <span className="flex items-center gap-1">
                        {getStatusIcon(doc.index_status)}
                        索引: {doc.index_status}
                      </span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => reindexMutation.mutate(doc.id)}
                    disabled={reindexMutation.isPending || doc.index_status === 'processing'}
                    className="p-2 text-muted-foreground hover:text-primary hover:bg-primary/10 rounded-md transition-all disabled:opacity-50"
                    title="重新索引"
                  >
                    {reindexMutation.isPending ? <Loader2 className="animate-spin" size={18} /> : <RefreshCw size={18} />}
                  </button>
                  <button
                    onClick={() => deleteMutation.mutate(doc.id)}
                    className="p-2 text-muted-foreground hover:text-destructive hover:bg-destructive/10 rounded-md transition-all"
                    title="删除文档"
                  >
                    <Trash2 size={18} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default KBDetail;
