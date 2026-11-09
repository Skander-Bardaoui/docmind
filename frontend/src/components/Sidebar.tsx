import { useEffect, useMemo, useRef, useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Files,
  LogOut,
  MessageSquare,
  Network,
  PanelLeftClose,
  Plus,
  Search,
  X,
} from "lucide-react";

import { Logo } from "@/components/Logo";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/cn";
import type { Conversation } from "@/types";

interface SidebarProps {
  conversations: Conversation[];
  documentsCount: number;
  activeConversationId: string | null;
  documentsActive: boolean;
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
  onCollapse: () => void;
  onNewConversation: () => void;
  onSelectConversation: (conversationId: string) => void;
}

interface ConversationGroup {
  label: string;
  conversations: Conversation[];
}

function groupConversations(conversations: Conversation[]): ConversationGroup[] {
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const weekStart = new Date(todayStart);
  weekStart.setDate(weekStart.getDate() - 7);

  const groups: ConversationGroup[] = [
    { label: "Aujourd'hui", conversations: [] },
    { label: "Cette semaine", conversations: [] },
    { label: "Plus ancien", conversations: [] },
  ];

  for (const conversation of conversations) {
    const createdAt = new Date(conversation.created_at);
    if (createdAt >= todayStart) {
      groups[0].conversations.push(conversation);
    } else if (createdAt >= weekStart) {
      groups[1].conversations.push(conversation);
    } else {
      groups[2].conversations.push(conversation);
    }
  }

  return groups.filter((group) => group.conversations.length > 0);
}

