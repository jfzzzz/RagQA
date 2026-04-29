export interface KnowledgeBase {
  id: string;
  name: string;
  description?: string;
  status: 'active' | 'archived';
  created_at: string;
  updated_at: string;
  document_count?: number;
}

export interface Document {
  id: string;
  knowledge_base_id: string;
  filename: string;
  file_ext: string;
  mime_type: string;
  file_size: number;
  parse_status: 'pending' | 'processing' | 'completed' | 'failed';
  index_status: 'pending' | 'processing' | 'completed' | 'failed';
  error_message?: string;
  created_at: string;
  updated_at: string;
}

export interface Job {
  id: string;
  job_type: 'index' | 'reindex' | 'delete';
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  error_message?: string;
  started_at?: string;
  finished_at?: string;
}

export interface CreateKBRequest {
  name: string;
  description?: string;
}

export interface UploadDocumentResponse {
  document_id: string;
  job_id: string;
  status: string;
}

export interface ConversationScope {
  id: string;
  knowledge_base_id: string;
  is_active: boolean;
  created_at: string;
}

export interface Conversation {
  id: string;
  title?: string;
  created_at: string;
  updated_at: string;
  scope: ConversationScope;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  status: 'streaming' | 'completed' | 'failed';
  content: string;
  created_at: string;
  updated_at: string;
  citations?: Citation[];
}

export interface Citation {
  source_id: string;
  document_title?: string;
  source_label: string;
  snippet: string;
  chunk_id: string;
}

export interface RetrievalDebugChunk {
  chunk_id: string;
  source_label: string;
  content_preview: string;
  score: number;
  token_count: number;
  embedding?: number[];
}

export interface RetrievalDebugResponse {
  query: string;
  embedding_model: string;
  query_embedding_model_key: string;
  query_embedding?: number[];
  chunks: RetrievalDebugChunk[];
  context_text: string;
}

export interface RetrievalDebugRequest {
  knowledge_base_id: string;
  query: string;
  top_k?: number;
  include_embeddings?: boolean;
}

export interface RetrievalLog {
  id: string;
  conversation_id: string;
  user_message_id: string;
  query_text: string;
  results: Array<{
    source_id: string;
    chunk_id: string;
    score: number;
    source_label: string;
  }>;
  context_snapshot: Array<{
    source_id: string;
    content: string;
    source_label: string;
  }>;
  created_at: string;
}

export interface ChatStreamRequest {
  conversation_id: string;
  content: string;
  model_key?: string;
}

export interface ChatStreamEventMap {
  message_start: {
    conversation_id: string;
    user_message_id: string;
  };
  token: {
    text: string;
  };
  citation: Citation;
  message_end: {
    message_id: string;
    conversation_title?: string;
  };
  error: {
    message: string;
  };
}
