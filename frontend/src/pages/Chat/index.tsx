import React, { useMemo, useState, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Bot, BookOpen, Loader2, MessageSquareText, MoreHorizontal, Pencil, SendHorizonal, Trash2, User, X } from 'lucide-react';

import { chatApi, conversationApi, kbApi } from '../../api';
import type { Citation, Conversation, Message } from '../../types';

type UiMessage = {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: Citation[];
  status: 'completed';
};

const mapToUiMessage = (msg: Message): UiMessage => ({
  id: msg.id,
  role: msg.role as 'user' | 'assistant',
  content: msg.content,
  citations: msg.citations ?? [],
  status: 'completed',
});

const Chat: React.FC = () => {
  const queryClient = useQueryClient();
  const [selectedKnowledgeBaseId, setSelectedKnowledgeBaseId] = useState('');
  const [activeConversation, setActiveConversation] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);

  // 会话管理状态
  const [menuOpenId, setMenuOpenId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const { data: knowledgeBases = [], isLoading: kbLoading } = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: kbApi.list,
  });

  const { data: conversations = [] } = useQuery({
    queryKey: ['conversations'],
    queryFn: conversationApi.list,
  });

  const selectedKnowledgeBase = useMemo(
    () => knowledgeBases.find((item) => item.id === selectedKnowledgeBaseId) ?? null,
    [knowledgeBases, selectedKnowledgeBaseId]
  );

  const renameMutation = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) => conversationApi.update(id, title),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      setEditingId(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => conversationApi.delete(id),
    onSuccess: (_data, id) => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      if (activeConversation?.id === id) {
        setActiveConversation(null);
        setMessages([]);
      }
      setConfirmDeleteId(null);
    },
  });

  const ensureConversation = async () => {
    if (activeConversation) {
      return activeConversation;
    }
    if (!selectedKnowledgeBaseId) {
      throw new Error('请先选择知识库');
    }
    const created = await conversationApi.create(selectedKnowledgeBaseId);
    setActiveConversation(created);
    return created;
  };

  const handleSelectConversation = useCallback(async (conversation: Conversation) => {
    setActiveConversation(conversation);
    setSelectedCitation(null);
    setMessages([]);
    try {
      const history = await conversationApi.getMessages(conversation.id);
      setMessages(history.map(mapToUiMessage));
    } catch {
      setMessages([]);
    }
  }, []);

  const handleNewChat = useCallback(() => {
    setActiveConversation(null);
    setMessages([]);
    setSelectedCitation(null);
  }, []);

  const handleStartRename = (conversation: Conversation) => {
    setMenuOpenId(null);
    setEditingId(conversation.id);
    setEditTitle(conversation.title || '');
  };

  const handleConfirmRename = () => {
    if (editingId && editTitle.trim()) {
      renameMutation.mutate({ id: editingId, title: editTitle.trim() });
    }
  };

  const handleConfirmDelete = () => {
    if (confirmDeleteId) {
      deleteMutation.mutate(confirmDeleteId);
    }
  };

  const appendAssistantPatch = (patch: Partial<{ content: string; citations: Citation[]; status: 'streaming' | 'completed' }>) => {
    setMessages((current) =>
      current.map((message) =>
        message.id === 'assistant-stream'
          ? {
              ...message,
              ...patch,
              citations: patch.citations ?? message.citations,
            }
          : message
      )
    );
  };

  const handleSend = async () => {
    if (!input.trim() || sending) {
      return;
    }

    const question = input.trim();
    setInput('');
    setSending(true);
    setSelectedCitation(null);
    setMessages((current) => [
      ...current,
      {
        id: `user-${Date.now()}`,
        role: 'user',
        content: question,
        citations: [],
        status: 'completed',
      },
      {
        id: 'assistant-stream',
        role: 'assistant',
        content: '',
        citations: [],
        status: 'streaming',
      },
    ]);

    try {
      const conversation = await ensureConversation();
      await chatApi.stream(
        {
          conversation_id: conversation.id,
          content: question,
        },
        {
          onToken: ({ text }) => {
            setMessages((current) =>
              current.map((message) =>
                message.id === 'assistant-stream'
                  ? { ...message, content: message.content + text }
                  : message
              )
            );
          },
          onCitation: (citation) => {
            setMessages((current) =>
              current.map((message) =>
                message.id === 'assistant-stream'
                  ? { ...message, citations: [...message.citations, citation] }
                  : message
              )
            );
          },
          onMessageEnd: ({ message_id, conversation_title }) => {
            appendAssistantPatch({ status: 'completed' });
            setMessages((current) =>
              current.map((message) =>
                message.id === 'assistant-stream' ? { ...message, id: message_id } : message
              )
            );
            // 自动更新会话标题
            if (conversation_title) {
              queryClient.invalidateQueries({ queryKey: ['conversations'] });
              setActiveConversation((prev) =>
                prev ? { ...prev, title: conversation_title } : prev
              );
            }
          },
          onError: ({ message }) => {
            appendAssistantPatch({
              content: `请求失败：${message}`,
              status: 'completed',
            });
          },
        }
      );
    } catch (error) {
      const message = error instanceof Error ? error.message : '发送失败';
      appendAssistantPatch({
        content: `请求失败：${message}`,
        status: 'completed',
      });
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)_280px]">
      <section className="rounded-2xl border bg-card p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2">
          <BookOpen size={18} className="text-primary" />
          <h2 className="font-semibold">会话上下文</h2>
        </div>

        <label className="mb-3 block text-sm text-muted-foreground">知识库</label>
        {kbLoading ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 size={16} className="animate-spin" />
            加载知识库中...
          </div>
        ) : (
          <select
            aria-label="知识库"
            value={selectedKnowledgeBaseId}
            onChange={(event) => {
              setSelectedKnowledgeBaseId(event.target.value);
              setActiveConversation(null);
              setMessages([]);
            }}
            className="mb-6 w-full rounded-xl border bg-background px-3 py-2 text-sm outline-none ring-primary/30 focus:ring-4"
          >
            <option value="">请选择知识库</option>
            {knowledgeBases.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        )}

        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="text-sm font-medium text-foreground">已有会话</div>
            <button
              type="button"
              onClick={handleNewChat}
              className="text-xs text-primary hover:underline"
            >
              新会话
            </button>
          </div>
          {conversations.length === 0 ? (
            <p className="text-sm text-muted-foreground">当前还没有历史会话。</p>
          ) : (
            conversations.map((conversation) => (
              <div
                key={conversation.id}
                className={`relative rounded-xl border px-3 py-3 text-left transition hover:border-primary/40 hover:bg-primary/5 ${
                  activeConversation?.id === conversation.id ? 'border-primary bg-primary/5' : ''
                }`}
              >
                {editingId === conversation.id ? (
                  <div className="flex items-center gap-2">
                    <input
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') handleConfirmRename();
                        if (e.key === 'Escape') setEditingId(null);
                      }}
                      className="flex-1 rounded border bg-background px-2 py-1 text-sm outline-none focus:ring-2 focus:ring-primary"
                      autoFocus
                    />
                    <button
                      type="button"
                      onClick={handleConfirmRename}
                      className="text-xs text-primary hover:underline"
                    >
                      保存
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="text-xs text-muted-foreground hover:underline"
                    >
                      取消
                    </button>
                  </div>
                ) : (
                  <>
                    <button
                      type="button"
                      className="w-full text-left"
                      onClick={() => handleSelectConversation(conversation)}
                    >
                      <div className="text-sm font-medium">
                        {conversation.title || `会话 ${conversation.id.slice(0, 8)}`}
                      </div>
                      <div className="mt-1 text-xs text-muted-foreground">
                        绑定知识库：{conversation.scope.knowledge_base_id.slice(0, 8)}
                      </div>
                    </button>
                    <div className="absolute right-2 top-2">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setMenuOpenId(menuOpenId === conversation.id ? null : conversation.id);
                        }}
                        className="rounded p-1 text-muted-foreground hover:bg-secondary transition-colors"
                      >
                        <MoreHorizontal size={14} />
                      </button>
                      {menuOpenId === conversation.id && (
                        <div className="absolute right-0 top-6 z-10 w-28 rounded-lg border bg-card py-1 shadow-lg">
                          <button
                            type="button"
                            onClick={() => handleStartRename(conversation)}
                            className="flex w-full items-center gap-2 px-3 py-1.5 text-sm hover:bg-secondary transition-colors"
                          >
                            <Pencil size={12} />
                            重命名
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setMenuOpenId(null);
                              setConfirmDeleteId(conversation.id);
                            }}
                            className="flex w-full items-center gap-2 px-3 py-1.5 text-sm text-destructive hover:bg-destructive/10 transition-colors"
                          >
                            <Trash2 size={12} />
                            删除
                          </button>
                        </div>
                      )}
                    </div>
                  </>
                )}
              </div>
            ))
          )}
        </div>
      </section>

      {/* 删除确认弹窗 */}
      {confirmDeleteId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-80 rounded-xl border bg-card p-6 shadow-xl">
            <h3 className="text-lg font-semibold">确认删除</h3>
            <p className="mt-2 text-sm text-muted-foreground">
              删除后无法恢复，该会话的所有消息和引用来源都将被清除。
            </p>
            <div className="mt-5 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setConfirmDeleteId(null)}
                className="rounded-lg border px-4 py-2 text-sm hover:bg-secondary transition-colors"
              >
                取消
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleteMutation.isPending}
                className="rounded-lg bg-destructive px-4 py-2 text-sm font-medium text-destructive-foreground hover:bg-destructive/90 transition-colors disabled:opacity-50"
              >
                {deleteMutation.isPending ? '删除中...' : '删除'}
              </button>
            </div>
          </div>
        </div>
      )}

      <section className="flex min-h-[70vh] flex-col rounded-2xl border bg-card shadow-sm">
        <div className="border-b px-6 py-4">
          <h1 className="text-2xl font-semibold">阶段 2 聊天问答</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {selectedKnowledgeBase ? `当前知识库：${selectedKnowledgeBase.name}` : '先选择知识库，再开始提问'}
          </p>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-6 py-5">
          {messages.length === 0 ? (
            <div className="rounded-2xl border border-dashed p-8 text-center text-sm text-muted-foreground">
              选择知识库后，输入你的第一个问题。回答会以 SSE 方式逐步渲染，并在结束后显示引用来源。
            </div>
          ) : (
            messages.map((message) => (
              <article
                key={message.id}
                className={`rounded-2xl border p-4 ${
                  message.role === 'user' ? 'ml-12 bg-primary/5' : 'mr-12 bg-background'
                }`}
              >
                <div className="mb-3 flex items-center gap-2 text-sm font-medium">
                  {message.role === 'user' ? <User size={16} /> : <Bot size={16} />}
                  <span>{message.role === 'user' ? '你' : '助手'}</span>
                  {message.id === 'assistant-stream' && <Loader2 size={14} className="animate-spin text-primary" />}
                </div>
                <p className="whitespace-pre-wrap text-sm leading-6">{message.content || '...'}</p>
                {message.citations.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {message.citations.map((citation) => (
                      <button
                        key={`${message.id}-${citation.source_id}`}
                        type="button"
                        onClick={() => setSelectedCitation(citation)}
                        className="rounded-full border px-3 py-1 text-xs font-medium text-primary transition hover:bg-primary/10"
                      >
                        {citation.source_id} · {citation.source_label}
                      </button>
                    ))}
                  </div>
                )}
              </article>
            ))
          )}
        </div>

        <div className="border-t px-6 py-4">
          <div className="flex gap-3">
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  void handleSend();
                }
              }}
              placeholder="输入你的问题，例如：差旅审批需要谁确认？"
              className="flex-1 rounded-xl border bg-background px-4 py-3 text-sm outline-none ring-primary/30 focus:ring-4"
            />
            <button
              type="button"
              onClick={() => void handleSend()}
              disabled={sending}
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-3 text-sm font-medium text-primary-foreground transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {sending ? <Loader2 size={16} className="animate-spin" /> : <SendHorizonal size={16} />}
              发送
            </button>
          </div>
        </div>
      </section>

      <aside className="rounded-2xl border bg-card p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2">
          <MessageSquareText size={18} className="text-primary" />
          <h2 className="font-semibold">来源预览</h2>
        </div>

        {selectedCitation ? (
          <div className="space-y-4">
            <div>
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Source</div>
              <div className="mt-1 font-medium">{selectedCitation.source_id}</div>
            </div>
            <div>
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Document</div>
              <div className="mt-1 font-medium">
                {selectedCitation.document_title || selectedCitation.source_label}
              </div>
            </div>
            <div>
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Label</div>
              <div className="mt-1 font-medium">{selectedCitation.source_label}</div>
            </div>
            <div>
              <div className="text-xs uppercase tracking-wide text-muted-foreground">Snippet</div>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-foreground">
                {selectedCitation.snippet}
              </p>
            </div>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            回答完成后，点击右侧来源标签即可在这里查看片段摘要。
          </p>
        )}
      </aside>
    </div>
  );
};

export default Chat;