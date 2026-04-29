import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Search, BookOpen, Loader2, AlertCircle, BarChart3, Eye, EyeOff } from 'lucide-react';
import { kbApi, retrievalApi } from '../../api';
import type { RetrievalDebugResponse } from '../../types';

/** embedding 向量条形图：展示所有维度 */
const EmbeddingBarChart: React.FC<{ vector: number[]; label: string }> = ({ vector, label }) => {
  // 归一化到 [-1, 1] 区间，再映射到百分比
  const maxAbs = Math.max(...vector.map(Math.abs), 1e-6);
  return (
    <div className="space-y-1">
      <div className="text-xs font-medium text-muted-foreground">{label}（{vector.length} 维）</div>
      <div className="flex items-end gap-px h-12 overflow-hidden">
        {vector.map((val, i) => {
          const ratio = val / maxAbs;
          const isPositive = ratio >= 0;
          const height = Math.abs(ratio) * 100;
          return (
            <div
              key={i}
              className="flex-shrink-0 w-px transition-all"
              style={{
                height: `${height}%`,
                backgroundColor: isPositive
                  ? `rgba(34,197,94,${0.3 + Math.abs(ratio) * 0.7})`
                  : `rgba(239,68,68,${0.3 + Math.abs(ratio) * 0.7})`,
                alignSelf: isPositive ? 'flex-end' : 'flex-start',
              }}
              title={`dim[${i}]: ${val.toFixed(4)}`}
            />
          );
        })}
      </div>
    </div>
  );
};

const RetrievalDebug: React.FC = () => {
  const [query, setQuery] = useState('');
  const [selectedKbId, setSelectedKbId] = useState('');
  const [topK, setTopK] = useState(6);
  const [includeEmbeddings, setIncludeEmbeddings] = useState(false);
  const [result, setResult] = useState<RetrievalDebugResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const { data: knowledgeBases = [], isLoading: kbLoading } = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: kbApi.list,
  });

  const handleDebug = async () => {
    if (!selectedKbId || !query.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await retrievalApi.debug({
        knowledge_base_id: selectedKbId,
        query: query.trim(),
        top_k: topK,
        include_embeddings: includeEmbeddings,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : '调试请求失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div className="border-b pb-4">
        <h1 className="text-3xl font-bold flex items-center gap-3">
          <BarChart3 size={28} className="text-primary" />
          检索调试
        </h1>
        <p className="mt-2 text-muted-foreground">
          单独测试检索质量：输入问题，查看召回的 chunks 及其相似度分数，不调用 LLM。
        </p>
      </div>

      <div className="bg-card border rounded-xl p-6 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="space-y-2">
            <label className="text-sm font-medium">知识库</label>
            {kbLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 size={14} className="animate-spin" />
                加载中...
              </div>
            ) : (
              <select
                value={selectedKbId}
                onChange={(e) => setSelectedKbId(e.target.value)}
                className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary"
              >
                <option value="">请选择知识库</option>
                {knowledgeBases.map((kb) => (
                  <option key={kb.id} value={kb.id}>{kb.name}</option>
                ))}
              </select>
            )}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium">Top-K</label>
            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary"
            />
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium">操作</label>
            <button
              onClick={handleDebug}
              disabled={loading || !selectedKbId || !query.trim()}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition hover:bg-primary/90 disabled:opacity-50"
            >
              {loading ? (
                <Loader2 size={16} className="animate-spin" />
              ) : (
                <Search size={16} />
              )}
              {loading ? '检索中...' : '仅检索'}
            </button>
          </div>
        </div>

        <div className="space-y-2">
          <label className="text-sm font-medium">问题文本</label>
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="输入你想测试的问题，例如：差旅审批需要谁确认？"
            className="w-full min-h-[80px] rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary resize-y"
          />
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setIncludeEmbeddings(!includeEmbeddings)}
            className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm transition ${
              includeEmbeddings
                ? 'border-primary bg-primary/10 text-primary'
                : 'hover:bg-secondary'
            }`}
          >
            {includeEmbeddings ? <Eye size={14} /> : <EyeOff size={14} />}
            {includeEmbeddings ? '包含 Embedding 向量' : '不包含 Embedding'}
          </button>
          <span className="text-xs text-muted-foreground">
            开启后返回完整 embedding 向量数据
          </span>
        </div>
      </div>

      {error && (
        <div className="bg-destructive/10 border border-destructive/20 rounded-xl p-4 flex items-center gap-3 text-destructive">
          <AlertCircle size={20} />
          <span>{error}</span>
        </div>
      )}

      {result && (
        <div className="space-y-6">
          <div className="bg-card border rounded-xl p-6">
            <h2 className="text-lg font-bold mb-4 flex items-center gap-2">
              <BookOpen size={20} className="text-primary" />
              检索结果概览
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
              <div className="bg-secondary/50 rounded-lg p-3">
                <div className="text-muted-foreground">Embedding 模型</div>
                <div className="font-medium mt-1">{result.embedding_model}</div>
              </div>
              <div className="bg-secondary/50 rounded-lg p-3">
                <div className="text-muted-foreground">模型键</div>
                <div className="font-medium mt-1">{result.query_embedding_model_key}</div>
              </div>
              <div className="bg-secondary/50 rounded-lg p-3">
                <div className="text-muted-foreground">召回数量</div>
                <div className="font-medium mt-1">{result.chunks.length}</div>
              </div>
            </div>
          </div>

          {/* Query Embedding 可视化 */}
          {result.query_embedding && (
            <div className="bg-card border rounded-xl p-6">
              <h3 className="font-bold mb-3">Query Embedding</h3>
              <EmbeddingBarChart vector={result.query_embedding} label={`Query: "${result.query}"`} />
            </div>
          )}

          <div className="bg-card border rounded-xl overflow-hidden">
            <div className="px-6 py-4 border-b bg-muted/20">
              <h3 className="font-bold">Top-K 召回详情</h3>
            </div>
            <div className="divide-y">
              {result.chunks.map((chunk, index) => (
                <div key={chunk.chunk_id} className="p-6 hover:bg-muted/10 transition-colors">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-primary/10 text-primary text-sm font-bold">
                        {index + 1}
                      </span>
                      <span className="font-medium">{chunk.source_label}</span>
                    </div>
                    <div className="flex items-center gap-4 text-sm">
                      <span className="text-muted-foreground">Token 数: {chunk.token_count}</span>
                      <span className={`font-bold ${chunk.score >= 0.8 ? 'text-green-600' : chunk.score >= 0.6 ? 'text-yellow-600' : 'text-red-600'}`}>
                        相似度: {chunk.score.toFixed(4)}
                      </span>
                    </div>
                  </div>
                  <p className="text-sm text-muted-foreground pl-10">{chunk.content_preview}</p>
                  {chunk.embedding && (
                    <div className="pl-10 mt-3">
                      <EmbeddingBarChart vector={chunk.embedding} label="Chunk Embedding" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="bg-card border rounded-xl">
            <div className="px-6 py-4 border-b bg-muted/20 flex items-center justify-between">
              <h3 className="font-bold">上下文预览</h3>
              <span className="text-xs text-muted-foreground">最终传入 LLM 的上下文格式</span>
            </div>
            <div className="p-6">
              <pre className="text-sm whitespace-pre-wrap font-mono bg-secondary/30 rounded-lg p-4 overflow-auto max-h-[400px]">
                {result.context_text}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default RetrievalDebug;