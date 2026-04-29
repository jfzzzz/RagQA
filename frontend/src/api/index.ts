import {
  type KnowledgeBase,
  type Document,
  type Job,
  type CreateKBRequest,
  type UploadDocumentResponse,
  type Conversation,
  type Message,
  type Citation,
  type RetrievalDebugRequest,
  type RetrievalDebugResponse,
  type RetrievalLog,
  type ChatStreamRequest,
  type ChatStreamEventMap,
} from '../types';

const API_BASE = '/api';

interface ApiResponse<T> {
  code: number;
  data: T;
  msg: string;
}

const handleResponse = async <T>(res: Response): Promise<T> => {
  if (!res.ok) {
    throw new Error(`HTTP 错误: ${res.status}`);
  }
  const json: ApiResponse<T> = await res.json();
  if (json.code !== 200 && json.code !== 0) { // 兼容 0 或 200 作为成功码
    throw new Error(json.msg || '请求失败');
  }
  return json.data;
};

export const kbApi = {
  list: async (): Promise<KnowledgeBase[]> => {
    const res = await fetch(`${API_BASE}/knowledge-bases`);
    return handleResponse<KnowledgeBase[]>(res);
  },
  
  create: async (data: CreateKBRequest): Promise<KnowledgeBase> => {
    const res = await fetch(`${API_BASE}/knowledge-bases`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse<KnowledgeBase>(res);
  },
  
  get: async (id: string): Promise<KnowledgeBase> => {
    const res = await fetch(`${API_BASE}/knowledge-bases/${id}`);
    return handleResponse<KnowledgeBase>(res);
  }
};

export const documentApi = {
  list: async (kbId: string): Promise<Document[]> => {
    const res = await fetch(`${API_BASE}/documents?knowledge_base_id=${kbId}`);
    return handleResponse<Document[]>(res);
  },
  
  upload: async (kbId: string, file: File): Promise<UploadDocumentResponse> => {
    const formData = new FormData();
    formData.append('knowledge_base_id', kbId);
    formData.append('file', file);
    
    const res = await fetch(`${API_BASE}/documents`, {
      method: 'POST',
      body: formData,
    });
    return handleResponse<UploadDocumentResponse>(res);
  },
  
  delete: async (id: string): Promise<void> => {
    const res = await fetch(`${API_BASE}/documents/${id}`, { method: 'DELETE' });
    if (!res.ok) {
      const json = await res.json().catch(() => ({}));
      throw new Error(json.msg || `HTTP 错误: ${res.status}`);
    }
  },

  reindex: async (id: string): Promise<UploadDocumentResponse> => {
    const res = await fetch(`${API_BASE}/documents/${id}/reindex`, { method: 'POST' });
    return handleResponse<UploadDocumentResponse>(res);
  }
};

export const jobApi = {
  get: async (id: string): Promise<Job> => {
    const res = await fetch(`${API_BASE}/jobs/${id}`);
    return handleResponse<Job>(res);
  }
};

export const conversationApi = {
  list: async (): Promise<Conversation[]> => {
    const res = await fetch(`${API_BASE}/conversations`);
    return handleResponse<Conversation[]>(res);
  },

  create: async (knowledgeBaseId: string): Promise<Conversation> => {
    const res = await fetch(`${API_BASE}/conversations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ knowledge_base_id: knowledgeBaseId }),
    });
    return handleResponse<Conversation>(res);
  },

  getMessages: async (id: string): Promise<Message[]> => {
    const res = await fetch(`${API_BASE}/conversations/${id}/messages`);
    return handleResponse<Message[]>(res);
  },

  update: async (id: string, title: string): Promise<Conversation> => {
    const res = await fetch(`${API_BASE}/conversations/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    });
    return handleResponse<Conversation>(res);
  },

  delete: async (id: string): Promise<void> => {
    const res = await fetch(`${API_BASE}/conversations/${id}`, { method: 'DELETE' });
    if (!res.ok) {
      const json = await res.json().catch(() => ({}));
      throw new Error(json.msg || `HTTP 错误: ${res.status}`);
    }
  },
};

export const retrievalApi = {
  debug: async (payload: RetrievalDebugRequest): Promise<RetrievalDebugResponse> => {
    const res = await fetch(`${API_BASE}/retrieval/debug`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<RetrievalDebugResponse>(res);
  },

  getConversationLogs: async (conversationId: string): Promise<RetrievalLog[]> => {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/retrieval-logs`);
    return handleResponse<RetrievalLog[]>(res);
  },
};

type StreamHandlers = {
  onMessageStart?: (payload: ChatStreamEventMap['message_start']) => void;
  onToken?: (payload: ChatStreamEventMap['token']) => void;
  onCitation?: (payload: Citation) => void;
  onMessageEnd?: (payload: ChatStreamEventMap['message_end']) => void;
  onError?: (payload: ChatStreamEventMap['error']) => void;
};

const dispatchStreamEvent = (event: string, payload: string, handlers: StreamHandlers) => {
  const data = JSON.parse(payload);
  switch (event) {
    case 'message_start':
      handlers.onMessageStart?.(data);
      break;
    case 'token':
      handlers.onToken?.(data);
      break;
    case 'citation':
      handlers.onCitation?.(data);
      break;
    case 'message_end':
      handlers.onMessageEnd?.(data);
      break;
    case 'error':
      handlers.onError?.(data);
      break;
    default:
      break;
  }
};

export const chatApi = {
  stream: async (payload: ChatStreamRequest, handlers: StreamHandlers): Promise<void> => {
    const res = await fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok || !res.body) {
      throw new Error(`HTTP 错误: ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split('\n\n');
      buffer = blocks.pop() ?? '';

      for (const block of blocks) {
        const lines = block.split('\n');
        const eventLine = lines.find((line) => line.startsWith('event: '));
        const dataLine = lines.find((line) => line.startsWith('data: '));
        if (!eventLine || !dataLine) {
          continue;
        }
        dispatchStreamEvent(eventLine.slice(7), dataLine.slice(6), handlers);
      }
    }
  },
};
