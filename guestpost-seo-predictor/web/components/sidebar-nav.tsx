"use client";

import {
  BarChart3,
  FileCheck2,
  Globe,
  RotateCcw,
  type LucideIcon,
} from "lucide-react";

export type NavSection = "website" | "article" | "monitoring";

interface SidebarNavProps {
  activeSection: NavSection;
  onSelect: (section: NavSection) => void;
  onResetAll: () => void;
}

const NAV_ITEMS: Array<{
  id: NavSection;
  label: string;
  icon: LucideIcon;
}> = [
  { id: "website", label: "Website Evaluator", icon: Globe },
  { id: "article", label: "Article Evaluator", icon: FileCheck2 },
  { id: "monitoring", label: "Stats & Drift", icon: BarChart3 },
];

export default function SidebarNav({
  activeSection,
  onSelect,
  onResetAll,
}: SidebarNavProps) {
  return (
    <>
      {/* Desktop Floating Black Dock */}
      <aside
        aria-label="Primary Navigation"
        className="hidden lg:flex lg:w-[78px] lg:shrink-0 lg:flex-col lg:items-center lg:justify-between lg:rounded-[24px] lg:bg-[#0D0D10] lg:py-7 lg:text-white lg:shadow-lg"
      >
        <div className="flex flex-col items-center gap-10">
          <button
            type="button"
            onClick={() => onSelect("website")}
            title="GuestPostIQ Workspace"
            className="text-3xl font-black tracking-tight text-white transition hover:opacity-80"
          >
            G.
          </button>

          <nav className="flex flex-col items-center gap-4">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeSection === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelect(item.id)}
                  title={item.label}
                  aria-label={item.label}
                  aria-current={isActive ? "page" : undefined}
                  className={`flex h-11 w-11 items-center justify-center rounded-2xl transition ${
                    isActive
                      ? "bg-white text-[#0D0D10] shadow-sm"
                      : "text-zinc-400 hover:bg-white/10 hover:text-white"
                  }`}
                >
                  <Icon className="h-5 w-5" />
                </button>
              );
            })}
          </nav>
        </div>

        <button
          type="button"
          onClick={onResetAll}
          title="Reset Session"
          aria-label="Reset Session"
          className="flex h-11 w-11 items-center justify-center rounded-2xl text-zinc-400 transition hover:bg-white/10 hover:text-white"
        >
          <RotateCcw className="h-5 w-5" />
        </button>
      </aside>

      {/* Mobile Compact Black Dock */}
      <div className="flex items-center justify-between rounded-2xl bg-[#0D0D10] px-4 py-3 text-white lg:hidden">
        <span className="text-xl font-black tracking-tight">G.</span>
        <nav className="flex items-center gap-2">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelect(item.id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  isActive
                    ? "bg-white text-[#0D0D10]"
                    : "text-zinc-300 hover:bg-white/10"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{item.label.split(" ")[0]}</span>
              </button>
            );
          })}
        </nav>
      </div>
    </>
  );
}
