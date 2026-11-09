import { Menu, PanelLeftOpen } from "lucide-react";

import { useShell } from "@/components/AppShell";

export function SidebarTrigger() {
  const { openSidebar, sidebarCollapsed } = useShell();

  return (
    <>
      <button
        type="button"
        onClick={openSidebar}
        className="icon-button lg:hidden"
        aria-label="Ouvrir la navigation"
      >
        <Menu size={19} strokeWidth={1.5} />
      </button>
      {sidebarCollapsed && (
        <button
          type="button"
          onClick={openSidebar}
          className="icon-button hidden lg:inline-flex"
          aria-label="Ouvrir la navigation"
          title="Ouvrir la navigation"
        >
          <PanelLeftOpen size={18} strokeWidth={1.5} />
        </button>
      )}
    </>
  );
}