export function Sidebar({
  conversations,
  documentsCount,
  activeConversationId,
  documentsActive,
  open,
  collapsed,
  onClose,
  onCollapse,
  onNewConversation,
  onSelectConversation,
}: SidebarProps) {
  const { user, logout } = useAuth();
  const [query, setQuery] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);
  const initials = user ? user.email.slice(0, 2).toUpperCase() : "DM";

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase("fr");
    if (!needle) return conversations;
    return conversations.filter((conversation) =>
      conversation.title.toLocaleLowerCase("fr").includes(needle),
    );
  }, [conversations, query]);

  const groups = useMemo(() => groupConversations(filtered), [filtered]);

  return (
    <aside
      className={cn(
        "fixed inset-y-0 left-0 z-50 flex w-[280px] flex-col border-r border-outline-variant/50 bg-surface-container-low shadow-subtle transition-transform duration-200",
        open ? "translate-x-0" : "-translate-x-full",
        !collapsed && "lg:translate-x-0",
      )}
      aria-label="Navigation principale"
    >
      <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-space-md pt-space-lg">
        <div className="flex items-center justify-between pb-space-lg">
          <NavLink to="/chat" onClick={onClose}>
            <Logo size={32} />
          </NavLink>
          <button
            type="button"
            className="icon-button hidden lg:inline-flex"
            onClick={onCollapse}
            title="Replier la barre latérale"
            aria-label="Replier la barre latérale"
          >
            <PanelLeftClose size={18} strokeWidth={1.5} />
          </button>
          <button
            type="button"
            className="icon-button lg:hidden"
            onClick={onClose}
            title="Fermer la navigation"
            aria-label="Fermer la navigation"
          >
            <X size={18} strokeWidth={1.5} />
          </button>
        </div>

        <div className="pb-space-md">
          <button
            type="button"
            className="flex h-9 w-full items-center justify-center gap-space-sm rounded-lg bg-primary-container text-body-sm font-medium text-on-primary-container shadow-subtle transition-colors hover:bg-primary-container/90"
            onClick={onNewConversation}
          >
            <Plus size={18} strokeWidth={1.5} />
            <span>Nouvelle conversation</span>
          </button>
        </div>

        <div className="pb-space-lg">
          <div className="relative flex items-center">
            <Search
              className="pointer-events-none absolute left-space-sm text-on-surface-variant"
              size={16}
              strokeWidth={1.5}
            />
            <input
              ref={searchRef}
              type="text"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className="h-9 w-full rounded-lg border border-transparent bg-surface pl-8 pr-9 text-body-sm text-on-surface placeholder:text-outline focus:border-primary-container focus:outline-none focus:ring-1 focus:ring-primary-container"
              placeholder="Rechercher dans les notes..."
              aria-label="Rechercher une conversation"
            />
            <span className="pointer-events-none absolute right-space-sm font-mono text-label-sm text-outline">
              ⌘K
            </span>
          </div>
        </div>

        <nav className="flex flex-1 flex-col gap-space-lg" aria-label="Conversations">
          {groups.length === 0 && (
            <p className="px-space-xs text-body-sm text-outline">
              {query ? "Aucun résultat." : "Aucune conversation pour l'instant."}
            </p>
          )}
          {groups.map((group) => (
            <section key={group.label}>
              <p className="mb-space-xs px-space-xs font-mono text-label-sm uppercase tracking-wider text-outline">
                {group.label}
              </p>
              <div className="flex flex-col gap-0.5">
                {group.conversations.map((conversation) => {
                  const active = conversation.id === activeConversationId && !documentsActive;
                  return (
                    <button
                      key={conversation.id}
                      type="button"
                      aria-current={active ? "page" : undefined}
                      onClick={() => onSelectConversation(conversation.id)}
                      className={cn(
                        "flex items-center gap-space-sm rounded-lg px-space-sm py-1.5 text-left text-body-sm transition-colors",
                        active
                          ? "bg-surface-container-high text-on-surface"
                          : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
                      )}
                    >
                      <MessageSquare
                        size={16}
                        strokeWidth={1.5}
                        className="shrink-0 text-outline"
                      />
                      <span className="truncate">{conversation.title}</span>
                    </button>
                  );
                })}
              </div>
            </section>
          ))}
        </nav>
      </div>

      <div className="flex flex-col gap-space-xs bg-surface-container-lowest p-space-md">
        <nav className="flex flex-col gap-1" aria-label="Ressources">
          <NavLink
            to="/documents"
            className={({ isActive }) =>
              cn(
                "flex items-center justify-between rounded-lg px-space-sm py-2 text-body-sm transition-colors",
                isActive || documentsActive
                  ? "bg-surface-container-high text-on-surface"
                  : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
              )
            }
          >
            <span className="flex items-center gap-space-sm">
              <Files size={18} strokeWidth={1.5} />
              <span>Mes documents</span>
            </span>
            <span className="rounded-lg bg-surface-container-high px-1.5 py-0.5 font-mono text-label-sm text-on-surface-variant">
              {documentsCount}
            </span>
          </NavLink>
          <div
            className="flex cursor-default items-center justify-between rounded-lg px-space-sm py-2 text-body-sm text-on-surface-variant/70"
            title="Visualisation du graphe disponible prochainement"
          >
            <span className="flex items-center gap-space-sm">
              <Network size={18} strokeWidth={1.5} />
              <span>Graphe de connaissances</span>
            </span>
            <span className="font-mono text-label-sm text-secondary">Live</span>
          </div>
        </nav>

        <div className="pt-space-xs">
          <div className="flex items-center gap-1 rounded-lg p-space-xs">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-primary-container to-secondary-container font-mono text-label-sm font-semibold text-white">
              {initials}
            </span>
            <div className="flex min-w-0 flex-1 flex-col">
              <span
                className="truncate text-body-sm font-medium text-on-surface"
                title={user?.email}
              >
                {user?.email ?? "Compte DocMind"}
              </span>
              <span className="truncate font-mono text-label-sm text-secondary">
                Espace personnel
              </span>
            </div>
            <button
              type="button"
              onClick={logout}
              className="icon-button shrink-0"
              title="Se déconnecter"
              aria-label="Se déconnecter"
            >
              <LogOut size={17} strokeWidth={1.5} />
            </button>
          </div>
        </div>
      </div>
    </aside>
  );
}
