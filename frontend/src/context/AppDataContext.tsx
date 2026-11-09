import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { listConversations, listDocuments } from "@/api/client";
import { ApiError } from "@/api/client";
import type { Conversation, DocumentRecord } from "@/types";

interface AppDataValue {
  conversations: Conversation[];
  conversationsLoading: boolean;
  documents: DocumentRecord[];
  documentsLoading: boolean;
  error: string | null;
  clearError: () => void;
  refreshConversations: () => Promise<void>;
  refreshDocuments: () => Promise<void>;
}

const AppDataContext = createContext<AppDataValue | null>(null);

function messageFrom(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur inattendue est survenue.";
}

export function AppDataProvider({ children }: { children: ReactNode }) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshConversations = useCallback(async () => {
    try {
      setConversations(await listConversations());
    } catch (requestError) {
      setError(messageFrom(requestError));
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  const refreshDocuments = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
    } catch (requestError) {
      setError(messageFrom(requestError));
    } finally {
      setDocumentsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshConversations();
    void refreshDocuments();
  }, [refreshConversations, refreshDocuments]);

  const value = useMemo<AppDataValue>(
    () => ({
      conversations,
      conversationsLoading,
      documents,
      documentsLoading,
      error,
      clearError: () => setError(null),
      refreshConversations,
      refreshDocuments,
    }),
    [
      conversations,
      conversationsLoading,
      documents,
      documentsLoading,
      error,
      refreshConversations,
      refreshDocuments,
    ],
  );

  return <AppDataContext.Provider value={value}>{children}</AppDataContext.Provider>;
}

export function useAppData(): AppDataValue {
  const context = useContext(AppDataContext);
  if (!context) {
    throw new Error("useAppData must be used inside AppDataProvider.");
  }
  return context;
}
