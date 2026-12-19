import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Density, ThemePreference } from "../api/types";

interface UiState {
  theme: ThemePreference;
  density: Density;
  reduceMotion: boolean;
  sidebarCollapsed: boolean;
  paletteOpen: boolean;
  setTheme: (theme: ThemePreference) => void;
  setDensity: (density: Density) => void;
  setReduceMotion: (value: boolean) => void;
  toggleSidebar: () => void;
  setSidebarCollapsed: (value: boolean) => void;
  setPaletteOpen: (value: boolean) => void;
}

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      theme: "system",
      density: "comfortable",
      reduceMotion: false,
      sidebarCollapsed: false,
      paletteOpen: false,
      setTheme: (theme) => set({ theme }),
      setDensity: (density) => set({ density }),
      setReduceMotion: (reduceMotion) => set({ reduceMotion }),
      toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
      setSidebarCollapsed: (sidebarCollapsed) => set({ sidebarCollapsed }),
      setPaletteOpen: (paletteOpen) => set({ paletteOpen }),
    }),
    {
      name: "crab.ui.preferences.v1",
      partialize: (state) => ({
        theme: state.theme,
        density: state.density,
        reduceMotion: state.reduceMotion,
        sidebarCollapsed: state.sidebarCollapsed,
      }),
    },
  ),
);
