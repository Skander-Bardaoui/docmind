export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export type DocumentStatus = "pending" | "indexed" | "failed";

export interface DocumentRecord {
  id: string;
  user_id: string;
  filename: string;
  mime_type: string;
  size: number;
  status: DocumentStatus;
  error_message: string | null;
  created_at: string;
}

export interface Source {
  index: number;
  filename: string;
  page: number | null;
  excerpt: string;
  score: number;
}

export interface ChatResponse {
  conversation_id: string;
  answer: string;
  sources: Source[];
}

export interface Conversation {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
}

export type MessageRole = "user" | "assistant";

export interface Message {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  sources: Source[];
  created_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export interface ChatStreamPayload {
  message: string;
  conversation_id?: string | null;
  document_ids?: string[] | null;
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  sources: Source[];
  created_at: string;
  streaming?: boolean;
  failed?: boolean;
}

export interface SourceEvent {
  conversation_id: string;
  answer: string;
  sources: Source[];
}
