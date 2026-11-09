import { createContext, useContext, useState, type ReactNode } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";

import { Sidebar } from "@/components/Sidebar";
import { useAppData } from "@/context/AppDataContext";
import { cn } from "@/lib/cn";

interface ShellContextValue {
  openSidebar: () => void;
  sidebarCollapsed: boolean;
}

const ShellContext = createContext<ShellContextValue | null>(null);

export function useShell(): ShellContextValue {
  const context = useContext(ShellContext);
  if (!context) {
    throw new Error("useShell must be used inside AppShell.");
  }
  return context;
}

export function AppShell({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const { conversations, documents } = useAppData();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const activeConversationId = searchParams.get("conversation");
  const documentsActive = location.pathname.startsWith("/documents");

  const openSidebar = () => {
    setMobileOpen(true);
    setCollapsed(false);
  };

  return (
    <ShellContext.Provider value={{ openSidebar, sidebarCollapsed: collapsed }}>
      <div className="min-h-screen bg-surface">
        <Sidebar
          conversations={conversations}
          documentsCount={documents.length}
          activeConversationId={activeConversationId}
          documentsActive={documentsActive}
          open={mobileOpen}
          collapsed={collapsed}
          onClose={() => setMobileOpen(false)}
          onCollapse={() => setCollapsed((current) => !current)}
          onNewConversation={() => {
            navigate("/chat");
            setMobileOpen(false);
          }}
          onSelectConversation={(conversationId) => {
            navigate(`/chat?conversation=${conversationId}`);
            setMobileOpen(false);
          }}
        />

        {mobileOpen && (
          <button
            type="button"
            className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Fermer la navigation"
          />
        )}

        <div
          className={cn(
            "min-h-screen transition-[padding] duration-200",
            collapsed ? "lg:pl-0" : "lg:pl-[280px]",
          )}
        >
          {children}
        </div>
      </div>
    </ShellContext.Provider>
  );
}
